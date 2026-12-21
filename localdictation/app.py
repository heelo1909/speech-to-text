"""Wires the engine, main window, talk box and tray icon together."""

import ctypes
import getpass
import logging
import sys
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from . import config
from .core.audio import list_microphones
from .core.engine import Engine
from .core.updater import Updater
from .ui import theme as T
from .ui.talkbox import TalkBox
from .ui.tray import Tray
from .ui.window import MainWindow

log = logging.getLogger("dictate")
SERVER_NAME = f"LocalDictation-{getpass.getuser()}"


def make_app(offscreen=False):
    argv = ["Local Dictation"] + (["-platform", "offscreen"] if offscreen else [])
    app = QApplication(argv)
    app.setApplicationName("Local Dictation")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    T.load_fonts()
    app.setFont(T.font(16))
    app.setPalette(T.palette())
    app.setStyleSheet(T.stylesheet())
    return app


def already_running():
    """If another copy is running, ask it to show its window and return True."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def run(show_window=True, selftest=False):
    app = make_app()
    if already_running():
        return 0
    server = QLocalServer()
    QLocalServer.removeServer(SERVER_NAME)
    server.listen(SERVER_NAME)

    if config.startup_enabled():
        config.set_startup(True)              # keep the path current if the folder moved

    cfg = config.load()
    engine = Engine(cfg)
    window = MainWindow(cfg, list_microphones())
    box = TalkBox()
    updater = Updater()
    tray = Tray(window, app.quit)
    window.tray = tray
    tray.show()
    settings = {"cfg": cfg}
    window.notes.on_notes(engine.notes.all())

    def install_update():
        """Restart to update: close cleanly, then the setup program installs and reopens."""
        if updater.install(run_after=True):
            settings["installing"] = True
            app.quit()

    def on_quit():
        engine.shutdown()
        if updater.state["state"] == "ready" and not settings.get("installing"):
            updater.install(run_after=False)          # install quietly on the way out

    def on_update(st):
        window.settings.on_update(st)
        tray.on_update(st, install_update,
                       lambda: QDesktopServices.openUrl(QUrl(updater.page)))

    server.newConnection.connect(lambda: (server.nextPendingConnection(), window.bring_up()))

    def on_state(state, detail):
        window.on_state(state, detail)
        tray.on_state(state, detail)
        if not settings["cfg"]["show_talk_box"]:
            return
        if state == "listening":
            key = config.pretty_key(settings["cfg"]["hotkey"])
            if detail.startswith("Note"):
                box.begin(f"{detail} · tap {key}")
            else:
                box.begin(f"Hands-free · tap {key}" if detail == "Hands-free" else "Listening")
        elif state == "transcribing":
            box.transcribing()
        elif state == "ready" and box.mode in ("listening", "transcribing"):
            box.cancel()                      # the key was only tapped
        elif state == "error" and engine.speech.loaded:
            box.error(detail)

    def on_partial(text):
        window.dictation.on_partial(text)
        box.partial(text)

    def on_dictated(entry):
        window.dictation.on_dictated(entry)
        if settings["cfg"]["show_talk_box"]:
            box.done(f"Saved to Notes: {entry['text']}" if entry.get("note") and entry["text"]
                     else entry["text"])

    def on_saved(new_cfg):
        if new_cfg["check_updates"] != settings["cfg"]["check_updates"]:
            updater.set_enabled(new_cfg["check_updates"])
        settings["cfg"] = new_cfg
        engine.apply(new_cfg)
        window.notes.on_grammar(engine.grammar.state[0] if engine.grammar.state else "")
        if not new_cfg["show_talk_box"]:
            box.dismiss()

    engine.stateChanged.connect(on_state)
    engine.levelChanged.connect(window.dictation.on_level)
    engine.levelChanged.connect(box.level)
    engine.partialText.connect(on_partial)
    engine.dictated.connect(on_dictated)
    engine.grammarStatus.connect(window.cleanup.on_grammar)
    engine.grammarStatus.connect(window.notes.on_grammar)
    engine.notesChanged.connect(window.notes.on_notes)
    engine.noteProblem.connect(window.notes.on_problem)
    window.notes.updateRequested.connect(engine.note_update)
    window.notes.deleteRequested.connect(engine.note_delete)
    window.notes.tidyRequested.connect(engine.note_tidy)
    updater.status.connect(on_update)
    window.settings.checkUpdates.connect(updater.check)
    window.settings.installUpdate.connect(install_update)
    window.settings.openDownloads.connect(lambda: QDesktopServices.openUrl(QUrl(updater.page)))
    engine.gameChanged.connect(window.on_game)
    engine.tried.connect(window.cleanup.on_tried)
    window.cleanup.tryRequested.connect(engine.try_cleanup)
    window.cleanup.setupRequested.connect(engine.setup_grammar)
    window.settingsSaved.connect(on_saved)
    app.aboutToQuit.connect(on_quit)

    if show_window:
        window.show()
    engine.start()
    updater.set_enabled(cfg["check_updates"])

    if selftest:
        _selftest(app, engine, box)
    return app.exec()


def _selftest(app, engine, box):
    """Wait for the model, flash the talk box, and check it didn't take focus."""
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        foreground = user32.GetForegroundWindow
    else:                                     # no focus check off Windows
        foreground = lambda: 0  # noqa: E731

    def ready(state, _detail):
        if state not in ("ready", "error"):
            return
        engine.stateChanged.disconnect(ready)
        log.info("selftest: engine state %s on %s", state, engine.speech.where or "-")
        before = foreground()
        box.begin()
        for i in range(40):
            QTimer.singleShot(15 * i, lambda: box.level(0.35 + 0.3 * (time.time() % 1)))

        def check():
            after = foreground()
            box_hwnd = int(box.winId())
            log.info("selftest: talk box visible=%s, took focus=%s, focus unchanged=%s",
                     box.isVisible(), after == box_hwnd, after == before)
            box.done("Self-test finished.")
            QTimer.singleShot(1800, app.quit)
        QTimer.singleShot(700, check)

    engine.stateChanged.connect(ready)
