@echo off
rem One-time setup on Windows: checks Python and ffmpeg, installs the 3 Python packages into .venv\
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>&1
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo Python 3.9 or newer is missing. Install it with:  winget install Python.Python.3.12
  echo Or get it from python.org and tick "Add python.exe to PATH". Then open a new window and run this again.
  exit /b 1
)
where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo Note: ffmpeg is not installed, so videos get grey previews.
  echo       To add it: winget install Gyan.FFmpeg   then open a new window.
)
%PY% -m venv .venv
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -q --upgrade pip
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if errorlevel 1 exit /b 1
echo Setup done. Next: start.bat   or   start.bat --demo   to see the demo
