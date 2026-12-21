@echo off
rem Sets up Local Dictation for running from source: the speech engine's own Python and
rem libraries, then Ollama (which runs the grammar model) in data\ollama. Steps that are
rem already done are skipped. "Start Dictation.bat" runs this by itself when it's needed.
cd /d "%~dp0.."
echo Setting up Local Dictation in %CD%
where uv >nul 2>nul || (echo uv is not installed. Install it from https://docs.astral.sh/uv/ and try again. & exit /b 1)

".venv\Scripts\python.exe" -c "" >nul 2>&1
if errorlevel 1 (
    echo Building Local Dictation's own Python...
    if exist .venv rmdir /s /q .venv
    if exist .python rmdir /s /q .python
    set "UV_PYTHON_INSTALL_DIR=%CD%\.python"
    uv venv --python 3.12 .venv || exit /b 1
)
uv pip install --python .venv\Scripts\python.exe -r requirements.txt || exit /b 1

if not exist data\ollama\ollama.exe (
    echo Downloading Ollama, which runs the grammar model. This is about 1.7 GB.
    if not exist data mkdir data
    curl -L --fail -o data\ollama.zip https://github.com/ollama/ollama/releases/download/v0.40.25/ollama-windows-amd64.zip || exit /b 1
    if not exist data\ollama mkdir data\ollama
    tar -xf data\ollama.zip -C data\ollama || exit /b 1
    del data\ollama.zip
)

echo Setup done. The grammar model itself (about 2 GB) downloads the first time grammar fixing is on.
exit /b 0
