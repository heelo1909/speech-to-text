"""Settings tab: hotkey, microphone, speech model, gaming, vocabulary and startup."""


from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QPlainTextEdit, QProgressBar,
                               QScrollArea, QVBoxLayout, QWidget)

from ... import __version__

from ... import config
from ..common import SwitchRow, banner, button, divider, label, set_role


HOTKEYS = [("Right Ctrl", "right ctrl"), ("Right Alt", "right alt"), ("Right Shift", "right shift"),
           ("Caps Lock", "caps lock"), ("F8", "f8"), ("F9", "f9"), ("F10", "f10"),
           ("Scroll Lock", "scroll lock"), ("Pause", "pause"), ("Insert", "insert")]
NOISE_LEVELS = [("Off", "off"), ("Light", "light"), ("Strong", "strong")]
LANGUAGES = [("English", "en"), ("Detect automatically", "auto")]
SPEECH_MODELS = [("Fast (large-v3-turbo)", "large-v3-turbo"),
                 ("Most accurate (large-v3)", "large-v3")]
FIXES_HELP = "One per line, written as: what it hears = what to type. For example: chat gpt = ChatGPT"


class SettingsPage(QWidget):
    saved = Signal(dict)
    checkUpdates = Signal()
    installUpdate = Signal()
    openDownloads = Signal()

    def __init__(self, cfg, microphones):
        super().__init__()
        self.cfg = dict(cfg)
        self.microphones = microphones
        self._loading = False

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.setSpacing(0)
        page.addWidget(banner("Your hotkey, microphone, and how dictation behaves while "
                              "you talk.", seed=37))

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
                    "Most accurate is about twice as slow and uses 0.6 GB more graphics memory. "
                    "Try it if it often mishears you.")
        self.noise = QComboBox()
        self._field("Noise reduction", self.noise,
                    "Turns down fans, hiss and game music. Whisper already handles most noise, "
                    "so leave it off unless you're somewhere loud.")

        self._section("While you talk")
        self.hands_row = self._switch("Hands-free with a double tap",
                                      "Double-tap the hotkey to keep listening without holding it. "
                                      "Tap once more to finish, or press Esc to throw it away.")
        self.box_row = self._switch("Show the talk box",
                                    "A small box at the bottom of the screen shows it's listening.")
        self.live_row = self._switch("Show words as you speak",
                                     "Updates about once a second while you hold the key. "
                                     "Uses a little more GPU.")
        self.notes_audio_row = self._switch(
            "Notes record computer audio",
            "Shift + hotkey starts a note. Besides your mic, it records what's playing on this "
            "computer, like a call or a video, only while the note is on." if config.IS_WINDOWS else
            "Not available on Mac yet: notes use the microphone only.")
        self.notes_audio_row.setEnabled(config.IS_WINDOWS)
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

        self._section("Updates")
        self.updates_row = self._switch("Check for updates automatically",
                                        "Asks GitHub for the newest version now and then. "
                                        "Nothing about you is sent.")
        self.update_text = label(f"You have version {__version__}.", "field", wrap=True)
        self.update_detail = label("", "muted", wrap=True)
        self.update_bar = QProgressBar()
        self.update_bar.setTextVisible(False)
        self.update_bar.setRange(0, 100)
        self.update_bar.hide()
        update_buttons = QHBoxLayout()
        update_buttons.setSpacing(10)
        self.update_check_btn = button("Check for updates")
        self.update_install_btn = button("Restart to update", "primary")
        self.update_open_btn = button("Download", "primary")
        self.update_check_btn.clicked.connect(self.checkUpdates)
        self.update_install_btn.clicked.connect(self.installUpdate)
        self.update_open_btn.clicked.connect(self.openDownloads)
        self.update_install_btn.hide()
        self.update_open_btn.hide()
        for b in (self.update_install_btn, self.update_open_btn, self.update_check_btn):
            update_buttons.addWidget(b)
        update_buttons.addStretch()
        self.form.addSpacing(8)
        for w in (self.update_text, self.update_detail, self.update_bar):
            self.form.addWidget(w)
            self.form.addSpacing(6)
        self.form.addLayout(update_buttons)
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
                    self.hands_row, self.game_row, self.game_pause_row, self.notes_audio_row,
                    self.updates_row):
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
        self.notes_audio_row.switch.set_now(cfg["note_computer_audio"] and config.IS_WINDOWS)
        self.updates_row.switch.set_now(cfg["check_updates"])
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
        if config.IS_WINDOWS:
            cfg["note_computer_audio"] = self.notes_audio_row.switch.isChecked()
        cfg["check_updates"] = self.updates_row.switch.isChecked()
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

    # ---- updates
    def on_update(self, st):
        """Show the updater's state (see core/updater.py)."""
        state, version = st.get("state"), st.get("version", "")
        current = st.get("current", __version__)
        text, detail = f"You have version {current}.", ""
        self.update_bar.setVisible(state == "downloading")
        self.update_install_btn.setVisible(state == "ready")
        self.update_open_btn.setVisible(state == "available")
        self.update_check_btn.setEnabled(state not in ("checking", "downloading"))
        if state == "checking":
            detail = "Checking for updates…"
        elif state == "none":
            detail = "That's the newest version."
        elif state == "available":
            text = f"Version {version} is out. You have {current}."
            detail = ("Download the new installer from GitHub and run it." if config.IS_WINDOWS
                      else "Download the new version from GitHub.")
            self.update_open_btn.setText(f"Download version {version}")
        elif state == "downloading":
            text = f"Downloading version {version}…"
            detail = f"{st.get('percent', 0)}%"
            self.update_bar.setValue(int(st.get("percent", 0)))
        elif state == "ready":
            text = f"Version {version} is ready to install."
            detail = "It installs when you restart the app, or the next time you quit it."
        elif state == "error":
            detail = st.get("error") or "The update check didn't work."
        self.update_text.setText(text)
        self.update_detail.setText(detail)
        set_role(self.update_detail, "error" if state == "error" else "muted")
