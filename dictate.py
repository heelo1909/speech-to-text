"""Local Dictation's speech engine. The desktop app (desktop/, Electron) starts it for you.

Usage:
    python dictate.py --server          run the engine for the desktop app (JSON over stdin/stdout)
    python dictate.py --file a.wav      transcribe a 16-bit WAV file and print it (a quick test)
    python dictate.py --file a.wav --console   ...and show the log as it goes

To open the app from source, run "Start Dictation.bat" (Windows).
"""

import argparse
import logging
import logging.handlers
import sys
import time

log = logging.getLogger("dictate")


def setup_logging(console):
    from localdictation.config import DATA
    log.setLevel(logging.INFO)
    fh = logging.handlers.RotatingFileHandler(DATA / "dictate.log", maxBytes=1_000_000,
                                              backupCount=1, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(fh)
    if console and sys.stdout:
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(sh)


def load_wav(path):
    """Read a 16-bit PCM WAV as mono float32 at 16 kHz."""
    import wave
    import numpy as np
    from localdictation.core.audio import SAMPLE_RATE

    with wave.open(path, "rb") as w:
        rate, channels = w.getframerate(), w.getnchannels()
        if w.getsampwidth() != 2:
            raise SystemExit("only 16-bit PCM WAV files are supported")
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    audio = data.reshape(-1, channels).mean(axis=1).astype(np.float32) / 32768.0
    if rate != SAMPLE_RATE:
        n = int(len(audio) * SAMPLE_RATE / rate)
        audio = np.interp(np.linspace(0, len(audio), n, endpoint=False),
                          np.arange(len(audio)), audio).astype(np.float32)
    return audio


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--console", action="store_true", help="also log to this console")
    ap.add_argument("--file", help="transcribe a WAV file and print it")
    ap.add_argument("--server", action="store_true",
                    help="run only the engine, talking JSON over stdin/stdout (the desktop app uses this)")
    args = ap.parse_args()
    setup_logging(console=args.console or bool(args.file))

    if args.server:
        from localdictation.server import run as serve
        return serve()

    if args.file:
        from localdictation import config
        from localdictation.core.audio import SAMPLE_RATE
        from localdictation.core.engine import Engine
        engine = Engine(config.load())
        engine.speech.load(engine.cfg)
        audio = load_wav(args.file)
        t = time.perf_counter()
        text = engine.transcribe(audio)
        result = f"[{len(audio) / SAMPLE_RATE:.1f}s audio -> {time.perf_counter() - t:.2f}s on {engine.speech.where}] {text}"
        log.info("file test: %s", result)               # the packaged app has no console
        if sys.stdout:
            print(result)
        return 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    # A packaged app relaunches itself for helper processes (MLX's downloads use one);
    # without this, the relaunch is read as an unknown command line and fails.
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(main())
