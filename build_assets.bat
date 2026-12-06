@echo off
rem Renders every sprite into assets\sprites. Pass asset names to render only some (e.g. caveman item_*), --quick for a preview.
cd /d %~dp0
if "%BLENDER%"=="" set BLENDER=D:\SteamLibrary\steamapps\common\Blender\blender.exe
"%BLENDER%" -b -P blender\build_assets.py -- %*
