"""Dictation tab: the live scene, this session's numbers, and history."""

import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout,
                               QLayout, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ... import config
from .. import theme as T
from ..common import button, label, set_role
from ..scene import SceneCard
from ..recorder import RecorderStrip
from ..widgets import EmptyPlot, SpeedChart, StatTile, check_icon, copy_icon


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
        # on the calm left side, and the chart recorder drawing your voice along the bottom.
        self.card = SceneCard(seed=11, live=True)
        self.card.setMinimumHeight(210)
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
        self.meter = RecorderStrip()
        self.meter.setFixedHeight(56)
        live.addWidget(self.meter)
        page.addWidget(self.card)

        # This session: three numbers and a chart of how long each dictation took to type.
        # One solid panel holds the numbers and the chart, so they read as one thing. It's
        # hidden when the window is too short for it, so nothing overlaps (see resizeEvent).
        self.session = QWidget()
        session_box = QVBoxLayout(self.session)
        session_box.setContentsMargins(0, 26, 0, 0)
        session_box.setSpacing(10)
        session_box.addWidget(label("This session", "section"))
        panel = QFrame()
        panel.setProperty("role", "panel")
        session = QHBoxLayout(panel)
        session.setContentsMargins(24, 18, 16, 14)
        session.setSpacing(22)
        self.count_tile = StatTile("Dictations")
        self.words_tile = StatTile("Words")
        self.speed_tile = StatTile("Typical time")
        for tile in (self.count_tile, self.words_tile, self.speed_tile):
            session.addWidget(tile, 0, Qt.AlignVCenter)
        session.addSpacing(4)
        self.chart = SpeedChart()
        session.addWidget(self.chart, 1)
        session_box.addWidget(panel)
        page.addWidget(self.session)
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

    def resizeEvent(self, event):
        """Short window: drop the session numbers and shrink the live card, so the history
        still has room and nothing overlaps. Tall window: give the live card more height."""
        h = event.size().height()
        self.session.setVisible(h >= 640)
        self.card.setFixedHeight(max(210, min(360, int(h * 0.42))))
        super().resizeEvent(event)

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
                           "Let go when you're done. It types wherever your cursor is.")
        elif state == "listening":
            self.showing_result = False
            self.meter.start()
            self.card.clear_levels()
            self.card.set_lit(True)
            if detail == "Hands-free":
                self._show("Listening hands-free…", True,
                           f"Tap {self.key} when you're done, or press Esc to throw it away.")
            else:
                self._show("Listening…", True, f"Let go of {self.key} when you're done.")
        elif state == "transcribing":
            self.card.set_lit(False)
            self.meter.stop()
            self.caption.setText("Fixing grammar…" if detail == "Fixing grammar" else "Finishing up…")
        elif state == "error":
            self.meter.stop()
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
