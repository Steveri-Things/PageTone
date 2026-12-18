@echo off
rem Opens PageTone. You can also drag a book file onto this file.
if not exist "%~dp0.venv\Scripts\pythonw.exe" (
  echo Run Setup.bat first.
  pause
  exit /b 1
)
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0app\gui.py" %*
