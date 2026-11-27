@echo off
rem Build, self-check and package a distributable archive.
rem
rem   deploy.cmd            -> dist\release\OVITOStudio-<ver>-win64.zip  (single file)
rem   deploy.cmd onedir     -> same, folder layout
rem
rem The archive contains the executable, README.md, LICENSE, the Chinese quick
rem start guide from packaging\ and a generated BUILD-INFO.txt. A .sha256
rem sidecar is written next to the zip.
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "MODE=onefile"
if /i "%~1"=="onedir" set "MODE=onedir"

rem build_exe.cmd creates this isolated environment; it also runs make_release.py.
set "PYTHON=build\venv310\Scripts\python.exe"

set "VER=dev"
if exist VERSION for /f "usebackq delims=" %%v in ("VERSION") do set "VER=%%v"

set "NAME=OVITOStudio-!VER!-win64"
set "STAGE=build\release\!NAME!"
set "ZIP=dist\release\!NAME!.zip"

set "EXE=dist\OVITOStudio.exe"
set "BUNDLE="
if /i "%MODE%"=="onedir" (
  set "EXE=dist\OVITOStudio\OVITOStudio.exe"
  set "BUNDLE=dist\OVITOStudio"
)

set "COMMIT=unknown"
for /f "delims=" %%c in ('git rev-parse --short HEAD 2^>nul') do set "COMMIT=%%c"

echo [1/4] Building ^(%MODE%^) ...
call build_exe.cmd %MODE% || goto :fail
if not exist "!EXE!" (
  echo Expected executable not found: !EXE!
  goto :fail
)

echo [2/4] Self-check on the built executable ...
if exist "build\smoke-deploy" rmdir /s /q "build\smoke-deploy"
start /wait "" "!EXE!" --smoke "testdata\fcc108.xyz" "build\smoke-deploy"
if errorlevel 1 (
  echo Self-check FAILED - see build\smoke-deploy\smoke-report.json
  goto :fail
)

echo [3/4] Staging !NAME! ...
if exist "!STAGE!" rmdir /s /q "!STAGE!"
mkdir "!STAGE!"
if defined BUNDLE (
  xcopy /e /i /q /y "!BUNDLE!" "!STAGE!\OVITOStudio" >nul
) else (
  copy /y "!EXE!" "!STAGE!\OVITOStudio.exe" >nul
)
copy /y "README.md" "!STAGE!\README.md" >nul
copy /y "LICENSE" "!STAGE!\LICENSE" >nul
copy /y "packaging\USAGE-zh.txt" "!STAGE!\USAGE-zh.txt" >nul
(
  echo OVITO Studio !VER!
  echo layout: !MODE!
  echo built:  %DATE% %TIME%
  echo commit: !COMMIT!
  echo source: https://github.com/redmaplewww/ovito-studio
) > "!STAGE!\BUILD-INFO.txt"

echo [4/4] Packaging %ZIP% ...
if not exist "dist\release" mkdir "dist\release"
"%PYTHON%" "packaging\make_release.py" --stage "!STAGE!" --zip "!ZIP!" --name "!NAME!" || goto :fail

echo.
for %%f in ("!ZIP!") do echo Release: %%f  ^(%%~zf bytes^)
echo Release folder: dist\release
exit /b 0

:fail
echo Deployment failed.
exit /b 1
