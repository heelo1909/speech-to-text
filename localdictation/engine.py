"""Speech engine: hotkey, microphone, Whisper and pasting.

Runs on background threads and reports to the UI through Qt signals, which Qt
delivers safely on the UI thread.
"""

import ctypes
import logging
import math
import os
import queue
import re
import threading
import time
import winsound
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from . import places, vocab
from .cleanup import Cleaner
from .config import ROOT

log = logging.getLogger("dictate")

SAMPLE_RATE = 16000          # what Whisper expects
BLOCK = 512                  # 32 ms of audio per mic callback, so ~31 level updates a second
PREVIEW_EVERY = 0.7          # seconds between live previews while the key is held
MODELS_DIR = ROOT / "models"


# ------------------------------------------------------------------ model

def add_cuda_dlls():
    """Make the pip-installed cuBLAS/cuDNN DLLs findable by CTranslate2."""
    import site
    for sp in site.getsitepackages():
        for sub in ("nvidia/cublas/bin", "nvidia/cudnn/bin", "nvidia/cuda_nvrtc/bin"):
            d = Path(sp) / sub
            if d.is_dir():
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


# ------------------------------------------------------------- microphone

def list_microphones():
    """Full names of input devices (WASAPI names aren't cut off at 31 characters)."""
    import sounddevice as sd
    names = []
    for d in sd.query_devices():
        api = sd.query_hostapis(d["hostapi"])["name"]
        if "WASAPI" in api and d["max_input_channels"] > 0 and d["name"] not in names:
            names.append(d["name"])
    return names


def open_input_stream(name, callback):
    import sounddevice as sd
    kwargs = dict(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                  blocksize=BLOCK, callback=callback)
    if name:
        for i, d in enumerate(sd.query_devices()):
            api = sd.query_hostapis(d["hostapi"])["name"]
            if d["name"] == name and "WASAPI" in api and d["max_input_channels"] > 0:
                return sd.InputStream(device=i, extra_settings=sd.WasapiSettings(auto_convert=True),
                                      **kwargs)
        log.warning("Microphone %r not found; using the Windows default", name)
    return sd.InputStream(**kwargs)


def level_of(block):
    """Loudness of an audio block as 0..1 on a decibel scale (-55 dB .. -10 dB)."""
    rms = float(np.sqrt(np.mean(block * block))) + 1e-9
    return min(1.0, max(0.0, (20 * math.log10(rms) + 55) / 45))


# ------------------------------------------------------------ typing text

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
    """Executable name (no extension) of the app that has keyboard focus, or ''."""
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


# ----------------------------------------------------------------- engine

