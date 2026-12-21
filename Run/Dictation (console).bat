@echo off
rem Runs Local Dictation with a console window that shows what it's doing.
rem Use this for troubleshooting. Quit any tray copy first.
title Local Dictation (console)
cd /d "%~dp0.."
".venv\Scripts\python.exe" dictate.py --console
pause
