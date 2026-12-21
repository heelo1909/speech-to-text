"""Notes tab: voice notes saved on this computer, with search, editing, tidying and delete."""

import html
import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLayout, QLineEdit,
                               QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ... import config
from .. import theme as T
from ..common import banner, button, label
from ..widgets import EmptyPlot, check_icon, copy_icon


def when(created):
    """'Today 14:05', 'Yesterday 09:12' or 'Mar 3, 18:40'."""
    t = time.localtime(created)
    today = time.localtime()
    clock = time.strftime("%H:%M", t)
    if t[:3] == today[:3]:
        return f"Today {clock}"
    if time.strftime("%Y%m%d", t) == time.strftime("%Y%m%d", time.localtime(time.time() - 86400)):
        return f"Yesterday {clock}"
    return time.strftime("%b %d, ", t).replace(" 0", " ") + clock


def highlighted(text, query):
    """The note as rich text, with search matches marked in cyan."""
    if not query:
        return html.escape(text).replace("\n", "<br>")
    low, q, out, i = text.lower(), query.lower(), [], 0
    while True:
        j = low.find(q, i)
        if j < 0:
            break
        out.append(html.escape(text[i:j]))
        out.append(f'<span style="background:{T.CYAN}; color:{T.INK};">{html.escape(text[j:j + len(q)])}</span>')
        i = j + len(q)
    out.append(html.escape(text[i:]))
    return "".join(out).replace("\n", "<br>")


