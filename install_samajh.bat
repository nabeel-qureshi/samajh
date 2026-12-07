@echo off
rem One-time setup: installs the Python libraries Samajh needs.
cd /d "%~dp0"
set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if not defined PY (where py >nul 2>nul && set "PY=py -3")
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (
  echo Python was not found. Install Python 3.10 or newer from python.org ^(tick "Add Python to PATH"^), then run this again.
  pause
  exit /b 1
)
echo Installing the libraries Samajh needs (one time, needs internet)...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Something went wrong while installing. Check your internet connection and try again.
  pause
  exit /b 1
)
echo.
echo Done. Double-click run_samajh.bat to start.
pause
