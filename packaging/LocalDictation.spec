# PyInstaller build recipe for Windows. Run through packaging/build_windows.ps1, which sets
# LD_VARIANT. Both variants are a LocalDictation folder (LocalDictation.exe + _internal):
#   small  goes into the setup program; GPU support downloads on first launch on NVIDIA PCs
#   full   zipped for the release; the build script adds the CUDA libraries to _internal/cuda
#          afterwards (listing them here would make PyInstaller copy their dependencies twice)
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).parent

datas = [(str(ROOT / "assets"), "assets")]
datas += collect_data_files("faster_whisper")          # the voice-activity model it ships
binaries = collect_dynamic_libs("ctranslate2") + collect_dynamic_libs("onnxruntime")
hiddenimports = (collect_submodules("localdictation")
                 + ["pyperclip", "keyboard", "sounddevice", "pyaudiowpatch"])

# Qt pieces this app never uses, to keep the download small.
excludes = ["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.Qt3DCore",
            "PySide6.QtWebEngineCore", "PySide6.QtMultimedia", "PySide6.QtDesigner",
            "nvidia", "pytest", "IPython"]

a = Analysis([str(ROOT / "dictate.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LocalDictation",
          icon=str(ROOT / "assets" / "app.ico"), console=False, upx=False,
          version=str(ROOT / "packaging" / "version_info.txt"))
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="LocalDictation")
