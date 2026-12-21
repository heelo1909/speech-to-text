"""Whisper: load it on the fastest hardware this computer has, and turn audio into words.

Two engines sit behind one small interface (a "runner" with text(audio, ...)):
  - faster-whisper (CTranslate2) on an NVIDIA GPU with CUDA, or on any CPU
  - MLX Whisper on an Apple Silicon GPU (M1 to M4), via Apple's MLX framework
The rest of the app never needs to know which one is running.
"""

import logging
import os
import sys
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


# Apple GPU versions of the same models, converted for MLX by the mlx-community project.
MLX_REPOS = {"large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
             "large-v3": "mlx-community/whisper-large-v3-mlx"}


def _language(cfg):
    return None if cfg["language"] in ("", "auto") else cfg["language"]


class FasterWhisperRunner:
    """CTranslate2 Whisper on CUDA or the CPU."""

    def __init__(self, model):
        self.model = model

    def text(self, audio, language, quick, hotwords):
        segments, _ = self.model.transcribe(
            audio, language=language, beam_size=1 if quick else 5,
            vad_filter=True,                      # trim silence; stops made-up text
            condition_on_previous_text=False, hotwords=hotwords)
        return " ".join(s.text.strip() for s in segments).strip()


class MLXRunner:
    """Whisper on the Apple GPU. MLX Whisper has no built-in silence trimming, so the same
    voice-activity model faster-whisper uses cuts the silence out first (silence is where
    Whisper invents words). It decodes greedily; hotwords become the initial prompt."""

    def __init__(self, path):
        self.path = str(path)

    def text(self, audio, language, quick, hotwords):
        import mlx_whisper
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        spans = get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=500))
        if not spans:
            return ""
        speech = np.concatenate([audio[s["start"]:s["end"]] for s in spans]).astype(np.float32)
        result = mlx_whisper.transcribe(
            speech, path_or_hf_repo=self.path, language=language, temperature=0.0,
            condition_on_previous_text=False, initial_prompt=hotwords, verbose=None)
        return (result.get("text") or "").strip()


def _load_mlx(cfg):
    """Load the MLX model on the Apple GPU. Raises if this Mac can't."""
    from huggingface_hub import snapshot_download
    import mlx_whisper

    repo = MLX_REPOS.get(cfg["gpu_model"], MLX_REPOS["large-v3-turbo"])
    t = time.perf_counter()
    path = snapshot_download(repo, cache_dir=str(MODELS_DIR))
    runner = MLXRunner(path)
    # Run once so the model is loaded and the GPU kernels are compiled now, not on first use.
    mlx_whisper.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), path_or_hf_repo=runner.path,
                           language=_language(cfg), temperature=0.0, verbose=None)
    log.info("%s loaded on the Apple GPU in %.1fs", repo, time.perf_counter() - t)
    return runner, "Apple GPU"


def load_model(cfg):
    """Load Whisper per cfg["device"]; returns (runner, "GPU", "Apple GPU" or "CPU")."""
    from faster_whisper import WhisperModel

    warmup = np.zeros(SAMPLE_RATE, dtype=np.float32)   # 1 s of silence
    if sys.platform == "darwin" and cfg["device"] in ("auto", "mlx"):
        try:
            return _load_mlx(cfg)
        except Exception as e:  # noqa: BLE001 - no MLX, or no usable Metal GPU
            if cfg["device"] == "mlx":
                raise
            log.warning("Apple GPU load failed (%s); falling back to CPU", e)
    if sys.platform != "darwin" and cfg["device"] in ("auto", "cuda"):
        try:
            add_cuda_dlls()
            t = time.perf_counter()
            # int8 weights with float16 maths: about 40% less graphics memory than float16,
            # with practically the same accuracy.
            model = WhisperModel(cfg["gpu_model"], device="cuda", compute_type="int8_float16",
                                 download_root=str(MODELS_DIR))
            # Run once so CUDA kernels actually execute now rather than on first use.
            list(model.transcribe(warmup, language=_language(cfg))[0])
            log.info("%s loaded on GPU in %.1fs", cfg["gpu_model"], time.perf_counter() - t)
            return FasterWhisperRunner(model), "GPU"
        except Exception as e:  # noqa: BLE001 - any CUDA problem means fall back
            if cfg["device"] == "cuda":
                raise
            log.warning("GPU load failed (%s); falling back to CPU", e)
    t = time.perf_counter()
    model = WhisperModel(cfg["cpu_model"], device="cpu", compute_type="int8",
                         cpu_threads=min(8, os.cpu_count() or 4), download_root=str(MODELS_DIR))
    log.info("%s loaded on CPU in %.1fs", cfg["cpu_model"], time.perf_counter() - t)
    return FasterWhisperRunner(model), "CPU"


class Speech:
    """The loaded Whisper runner. Safe to call from several threads: one transcription at a time."""

    def __init__(self, load=load_model):
        self._load = load
        self.model = None                      # the runner
        self.where = ""                        # "GPU", "Apple GPU" or "CPU"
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
            return self.model.text(audio, _language(cfg), quick, hotwords)
        finally:
            self._lock.release()
