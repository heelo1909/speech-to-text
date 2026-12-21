# Builds the Windows downloads into dist\release:
#   LocalDictation-<version>-windows-setup.exe     setup program; fetches GPU support on first run
#   LocalDictation-<version>-windows-full-gpu.zip  folder with GPU support included
#   latest.yml                                     what the app's updater reads (version + SHA-512)
# Run from the project folder:  powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# Needs NSIS's makensis.exe: on PATH, in $env:MAKENSIS, or in electron-builder's download cache.

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$version = (& $py -c "import localdictation; print(localdictation.__version__)").Trim()
$release = Join-Path $root "dist\release"
New-Item -ItemType Directory -Force $release | Out-Null
Get-ChildItem $release -File | Remove-Item

$makensis = $env:MAKENSIS
if (-not $makensis) { $makensis = (Get-Command makensis.exe -ErrorAction SilentlyContinue).Source }
if (-not $makensis) {
    $makensis = Get-ChildItem "$env:LOCALAPPDATA\electron-builder\Cache" -Recurse -Filter makensis.exe -ErrorAction SilentlyContinue |
        Where-Object { $_.Directory.Name -ne "Bin" } | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $makensis) { throw "makensis.exe not found. Install NSIS or set MAKENSIS." }

& $py packaging\make_icon.py

# The six CUDA libraries Whisper needs (see localdictation/core/downloads.py).
$cuda = Join-Path $root "build\cuda"
Remove-Item -Recurse -Force $cuda -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $cuda | Out-Null
$keep = (& $py -c "from localdictation.core.downloads import CUDA_DLLS; print(' '.join(sorted(CUDA_DLLS)))").Trim().Split(" ")
Get-ChildItem (Join-Path $root ".venv\Lib\site-packages\nvidia") -Recurse -Filter *.dll |
    Where-Object { $keep -contains $_.Name } | Copy-Item -Destination $cuda
if ((Get-ChildItem $cuda).Count -ne $keep.Count) { throw "Missing CUDA libraries in the venv" }

# One PyInstaller build; the full variant is a copy of it with the CUDA libraries added.
& (Join-Path $root ".venv\Scripts\pyinstaller.exe") --noconfirm --clean `
    --distpath "dist\app" --workpath "build\app" packaging\LocalDictation.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
$app = Join-Path $root "dist\app\LocalDictation"

# Setup program (the small download).
$setup = Join-Path $release "LocalDictation-$version-windows-setup.exe"
& $makensis /V2 "/DVERSION=$version" "/DSOURCE=$app" "/DOUTFILE=$setup" packaging\installer.nsi
if ($LASTEXITCODE -ne 0) { throw "makensis failed" }

# latest.yml for the updater (the same format electron-builder writes, so 1.3.x can update too).
& $py -c @"
import base64, hashlib, sys, datetime, pathlib
p = pathlib.Path(sys.argv[1]); v = sys.argv[2]
h = base64.b64encode(hashlib.sha512(p.read_bytes()).digest()).decode()
when = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
text = (f'version: {v}\nfiles:\n  - url: {p.name}\n    sha512: {h}\n    size: {p.stat().st_size}\n'
        f'path: {p.name}\nsha512: {h}\nreleaseDate: \'{when}\'\n')
(p.parent / 'latest.yml').write_text(text, encoding='utf-8', newline='\n')
"@ $setup $version
if ($LASTEXITCODE -ne 0) { throw "latest.yml failed" }

# Full GPU zip: the same app plus the CUDA libraries, in a folder called "Local Dictation".
$full = Join-Path $root "dist\full\Local Dictation"
Remove-Item -Recurse -Force (Join-Path $root "dist\full") -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force (Split-Path $full) | Out-Null
Copy-Item $app $full -Recurse
Copy-Item $cuda (Join-Path $full "_internal\cuda") -Recurse
$zip = Join-Path $release "LocalDictation-$version-windows-full-gpu.zip"
& tar.exe -a -c -f $zip -C "dist\full" "Local Dictation"
if ($LASTEXITCODE -ne 0) { throw "zip failed" }

Get-ChildItem $release | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB)}}
