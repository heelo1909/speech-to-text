"""Cleanup tab: what gets fixed after Whisper, the grammar model's status, and Try it."""


from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout,
                               QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget)

from ... import config
from ..common import SwitchRow, banner, button, label, set_role
from ..widgets import (StatusLamp)


TRY_TARGETS = [("Any app", ""), ("Discord", "discord"), ("Word", "winword"), ("VS Code", "code")]


class CleanupPage(QWidget):
    """Switches for each cleanup step, applied right away, and a box to try them out."""

    saved = Signal(dict)
    tryRequested = Signal(str, str)        # text, app
    setupRequested = Signal()              # download the grammar model

    def __init__(self, cfg):
        super().__init__()
        self.cfg = dict(cfg)
        self._loading = False

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.addWidget(banner("Choose what gets fixed after Whisper hears you, and try it "
                              "on your own words.", seed=23))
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
        self.status = StatusLamp(chip=False)
        self.status.set_status("off", "Off")
        status_row.addWidget(self.status)
        status_row.addStretch()
        self.form.addLayout(status_row)
        self.form.addSpacing(6)
        self.status_help = label("Runs on your graphics card. Nothing you say leaves this PC.",
                                 "muted", wrap=True)
        self.form.addWidget(self.status_help)
        self.setup_btn = button("Download the grammar model", "primary")
        self.setup_btn.clicked.connect(self._setup)
        self.setup_btn.hide()
        setup_row = QHBoxLayout()
        setup_row.setContentsMargins(0, 12, 0, 0)
        setup_row.addWidget(self.setup_btn)
        setup_row.addStretch()
        self.form.addLayout(setup_row)

        self.form.addSpacing(30)
        self.form.addWidget(label("What gets fixed", "section"))
        self.form.addSpacing(10)
        self.grammar_row = self._switch(
            "Fix grammar and punctuation",
            "Punctuation, capitals and grammar, minus the ums. Say \"3, no wait, 4\" and it "
            "types 4. Uses about 2 GB of graphics memory while on.")
        self.slang_row = self._switch(
            "Keep my slang",
            "Leaves ngl, lowkey, gonna and fr as you said them. Off writes them out in full.")
        self.tone_row = self._switch(
            "Match tone to the app",
            "Casual in Discord and game chat, full sentences in Word and Outlook.")
        self.names_row = self._switch(
            "Fix names and places",
            "YouTube, iPhone, Valorant and 600 countries, capitals and cities, spelled right. "
            "Add your own town and friends in Settings.")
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
    def _setup(self):
        self.setup_btn.setEnabled(False)
        self.setup_btn.setText("Downloading…")
        self.setupRequested.emit()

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
        set_role(self.status_help, "error" if state == "error" else "muted")
        self.setup_btn.setVisible(state == "missing" or (state == "starting" and not self.setup_btn.isEnabled()))
        if state == "missing":
            self.setup_btn.setEnabled(True)
            self.setup_btn.setText("Download the grammar model")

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
