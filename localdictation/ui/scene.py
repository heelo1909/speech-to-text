"""'Signal horizon' at neon dusk: the app's illustration, drawn in code.

Layered hills made of sound waves under an electric-blue sky, a lavender dial setting into
a violet-to-magenta band, a cyan plotting grid in perspective catching the sunset, a dashed
trajectory with plotted points, and a few faint stars. It fills a card's right side and fades into the left, where
text sits. The front ridge can follow the microphone level, so the scene moves when you talk.
"""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QFrame

from . import theme as T

# Back to front: violet haze fading to the deepest night blue.
RIDGES = ["#2A2C7E", "#1D2266", "#141A4C", "#0C1236"]
SKY = ["#070B1F", "#0F1A52", "#1E33A0"]      # top, middle, just above the horizon
LAKE = "#0A1038"
CARD_EDGE = "#0E1638"                        # what the scene fades into on the left


def _ink(hex_colour, alpha=1.0):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


class Horizon:
    """One scene's fixed layout (from a seed), drawable at any size."""

    def __init__(self, seed, sun_x=0.74, horizon=0.58, show_grid=True, show_path=True):
        rng = random.Random(seed)
        self.sun_x = sun_x + rng.uniform(-0.04, 0.04)
        self.horizon = horizon
        self.show_grid, self.show_path = show_grid, show_path
        # Each ridge sums a few sine waves: far ridges are broad, near ones have more peaks.
        self.waves = [[(rng.uniform(2.0, 4.0) + i * 1.6 + k * rng.uniform(1.5, 3.0),
                        rng.uniform(0, 6.3), rng.uniform(0.4, 1.0) / (k + 1))
                       for k in range(3)] for i in range(len(RIDGES))]
        self.stars = [(rng.uniform(0.35, 0.98), rng.uniform(0.04, 0.5), rng.uniform(0.6, 1.5))
                      for _ in range(26)]
        self.path_lift = rng.uniform(0.0, 0.08)

    # ---- geometry
    # Where each ridge sits, as a share of height: two far ridges at the horizon, then the
    # grid plane, then two near ridges low in the frame.
    BASES = (-0.03, 0.05, 0.25, 0.33)

    def ridge_y(self, i, t, r, extra=0.0):
        """Height of ridge i at t (0..1 across the rect)."""
        base = r.top() + r.height() * (self.horizon + self.BASES[i])
        amp = r.height() * (0.085 if i < 2 else 0.06)
        waves = self.waves[i]
        y = sum(a * math.sin(f * t * math.pi + ph) for f, ph, a in waves) / sum(a for _, _, a in waves)
        lift = (t ** 1.6) * r.height() * (0.07 if i < 2 else 0.03)   # higher toward the right
        return base - amp * y - lift - extra

    def ridge_path(self, i, r, levels=None):
        path = QPainterPath()
        steps = 90
        hist = list(levels or [])[-steps:]
        hist = [0.0] * (steps - len(hist)) + hist
        if levels is not None:                                       # smooth swell, not spikes
            window = 7
            hist = [sum(hist[max(0, s - window):s + 1]) / len(hist[max(0, s - window):s + 1])
                    for s in range(steps)]
        for s in range(steps + 1):
            t = s / steps
            extra = 0.0
            if levels is not None:
                extra = hist[min(s, steps - 1)] * r.height() * 0.11 * (0.3 + 0.7 * t)
            pt = QPointF(r.left() + t * r.width(), self.ridge_y(i, t, r, extra))
            path.moveTo(pt) if s == 0 else path.lineTo(pt)
        path.lineTo(r.right(), r.bottom())
        path.lineTo(r.left(), r.bottom())
        path.closeSubpath()
        return path

    # ---- drawing
    def paint_static(self, p, r):
        """Everything except the front ridge: sky, dial, stars, path, grid, back ridges."""
        p.setRenderHint(QPainter.Antialiasing)
        sky = QLinearGradient(0, r.top(), 0, r.bottom())
        sky.setColorAt(0.0, QColor(SKY[0]))
        sky.setColorAt(self.horizon * 0.55, QColor(SKY[1]))
        sky.setColorAt(self.horizon, QColor(SKY[2]))
        sky.setColorAt(1.0, QColor(RIDGES[3]))
        p.fillRect(r, sky)

        # Where the sun went down: a violet band warming to magenta right at the horizon.
        hy = r.top() + r.height() * self.horizon
        band = QLinearGradient(0, hy - r.height() * 0.22, 0, hy)
        band.setColorAt(0.0, _ink(T.VIOLET, 0.0))
        band.setColorAt(0.55, _ink(T.VIOLET, 0.38))
        band.setColorAt(1.0, _ink(T.MAGENTA, 0.80))
        p.fillRect(QRectF(r.left(), hy - r.height() * 0.22, r.width(), r.height() * 0.22), band)
        line = QLinearGradient(r.left(), 0, r.right(), 0)     # the last light on the horizon
        line.setColorAt(0.0, _ink(T.MAGENTA, 0.0))
        line.setColorAt(self.sun_x, _ink("#FFD1F4", 0.9))
        line.setColorAt(1.0, _ink(T.MAGENTA, 0.35))
        p.setPen(QPen(line, 1.5))
        p.drawLine(QPointF(r.left(), hy), QPointF(r.right(), hy))

        sun = QPointF(r.left() + r.width() * self.sun_x, r.top() + r.height() * (self.horizon - 0.02))
        rad = r.height() * 0.34
        glow = QRadialGradient(sun, rad * 2.6)
        glow.setColorAt(0.0, _ink(T.MAGENTA, 0.30))
        glow.setColorAt(0.35, _ink(T.VIOLET, 0.16))
        glow.setColorAt(1.0, _ink(T.VIOLET, 0.0))
        p.fillRect(r, glow)

        p.setPen(Qt.NoPen)
        for sx, sy, size in self.stars:
            p.setBrush(_ink(T.TEXT, 0.22 + 0.18 * (size > 1.2)))
            p.drawEllipse(QPointF(r.left() + sx * r.width(), r.top() + sy * r.height()), size, size)

        disc = QLinearGradient(0, sun.y() - rad * 0.62, 0, sun.y() + rad * 0.62)
        disc.setColorAt(0.0, _ink("#F2F5FF", 0.98))
        disc.setColorAt(0.45, _ink(T.LAVENDER, 0.95))
        disc.setColorAt(1.0, _ink(T.MAGENTA, 0.85))
        p.setBrush(disc)
        p.drawEllipse(sun, rad * 0.62, rad * 0.62)
        p.setBrush(Qt.NoBrush)
        for k, alpha in ((0.82, 0.40), (1.0, 0.24), (1.22, 0.12)):          # dial rings
            p.setPen(QPen(_ink(T.LAVENDER, alpha), 1))
            p.drawEllipse(sun, rad * k, rad * k)
        p.setPen(QPen(_ink(T.CYAN, 0.40), 1))
        for n in range(48):                                                  # dial ticks
            a = 2 * math.pi * n / 48
            inner = rad * (1.04 if n % 4 else 0.98)
            p.drawLine(QPointF(sun.x() + inner * math.cos(a), sun.y() + inner * math.sin(a)),
                       QPointF(sun.x() + rad * 1.1 * math.cos(a), sun.y() + rad * 1.1 * math.sin(a)))

        if self.show_path:
            self._paint_path(p, r, sun)

        for i in range(2):                                                   # far ridges
            self._paint_ridge(p, r, i)

        if self.show_grid:
            self._paint_grid(p, r, sun)

        self._paint_ridge(p, r, 2)

    def _paint_ridge(self, p, r, i, levels=None, lit=False):
        path = self.ridge_path(i, r, levels)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(RIDGES[i]))
        p.drawPath(path)
        edge = QPainterPath()
        steps = 90
        for s in range(steps + 1):
            pt = path.elementAt(s)
            edge.moveTo(pt.x, pt.y) if s == 0 else edge.lineTo(pt.x, pt.y)
        p.setBrush(Qt.NoBrush)
        # Rim light along each ridge, like the sky catching a wireframe; the voice ridge glows.
        p.setPen(QPen(_ink(T.CYAN, 0.85) if lit else _ink(T.CYAN, 0.34 - 0.06 * i), 1.2))
        p.drawPath(edge)

    def _paint_grid(self, p, r, sun):
        """A plotting plane in perspective, between the far and near ridges."""
        top = r.top() + r.height() * (self.horizon + 0.02)
        bottom = r.bottom()
        p.save()
        clip = QPainterPath()
        clip.addRect(QRectF(r.left(), top, r.width(), bottom - top))
        p.setClipPath(clip)
        p.fillRect(QRectF(r.left(), top, r.width(), bottom - top), QColor(LAKE))
        for k in range(1, 12):                                    # rows bunch toward the horizon
            y = top + (bottom - top) * (k / 11) ** 1.8
            p.setPen(QPen(_ink(T.CYAN, 0.12 + 0.12 * (k / 11)), 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        for k in range(-14, 15):                                  # columns meet at the dial
            x_bottom = sun.x() + k * r.width() * 0.09
            p.setPen(QPen(_ink(T.CYAN, 0.13), 1))
            p.drawLine(QPointF(sun.x(), top), QPointF(x_bottom, bottom + 40))
        for k in range(6):                                        # the sunset on the plane
            y = top + 6 + k * 7
            half = (r.height() * 0.2) * (1 - k / 7)
            p.setPen(QPen(_ink(T.MAGENTA if k < 2 else T.VIOLET, 0.55 - 0.07 * k), 2))
            p.drawLine(QPointF(sun.x() - half, y), QPointF(sun.x() + half, y))
        p.restore()

    def _paint_path(self, p, r, sun):
        """A dashed trajectory with plotted points, ending in a small target."""
        start = QPointF(r.left() + r.width() * 0.40, r.top() + r.height() * (0.50 - self.path_lift))
        end = QPointF(r.left() + r.width() * 0.95, r.top() + r.height() * 0.14)
        c1 = QPointF(r.left() + r.width() * 0.55, r.top() + r.height() * 0.62)
        c2 = QPointF(sun.x() - r.width() * 0.05, r.top() + r.height() * 0.02)
        path = QPainterPath(start)
        path.cubicTo(c1, c2, end)
        pen = QPen(_ink(T.TEXT, 0.38), 1.4)
        pen.setDashPattern([4, 5])
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setPen(QPen(_ink(T.NIGHT, 1.0), 2))
        for t in (0.18, 0.42, 0.66):
            pt = path.pointAtPercent(t)
            p.setBrush(_ink(T.TEXT, 0.7 if t != 0.66 else 0.9))
            p.drawEllipse(pt, 3, 3)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_ink(T.CYAN, 0.9), 1.4))
        p.drawEllipse(end, 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(_ink(T.CYAN, 1.0))
        p.drawEllipse(end, 2.4, 2.4)

    def paint_front(self, p, r, levels=None, lit=False):
        self._paint_ridge(p, r, 3, levels, lit)


def fade_left(p, r, colour, solid_to=0.30, clear_at=0.62):
    """Blend the scene into the card's own colour on the left, where text sits."""
    g = QLinearGradient(r.left(), 0, r.right(), 0)
    g.setColorAt(0.0, _ink(colour, 1.0))
    g.setColorAt(solid_to, _ink(colour, 0.94))
    g.setColorAt((solid_to + clear_at) / 2, _ink(colour, 0.55))
    g.setColorAt(clear_at, _ink(colour, 0.0))
    p.fillRect(r, g)


class SceneCard(QFrame):
    """A rounded card whose whole background is a horizon scene. Child widgets sit on top."""

    def __init__(self, seed, radius=14, live=False, **horizon_kw):
        super().__init__()
        self.scene = Horizon(seed, **horizon_kw)
        self.radius = radius
        self.live = live
        self.levels = []
        self.lit = False
        self._cache, self._cache_key = None, None

    def push_level(self, level):
        if self.live:
            self.levels = (self.levels + [level])[-90:]
            self.update()

    def set_lit(self, lit):
        self.lit = lit
        if not lit:
            # let the ridge settle back slowly rather than snapping
            self.levels = [v * 0.5 for v in self.levels]
        self.update()

    def clear_levels(self):
        self.levels = []
        self.update()

    def _static(self):
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr)
        if key != self._cache_key:
            pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            painter = QPainter(pm)
            self.scene.paint_static(painter, QRectF(self.rect()))
            painter.end()
            self._cache, self._cache_key = pm, key
        return self._cache

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(r, self.radius, self.radius)
        p.setClipPath(shape)
        p.drawPixmap(0, 0, self._static())
        self.scene.paint_front(p, r, self.levels if self.live else None, self.lit)
        fade_left(p, r, CARD_EDGE)
        p.setClipping(False)
        p.setPen(QPen(_ink(T.LAVENDER, 0.14), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), self.radius, self.radius)
