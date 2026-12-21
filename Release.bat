@echo off
rem Builds the Windows and Linux installers into the "installer" folder and offers to publish them on GitHub.
rem Double-click it. The macOS installer is built by GitHub Actions once the release is published.
rem   Release.bat /build    only build and check, never ask about publishing
rem   Release.bat /quick    leave out the test conversions
setlocal
cd /d "%~dp0"
title PageTone release
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 packaging\build_release.py %*
set "RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %RESULT%
