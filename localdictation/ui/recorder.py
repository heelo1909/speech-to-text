"""The chart recorder: how this app draws your voice.

Graph paper scrolls left under a fixed pen, and the pen draws your loudness as a line, like
a seismograph or a lab chart recorder. The talk box and the Dictation tab both use it, so
your voice looks the same everywhere.

Levels arrive about 31 times a second. Between samples the paper keeps sliding by a fraction
of a step, so the motion stays smooth at screen refresh rate instead of jumping 31 times a second.
"""

import collections
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import theme as T

SAMPLE_EVERY = 0.032         # seconds between mic levels (512 samples at 16 kHz)


def ink(hex_colour, alpha):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


class Trace:
    """Recent loudness levels plus how far the paper has slid since the last one."""

    def __init__(self, keep=240):
        self.levels = collections.deque(maxlen=keep)
        self.count = 0                   # samples ever pushed: where the paper is
        self._last = 0.0
        self.running = False             # paper moving (False: frozen)

    def push(self, level):
        self.levels.append(max(0.0, min(1.0, level)))
        self.count += 1
        self._last = time.perf_counter()

    def clear(self):
        self.levels.clear()
        self._last = time.perf_counter()

    def slide(self):
        """0..1: how far toward the next sample the paper has moved."""
        if not self.running or not self.levels:
            return 0.0
        return min(1.0, (time.perf_counter() - self._last) / SAMPLE_EVERY)


