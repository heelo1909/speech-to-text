"""Main window: a live view of what you're saying with history, and settings."""

import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFrame, QHBoxLayout,
                               QLabel, QLayout, QMainWindow, QPlainTextEdit, QPushButton,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from . import config
from . import theme as T
from .backdrop import Backdrop
from .scene import SceneCard


def banner(title, subtitle, seed):
    """A short scene card at the top of a tab, with its title on the calm left side."""
    card = SceneCard(seed=seed, horizon=0.52, show_grid=False)
    card.setFixedHeight(124)
    box = QVBoxLayout(card)
    box.setContentsMargins(28, 22, 28, 20)
    box.setSpacing(4)
    box.addWidget(label(title, "bannerTitle"))
    sub = label(subtitle, "muted", wrap=True)
    sub.setMaximumWidth(360)
    box.addWidget(sub)
    box.addStretch()
    return card
from .widgets import (AppMark, EmptyPlot, MeterBridge, SpeedChart, StatTile, StatusLamp, Switch,
                      app_icon, check_icon, copy_icon)

MAX_HISTORY = 200

APP_NAMES = {
    "discord": "Discord", "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox",
    "notepad": "Notepad", "code": "VS Code", "winword": "Word", "excel": "Excel",
    "powerpnt": "PowerPoint", "outlook": "Outlook", "olk": "Outlook", "explorer": "File Explorer",
    "robloxplayerbeta": "Roblox", "valorant-win64-shipping": "Valorant", "javaw": "Minecraft",
    "minecraft.windows": "Minecraft", "steam": "Steam", "steamwebhelper": "Steam",
    "slack": "Slack", "teams": "Teams", "ms-teams": "Teams", "claude": "Claude",
    "windowsterminal": "Terminal", "pythonw": "Local Dictation", "python": "Local Dictation",
}


def friendly_app(stem):
    if not stem:
        return ""
    return APP_NAMES.get(stem.lower(), stem[:1].upper() + stem[1:])


def typed_note(entry):
    """'Typed into Discord in 0.62 s, grammar fixed'"""
    app = friendly_app(entry["app"])
    note = f"Typed into {app} in {entry['latency']:.2f} s" if app else f"Typed in {entry['latency']:.2f} s"
    return note + (", grammar fixed" if entry.get("grammar") else "")


def label(text="", role=None, wrap=False):
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    return w


def set_role(widget, role):
    widget.setProperty("role", role)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def divider():
    line = QFrame()
    line.setProperty("role", "divider")
    return line


def button(text, kind=None):
    b = QPushButton(text)
    if kind:
        b.setProperty("kind", kind)
    b.setCursor(Qt.PointingHandCursor)
    return b


# ------------------------------------------------------------ dictation tab

class HistoryRow(QFrame):
    def __init__(self, entry):
        super().__init__()
        self.entry = entry
        self.setProperty("role", "row")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 14, 0, 14)
        row.setSpacing(16)

        when = label(time.strftime("%H:%M", time.localtime(entry["time"])), "muted")
        when.setFont(T.font(14, tabular=True))
        when.setFixedWidth(42)
        when.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        body = QVBoxLayout()
        body.setSpacing(4)
        text = label(entry["text"], wrap=True)
        text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        if entry.get("grammar"):
            text.setToolTip(f"What Whisper heard: {entry['raw']}")
        meta = label(typed_note(entry), "muted")
        body.addWidget(text)
        body.addWidget(meta)

        self.copy = QPushButton()
        self.copy.setProperty("kind", "icon")
        self.copy.setCursor(Qt.PointingHandCursor)
        self.copy.setIcon(copy_icon())
        self.copy.setIconSize(QSize(20, 20))
        self.copy.setFixedSize(40, 40)
        self.copy.setToolTip("Copy")
        self.copy.setAccessibleName("Copy this dictation")
        self.copy.clicked.connect(self._copy)

        row.addWidget(when)
        row.addLayout(body, 1)
        row.addWidget(self.copy, 0, Qt.AlignTop)
        self.text_label, self.meta_label = text, meta

    def hasHeightForWidth(self):
        # Use the fixed height from fit(); the wrapped labels' own height-for-width answer
        # is what made scroll areas squash and overlap rows.
        return False

    def fit(self, row_width):
        """Fix this row's height for a given width. Wrapped labels don't report their real
        height inside scroll areas, so a full list would squash rows instead of scrolling."""
        text_width = max(80, row_width - 42 - 16 - 40 - 16)
        flags = Qt.TextWordWrap
        text_h = self.text_label.fontMetrics().boundingRect(0, 0, text_width, 10_000, flags,
                                                            self.entry["text"]).height()
        meta_h = self.meta_label.fontMetrics().height()
        self.setFixedHeight(max(40, text_h) + 4 + meta_h + 28)

    def _copy(self):
        QApplication.clipboard().setText(self.entry["text"])
        self.copy.setIcon(check_icon())
        self.copy.setToolTip("Copied")
        QTimer.singleShot(1400, self, self._reset_copy)

    def _reset_copy(self):
        self.copy.setIcon(copy_icon())
        self.copy.setToolTip("Copy")


