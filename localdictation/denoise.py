"""Noise reduction before Whisper hears the audio.

Spectral gating in plain numpy: learn what the steady background sounds like (fan, hiss,
game music, hum) from the quietest moments of the recording, then turn each frequency down
wherever it isn't clearly louder than that background. Also cuts rumble below 80 Hz and
evens out the volume of quiet microphones. Takes a few milliseconds per dictation.
"""

import numpy as np

SAMPLE_RATE = 16000
N_FFT = 512                 # 32 ms windows
HOP = 128                   # 75% overlap, so overlap-add of Hann windows is flat
LOW_CUT_HZ = 80

# strength -> (how far above the background a sound must be to pass, how much noise is left)
LEVELS = {
    "light": (1.6, 0.20),
    "strong": (2.4, 0.08),
}


def _stft(x):
    window = np.hanning(N_FFT + 1)[:-1].astype(np.float32)
    pad = N_FFT // 2
    x = np.pad(x, (pad, pad + N_FFT))
    count = 1 + (len(x) - N_FFT) // HOP
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(count)[:, None]
    return np.fft.rfft(x[idx] * window, axis=1), window


def _istft(spec, window, length):
    frames = np.fft.irfft(spec, n=N_FFT, axis=1) * window
    out = np.zeros(HOP * (len(frames) - 1) + N_FFT, dtype=np.float32)
    norm = np.zeros_like(out)
    for i, frame in enumerate(frames):
        out[i * HOP:i * HOP + N_FFT] += frame
        norm[i * HOP:i * HOP + N_FFT] += window * window
    out /= np.maximum(norm, 1e-6)
    pad = N_FFT // 2
    return out[pad:pad + length]


def _smooth(gain):
    """Average over 3 neighbouring frames and 3 frequency bins, so it doesn't 'twinkle'."""
    g = np.pad(gain, 1, mode="edge")
    total = np.zeros_like(gain)
    for dt in range(3):
        for df in range(3):
            total += g[dt:dt + gain.shape[0], df:df + gain.shape[1]]
    return total / 9


def normalize(audio, peak=0.9, max_gain=8.0):
    """Bring quiet recordings up to a healthy level (never turns loud ones down)."""
    top = float(np.max(np.abs(audio))) if len(audio) else 0.0
    if top < 1e-4:
        return audio
    return (audio * min(max_gain, peak / top)).astype(np.float32) if top < peak else audio


def reduce_noise(audio, strength="light"):
    """Return a cleaned copy of 16 kHz mono float32 audio. strength: off / light / strong."""
    if strength not in LEVELS or len(audio) < SAMPLE_RATE // 2:
        return audio
    threshold, floor = LEVELS[strength]
    spec, window = _stft(audio.astype(np.float32))
    mag = np.abs(spec)

    # Background = how loud each frequency is in the quietest fifth of the recording.
    noise = np.percentile(mag, 20, axis=0)[None, :]
    gain = np.clip((mag - threshold * noise) / np.maximum(mag, 1e-9), 0.0, 1.0)
    gain = floor + (1 - floor) * _smooth(gain)
    gain[:, :int(LOW_CUT_HZ * N_FFT / SAMPLE_RATE) + 1] = 0.0     # rumble and hum

    cleaned = _istft(spec * gain, window, len(audio))
    return normalize(cleaned)
