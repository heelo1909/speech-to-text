"""The talk box: a small chart recorder at the bottom of the screen while you talk.

It never takes keyboard focus or mouse clicks, so text still goes to the app you
were typing in.
"""

import ctypes
import sys

from PySide6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPoint, QPointF,
                            QPropertyAnimation, QRectF, Qt, QTimer, QVariantAnimation)
from PySide6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetrics, QGuiApplication,
                           QLinearGradient, QPainter, QPainterPath, QPen)
from PySide6.QtWidgets import QWidget

from . import theme as T
from .recorder import (Ticker, ink, Trace, paint_paper, paint_pen_head,
                       paint_pen_tip, paint_trace, trace_points)

if sys.platform == "win32":
    from ctypes import wintypes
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
    if sys.platform != "win32":
        return False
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


class TalkBox(QWidget):
    """Frosted glass over graph paper. The paper scrolls left under a pen fixed near the right
    edge; the pen draws how loud you are, and its tip shows the state. Your latest words sit
    on the left, where the line fades so they stay readable."""

    W, H = 360, 44
    RADIUS = 12
    MARGIN_BOTTOM = 20          # gap above the taskbar
    STEP = 3.0                  # pixels of paper per mic level (~31 a second)
    PEN_X = W - 24              # where the pen sits
    TEXT_LEFT, TEXT_RIGHT = 16, W - 104

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput
                         | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        # macOS hides tool windows whenever their app isn't active, and while you dictate
        # this app never is; this keeps the talk box showing over whatever you're using.
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow)
        self.setFixedSize(self.W, self.H)
        self.trace = Trace(keep=160)
        self.mode = "hidden"
        self.hint = "Listening"
        self.text = ""
        self.pulse = 1.0
        self.sweep = 0.0
        self.text_font = T.font(14, QFont.Weight.Medium)
        self.glass = False          # True once Windows agrees to blur behind the box
        self._native_done = False
        self._anim = None
        self._ticker = Ticker(self)

        # The red pen tip breathes while it listens.
        self._pulse = QVariantAnimation(self)
        self._pulse.setDuration(1400)
        self._pulse.setStartValue(1.0)
        self._pulse.setKeyValueAt(0.5, 0.35)
        self._pulse.setEndValue(1.0)
        self._pulse.setEasingCurve(QEasingCurve.InOutSine)
        self._pulse.setLoopCount(-1)
        self._pulse.valueChanged.connect(self._set_pulse)

        # While transcribing, an arc sweeps round the lifted pen and the paper runs on flat.
        self._sweep = QVariantAnimation(self)
        self._sweep.setDuration(900)
        self._sweep.setStartValue(0.0)
        self._sweep.setEndValue(360.0)
        self._sweep.setLoopCount(-1)
        self._sweep.valueChanged.connect(self._set_sweep)
        self._feed = QTimer(self)             # flat paper while the pen is lifted
        self._feed.setInterval(32)
        self._feed.timeout.connect(lambda: self.trace.push(0.0))

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    # ---- what the engine drives
    def begin(self, hint="Listening"):
        self._hide_timer.stop()
        self._stop_motion()
        self.trace.clear()
        self.trace.running = True
        self.mode, self.text, self.hint = "listening", "", hint
        if T.animations_enabled():
            self._pulse.start()
            self._ticker.start()
        self._appear()
        self.update()

    def level(self, value):
        if self.mode == "listening":
            self.trace.push(value)
            if not self._ticker.isActive():
                self.update()

    def partial(self, text):
        if self.mode in ("listening", "transcribing"):
            self.text = text
            self.update()

    def transcribing(self):
        self._stop_motion()
        self.mode = "transcribing"
        if T.animations_enabled():
            self.trace.running = True
            self._sweep.start()
            self._feed.start()
            self._ticker.start()
        self.update()

    def done(self, text):
        self._stop_motion()
        self.mode, self.text = ("done", text) if text else ("empty", "")
        self.update()
        self._hide_timer.start(1400 if text else 1600)

    def error(self, message):
        self._stop_motion()
        self.mode, self.text = "error", message
        self._appear()
        self.update()
        self._hide_timer.start(4000)

    def cancel(self):
        """Key was only tapped, or the recording was thrown away: go without a result."""
        self._stop_motion()
        self.dismiss()

    # ---- motion
    def _stop_motion(self):
        self._pulse.stop()
        self._sweep.stop()
        self._feed.stop()
        self._ticker.stop()
        self.trace.running = False
        self.pulse = 1.0

    def _set_pulse(self, value):
        self.pulse = float(value)

    def _set_sweep(self, value):
        self.sweep = float(value)

    # ---- showing and hiding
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
        self.move(home + QPoint(0, 8))
        self.setWindowOpacity(0.0)
        self.show()
        group = QParallelAnimationGroup(self)
        for prop, start, end in ((b"windowOpacity", 0.0, 1.0), (b"pos", home + QPoint(0, 8), home)):
            a = QPropertyAnimation(self, prop)
            a.setDuration(170)
            a.setStartValue(start)
            a.setEndValue(end)
            a.setEasingCurve(QEasingCurve.OutCubic)
            group.addAnimation(a)
        self._anim = group
        group.start()

    def dismiss(self):
        self._hide_timer.stop()
        self._stop_motion()
        self.mode = "hidden"
        if not self.isVisible():
            return
        if self._anim is not None:
            self._anim.stop()
        if not T.animations_enabled():
            self.hide()
            return
        a = QPropertyAnimation(self, b"windowOpacity", self)
        a.setDuration(120)                       # leaving is quicker than arriving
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

    def _shape(self):
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, self.W - 1, self.H - 1), self.RADIUS, self.RADIUS)
        return path

    def _paint_glass(self, p):
        """Frosted slate: enough tint that light text stays readable (about 5:1) over a white
        window, thicker if Windows gave us no blur."""
        tint = QColor(T.INK)
        tint.setAlphaF(0.74 if self.glass else 0.90)
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawPath(self._shape())

    def _paint_finish(self, p):
        """A sheen fading down from the top edge and a fine rim, like light on glass."""
        sheen = QLinearGradient(0, 0, 0, self.H)
        sheen.setColorAt(0.0, QColor(255, 255, 255, 22))
        sheen.setColorAt(0.45, QColor(255, 255, 255, 4))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(sheen)
        p.drawPath(self._shape())
        # The rim catches the dusk: lavender along the top edge, cyan along the bottom.
        rim = QLinearGradient(0, 0, 0, self.H)
        rim.setColorAt(0.0, ink(T.LAVENDER, 0.42))
        rim.setColorAt(0.6, ink(T.VIOLET, 0.20))
        rim.setColorAt(1.0, ink(T.CYAN, 0.30))
        p.setPen(QPen(QBrush(rim), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(self._shape())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        self._paint_glass(p)

        paper = QRectF(1, 1, self.W - 2, self.H - 2)
        p.save()
        p.setClipPath(self._shape())
        scroll = (self.trace.count + self.trace.slide()) * self.STEP
        paint_paper(p, paper, scroll)

        baseline, height = self.H - 8.0, self.H - 18.0
        pts = trace_points(self.trace, self.PEN_X, baseline, height, self.STEP)
        live = self.mode in ("listening", "transcribing")
        colour = T.CYAN
        paint_trace(p, paper, pts, colour, fade_until=self.TEXT_RIGHT, dim=not live)
        if live:
            paint_pen_head(p, self.PEN_X, 6, self.H - 6, T.TEXT)
        p.restore()
        self._paint_finish(p)

        if self.mode == "listening":
            tip = pts[-1] if pts else QPointF(self.PEN_X, baseline)
        else:
            tip = QPointF(self.PEN_X, self.H / 2)
        paint_pen_tip(p, tip, self.mode, self.pulse, self.sweep)

        text, hint = self._line()
        area = QRectF(self.TEXT_LEFT, 0, self.TEXT_RIGHT - self.TEXT_LEFT, self.H)
        p.setFont(self.text_font)
        # Speech shows its latest words; an error shows its start, where the problem is named.
        cut = Qt.ElideRight if self.mode == "error" else Qt.ElideLeft
        shown = QFontMetrics(self.text_font).elidedText(text, cut, int(area.width()))
        # A soft dark copy under the text keeps it readable over bright backgrounds.
        p.setPen(QColor(0, 0, 0, 100))
        p.drawText(area.translated(0, 1), Qt.AlignVCenter | Qt.AlignLeft, shown)
        p.setPen(QColor(T.MUTED if hint else (T.ERROR_TEXT if self.mode == "error" else T.TEXT)))
        p.drawText(area, Qt.AlignVCenter | Qt.AlignLeft, shown)
