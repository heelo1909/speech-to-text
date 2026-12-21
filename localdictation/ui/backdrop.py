"""The window's background: quiet, so the scene cards carry the illustration.

Night blue deepening toward the top, a violet glow from the top-right corner as if the
sunset were just out of frame, a few faint lavender rings spreading from it, and a very
faint cyan floor grid along the bottom. Each tab shifts the glow a little, so switching
tabs feels alive without adding clutter.
"""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from . import theme as T


def _ink(hex_colour, alpha):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


def compose(p, w, h, variant):
    p.setRenderHint(QPainter.Antialiasing)
    depth = QLinearGradient(0, 0, 0, h)
    depth.setColorAt(0.0, QColor(T.INK))
    depth.setColorAt(0.55, QColor(T.NIGHT))
    depth.setColorAt(1.0, QColor(T.NIGHT))
    p.fillRect(0, 0, w, h, depth)

    centre = QPointF(w * (0.92 - 0.06 * variant), -h * 0.10)
    glow = QRadialGradient(centre, max(w, h) * 0.8)
    glow.setColorAt(0.0, _ink(T.VIOLET, 0.20))
    glow.setColorAt(0.25, _ink(T.MAGENTA, 0.05))
    glow.setColorAt(0.6, _ink(T.VIOLET, 0.03))
    glow.setColorAt(1.0, _ink(T.VIOLET, 0.0))
    p.fillRect(0, 0, w, h, glow)
    p.setBrush(Qt.NoBrush)
    for k in range(1, 6):
        radius = max(w, h) * 0.18 * k
        p.setPen(QPen(_ink(T.LAVENDER, 0.05 - 0.007 * k), 1))
        p.drawEllipse(centre, radius, radius)

    # A floor grid in perspective along the bottom, fading out upward.
    top, vanish = h * 0.80, QPointF(w * 0.5, h * 0.62)
    for k in range(1, 7):
        y = top + (h - top) * (k / 6) ** 1.7
        p.setPen(QPen(_ink(T.CYAN, 0.018 + 0.01 * k / 6), 1))
        p.drawLine(QPointF(0, y), QPointF(w, y))
    for k in range(-10, 11):
        p.setPen(QPen(_ink(T.CYAN, 0.022), 1))
        x = vanish.x() + k * w * 0.12
        start_t = (top - vanish.y()) / (h - vanish.y())
        p.drawLine(QPointF(vanish.x() + (x - vanish.x()) * start_t, top), QPointF(x, h))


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
            pm.fill(QColor(T.NIGHT))
            painter = QPainter(pm)
            compose(painter, self.width(), self.height(), self.variant)
            painter.end()
            self._cache, self._cache_key = pm, key
        QPainter(self).drawPixmap(0, 0, self._cache)
