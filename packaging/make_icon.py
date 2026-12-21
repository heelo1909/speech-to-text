"""Render the app icon (a microphone on a cyan disc, the same one the window uses) to
assets/app.ico at the sizes Windows asks for, and assets/app.png for the Mac build."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402

app = QGuiApplication(["make_icon", "-platform", "offscreen"])
from localdictation.ui.widgets import app_icon  # noqa: E402

icon = app_icon()
out = ROOT / "assets"
big = icon.pixmap(1024, 1024).toImage()
big.save(str(out / "app.png"))

# .ico holds several sizes; Qt writes one image per file, so build the ICO container by hand.
import struct  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402

images = []
for size in (16, 24, 32, 48, 64, 128, 256):
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(0)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(img.rect(), big)
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    images.append((size, bytes(data)))

header = struct.pack("<HHH", 0, 1, len(images))
offset = 6 + 16 * len(images)
entries, blobs = b"", b""
for size, png in images:
    entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
    blobs += png
    offset += len(png)
(out / "app.ico").write_bytes(header + entries + blobs)
print("wrote", out / "app.ico", "and", out / "app.png")
