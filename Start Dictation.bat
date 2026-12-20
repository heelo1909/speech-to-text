@echo off
rem Starts Local Dictation in the system tray (no console window).
cd /d "%~dp0"
".venv\Scripts\python.exe" -c "" >nul 2>&1
if errorlevel 1 (
    echo Python for Local Dictation is missing or broken, so it's being rebuilt. This takes a minute.
    call "%~dp0setup.bat" || (echo Setup failed. & pause & exit /b 1)
)
start "" ".venv\Scripts\pythonw.exe" dictate.py
