"""The tray icon and its menu."""

from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import config
from .widgets import tray_icon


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
