"""One-time downloads for the packaged app: GPU support and the grammar model's runtime.

The small download leaves out NVIDIA's GPU libraries (about 1 GB). On a PC with an NVIDIA
card, they're fetched once from NVIDIA's packages on PyPI, keeping only the six files Whisper
needs. The grammar model's runtime (Ollama) is fetched the first time grammar fixing is set up.
Everything goes into the user's app-data folder, and partial downloads never count as done.
"""

import ctypes
import json
import logging
import shutil
import sys
import tarfile
import ssl
import urllib.request
import zipfile
from pathlib import Path

from ..config import DATA

log = logging.getLogger("dictate")

# The only CUDA libraries Whisper (CTranslate2) needs here; tested on an RTX 5060.
CUDA_DLLS = {"cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll", "cudnn_ops64_9.dll",
             "cudnn_cnn64_9.dll", "cudnn_graph64_9.dll"}
CUDA_WHEELS = [("nvidia-cublas-cu12", "12.9.2.10"), ("nvidia-cudnn-cu12", "9.29.0.40")]
OLLAMA_VERSION = "v0.40.25"
IS_MAC = sys.platform == "darwin"
OLLAMA_URL = (f"https://github.com/ollama/ollama/releases/download/{OLLAMA_VERSION}/"
              + ("ollama-darwin.tgz" if IS_MAC else "ollama-windows-amd64.zip"))
OLLAMA_BINARY = "ollama" if IS_MAC else "ollama.exe"
USER_AGENT = "LocalDictation"
WORK = DATA / "downloads"


def nvidia_gpu_present():
    """True if an NVIDIA driver is installed (its CUDA driver DLL loads). Never on a Mac."""
    if sys.platform != "win32":
        return False
    try:
        ctypes.WinDLL("nvcuda.dll")
        return True
    except OSError:
        return False


def ssl_context():
    """HTTPS checks using certifi's certificate list. Python on a Mac doesn't use the
    system's certificates, so without this every download and update check there failed
    with CERTIFICATE_VERIFY_FAILED."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except (ImportError, OSError):
        return ssl.create_default_context()


def download(url, dest, progress=lambda done, total: None):
    """Stream url to dest, via a .part file so an interrupted download is never mistaken
    for a finished one. progress(bytes_done, bytes_total) is called as it goes."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60, context=ssl_context()) as resp, open(part, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            out.write(chunk)
            done += len(chunk)
            progress(done, total)
    if total and done != total:
        part.unlink(missing_ok=True)
        raise OSError(f"Download stopped early ({done} of {total} bytes)")
    part.replace(dest)
    return dest


def _wheel_url(package, version):
    """URL of the Windows 64-bit wheel for package==version, from PyPI's JSON API."""
    req = urllib.request.Request(f"https://pypi.org/pypi/{package}/{version}/json",
                                 headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30, context=ssl_context()) as resp:
        files = json.load(resp)["urls"]
    for f in files:
        if f["filename"].endswith("win_amd64.whl"):
            return f["url"], f["size"]
    raise OSError(f"No Windows download of {package} {version} on PyPI")


def fetch_gpu_support(target, say=lambda words: None):
    """Download NVIDIA's GPU libraries and keep only the ones Whisper needs, in target."""
    target = Path(target)
    staging = target.with_name(target.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    plan = [(pkg, ver, *_wheel_url(pkg, ver)) for pkg, ver in CUDA_WHEELS]
    grand = sum(size for *_, size in plan)
    before = 0
    for pkg, ver, url, size in plan:
        wheel = WORK / url.rsplit("/", 1)[-1]

        def report(done, _total, base=before):
            say(f"Getting GPU support: {100 * (base + done) // grand}% of {grand / 1e9:.1f} GB")
        download(url, wheel, report)
        with zipfile.ZipFile(wheel) as z:
            for name in z.namelist():
                if Path(name).name in CUDA_DLLS:
                    with z.open(name) as src, open(staging / Path(name).name, "wb") as dst:
                        shutil.copyfileobj(src, dst, 1 << 20)
        wheel.unlink(missing_ok=True)
        before += size
    missing = CUDA_DLLS - {p.name for p in staging.iterdir()}
    if missing:
        raise OSError(f"GPU download was missing {', '.join(sorted(missing))}")
    shutil.rmtree(target, ignore_errors=True)
    staging.replace(target)
    log.info("GPU support downloaded into %s", target)


def fetch_grammar_runtime(target, say=lambda words: None):
    """Download and unpack Ollama (which runs the grammar model) into target."""
    target = Path(target)
    archive = WORK / OLLAMA_URL.rsplit("/", 1)[-1]

    def report(done, total):
        if total:
            say(f"Downloading the grammar model's runtime: {100 * done // total}% of "
                f"{total / 1e9:.1f} GB")
    download(OLLAMA_URL, archive, report)
    say("Unpacking the grammar model's runtime")
    staging = target.with_name(target.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    if archive.suffix == ".tgz":
        with tarfile.open(archive) as t:
            t.extractall(staging, filter="data")
    else:
        with zipfile.ZipFile(archive) as z:
            z.extractall(staging)
    archive.unlink(missing_ok=True)
    found = next(staging.rglob(OLLAMA_BINARY), None)
    if found is None:
        raise OSError(f"The grammar runtime download didn't contain {OLLAMA_BINARY}")
    if found.parent != staging:                      # some archives nest it in a folder
        for item in found.parent.iterdir():
            item.replace(staging / item.name)
    (staging / OLLAMA_BINARY).chmod(0o755)
    shutil.rmtree(target, ignore_errors=True)
    staging.replace(target)
    log.info("Grammar runtime downloaded into %s", target)
