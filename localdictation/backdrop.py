"""The window's background: quiet geometric drawings made from plotting-paper motifs.

Every tab gets its own composition: a different seed picks which motifs appear, where,
and how big, so the window never looks like one image repeated. Everything is faint
(a few percent opacity) and kept mostly to the right side and bottom, away from text.
"""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from . import theme as T


def _ink(hex_colour, alpha):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


def _pen(hex_colour, alpha, width=1.0, dash=False):
    pen = QPen(_ink(hex_colour, alpha), width)
    pen.setCapStyle(Qt.RoundCap)
    if dash:
        pen.setDashPattern([2, 4])
    return pen


# ------------------------------------------------------------------ motifs
# Each motif draws inside `r` using `rng`, so the same seed always gives the same art.

def graph_paper(p, r, rng):
    minor = rng.choice((10, 12, 14))
    p.setPen(_pen(T.FADER, 0.028))
    x = r.left()
    while x <= r.right():
        p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        x += minor
    y = r.top()
    while y <= r.bottom():
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        y += minor
    p.setPen(_pen(T.FADER, 0.055))
    step = minor * 5
    x = r.left()
    while x <= r.right():
        p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
        x += step
    y = r.top()
    while y <= r.bottom():
        p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        y += step


def scatter_plot(p, r, rng):
    """Axes with ticks, noisy points along a curve, and the fitted curve through them."""
    p.setPen(_pen(T.FADER, 0.09))
    origin = QPointF(r.left(), r.bottom())
    p.drawLine(origin, QPointF(r.right(), r.bottom()))
    p.drawLine(origin, QPointF(r.left(), r.top()))
    for i in range(1, 9):
        x = r.left() + r.width() * i / 9
        p.drawLine(QPointF(x, r.bottom()), QPointF(x, r.bottom() + 4))
        y = r.bottom() - r.height() * i / 9
        p.drawLine(QPointF(r.left() - 4, y), QPointF(r.left(), y))
    kind = rng.choice(("rise", "wave", "decay"))

    def curve(t):
        if kind == "rise":
            return 1 / (1 + math.exp(-10 * (t - 0.5)))
        if kind == "wave":
            return 0.5 + 0.35 * math.sin(t * math.pi * 2.2 + 0.6)
        return math.exp(-3 * t) * 0.9 + 0.05

    path = QPainterPath()
    for i in range(61):
        t = i / 60
        pt = QPointF(r.left() + t * r.width(), r.bottom() - curve(t) * r.height())
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    p.setPen(_pen(T.PAPER, 0.075, 1.4))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.NoPen)
    for i in range(rng.randint(26, 44)):
        t = rng.random()
        y = curve(t) + rng.gauss(0, 0.07)
        pt = QPointF(r.left() + t * r.width(), r.bottom() - max(0, min(1, y)) * r.height())
        accent = i % 17 == 0
        p.setBrush(_ink(T.LAMP, 0.35) if accent else _ink(T.PAPER, 0.11))
        p.drawEllipse(pt, 2.2 if accent else 1.7, 2.2 if accent else 1.7)


def polar(p, r, rng):
    """Concentric rings, spokes, and points plotted by angle and distance."""
    c = r.center()
    radius = min(r.width(), r.height()) / 2
    rings = rng.randint(4, 6)
    p.setBrush(Qt.NoBrush)
    for i in range(1, rings + 1):
        p.setPen(_pen(T.FADER, 0.07 if i == rings else 0.045))
        rr = radius * i / rings
        p.drawEllipse(c, rr, rr)
    spokes = rng.choice((12, 16, 24))
    p.setPen(_pen(T.FADER, 0.04))
    for i in range(spokes):
        a = 2 * math.pi * i / spokes
        p.drawLine(c, QPointF(c.x() + radius * math.cos(a), c.y() + radius * math.sin(a)))
    start = rng.randint(0, 359)
    p.setPen(_pen(T.LAMP, 0.28, 1.6))
    arc = QRectF(c.x() - radius * 0.66, c.y() - radius * 0.66, radius * 1.32, radius * 1.32)
    p.drawArc(arc, start * 16, rng.randint(40, 110) * 16)
    p.setPen(Qt.NoPen)
    p.setBrush(_ink(T.PAPER, 0.12))
    for _ in range(rng.randint(14, 24)):
        a, d = rng.uniform(0, 2 * math.pi), radius * math.sqrt(rng.random())
        p.drawEllipse(QPointF(c.x() + d * math.cos(a), c.y() + d * math.sin(a)), 1.6, 1.6)


def traces(p, r, rng):
    """Stacked signal lines, like a multi-channel plot."""
    lines = rng.randint(3, 5)
    p.setBrush(Qt.NoBrush)
    for n in range(lines):
        base = r.top() + r.height() * (n + 0.5) / lines
        amp = r.height() / lines * rng.uniform(0.22, 0.4)
        f1, f2, ph = rng.uniform(1.5, 4), rng.uniform(6, 11), rng.uniform(0, 6)
        path = QPainterPath()
        steps = int(r.width() / 3)
        for i in range(steps + 1):
            t = i / steps
            y = base + amp * (0.7 * math.sin(2 * math.pi * f1 * t + ph) + 0.3 * math.sin(2 * math.pi * f2 * t))
            pt = QPointF(r.left() + t * r.width(), y)
            path.moveTo(pt) if i == 0 else path.lineTo(pt)
        p.setPen(_pen(T.FADER, 0.035, 1.0, dash=True))
        p.drawLine(QPointF(r.left(), base), QPointF(r.right(), base))
        p.setPen(_pen(T.PAPER, 0.07 if n else 0.09, 1.3))
        p.drawPath(path)