class DictationPage(QWidget):
    def __init__(self, cfg):
        super().__init__()
        self.key = config.pretty_key(cfg["hotkey"])
        self.state = "loading"
        self.showing_result = False

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.setSpacing(0)

        # The live card: a horizon scene whose front ridge follows your voice, your words
        # on the calm left side, and the LED meter as the ground along the bottom.
        self.card = SceneCard(seed=11, live=True)
        self.card.setMinimumHeight(300)
        live = QVBoxLayout(self.card)
        live.setContentsMargins(28, 26, 28, 16)
        live.setSpacing(10)
        words_row = QHBoxLayout()
        words = QVBoxLayout()
        words.setSpacing(10)
        self.transcript = label(wrap=True)
        self.transcript.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.transcript.setAccessibleName("What you said")
        self.caption = label(role="muted", wrap=True)
        words.addWidget(self.transcript)
        words.addWidget(self.caption)
        words.addStretch()
        words_row.addLayout(words, 11)
        words_row.addStretch(9)
        live.addLayout(words_row, 1)
        self.meter = MeterBridge(cells=6, cell_w=5, gap=3, axes=True)
        self.meter.setFixedHeight(52)
        live.addWidget(self.meter)
        page.addWidget(self.card)

        # This session: three numbers and a chart of how long each dictation took to type.
        page.addSpacing(26)
        page.addWidget(label("This session", "section"))
        page.addSpacing(10)
        session = QHBoxLayout()
        session.setSpacing(22)
        self.count_tile = StatTile("Dictations")
        self.words_tile = StatTile("Words")
        self.speed_tile = StatTile("Typical time")
        for tile in (self.count_tile, self.words_tile, self.speed_tile):
            session.addWidget(tile, 0, Qt.AlignTop)
        session.addSpacing(8)
        self.chart = SpeedChart()
        session.addWidget(self.chart, 1)
        page.addLayout(session)
        self.entries = []
        self._update_stats()

        head = QHBoxLayout()
        head.addWidget(label("History", "section"))
        head.addStretch()
        self.clear_btn = button("Clear", "ghost")
        self.clear_btn.setAccessibleName("Clear history")
        self.clear_btn.clicked.connect(self.clear_history)
        self.clear_btn.hide()
        head.addWidget(self.clear_btn)
        page.addSpacing(18)
        page.addLayout(head)
        page.addSpacing(4)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self.rows = QVBoxLayout(body)
        self.rows.setContentsMargins(0, 0, 12, 20)
        self.rows.setSpacing(0)
        # Make the list's real height binding, so the scroll area scrolls instead of squashing.
        self.rows.setSizeConstraint(QLayout.SetMinimumSize)
        self.empty = QWidget()
        empty_row = QHBoxLayout(self.empty)
        empty_row.setContentsMargins(0, 12, 0, 0)
        empty_row.setSpacing(18)
        empty_row.addWidget(EmptyPlot(), 0, Qt.AlignTop)
        empty_row.addWidget(label("Your dictations show up here. They're kept until you quit "
                                  "and never saved to disk.", "muted", wrap=True), 1, Qt.AlignVCenter)
        self.rows.addWidget(self.empty)
        self.rows.addStretch()
        scroll.setWidget(body)
        page.addWidget(scroll, 1)
        self.history_scroll = scroll
        scroll.viewport().installEventFilter(self)          # refit rows when the width changes

        self.on_state("loading", "")

    def set_hotkey(self, hotkey):
        self.key = config.pretty_key(hotkey)
        if self.state == "ready" and not self.showing_result:
            self.on_state("ready", "")

    def _show(self, transcript, hint, caption, caption_role="muted"):
        self.transcript.setText(transcript)
        set_role(self.transcript, "transcriptHint" if hint else "transcript")
        self.caption.setText(caption)
        set_role(self.caption, caption_role)

    # ---- engine updates
    def on_state(self, state, detail):
        self.state = state
        if state == "loading":
            self._show("Getting ready…", True, "Loading the speech model. This takes a few seconds.")
        elif state == "ready":
            if not self.showing_result:
                self._show(f"Hold {self.key} and start talking.", True,
                           "Let go when you're done. Your words get typed wherever your cursor is.")
        elif state == "listening":
            self.showing_result = False
            self.meter.clear()
            self.card.clear_levels()
            self.card.set_lit(True)
            if detail == "Hands-free":
                self._show("Listening hands-free…", True,
                           f"Tap {self.key} when you're done, or press Esc to throw it away.")
            else:
                self._show("Listening…", True, f"Let go of {self.key} when you're done.")
        elif state == "transcribing":
            self.card.set_lit(False)
            self.meter.set_dim(True)
            self.caption.setText("Fixing grammar…" if detail == "Fixing grammar" else "Finishing up…")
        elif state == "error":
            self.meter.set_dim(True)
            self.caption.setText(detail)
            set_role(self.caption, "error")

    def on_level(self, value):
        if self.state == "listening":
            self.meter.push(value)
            self.card.push_level(value)

    def on_partial(self, text):
        if self.state in ("listening", "transcribing"):
            self._show(text, False, self.caption.text())

    def on_dictated(self, entry):
        self.showing_result = True
        if not entry["text"]:
            self._show("Didn't catch any words.", True,
                       "Try holding the key a little longer, or speaking a bit louder.")
            return
        self._show(entry["text"], False, typed_note(entry))
        self.add_history(entry)
        self.entries.append(entry)
        self.chart.add(entry)
        self._update_stats()

    def _update_stats(self):
        n = len(self.entries)
        self.count_tile.set_value(str(n) if n else "0")
        self.words_tile.set_value(f"{sum(len(e['text'].split()) for e in self.entries):,}")
        if n:
            times = sorted(e["latency"] for e in self.entries)
            self.speed_tile.set_value(f"{times[n // 2]:.2f} s")
        else:
            self.speed_tile.set_value("–")

    # ---- history
    def _row_width(self):
        return self.history_scroll.viewport().width() - self.rows.contentsMargins().right()

    def eventFilter(self, obj, event):
        if obj is self.history_scroll.viewport() and event.type() == QEvent.Resize:
            width = self._row_width()
            for i in range(1, self.rows.count() - 1):
                row = self.rows.itemAt(i).widget()
                if isinstance(row, HistoryRow):
                    row.fit(width)
        return super().eventFilter(obj, event)

    def add_history(self, entry):
        self.empty.hide()
        self.clear_btn.show()
        row = HistoryRow(entry)
        row.fit(self._row_width())
        self.rows.insertWidget(1, row)
        while self.rows.count() - 2 > MAX_HISTORY:          # minus the empty note and stretch
            old = self.rows.takeAt(self.rows.count() - 2).widget()
            old.deleteLater()

    def clear_history(self):
        while self.rows.count() > 2:
            self.rows.takeAt(1).widget().deleteLater()
        self.empty.show()
        self.clear_btn.hide()
        self.entries = []
        self.chart.clear()
        self._update_stats()


