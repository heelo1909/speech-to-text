"""Whisper: load it on the GPU (or CPU), and turn audio into words."""

import logging
import os
import threading
import time
from pathlib import Path

import numpy as np

from ..config import DATA, RESOURCES
from . import denoise
from .audio import SAMPLE_RATE

log = logging.getLogger("dictate")
MODELS_DIR = DATA / "models"
CUDA_DIR = DATA / "cuda"          # GPU libraries the small download fetches on first run


def cuda_dirs():
    """Folders that may hold the cuBLAS/cuDNN DLLs: bundled with the full download, fetched
    by the small one, or pip-installed when running from source."""
    import site
    dirs = [RESOURCES / "cuda", CUDA_DIR]
    try:
        for sp in site.getsitepackages():
            dirs += [Path(sp) / "nvidia" / sub / "bin" for sub in ("cublas", "cudnn", "cuda_nvrtc")]
    except AttributeError:                       # frozen apps have no site-packages
        pass
    return [d for d in dirs if d.is_dir() and any(d.glob("*.dll"))]


def add_cuda_dlls():
    """Make the cuBLAS/cuDNN DLLs findable by CTranslate2."""
    if not hasattr(os, "add_dll_directory"):     # not Windows: no CUDA here
        return
    for d in cuda_dirs():
        os.add_dll_directory(str(d))
        os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]


def load_model(cfg):
    """Load Whisper per cfg["device"]; returns (model, "GPU" or "CPU")."""
    from faster_whisper import WhisperModel

    warmup = np.zeros(SAMPLE_RATE, dtype=np.float32)   # 1 s of silence
    language = None if cfg["language"] in ("", "auto") else cfg["language"]
    if cfg["device"] in ("auto", "cuda"):
        try:
            add_cuda_dlls()
            t = time.perf_counter()
            # int8 weights with float16 maths: about 40% less graphics memory than float16,
            # with practically the same accuracy.
            model = WhisperModel(cfg["gpu_model"], device="cuda", compute_type="int8_float16",
                                 download_root=str(MODELS_DIR))
            # Run once so CUDA kernels actually execute now rather than on first use.
            list(model.transcribe(warmup, language=language)[0])
            log.info("%s loaded on GPU in %.1fs", cfg["gpu_model"], time.perf_counter() - t)
            return model, "GPU"
        except Exception as e:  # noqa: BLE001 - any CUDA problem means fall back
            if cfg["device"] == "cuda":
                raise
            log.warning("GPU load failed (%s); falling back to CPU", e)
    t = time.perf_counter()
    model = WhisperModel(cfg["cpu_model"], device="cpu", compute_type="int8",
                         cpu_threads=4, download_root=str(MODELS_DIR))
    log.info("%s loaded on CPU in %.1fs", cfg["cpu_model"], time.perf_counter() - t)
    return model, "CPU"


class Speech:
    """The loaded Whisper model. Safe to call from several threads: one transcription at a time."""

    def __init__(self, load=load_model):
        self._load = load
        self.model = None
        self.where = ""                        # "GPU" or "CPU"
        self._lock = threading.Lock()

    @property
    def loaded(self):
        return self.model is not None

    def load(self, cfg):
        """Blocking. Load (or swap to) the model the settings ask for."""
        with self._lock:
            self.model = None                  # let the old one go before loading the next
            self.model, self.where = self._load(cfg)
        return self.where

    def transcribe(self, audio, cfg, hotwords=None, quick=False):
        """Words in the audio. quick=True is for live previews: it gives up at once if a
        final transcription is running, and returns None."""
        if not self._lock.acquire(blocking=not quick):
            return None
        try:
            if self.model is None:
                return None
            audio = denoise.reduce_noise(audio, cfg["noise_reduction"])
            segments, _ = self.model.transcribe(
                audio,
                language=None if cfg["language"] in ("", "auto") else cfg["language"],
                beam_size=1 if quick else 5,
                vad_filter=True,                  # trim silence; stops made-up text
                condition_on_previous_text=False,
                hotwords=hotwords,
            )
            return " ".join(s.text.strip() for s in segments).strip()
        finally:
            self._lock.release()
