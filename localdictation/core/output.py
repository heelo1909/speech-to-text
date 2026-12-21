"""Getting text into the app you're using: which app has focus, pasting into it, and the
start/stop beeps. Windows and macOS each get their own small implementation below."""

import ctypes
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

log = logging.getLogger("dictate")
IS_MAC = sys.platform == "darwin"


def _paste_clipboard(text, press_paste):
    """Paste via the clipboard, then put the user's clipboard back."""
    import pyperclip

    try:
        old = pyperclip.paste()
    except Exception:  # noqa: BLE001 - clipboard held by another app / non-text
        old = None
    pyperclip.copy(text)
    time.sleep(0.03)
    press_paste()
    time.sleep(0.25)                      # let the target app read the clipboard
    if old is not None:
        pyperclip.copy(old)


if IS_MAC:
    # ------------------------------------------------------------------ macOS
    # Pressing Cmd+V for you needs the Accessibility permission (System Settings >
    # Privacy & Security > Accessibility); macOS asks the first time.

    def foreground_app():
        """Name of the frontmost app, lower case (e.g. 'discord'), or ''."""
        try:
            from AppKit import NSWorkspace
            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            return (app.localizedName() or "").lower() if app else ""
        except Exception:  # noqa: BLE001 - AppKit missing or not allowed
            return ""

    def _press_cmd_v():
        from pynput.keyboard import Controller, Key
        kb = Controller()
        with kb.pressed(Key.cmd):
            kb.press("v")
            kb.release("v")

    def paste_text(text):
        _paste_clipboard(text, _press_cmd_v)

    # Frequencies the app asks for, mapped to built-in macOS sounds.
    _SOUNDS = {880: "Tink", 520: "Pop", 330: "Bottle", 250: "Basso"}

    def beep(freq, ms=70):
        name = _SOUNDS.get(freq, "Tink")
        def play():
            try:
                subprocess.run(["afplay", "-v", "0.5", f"/System/Library/Sounds/{name}.aiff"],
                               timeout=3, capture_output=True)
            except (OSError, subprocess.SubprocessError):
                pass
        threading.Thread(target=play, daemon=True).start()

else:
    # ---------------------------------------------------------------- Windows
    import winsound
    from ctypes import wintypes

    _user32 = ctypes.WinDLL("user32")
    _kernel32 = ctypes.WinDLL("kernel32")
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                     wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def foreground_app():
        """Program name (no .exe) of the app that has keyboard focus, or ''."""
        hwnd = _user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = _kernel32.OpenProcess(0x1000, False, pid.value)   # QUERY_LIMITED_INFORMATION
        if not handle:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(400)
            size = wintypes.DWORD(400)
            if _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return Path(buf.value).stem
            return ""
        finally:
            _kernel32.CloseHandle(handle)

    def paste_text(text):
        import keyboard
        _paste_clipboard(text, lambda: keyboard.send("ctrl+v"))

    def beep(freq, ms=70):
        threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()
