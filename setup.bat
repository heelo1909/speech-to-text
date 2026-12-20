@echo off
rem Sets up Local Dictation in this folder: its own Python and libraries, then Ollama,
rem which runs the grammar model. Steps that are already done are skipped.
rem Start Dictation.bat runs this automatically if Python is missing or broken
rem (for example after the folder was moved).
cd /d "%~dp0"
echo Setting up Local Dictation in %~dp0
where uv >nul 2>nul || (echo uv is not installed. Install it from https://docs.astral.sh/uv/ and try again. & exit /b 1)

".venv\Scripts\python.exe" -c "" >nul 2>&1
if errorlevel 1 (
    echo Building Local Dictation's own Python...
    if exist .venv rmdir /s /q .venv
    if exist .python rmdir /s /q .python
    set "UV_PYTHON_INSTALL_DIR=%~dp0.python"
    uv venv --python 3.12 .venv || exit /b 1
)
uv pip install --python .venv\Scripts\python.exe -r requirements.txt || exit /b 1

if not exist ollama\ollama.exe (
    echo Downloading Ollama, which runs the grammar model. This is about 1.7 GB.
    curl -L --fail -o ollama.zip https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-windows-amd64.zip || exit /b 1
    if not exist ollama mkdir ollama
    tar -xf ollama.zip -C ollama || exit /b 1
    del ollama.zip
)

echo Setup done. The grammar model itself (about 2 GB) downloads the first time grammar fixing is on.
exit /b 0
