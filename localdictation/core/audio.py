"""The microphone: record while the talk key is down, and report how loud it is."""

import logging
import math
import threading

import numpy as np

log = logging.getLogger("dictate")

SAMPLE_RATE = 16000          # what Whisper expects
BLOCK = 512                  # 32 ms of audio per callback, so ~31 level updates a second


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


class Microphone:
    """One recording at a time. on_level(0..1) is called ~31 times a second while recording."""

    def __init__(self, on_level, open_stream=open_input_stream):
        self.on_level = on_level
        self.open_stream = open_stream
        self.recording = False
        self._frames = []
        self._stream = None
        self._lock = threading.Lock()

    def start(self, name=""):
        """Begin recording from the named microphone (or the Windows default).
        Raises if the microphone can't be opened."""
        with self._lock:
            self._frames = []
            self._stream = self.open_stream(name, self._on_audio)
            self._stream.start()
            self.recording = True

    def stop(self):
        """Stop and return everything recorded, as 16 kHz mono float32."""
        with self._lock:
            self.recording = False
            if self._stream is not None:
                try:
                    self._stream.stop()
                    self._stream.close()
                except Exception:  # noqa: BLE001
                    log.exception("Closing the microphone failed")
                self._stream = None
            return self._joined()

    def so_far(self):
        """What's been recorded up to now, without stopping (for live previews)."""
        return self._joined()

    def _joined(self):
        frames = list(self._frames)
        return np.concatenate(frames) if frames else np.zeros(0, np.float32)

    def _on_audio(self, indata, _frames, _time, _status):
        if not self.recording:
            return
        block = indata[:, 0].copy()
        self._frames.append(block)
        self.on_level(level_of(block))
