"""Custom-drawn pieces: the app mark, stat tiles, speed chart, switch, status chip, and icons."""

import math
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QToolTip, QWidget

from . import theme as T


def _mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(round(a.red() + (b.red() - a.red()) * t),
                  round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


# ------------------------------------------------------------ meter bridge

def _ink(hex_colour, alpha):
    c = QColor(hex_colour)
    c.setAlphaF(alpha)
    return c


class AppMark(QWidget):
    """The app's mark: a tiny polar plot with a cyan trace and one magenta point, glowing."""

    def __init__(self, size=30, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAccessibleName("Local Dictation")

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        c = QPointF(s / 2, s / 2)
        r = s / 2 - 1.5
        glow = QRadialGradient(c, r * 1.1)
        glow.setColorAt(0.0, _ink(T.VIOLET, 0.35))
        glow.setColorAt(1.0, _ink(T.VIOLET, 0.0))
        p.setPen(Qt.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c, r, r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_ink(T.LAVENDER, 0.8), 1.2))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(_ink(T.LAVENDER, 0.40), 1))
        p.drawEllipse(c, r * 0.58, r * 0.58)
        p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
        trace = QPainterPath()
        for i in range(25):
            t = i / 24
            pt = QPointF(c.x() - r * 0.85 + t * r * 1.7, c.y() + math.sin(t * math.pi * 2) * r * 0.32)
            trace.moveTo(pt) if i == 0 else trace.lineTo(pt)
        p.setPen(QPen(QColor(T.CYAN), 1.5))
        p.drawPath(trace)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T.MAGENTA))
        p.drawEllipse(QPointF(c.x() + r * 0.42, c.y() - r * 0.42), 2.6, 2.6)


# ------------------------------------------------------------- stat tiles

class StatTile(QWidget):
    """A big number with a small label under it."""

    def __init__(self, caption, parent=None):
        super().__init__(parent)
        self.caption, self.value = caption, "–"
        self.num_font = T.font(26, QFont.Weight.DemiBold, condensed=True, tabular=True)
        self.cap_font = T.font(14)
        self.setMinimumWidth(92)

    def set_value(self, value):
        self.value = value
        self.setAccessibleName(f"{self.caption}: {value}")
        self.update()

    def sizeHint(self):
        return QSize(96, 64)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(T.TEXT))
        p.setFont(self.num_font)
        p.drawText(QRectF(0, 0, self.width(), 36), Qt.AlignLeft | Qt.AlignBottom, self.value)
        p.setPen(QColor(T.MUTED))
        p.setFont(self.cap_font)
        p.drawText(QRectF(0, 40, self.width(), 22), Qt.AlignLeft | Qt.AlignTop, self.caption)


# ------------------------------------------------------------- speed chart