class NoteCard(QFrame):
    """One note. Double-click the text (or Edit) to change it; Ctrl+Enter saves, Esc cancels."""

    ACTIONS_H = 36

    def __init__(self, note, page):
        super().__init__()
        self.note, self.page = note, page
        self.editing = False
        self.confirming = False
        self.setProperty("role", "row")
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 14, 0, 12)
        box.setSpacing(6)

        meta = QHBoxLayout()
        meta.setSpacing(10)
        self.meta = label(self._meta_text(), "muted")
        self.meta.setFont(T.font(14, tabular=True))
        meta.addWidget(self.meta)
        meta.addStretch()
        self.copy = QPushButton()
        self.copy.setProperty("kind", "icon")
        self.copy.setCursor(Qt.PointingHandCursor)
        self.copy.setIcon(copy_icon())
        self.copy.setIconSize(QSize(18, 18))
        self.copy.setFixedSize(34, 34)
        self.copy.setToolTip("Copy")
        self.copy.setAccessibleName("Copy this note")
        self.copy.clicked.connect(self._copy)
        meta.addWidget(self.copy)
        box.addLayout(meta)

        self.text = label(wrap=True)
        self.text.setTextFormat(Qt.RichText)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.text.setAccessibleName("Note")
        if note.get("grammar") and note.get("raw") and note["raw"] != note["text"]:
            self.text.setToolTip(f"What Whisper heard: {note['raw']}")
        self.text.installEventFilter(self)
        box.addWidget(self.text)

        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Edit note")
        self.editor.setTabChangesFocus(True)
        self.editor.installEventFilter(self)
        self.editor.hide()
        box.addWidget(self.editor)

        self.problem = label("", "muted", wrap=True)
        self.problem.hide()
        box.addWidget(self.problem)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.edit_btn = button("Edit", "ghost")
        self.tidy_btn = button("Tidy", "ghost")
        self.delete_btn = button("Delete", "ghost")
        self.save_btn = button("Save", "primary")
        self.cancel_btn = button("Cancel", "ghost")
        self.edit_btn.clicked.connect(self.start_edit)
        self.tidy_btn.clicked.connect(self._tidy)
        self.delete_btn.clicked.connect(self._delete)
        self.save_btn.clicked.connect(self._save)
        self.cancel_btn.clicked.connect(self._cancel)
        for b in (self.edit_btn, self.tidy_btn, self.delete_btn, self.save_btn, self.cancel_btn):
            actions.addWidget(b)
        actions.addStretch()
        self.save_btn.hide()
        self.cancel_btn.hide()
        box.addLayout(actions)
        self.set_query("")

    def _meta_text(self):
        bits = [when(self.note["created"])]
        if self.note.get("seconds"):
            mins, secs = divmod(int(round(self.note["seconds"])), 60)
            bits.append(f"{mins} min {secs} s" if mins else f"{secs} s")
        if self.note.get("grammar"):
            bits.append("tidied")
        if self.note.get("edited"):
            bits.append("edited")
        return "  ·  ".join(bits)

    def set_query(self, query):
        self.text.setText(highlighted(self.note["text"], query))

    def set_grammar_ready(self, ready):
        self.tidy_btn.setEnabled(ready)
        self.tidy_btn.setToolTip("" if ready else "Tidying needs the grammar model. Turn it on in the Cleanup tab.")

    def show_problem(self, words):
        self.tidy_btn.setText("Tidy")
        self.problem.setText(words)
        self.problem.setVisible(bool(words))
        self.page.refit(self)

    # ---- sizing: wrapped labels don't report their real height inside scroll areas
    def hasHeightForWidth(self):
        return False

    def fit(self, width):
        fm = self.text.fontMetrics()
        if self.editing:
            body = 150
        else:
            body = fm.boundingRect(0, 0, max(80, width), 100_000, Qt.TextWordWrap, self.note["text"]).height()
        extra = 0
        if self.problem.isVisible():
            pm = self.problem.fontMetrics()
            extra = pm.boundingRect(0, 0, max(80, width), 10_000, Qt.TextWordWrap, self.problem.text()).height() + 6
        self.editor.setFixedHeight(150)
        self.setFixedHeight(14 + 34 + 6 + body + 6 + extra + self.ACTIONS_H + 12 + 4)

    # ---- actions
    def eventFilter(self, obj, event):
        if not hasattr(self, "editor"):
            return super().eventFilter(obj, event)
        if obj is self.text and event.type() == QEvent.MouseButtonDblClick:
            self.start_edit()
            return True
        if obj is self.editor and event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Escape:
                self._cancel()
                return True
            if event.key() in (Qt.Key_Return, Qt.Key_Enter) and event.modifiers() & Qt.ControlModifier:
                self._save()
                return True
        return super().eventFilter(obj, event)

    def start_edit(self):
        self.editing = True
        self.editor.setPlainText(self.note["text"])
        for w in (self.text, self.edit_btn, self.tidy_btn, self.delete_btn, self.copy):
            w.hide()
        for w in (self.editor, self.save_btn, self.cancel_btn):
            w.show()
        self.page.refit(self)
        self.editor.setFocus()
        self.editor.moveCursor(self.editor.textCursor().MoveOperation.End)

    def _end_edit(self):
        self.editing = False
        for w in (self.editor, self.save_btn, self.cancel_btn):
            w.hide()
        for w in (self.text, self.edit_btn, self.tidy_btn, self.delete_btn, self.copy):
            w.show()
        self.page.refit(self)

    def _save(self):
        text = self.editor.toPlainText().strip()
        if text and text != self.note["text"]:
            self.page.updateRequested.emit(self.note["id"], text)
        self._end_edit()

    def _cancel(self):
        self._end_edit()

    def _tidy(self):
        self.tidy_btn.setText("Tidying…")
        self.tidy_btn.setEnabled(False)
        self.problem.hide()
        self.page.tidying = self.note["id"]
        self.page.tidyRequested.emit(self.note["id"])

    def _delete(self):
        if self.confirming:
            self.page.deleteRequested.emit(self.note["id"])
            return
        self.confirming = True
        self.delete_btn.setText("Delete this note?")
        self.delete_btn.setProperty("kind", "danger")
        self.delete_btn.style().unpolish(self.delete_btn)
        self.delete_btn.style().polish(self.delete_btn)
        QTimer.singleShot(4000, self, self._unconfirm)

    def _unconfirm(self):
        self.confirming = False
        self.delete_btn.setText("Delete")
        self.delete_btn.setProperty("kind", "ghost")
        self.delete_btn.style().unpolish(self.delete_btn)
        self.delete_btn.style().polish(self.delete_btn)

    def _copy(self):
        QApplication.clipboard().setText(self.note["text"])
        self.copy.setIcon(check_icon())
        self.copy.setToolTip("Copied")
        QTimer.singleShot(1400, self, lambda: (self.copy.setIcon(copy_icon()), self.copy.setToolTip("Copy")))


