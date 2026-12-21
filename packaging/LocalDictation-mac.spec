# PyInstaller build recipe for macOS (Apple Silicon). Run through packaging/build_mac.sh.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT = Path(SPECPATH).parent
VERSION = (ROOT / "localdictation" / "__init__.py").read_text().split('"')[-2]

datas = [(str(ROOT / "assets"), "assets")]
datas += collect_data_files("faster_whisper")          # the voice-activity model it ships
# MLX runs Whisper on the Apple GPU: its compiled GPU kernels (mlx.metallib) and the
# tokenizer and mel-filter files mlx_whisper reads at run time must come along.
datas += collect_data_files("mlx") + collect_data_files("mlx_whisper") + collect_data_files("tiktoken")
binaries = (collect_dynamic_libs("ctranslate2") + collect_dynamic_libs("onnxruntime")
            + collect_dynamic_libs("mlx") + collect_dynamic_libs("hf_xet"))   # fast model downloads
hiddenimports = (collect_submodules("localdictation") + collect_submodules("pynput")
                 + collect_submodules("mlx") + collect_submodules("mlx_whisper")
                 + collect_submodules("tiktoken_ext")
                 + ["pyperclip", "sounddevice", "AppKit", "Quartz", "mlx.core", "hf_xet"])
excludes = ["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.Qt3DCore",
            "PySide6.QtWebEngineCore", "PySide6.QtMultimedia", "PySide6.QtDesigner",
            "keyboard", "winsound", "pytest", "IPython",
            "torch"]                                   # mlx_whisper only needs it to convert models

a = Analysis([str(ROOT / "dictate.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas,
             hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LocalDictation", console=False,
          upx=False, target_arch="arm64")
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="LocalDictation")
app = BUNDLE(
    coll,
    name="Local Dictation.app",
    icon=str(ROOT / "assets" / "app.png"),
    bundle_identifier="com.localdictation.app",
    version=VERSION,
    info_plist={
        "CFBundleDisplayName": "Local Dictation",
        "CFBundleShortVersionString": VERSION,
        "LSMinimumSystemVersion": "13.0",
        "NSHighResolutionCapable": True,
        # macOS shows this when it asks for the microphone.
        "NSMicrophoneUsageDescription":
            "Local Dictation listens while you hold your hotkey, and turns your speech into "
            "text on this Mac. Nothing you say leaves your computer.",
    },
)