def lattice(p, r, rng):
    """A triangle lattice with a few cells shaded."""
    side = rng.choice((26, 32, 38))
    h = side * math.sqrt(3) / 2
    p.save()
    p.setClipRect(r)
    rows = int(r.height() / h) + 2
    cols = int(r.width() / side) + 2
    for row in range(rows):
        for col in range(cols):
            x = r.left() + col * side + (side / 2 if row % 2 else 0)
            y = r.top() + row * h
            tri = QPainterPath()
            tri.moveTo(x, y)
            tri.lineTo(x + side, y)
            tri.lineTo(x + side / 2, y + h)
            tri.closeSubpath()
            shade = rng.random() < 0.06
            p.setBrush(_ink(T.LAMP, 0.05) if shade else Qt.NoBrush)
            p.setPen(_pen(T.FADER, 0.04))
            p.drawPath(tri)
    p.restore()


def constellation(p, r, rng):
    """Points joined to their nearest neighbours."""
    pts = [QPointF(rng.uniform(r.left(), r.right()), rng.uniform(r.top(), r.bottom()))
           for _ in range(rng.randint(9, 15))]
    p.setPen(_pen(T.FADER, 0.07))
    for a in pts:
        near = sorted(pts, key=lambda b: (a.x() - b.x()) ** 2 + (a.y() - b.y()) ** 2)[1:3]
        for b in near:
            p.drawLine(a, b)
    for i, a in enumerate(pts):
        p.setPen(_pen(T.FADER, 0.11))
        p.setBrush(_ink(T.SLATE, 1.0))
        size = 3.2 if i % 5 == 0 else 2.2
        p.drawEllipse(a, size, size)
        if i == 0:
            p.setPen(_pen(T.LAMP, 0.32))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(a, 7, 7)


def histogram(p, r, rng):
    bars = rng.randint(10, 18)
    w = r.width() / bars
    peak = rng.uniform(0.3, 0.7)
    p.setBrush(Qt.NoBrush)
    for i in range(bars):
        t = (i + 0.5) / bars
        hgt = math.exp(-((t - peak) ** 2) / 0.04) * 0.85 + rng.uniform(0.03, 0.12)
        bar = QRectF(r.left() + i * w + 2, r.bottom() - hgt * r.height(), w - 4, hgt * r.height())
        p.setPen(_pen(T.FADER, 0.07))
        p.drawRect(bar)
    p.setPen(_pen(T.FADER, 0.09))
    p.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.right(), r.bottom()))


def marks(p, r, rng):
    """Registration crosshairs and a ruler of ticks."""
    p.setPen(_pen(T.FADER, 0.12))
    p.setBrush(Qt.NoBrush)
    for _ in range(rng.randint(2, 4)):
        c = QPointF(rng.uniform(r.left(), r.right()), rng.uniform(r.top(), r.bottom()))
        p.drawLine(QPointF(c.x() - 7, c.y()), QPointF(c.x() + 7, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - 7), QPointF(c.x(), c.y() + 7))
        p.drawEllipse(c, 4, 4)
    y = r.bottom()
    p.setPen(_pen(T.FADER, 0.08))
    x, i = r.left(), 0
    while x <= r.right():
        p.drawLine(QPointF(x, y), QPointF(x, y - (8 if i % 5 == 0 else 4)))
        x += 8
        i += 1


MOTIFS = [scatter_plot, polar, traces, lattice, constellation, histogram]


def compose(p, w, h, seed):
    """One composition: graph paper in a corner, then 3-4 different motifs in the
    right-hand and bottom areas, plus a few marks."""
    rng = random.Random(seed)
    p.setRenderHint(QPainter.Antialiasing)

    corner = QRectF(w * rng.uniform(0.55, 0.68), h * rng.uniform(0.0, 0.08),
                    w * 0.42, h * rng.uniform(0.35, 0.5))
    graph_paper(p, corner, rng)

    picks = rng.sample(MOTIFS, 4)
    size = lambda lo, hi: min(w, h) * rng.uniform(lo, hi)  # noqa: E731
    s1 = size(0.28, 0.38)
    s2 = size(0.20, 0.28)
    spots = [
        QRectF(w - s1 - w * 0.04, h * rng.uniform(0.10, 0.22), s1, s1 * rng.uniform(0.7, 1.0)),
        QRectF(w * rng.uniform(0.62, 0.74), h - s2 - h * 0.05, s2 * 1.4, s2),
        QRectF(w * rng.uniform(0.30, 0.46), h - s2 * 0.8 - h * 0.03, s2 * 1.2, s2 * 0.8),
        QRectF(w - s2 - w * 0.03, h * rng.uniform(0.48, 0.58), s2, s2),
    ]
    for motif, spot in zip(picks, spots):
        motif(p, spot, rng)
    marks(p, QRectF(w * 0.5, h * 0.05, w * 0.47, h * 0.9), rng)

    # Calm the reading area: fade the art out toward the left, where text and controls sit.
    fade = QLinearGradient(0, 0, w, 0)
    fade.setColorAt(0.0, _ink(T.SLATE, 0.85))
    fade.setColorAt(0.45, _ink(T.SLATE, 0.6))
    fade.setColorAt(0.72, _ink(T.SLATE, 0.0))
    p.fillRect(QRectF(0, 0, w, h), fade)


class Backdrop(QWidget):
    """The main window's background. Holds the page content on top of the art."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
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
            compose(painter, self.width(), self.height(), seed=1009 + 7919 * self.variant)
            painter.end()
            self._cache, self._cache_key = pm, key
        QPainter(self).drawPixmap(0, 0, self._cache)
