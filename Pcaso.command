#!/bin/bash
# Pcaso — double-click to start. Needs only Python 3 (built in on macOS).
cd "$(dirname "$0")" || exit 1

# Clear the "downloaded from the internet" quarantine flag so Pcaso opens
# cleanly (the first launch may still need right-click -> Open; see READ ME).
xattr -dr com.apple.quarantine . >/dev/null 2>&1 || true

PY="$(command -v python3 || command -v python)"
if [ -z "$PY" ]; then
  osascript -e 'display dialog "Pcaso needs Python 3.\n\nInstall it from https://www.python.org/downloads/ and then double-click Pcaso again." buttons {"OK"} default button "OK" with icon caution with title "Pcaso"' >/dev/null 2>&1 \
    || echo "Pcaso needs Python 3 — install it from https://www.python.org/downloads/"
  exit 1
fi

exec "$PY" pcaso_app.py
