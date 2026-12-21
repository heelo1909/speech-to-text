"""The "neon dusk" look: colour tokens, type, Qt stylesheet, and window chrome.

Design notes live in DESIGN.md.
"""

import ctypes
import subprocess
import sys
from functools import lru_cache

if sys.platform == "win32":
    from ctypes import wintypes

from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette

from ..config import RESOURCES

ASSETS = RESOURCES / "assets"

# Colour tokens: "neon dusk", the minutes after sunset in a city of glass. Deep blue night,
# a violet-to-magenta band where the sun went down, and cyan light. Named for their role.
INK = "#070B1F"         # deepest: title bar, the darkest sky
NIGHT = "#0B1230"       # window background
PANEL = "#121B42"       # cards, inputs
PANEL_HI = "#1A2557"    # hover and pressed surfaces
RULE = "#28356F"        # dividers, panel borders, switch tracks (decorative edges)
FIELD_EDGE = "#5268B8"  # edges of things you type in or press (3.5:1 on NIGHT, 3.2:1 on PANEL)
TEXT = "#EEF1FF"        # main text (16:1 on NIGHT)
MUTED = "#9AA6D0"       # secondary text (7.4:1 on NIGHT, 6.8:1 on PANEL)
DIM = "#5D6898"         # switched-off controls (meant to read as unavailable)
CYAN = "#3EE6FF"        # live signal, primary action, focus, selection
CYAN_HI = "#8AF1FF"     # hover on cyan
VIOLET = "#7B5CFF"      # the sunset band; "working on it"
MAGENTA = "#E25BD6"     # the sunset band's hot edge
REC = "#FF4FB8"         # recording (the pen tip while it listens)
LAVENDER = "#B7C8FF"    # the setting sun
MINT = "#5BF0C2"        # ready, done
ERROR = "#FF5C7A"       # problems (never used for "recording")
ERROR_TEXT = "#FF8A9E"  # error text that passes 4.5:1 on NIGHT and PANEL

FAMILY = "Segoe UI"           # replaced by Barlow once the font files load
FAMILY_COND = "Segoe UI"


def load_fonts():
    global FAMILY, FAMILY_COND
    families = set()
    for path in sorted((ASSETS / "fonts").glob("*.ttf")):
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id >= 0:
            families.update(QFontDatabase.applicationFontFamilies(font_id))
    if "Barlow" in families:
        FAMILY = "Barlow"
    if "Barlow Semi Condensed" in families:
        FAMILY_COND = "Barlow Semi Condensed"
    return families


FALLBACK_FAMILIES = ["Segoe UI", "Microsoft YaHei UI", "Yu Gothic UI", "Malgun Gothic",
                     "Helvetica Neue", "PingFang SC", "Hiragino Sans"]


def font(px, weight=QFont.Weight.Normal, condensed=False, tabular=False):
    f = QFont(FAMILY_COND if condensed else FAMILY)
    # Barlow only covers Latin. Device names and dictation can be in any script (a Chinese
    # Windows names its microphones 麦克风), so fall back to Windows' own fonts for the rest.
    f.setFamilies([FAMILY_COND if condensed else FAMILY] + FALLBACK_FAMILIES)
    f.setPixelSize(px)
    f.setWeight(weight)
    if tabular:
        try:
            f.setFeature(QFont.Tag("tnum"), 1)
        except (AttributeError, TypeError):
            pass
    return f


def palette():
    pal = QPalette()
    for role, colour in [
        (QPalette.Window, NIGHT), (QPalette.WindowText, TEXT),
        (QPalette.Base, PANEL), (QPalette.AlternateBase, PANEL_HI),
        (QPalette.Text, TEXT), (QPalette.Button, PANEL), (QPalette.ButtonText, TEXT),
        (QPalette.Highlight, CYAN), (QPalette.HighlightedText, NIGHT),
        (QPalette.ToolTipBase, PANEL), (QPalette.ToolTipText, TEXT),
        (QPalette.PlaceholderText, MUTED), (QPalette.Link, CYAN),
    ]:
        pal.setColor(role, QColor(colour))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(DIM))
    return pal