def paint_paper(p, rect, scroll, minor=6, major=24, minor_alpha=9, major_alpha=20):
    """Graph paper. Vertical rules move with the paper (scroll is in pixels)."""
    p.save()
    p.setClipRect(rect)
    off = scroll % major
    x = rect.left() - off
    i = 0
    while x <= rect.right() + major:
        for k in range(major // minor):
            xx = x + k * minor
            if rect.left() <= xx <= rect.right():
                a = major_alpha if k == 0 else minor_alpha
                p.setPen(QPen(QColor(255, 255, 255, a), 1))
                p.drawLine(QPointF(round(xx) + 0.5, rect.top()), QPointF(round(xx) + 0.5, rect.bottom()))
        x += major
        i += 1
    y = rect.bottom()
    k = 0
    while y >= rect.top():
        p.setPen(QPen(QColor(255, 255, 255, major_alpha if k % (major // minor) == 0 else minor_alpha), 1))
        p.drawLine(QPointF(rect.left(), round(y) - 0.5), QPointF(rect.right(), round(y) - 0.5))
        y -= minor
        k += 1
    p.restore()


def trace_points(trace, pen_x, baseline, height, step):
    """Screen points for the trace, newest at the pen, older ones further left."""
    slide = trace.slide() * step
    raw = list(trace.levels)
    # A light 3-sample average: mic levels jitter faster than a voice really changes.
    levels = [(raw[max(0, i - 1)] + 2 * raw[i] + raw[min(len(raw) - 1, i + 1)]) / 4
              for i in range(len(raw))]
    pts = []
    for i, level in enumerate(reversed(levels)):
        x = pen_x - i * step - slide
        pts.append(QPointF(x, baseline - (level ** 0.75) * height))   # lift quiet speech a little
        if x < -step:
            break
    pts.reverse()
    return pts


def smooth_path(pts):
    """A gentle curve through the points (midpoint quadratic smoothing)."""
    path = QPainterPath()
    if not pts:
        return path
    path.moveTo(pts[0])
    for a, b in zip(pts, pts[1:]):
        mid = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
        path.quadTo(a, mid)
    path.lineTo(pts[-1])
    return path


def paint_trace(p, rect, pts, colour, fade_until=None, fill=True, width=1.6, dim=False):
    """The pen line and a faint wash under it. Left of fade_until the line thins out,
    so text written over the paper stays readable."""
    if len(pts) < 2:
        return
    path = smooth_path(pts)
    left = rect.left()
    alpha = 0.45 if dim else 1.0
    grad = QLinearGradient(left, 0, rect.right(), 0)
    if fade_until is not None:
        f = max(0.0, min(1.0, (fade_until - left) / max(1.0, rect.width())))
        grad.setColorAt(0.0, ink(colour, 0.10 * alpha))
        grad.setColorAt(f, ink(colour, 0.22 * alpha))
        grad.setColorAt(min(1.0, f + 0.18), ink(colour, alpha))
        grad.setColorAt(1.0, ink(colour, alpha))
    else:
        grad.setColorAt(0.0, ink(colour, 0.25 * alpha))
        grad.setColorAt(0.35, ink(colour, alpha))
        grad.setColorAt(1.0, ink(colour, alpha))
    p.save()
    p.setClipRect(rect)
    if fill:
        area = QPainterPath(path)
        area.lineTo(pts[-1].x(), rect.bottom())
        area.lineTo(pts[0].x(), rect.bottom())
        area.closeSubpath()
        wash = QLinearGradient(0, rect.top(), 0, rect.bottom())
        wash.setColorAt(0.0, ink(colour, 0.20 * alpha))
        wash.setColorAt(1.0, ink(colour, 0.0))
        p.setPen(Qt.NoPen)
        p.setBrush(wash)
        p.drawPath(area)
    pen = QPen(grad, width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)
    p.restore()


def paint_pen_head(p, x, top, bottom, colour):
    """The recording head: a fine vertical guide with tick marks where the pen sits."""
    p.setPen(QPen(ink(colour, 0.28), 1))
    p.drawLine(QPointF(x + 0.5, top), QPointF(x + 0.5, bottom))
    for y in (top, bottom):
        p.drawLine(QPointF(x - 2.5, y + 0.5), QPointF(x + 3.5, y + 0.5))


def paint_pen_tip(p, c, state, pulse=1.0, sweep=0.0):
    """The pen's tip says the state (the text beside it says it too):
    listening = hot pink dot with a breathing halo, transcribing = violet ring with a
    sweeping arc, done = mint check, empty = grey ring, error = red cross."""
    if state == "listening":
        halo = ink(T.REC, 0.22 * pulse)
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, 7.5, 7.5)
        p.setBrush(QColor(T.REC))
        p.drawEllipse(c, 3.6, 3.6)
        return
    if state == "transcribing":
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ink(T.VIOLET, 0.55), 1.2))
        p.drawEllipse(c, 6, 6)
        arc = QPen(QColor(T.LAVENDER), 2)
        arc.setCapStyle(Qt.RoundCap)
        p.setPen(arc)
        p.drawArc(QRectF(c.x() - 6, c.y() - 6, 12, 12), int(-sweep * 16), 110 * 16)
        return
    colour = {"done": T.MINT, "error": T.ERROR}.get(state, T.MUTED)
    p.setBrush(ink(colour, 0.16))
    p.setPen(QPen(QColor(colour), 1.4))
    p.drawEllipse(c, 7, 7)
    line = QPen(QColor(colour), 1.8)
    line.setCapStyle(Qt.RoundCap)
    line.setJoinStyle(Qt.RoundJoin)
    p.setPen(line)
    if state == "done":
        p.drawPolyline([QPointF(c.x() - 3.2, c.y() + 0.2), QPointF(c.x() - 0.8, c.y() + 2.6),
                        QPointF(c.x() + 3.4, c.y() - 2.4)])
    elif state == "error":
        p.drawLine(QPointF(c.x() - 2.6, c.y() - 2.6), QPointF(c.x() + 2.6, c.y() + 2.6))
        p.drawLine(QPointF(c.x() - 2.6, c.y() + 2.6), QPointF(c.x() + 2.6, c.y() - 2.6))


class Ticker(QTimer):
    """Repaints a widget at screen rate while the paper is moving, and stops when it isn't."""

    def __init__(self, widget):
        super().__init__(widget)
        self.setInterval(16)
        self.setTimerType(Qt.PreciseTimer)   # Windows' default timer only manages ~32 ms
        self.timeout.connect(widget.update)


class RecorderStrip(QWidget):
    """The Dictation tab's live strip: paper, a time ruler, and your voice as a pen line."""

    STEP = 3.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.trace = Trace()
        self.state = "idle"
        self._ticker = Ticker(self)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAccessibleName("Microphone level")

    def start(self):
        self.trace.clear()
        self.trace.running = True
        self.state = "listening"
        if T.animations_enabled():
            self._ticker.start()
        self.update()

    def push(self, level):
        self.trace.push(level)
        if not self._ticker.isActive():
            self.update()

    def stop(self, state="idle"):
        self.trace.running = False
        self.state = state
        self._ticker.stop()
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(28, 6, -28, -14)
        scroll = (self.trace.count + self.trace.slide()) * self.STEP
        paint_paper(p, r, scroll, minor=6, major=30, minor_alpha=6, major_alpha=13)

        # Time ruler: a tick every second of paper, moving with it.
        p.setPen(QPen(ink(T.MUTED, 0.55), 1))
        per_second = self.STEP / 0.032
        off = scroll % per_second
        x = r.right() - (per_second - off) if off else r.right()
        while x >= r.left():
            p.drawLine(QPointF(round(x) + 0.5, r.bottom() + 3), QPointF(round(x) + 0.5, r.bottom() + 7))
            x -= per_second

        pen_x = r.right() - 2
        pts = trace_points(self.trace, pen_x, r.bottom() - 2, r.height() - 8, self.STEP)
        paint_trace(p, r, pts, T.CYAN, dim=self.state != "listening")
        if self.state == "listening":
            paint_pen_head(p, pen_x, r.top(), r.bottom(), T.TEXT)
            tip = pts[-1] if pts else QPointF(pen_x, r.bottom() - 2)
            paint_pen_tip(p, tip, "listening")
