"""The main window: header, tabs, and the backdrop behind them."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout,
                               QMainWindow, QStackedWidget, QVBoxLayout)

from .. import config
from . import theme as T
from .backdrop import Backdrop
from .common import button, divider, label
from .pages.cleanup import CleanupPage
from .pages.dictation import DictationPage
from .pages.notes import NotesPage
from .pages.settings import SettingsPage
from .widgets import (AppMark, StatusLamp,
                       app_icon)


class MainWindow(QMainWindow):
    settingsSaved = Signal(dict)

    def __init__(self, cfg, microphones):
        super().__init__()
        self.cfg = dict(cfg)
        self.tray = None
        self._told_about_tray = False
        self.game = ""
        self._last_state = ("loading", "")
        self._chrome_done = False
        self.setWindowTitle("Local Dictation")
        self.setWindowIcon(app_icon())
        self.resize(880, 820)
        self.setMinimumSize(640, 620)

        central = Backdrop()                      # geometric art behind every tab
        central.setFocusPolicy(Qt.ClickFocus)     # holds focus on open so nothing shows a ring
        self.setCentralWidget(central)
        self.backdrop = central
        outer = QVBoxLayout(central)
        outer.setContentsMargins(36, 26, 36, 0)
        outer.setSpacing(0)

        head = QHBoxLayout()
        head.setSpacing(12)
        head.addWidget(AppMark(30))
        head.addWidget(label("Local Dictation", "title"))
        head.addStretch()
        self.status = StatusLamp()
        head.addWidget(self.status)
        outer.addLayout(head)
        outer.addSpacing(12)

        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.tab_group = QButtonGroup(self)
        for i, name in enumerate(("Dictation", "Notes", "Cleanup", "Settings")):
            tab = button(name, "tab")
            tab.setCheckable(True)
            tab.setFocusPolicy(Qt.TabFocus)       # focus ring only when tabbing with the keyboard
            tabs.addWidget(tab)
            self.tab_group.addButton(tab, i)
        tabs.addStretch()
        outer.addLayout(tabs)
        outer.addWidget(divider())

        self.stack = QStackedWidget()
        self.dictation = DictationPage(cfg)
        self.notes = NotesPage(cfg)
        self.cleanup = CleanupPage(cfg)
        self.settings = SettingsPage(cfg, microphones)
        self.stack.addWidget(self.dictation)
        self.stack.addWidget(self.notes)
        self.stack.addWidget(self.cleanup)
        self.stack.addWidget(self.settings)
        outer.addWidget(self.stack, 1)
        self.tab_group.idClicked.connect(self.stack.setCurrentIndex)
        self.stack.currentChanged.connect(self.backdrop.set_variant)   # each tab, its own art
        self.tab_group.button(0).setChecked(True)
        self.settings.saved.connect(self._on_saved)
        self.cleanup.saved.connect(self._on_saved)

    def show_tab(self, index):
        self.tab_group.button(index).setChecked(True)
        self.stack.setCurrentIndex(index)

    # ---- engine updates
    def on_state(self, state, detail):
        words = {"loading": "Loading", "listening": detail or "Listening",
                 "transcribing": detail or "Transcribing", "error": "Needs attention"}
        if state == "ready" and self.game:
            detail = f"{detail} · game mode"
        self.status.set_status(state, detail if state == "ready" else words.get(state, state))
        self._last_state = (state, detail.split(" · ")[0] if state == "ready" else detail)
        self.dictation.on_state(state, detail)

    def on_game(self, name):
        """Game mode noticed a game starting or stopping."""
        self.game = name
        state, detail = self._last_state
        if state == "ready":
            self.on_state(state, detail)

    def _on_saved(self, cfg):
        """Either tab saved: keep every tab working from the same settings."""
        self.cfg = cfg
        self.settings.cfg = dict(cfg)
        self.cleanup.cfg = dict(cfg)
        self.notes.set_hotkey(cfg)
        self.dictation.set_hotkey(cfg["hotkey"])
        self.settingsSaved.emit(cfg)

    # ---- showing and hiding
    def bring_up(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._chrome_done:
            T.style_title_bar(self)
            self.centralWidget().setFocus()
            self._chrome_done = True

    def closeEvent(self, event):
        """Closing the window keeps dictation running in the tray."""
        if self.tray is not None and self.tray.isVisible():
            event.ignore()
            self.hide()
            if not self._told_about_tray:
                self._told_about_tray = True
                self.tray.showMessage(
                    "Local Dictation is still running",
                    f"Hold {config.pretty_key(self.cfg['hotkey'])} to dictate. "
                    "Click the tray icon to open this window again.",
                    app_icon(), 5000)
        else:
            event.accept()
