# Builds both Windows downloads into dist\release:
#   LocalDictation-<version>-windows.exe          small single exe; fetches GPU support on first run
#   LocalDictation-<version>-windows-full-gpu.zip  folder with GPU support included
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$version = (& $py -c "import localdictation; print(localdictation.__version__)").Trim()
$release = Join-Path $root "dist\release"
New-Item -ItemType Directory -Force $release | Out-Null

& $py packaging\make_icon.py

# The six CUDA libraries Whisper needs (see localdictation/core/downloads.py).
$cuda = Join-Path $root "build\cuda"
Remove-Item -Recurse -Force $cuda -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $cuda | Out-Null
$keep = (& $py -c "from localdictation.core.downloads import CUDA_DLLS; print(' '.join(sorted(CUDA_DLLS)))").Trim().Split(" ")
Get-ChildItem (Join-Path $root ".venv\Lib\site-packages\nvidia") -Recurse -Filter *.dll |
    Where-Object { $keep -contains $_.Name } | Copy-Item -Destination $cuda
if ((Get-ChildItem $cuda).Count -ne $keep.Count) { throw "Missing CUDA libraries in the venv" }

foreach ($variant in "small", "full") {
    $env:LD_VARIANT = $variant
    $env:LD_CUDA_DIR = $cuda
    & (Join-Path $root ".venv\Scripts\pyinstaller.exe") --noconfirm --clean `
        --distpath "dist\$variant" --workpath "build\$variant" packaging\LocalDictation.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed for $variant" }
}

Copy-Item "dist\small\LocalDictation.exe" (Join-Path $release "LocalDictation-$version-windows.exe") -Force
$zip = Join-Path $release "LocalDictation-$version-windows-full-gpu.zip"
Remove-Item $zip -ErrorAction SilentlyContinue
& tar.exe -a -c -f $zip -C "dist\full" LocalDictation
Get-ChildItem $release | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB)}}
