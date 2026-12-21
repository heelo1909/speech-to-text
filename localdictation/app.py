"""Wires the engine, main window, talk box and tray icon together."""

import ctypes
import getpass
import logging
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import config
from . import theme as T
from .engine import Engine, list_microphones
from .overlay import TalkBox
from .widgets import tray_icon
from .window import MainWindow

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


class Tray(QSystemTrayIcon):
    def __init__(self, window, quit_app):
        super().__init__(tray_icon("loading"))
        self.window = window
        menu = QMenu()
        menu.addAction("Open Local Dictation", window.bring_up)
        self.startup = menu.addAction("Start with Windows")
        self.startup.setCheckable(True)
        self.startup.triggered.connect(self._toggle_startup)
        menu.addSeparator()
        menu.addAction("Quit", quit_app)
        menu.aboutToShow.connect(lambda: self.startup.setChecked(config.startup_enabled()))
        self.setContextMenu(menu)
        self.menu = menu                       # keep a reference so it isn't collected
        self.activated.connect(self._clicked)
        self.setToolTip("Local Dictation: loading")

    def _clicked(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.window.bring_up()

    def _toggle_startup(self, on):
        config.set_startup(on)
        self.window.settings.sync_startup()

    def on_state(self, state, detail):
        self.setIcon(tray_icon(state))
        words = {"loading": "loading", "listening": "listening",
                 "transcribing": "transcribing", "error": "needs attention"}
        self.setToolTip(f"Local Dictation: {detail if state == 'ready' else words.get(state, state)}")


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
    tray = Tray(window, app.quit)
    window.tray = tray
    tray.show()
    settings = {"cfg": cfg}

    server.newConnection.connect(lambda: (server.nextPendingConnection(), window.bring_up()))

    def on_state(state, detail):
        window.on_state(state, detail)
        tray.on_state(state, detail)
        if not settings["cfg"]["show_talk_box"]:
            return
        if state == "listening":
            key = config.pretty_key(settings["cfg"]["hotkey"])
            box.begin(f"Hands-free · tap {key}" if detail == "Hands-free" else "Listening")
        elif state == "transcribing":
            box.transcribing()
        elif state == "ready" and box.mode in ("listening", "transcribing"):
            box.cancel()                      # the key was only tapped
        elif state == "error" and engine.model is not None:
            box.error(detail)

    def on_partial(text):
        window.dictation.on_partial(text)
        box.partial(text)

    def on_dictated(entry):
        window.dictation.on_dictated(entry)
        if settings["cfg"]["show_talk_box"]:
            box.done(entry["text"])

    def on_saved(new_cfg):
        settings["cfg"] = new_cfg
        engine.apply(new_cfg)
        if not new_cfg["show_talk_box"]:
            box.dismiss()

    engine.stateChanged.connect(on_state)
    engine.levelChanged.connect(window.dictation.on_level)
    engine.levelChanged.connect(box.level)
    engine.partialText.connect(on_partial)
    engine.dictated.connect(on_dictated)
    engine.grammarStatus.connect(window.cleanup.on_grammar)
    engine.gameChanged.connect(window.on_game)
    engine.tried.connect(window.cleanup.on_tried)
    window.cleanup.tryRequested.connect(engine.try_cleanup)
    window.settingsSaved.connect(on_saved)
    app.aboutToQuit.connect(engine.shutdown)

    if show_window:
        window.show()
    engine.start()

    if selftest:
        _selftest(app, engine, box)
    return app.exec()


def _selftest(app, engine, box):
    """Wait for the model, flash the talk box, and check it didn't take focus."""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p

    def ready(state, _detail):
        if state not in ("ready", "error"):
            return
        engine.stateChanged.disconnect(ready)
        log.info("selftest: engine state %s on %s", state, engine.where or "-")
        before = user32.GetForegroundWindow()
        box.begin()
        for i in range(40):
            QTimer.singleShot(15 * i, lambda: box.level(0.35 + 0.3 * (time.time() % 1)))

        def check():
            after = user32.GetForegroundWindow()
            box_hwnd = int(box.winId())
            log.info("selftest: talk box visible=%s, took focus=%s, focus unchanged=%s",
                     box.isVisible(), after == box_hwnd, after == before)
            box.done("Self-test finished.")
            QTimer.singleShot(1800, app.quit)
        QTimer.singleShot(700, check)

    engine.stateChanged.connect(ready)


# ---------------------------------------------------------------- previews

SAMPLES = [
    ("Running five minutes late, save me a seat near the window.", "discord", 0.27),
    ("Remind me to push the build before Friday and update the readme with the new hotkey.", "code", 0.41),
    ("Can you send me the notes from today's class?", "chrome", 0.23),
]


def render_previews(out_dir):
    """Save screenshots of every screen and talk-box state, with made-up sample data."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    app = make_app(offscreen=True)
    cfg = config.load()
    mics = ["Microphone (Logi USB Headset)", "Microphone (Realtek High Definition Audio)"]
    levels = [abs(((i * 37) % 23) / 23 - 0.5) * 1.6 + (0.25 if 20 < i % 60 < 45 else 0) for i in range(120)]

    win = MainWindow(cfg, mics)
    win.show()
    win.on_state("ready", "Ready on GPU")
    app.processEvents()
    win.grab().save(str(out / "1-window-empty.png"))

    now = time.time()
    extra = [("ok", "discord", 0.18), ("be there in five", "discord", 0.21),
             ("the essay is due on thursday", "winword", 0.34), ("gg", "discord", 0.16),
             ("can we move practice to six", "discord", 0.24), ("thanks for the help today", "olk", 0.29),
             ("push the fix after lunch", "code", 0.38), ("on my way", "discord", 0.19)]
    for n, (text, app_name, latency) in enumerate(extra + SAMPLES):
        win.dictation.on_state("listening", "")
        win.dictation.on_dictated({"text": text, "seconds": 3.0, "latency": latency, "raw": text,
                                   "grammar": n % 3 == 0, "app": app_name,
                                   "time": now - 60 * (len(SAMPLES) + len(extra) - n)})
    win.on_state("ready", "Ready on GPU")
    win.on_state("listening", "Listening")
    for v in levels:
        win.dictation.on_level(min(1.0, v))
    win.dictation.on_partial("so the plan for tonight is ranked until ten and then")
    app.processEvents()
    win.grab().save(str(out / "2-window-listening.png"))

    win.show_tab(1)
    win.cleanup.on_grammar("ready", "Ready, using qwen2.5:3b")
    win.cleanup.try_input.setPlainText("um so i was gonna say we meet at 3 no wait 4 lol")
    win.cleanup.on_tried({"raw": "", "text": "So I was gonna say we meet at 4 lol.",
                          "changed": True, "latency": 0.38})
    app.processEvents()
    win.grab().save(str(out / "3-window-cleanup.png"))

    win.show_tab(2)
    app.processEvents()
    win.grab().save(str(out / "3b-window-settings.png"))
    from PySide6.QtWidgets import QScrollArea
    scroll = win.settings.findChild(QScrollArea)
    scroll.verticalScrollBar().setValue(win.settings.hands_row.y() - 40)
    app.processEvents()
    win.grab().save(str(out / "3c-window-settings-hands-free.png"))
    scroll.verticalScrollBar().setValue(win.settings.game_row.y() - 60)
    app.processEvents()
    win.grab().save(str(out / "3d-window-settings-gaming.png"))
    scroll.verticalScrollBar().setValue(0)

    box = TalkBox()
    box.setWindowOpacity(1.0)
    box.mode = "listening"
    for v in levels[-40:]:
        box.levels.append(min(1.0, v))
    box.text = "so the plan for tonight is ranked until ten and then"
    box.grab().save(str(out / "4-box-listening.png"))
    box.mode, box.text = "listening", ""
    box.grab().save(str(out / "5-box-listening-start.png"))
    box.begin("Hands-free · tap Caps Lock")
    app.processEvents()
    box.grab().save(str(out / "5b-box-hands-free.png"))
    box.mode = "transcribing"
    box.text = "so the plan for tonight is ranked until ten and then we stop"
    box.grab().save(str(out / "6-box-finishing.png"))
    box.mode = "done"
    box.grab().save(str(out / "7-box-done.png"))
    return 0
