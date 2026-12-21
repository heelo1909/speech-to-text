"""The dictation engine: connects the talk key, microphone, Whisper, word fixes, grammar
model and typing, and reports to the UI through Qt signals (delivered on the UI thread).

Each part lives in its own module; this one only decides what happens when.
"""

import logging
import queue
import sys
import threading
import time

from PySide6.QtCore import QObject, Signal

from . import downloads, games, output
from . import system_audio
from .audio import SAMPLE_RATE, Microphone
from ..config import DATA
from .grammar import OLLAMA_EXE, Cleaner, Grammar
from .notes import Notes
from .speech import CUDA_DIR, MODELS_DIR, Speech, cuda_dirs
from .talkkey import HANDS_FREE_MAX, NOTE_MAX, TalkKey, make_hooks
from .words import WordFixer

log = logging.getLogger("dictate")

PREVIEW_EVERY = 0.7          # seconds between live previews while you talk
PREVIEW_TAIL = 30            # the preview only re-reads the last 30 s, so long notes stay cheap
GAME_CHECK_EVERY = 3         # seconds between checks for a running game


class Engine(QObject):
    """States: loading, ready, listening (detail "Hands-free" when it is), transcribing, error."""

    stateChanged = Signal(str, str)     # state, detail text for people
    levelChanged = Signal(float)        # mic loudness 0..1 while listening
    partialText = Signal(str)           # live preview while you talk
    dictated = Signal(dict)             # {text, raw, grammar, seconds, latency, app, time}
    grammarStatus = Signal(str, str)    # off / paused / starting / ready / error / missing, words
    tried = Signal(dict)                # result of try_cleanup(): {raw, text, changed, latency}
    gameChanged = Signal(str)           # name of the running game, or ''
    notesChanged = Signal(list)         # all notes, newest first
    noteProblem = Signal(str)           # a note action that couldn't be done, in words

    def __init__(self, cfg, make_cleaner=Cleaner, microphone=None, speech=None,
                 paste=output.paste_text, focused_app=output.foreground_app,
                 find_game=games.running_game, computer_audio=None):
        super().__init__()
        self.cfg = dict(cfg)
        self.words = WordFixer(self.cfg)
        self.speech = speech or Speech()
        self.mic = microphone or Microphone(self._on_mic_level)
        self.computer = computer_audio or system_audio.SystemAudio(self._on_computer_level)
        self.computer_on = False             # recording the computer's audio for this note
        self._computer_level = 0.0
        self.grammar = Grammar(self.grammarStatus.emit, make_cleaner)
        self.key = TalkKey(self._start_recording, self._finish_recording, self._cancel_recording)
        self.hooks = make_hooks(self.key)
        self.paste, self.focused_app, self.find_game = paste, focused_app, find_game
        self.notes = Notes(DATA / "notes.json")
        self.note_recording = False
        self.state = "loading"
        self.game = ""
        self.session = 0
        self.jobs = queue.Queue()
        self._key_options()

    # ---------------------------------------------------------------- settings
    def _key_options(self):
        self.key.hands_free_enabled = self.cfg["hands_free"]
        self.key.min_hold = self.cfg["min_seconds"]
        self.key.blocked = lambda: bool(self.game and self.cfg["game_pause_dictation"])

    def apply(self, cfg):
        """Use new settings right away."""
        old, self.cfg = self.cfg, dict(cfg)
        self.words = WordFixer(self.cfg)
        self._key_options()
        if not self.speech.loaded:
            return
        if cfg["hotkey"] != old["hotkey"] or self.state == "error":
            if self._bind_key():
                self._ready()
        if (cfg["gpu_model"], cfg["cpu_model"]) != (old["gpu_model"], old["cpu_model"]):
            self._reload_speech()
        if (cfg["game_mode"], cfg["extra_games"]) != (old["game_mode"], old["extra_games"]):
            self._check_game()
        self._update_grammar()

    def _update_grammar(self):
        self.grammar.update(self.cfg["grammar"], self.cfg["grammar_model"], self.game)

    # ----------------------------------------------------------------- startup
    def start(self):
        self._set_state("loading", "Loading the speech model")
        threading.Thread(target=self._load, daemon=True, name="model-load").start()

    def _prepare_downloads(self):
        """First run of the packaged app: fetch GPU support if this PC can use it, and say
        when the speech model itself is about to download (it's big, and only once)."""
        if self.cfg["device"] in ("auto", "cuda") and not cuda_dirs() and downloads.nvidia_gpu_present():
            try:
                downloads.fetch_gpu_support(CUDA_DIR, say=lambda w: self._set_state("loading", w))
            except Exception:  # noqa: BLE001 - no internet, disk full...: carry on, on the CPU
                log.exception("Couldn't download GPU support; using the CPU")
        gpu = cuda_dirs() or sys.platform == "darwin"         # Macs use the Apple GPU
        name = self.cfg["gpu_model"] if gpu else self.cfg["cpu_model"]
        have = [f"models--*--faster-whisper-{name}", f"models--*--whisper-{name}",
                f"models--*--whisper-{name}-mlx"]
        if not any(any(MODELS_DIR.glob(pattern)) for pattern in have):
            size = {"large-v3-turbo": "1.6 GB", "large-v3": "3 GB", "small.en": "0.5 GB"}.get(name, "")
            self._set_state("loading", f"Downloading the speech model{f' ({size})' if size else ''}. "
                                       "This happens once.")

    def setup_grammar(self):
        """Download the grammar model's runtime (the Cleanup tab's button), then start it."""
        def run():
            say = lambda words: self.grammarStatus.emit("starting", words)  # noqa: E731
            try:
                downloads.fetch_grammar_runtime(OLLAMA_EXE.parent, say=say)
            except Exception as e:  # noqa: BLE001
                log.exception("Grammar runtime download failed")
                self.grammarStatus.emit("missing", f"The download didn't finish ({e}). Try again.")
                return
            self._update_grammar()
        threading.Thread(target=run, daemon=True, name="grammar-setup").start()

    def _load(self):
        self._prepare_downloads()
        try:
            self.speech.load(self.cfg)
        except Exception:  # noqa: BLE001
            log.exception("Speech model failed to load")
            self._set_state("error", "The speech model didn't load. Open the log file for details.")
            return
        threading.Thread(target=self._worker, daemon=True, name="transcriber").start()
        if self._bind_key():
            self._ready()
        self._check_game()
        threading.Thread(target=self._watch_games, daemon=True, name="game-watch").start()
        self._update_grammar()

    def _reload_speech(self):
        def reload():
            self._set_state("loading", "Switching the speech model")
            try:
                self.speech.load(self.cfg)
            except Exception:  # noqa: BLE001
                log.exception("Speech model failed to load")
                self._set_state("error", "The speech model didn't load. Open the log file for details.")
                return
            self._ready()
        threading.Thread(target=reload, daemon=True, name="model-reload").start()

    def _bind_key(self):
        key = self.cfg["hotkey"]
        try:
            self.hooks.bind(key)
        except ValueError:
            log.error("Unknown hotkey %r", key)
            self._set_state("error", f"\"{key}\" isn't a key this app knows. Pick another hotkey in Settings.")
            return False
        return True

    def shutdown(self):
        if self.mic.recording:
            self._stop_audio()
        self.grammar.shutdown()
        self.hooks.release_all()

    # --------------------------------------------------------------- game mode
    def _watch_games(self):
        while True:
            time.sleep(GAME_CHECK_EVERY)
            try:
                self._check_game()
            except Exception:  # noqa: BLE001 - never let one check stop the watcher
                log.exception("Checking for games failed")

    def _check_game(self):
        found = self.find_game(self.cfg["extra_games"]) if self.cfg["game_mode"] else ""
        if found == self.game:
            return
        self.game = found
        log.info("Game mode: %s", f"{found} is running" if found else "no game running")
        self.gameChanged.emit(found)
        self._update_grammar()

    # --------------------------------------------------------------- recording
    def _start_recording(self, hands_free):
        """Called by the talk key. Returns False if the microphone wouldn't open."""
        if not self.speech.loaded:
            return False
        try:
            self.mic.start(self.cfg["microphone"])
        except Exception as e:  # noqa: BLE001 - unplugged, in use by another app, etc.
            log.error("Could not open the microphone: %s", e)
            self._beep(250, 250)
            self._set_state("error", "Couldn't open the microphone. Check it's plugged in, "
                                     "or pick another one in Settings.")
            return False
        self.session += 1
        self.note_recording = self.key.note
        self.computer_on = False
        self._computer_level = 0.0
        if self.note_recording and self.cfg["note_computer_audio"]:
            self.computer_on = self.computer.start(time.monotonic())
        self._beep(880)
        if hands_free:
            self.hooks.watch_escape(True)
            threading.Thread(target=self._hands_free_limit, args=(self.session,),
                             daemon=True, name="hands-free-limit").start()
        if self.note_recording:
            what = "computer + mic" if self.computer_on else "mic only"
            self._set_state("listening", f"Note · {what}")
        else:
            self._set_state("listening", "Hands-free" if hands_free else "Listening")
        if self.cfg["live_preview"]:
            threading.Thread(target=self._preview_loop, args=(self.session,),
                             daemon=True, name="preview").start()
        return True

    def _finish_recording(self, was_tap):
        self.hooks.watch_escape(False)
        audio = self._stop_audio()
        self._beep(520)
        if was_tap or len(audio) / SAMPLE_RATE < self.cfg["min_seconds"]:
            self._ready()                               # a tap, or nothing said
            return
        self._set_state("transcribing", "Transcribing")
        self.jobs.put((audio, self.note_recording))

    def _cancel_recording(self):
        self.hooks.watch_escape(False)
        self._stop_audio()
        self._beep(330)
        log.info("Recording thrown away")
        self._ready()

    def _stop_audio(self):
        """Stop the mic (and the computer audio, for a note) and return the recording."""
        audio = self.mic.stop()
        if self.computer_on:
            self.computer_on = False
            audio = system_audio.mix(audio, self.computer.stop(len(audio)))
        return audio

    def _audio_so_far(self):
        audio = self.mic.so_far()[-SAMPLE_RATE * PREVIEW_TAIL:]
        if self.computer_on:
            full = len(self.mic.so_far())
            system = self.computer.so_far(full)
            if system is not None:
                audio = system_audio.mix(audio, system[-len(audio):] if len(audio) else system[:0])
        return audio

    def _on_mic_level(self, level):
        self.levelChanged.emit(max(level, self._computer_level) if self.computer_on else level)

    def _on_computer_level(self, level):
        self._computer_level = level

    def _hands_free_limit(self, session):
        deadline = time.monotonic() + (NOTE_MAX if self.note_recording else HANDS_FREE_MAX)
        while time.monotonic() < deadline:
            time.sleep(1)
            if not (self.key.hands_free and self.session == session):
                return
        self.key.time_out()

    def _preview_loop(self, session):
        """Re-transcribe what's been said so far, so people can watch it work."""
        done_len = 0
        while True:
            time.sleep(PREVIEW_EVERY)
            if not self.mic.recording or self.session != session:
                return
            total = len(self.mic.so_far())
            if total < SAMPLE_RATE * 0.6 or total == done_len:
                continue
            audio = self._audio_so_far()
            try:
                text = self.speech.transcribe(audio, self.cfg, self.words.hotwords, quick=True)
            except Exception:  # noqa: BLE001
                log.exception("Live preview failed")
                return
            if text is None:                            # a final transcription is running
                continue
            done_len = total
            if text and self.mic.recording and self.session == session:
                self.partialText.emit(self.words.fix(text))

    # ----------------------------------------------------------- transcription
    def transcribe(self, audio):
        """Final-quality words for some audio, with names fixed (also used by --file)."""
        return self.words.fix(self.speech.transcribe(audio, self.cfg, self.words.hotwords) or "")

    def _polish(self, text, app):
        """Grammar pass, then names and the user's own corrections again (theirs win)."""
        if not (text and self.cfg["grammar"] and self.grammar.ready):
            return text, False
        cleaned, changed = self.grammar.clean(
            text, app, keep_slang=self.cfg["keep_slang"],
            match_tone=self.cfg["match_tone"], names=self.words.names)
        return (self.words.fix(cleaned), True) if changed else (text, False)

    def try_cleanup(self, text, app=""):
        """Run typed text through names, corrections and grammar (the Cleanup tab's Try it)."""
        def run():
            started = time.perf_counter()
            raw = self.words.fix(text.strip())
            cleaned, changed = self._polish(raw, app)
            self.tried.emit({"raw": raw, "text": cleaned, "changed": changed,
                             "latency": time.perf_counter() - started})
        threading.Thread(target=run, daemon=True, name="try-cleanup").start()

    def _worker(self):
        while True:
            audio, note = self.jobs.get()
            self._handle(audio, note)

    def _handle(self, audio, note=False):
        seconds = len(audio) / SAMPLE_RATE
        started = time.perf_counter()
        try:
            raw = self.transcribe(audio)
        except Exception:  # noqa: BLE001
            log.exception("Transcription failed")
            self._set_state("error", "Transcription failed. Open the log file for details.")
            return
        heard = time.perf_counter() - started
        app = "notes" if note else (self.focused_app() if raw else "")
        text, fixed = raw, False
        if raw and self.cfg["grammar"] and self.grammar.ready:
            self._set_state("transcribing", "Fixing grammar")
            text, fixed = self._polish(raw, app)
        latency = time.perf_counter() - started
        if text and note:
            self.notes.add(text, raw=raw, grammar=fixed, seconds=seconds)
            self.notesChanged.emit(self.notes.all())
            log.info("%.1fs audio -> note, %d chars", seconds, len(text))
        elif text:
            self.paste(text + (" " if self.cfg["trailing_space"] else ""))
            log.info("%.1fs audio -> %.2fs speech + %.2fs grammar%s, %d chars", seconds, heard,
                     latency - heard, "" if fixed else " (unchanged)", len(text))
        else:
            log.info("%.1fs audio: heard nothing", seconds)
        self.dictated.emit({"text": text, "raw": raw, "grammar": fixed, "seconds": seconds,
                            "latency": latency, "app": app, "time": time.time(), "note": note})
        self._ready()

    # ------------------------------------------------------------------- notes
    def note_update(self, note_id, text):
        if self.notes.update(note_id, text.strip()) is not None:
            self.notesChanged.emit(self.notes.all())

    def note_delete(self, note_id):
        if self.notes.delete(note_id):
            self.notesChanged.emit(self.notes.all())

    def note_tidy(self, note_id):
        """Run a note through names, corrections and the grammar model."""
        def run():
            note = self.notes.get(note_id)
            if note is None:
                return
            if not (self.cfg["grammar"] and self.grammar.ready):
                self.noteProblem.emit("Tidying needs the grammar model. Turn it on in the "
                                      "Cleanup tab, or wait until it says Ready.")
                self.notesChanged.emit(self.notes.all())
                return
            cleaned, changed = self._polish(self.words.fix(note["text"]), "notes")
            if changed and cleaned != note["text"]:
                self.notes.update(note_id, cleaned, grammar=True)
            else:
                self.noteProblem.emit("That note already reads well, so it was left as it is.")
            self.notesChanged.emit(self.notes.all())
        threading.Thread(target=run, daemon=True, name="note-tidy").start()

    # ------------------------------------------------------------------ status
    def _set_state(self, state, detail=""):
        self.state = state
        self.stateChanged.emit(state, detail)

    def _ready(self):
        self._set_state("ready", f"Ready on {self.speech.where}")

    def _beep(self, freq, ms=70):
        if self.cfg["beeps"]:
            output.beep(freq, ms)
