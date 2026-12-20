"""The talk box: a small strip at the bottom of the screen while you hold the key.

It never takes keyboard focus or mouse clicks, so text still goes to the app you
were typing in.
"""

import collections
import ctypes
from ctypes import wintypes

from PySide6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPoint, QPointF,
                            QPropertyAnimation, QRectF, Qt, QTimer, QVariantAnimation)
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme as T
from .widgets import draw_meter

_user32 = ctypes.WinDLL("user32")
_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x20, 0x80, 0x08000000

LAMP_COLOURS = {"listening": T.TALLY, "transcribing": T.LAMP, "done": T.SAGE,
                "empty": T.FADER, "error": T.TALLY}


class TalkBox(QWidget):
    W, H = 440, 56
    MARGIN_BOTTOM = 24          # gap above the taskbar

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
                         | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFixedSize(self.W, self.H)
        self.levels = collections.deque(maxlen=64)
        self.mode = "hidden"
        self.text = ""
        self.lamp_alpha = 1.0
        self.text_font = T.font(16, QFont.Weight.Medium)
        self._native_done = False
        self._anim = None

        self._pulse = QVariantAnimation(self)
        self._pulse.setDuration(1300)
        self._pulse.setStartValue(1.0)
        self._pulse.setKeyValueAt(0.5, 0.4)
        self._pulse.setEndValue(1.0)
        self._pulse.setEasingCurve(QEasingCurve.InOutSine)
        self._pulse.setLoopCount(-1)
        self._pulse.valueChanged.connect(self._set_lamp_alpha)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    # ---- what the engine drives
    def begin(self):
        self._hide_timer.stop()
        self.levels.clear()
        self.mode, self.text = "listening", ""
        if T.animations_enabled():
            self._pulse.start()
        self._appear()
        self.update()

    def level(self, value):
        if self.mode == "listening":
            self.levels.append(value)
            self.update()

    def partial(self, text):
        if self.mode in ("listening", "transcribing"):
            self.text = text
            self.update()

    def transcribing(self):
        self._stop_pulse()
        self.mode = "transcribing"
        self.update()

    def done(self, text):
        self._stop_pulse()
        self.mode, self.text = ("done", text) if text else ("empty", "")
        self.update()
        self._hide_timer.start(1300 if text else 1600)

    def error(self, message):
        self._stop_pulse()
        self.mode, self.text = "error", message
        self._appear()
        self.update()
        self._hide_timer.start(4000)

    def cancel(self):
        """Key was only tapped: go away without a result."""
        self._stop_pulse()
        self.dismiss()

    # ---- showing and hiding
    def _stop_pulse(self):
        self._pulse.stop()
        self.lamp_alpha = 1.0

    def _set_lamp_alpha(self, value):
        self.lamp_alpha = float(value)
        self.update()

    def _home(self):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        return QPoint(geo.x() + (geo.width() - self.W) // 2,
                      geo.y() + geo.height() - self.H - self.MARGIN_BOTTOM)

    def _make_non_activating(self):
        """Belt and braces on top of Qt's flags: never activate, never take clicks."""
        if self._native_done or not T.on_windows():
            return
        hwnd = wintypes.HWND(int(self.winId()))
        style = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE,
                                  style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TRANSPARENT)
        self._native_done = True

    def _appear(self):
        if self._anim is not None:
            self._anim.stop()
            self._anim = None
        home = self._home()
        self._make_non_activating()
        if self.isVisible() or not T.animations_enabled():
            self.move(home)
            self.setWindowOpacity(1.0)
            self.show()
            return
        self.move(home + QPoint(0, 10))
        self.setWindowOpacity(0.0)
        self.show()
        group = QParallelAnimationGroup(self)
        for prop, start, end in ((b"windowOpacity", 0.0, 1.0), (b"pos", home + QPoint(0, 10), home)):
            a = QPropertyAnimation(self, prop)
            a.setDuration(160)
            a.setStartValue(start)
            a.setEndValue(end)
            a.setEasingCurve(QEasingCurve.OutCubic)
            group.addAnimation(a)
        self._anim = group
        group.start()

    def dismiss(self):
        self._hide_timer.stop()
        self.mode = "hidden"
        if not self.isVisible():
            return
        if self._anim is not None:
            self._anim.stop()
        if not T.animations_enabled():
            self.hide()
            return
        a = QPropertyAnimation(self, b"windowOpacity", self)
        a.setDuration(110)                       # leaving is quicker than arriving
        a.setStartValue(self.windowOpacity())
        a.setEndValue(0.0)
        a.setEasingCurve(QEasingCurve.InCubic)
        a.finished.connect(self._hide_if_dismissed)
        self._anim = a
        a.start()

    def _hide_if_dismissed(self):
        if self.mode == "hidden":
            self.hide()

    # ---- drawing
    def _line(self):
        """(text, is_hint) for the current mode."""
        if self.mode == "listening":
            return (self.text, False) if self.text else ("Listening", True)
        if self.mode == "transcribing":
            return (self.text, False) if self.text else ("Finishing up", True)
        if self.mode == "done":
            return self.text, False
        if self.mode == "empty":
            return "Didn't catch any words", True
        return self.text, False

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        body = QRectF(0.5, 0.5, self.W - 1, self.H - 1)
        bg = QColor(T.SLATE)
        bg.setAlphaF(0.97)
        p.setPen(QPen(QColor(T.RAIL), 1))
        p.setBrush(bg)
        p.drawRoundedRect(body, 14, 14)

        cy = self.H / 2
        colour = QColor(LAMP_COLOURS.get(self.mode, T.FADER))
        if self.mode == "done":
            pen = QPen(colour, 2.2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.drawPolyline([QPointF(17, cy), QPointF(21, cy + 4), QPointF(28, cy - 4)])
        else:
            colour.setAlphaF(self.lamp_alpha if self.mode == "listening" else 1.0)
            p.setPen(Qt.NoPen)
            p.setBrush(colour)
            p.drawEllipse(QPointF(23, cy), 5, 5)

        draw_meter(p, QRectF(42, cy - 13, 82, 26), self.levels, cells=5, cell_w=4, gap=2,
                   dim=self.mode != "listening")

        text, hint = self._line()
        area = QRectF(140, 0, self.W - 140 - 18, self.H)
        p.setFont(self.text_font)
        p.setPen(QColor(T.FADER if hint else (T.TALLY_TEXT if self.mode == "error" else T.PAPER)))
        shown = QFontMetrics(self.text_font).elidedText(text, Qt.ElideLeft, int(area.width()))
        p.drawText(area, Qt.AlignVCenter | Qt.AlignLeft, shown)
