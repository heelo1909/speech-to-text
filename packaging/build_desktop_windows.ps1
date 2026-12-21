# Builds the Electron app's two Windows downloads into dist\release:
#   LocalDictation-<version>-windows-setup.exe     installer; fetches GPU support on first run
#   LocalDictation-<version>-windows-full-gpu.zip  folder with GPU support included
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File packaging\build_desktop_windows.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$version = (& $py -c "import localdictation; print(localdictation.__version__)").Trim()
$release = Join-Path $root "dist\release"
New-Item -ItemType Directory -Force $release | Out-Null

# The six CUDA libraries Whisper needs (see localdictation/core/downloads.py).
$cuda = Join-Path $root "build\cuda"
Remove-Item -Recurse -Force $cuda -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $cuda | Out-Null
$keep = (& $py -c "from localdictation.core.downloads import CUDA_DLLS; print(' '.join(sorted(CUDA_DLLS)))").Trim().Split(" ")
Get-ChildItem (Join-Path $root ".venv\Lib\site-packages\nvidia") -Recurse -Filter *.dll |
    Where-Object { $keep -contains $_.Name } | Copy-Item -Destination $cuda
if ((Get-ChildItem $cuda).Count -ne $keep.Count) { throw "Missing CUDA libraries in the venv" }

# 1. The speech engine, twice: without and with GPU support.
foreach ($variant in "small", "full") {
    $env:LD_VARIANT = $variant
    $env:LD_CUDA_DIR = $cuda
    & (Join-Path $root ".venv\Scripts\pyinstaller.exe") --noconfirm --clean `
        --distpath "build\engine-$variant" --workpath "build\engine-work-$variant" packaging\Engine.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for the $variant engine" }
    if ($variant -eq "full") {
        $dest = "build\engine-full\engine\_internal\cuda"
        New-Item -ItemType Directory -Force $dest | Out-Null
        Copy-Item "$cuda\*" $dest
    }
}

# 2. The Electron app around each engine.
Set-Location (Join-Path $root "desktop")
npm run build:ui
if ($LASTEXITCODE -ne 0) { throw "UI build failed" }
foreach ($variant in "small", "full") {
    $env:LD_VARIANT = $variant
    npx electron-builder --win --x64 --config electron-builder.config.cjs --publish never
    if ($LASTEXITCODE -ne 0) { throw "electron-builder failed for $variant" }
}
Set-Location $root

Copy-Item "desktop\dist\small\LocalDictation-$version-windows-setup.exe" $release -Force
# The files the installed app's updater reads; upload them to the release with the installer.
Copy-Item "desktop\dist\small\latest.yml" $release -Force
Copy-Item "desktop\dist\small\LocalDictation-$version-windows-setup.exe.blockmap" $release -Force
$zip = Join-Path $release "LocalDictation-$version-windows-full-gpu.zip"
Remove-Item $zip -ErrorAction SilentlyContinue
# A folder left by an earlier build would make the rename fail and the old app get zipped.
if (Test-Path "desktop\dist\full\Local Dictation") { Remove-Item "desktop\dist\full\Local Dictation" -Recurse -Force }
Rename-Item "desktop\dist\full\win-unpacked" "Local Dictation" -ErrorAction Stop
& tar.exe -a -c -f $zip -C "desktop\dist\full" "Local Dictation"
Get-ChildItem $release -Filter "*$version*" | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB)}}
