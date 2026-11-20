@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run uv sync --locked from this folder before launching.
  pause
  exit /b 1
)
echo Open the local address shown below in your browser. Press Ctrl+C here to stop.
".venv\Scripts\python.exe" -B -m konkur.processing %*
if errorlevel 1 pause
