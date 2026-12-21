"""Settings in config.toml, plus the start-at-login switch (Windows and macOS)."""

import json
import os
import plistlib
import sys
import tomllib
from pathlib import Path

IS_MAC = sys.platform == "darwin"
IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS:
    import winreg

# Where things live. Running from source, models, settings, notes and logs go in the project's
# data folder (data\, kept out of git). As a packaged
# app (PyInstaller), the program's own files are read-only and unpacked next to the exe or in a
# temp folder, so settings, downloaded models and logs go to the user's own app-data folder.
FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(__file__).resolve().parent.parent
RESOURCES = Path(getattr(sys, "_MEIPASS", ROOT))            # bundled read-only files (assets)
if os.environ.get("LOCALDICTATION_HOME"):                   # tests, portable installs
    DATA = Path(os.environ["LOCALDICTATION_HOME"])
elif FROZEN and IS_MAC:
    DATA = Path.home() / "Library" / "Application Support" / "LocalDictation"
elif FROZEN:
    DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "LocalDictation"
else:
    DATA = ROOT / "data"
DATA.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = DATA / "config.toml"
APP_NAME = "LocalDictation"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
LAUNCH_AGENT = Path.home() / "Library" / "LaunchAgents" / "com.localdictation.app.plist"

DEFAULTS = {
    # MacBooks have no right Ctrl key, so Macs default to the right Option key.
    "hotkey": "right alt" if IS_MAC else "right ctrl",
    "microphone": "",
    "device": "auto",
    "gpu_model": "large-v3-turbo",
    # Only used when there's no usable GPU (Macs use the Apple GPU through MLX).
    "cpu_model": "small.en",
    "language": "en",
    "show_talk_box": True,
    "live_preview": True,
    "beeps": True,
    "min_seconds": 0.3,
    "trailing_space": True,
    "hands_free": True,
    "note_computer_audio": True,
    "noise_reduction": "off",
    "game_mode": True,
    "game_pause_dictation": False,
    "extra_games": [],
    "check_updates": True,
    "grammar": True,
    "grammar_model": "qwen2.5:3b",
    "keep_slang": True,
    "match_tone": True,
    "fix_names": True,
    "words": [],
    "replacements": {},
}

KEY_NAMES = {
    "right ctrl": "Right Ctrl", "left ctrl": "Left Ctrl", "ctrl": "Ctrl",
    "right alt": "Right Option" if IS_MAC else "Right Alt", "right shift": "Right Shift",
    "caps lock": "Caps Lock", "scroll lock": "Scroll Lock", "pause": "Pause", "insert": "Insert",
    "right cmd": "Right Command",
}


def pretty_key(name):
    """'right ctrl' -> 'Right Ctrl', 'f8' -> 'F8'."""
    return KEY_NAMES.get(name, name.upper() if len(name) <= 3 else name.title())


