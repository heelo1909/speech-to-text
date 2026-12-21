"""The engine with no windows: the Electron app runs this as a child process.

They talk in newline-delimited JSON over the child's stdin and stdout:

  engine -> app  {"type": "hello" | "state" | "level" | "partial" | "dictated" | "grammar" |
                   "tried" | "game" | "saved" | "error", ...}
  app -> engine  {"cmd": "apply" | "try" | "setupGrammar" | "quit", ...}

stdout carries only these messages. Anything else the libraries print goes to stderr, and
the engine's own log goes to dictate.log, so a stray print can never corrupt the stream.
"""

import json
import logging
import os
import sys
import threading

from PySide6.QtCore import QCoreApplication, QObject, Signal

from . import __version__, config
from .core.audio import list_microphones
from .core.engine import Engine

log = logging.getLogger("dictate")


class _Pipe(QObject):
    """Reads commands on a background thread and hands them to the Qt thread."""

    command = Signal(dict)

    def __init__(self, stream):
        super().__init__()
        self.stream = stream
        self._lock = threading.Lock()

    def send(self, message):
        line = json.dumps(message, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self._lock:
            try:
                self.stream.write(line)
                self.stream.flush()
            except (OSError, ValueError):            # the app went away
                pass

    def listen(self):
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                self.command.emit(json.loads(line))
            except json.JSONDecodeError:
                log.warning("Ignored a line that isn't JSON from the app")
        self.command.emit({"cmd": "quit"})           # stdin closed: the app is gone


def run():
    # Keep the real stdout for messages only; point print() and friends at stderr.
    out = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
    sys.stdout = sys.stderr
    sys.stdin.reconfigure(encoding="utf-8")

    app = QCoreApplication(["LocalDictationEngine"])
    pipe = _Pipe(out)
    cfg = config.load()
    engine = Engine(cfg)

    engine.stateChanged.connect(lambda s, d: pipe.send({"type": "state", "state": s, "detail": d}))
    engine.levelChanged.connect(lambda v: pipe.send({"type": "level", "value": round(v, 3)}))
    engine.partialText.connect(lambda t: pipe.send({"type": "partial", "text": t}))
    engine.dictated.connect(lambda e: pipe.send({"type": "dictated", "entry": e}))
    engine.grammarStatus.connect(lambda s, w: pipe.send({"type": "grammar", "state": s, "words": w}))
    engine.tried.connect(lambda r: pipe.send({"type": "tried", "result": r}))
    engine.gameChanged.connect(lambda n: pipe.send({"type": "game", "name": n}))
    engine.notesChanged.connect(lambda notes: pipe.send({"type": "notes", "notes": notes}))
    engine.noteProblem.connect(lambda words: pipe.send({"type": "noteProblem", "words": words}))

    def on_command(msg):
        cmd = msg.get("cmd")
        if cmd == "apply":
            new = dict(engine.cfg, **msg.get("cfg", {}))
            try:
                config.save(new)
            except (OSError, ValueError) as e:
                pipe.send({"type": "error", "message": f"Couldn't save settings: {e}",
                           "about": "settings"})
                return
            engine.apply(new)
            pipe.send({"type": "saved", "cfg": new})
        elif cmd == "try":
            engine.try_cleanup(msg.get("text", ""), msg.get("app", ""))
        elif cmd == "setupGrammar":
            engine.setup_grammar()
        elif cmd == "noteUpdate":
            engine.note_update(str(msg.get("id", "")), str(msg.get("text", "")))
        elif cmd == "noteDelete":
            engine.note_delete(str(msg.get("id", "")))
        elif cmd == "noteTidy":
            engine.note_tidy(str(msg.get("id", "")))
        elif cmd == "quit":
            app.quit()
        else:
            log.warning("Unknown command from the app: %r", cmd)

    pipe.command.connect(on_command)
    app.aboutToQuit.connect(engine.shutdown)

    pipe.send({"type": "hello", "version": __version__, "platform": sys.platform,
               "cfg": cfg, "microphones": list_microphones(),
               "keyNames": {k: config.pretty_key(k) for k in config.KEY_NAMES},
               "isMac": config.IS_MAC, "notes": engine.notes.all()})
    threading.Thread(target=pipe.listen, daemon=True, name="pipe").start()
    engine.start()
    log.info("Engine running for the desktop app (pid %d)", os.getpid())
    return app.exec()