class SpeedChart(QWidget):
    """Time to type for each recent dictation. One series, one axis, faint grid, and
    a tooltip on hover. Data is real: it fills in as you dictate."""

    MAX_POINTS = 30
    LEFT, RIGHT, TOP, BOTTOM = 52, 18, 16, 14

    def __init__(self, parent=None):
        super().__init__(parent)
        self.entries = []
        self.hover = -1
        self.setMouseTracking(True)
        self.setMinimumHeight(124)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName("Time to type for recent dictations")
        self.axis_font = T.font(12, tabular=True)

    def sizeHint(self):
        return QSize(360, 124)

    def add(self, entry):
        self.entries = (self.entries + [entry])[-self.MAX_POINTS:]
        times = ", ".join(f"{e['latency']:.2f} seconds" for e in self.entries[-5:])
        self.setAccessibleDescription(f"Last {min(5, len(self.entries))} times to type: {times}")
        self.update()

    def clear(self):
        self.entries, self.hover = [], -1
        self.update()

    def _plot(self):
        return QRectF(self.LEFT, self.TOP, self.width() - self.LEFT - self.RIGHT,
                      self.height() - self.TOP - self.BOTTOM)

    def _y_max(self):
        top = max((e["latency"] for e in self.entries), default=0.5)
        return max(0.5, math.ceil(top * 4) / 4)              # round up to a quarter second

    def _points(self):
        plot, top, n = self._plot(), self._y_max(), len(self.entries)
        pts = []
        for i, e in enumerate(self.entries):
            x = plot.center().x() if n == 1 else plot.left() + 6 + (plot.width() - 12) * i / (n - 1)
            pts.append(QPointF(x, plot.bottom() - plot.height() * e["latency"] / top))
        return pts

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # Sits on the solid session panel, so no decoration ever shows behind real data.
        plot, top = self._plot(), self._y_max()
        p.setFont(self.axis_font)
        for frac in (0.0, 0.5, 1.0):                         # recessive grid + labels
            y = plot.bottom() - plot.height() * frac
            p.setPen(QPen(_ink(T.RULE, 1.0 if frac == 0 else 0.7), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setPen(QColor(T.MUTED))
            p.drawText(QRectF(0, y - 8, self.LEFT - 10, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f"{top * frac:.2g} s" if frac else "0")
        if not self.entries:
            p.setPen(QColor(T.MUTED))
            p.setFont(T.font(14))
            p.drawText(plot, Qt.AlignCenter, "Your speed shows up here after your first dictation.")
            return
        pts = self._points()
        line = QPainterPath()
        for i, pt in enumerate(pts):
            line.moveTo(pt) if i == 0 else line.lineTo(pt)
        if len(pts) > 1:                                      # a soft wash under the line
            area = QPainterPath(line)
            area.lineTo(pts[-1].x(), plot.bottom())
            area.lineTo(pts[0].x(), plot.bottom())
            area.closeSubpath()
            wash = QLinearGradient(0, plot.top(), 0, plot.bottom())
            wash.setColorAt(0.0, _ink(T.CYAN, 0.18))
            wash.setColorAt(1.0, _ink(T.CYAN, 0.0))
            p.setPen(Qt.NoPen)
            p.setBrush(wash)
            p.drawPath(area)
        pen = QPen(QColor(T.CYAN), 2)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(line)
        for i, pt in enumerate(pts):                          # 8px markers, 2px surface ring
            p.setPen(QPen(QColor(T.PANEL), 2))
            p.setBrush(QColor(T.TEXT if i == self.hover else T.CYAN))
            p.drawEllipse(pt, 4.5 if i == self.hover else 4, 4.5 if i == self.hover else 4)

    def mouseMoveEvent(self, event):
        if not self.entries:
            return
        pts = self._points()
        x = event.position().x()
        nearest = min(range(len(pts)), key=lambda i: abs(pts[i].x() - x))
        if abs(pts[nearest].x() - x) > 16:
            nearest = -1
        if nearest != self.hover:
            self.hover = nearest
            self.update()
        if nearest >= 0:
            e = self.entries[nearest]
            words = len(e["text"].split())
            when = time.strftime("%H:%M", time.localtime(e["time"]))
            QToolTip.showText(event.globalPosition().toPoint(),
                              f"{when}\n{e['latency']:.2f} s to type\n{words} words", self)
        else:
            QToolTip.hideText()

    def leaveEvent(self, _event):
        self.hover = -1
        self.update()


# ----------------------------------------------------------- empty plot art

class EmptyPlot(QWidget):
    """A small plotted sketch (axes, a dashed fit line, a few points) for empty states."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(150, 64)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(_ink(T.MUTED, 0.45), 1))
        p.drawLine(QPointF(6, h - 6), QPointF(w - 4, h - 6))
        p.drawLine(QPointF(6, h - 6), QPointF(6, 4))
        for i in range(1, 7):
            x = 6 + (w - 10) * i / 7
            p.drawLine(QPointF(x, h - 6), QPointF(x, h - 3))
        dash = QPen(_ink(T.MUTED, 0.5), 1)
        dash.setDashPattern([3, 3])
        p.setPen(dash)
        p.drawLine(QPointF(10, h - 14), QPointF(w - 8, 10))
        p.setPen(Qt.NoPen)
        for i, (fx, fy) in enumerate([(0.12, 0.2), (0.26, 0.38), (0.4, 0.33), (0.55, 0.6),
                                      (0.68, 0.55), (0.82, 0.8), (0.93, 0.74)]):
            p.setBrush(_ink(T.CYAN, 0.9) if i == 5 else _ink(T.TEXT, 0.35))
            p.drawEllipse(QPointF(8 + fx * (w - 16), h - 10 - fy * (h - 20)), 2.6, 2.6)


# ------------------------------------------------------------------ switch

class Switch(QAbstractButton):
    """An on/off switch. Space toggles it; focus shows a light ring."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_pos)
        self.toggled.connect(self._animate)

    def sizeHint(self):
        return QSize(50, 30)

    def set_now(self, on):
        """Set without animating (for loading saved settings)."""
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self._anim.stop()
        self._set_pos(1.0 if on else 0.0)

    def _set_pos(self, value):
        self._pos = float(value)
        self.update()

    def _animate(self, on):
        end = 1.0 if on else 0.0
        if T.animations_enabled():
            self._anim.stop()
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(end)
            self._anim.start()
        else:
            self._set_pos(end)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.35)
        track = QRectF(5, 5, 40, 20)
        if self._pos > 0:
            glow = QPen(_ink(T.CYAN, 0.22 * self._pos), 4)
            p.setPen(glow)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track, 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(_mix(T.RULE, T.CYAN, self._pos))
        p.drawRoundedRect(track, 10, 10)
        knob_x = track.x() + 2 + self._pos * (track.width() - 20)
        p.setBrush(_mix(T.TEXT, T.INK, self._pos))
        p.drawEllipse(QRectF(knob_x, track.y() + 2, 16, 16))
        if self.hasFocus():
            p.setPen(QPen(QColor(T.TEXT), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track.adjusted(-3, -3, 3, 3), 13, 13)


# ------------------------------------------------------------ status lamp

STATE_COLOURS = {
    "loading": T.MUTED, "ready": T.MINT, "listening": T.REC,
    "transcribing": T.CYAN, "error": T.ERROR,
    # grammar model states
    "off": T.MUTED, "starting": T.CYAN, "missing": T.ERROR, "paused": T.MUTED,
}


class StatusLamp(QWidget):
    """A lamp and a word in a small chip. The word always says the state, so colour isn't
    the only cue. chip=False draws just the lamp and word (inside other rows)."""

    PAD = 12

    def __init__(self, parent=None, chip=True):
        super().__init__(parent)
        self.state, self.text = "loading", "Loading"
        self.chip = chip
        self.setFont(T.font(15 if chip else 16, QFont.Weight.Medium))

    def set_status(self, state, text):
        self.state, self.text = state, text
        self.setAccessibleName(f"Status: {text}")
        self.setToolTip(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        pad = self.PAD if self.chip else 0
        return QSize(pad + 18 + fm.horizontalAdvance(self.text) + 2 + pad,
                     max(32 if self.chip else 24, fm.height()))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        colour = QColor(STATE_COLOURS.get(self.state, T.MUTED))
        x0 = 0
        if self.chip:
            body = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            p.setPen(QPen(_ink(T.RULE, 1.0), 1))
            p.setBrush(_ink(T.PANEL, 0.75))
            p.drawRoundedRect(body, body.height() / 2, body.height() / 2)
            x0 = self.PAD
        cy = self.height() / 2
        halo = QRadialGradient(QPointF(x0 + 5, cy), 10)
        halo.setColorAt(0.0, _ink(colour.name(), 0.45))
        halo.setColorAt(1.0, _ink(colour.name(), 0.0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(x0 + 5, cy), 10, 10)
        p.setBrush(colour)
        p.drawEllipse(QPointF(x0 + 5, cy), 4.5, 4.5)
        p.setPen(QColor(T.TEXT))
        p.setFont(self.font())
        p.drawText(QRectF(x0 + 18, 0, self.width() - x0 - 18, self.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, self.text)


# ------------------------------------------------------------------- icons

def _pixmap(size, draw, dpr=2):
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    draw(p, size)
    p.end()
    return pm


def mic_icon(bg, fg=T.NIGHT, size=64):
    """A microphone on a coloured disc (tray and window icon)."""
    def draw(p, s):
        k = s / 64
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(bg))
        p.drawEllipse(QRectF(1, 1, s - 2, s - 2))
        p.setBrush(QColor(fg))
        p.drawRoundedRect(QRectF(25 * k, 12 * k, 14 * k, 25 * k), 7 * k, 7 * k)
        pen = QPen(QColor(fg), 3.2 * k)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(18 * k, 20 * k, 28 * k, 26 * k), 180 * 16, 180 * 16)
        p.drawLine(QPointF(32 * k, 46 * k), QPointF(32 * k, 52 * k))
        p.drawLine(QPointF(24 * k, 52 * k), QPointF(40 * k, 52 * k))
    return QIcon(_pixmap(size, draw))


def app_icon():
    return mic_icon(T.CYAN)


TRAY_COLOURS = {
    "loading": T.MUTED, "ready": T.MINT, "listening": T.REC,
    "transcribing": T.CYAN, "error": T.ERROR,
}


def tray_icon(state):
    return mic_icon(TRAY_COLOURS.get(state, T.MUTED))


def copy_icon(colour=T.MUTED):
    def draw(p, s):
        pen = QPen(QColor(colour), 1.6)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(7, 7, 9.5, 9.5), 2, 2)
        p.drawRoundedRect(QRectF(3.5, 3.5, 9.5, 9.5), 2, 2)
    return QIcon(_pixmap(20, draw))


def check_icon(colour=T.MINT):
    def draw(p, s):
        pen = QPen(QColor(colour), 2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(4.5, 10.5), QPointF(8.5, 14.5), QPointF(15.5, 6)])
    return QIcon(_pixmap(20, draw))
