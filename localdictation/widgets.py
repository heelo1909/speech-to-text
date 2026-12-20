"""Custom-drawn pieces: the LED meter bridge, switch, status lamp, and icons."""

import collections

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from . import theme as T


def _mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(round(a.red() + (b.red() - a.red()) * t),
                  round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


# ------------------------------------------------------------ meter bridge

def draw_meter(p, rect, levels, cells, cell_w, gap, dim=False, off_colour=None):
    """Columns of LED cells, newest on the right. A level of 0..1 lights that share
    of a column; the top cell lights red, like a clip light on a desk."""
    cols = max(1, int((rect.width() + gap) // (cell_w + gap)))
    cell_h = (rect.height() - gap * (cells - 1)) / cells
    history = list(levels)[-cols:]
    history = [0.0] * (cols - len(history)) + history
    lit_c, top_c = QColor(T.LAMP), QColor(T.TALLY)
    off_c = QColor(off_colour) if off_colour is not None else QColor(T.LAMP_OFF)
    if dim:
        lit_c.setAlphaF(0.45)
        top_c.setAlphaF(0.45)
    x0 = rect.x() + rect.width() - (cols * (cell_w + gap) - gap)
    bottom = rect.y() + rect.height()
    p.setPen(Qt.NoPen)
    for i, level in enumerate(history):
        lit = round(level * cells)
        x = x0 + i * (cell_w + gap)
        for c in range(cells):
            if c < lit:
                p.setBrush(top_c if c == cells - 1 else lit_c)
            else:
                p.setBrush(off_c)
            y = bottom - (c + 1) * cell_h - c * gap
            p.drawRoundedRect(QRectF(x, y, cell_w, cell_h), 1.5, 1.5)


class MeterBridge(QWidget):
    """The app's signature element: your voice as a row of lit LED columns."""

    def __init__(self, cells=9, cell_w=6, gap=3, parent=None):
        super().__init__(parent)
        self.cells, self.cell_w, self.gap = cells, cell_w, gap
        self.levels = collections.deque(maxlen=400)
        self.dim = False
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName("Microphone level")

    def push(self, level):
        self.levels.append(level)
        self.update()

    def clear(self):
        self.levels.clear()
        self.dim = False
        self.update()

    def set_dim(self, dim):
        self.dim = dim
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        draw_meter(p, QRectF(self.rect()), self.levels, self.cells, self.cell_w, self.gap, self.dim)


# ------------------------------------------------------------------ switch

class Switch(QAbstractButton):
    """An on/off switch. Space toggles it; focus shows a paper-coloured ring."""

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
        p.setPen(Qt.NoPen)
        p.setBrush(_mix(T.RAIL, T.LAMP, self._pos))
        p.drawRoundedRect(track, 10, 10)
        knob_x = track.x() + 2 + self._pos * (track.width() - 20)
        p.setBrush(_mix(T.PAPER, T.SLATE, self._pos))
        p.drawEllipse(QRectF(knob_x, track.y() + 2, 16, 16))
        if self.hasFocus():
            p.setPen(QPen(QColor(T.PAPER), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(track.adjusted(-3, -3, 3, 3), 13, 13)


# ------------------------------------------------------------ status lamp

STATE_COLOURS = {
    "loading": T.FADER, "ready": T.SAGE, "listening": T.TALLY,
    "transcribing": T.LAMP, "error": T.TALLY,
    # grammar model states
    "off": T.FADER, "starting": T.LAMP, "missing": T.TALLY,
}


class StatusLamp(QWidget):
    """A lamp and a word. The word always says the state, so colour isn't the only cue."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state, self.text = "loading", "Loading"
        self.setFont(T.font(16, QFont.Weight.Medium))

    def set_status(self, state, text):
        self.state, self.text = state, text
        self.setAccessibleName(f"Status: {text}")
        self.setToolTip(text)
        self.updateGeometry()
        self.update()

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        return QSize(18 + fm.horizontalAdvance(self.text) + 2, max(24, fm.height()))

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cy = self.height() / 2
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(STATE_COLOURS.get(self.state, T.FADER)))
        p.drawEllipse(QPointF(5, cy), 5, 5)
        p.setPen(QColor(T.PAPER))
        p.setFont(self.font())
        p.drawText(QRectF(18, 0, self.width() - 18, self.height()),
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


def mic_icon(bg, fg=T.SLATE, size=64):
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
    return mic_icon(T.LAMP)


TRAY_COLOURS = {
    "loading": T.FADER, "ready": T.SAGE, "listening": T.TALLY,
    "transcribing": T.LAMP, "error": T.TALLY,
}


def tray_icon(state):
    return mic_icon(TRAY_COLOURS.get(state, T.FADER))


def copy_icon(colour=T.FADER):
    def draw(p, s):
        pen = QPen(QColor(colour), 1.6)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(7, 7, 9.5, 9.5), 2, 2)
        p.drawRoundedRect(QRectF(3.5, 3.5, 9.5, 9.5), 2, 2)
    return QIcon(_pixmap(20, draw))


def check_icon(colour=T.SAGE):
    def draw(p, s):
        pen = QPen(QColor(colour), 2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(4.5, 10.5), QPointF(8.5, 14.5), QPointF(15.5, 6)])
    return QIcon(_pixmap(20, draw))
