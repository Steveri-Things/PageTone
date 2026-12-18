@echo off
rem Drag a book onto this file to convert it in a console window with the voice, speed and folder last used in the app
rem (useful for batches; extra options: --voice bm_george --speed 1.1 --out D:\Audiobooks --list).
if "%~1"=="" ( "%~dp0.venv\Scripts\python.exe" -W ignore "%~dp0app\pagetone.py" --help & pause & exit /b )
:next
if "%~1"=="" goto :done
"%~dp0.venv\Scripts\python.exe" -W ignore "%~dp0app\pagetone.py" "%~1"
shift
goto :next
:done
pause
