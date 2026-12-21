# PyInstaller recipe for the speech engine the Electron app runs (dictate.py --server).
# It has no windows: it talks JSON over stdin/stdout, so it's a console program (Electron
# starts it hidden). Variants, from LD_VARIANT:
#   small  no GPU libraries; on an NVIDIA PC they download on first run
#   full   the same; the build script then adds NVIDIA's six CUDA libraries in _internal/cuda
# On a Mac it includes MLX for the Apple GPU instead.
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).parent
VARIANT = os.environ.get("LD_VARIANT", "small")
MAC = sys.platform == "darwin"

datas = collect_data_files("faster_whisper")              # the voice-activity model it ships
binaries = collect_dynamic_libs("ctranslate2") + collect_dynamic_libs("onnxruntime")
hiddenimports = (collect_submodules("localdictation.core")
                 + ["localdictation.server", "localdictation.config", "pyperclip", "sounddevice"])
if MAC:
    datas += collect_data_files("mlx") + collect_data_files("mlx_whisper") + collect_data_files("tiktoken")
    binaries += collect_dynamic_libs("mlx") + collect_dynamic_libs("hf_xet")
    hiddenimports += (collect_submodules("mlx") + collect_submodules("mlx_whisper")
                      + collect_submodules("tiktoken_ext") + collect_submodules("pynput")
                      + ["AppKit", "Quartz", "hf_xet"])
else:
    hiddenimports += ["keyboard", "pyaudiowpatch"]
    # The "full" variant's CUDA libraries are copied into _internal/cuda by the build script
    # after this runs. Listing them here would make PyInstaller also copy their dependencies
    # into _internal itself: about 820 MB of duplicates.

# The engine needs only Qt's core (signals and an event loop): leave out everything visual,
# and the old Qt windows.
excludes = ["tkinter", "localdictation.ui", "localdictation.app", "PySide6.QtGui", "PySide6.QtWidgets",
            "PySide6.QtNetwork", "PySide6.QtSvg", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf",
            "PySide6.QtOpenGL", "PySide6.QtDBus", "nvidia", "pytest", "IPython", "torch"]
if MAC:
    excludes += ["keyboard", "winsound"]

a = Analysis([str(ROOT / "dictate.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LocalDictationEngine", console=True,
          upx=False, **({"target_arch": "arm64"} if MAC else {}))
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="engine")