class NotesPage(QWidget):
    updateRequested = Signal(str, str)
    deleteRequested = Signal(str)
    tidyRequested = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = dict(cfg)
        self.notes = []
        self.cards = {}
        self.grammar_ready = False
        self.tidying = ""

        page = QVBoxLayout(self)
        page.setContentsMargins(0, 24, 0, 0)
        page.setSpacing(0)
        self.banner = banner("", seed=53)
        self.lead = self.banner.lead
        page.addWidget(self.banner)
        self.set_hotkey(cfg)

        bar = QHBoxLayout()
        bar.setContentsMargins(0, 20, 12, 8)
        bar.setSpacing(16)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search notes")
        self.search.setAccessibleName("Search notes")
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(420)
        self.search.textChanged.connect(self._filter)
        self.count = label("", "muted")
        bar.addWidget(self.search, 1)
        bar.addWidget(self.count)
        bar.addStretch()
        page.addLayout(bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        self.rows = QVBoxLayout(body)
        self.rows.setContentsMargins(0, 0, 12, 20)
        self.rows.setSpacing(0)
        self.rows.setSizeConstraint(QLayout.SetMinimumSize)
        self.empty = QWidget()
        empty_row = QHBoxLayout(self.empty)
        empty_row.setContentsMargins(0, 16, 0, 0)
        empty_row.setSpacing(18)
        empty_row.addWidget(EmptyPlot(), 0, Qt.AlignTop)
        self.empty_text = label("", "muted", wrap=True)
        empty_row.addWidget(self.empty_text, 1, Qt.AlignVCenter)
        self.rows.addWidget(self.empty)
        self.rows.addStretch()
        self.scroll.setWidget(body)
        page.addWidget(self.scroll, 1)
        self.scroll.viewport().installEventFilter(self)
        self._filter()

    def set_hotkey(self, cfg):
        self.cfg = dict(cfg)
        key = config.pretty_key(cfg["hotkey"])
        audio = (" It records your mic and what's playing on this computer."
                 if cfg.get("note_computer_audio") and config.IS_WINDOWS else "")
        self.lead.setMaximumWidth(560)
        self.lead.setText(f"Press Shift + {key} to start a note, and {key} again to stop.{audio}")
        self.key = key

    # ---- engine updates
    def on_notes(self, notes):
        self.notes = list(notes)
        self.tidying = ""
        self._rebuild()

    def on_problem(self, words):
        card = self.cards.get(self.tidying)
        self.tidying = ""
        if card is not None:
            card.show_problem(words)
            card.set_grammar_ready(self.grammar_ready)
            QTimer.singleShot(6000, card, lambda: card.show_problem(""))

    def on_grammar(self, state, _words=""):
        self.grammar_ready = state == "ready" and bool(self.cfg.get("grammar"))
        for card in self.cards.values():
            card.set_grammar_ready(self.grammar_ready)

    # ---- list
    def _width(self):
        return self.scroll.viewport().width() - self.rows.contentsMargins().right()

    def refit(self, card):
        card.fit(self._width())

    def eventFilter(self, obj, event):
        if obj is self.scroll.viewport() and event.type() == QEvent.Resize:
            width = self._width()
            for card in self.cards.values():
                card.fit(width)
        return super().eventFilter(obj, event)

    def _rebuild(self):
        editing = {nid for nid, c in self.cards.items() if c.editing}
        for card in self.cards.values():
            self.rows.removeWidget(card)
            card.deleteLater()
        self.cards = {}
        for i, note in enumerate(self.notes):
            card = NoteCard(note, self)
            card.set_grammar_ready(self.grammar_ready)
            self.cards[note["id"]] = card
            self.rows.insertWidget(1 + i, card)
            if note["id"] in editing:
                card.start_edit()
        self._filter()

    def _filter(self, *_):
        q = self.search.text().strip()
        shown = 0
        for note in self.notes:
            card = self.cards[note["id"]]
            match = not q or q.lower() in note["text"].lower()
            card.setVisible(match)
            if match:
                card.set_query(q)
                card.fit(self._width())
                shown += 1
        total = len(self.notes)
        self.count.setText(f"{shown} of {total}" if q else f"{total} note{'s' if total != 1 else ''}")
        self.empty.setVisible(shown == 0)
        self.empty_text.setText(
            f"No notes match \u201c{q}\u201d." if q and total else
            f"No notes yet. Press Shift + {self.key} to start one, and {self.key} again to stop. "
            "Notes are saved on this computer and never leave it.")
