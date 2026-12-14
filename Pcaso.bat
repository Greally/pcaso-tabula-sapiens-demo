@echo off
rem Pcaso — double-click to start. Needs only Python 3 (python.org).
cd /d "%~dp0"

where py >nul 2>nul && ( py -3 pcaso_app.py & goto :eof )
where python >nul 2>nul && ( python pcaso_app.py & goto :eof )

echo.
echo   Pcaso needs Python 3.
echo   Install it from https://www.python.org/downloads/
echo   During setup, tick "Add Python to PATH", then double-click Pcaso.bat again.
echo.
pause
