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
        self.update_action = menu.addAction("")
        self.update_action.setVisible(False)
        self._update_handler = None
        self.update_action.triggered.connect(lambda: self._update_handler and self._update_handler())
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

    def on_update(self, st, install, open_page):
        """'Restart to update to 1.4.1' once it's downloaded, or 'Download version …'."""
        if st["state"] == "ready":
            self.update_action.setText(f"Restart to update to {st['version']}")
            self._update_handler = install
        elif st["state"] == "available":
            self.update_action.setText(f"Download version {st['version']}")
            self._update_handler = open_page
        self.update_action.setVisible(st["state"] in ("ready", "available"))

    def on_state(self, state, detail):
        self.setIcon(tray_icon(state))
        words = {"loading": "loading", "listening": "listening",
                 "transcribing": "transcribing", "error": "needs attention"}
        self.setToolTip(f"Local Dictation: {detail if state == 'ready' else words.get(state, state)}")
