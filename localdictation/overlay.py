"""The talk box: a small strip at the bottom of the screen while you hold the key.

It never takes keyboard focus or mouse clicks, so text still goes to the app you
were typing in.
"""

import collections
import ctypes
from ctypes import wintypes

from PySide6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPoint, QPointF,
                            QPropertyAnimation, QRectF, Qt, QTimer, QVariantAnimation)
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetrics, QGuiApplication,
                           QLinearGradient, QPainter, QPainterPath, QPen)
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


class _AccentPolicy(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]


class _CompositionData(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t)]


def enable_frosted_glass(hwnd):
    """Ask Windows to blur whatever is behind the window (acrylic). Returns success."""
    try:
        fn = _user32.SetWindowCompositionAttribute
    except AttributeError:
        return False
    fn.argtypes = [wintypes.HWND, ctypes.POINTER(_CompositionData)]
    fn.restype = wintypes.BOOL
    # ACCENT_ENABLE_ACRYLICBLURBEHIND with a near-clear tint; our own tint is painted on top.
    accent = _AccentPolicy(4, 0, 0x01302520, 0)          # AABBGGRR
    data = _CompositionData(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p),
                            ctypes.sizeof(accent))         # WCA_ACCENT_POLICY
    ok = bool(fn(hwnd, ctypes.byref(data)))
    if ok:
        try:   # Windows 11: round the blurred area's corners to match the painted shape
            pref = ctypes.c_int(2)                          # DWMWCP_ROUND
            ctypes.WinDLL("dwmapi").DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref),
                                                          ctypes.sizeof(pref))
        except OSError:
            pass
    return ok

LAMP_COLOURS = {"listening": T.TALLY, "transcribing": T.LAMP, "done": T.SAGE,
                "empty": T.FADER, "error": T.TALLY}


class TalkBox(QWidget):
    W, H = 300, 40
    RADIUS = 12
    MARGIN_BOTTOM = 20          # gap above the taskbar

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
        self.hint = "Listening"
        self.text = ""
        self.lamp_alpha = 1.0
        self.text_font = T.font(14, QFont.Weight.Medium)
        self.glass = False          # True once Windows agrees to blur behind the box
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

        # While transcribing, an amber arc sweeps around the lamp's ring.
        self.sweep = 0.0
        self._sweep = QVariantAnimation(self)
        self._sweep.setDuration(900)
        self._sweep.setStartValue(0.0)
        self._sweep.setEndValue(360.0)
        self._sweep.setLoopCount(-1)
        self._sweep.valueChanged.connect(self._set_sweep)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    # ---- what the engine drives
    def begin(self, hint="Listening"):
        self._hide_timer.stop()
        self.levels.clear()
        self.mode, self.text, self.hint = "listening", "", hint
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
        if T.animations_enabled():
            self._sweep.start()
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
        self._sweep.stop()
        self.lamp_alpha = 1.0

    def _set_sweep(self, value):
        self.sweep = float(value)
        self.update()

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
        self.glass = enable_frosted_glass(hwnd)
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
            return (self.text, False) if self.text else (self.hint, True)
        if self.mode == "transcribing":
            return (self.text, False) if self.text else ("Finishing up", True)
        if self.mode == "done":
            return self.text, False
        if self.mode == "empty":
            return "Didn't catch any words", True
        return self.text, False

    def _paint_glass(self, p):
        """Frosted slate: a light tint over the blur, a bright hairline along the top
        edge like light catching the glass, and a faint rim all round."""
        body = QRectF(0.5, 0.5, self.W - 1, self.H - 1)
        tint = QColor(T.SLATE)
        # Enough slate that light text stays readable (about 5:1) even over a white window,
        # thicker still if Windows didn't give us a blur.
        tint.setAlphaF(0.70 if self.glass else 0.86)
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawRoundedRect(body, self.RADIUS, self.RADIUS)

        # Faint graph paper etched into the glass.
        shape = QPainterPath()
        shape.addRoundedRect(body, self.RADIUS, self.RADIUS)
        p.save()
        p.setClipPath(shape)
        p.setPen(QPen(QColor(255, 255, 255, 9), 1))
        for x in range(8, self.W, 8):
            p.drawLine(QPointF(x + 0.5, 0), QPointF(x + 0.5, self.H))
        for y in range(8, self.H, 8):
            p.drawLine(QPointF(0, y + 0.5), QPointF(self.W, y + 0.5))
        p.restore()

        sheen = QLinearGradient(0, 0, 0, self.H)
        sheen.setColorAt(0.0, QColor(255, 255, 255, 26))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 6))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(sheen)
        p.drawRoundedRect(body, self.RADIUS, self.RADIUS)

        rim = QLinearGradient(0, 0, 0, self.H)
        rim.setColorAt(0.0, QColor(255, 255, 255, 70))
        rim.setColorAt(1.0, QColor(255, 255, 255, 18))
        p.setPen(QPen(QBrush(rim), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(body, self.RADIUS, self.RADIUS)

    def _paint_lamp(self, p, c):
        """A target ring with four ticks (like a registration mark) around the state lamp."""
        colour = QColor(LAMP_COLOURS.get(self.mode, T.FADER))
        ring = QColor(colour)
        ring.setAlphaF(0.45)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(ring, 1))
        p.drawEllipse(c, 7, 7)
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            p.drawLine(QPointF(c.x() + dx * 8.5, c.y() + dy * 8.5),
                       QPointF(c.x() + dx * 10.5, c.y() + dy * 10.5))
        if self.mode == "transcribing" and self._sweep.state() == QVariantAnimation.Running:
            arc = QPen(QColor(T.LAMP), 1.8)
            arc.setCapStyle(Qt.RoundCap)
            p.setPen(arc)
            p.drawArc(QRectF(c.x() - 7, c.y() - 7, 14, 14), int(-self.sweep * 16), 100 * 16)
        if self.mode == "done":
            pen = QPen(colour, 1.8)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.drawPolyline([QPointF(c.x() - 3.5, c.y()), QPointF(c.x() - 1, c.y() + 2.5),
                            QPointF(c.x() + 3.5, c.y() - 2.5)])
            return
        colour.setAlphaF(self.lamp_alpha if self.mode == "listening" else 1.0)
        p.setPen(Qt.NoPen)
        p.setBrush(colour)
        p.drawEllipse(c, 3.5, 3.5)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        self._paint_glass(p)

        cy = self.H / 2
        self._paint_lamp(p, QPointF(18, cy))

        draw_meter(p, QRectF(34, cy - 9, 47, 18), self.levels, cells=4, cell_w=3, gap=2,
                   dim=self.mode != "listening", off_colour=QColor(255, 255, 255, 34))

        text, hint = self._line()
        area = QRectF(90, 0, self.W - 90 - 14, self.H)
        p.setFont(self.text_font)
        fm = QFontMetrics(self.text_font)
        shown = fm.elidedText(text, Qt.ElideLeft, int(area.width()))
        # A soft dark copy under the text keeps it readable over bright backgrounds.
        p.setPen(QColor(0, 0, 0, 90))
        p.drawText(area.translated(0, 1), Qt.AlignVCenter | Qt.AlignLeft, shown)
        p.setPen(QColor(T.FADER if hint else (T.TALLY_TEXT if self.mode == "error" else T.PAPER)))
        p.drawText(area, Qt.AlignVCenter | Qt.AlignLeft, shown)