def load():
    """Saved settings over the defaults. Never fails: a settings file some editor saved with
    a byte-order mark still loads, and one that can't be read at all is set aside as
    config.broken.toml (so nothing is lost) and the defaults are used."""
    cfg = dict(DEFAULTS)
    if not CONFIG_PATH.exists():
        return cfg
    try:
        cfg.update(tomllib.loads(CONFIG_PATH.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        import logging
        broken = CONFIG_PATH.with_name("config.broken.toml")
        logging.getLogger("dictate").error("Settings file couldn't be read (%s); kept it as %s and "
                                           "started with default settings", e, broken.name)
        try:
            CONFIG_PATH.replace(broken)
        except OSError:
            pass
    return cfg


_TEMPLATE = """# Local Dictation settings. Most of these can be changed in the app's Settings tab.

# Key to hold while talking. Examples: "right ctrl", "right alt", "f8", "caps lock".
hotkey = {hotkey}

# Microphone name as Windows shows it. Leave empty to use the Windows default.
microphone = {microphone}

# "auto" = GPU if it works, otherwise CPU.  "cuda" = GPU only.  "cpu" = CPU only.
device = {device}
gpu_model = {gpu_model}
cpu_model = {cpu_model}

# "en" for English, or "auto" to detect the language each time.
language = {language}

# Show the floating talk box while you hold the key, and your words in it as you speak.
show_talk_box = {show_talk_box}
live_preview = {live_preview}

# Start/stop beeps.
beeps = {beeps}

# Ignore key taps shorter than this many seconds.
min_seconds = {min_seconds}

# Add a space after each dictation so back-to-back dictations don't run together.
trailing_space = {trailing_space}

# Double-tap the hotkey to keep listening without holding it; tap once more to finish.
hands_free = {hands_free}

# Shift + hotkey starts a note; press the hotkey again to stop it. Notes also record what's
# playing on this computer (a call, a video, a lecture), on Windows. Off: notes use the mic only.
note_computer_audio = {note_computer_audio}

# Clean up background noise before Whisper hears it: "off", "light" or "strong".
noise_reduction = {noise_reduction}

# Game mode: while VALORANT, Roblox or Minecraft (or a game listed below) is running, the
# grammar model is paused to free about 2 GB of graphics memory. It comes back afterwards.
game_mode = {game_mode}
# Also ignore the hotkey while a game is running.
game_pause_dictation = {game_pause_dictation}
# More games, by program name, e.g. "FortniteClient-Win64-Shipping.exe".
extra_games = {extra_games}

# Look for new versions on GitHub Releases (when installed: download and install them).
check_updates = {check_updates}

# Cleanup (the app's Cleanup tab). A small local AI model fixes grammar, punctuation and
# filler words. It uses about 2 GB of graphics memory while on.
grammar = {grammar}
grammar_model = {grammar_model}
# Leave slang like "ngl" and "lowkey" as said (false = write it out in standard English).
keep_slang = {keep_slang}
# Casual in chat apps, full sentences in Word/Outlook, exact terms in code editors.
match_tone = {match_tone}
# Spell brand, company and game names correctly (YouTube, iPhone, Valorant...).
fix_names = {fix_names}

# Names and jargon Whisper should listen for, which helps it spell them right.
words = {words}

# Fix words Whisper keeps getting wrong:  "what it hears" = "what to type"
# Matching ignores case and only replaces whole words. Example:
# "chat gpt" = "ChatGPT"
[replacements]
{replacements}"""


def _str(v):
    return json.dumps(str(v), ensure_ascii=False)   # JSON strings are valid TOML strings


def _bool(v):
    return "true" if v else "false"


def save(cfg):
    text = _TEMPLATE.format(
        hotkey=_str(cfg["hotkey"]),
        microphone=_str(cfg["microphone"]),
        device=_str(cfg["device"]),
        gpu_model=_str(cfg["gpu_model"]),
        cpu_model=_str(cfg["cpu_model"]),
        language=_str(cfg["language"]),
        show_talk_box=_bool(cfg["show_talk_box"]),
        live_preview=_bool(cfg["live_preview"]),
        beeps=_bool(cfg["beeps"]),
        min_seconds=repr(float(cfg["min_seconds"])),
        trailing_space=_bool(cfg["trailing_space"]),
        hands_free=_bool(cfg["hands_free"]),
        note_computer_audio=_bool(cfg["note_computer_audio"]),
        noise_reduction=_str(cfg["noise_reduction"]),
        game_mode=_bool(cfg["game_mode"]),
        game_pause_dictation=_bool(cfg["game_pause_dictation"]),
        extra_games="[" + ", ".join(_str(g) for g in cfg["extra_games"]) + "]",
        check_updates=_bool(cfg["check_updates"]),
        grammar=_bool(cfg["grammar"]),
        grammar_model=_str(cfg["grammar_model"]),
        keep_slang=_bool(cfg["keep_slang"]),
        match_tone=_bool(cfg["match_tone"]),
        fix_names=_bool(cfg["fix_names"]),
        words="[" + ", ".join(_str(w) for w in cfg["words"]) + "]",
        replacements="".join(f"{_str(k)} = {_str(v)}\n" for k, v in cfg["replacements"].items()),
    )
    tomllib.loads(text)                               # never write a file we can't read back
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(CONFIG_PATH)


# ------------------------------------------------------- start at login

def startup_command():
    if FROZEN:
        return f'"{sys.executable}" --tray'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return f'"{pythonw}" "{ROOT / "dictate.py"}" --tray'


def _mac_program():
    """What launchd should run: the app's own executable, or Python and the script."""
    if FROZEN:
        return [sys.executable, "--tray"]
    return [sys.executable, str(ROOT / "dictate.py"), "--tray"]


def startup_enabled():
    if IS_MAC:
        return LAUNCH_AGENT.exists()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
        return True
    except FileNotFoundError:
        return False


def set_startup(on):
    if IS_MAC:
        # A per-user LaunchAgent: macOS starts it at login, no admin rights needed.
        if on:
            LAUNCH_AGENT.parent.mkdir(parents=True, exist_ok=True)
            LAUNCH_AGENT.write_bytes(plistlib.dumps({
                "Label": "com.localdictation.app", "ProgramArguments": _mac_program(),
                "RunAtLoad": True, "ProcessType": "Interactive"}))
        else:
            LAUNCH_AGENT.unlink(missing_ok=True)
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, startup_command())
        else:
            try:
                winreg.DeleteValue(k, APP_NAME)
            except FileNotFoundError:
                pass
