@echo off
setlocal
cd /d "%~dp0"
rem "Setup.bat /installer" is run by the PageTone installer: no pauses, no shortcuts (the installer makes them).
set "INSTALLER="
if /i "%~1"=="/installer" set "INSTALLER=1"
title PageTone setup
echo.
echo  ==== PageTone setup ====
echo  Installs a private Python 3.12, the Kokoro voice engine and the voice models
echo  into this folder (about 1 GB, plus about 1.5 GB more for NVIDIA GPU support).
echo.

where uv >nul 2>nul
if errorlevel 1 (
  if exist "%USERPROFILE%\.local\bin\uv.exe" (
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
  ) else (
    echo [1/5] Installing uv, the Python installer from astral.sh ...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
  )
)
where uv >nul 2>nul || (echo Could not install uv. Check your internet connection. & goto :fail)

echo [2/5] Creating Python 3.12 environment ...
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.12 --python-preference only-managed .venv || goto :fail
)
set "PY=%~dp0.venv\Scripts\python.exe"

echo [3/5] Installing packages ...
rem The CPU and GPU engines share files, so both are taken out first; otherwise a second run breaks the GPU one.
uv pip uninstall --python "%PY%" onnxruntime onnxruntime-gpu >nul 2>nul
uv pip install --python "%PY%" -r app\requirements.txt || goto :fail

where nvidia-smi >nul 2>nul
if errorlevel 1 (
  echo       No NVIDIA GPU found - using the CPU.
) else (
  echo       NVIDIA GPU found - installing GPU support ...
  uv pip uninstall --python "%PY%" onnxruntime >nul 2>nul
  uv pip install --python "%PY%" --reinstall-package onnxruntime-gpu -r app\requirements-gpu.txt
  if errorlevel 1 (
    echo       GPU support failed to install - falling back to CPU.
    uv pip uninstall --python "%PY%" onnxruntime-gpu >nul 2>nul
    uv pip install --python "%PY%" --reinstall-package onnxruntime -r app\requirements.txt || goto :fail
  )
)

echo [4/5] Downloading the voice model ...
if not exist models mkdir models
set "BASE=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
if not exist "models\kokoro-v1.0.onnx" (
  curl.exe -L --fail --progress-bar -o "models\kokoro-v1.0.onnx.part" "%BASE%/kokoro-v1.0.onnx" || goto :fail
  move /y "models\kokoro-v1.0.onnx.part" "models\kokoro-v1.0.onnx" >nul
)
if not exist "models\voices-v1.0.bin" (
  curl.exe -L --fail --progress-bar -o "models\voices-v1.0.bin.part" "%BASE%/voices-v1.0.bin" || goto :fail
  move /y "models\voices-v1.0.bin.part" "models\voices-v1.0.bin" >nul
)

echo [5/5] Testing ...
"%PY%" -W ignore app\pagetone.py --selftest || goto :fail
if defined INSTALLER goto :done

echo.
echo Adding shortcuts (Desktop, and right-click ^> Send to ^> PageTone) ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=New-Object -ComObject WScript.Shell; foreach($o in @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Book2Audio.lnk'), (Join-Path $env:APPDATA 'Microsoft\Windows\SendTo\Book2Audio.lnk'))){ Remove-Item -LiteralPath $o -ErrorAction SilentlyContinue }; foreach($p in @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\SendTo'))){ $l=$s.CreateShortcut((Join-Path $p 'PageTone.lnk')); $l.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $l.Arguments='\"%~dp0app\gui.py\"'; $l.WorkingDirectory='%~dp0'; $l.IconLocation='%~dp0assets\pagetone.ico'; $l.Save() }"

echo.
echo  Done. Start PageTone from the Desktop shortcut, drag a book onto it,
echo  or right-click a book ^> Send to ^> PageTone.
echo  If the test above says CPU on an NVIDIA laptop, update the NVIDIA driver
echo  (version 580 or newer) and run Setup.bat again.
echo.
pause
exit /b 0

:done
echo.
echo  PageTone is ready.
exit /b 0

:fail
echo.
echo  Setup did not finish. Scroll up for the error, fix it, and run Setup.bat again
echo  (finished steps are skipped).
pause
exit /b 1
