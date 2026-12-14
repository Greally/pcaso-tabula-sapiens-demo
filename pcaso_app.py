#!/usr/bin/env python3
"""Pcaso 0.1.3 — zero-dependency local datascape server.

Double-click the launcher for your OS (Pcaso.command on macOS, Pcaso.bat on
Windows), or run:  python3 pcaso_app.py

Needs only Python 3 (3.7+) — NO pip install, no external packages. Serves the
bundled datascapes and the WebGL viewer, fully offline. Same HTTP contract as
the Flask server.py, reimplemented on the standard-library http.server so it is
trivially shareable.
"""
import argparse
import http.server
import json
import os
import re
import shutil
import socket
import socketserver
import threading
import webbrowser
from urllib.parse import unquote

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATASCAPES_DIR = os.path.join(APP_DIR, 'datascapes')
VIEWS_DIR = os.path.join(APP_DIR, 'views')
APP_NAME = 'Pcaso'
APP_VERSION = '0.1.3'

CTYPES = {
    '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
    '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.json': 'application/json; charset=utf-8', '.png': 'image/png',
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
    '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.webp': 'image/webp',
    '.csv': 'text/csv; charset=utf-8', '.tsv': 'text/tab-separated-values; charset=utf-8',
    '.txt': 'text/plain; charset=utf-8', '.gz': 'application/gzip',
    '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
}


def _ctype(path):
    return CTYPES.get(os.path.splitext(path)[1].lower(), 'application/octet-stream')


def _safe_id(name):
    """Datascape / view id: basename, alphanumeric plus . _ - only."""
    if not name:
        return None
    base = os.path.basename(str(name).strip())
    base = base[:-5] if base.lower().endswith('.json') else base
    return base if re.match(r'^[A-Za-z0-9._-]+$', base) else None


def _resolve_under(root, rel):
    """Resolve ``rel`` under ``root`` and refuse anything that escapes it."""
    path = os.path.realpath(os.path.join(root, rel))
    try:
        if os.path.commonpath([path, os.path.realpath(root)]) != os.path.realpath(root):
            return None
    except ValueError:
        return None
    return path


def _load_descriptor(path):
    with open(path, 'r', encoding='utf-8') as f:
        d = json.load(f)
    d.setdefault('id', os.path.splitext(os.path.basename(path))[0])
    d.setdefault('title', d['id'])
    d.setdefault('visibility', 'PUBLIC')
    return d


def _list_descriptors():
    out = []
    if not os.path.isdir(DATASCAPES_DIR):
        return out
    for fn in sorted(os.listdir(DATASCAPES_DIR)):
        if not fn.endswith('.json'):
            continue
        try:
            out.append(_load_descriptor(os.path.join(DATASCAPES_DIR, fn)))
        except Exception:
            continue
    return out


def _descriptor_path(ident):
    """JSON path for an id: filename match, or a file whose id field matches."""
    ident = _safe_id(ident)
    if not ident:
        return None
    direct = os.path.join(DATASCAPES_DIR, ident + '.json')
    if os.path.isfile(direct):
        return direct
    if not os.path.isdir(DATASCAPES_DIR):
        return None
    for fn in os.listdir(DATASCAPES_DIR):
        if not fn.endswith('.json'):
            continue
        p = os.path.join(DATASCAPES_DIR, fn)
        try:
            d = _load_descriptor(p)
        except Exception:
            continue
        if d.get('id') == ident:
            return p
    return None


def _data_path_for(descriptor):
    rel = descriptor.get('data')
    if not rel:
        return None
    return _resolve_under(APP_DIR, rel)


