@echo off
setlocal
cd /d "%~dp0"
if exist ".tools\ffmpeg.exe" set "PATH=%CD%\.tools;%PATH%"
where ffmpeg >nul 2>&1 || goto missingff
where ffprobe >nul 2>&1 || goto missingff
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv || goto missingpy
)
set "PY=.venv\Scripts\python.exe"
"%PY%" scripts\configure.py || goto fail
if not exist ".venv\studio-ready" (
    "%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
    "%PY%" scripts\models.py || echo Models not cached yet. Check docs\Windows.md if captions are unavailable.
    type nul > ".venv\studio-ready"
)
echo Keep this window open. Press Ctrl+C to stop the studio.
"%PY%" server.py --open
if errorlevel 1 goto fail
exit /b 0
:missingff
echo Install FFmpeg and FFprobe first. Run winget install --id Gyan.FFmpeg -e and reopen the terminal.
goto fail
:missingpy
echo Install Python 3.12 x64 with the launcher. Run winget install --id Python.Python.3.12 -e
:fail
echo See docs\Windows.md for setup and troubleshooting.
pause
exit /b 1
