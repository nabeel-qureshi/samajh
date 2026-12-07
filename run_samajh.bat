@echo off
rem Starts Samajh. Your browser opens automatically. Close this window to stop.
cd /d "%~dp0"
call :findpy
if not defined PY (
  echo Python was not found. Install Python 3.10 or newer from python.org, then run install_samajh.bat
  pause
  exit /b 1
)
%PY% -c "import samajh, fastapi, duckdb" >nul 2>nul || (
  echo First run: installing the libraries Samajh needs. This needs internet and takes a few minutes...
  %PY% -m pip install -r requirements.txt
)
%PY% -m samajh
pause
exit /b

:findpy
set "PY="
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set PY="%%D\python.exe"
if defined PY exit /b
where py >nul 2>nul && (set "PY=py -3" & exit /b)
where python >nul 2>nul && set "PY=python"
exit /b