def _datascape_count():
    """How many datascapes a human sees: distinct non-hidden groups (a grouped
    set like the CpG chromosomes is ONE datascape, not one-per-chromosome file)."""
    seen, n = set(), 0
    for d in _list_descriptors():
        if d.get('hidden'):
            continue
        key = d.get('group') or d.get('id')
        if key in seen:
            continue
        seen.add(key)
        n += 1
    return n


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'Pcaso/' + APP_VERSION
    protocol_version = 'HTTP/1.1'   # keep-alive (every response sets Content-Length)

    def log_message(self, *a):
        pass  # keep the launcher window quiet

    # ------------------------------------------------------------------ helpers
    def _nocache(self):
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
        self.send_header('Pragma', 'no-cache')

    def _send_json(self, obj, code=200):
        body = json.dumps(obj).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self._nocache()
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(body)

    def _send_file(self, path, ctype=None):
        try:
            size = os.path.getsize(path)
            f = open(path, 'rb')
        except OSError:
            return self._err(404)
        self.send_response(200)
        self.send_header('Content-Type', ctype or _ctype(path))
        self.send_header('Content-Length', str(size))
        self._nocache()
        self.end_headers()
        if self.command == 'HEAD':
            f.close()
            return
        try:
            shutil.copyfileobj(f, self.wfile, 256 * 1024)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            f.close()

    def _err(self, code):
        self.send_response(code)
        self.send_header('Content-Length', '0')
        self.end_headers()

    # ------------------------------------------------------------------ routing
    def do_HEAD(self):
        self._route()

    def do_GET(self):
        self._route()

    def do_PUT(self):
        self._route()

    def do_POST(self):
        self._route()

    def _route(self):
        path = unquote(self.path.split('?', 1)[0].split('#', 1)[0])
        if path == '/':
            return self._send_file(os.path.join(APP_DIR, 'index.html'), 'text/html; charset=utf-8')
        if path == '/api/meta':
            return self._send_json({'app': APP_NAME, 'version': APP_VERSION,
                                    'datascapes': _datascape_count()})
        if path == '/api/datascapes':
            return self._api_datascapes()
        if path == '/api/views' and self.command in ('GET', 'HEAD'):
            return self._api_list_views()
        m = re.match(r'^/api/views/(.+)$', path)
        if m:
            return self._api_view_file(m.group(1))
        m = re.match(r'^/api/datascapes/([^/]+)/data$', path)
        if m:
            return self._api_data(m.group(1))
        m = re.match(r'^/api/datascapes/([^/]+)/thumbnail$', path)
        if m:
            return self._api_thumb(m.group(1))
        m = re.match(r'^/api/datascapes/([^/]+)$', path)
        if m:
            return self._api_descriptor(m.group(1))
        # static catch-all (GET/HEAD), never for /api/...
        if self.command in ('GET', 'HEAD') and not path.startswith('/api/'):
            full = _resolve_under(APP_DIR, path.lstrip('/'))
            if full and os.path.isfile(full):
                return self._send_file(full)
        return self._err(404)

    # ------------------------------------------------------------------ handlers
    def _api_datascapes(self):
        items = []
        for d in _list_descriptors():
            dp = _data_path_for(d)
            did = d['id']
            items.append({
                'id': did, 'label': d.get('label') or d.get('title'),
                'group': d.get('group'), 'groupTitle': d.get('groupTitle'),
                'groupCaption': d.get('groupCaption'), 'title': d.get('title'),
                'by': d.get('by'), 'caption': d.get('caption', ''),
                'visibility': d.get('visibility', 'PUBLIC'), 'axisPrefix': d.get('axisPrefix'),
                'unit': d.get('unit'), 'eigenvalues': d.get('eigenvalues'),
                'axisMatch': d.get('axisMatch'), 'hidden': bool(d.get('hidden')),
                'dataUrl': '/api/datascapes/%s/data' % did,
                'available': bool(dp and os.path.isfile(dp)),
                'thumbnail': '/api/datascapes/%s/thumbnail' % did,
            })
        self._send_json({'ok': True, 'datascapes': items})

    def _api_descriptor(self, ident):
        ident = _safe_id(ident)
        if not ident:
            return self._err(400)
        p = _descriptor_path(ident)
        if not p:
            return self._err(404)
        self._send_json(_load_descriptor(p))

    def _api_data(self, ident):
        ident = _safe_id(ident)
        if not ident:
            return self._err(400)
        desc = _descriptor_path(ident)
        if not desc:
            return self._err(404)
        dp = _data_path_for(_load_descriptor(desc))
        if not dp or not os.path.isfile(dp):
            return self._err(404)
        # Serve .gz as opaque bytes (Content-Type gzip, NO Content-Encoding) so the
        # browser doesn't auto-inflate — the viewer's worker inflates it itself.
        self._send_file(dp, 'application/gzip' if dp.endswith('.gz') else _ctype(dp))

    def _api_thumb(self, ident):
        ident = _safe_id(ident)
        if not ident:
            return self._err(400)
        thumb = _resolve_under(DATASCAPES_DIR, ident + '.png')
        if thumb and os.path.isfile(thumb):
            return self._send_file(thumb, 'image/png')
        self._err(404)

    def _api_list_views(self):
        os.makedirs(VIEWS_DIR, exist_ok=True)
        try:
            files = sorted(f for f in os.listdir(VIEWS_DIR) if f.endswith('.json'))
            self._send_json({'ok': True, 'files': files})
        except OSError as e:
            self._send_json({'ok': False, 'error': str(e), 'files': []}, 500)

    def _api_view_file(self, filename):
        os.makedirs(VIEWS_DIR, exist_ok=True)
        ident = _safe_id(filename)
        if not ident:
            return self._send_json({'ok': False, 'error': 'Invalid name'}, 400)
        path = os.path.join(VIEWS_DIR, ident + '.json')
        if self.command in ('GET', 'HEAD'):
            if not os.path.isfile(path):
                return self._send_json({'ok': False, 'error': 'Not found'}, 404)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return self._send_json(json.load(f))
            except Exception as e:
                return self._send_json({'ok': False, 'error': str(e)}, 500)
        try:
            n = int(self.headers.get('Content-Length', 0) or 0)
            raw = self.rfile.read(n) if n else b''
            json.loads(raw.decode('utf-8'))   # validate
            with open(path, 'wb') as f:
                f.write(raw)
            self._send_json({'ok': True, 'file': ident + '.json'})
        except Exception as e:
            self._send_json({'ok': False, 'error': str(e)}, 400)


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _pick_port(host, start):
    for p in range(start, start + 25):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host, p))
            s.close()
            return p
        except OSError:
            s.close()
    return start


def main():
    ap = argparse.ArgumentParser(description='Pcaso local datascape server (no dependencies)')
    ap.add_argument('--port', type=int, default=3001)
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--no-browser', action='store_true')
    args = ap.parse_args()
    port = _pick_port(args.host, args.port)
    httpd = ThreadingServer((args.host, port), Handler)
    url = 'http://%s:%d/' % (args.host, port)
    print('%s %s  —  %d datascape(s)' % (APP_NAME, APP_VERSION, _datascape_count()))
    print('Open in your browser:  %s' % url)
    print('Keep this window open while using Pcaso.  Press Ctrl+C to stop.')
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nPcaso stopped.')


if __name__ == '__main__':
    main()
