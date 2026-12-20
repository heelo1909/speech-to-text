@echo off
rem (Re)builds Local Dictation's private Python in this folder.
rem Start Dictation.bat runs this automatically if Python is missing or broken,
rem for example after the folder was moved.
cd /d "%~dp0"
echo Setting up Local Dictation in %~dp0
where uv >nul 2>nul || (echo uv is not installed. Install it from https://docs.astral.sh/uv/ and try again. & exit /b 1)
if exist .venv rmdir /s /q .venv
if exist .python rmdir /s /q .python
set "UV_PYTHON_INSTALL_DIR=%~dp0.python"
uv venv --python 3.12 .venv || exit /b 1
uv pip install --python .venv\Scripts\python.exe -r requirements.txt || exit /b 1
echo Setup done.
exit /b 0
