@echo off
rem Opens the photo sorter at http://127.0.0.1:8765. Safe to run again: if it's already running it just opens the page.
rem   start.bat          your photos
rem   start.bat --demo   a fake camera roll, to see what it looks like
rem   If port 8765 is busy: set PORT=8766   then start.bat
setlocal
cd /d "%~dp0"
if not defined PORT set "PORT=8765"
set "URL=http://127.0.0.1:%PORT%/"
if /i "%~1"=="--demo" set "URL=%URL%?demo"
rem Read and write files as UTF-8 (folder names and emoji), here and in every step the server starts.
set "PYTHONUTF8=1"
curl -s -o nul "http://127.0.0.1:%PORT%/api/state" >nul 2>&1
if not errorlevel 1 (
  echo Photo sorter is already running.
  start "" "%URL%"
  exit /b 0
)
if not exist .venv\Scripts\python.exe (
  call setup.bat
  if errorlevel 1 exit /b 1
)
if /i "%~1"=="--demo" if not exist dashboard\demo\mini\0.jpg .venv\Scripts\python.exe scripts\demo.py
start "" /b powershell -NoProfile -Command "Start-Sleep 2; Start-Process '%URL%'"
.venv\Scripts\python.exe scripts\server.py
