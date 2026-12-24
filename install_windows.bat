@echo off
rem Ug - one-time setup on Windows 10 / 11.
rem Finds Python, makes a private Python environment in .venv with pygame-ce and numpy, and puts Ug
rem shortcuts on the Desktop and in the Start menu. Safe to run again (e.g. after an update).
setlocal
cd /d "%~dp0"
title Ug setup
echo == Ug setup ==
echo.

rem --- find Python 3.9 or newer: the "py" launcher first, then "python" (skipping the Microsoft Store stand-in)
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo Python 3.9 or newer wasn't found.
    echo.
    echo  1. Get it from https://www.python.org/downloads/windows/
    echo  2. In the installer, tick "Add python.exe to PATH".
    echo  3. Then run install_windows.bat again.
    echo.
    start "" "https://www.python.org/downloads/windows/"
    pause
    exit /b 1
)
for /f "delims=" %%v in ('%PY% -c "import sys; print(sys.version.split()[0])"') do echo -- Using Python %%v

echo -- Making the Python environment (.venv)
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check -q
echo -- Installing pygame-ce and numpy (this can take a minute)
".venv\Scripts\python.exe" -m pip install -r requirements.txt --disable-pip-version-check -q
if errorlevel 1 goto failed

echo -- Adding Ug shortcuts
".venv\Scripts\python.exe" tools\win_setup.py

echo.
echo All set. Start Ug from the Desktop or Start menu shortcut, or double-click run_game.bat.
echo.
pause
exit /b 0

:failed
echo.
echo Setup didn't finish - see the message above. Check your internet connection and run it again.
echo (If pygame-ce won't install, your Python may be newer than pygame-ce supports yet: try the
echo  previous Python version from python.org.)
pause
exit /b 1
