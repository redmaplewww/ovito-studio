@echo off
rem Build a Windows executable with PyInstaller.
rem
rem   build_exe.cmd          -> single-file  dist\OVITOStudio.exe
rem   build_exe.cmd onedir   -> folder build  dist\OVITOStudio\OVITOStudio.exe
rem
rem The build deliberately uses an isolated virtual environment (build\venv310)
rem instead of the global interpreter.  Against a global site-packages PyInstaller
rem drags in optional integration chains (ovito.io.ase -> ase -> scipy -> torch,
rem ovito.gui._jupyter_widget -> ipywidgets -> IPython ...), which triples the
rem bundle for code paths the app never executes.
setlocal
cd /d "%~dp0"

set "MODE=onefile"
if /i "%~1"=="onedir" set "MODE=onedir"

set "PYTHON=build\venv310\Scripts\python.exe"
if not exist "%PYTHON%" (
  echo Creating isolated build environment in build\venv310 ...
  py -3.10 -m venv build\venv310 || goto :fail
)

rem Minimal build set.  requirements.txt pins PySide6 (the full metapackage);
rem PySide6-Essentials is enough for this app and keeps the bundle lean.
"%PYTHON%" -m pip install --disable-pip-version-check ^
  "ovito==3.16.0" "numpy>=2" "matplotlib>=3.6" "PySide6-Essentials" pyinstaller || goto :fail

if "%MODE%"=="onedir" (
  set "LAYOUT=--onedir"
) else (
  set "LAYOUT=--onefile"
)

"%PYTHON%" -m PyInstaller ^
  --noconfirm --clean --windowed %LAYOUT% ^
  --name OVITOStudio ^
  --add-data "ovito_studio\agent\bridge.mjs;ovito_studio\agent" ^
  --collect-all ovito ^
  --hidden-import PySide6.QtXml ^
  --hidden-import PySide6.QtNetwork ^
  --exclude-module torch ^
  --exclude-module ase ^
  --exclude-module scipy ^
  --exclude-module sklearn ^
  --exclude-module cv2 ^
  --exclude-module pandas ^
  --exclude-module numba ^
  --exclude-module llvmlite ^
  --exclude-module sympy ^
  --exclude-module networkx ^
  --exclude-module IPython ^
  --exclude-module ipykernel ^
  --exclude-module ipywidgets ^
  --exclude-module jedi ^
  --exclude-module onnxruntime ^
  --exclude-module botocore ^
  --exclude-module boto3 ^
  --exclude-module psycopg2 ^
  --exclude-module sqlalchemy ^
  --exclude-module av ^
  --exclude-module tkinter ^
  --exclude-module pytest ^
  --exclude-module h5py ^
  main.py || goto :fail

echo.
if "%MODE%"=="onedir" (
  echo Built: dist\OVITOStudio\OVITOStudio.exe  ^(onedir^)
) else (
  echo Built: dist\OVITOStudio.exe  ^(onefile^)
)
echo Self-check: dist\OVITOStudio.exe --smoke testdata\fcc108.xyz build\smoke
exit /b 0

:fail
echo Build failed.
exit /b 1
