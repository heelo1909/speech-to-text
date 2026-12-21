"""Spot a running game, so game mode can free graphics memory while you play."""

import ctypes
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

# Built-in games: name people see -> program names (no .exe), lower case.
KNOWN_GAMES = {
    "VALORANT": {"valorant-win64-shipping"},
    "Roblox": {"robloxplayerbeta", "robloxplayer"},          # Windows, macOS
    "Minecraft": {"minecraft.windows", "minecraft"},
}
# Minecraft Java Edition runs inside javaw.exe, which other Java programs use too, so it
# only counts when one of its windows is titled "Minecraft…".
JAVA = {"javaw", "java"}

if IS_WINDOWS:
    from ctypes import wintypes
    _kernel32 = ctypes.WinDLL("kernel32")
    _user32 = ctypes.WinDLL("user32")
else:                                    # placeholders so the class below still defines
    from ctypes import c_uint32 as _u32
    wintypes = type("wintypes", (), {"DWORD": _u32, "HANDLE": ctypes.c_void_p,
                                     "BOOL": ctypes.c_int, "HWND": ctypes.c_void_p,
                                     "LPARAM": ctypes.c_long})


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


if IS_WINDOWS:
    _kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
    _kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    _user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


def running_programs():
    """{lower-case program name without .exe: [process ids]} for everything running."""
    if not IS_WINDOWS:
        return _running_programs_unix()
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


def _running_programs_unix():
    found = {}
    try:
        out = subprocess.run(["ps", "-axo", "pid=,comm="], capture_output=True, text=True,
                             timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return found
    for line in out.splitlines():
        pid, _, comm = line.strip().partition(" ")
        if pid.isdigit() and comm:
            found.setdefault(Path(comm.strip()).name.lower(), []).append(int(pid))
    return found


def _java_is_minecraft(pids):
    """Minecraft Java Edition shows in a java process; on Windows its window title says so,
    on a Mac its command line does."""
    if IS_WINDOWS:
        return any(t.startswith("Minecraft") for t in _window_titles(pids))
    for pid in pids:
        try:
            args = subprocess.run(["ps", "-o", "args=", "-p", str(pid)], capture_output=True,
                                  text=True, timeout=5).stdout.lower()
        except (OSError, subprocess.SubprocessError):
            continue
        if "minecraft" in args:
            return True
    return False


def running_game(extra=()):
    """Name of a running game, or ''. extra: more program names from Settings."""
    programs = running_programs()
    for name, exes in KNOWN_GAMES.items():
        if exes & programs.keys():
            return name
    java = [pid for exe in JAVA & programs.keys() for pid in programs[exe]]
    if java and _java_is_minecraft(java):
        return "Minecraft"
    for exe in extra:
        stem = Path(exe.strip()).stem
        if stem and stem.lower() in programs:
            return stem
    return ""
