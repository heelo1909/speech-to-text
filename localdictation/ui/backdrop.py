"""The window's background: quiet, so the scene cards carry the illustration.

Slate with a soft amber glow and a few faint dial rings spreading from the top-right
corner, as if the cards' horizon dial were lighting the whole window. Each tab shifts
the glow a little so switching tabs feels alive without adding clutter.
"""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import theme as T


def _ink(hex_colour, alpha):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


def compose(p, w, h, variant):
    p.setRenderHint(QPainter.Antialiasing)
    centre = QPointF(w * (0.92 - 0.06 * variant), -h * 0.12)
    glow = QRadialGradient(centre, max(w, h) * 0.75)
    glow.setColorAt(0.0, _ink(T.LAMP, 0.07))
    glow.setColorAt(0.5, _ink(T.LAMP, 0.02))
    glow.setColorAt(1.0, _ink(T.LAMP, 0.0))
    p.fillRect(0, 0, w, h, glow)
    p.setBrush(Qt.NoBrush)
    for k in range(1, 6):
        radius = max(w, h) * 0.18 * k
        p.setPen(QPen(_ink(T.LAMP, 0.045 - 0.006 * k), 1))
        p.drawEllipse(centre, radius, radius)


class Backdrop(QWidget):
    """The main window's background. Holds the page content on top."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.variant = 0
        self._cache = None
        self._cache_key = None

    def set_variant(self, variant):
        if variant != self.variant:
            self.variant = variant
            self.update()

    def paintEvent(self, _event):
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr, self.variant)
        if key != self._cache_key:
            pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(QColor(T.SLATE))
            painter = QPainter(pm)
            compose(painter, self.width(), self.height(), self.variant)
            painter.end()
            self._cache, self._cache_key = pm, key
        QPainter(self).drawPixmap(0, 0, self._cache)
