"""Render doodle sheets (mascot moods, avatar parts) for visual review."""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication, QImage, QPainter, QColor
from PySide6.QtCore import QRectF
app = QGuiApplication([])
from totem.ui.doodles.mascot import Mood, mascot_svg, DoodleColors
from totem.ui.doodles.render import svg_pixmap

PAPER = DoodleColors(ink="#161616", paper="#FFFFFF", leaf="#2FB37A", cheek="#F6B9A6", spark="#F2C14E")
INK = DoodleColors(ink="#EDEBE6", paper="#22211E", leaf="#4ACB93", cheek="#C97E6C", spark="#F2C14E")
out = sys.argv[1]
moods = list(Mood)
img = QImage(len(moods) * 170 + 20, 2 * 220 + 20, QImage.Format.Format_ARGB32)
p = QPainter(img)
for row, (bg, c) in enumerate((("#F6F4EE", PAPER), ("#161514", INK))):
    p.fillRect(0, row * 220, img.width(), 230, QColor(bg))
    for i, m in enumerate(moods):
        pm = svg_pixmap(mascot_svg(m, c), 150, 190, 1.0)
        p.drawPixmap(20 + i * 170, 15 + row * 220, pm)
p.end()
img.save(out)

# Avatar parts sheet
from totem.ui.doodles.avatar import PARTS, avatar_svg, part_thumb_svg
rows = list(PARTS.items())
cols = max(len(v) for _, v in rows)
img = QImage(cols * 150 + 20, len(rows) * 150 + 20 + 170, QImage.Format.Format_ARGB32)
img.fill(QColor("#FFFFFF"))
p = QPainter(img)
for r, (cat, parts) in enumerate(rows):
    for c, part in enumerate(parts):
        p.fillRect(10 + c * 150, 10 + r * 150, 140, 140, QColor("#F3F1EB"))
        p.drawPixmap(10 + c * 150, 10 + r * 150, svg_pixmap(part_thumb_svg(cat, part.key), 140, 140, 1.0))
combos = [
    {"hair": "bob", "top": "hoodie", "glasses": "round", "skin": 1, "cloth": 1, "background": 1},
    {"hair": "spiky", "top": "jacket", "glasses": "shades", "skin": 3, "cloth": 5, "background": 3, "item": "earring"},
    {"hair": "long", "top": "turtleneck", "item": "flower", "skin": 2, "cloth": 4, "background": 4, "accent": 2},
    {"hair": "beanie", "top": "tee", "item": "mug", "skin": 4, "cloth": 2, "background": 2, "accent": 1},
    {"hair": "bun", "top": "shirt", "item": "headphones", "glasses": "square", "skin": 5, "cloth": 3, "background": 5, "accent": 3},
]
y = 10 + len(rows) * 150
for i, cfg in enumerate(combos):
    p.drawPixmap(10 + i * 160, y, svg_pixmap(avatar_svg(cfg, round_tile=True), 150, 150, 1.0))
p.end()
img.save(out.replace(".png", "-avatar.png"))