class Engine(QObject):
    """States: loading, ready, listening, transcribing, error."""

    stateChanged = Signal(str, str)     # state, detail text for people
    levelChanged = Signal(float)        # mic loudness 0..1 while listening
    partialText = Signal(str)           # live preview while the key is held
    dictated = Signal(dict)             # {text, raw, grammar, seconds, latency, app, time}
    grammarStatus = Signal(str, str)    # off / starting / ready / error / missing, and words
    tried = Signal(dict)                # result of try_cleanup(): {raw, text, changed, latency}

    def __init__(self, cfg):
        super().__init__()
        self.cfg = dict(cfg)
        self.cleaner = None
        self._grammar_lock = threading.Lock()
        self.grammar_state = ("off", "Off")
        self.model = None
        self.where = ""
        self.state = "loading"
        self.recording = False
        self.session = 0
        self.frames = []
        self.stream = None
        self.model_lock = threading.Lock()
        self.jobs = queue.Queue()
        self._hooks = []
        self._compile()

    # ---- settings
    def _compile(self):
        cfg = self.cfg
        self.language = None if cfg["language"] in ("", "auto") else cfg["language"]
        self.hotwords = ", ".join(cfg["words"]) or None
        self.replacements = [
            (re.compile(r"(?<!\w)" + re.escape(heard) + r"(?!\w)", re.IGNORECASE), typed)
            for heard, typed in cfg["replacements"].items()
        ]

    def apply(self, cfg):
        """Use new settings right away. Whisper model and device changes need a restart."""
        old = self.cfg
        self.cfg = dict(cfg)
        self._compile()
        if self.model is not None and (cfg["hotkey"] != old["hotkey"] or self.state == "error"):
            if self._bind_hotkey():
                self._ready()
        if self.model is not None and (cfg["gpu_model"] != old["gpu_model"]
                                       or cfg["cpu_model"] != old["cpu_model"]):
            self._reload_whisper()
        if self.model is not None:
            if not cfg["grammar"] and old["grammar"]:
                self._stop_grammar()
            elif cfg["grammar"] and (not old["grammar"] or cfg["grammar_model"] != old["grammar_model"]
                                     or self.grammar_state[0] in ("error", "off")):
                self._start_grammar()

    def _reload_whisper(self):
        """Swap the speech model in the background; dictation waits while it loads."""
        def reload():
            self._set_state("loading", "Switching the speech model")
            with self.model_lock:                    # no transcription mid-swap
                old_model = self.model
                self.model = None
                del old_model
                try:
                    self.model, self.where = load_model(self.cfg)
                except Exception:  # noqa: BLE001
                    log.exception("Speech model failed to load")
                    self._set_state("error", "The speech model didn't load. Open the log file for details.")
                    return
            self._ready()
        threading.Thread(target=reload, daemon=True, name="model-reload").start()

    # ---- grammar pass
    def _grammar(self, state, words):
        self.grammar_state = (state, words)
        self.grammarStatus.emit(state, words)

    def _start_grammar(self):
        threading.Thread(target=self._start_grammar_now, daemon=True, name="grammar-start").start()

    def _start_grammar_now(self):
        with self._grammar_lock:
            if not Cleaner.installed():
                self._grammar("missing", "The grammar model isn't set up. Run setup.bat to add it.")
                return
            model = self.cfg["grammar_model"]
            if self.cleaner is not None and self.cleaner.model != model:
                self.cleaner.stop()
                self.cleaner = None
            if self.cleaner is None:
                self.cleaner = Cleaner(model)
            if self.cleaner.ready:
                self._grammar("ready", f"Ready, using {model}")
                return
            self._grammar("starting", "Starting the grammar model")
            try:
                self.cleaner.start(progress=lambda words: self._grammar("starting", words))
            except Exception as e:  # noqa: BLE001
                log.exception("Grammar model failed to start")
                self._grammar("error", f"The grammar model didn't start: {e}")
                return
            if self.cfg["grammar"]:
                self._grammar("ready", f"Ready, using {model}")
            else:                                       # switched off while it was loading
                self.cleaner.stop()
                self._grammar("off", "Off")

    def _stop_grammar(self):
        def stop():
            with self._grammar_lock:
                if self.cleaner is not None:
                    self.cleaner.stop()
                self._grammar("off", "Off")
        threading.Thread(target=stop, daemon=True, name="grammar-stop").start()

    def _polish(self, text, app):
        """Grammar pass, then names and the user's own corrections again (theirs win)."""
        if not (text and self.cfg["grammar"] and self.cleaner is not None and self.cleaner.ready):
            return text, False
        cleaned, changed = self.cleaner.clean(
            text, app, keep_slang=self.cfg["keep_slang"],
            match_tone=self.cfg["match_tone"], names=self.cfg["words"])
        return (self._fix_words(cleaned), True) if changed else (text, False)

    def try_cleanup(self, text, app=""):
        """Run typed text through names, corrections and grammar (the Cleanup tab's Try it)."""
        def run():
            started = time.perf_counter()
            raw = self._fix_words(text.strip())
            cleaned, changed = self._polish(raw, app)
            self.tried.emit({"raw": raw, "text": cleaned, "changed": changed,
                             "latency": time.perf_counter() - started})
        threading.Thread(target=run, daemon=True, name="try-cleanup").start()

    def _set_state(self, state, detail=""):
        self.state = state
        self.stateChanged.emit(state, detail)

    def _ready(self):
        self._set_state("ready", f"Ready on {self.where}")

    # ---- startup
    def start(self):
        self._set_state("loading", "Loading the speech model")
        threading.Thread(target=self._load, daemon=True, name="model-load").start()

    def load_blocking(self):
        self.model, self.where = load_model(self.cfg)
        return self.where

    def _load(self):
        try:
            self.load_blocking()
        except Exception:  # noqa: BLE001
            log.exception("Speech model failed to load")
            self._set_state("error", "The speech model didn't load. Open the log file for details.")
            return
        threading.Thread(target=self._worker, daemon=True, name="transcriber").start()
        if self._bind_hotkey():
            self._ready()
        if self.cfg["grammar"]:
            self._start_grammar()

    def _bind_hotkey(self):
        import keyboard
        for hook in self._hooks:
            try:
                keyboard.unhook(hook)
            except (KeyError, ValueError):
                pass
        self._hooks = []
        key = self.cfg["hotkey"]
        try:
            self._hooks = [keyboard.on_press_key(key, self._press),
                           keyboard.on_release_key(key, self._release)]
        except ValueError:
            log.error("Unknown hotkey %r", key)
            self._set_state("error", f"\"{key}\" isn't a key this app knows. Pick another hotkey in Settings.")
            return False
        return True

    def shutdown(self):
        import keyboard
        self.recording = False
        if self.cleaner is not None:
            self.cleaner.stop()
        try:
            keyboard.unhook_all()
        except Exception:  # noqa: BLE001
            pass
        if self.stream is not None:
            try:
                self.stream.close()
            except Exception:  # noqa: BLE001
                pass

    # ---- recording
    def _on_audio(self, indata, _frames, _time, _status):
        if not self.recording:
            return
        block = indata[:, 0].copy()
        self.frames.append(block)
        self.levelChanged.emit(level_of(block))

    def _press(self, _event=None):
        if self.recording or self.model is None:      # key auto-repeat, or still loading
            return
        self.frames = []
        try:
            self.stream = open_input_stream(self.cfg["microphone"], self._on_audio)
            self.stream.start()
        except Exception as e:  # noqa: BLE001 - unplugged, in use by another app, etc.
            log.error("Could not open the microphone: %s", e)
            self._beep(250, 250)
            self._set_state("error", "Couldn't open the microphone. Check it's plugged in, "
                                     "or pick another one in Settings.")
            return
        self.recording = True
        self.session += 1
        self._beep(880)
        self._set_state("listening", "Listening")
        if self.cfg["live_preview"]:
            threading.Thread(target=self._preview_loop, args=(self.session,),
                             daemon=True, name="preview").start()

    def _release(self, _event=None):
        if not self.recording:
            return
        self.recording = False
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:  # noqa: BLE001
            log.exception("Closing the microphone failed")
        self._beep(520)
        audio = np.concatenate(self.frames) if self.frames else np.zeros(0, np.float32)
        if len(audio) / SAMPLE_RATE < self.cfg["min_seconds"]:
            self._ready()                               # accidental tap
            return
        self._set_state("transcribing", "Transcribing")
        self.jobs.put(audio)

    def _preview_loop(self, session):
        """Re-transcribe what's been said so far, so people can watch it work."""
        done_len = 0
        while True:
            time.sleep(PREVIEW_EVERY)
            if not self.recording or self.session != session:
                return
            frames = list(self.frames)
            if not frames:
                continue
            audio = np.concatenate(frames)
            if len(audio) < SAMPLE_RATE * 0.6 or len(audio) == done_len:
                continue
            if not self.model_lock.acquire(blocking=False):
                continue
            try:
                text = self._transcribe(audio, beam_size=1)
            except Exception:  # noqa: BLE001
                log.exception("Live preview failed")
                return
            finally:
                self.model_lock.release()
            done_len = len(audio)
            if text and self.recording and self.session == session:
                self.partialText.emit(text)

    # ---- transcription
    def _transcribe(self, audio, beam_size):
        segments, _ = self.model.transcribe(
            audio,
            language=self.language,
            beam_size=beam_size,
            vad_filter=True,                  # trim silence; stops made-up text
            condition_on_previous_text=False,
            hotwords=self.hotwords,
        )
        return self._fix_words(" ".join(s.text.strip() for s in segments).strip())

    def _fix_words(self, text):
        """Brand and place names first, then the user's own corrections, so theirs always win."""
        if self.cfg["fix_names"]:
            text = places.fix_places(vocab.fix_names(text))
        for pattern, typed in self.replacements:
            text = pattern.sub(lambda _m, t=typed: t, text)
        return text

    def transcribe(self, audio):
        """Final-quality transcription (also used by --file)."""
        with self.model_lock:
            return self._transcribe(audio, beam_size=5)

    def _worker(self):
        while True:
            audio = self.jobs.get()
            seconds = len(audio) / SAMPLE_RATE
            started = time.perf_counter()
            try:
                raw = self.transcribe(audio)
            except Exception:  # noqa: BLE001
                log.exception("Transcription failed")
                self._set_state("error", "Transcription failed. Open the log file for details.")
                continue
            heard = time.perf_counter() - started
            app = foreground_app() if raw else ""
            text, fixed = raw, False
            if raw and self.cfg["grammar"] and self.cleaner is not None and self.cleaner.ready:
                self._set_state("transcribing", "Fixing grammar")
                text, fixed = self._polish(raw, app)
            latency = time.perf_counter() - started
            if text:
                paste_text(text + (" " if self.cfg["trailing_space"] else ""))
                log.info("%.1fs audio -> %.2fs speech + %.2fs grammar%s, %d chars", seconds, heard,
                         latency - heard, "" if fixed else " (unchanged)", len(text))
            else:
                log.info("%.1fs audio: heard nothing", seconds)
            self.dictated.emit({"text": text, "raw": raw, "grammar": fixed, "seconds": seconds,
                                "latency": latency, "app": app, "time": time.time()})
            self._ready()

    def _beep(self, freq, ms=70):
        if self.cfg["beeps"]:
            threading.Thread(target=winsound.Beep, args=(freq, ms), daemon=True).start()