def stylesheet():
    chevron = (ASSETS / "ui" / "chevron-down.svg").as_posix()
    return f"""
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {RULE};
           padding: 6px 8px; font-size: 14px; }}

QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 26px; font-weight: 600; }}
QLabel[role="section"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 20px; font-weight: 600;
                          letter-spacing: 0.3px; }}
QLabel[role="bannerLead"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 20px; font-weight: 500; }}
QLabel[role="field"] {{ font-size: 16px; font-weight: 500; }}
QLabel[role="muted"] {{ color: {MUTED}; font-size: 14px; }}
QLabel[role="muted"]:disabled, QLabel[role="field"]:disabled {{ color: {DIM}; }}
QLabel[role="result"] {{ color: {TEXT}; font-size: 20px; }}
QLabel[role="resultHint"] {{ color: {MUTED}; font-size: 20px; }}
QLabel[role="error"] {{ color: {ERROR_TEXT}; font-size: 14px; }}
QLabel[role="transcript"] {{ color: {TEXT}; font-size: 26px; }}
QLabel[role="transcriptHint"] {{ color: {MUTED}; font-size: 26px; }}

QFrame[role="panel"] {{ background: {PANEL}; border: 1px solid {RULE}; border-radius: 14px; }}
QFrame[role="row"] {{ border: none; border-bottom: 1px solid {RULE}; }}
QFrame[role="divider"] {{ background: {RULE}; border: none; min-height: 1px; max-height: 1px; }}

QPushButton {{ background: {PANEL}; color: {TEXT}; border: 1px solid {FIELD_EDGE};
              border-radius: 8px; padding: 9px 18px; font-size: 16px; font-weight: 500; }}
QPushButton:hover {{ background: {PANEL_HI}; }}
QPushButton:focus {{ border: 2px solid {CYAN}; padding: 8px 17px; }}
QPushButton[kind="primary"] {{ background: {CYAN}; color: {INK}; border: 1px solid {CYAN}; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {CYAN_HI}; }}
QPushButton[kind="primary"]:focus {{ border: 2px solid {TEXT}; }}
QPushButton[kind="primary"]:disabled {{ background: transparent; border: 1px solid {FIELD_EDGE}; color: {DIM}; }}
QPushButton[kind="tab"] {{ background: transparent; color: {MUTED}; border: none;
                          border-bottom: 2px solid transparent; border-radius: 0;
                          padding: 10px 2px 9px 2px; margin-right: 26px; font-weight: 500; }}
QPushButton[kind="tab"]:hover {{ color: {TEXT}; }}
QPushButton[kind="tab"]:checked {{ color: {TEXT}; border-bottom: 2px solid {CYAN}; }}
QPushButton[kind="tab"]:focus {{ background: {PANEL_HI}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QPushButton[kind="ghost"] {{ background: transparent; color: {MUTED}; border: 1px solid transparent;
                            padding: 6px 10px; font-size: 14px; }}
QPushButton[kind="ghost"]:hover {{ color: {TEXT}; background: {PANEL_HI}; }}
QPushButton[kind="ghost"]:focus {{ border: 2px solid {CYAN}; padding: 5px 9px; }}
QPushButton[kind="ghost"]:disabled {{ color: {DIM}; }}
QPushButton[kind="danger"] {{ background: transparent; color: {ERROR_TEXT}; border: 1px solid {ERROR};
                             padding: 6px 10px; font-size: 14px; }}
QPushButton[kind="danger"]:focus {{ border: 2px solid {ERROR}; padding: 5px 9px; }}
QPushButton[kind="icon"] {{ background: transparent; border: 1px solid transparent; padding: 0; }}
QPushButton[kind="icon"]:hover {{ background: {PANEL_HI}; }}
QPushButton[kind="icon"]:focus {{ border: 2px solid {CYAN}; }}

QComboBox {{ background: {PANEL}; color: {TEXT}; border: 1px solid {FIELD_EDGE}; border-radius: 8px;
            padding: 8px 12px; font-size: 16px; }}
QComboBox:hover {{ border-color: {LAVENDER}; }}
QComboBox:focus {{ border: 2px solid {CYAN}; padding: 7px 11px; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; color: {TEXT}; border: 1px solid {RULE};
                               selection-background-color: {PANEL_HI}; selection-color: {TEXT};
                               outline: 0; padding: 4px; }}

QPlainTextEdit {{ background: {PANEL}; color: {TEXT}; border: 1px solid {FIELD_EDGE}; border-radius: 8px;
                 padding: 8px 10px; font-size: 16px;
                 selection-background-color: {CYAN}; selection-color: {INK}; }}
QPlainTextEdit:focus {{ border: 2px solid {CYAN}; padding: 7px 9px; }}

QLineEdit {{ background: {PANEL}; color: {TEXT}; border: 1px solid {FIELD_EDGE}; border-radius: 8px;
            padding: 8px 12px; font-size: 16px;
            selection-background-color: {CYAN}; selection-color: {INK}; }}
QLineEdit:hover {{ border-color: {LAVENDER}; }}
QLineEdit:focus {{ border: 2px solid {CYAN}; padding: 7px 11px; }}

QProgressBar {{ background: {PANEL}; border: 1px solid {RULE}; border-radius: 4px; max-height: 8px; }}
QProgressBar::chunk {{ background: {CYAN}; border-radius: 3px; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {RULE}; border-radius: 3px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {MUTED}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}

QMenu {{ background: {PANEL}; color: {TEXT}; border: 1px solid {RULE}; padding: 4px; font-size: 14px; }}
QMenu::item {{ padding: 8px 28px 8px 28px; border-radius: 4px; }}
QMenu::item:selected {{ background: {PANEL_HI}; }}
QMenu::separator {{ height: 1px; background: {RULE}; margin: 4px 8px; }}
"""


# ------------------------------------------------------------ window chrome

def on_windows():
    return QGuiApplication.platformName() == "windows"


def _colorref(hex_colour):
    c = QColor(hex_colour)
    return c.red() | (c.green() << 8) | (c.blue() << 16)


def style_title_bar(widget):
    """Dark title bar in the app's deepest blue (Windows 11)."""
    if not on_windows():
        return
    try:
        dwm = ctypes.WinDLL("dwmapi")
        hwnd = wintypes.HWND(int(widget.winId()))
        for attr, value in ((20, 1), (35, _colorref(INK)), (36, _colorref(TEXT))):
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
    except OSError:
        pass


def animations_enabled():
    """False when the system asks for reduced motion (Windows: 'Animation effects' off;
    macOS: 'Reduce motion' on)."""
    if sys.platform == "darwin":
        return not _mac_reduce_motion()
    if sys.platform != "win32":
        return True
    value = wintypes.BOOL(True)
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(value), 0)
    except OSError:
        return True
    return bool(value.value)


@lru_cache(maxsize=1)
def _mac_reduce_motion():
    try:
        out = subprocess.run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"],
                             capture_output=True, text=True, timeout=3).stdout.strip()
        return out == "1"
    except (OSError, subprocess.SubprocessError):
        return False