# ------------------------------------------------------------- settings tab

HOTKEYS = [("Right Ctrl", "right ctrl"), ("Right Alt", "right alt"), ("Right Shift", "right shift"),
           ("Caps Lock", "caps lock"), ("F8", "f8"), ("F9", "f9"), ("F10", "f10"),
           ("Scroll Lock", "scroll lock"), ("Pause", "pause"), ("Insert", "insert")]
NOISE_LEVELS = [("Off", "off"), ("Light", "light"), ("Strong", "strong")]
LANGUAGES = [("English", "en"), ("Detect automatically", "auto")]
SPEECH_MODELS = [("Fast (large-v3-turbo)", "large-v3-turbo"),
                 ("Most accurate (large-v3)", "large-v3")]
FIXES_HELP = "One per line, written as: what it hears = what to type. For example: chat gpt = ChatGPT"


class SwitchRow(QFrame):
    def __init__(self, title, helper):
        super().__init__()
        self.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 10, 0, 10)
        row.setSpacing(20)
        text = QVBoxLayout()
        text.setSpacing(3)
        text.addWidget(label(title, "field"))
        text.addWidget(label(helper, "muted", wrap=True))
        self.switch = Switch()
        self.switch.setAccessibleName(title)
        self.switch.setAccessibleDescription(helper)
        row.addLayout(text, 1)
        row.addWidget(self.switch, 0, Qt.AlignVCenter)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.switch.toggle()


