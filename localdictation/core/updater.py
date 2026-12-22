"""Updates from GitHub Releases.

The installed Windows app (the one the setup program put in your user folder) downloads a new
version in the background, checks it against the SHA-512 listed in the release's latest.yml,
and installs it when you restart or quit. Everything else (running from source, the full GPU
zip, a Mac) only checks, and offers to open the download page.

States sent to the UI: idle, checking, none, available, downloading, ready, error.
"""

import base64
import hashlib
import json
import logging
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from .. import __version__
from ..config import DATA
from .downloads import ssl_context

log = logging.getLogger("dictate")

REPO = "heelo1909/speech-to-text"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
FIRST_CHECK = 20               # seconds after starting
CHECK_EVERY = 6 * 60 * 60      # then every six hours
UNINSTALLER = "Uninstall Local Dictation.exe"
HEADERS = {"User-Agent": "LocalDictation-updater", "Accept": "application/vnd.github+json"}


def version_tuple(v):
    parts = []
    for bit in str(v).lstrip("vV").split("."):
        digits = "".join(ch for ch in bit if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts + [0] * (3 - len(parts)))


def newer(candidate, current=__version__):
    return version_tuple(candidate) > version_tuple(current)


def installed():
    """True for the copy the Windows setup program installed (it can replace itself)."""
    if os.environ.get("LD_UPDATE_FEED"):
        return True
    return (sys.platform == "win32" and getattr(sys, "frozen", False)
            and (Path(sys.executable).parent / UNINSTALLER).exists())


def parse_latest_yml(text):
    """The few fields we need from electron-builder style latest.yml (no YAML library needed)."""
    out = {}
    for line in text.splitlines():
        line = line.strip()
        for key in ("version", "path", "sha512", "size"):
            if line.startswith(f"{key}:") and key not in out:
                out[key] = line.split(":", 1)[1].strip().strip("'\"")
    return out


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(req, timeout=timeout, context=ssl_context())


class Updater(QObject):
    status = Signal(dict)       # {state, version, percent, error}

    def __init__(self, feed=None):
        super().__init__()
        self.feed = feed if feed is not None else os.environ.get("LD_UPDATE_FEED", "")
        self.can_install = installed()
        self.enabled = False
        self.state = {"state": "idle", "version": "", "percent": 0, "error": "",
                      "current": __version__, "can_install": self.can_install}
        self.setup_file = None
        self.page = PAGE
        self._busy = threading.Lock()
        self._timer = None

    # ---------------------------------------------------------------- schedule
    def set_enabled(self, on):
        """Automatic checks on or off (the setting). Manual checks always work."""
        self.enabled = bool(on)
        if self.enabled and self._timer is None:
            self._timer = threading.Thread(target=self._loop, daemon=True, name="updates")
            self._timer.start()

    def _loop(self):
        time.sleep(FIRST_CHECK)
        while True:
            if self.enabled and self.state["state"] not in ("downloading", "ready"):
                self._check(manual=False)
            time.sleep(CHECK_EVERY)

    def check(self):
        """The Check for updates button."""
        threading.Thread(target=self._check, args=(True,), daemon=True, name="update-check").start()

    # ------------------------------------------------------------------ checks
    def _send(self, **changes):
        self.state = dict(self.state, **changes)
        self.status.emit(dict(self.state))

    def _latest(self):
        """(version, latest.yml text or None, page url)."""
        if self.feed:
            text = _get(self.feed.rstrip("/") + "/latest.yml").read().decode("utf-8")
            return parse_latest_yml(text).get("version", ""), text, self.feed
        data = json.load(_get(API))
        version = data.get("tag_name", "").lstrip("vV")
        yml = next((a["browser_download_url"] for a in data.get("assets", [])
                    if a.get("name") == "latest.yml"), None)
        text = _get(yml).read().decode("utf-8") if yml and self.can_install else None
        return version, text, data.get("html_url") or PAGE

    def _check(self, manual):
        if not self._busy.acquire(blocking=False):
            return
        try:
            if self.state["state"] == "ready":
                self._send()
                return
            self._send(state="checking", error="")
            try:
                version, yml, self.page = self._latest()
            except Exception as e:  # noqa: BLE001 - offline, rate limited...
                log.warning("Update check failed: %s", e)
                self._send(state="error" if manual else "idle",
                           error="Couldn't reach GitHub. Check your internet connection.")
                return
            if not version or not newer(version):
                self._send(state="none", version=version)
                return
            log.info("Update available: %s (this is %s)", version, __version__)
            if not (self.can_install and yml):
                self._send(state="available", version=version)
                return
            self._download(version, yml)
        finally:
            self._busy.release()

    def _download(self, version, yml):
        info = parse_latest_yml(yml)
        if not info.get("path") or not info.get("sha512"):
            self._send(state="available", version=version)
            return
        base = self.feed.rstrip("/") if self.feed else f"https://github.com/{REPO}/releases/download/v{version}"
        url = f"{base}/{info['path']}"
        folder = DATA / "updates"
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.exe"):
            try:
                old.unlink()
            except OSError:
                pass
        target = folder / info["path"]
        part = target.with_suffix(".part")
        self._send(state="downloading", version=version, percent=0)
        digest = hashlib.sha512()
        try:
            with _get(url, timeout=60) as resp, open(part, "wb") as out:
                total = int(resp.headers.get("Content-Length") or info.get("size") or 0)
                done, last = 0, -1
                while chunk := resp.read(1 << 20):
                    out.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    pct = int(done * 100 / total) if total else 0
                    if pct != last:
                        last = pct
                        self._send(percent=pct)
        except Exception as e:  # noqa: BLE001
            log.warning("Update download failed: %s", e)
            part.unlink(missing_ok=True)
            self._send(state="error", error="The download didn't finish. It'll try again later.")
            return
        if base64.b64encode(digest.digest()).decode() != info["sha512"]:
            log.error("Update %s failed its checksum; deleted", version)
            part.unlink(missing_ok=True)
            self._send(state="error", error="The download was damaged, so it was thrown away.")
            return
        part.replace(target)
        self.setup_file = target
        log.info("Update %s downloaded and verified", version)
        self._send(state="ready", percent=100)

    # ----------------------------------------------------------------- install
    def install(self, run_after=True):
        """Start the downloaded setup program silently; the caller quits the app right after.
        The setup program waits for this app to close, installs, and (run_after) opens it."""
        if not self.setup_file or not self.setup_file.exists():
            return False
        args = [str(self.setup_file), "/S", "--updated"] + (["--force-run"] if run_after else [])
        log.info("Installing update: %s", " ".join(args))
        flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0   # detached, new group
        subprocess.Popen(args, creationflags=flags, close_fds=True)
        return True
