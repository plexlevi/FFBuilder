@echo off
setlocal

set "SCRIPT_DIR=%~dp0"

if exist "%SCRIPT_DIR%..\.venv\Scripts\python.exe" (
  "%SCRIPT_DIR%..\.venv\Scripts\python.exe" "%SCRIPT_DIR%windows\build_installer.py" %*
  exit /b %errorlevel%
)

where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%SCRIPT_DIR%windows\build_installer.py" %*
  exit /b %errorlevel%
)

where python >nul 2>nul
if not errorlevel 1 (
  python "%SCRIPT_DIR%windows\build_installer.py" %*
  exit /b %errorlevel%
)

echo Python 3 not found. Install it from https://www.python.org/downloads/windows/
exit /b 1
