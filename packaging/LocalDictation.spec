# PyInstaller build recipe for Windows. Run through packaging/build_windows.ps1, which sets
# LD_VARIANT:
#   small  one LocalDictation.exe; GPU support downloads on first launch if there's an NVIDIA card
#   full   a folder (zipped for the release) with GPU support included in _internal/cuda
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).parent
VARIANT = os.environ.get("LD_VARIANT", "small")

datas = [(str(ROOT / "assets"), "assets")]
datas += collect_data_files("faster_whisper")          # the voice-activity model it ships
binaries = collect_dynamic_libs("ctranslate2")
binaries += collect_dynamic_libs("onnxruntime")
if VARIANT == "full":
    cuda = Path(os.environ["LD_CUDA_DIR"])              # the trimmed set the build script copies
    binaries += [(str(dll), "cuda") for dll in cuda.glob("*.dll")]

hiddenimports = collect_submodules("localdictation") + ["pyperclip", "keyboard", "sounddevice"]

# Qt pieces this app never uses, to keep the download small.
excludes = ["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.Qt3DCore",
            "PySide6.QtWebEngineCore", "PySide6.QtMultimedia", "PySide6.QtDesigner",
            "nvidia", "pytest", "IPython"]

a = Analysis([str(ROOT / "dictate.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
common = dict(name="LocalDictation", icon=str(ROOT / "assets" / "app.ico"), console=False,
              upx=False, version=str(ROOT / "packaging" / "version_info.txt"))

if VARIANT == "small":
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **common)
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **common)
    coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="LocalDictation")
