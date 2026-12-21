"""Draw the app icon (a microphone on a cyan disc) at full size: assets/app.png (1024 px, the
Mac build needs at least 512) and assets/app.ico with the sizes Windows uses."""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen

ROOT = Path(__file__).resolve().parent.parent
CYAN, INK = "#3EE6FF", "#070B1F"


def draw(size):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    k = size / 64
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(CYAN))
    p.drawEllipse(QRectF(1 * k, 1 * k, 62 * k, 62 * k))
    p.setBrush(QColor(INK))
    p.drawRoundedRect(QRectF(25 * k, 12 * k, 14 * k, 25 * k), 7 * k, 7 * k)
    pen = QPen(QColor(INK), 3.2 * k)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(18 * k, 20 * k, 28 * k, 26 * k), 180 * 16, 180 * 16)
    p.drawLine(QPointF(32 * k, 46 * k), QPointF(32 * k, 52 * k))
    p.drawLine(QPointF(24 * k, 52 * k), QPointF(40 * k, 52 * k))
    p.end()
    return img


def png_bytes(img):
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


app = QGuiApplication(["make_icon", "-platform", "offscreen"])
draw(1024).save(str(ROOT / "assets" / "app.png"))

# An .ico holds several sizes, each drawn at that size so small ones stay crisp.
images = [(s, png_bytes(draw(s))) for s in (16, 24, 32, 48, 64, 128, 256)]
offset = 6 + 16 * len(images)
entries, blobs = b"", b""
for s, png in images:
    entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
    blobs += png
    offset += len(png)
(ROOT / "assets" / "app.ico").write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + blobs)
print("wrote assets/app.png (1024 px) and assets/app.ico")
