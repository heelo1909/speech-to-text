"""Getting text into the app you're using: which app has focus, and pasting into it."""

import ctypes
import time
from ctypes import wintypes
from pathlib import Path

_user32 = ctypes.WinDLL("user32")
_kernel32 = ctypes.WinDLL("kernel32")
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_kernel32.OpenProcess.restype = wintypes.HANDLE
_kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                 ctypes.POINTER(wintypes.DWORD)]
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
    """Paste via the clipboard, then put the user's clipboard back."""
    import keyboard
    import pyperclip

    try:
        old = pyperclip.paste()
    except Exception:  # noqa: BLE001 - clipboard held by another app / non-text
        old = None
    pyperclip.copy(text)
    time.sleep(0.03)
    keyboard.send("ctrl+v")
    time.sleep(0.25)                      # let the target app read the clipboard
    if old is not None:
        pyperclip.copy(old)
