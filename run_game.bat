@echo off
cd /d %~dp0
rem Uses the game's own Python environment if install_windows.bat made one, else whatever Python is installed.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m game.main %*
) else (
    python -m game.main %*
)
if errorlevel 1 pause
