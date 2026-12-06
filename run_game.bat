@echo off
cd /d %~dp0
python -m game.main
if errorlevel 1 pause
