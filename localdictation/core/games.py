"""Spot a running game, so game mode can free graphics memory while you play."""

import ctypes
from ctypes import wintypes
from pathlib import Path

# Built-in games: name people see -> program names (no .exe), lower case.
KNOWN_GAMES = {
    "VALORANT": {"valorant-win64-shipping"},
    "Roblox": {"robloxplayerbeta"},
    "Minecraft": {"minecraft.windows", "minecraft"},
}
# Minecraft Java Edition runs inside javaw.exe, which other Java programs use too, so it
# only counts when one of its windows is titled "Minecraft…".
JAVA = {"javaw", "java"}

_kernel32 = ctypes.WinDLL("kernel32")
_user32 = ctypes.WinDLL("user32")


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


_kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
_kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


def running_programs():
    """{lower-case program name without .exe: [process ids]} for everything running."""
    snap = _kernel32.CreateToolhelp32Snapshot(0x2, 0)          # TH32CS_SNAPPROCESS
    if snap in (None, wintypes.HANDLE(-1).value):
        return {}
    found = {}
    try:
        entry = _ProcessEntry()
        entry.dwSize = ctypes.sizeof(entry)
        ok = _kernel32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            found.setdefault(Path(entry.szExeFile).stem.lower(), []).append(entry.th32ProcessID)
            ok = _kernel32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        _kernel32.CloseHandle(snap)
    return found


def _window_titles(pids):
    pids, titles = set(pids), []

    def visit(hwnd, _):
        if _user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                buf = ctypes.create_unicode_buffer(256)
                _user32.GetWindowTextW(hwnd, buf, 256)
                titles.append(buf.value)
        return True
    _user32.EnumWindows(_ENUM_PROC(visit), 0)
    return titles


def running_game(extra=()):
    """Name of a running game, or ''. extra: more program names from Settings."""
    programs = running_programs()
    for name, exes in KNOWN_GAMES.items():
        if exes & programs.keys():
            return name
    java = [pid for exe in JAVA & programs.keys() for pid in programs[exe]]
    if java and any(t.startswith("Minecraft") for t in _window_titles(java)):
        return "Minecraft"
    for exe in extra:
        stem = Path(exe.strip()).stem
        if stem and stem.lower() in programs:
            return stem
    return ""
