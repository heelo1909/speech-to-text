"""Small building blocks shared by the tabs: labels, buttons, switch rows, scene banners."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout,
                               QLabel, QPushButton,
                               QVBoxLayout)

from .scene import SceneCard
from .widgets import Switch


def banner(lead, seed):
    """A slim scene strip at the top of a tab, with one sentence on its calm left side.
    The tab already says which page this is, so the strip doesn't repeat it."""
    card = SceneCard(seed=seed, horizon=0.55, show_grid=False)
    card.setFixedHeight(84)
    box = QVBoxLayout(card)
    box.setContentsMargins(28, 0, 28, 0)
    text = label(lead, "bannerLead", wrap=True)
    text.setMaximumWidth(400)
    box.addWidget(text, 0, Qt.AlignVCenter)
    card.lead = text
    return card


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
