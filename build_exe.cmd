@echo off
rem Build a Windows onedir executable with PyInstaller.
rem Run from the repository root:  build_exe.cmd
setlocal
cd /d "%~dp0"

py -3.10 -m pip install -r requirements.txt pyinstaller || goto :fail

py -3.10 -m PyInstaller ^
  --noconfirm --clean --windowed --onedir ^
  --name OVITOStudio ^
  --add-data "ovito_studio\agent\bridge.mjs;ovito_studio\agent" ^
  --collect-all ovito ^
  --hidden-import PySide6.QtXml ^
  --hidden-import PySide6.QtNetwork ^
  main.py || goto :fail

echo.
echo Built: dist\OVITOStudio\OVITOStudio.exe
exit /b 0

:fail
echo Build failed.
exit /b 1