class SettingsPage(QWidget):
    saved = Signal(dict)

    def __init__(self, cfg, microphones):
        super().__init__()
        self.cfg = dict(cfg)
        self.microphones = microphones
        self._loading = False

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.setSpacing(0)
        page.addWidget(banner("Settings", "Your hotkey, microphone, and how dictation "
                              "behaves while you talk.", seed=37))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body_row = QHBoxLayout(body)
        body_row.setContentsMargins(0, 24, 12, 24)
        column = QWidget()
        column.setMaximumWidth(620)
        self.form = QVBoxLayout(column)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setSpacing(0)
        body_row.addWidget(column, 1)
        body_row.addStretch(0)

        self._section("Talking")
        self.hotkey = QComboBox()
        self._field("Hotkey", self.hotkey, "Hold this key while you talk. Pick one your games don't use.")
        self.mic = QComboBox()
        self._field("Microphone", self.mic, "Windows default follows the input set in Windows sound settings.")
        self.lang = QComboBox()
        self._field("Language", self.lang, "English is faster and more accurate if it's all you speak.")
        self.speech_model = QComboBox()
        self._field("Speech model", self.speech_model,
                    "Most accurate takes about twice as long (around 0.45 s instead of 0.2 s) and "
                    "uses about 0.6 GB more graphics memory. Try it if it often mishears you. "
                    "The first switch downloads it (about 3 GB).")
        self.noise = QComboBox()
        self._field("Noise reduction", self.noise,
                    "Turns down steady background sound like fans, hiss and game music before "
                    "Whisper hears it. Whisper already copes well with noise, so leave this off "
                    "unless you're somewhere loud. It can't remove other people's voices.")

        self._section("While you talk")
        self.hands_row = self._switch("Hands-free with a double tap",
                                      "Double-tap the hotkey to keep listening without holding it. "
                                      "Tap once more to finish, or press Esc to throw it away.")
        self.box_row = self._switch("Show the talk box",
                                    "A small box at the bottom of the screen shows it's listening.")
        self.live_row = self._switch("Show words as you speak",
                                     "Updates about once a second while you hold the key. "
                                     "Uses a little more GPU.")
        self.beep_row = self._switch("Beeps", "A short tone when it starts and stops listening.")

        self._section("Typing")
        self.space_row = self._switch("Add a space after each dictation",
                                      "Keeps back-to-back dictations from running together.")

        self._section("Gaming")
        self.game_row = self._switch("Game mode",
                                     "While VALORANT, Roblox or Minecraft is running, the grammar "
                                     "model pauses to free about 2 GB of graphics memory. It "
                                     "starts again when you close the game.")
        self.game_pause_row = self._switch("Turn off dictation during games",
                                           "Ignore the hotkey while a game is running, so you "
                                           "can't start dictating by accident.")
        self.extra_games = self._text_box(76)
        self._field("Other games", self.extra_games,
                    "One program name per line, like FortniteClient-Win64-Shipping.exe. Find "
                    "it in Task Manager under Details while the game is running.")

        self._section("Vocabulary")
        self.words = self._text_box()
        self._field("Words to listen for", self.words,
                    "One per line. Friends' names, your town and school, game terms: anything it "
                    "mishears. Whisper listens for these while you talk, which helps far more "
                    "than fixing spelling afterwards.")
        self.fixes = self._text_box()
        self.fixes_help = self._field("Corrections", self.fixes, FIXES_HELP)

        self._section("Startup")
        self.startup_row = self._switch("Start with Windows", "Runs quietly in the tray after you sign in.")
        self.form.addStretch()
        scroll.setWidget(body)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 14, 0, 18)
        footer.setSpacing(16)
        self.save_btn = button("Save changes", "primary")
        self.save_btn.clicked.connect(self.save)
        self.status = label(role="muted")
        footer.addWidget(self.save_btn)
        footer.addWidget(self.status, 1)

        page.addWidget(scroll, 1)
        page.addWidget(divider())
        page.addLayout(footer)

        self.load(cfg)
        for combo in (self.hotkey, self.mic, self.lang, self.speech_model, self.noise):
            combo.currentIndexChanged.connect(self._dirty)
        for row in (self.box_row, self.live_row, self.beep_row, self.space_row, self.startup_row,
                    self.hands_row, self.game_row, self.game_pause_row):
            row.switch.toggled.connect(self._dirty)
        self.game_row.switch.toggled.connect(self.game_pause_row.setEnabled)
        for box in (self.words, self.fixes, self.extra_games):
            box.textChanged.connect(self._dirty)

    # ---- building blocks
    def _section(self, title):
        if self.form.count():
            self.form.addSpacing(30)
        self.form.addWidget(label(title, "section"))
        self.form.addSpacing(10)

    def _field(self, title, widget, helper):
        name = label(title, "field")
        name.setBuddy(widget)
        widget.setAccessibleName(title)
        if isinstance(widget, QComboBox):
            widget.setCursor(Qt.PointingHandCursor)
        help_label = label(helper, "muted", wrap=True)
        self.form.addWidget(name)
        self.form.addSpacing(6)
        self.form.addWidget(widget)
        self.form.addSpacing(6)
        self.form.addWidget(help_label)
        self.form.addSpacing(18)
        return help_label

    def _switch(self, title, helper):
        row = SwitchRow(title, helper)
        self.form.addWidget(row)
        return row

    def _text_box(self, height=112):
        box = QPlainTextEdit()
        box.setTabChangesFocus(True)
        box.setFixedHeight(height)
        return box

    @staticmethod
    def _fill(combo, items, current, missing_label):
        combo.clear()
        for text, value in items:
            combo.addItem(text, value)
        if combo.findData(current) < 0:
            combo.addItem(missing_label, current)
        combo.setCurrentIndex(combo.findData(current))

    # ---- load / save
    def load(self, cfg):
        self._loading = True
        self.cfg = dict(cfg)
        self._fill(self.hotkey, HOTKEYS, cfg["hotkey"],
                   f"{config.pretty_key(cfg['hotkey'])} (from the settings file)")
        mics = [("Windows default", "")] + [(m, m) for m in self.microphones]
        self._fill(self.mic, mics, cfg["microphone"], f"{cfg['microphone']} (not connected)")
        self._fill(self.lang, LANGUAGES, cfg["language"], f"{cfg['language']} (from the settings file)")
        self._fill(self.speech_model, SPEECH_MODELS, cfg["gpu_model"],
                   f"{cfg['gpu_model']} (from the settings file)")
        self._fill(self.noise, NOISE_LEVELS, cfg["noise_reduction"],
                   f"{cfg['noise_reduction']} (from the settings file)")
        self.hands_row.switch.set_now(cfg["hands_free"])
        self.game_row.switch.set_now(cfg["game_mode"])
        self.game_pause_row.switch.set_now(cfg["game_pause_dictation"])
        self.game_pause_row.setEnabled(cfg["game_mode"])
        self.extra_games.setPlainText("\n".join(cfg["extra_games"]))
        self.box_row.switch.set_now(cfg["show_talk_box"])
        self.live_row.switch.set_now(cfg["live_preview"])
        self.beep_row.switch.set_now(cfg["beeps"])
        self.space_row.switch.set_now(cfg["trailing_space"])
        self.startup_row.switch.set_now(config.startup_enabled())
        self.words.setPlainText("\n".join(cfg["words"]))
        self.fixes.setPlainText("\n".join(f"{k} = {v}" for k, v in cfg["replacements"].items()))
        self.save_btn.setEnabled(False)
        self._loading = False

    def sync_startup(self):
        self.startup_row.switch.set_now(config.startup_enabled())

    def _dirty(self, *_):
        if self._loading:
            return
        self.save_btn.setEnabled(True)
        self.status.setText("")

    def _collect(self):
        cfg = dict(self.cfg)
        cfg["hotkey"] = self.hotkey.currentData()
        cfg["microphone"] = self.mic.currentData()
        cfg["language"] = self.lang.currentData()
        cfg["gpu_model"] = self.speech_model.currentData()
        cfg["noise_reduction"] = self.noise.currentData()
        cfg["hands_free"] = self.hands_row.switch.isChecked()
        cfg["game_mode"] = self.game_row.switch.isChecked()
        cfg["game_pause_dictation"] = self.game_pause_row.switch.isChecked()
        cfg["extra_games"] = [g.strip() for g in self.extra_games.toPlainText().splitlines()
                              if g.strip()]
        cfg["show_talk_box"] = self.box_row.switch.isChecked()
        cfg["live_preview"] = self.live_row.switch.isChecked()
        cfg["beeps"] = self.beep_row.switch.isChecked()
        cfg["trailing_space"] = self.space_row.switch.isChecked()
        cfg["words"] = [w.strip() for w in self.words.toPlainText().splitlines() if w.strip()]
        fixes = {}
        for n, line in enumerate(self.fixes.toPlainText().splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise ValueError(f"Line {n} needs an = between what it hears and what to type.")
            heard, typed = (part.strip() for part in line.split("=", 1))
            if not heard or not typed:
                raise ValueError(f"Line {n} needs words on both sides of the =.")
            fixes[heard] = typed
        cfg["replacements"] = fixes
        return cfg

    def save(self):
        try:
            cfg = self._collect()
        except ValueError as e:
            self.fixes_help.setText(str(e))
            set_role(self.fixes_help, "error")
            self.status.setText("Fix the corrections list, then save again.")
            self.fixes.setFocus()
            return
        self.fixes_help.setText(FIXES_HELP)
        set_role(self.fixes_help, "muted")
        try:
            config.save(cfg)
            if self.startup_row.switch.isChecked() != config.startup_enabled():
                config.set_startup(self.startup_row.switch.isChecked())
        except OSError as e:
            self.status.setText(f"Couldn't save settings: {e}")
            set_role(self.status, "error")
            return
        self.cfg = cfg
        self.save_btn.setEnabled(False)
        self.status.setText("Saved.")
        set_role(self.status, "muted")
        self.saved.emit(cfg)


# --------------------------------------------------------------- cleanup tab

TRY_TARGETS = [("Any app", ""), ("Discord", "discord"), ("Word", "winword"), ("VS Code", "code")]


class CleanupPage(QWidget):
    """Switches for each cleanup step, applied right away, and a box to try them out."""

    saved = Signal(dict)
    tryRequested = Signal(str, str)        # text, app

    def __init__(self, cfg):
        super().__init__()
        self.cfg = dict(cfg)
        self._loading = False

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.addWidget(banner("Cleanup", "Choose what gets fixed after Whisper hears you, "
                              "and try it on your own words.", seed=23))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body_row = QHBoxLayout(body)
        body_row.setContentsMargins(0, 24, 12, 24)
        column = QWidget()
        column.setMaximumWidth(620)
        self.form = QVBoxLayout(column)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setSpacing(0)
        body_row.addWidget(column, 1)
        body_row.addStretch(0)
        scroll.setWidget(body)
        page.addWidget(scroll)

        status_row = QHBoxLayout()
        status_row.addWidget(label("Grammar model", "field"))
        status_row.addSpacing(14)
        self.status = StatusLamp()
        self.status.set_status("off", "Off")
        status_row.addWidget(self.status)
        status_row.addStretch()
        self.form.addLayout(status_row)
        self.form.addSpacing(6)
        self.status_help = label("Runs on your graphics card. Nothing you say leaves this PC.",
                                 "muted", wrap=True)
        self.form.addWidget(self.status_help)

        self.form.addSpacing(30)
        self.form.addWidget(label("What gets fixed", "section"))
        self.form.addSpacing(10)
        self.grammar_row = self._switch(
            "Fix grammar and punctuation",
            "A small AI model tidies each dictation: punctuation, capitals, grammar, and filler "
            "words like um and uh. If you correct yourself (\"3, no wait, 4\"), it keeps the "
            "correction. Adds about a fifth of a second and uses about 2 GB of graphics memory; "
            "turning it off frees that right away.")
        self.slang_row = self._switch(
            "Keep my slang",
            "Leaves words like ngl, lowkey, gonna and fr the way you said them. Turn this off "
            "to have them written out in standard English.")
        self.tone_row = self._switch(
            "Match tone to the app",
            "Casual in Discord and game chat, full sentences in Word and Outlook, exact terms "
            "in code editors.")
        self.names_row = self._switch(
            "Fix names and places",
            "Spells over 100 brand and game names (YouTube, iPhone, ChatGPT, Valorant) and 600 "
            "places (countries, capitals, cities, states) correctly, and fixes near misses like "
            "\"Reykjavick\". Works even with grammar off. For your own town and friends' names, "
            "add them under Settings, Words to listen for.")
        self.form.addSpacing(4)
        self.saved_note = label("Changes apply right away.", "muted")
        self.form.addWidget(self.saved_note)

        self.form.addSpacing(30)
        self.form.addWidget(label("Try it", "section"))
        self.form.addSpacing(10)
        self.try_input = QPlainTextEdit()
        self.try_input.setTabChangesFocus(True)
        self.try_input.setFixedHeight(96)
        self.try_input.setPlaceholderText("Type something messy, like: um so i was gonna say "
                                          "we meet at 3 no wait 4 lol")
        self.try_input.setAccessibleName("Text to clean up")
        self.form.addWidget(self.try_input)
        self.form.addSpacing(10)
        controls = QHBoxLayout()
        controls.setSpacing(12)
        controls.addWidget(label("Going into", "field"))
        self.try_target = QComboBox()
        self.try_target.setCursor(Qt.PointingHandCursor)
        self.try_target.setAccessibleName("Pretend the text is going into")
        for text, value in TRY_TARGETS:
            self.try_target.addItem(text, value)
        controls.addWidget(self.try_target)
        controls.addStretch()
        self.try_btn = button("Clean it up", "primary")
        self.try_btn.clicked.connect(self._try)
        controls.addWidget(self.try_btn)
        self.form.addLayout(controls)
        self.form.addSpacing(16)
        self.try_result = label("The cleaned-up version shows here.", "resultHint", wrap=True)
        self.try_result.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.try_result.setAccessibleName("Cleaned-up text")
        self.form.addWidget(self.try_result)
        self.form.addSpacing(6)
        self.try_note = label(role="muted", wrap=True)
        self.form.addWidget(self.try_note)
        self.form.addStretch()

        self.load(cfg)
        for row in (self.grammar_row, self.slang_row, self.tone_row, self.names_row):
            row.switch.toggled.connect(self._changed)

    def _switch(self, title, helper):
        row = SwitchRow(title, helper)
        self.form.addWidget(row)
        return row

    def load(self, cfg):
        self._loading = True
        self.cfg = dict(cfg)
        self.grammar_row.switch.set_now(cfg["grammar"])
        self.slang_row.switch.set_now(cfg["keep_slang"])
        self.tone_row.switch.set_now(cfg["match_tone"])
        self.names_row.switch.set_now(cfg["fix_names"])
        self._sync_enabled()
        self._loading = False

    def _sync_enabled(self):
        on = self.grammar_row.switch.isChecked()
        for row in (self.slang_row, self.tone_row):
            row.setEnabled(on)

    def _changed(self, *_):
        if self._loading:
            return
        self._sync_enabled()
        cfg = dict(self.cfg,
                   grammar=self.grammar_row.switch.isChecked(),
                   keep_slang=self.slang_row.switch.isChecked(),
                   match_tone=self.tone_row.switch.isChecked(),
                   fix_names=self.names_row.switch.isChecked())
        try:
            config.save(cfg)
        except OSError as e:
            self.saved_note.setText(f"Couldn't save: {e}")
            set_role(self.saved_note, "error")
            return
        self.cfg = cfg
        self.saved_note.setText("Saved. Changes apply right away.")
        set_role(self.saved_note, "muted")
        self.saved.emit(cfg)

    # ---- grammar model status
    def on_grammar(self, state, words):
        short = {"off": "Off", "starting": "Starting", "ready": "Ready", "paused": "Paused",
                 "error": "Needs attention", "missing": "Not set up"}
        self.status.set_status(state, short.get(state, state))
        if state == "ready":
            self.status_help.setText(f"{words}. Runs on your graphics card. Nothing you say leaves this PC.")
        elif state == "paused":
            self.status_help.setText(f"{words}, so the game gets the graphics memory. It starts "
                                     "again by itself when you close the game. Turn off game "
                                     "mode in Settings to keep it running.")
        elif state == "off":
            self.status_help.setText("Off, so it isn't using any graphics memory. Turn on "
                                     "\"Fix grammar and punctuation\" below to start it.")
        else:
            self.status_help.setText(words)
        set_role(self.status_help, "error" if state in ("error", "missing") else "muted")

    # ---- try it
    def _try(self):
        text = self.try_input.toPlainText().strip()
        if not text:
            self.try_note.setText("Type a sentence above first.")
            self.try_input.setFocus()
            return
        self.try_btn.setEnabled(False)
        self.try_note.setText("Cleaning up…")
        self.tryRequested.emit(text, self.try_target.currentData())

    def on_tried(self, result):
        self.try_btn.setEnabled(True)
        self.try_result.setText(result["text"])
        set_role(self.try_result, "result")
        took = f"{result['latency']:.2f} s"
        if result["changed"]:
            note = f"Cleaned up by the grammar model in {took}."
        elif not self.cfg["grammar"]:
            note = "Grammar fixing is off, so only names and your corrections were applied."
        elif self.status.state != "ready":
            note = "The grammar model isn't ready yet, so only names and your corrections were applied."
        else:
            note = f"Kept as it was ({took}). Either it was already fine, or the model's version changed too much to trust."
        self.try_note.setText(note)


# --------------------------------------------------------------- the window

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
        for i, name in enumerate(("Dictation", "Cleanup", "Settings")):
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
        self.cleanup = CleanupPage(cfg)
        self.settings = SettingsPage(cfg, microphones)
        self.stack.addWidget(self.dictation)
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
