"""The "studio console" look: colour tokens, type, Qt stylesheet, and window chrome.

Design notes live in DESIGN.md.
"""

import ctypes
from ctypes import wintypes

from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette

from ..config import ROOT

ASSETS = ROOT / "assets"

# Colour tokens, named for their role on a mixing desk.
SLATE = "#1F2530"       # window background
CONSOLE = "#282F3C"     # raised panels, inputs
RAISED = "#313A49"      # hover and pressed surfaces
RAIL = "#3B4555"        # dividers, borders, switch tracks
PAPER = "#ECE6D9"       # main text
FADER = "#A0A8B6"       # secondary text (6.5:1 on SLATE)
LAMP = "#F2A83A"        # amber: live signal, primary action, focus
LAMP_HOVER = "#F5B961"
LAMP_OFF = "#3F3829"    # unlit meter segment
TALLY = "#E5534B"       # red: recording, clipping
TALLY_TEXT = "#F07A72"  # red that passes 4.5:1 as text on SLATE
SAGE = "#8DBE8F"        # ready
DISABLED = "#6E7686"    # switched-off controls (meant to read as unavailable)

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


FALLBACK_FAMILIES = ["Segoe UI", "Microsoft YaHei UI", "Yu Gothic UI", "Malgun Gothic"]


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
        (QPalette.Window, SLATE), (QPalette.WindowText, PAPER),
        (QPalette.Base, CONSOLE), (QPalette.AlternateBase, RAISED),
        (QPalette.Text, PAPER), (QPalette.Button, CONSOLE), (QPalette.ButtonText, PAPER),
        (QPalette.Highlight, LAMP), (QPalette.HighlightedText, SLATE),
        (QPalette.ToolTipBase, CONSOLE), (QPalette.ToolTipText, PAPER),
        (QPalette.PlaceholderText, FADER), (QPalette.Link, LAMP),
    ]:
        pal.setColor(role, QColor(colour))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(DISABLED))
    return pal


def stylesheet():
    chevron = (ASSETS / "ui" / "chevron-down.svg").as_posix()
    return f"""
QToolTip {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL};
           padding: 6px 8px; font-size: 14px; }}

QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 26px; font-weight: 600; }}
QLabel[role="section"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 20px; font-weight: 600; }}
QLabel[role="bannerLead"] {{ font-family: "{FAMILY_COND}", "Microsoft YaHei UI"; font-size: 20px; font-weight: 500; }}
QLabel[role="field"] {{ font-size: 16px; font-weight: 500; }}
QLabel[role="muted"] {{ color: {FADER}; font-size: 14px; }}
QLabel[role="muted"]:disabled, QLabel[role="field"]:disabled {{ color: {DISABLED}; }}
QLabel[role="result"] {{ color: {PAPER}; font-size: 20px; }}
QLabel[role="resultHint"] {{ color: {FADER}; font-size: 20px; }}
QLabel[role="error"] {{ color: {TALLY_TEXT}; font-size: 14px; }}
QLabel[role="transcript"] {{ color: {PAPER}; font-size: 26px; }}
QLabel[role="transcriptHint"] {{ color: {FADER}; font-size: 26px; }}

QFrame#liveCard {{ background: {CONSOLE}; border-radius: 10px; }}
QFrame[role="row"] {{ border: none; border-bottom: 1px solid {RAIL}; }}
QFrame[role="divider"] {{ background: {RAIL}; border: none; min-height: 1px; max-height: 1px; }}

QPushButton {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL};
              border-radius: 6px; padding: 9px 18px; font-size: 16px; font-weight: 500; }}
QPushButton:hover {{ background: {RAISED}; }}
QPushButton:focus {{ border: 2px solid {LAMP}; padding: 8px 17px; }}
QPushButton[kind="primary"] {{ background: {LAMP}; color: {SLATE}; border: 1px solid {LAMP}; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {LAMP_HOVER}; }}
QPushButton[kind="primary"]:focus {{ border: 2px solid {PAPER}; }}
QPushButton[kind="primary"]:disabled {{ background: {CONSOLE}; border: 1px solid {RAIL}; color: {FADER}; }}
QPushButton[kind="tab"] {{ background: transparent; color: {FADER}; border: none;
                          border-bottom: 2px solid transparent; border-radius: 0;
                          padding: 10px 2px 9px 2px; margin-right: 24px; }}
QPushButton[kind="tab"]:hover {{ color: {PAPER}; }}
QPushButton[kind="tab"]:checked {{ color: {PAPER}; border-bottom: 2px solid {LAMP}; }}
QPushButton[kind="tab"]:focus {{ background: {RAISED}; border-top-left-radius: 4px; border-top-right-radius: 4px; }}
QPushButton[kind="ghost"] {{ background: transparent; color: {FADER}; border: 1px solid transparent;
                            padding: 6px 10px; font-size: 14px; }}
QPushButton[kind="ghost"]:hover {{ color: {PAPER}; background: {RAISED}; }}
QPushButton[kind="ghost"]:focus {{ border: 2px solid {LAMP}; padding: 5px 9px; }}
QPushButton[kind="icon"] {{ background: transparent; border: 1px solid transparent; padding: 0; }}
QPushButton[kind="icon"]:hover {{ background: {RAISED}; }}
QPushButton[kind="icon"]:focus {{ border: 2px solid {LAMP}; }}

QComboBox {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL}; border-radius: 6px;
            padding: 8px 12px; font-size: 16px; }}
QComboBox:hover {{ border-color: {FADER}; }}
QComboBox:focus {{ border: 2px solid {LAMP}; padding: 7px 11px; }}
QComboBox::drop-down {{ border: none; width: 32px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL};
                               selection-background-color: {RAISED}; selection-color: {PAPER};
                               outline: 0; padding: 4px; }}

QPlainTextEdit {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL}; border-radius: 6px;
                 padding: 8px 10px; font-size: 16px;
                 selection-background-color: {LAMP}; selection-color: {SLATE}; }}
QPlainTextEdit:focus {{ border: 2px solid {LAMP}; padding: 7px 9px; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {RAIL}; border-radius: 3px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {FADER}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: none; }}

QMenu {{ background: {CONSOLE}; color: {PAPER}; border: 1px solid {RAIL}; padding: 4px; font-size: 14px; }}
QMenu::item {{ padding: 8px 28px 8px 28px; border-radius: 4px; }}
QMenu::item:selected {{ background: {RAISED}; }}
QMenu::separator {{ height: 1px; background: {RAIL}; margin: 4px 8px; }}
"""


# ------------------------------------------------------------ window chrome

def on_windows():
    return QGuiApplication.platformName() == "windows"


def _colorref(hex_colour):
    c = QColor(hex_colour)
    return c.red() | (c.green() << 8) | (c.blue() << 16)


def style_title_bar(widget):
    """Dark title bar in the app's own slate (Windows 11)."""
    if not on_windows():
        return
    try:
        dwm = ctypes.WinDLL("dwmapi")
        hwnd = wintypes.HWND(int(widget.winId()))
        for attr, value in ((20, 1), (35, _colorref(SLATE)), (36, _colorref(PAPER))):
            v = ctypes.c_int(value)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))
    except OSError:
        pass


def animations_enabled():
    """False when Windows' 'Animation effects' setting is off (reduced motion)."""
    value = wintypes.BOOL(True)
    try:
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(value), 0)
    except OSError:
        return True
    return bool(value.value)
