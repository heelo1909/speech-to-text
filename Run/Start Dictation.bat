@echo off
rem Opens Local Dictation from source: the Electron app in desktop\, which starts the
rem Python speech engine itself. Needs Node.js (https://nodejs.org) the first time.
rem (To install it like a normal app instead, run the LocalDictation-...-setup.exe next to this.)
cd /d "%~dp0.."
".venv\Scripts\python.exe" -c "" >nul 2>&1
if errorlevel 1 (
    echo Python for Local Dictation is missing or broken, so it's being rebuilt. This takes a minute.
    call "%~dp0setup.bat" || (echo Setup failed. & pause & exit /b 1)
)
cd desktop
if not exist node_modules (
    echo Installing the desktop app's parts. This happens once.
    call npm install || (echo npm install failed. Is Node.js installed? & pause & exit /b 1)
)
call npm run build:ui >nul || (echo Building the app's screens failed. & pause & exit /b 1)
start "" node_modules\electron\dist\electron.exe .
