"""Computer audio for notes: what's playing through the speakers or headset.

On Windows this records the default output device through WASAPI loopback (PyAudioWPatch),
so a call, video or lecture can be noted along with your own voice. It only runs while a note
is being taken. Other systems don't have it yet: start() returns False and notes use the
microphone alone.

Windows only delivers loopback audio while something is actually playing, so each block is
placed by the time it arrived, and the silent stretches in between become zeros. That keeps
the computer's audio lined up with the microphone's.
"""

import logging
import sys
import threading
import time

import numpy as np

from .audio import SAMPLE_RATE, level_of

log = logging.getLogger("dictate")

JUMP = 0.12        # a gap longer than this (seconds) between blocks is silence, not jitter
SYSTEM_GAIN = 0.8  # computer audio sits a little under your voice in the mix


def available():
    if sys.platform != "win32":
        return False
    try:
        import pyaudiowpatch  # noqa: F401
    except ImportError:
        return False
    return True


def to_16k_mono(block, rate, channels):
    """Interleaved int16/float32 samples at any rate -> 16 kHz mono float32."""
    if channels > 1:
        block = block.reshape(-1, channels).mean(axis=1)
    if rate == SAMPLE_RATE or len(block) == 0:
        return block.astype(np.float32)
    if rate % SAMPLE_RATE == 0:                       # 48 kHz: average each group of 3
        step = rate // SAMPLE_RATE
        cut = len(block) - len(block) % step
        return block[:cut].reshape(-1, step).mean(axis=1).astype(np.float32)
    n = int(round(len(block) * SAMPLE_RATE / rate))
    return np.interp(np.linspace(0, len(block) - 1, n), np.arange(len(block)), block).astype(np.float32)


class Timeline:
    """Puts blocks that arrive at uneven times onto one 16 kHz track."""

    def __init__(self, started):
        self.started = started
        self.parts = []          # (sample offset, block)
        self.cursor = 0          # where the next contiguous block would go

    def add(self, block, arrived):
        end_by_clock = int((arrived - self.started) * SAMPLE_RATE)
        at = max(0, end_by_clock - len(block))
        if at - self.cursor < JUMP * SAMPLE_RATE:     # small jitter: keep it contiguous
            at = self.cursor
        self.parts.append((at, block))
        self.cursor = at + len(block)

    def track(self, length=None):
        size = max([self.cursor] + ([length] if length else []))
        out = np.zeros(size, np.float32)
        for at, block in self.parts:
            out[at:at + len(block)] += block[:max(0, size - at)]
        return out[:length] if length else out


def mix(mic, system):
    """Your voice plus the computer's audio, the same length as the mic recording."""
    if system is None or not len(system):
        return mic
    system = system[:len(mic)]
    out = mic.copy()
    out[:len(system)] += system * SYSTEM_GAIN
    peak = float(np.max(np.abs(out))) if len(out) else 0.0
    return out / peak * 0.98 if peak > 1.0 else out


class SystemAudio:
    """Records the default speakers/headset while a note is being taken."""

    def __init__(self, on_level=lambda _v: None):
        self.on_level = on_level
        self.device = ""
        self._pa = None
        self._stream = None
        self._timeline = None
        self._lock = threading.Lock()

    def start(self, started):
        """Begin recording, lined up with a mic recording that began at time.monotonic()
        `started`. Returns False (and records nothing) when it can't."""
        if not available():
            return False
        import pyaudiowpatch as pa
        with self._lock:
            self._timeline = Timeline(started)
            try:
                self._pa = pa.PyAudio()
                info = self._pa.get_default_wasapi_loopback()
                rate, channels = int(info["defaultSampleRate"]), max(1, int(info["maxInputChannels"]))

                def on_audio(data, _count, _time, _status):
                    block = to_16k_mono(np.frombuffer(data, np.float32), rate, channels)
                    with self._lock:
                        if self._timeline is not None:
                            self._timeline.add(block, time.monotonic())
                    self.on_level(level_of(block) if len(block) else 0.0)
                    return (None, pa.paContinue)

                self._stream = self._pa.open(format=pa.paFloat32, channels=channels, rate=rate,
                                             input=True, input_device_index=int(info["index"]),
                                             frames_per_buffer=rate // 50, stream_callback=on_audio)
                self._stream.start_stream()
                self.device = info["name"].replace(" [Loopback]", "")
                log.info("Recording computer audio from %s", self.device)
                return True
            except Exception as e:  # noqa: BLE001 - no output device, driver trouble...
                log.warning("Couldn't record computer audio (%s); the note uses the microphone only", e)
                self._close()
                self._timeline = None
                return False

    def stop(self, length=None):
        """Stop and return the computer audio as 16 kHz mono, `length` samples long."""
        with self._lock:
            self._close()
            timeline, self._timeline = self._timeline, None
        return timeline.track(length) if timeline else None

    def so_far(self, length=None):
        with self._lock:
            return self._timeline.track(length) if self._timeline else None

    def _close(self):
        if self._stream is not None:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:  # noqa: BLE001
                log.exception("Closing the computer audio failed")
            self._stream = None
        if self._pa is not None:
            try:
                self._pa.terminate()
            except Exception:  # noqa: BLE001
                pass
            self._pa = None
