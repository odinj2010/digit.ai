"""Draws the monsters of quest_srd.py, in the style of the heroes in quest_art.py: about one unit wide each way, around 0, 0."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainterPath

import quest_art as art

BONE, IRON, WOOD = "#ece6d2", "#c3cad6", "#8a5a33"


class Brush:
    """Short words for the pictures below. Everything gets lighter for a moment when it is hit."""

    def __init__(self, painter, clock, hurt): self.painter, self.clock, self.hurt = painter, clock, hurt

    def fill(self, color, line=0.05, flat=False):
        color = QColor(color)
        if self.hurt > 0.05: color = QColor.fromRgbF(*(c + (1 - c) * min(0.75, self.hurt) for c in (color.redF(), color.greenF(), color.blueF())))
        self.painter.setPen(art.pen(line) if line else Qt.PenStyle.NoPen)
        self.painter.setBrush(color if flat else art.shade(color))

    def blob(self, x, y, wide, tall, color, line=0.05, flat=False):
        self.fill(color, line, flat)
        self.painter.drawEllipse(QPointF(x, y), wide, tall)

    def poly(self, color, *points, line=0.05, flat=False):
        self.fill(color, line, flat)
        self.painter.drawPolygon(art.shape(*points))

    def box(self, color, x, y, wide, tall, round_by=0.06, line=0.05):
        self.fill(color, line)
        self.painter.drawRoundedRect(QRectF(x, y, wide, tall), round_by, round_by)

    def line(self, color, width, *points):
        for wide, ink in ((width + 0.07, art.INK), (width, color)):
            self.painter.setPen(art.pen(wide, ink))
            self.painter.drawPolyline(art.shape(*points))

    def curve(self, color, width, start, one, two, end):
        path = QPainterPath(QPointF(*start))
        path.cubicTo(QPointF(*one), QPointF(*two), QPointF(*end))
        self.painter.setBrush(Qt.BrushStyle.NoBrush)
        for wide, ink in ((width + 0.07, art.INK), (width, color)):
            self.painter.setPen(art.pen(wide, ink))
            self.painter.drawPath(path)

    def eyes(self, x, y, apart, size, color="#ffe14d", angry=True):
        for side in (-1, 1):
            self.blob(x + side * apart, y, size, size, color, 0.03, True)
            self.blob(x + side * apart, y, size * 0.42, size * 0.55, "#140d1c", 0, True)
            if angry:
                self.painter.setPen(art.pen(0.055))
                self.painter.drawLine(QPointF(x + side * (apart - size * 1.1), y - size * 0.6), QPointF(x + side * (apart + size * 1.2), y - size * 1.5))

    def teeth(self, x, y, wide, count, tall, down=True):
        step = wide / count
        for i in range(count): self.poly("#fffbe8", (x + i * step, y), (x + (i + 1) * step, y), (x + (i + 0.5) * step, y + (tall if down else -tall)), line=0.025, flat=True)


def shadow(b, wide=0.62): b.blob(0.03, 0.82, wide, 0.15, QColor(0, 0, 0, 90), 0, True)


def rat(b):
    b.curve("#d98f95", 0.06, (-0.5, 0.5), (-1.0, 0.6), (-0.9, 0.0 + 0.08 * math.sin(b.clock * 4)), (-0.7, -0.1))
    for x in (-0.36, -0.1, 0.3): b.line("#d98f95", 0.07, (x, 0.6), (x + 0.04, 0.78))
    b.blob(-0.12, 0.38, 0.52, 0.36, "#8b7f78")
    b.blob(0.12, -0.06, 0.17, 0.17, "#d98f95")
    b.poly("#9a8d85", (0.02, 0.1), (0.4, -0.02), (0.92, 0.42), (0.86, 0.52), (0.2, 0.62))
    b.blob(0.34, -0.06, 0.16, 0.16, "#d98f95")
    b.blob(0.9, 0.44, 0.07, 0.06, "#e88")
    b.blob(0.5, 0.2, 0.07, 0.07, "#ff4d4d", 0.03, True)
    b.teeth(0.7, 0.54, 0.12, 2, 0.13)


def small_folk(b, skin, cloth, ears):
    """The body that goblins and kobolds share."""
    for side in (-1, 1): b.line(skin, 0.12, (side * 0.15, 0.5), (side * 0.2, 0.76))
    b.poly(cloth, (-0.28, 0.0), (0.28, 0.0), (0.38, 0.6), (-0.38, 0.6))
    b.line(WOOD, 0.05, (-0.32, 0.34), (0.32, 0.34))
    b.line(skin, 0.11, (-0.26, 0.1), (-0.5, 0.36))
    if ears:
        for side in (-1, 1): b.poly(skin, (side * 0.24, -0.42), (side * 0.86, -0.56), (side * 0.3, -0.12))
    b.blob(0, -0.28, 0.38, 0.33, skin)


def goblin(b):
    small_folk(b, "#7fae4a", "#7a5a3a", True)
    b.eyes(0, -0.32, 0.15, 0.1)
    b.poly("#6d9a3e", (-0.05, -0.26), (0.05, -0.26), (0.0, -0.1), line=0.03)
    b.teeth(-0.16, -0.08, 0.32, 4, 0.07)
    b.line("#7fae4a", 0.11, (0.26, 0.1), (0.5, 0.12))
    b.poly(IRON, (0.46, 0.08), (0.56, -0.5), (0.72, -0.62), (0.64, 0.08))
    b.line(WOOD, 0.08, (0.44, 0.1), (0.68, 0.1))


def archer(b):
    small_folk(b, "#8fb552", "#4c5f7a", True)
    b.poly("#3c4c63", (-0.42, -0.3), (-0.3, -0.62), (0.0, -0.76), (0.3, -0.62), (0.42, -0.3), (0.0, -0.44))
    b.eyes(0, -0.27, 0.15, 0.09)
    b.teeth(-0.12, -0.06, 0.24, 3, 0.06)
    b.line("#8fb552", 0.11, (0.26, 0.1), (0.52, 0.06))
    b.curve(WOOD, 0.06, (0.44, -0.48), (0.86, -0.3), (0.86, 0.4), (0.44, 0.58))
    b.painter.setPen(art.pen(0.025, "#ffffff"))
    b.painter.drawPolyline(art.shape((0.44, -0.48), (0.2, 0.05), (0.44, 0.58)))
    b.painter.drawLine(QPointF(0.2, 0.05), QPointF(0.86, 0.05))


def kobold(b):
    b.curve("#b5533a", 0.12, (-0.1, 0.5), (-0.5, 0.8), (-0.8, 0.6), (-0.76, 0.24))
    small_folk(b, "#c9623f", "#5a6b4a", False)
    for side in (-1, 1): b.poly(BONE, (side * 0.14, -0.54), (side * 0.32, -0.92), (side * 0.32, -0.42), line=0.04)
    b.poly("#d9744e", (-0.2, -0.26), (0.2, -0.26), (0.13, 0.08), (-0.13, 0.08))
    b.eyes(0, -0.36, 0.18, 0.09)
    b.teeth(-0.12, 0.04, 0.24, 4, 0.06)
    b.line("#c9623f", 0.11, (0.26, 0.1), (0.5, 0.2))
    b.line(WOOD, 0.05, (0.5, 0.7), (0.56, -0.6))
    b.poly(IRON, (0.48, -0.56), (0.57, -0.88), (0.65, -0.55), line=0.04)


def wolf(b):
    b.curve("#7c8596", 0.2, (-0.5, 0.2), (-0.8, 0.1), (-0.9, -0.2), (-0.82, -0.36 + 0.05 * math.sin(b.clock * 3)))
    for x in (-0.46, -0.24, 0.16, 0.36): b.line("#6d7585", 0.12, (x, 0.3), (x - 0.02, 0.76))
    b.blob(-0.08, 0.2, 0.56, 0.3, "#8a94a6")
    for x in (0.2, 0.46): b.poly("#6d7585", (x - 0.1, -0.36), (x + 0.02, -0.78), (x + 0.14, -0.34))
    b.blob(0.32, -0.14, 0.34, 0.32, "#98a2b4")
    b.poly("#b9c1cf", (0.36, -0.16), (0.92, 0.02), (0.88, 0.14), (0.4, 0.18))
    b.blob(0.9, 0.02, 0.07, 0.06, "#241a2c", 0, True)
    b.teeth(0.54, 0.14, 0.3, 4, 0.1)
    b.blob(0.42, -0.2, 0.08, 0.07, "#ffe14d", 0.03, True)
    b.blob(0.44, -0.2, 0.03, 0.05, "#140d1c", 0, True)


def skull(b, x, y, size, color=BONE, glow="#ff5a4d"):
    b.blob(x, y, size, size * 0.92, color)
    b.box(color, x - size * 0.55, y + size * 0.5, size * 1.1, size * 0.6, 0.04)
    for side in (-1, 1):
        b.blob(x + side * size * 0.4, y + size * 0.05, size * 0.27, size * 0.3, "#1b1226", 0, True)
        b.blob(x + side * size * 0.4, y + size * 0.05, size * 0.1, size * 0.1, glow, 0, True)
    b.poly("#1b1226", (x, y + size * 0.3), (x - size * 0.1, y + size * 0.52), (x + size * 0.1, y + size * 0.52), line=0, flat=True)
    b.painter.setPen(art.pen(0.025))
    for i in (-1, 0, 1): b.painter.drawLine(QPointF(x + i * size * 0.27, y + size * 0.74), QPointF(x + i * size * 0.27, y + size * 1.08))


def skeleton(b):
    for side in (-1, 1): b.line(BONE, 0.07, (side * 0.1, 0.42), (side * 0.2, 0.6), (side * 0.18, 0.78))
    b.line(BONE, 0.07, (0, -0.1), (0, 0.44))
    for y, wide in ((0.02, 0.27), (0.14, 0.25), (0.26, 0.2)): b.curve(BONE, 0.05, (-wide, y), (-wide / 2, y + 0.1), (wide / 2, y + 0.1), (wide, y))
    b.box(BONE, -0.18, 0.38, 0.36, 0.11)
    b.line(BONE, 0.07, (-0.27, 0.0), (-0.48, 0.24), (-0.4, 0.42))
    b.line(BONE, 0.07, (0.27, 0.0), (0.52, 0.12))
    b.poly(IRON, (0.48, 0.1), (0.54, -0.62), (0.61, -0.76), (0.68, -0.62), (0.6, 0.1))
    b.line(WOOD, 0.07, (0.42, 0.1), (0.68, 0.12))
    skull(b, 0, -0.42, 0.32)


def zombie(b):
    sway = 0.04 * math.sin(b.clock * 1.6)
    for side in (-1, 1): b.line("#4a5568", 0.18, (side * 0.16, 0.46), (side * 0.18, 0.74))
    b.poly("#6b5d73", (-0.36, -0.08), (0.36, -0.08), (0.4, 0.5), (0.24, 0.42), (0.1, 0.56), (-0.1, 0.44), (-0.24, 0.56), (-0.4, 0.46))
    b.line("#8fa87a", 0.14, (-0.32, 0.06), (-0.62, 0.14 + sway), (-0.8, 0.02 + sway))
    b.line("#8fa87a", 0.14, (0.32, 0.06), (0.62, 0.1 - sway), (0.82, -0.04 - sway))
    b.blob(sway, -0.4, 0.33, 0.35, "#9bb585")
    b.poly("#39424f", (-0.32 + sway, -0.5), (-0.2 + sway, -0.76), (0.1 + sway, -0.8), (0.34 + sway, -0.52), (0.1 + sway, -0.6), (-0.08 + sway, -0.52))
    b.blob(-0.13 + sway, -0.38, 0.1, 0.1, "#fffbe0", 0.03, True)
    b.blob(0.15 + sway, -0.38, 0.07, 0.07, "#fffbe0", 0.03, True)
    for x in (-0.11, 0.16): b.blob(x + sway, -0.36, 0.03, 0.03, "#1b1226", 0, True)
    b.blob(sway, -0.16, 0.13, 0.07, "#3a1f2b", 0.03, True)
    b.teeth(-0.1 + sway, -0.21, 0.12, 2, 0.06)


def spider(b):
    for side in (-1, 1):
        for i in range(4):
            lift = 0.05 * math.sin(b.clock * 5 + i * 1.7 + side)
            b.line("#3b3048", 0.07, (side * 0.2, 0.2), (side * (0.56 + 0.06 * i), -0.5 + 0.24 * i + lift), (side * (0.72 + 0.09 * (i % 3)), 0.14 + 0.2 * i))
    b.blob(0, -0.18, 0.48, 0.44, "#5a4670")
    b.poly("#d9465a", (-0.12, -0.42), (0.12, -0.42), (-0.12, -0.02), (0.12, -0.02), line=0.03)
    b.blob(0, 0.36, 0.3, 0.26, "#6d5688")
    for x, y, size in ((-0.12, 0.3, 0.075), (0.12, 0.3, 0.075), (-0.2, 0.18, 0.045), (0.2, 0.18, 0.045), (-0.05, 0.19, 0.04), (0.05, 0.19, 0.04)): b.blob(x, y, size, size, "#ff4d5e", 0.02, True)
    for side in (-1, 1): b.poly(BONE, (side * 0.04, 0.52), (side * 0.16, 0.5), (side * 0.07, 0.74), line=0.03)


def magmin(b):
    art.glow(b.painter, 0, 0, 0.95 + 0.05 * math.sin(b.clock * 7), "#ff7a1f", 0.7)
    for i in range(5):
        x, tall = -0.28 + 0.14 * i, 0.3 + 0.1 * math.sin(b.clock * 9 + i * 2)
        b.poly("#ffb52b" if i % 2 else "#ff6a1f", (x - 0.1, -0.44), (x + 0.1, -0.44), (x + 0.03, -0.5 - tall), line=0, flat=True)
    for side in (-1, 1):
        b.line("#3a2430", 0.14, (side * 0.14, 0.44), (side * 0.2, 0.74))
        b.line("#3a2430", 0.12, (side * 0.28, 0.06), (side * 0.56, 0.2), (side * 0.6, -0.06))
    b.blob(0, 0.16, 0.36, 0.38, "#4a2b33")
    b.blob(0, -0.3, 0.34, 0.3, "#4a2b33")
    b.painter.setPen(art.pen(0.05, "#ffb52b"))
    b.painter.drawPolyline(art.shape((-0.2, 0.0), (-0.06, 0.14), (-0.14, 0.3), (0.02, 0.44)))
    b.painter.drawPolyline(art.shape((0.24, 0.06), (0.12, 0.2), (0.2, 0.36)))
    b.eyes(0, -0.32, 0.14, 0.09, "#ffe95c")
    b.poly("#ffb52b", (-0.2, -0.18), (0.2, -0.18), (0.1, -0.08), (-0.1, -0.08), line=0, flat=True)


def specter(b):
    b.painter.setOpacity(b.painter.opacity() * 0.8)
    art.glow(b.painter, 0, 0, 0.95, "#8f7dff", 0.6)
    path = QPainterPath(QPointF(-0.36, -0.2))
    path.cubicTo(QPointF(-0.4, -0.9), QPointF(0.4, -0.9), QPointF(0.36, -0.2))
    path.lineTo(0.5, 0.5)
    for i in range(5): path.lineTo(0.38 - 0.19 * i, (0.84 if i % 2 else 0.5) + 0.06 * math.sin(b.clock * 4 + i))
    path.lineTo(-0.5, 0.56)
    path.closeSubpath()
    b.fill("#b7b0e8", 0.04)
    b.painter.drawPath(path)
    for side in (-1, 1):
        b.line("#b7b0e8", 0.09, (side * 0.34, 0.0), (side * 0.66, -0.12), (side * 0.78, -0.34 + 0.05 * math.sin(b.clock * 3 + side)))
        b.blob(side * 0.14, -0.36, 0.09, 0.13, "#1b1226", 0, True)
        b.blob(side * 0.14, -0.34, 0.035, 0.04, "#9be8ff", 0, True)
    b.blob(0, -0.06, 0.1, 0.17 + 0.03 * math.sin(b.clock * 2), "#1b1226", 0, True)


def armor(b):
    for side in (-1, 1): b.box("#8d97aa", side * 0.17 - 0.12, 0.36, 0.24, 0.42)
    b.poly("#aab4c6", (-0.4, -0.12), (0.4, -0.12), (0.3, 0.46), (-0.3, 0.46))
    b.line("#ffd23f", 0.04, (0, -0.06), (0, 0.4))
    for side in (-1, 1): b.blob(side * 0.44, -0.06, 0.2, 0.17, "#8d97aa")
    b.line("#8d97aa", 0.14, (-0.46, 0.06), (-0.54, 0.34))
    b.line("#8d97aa", 0.14, (0.46, 0.06), (0.58, 0.18))
    b.poly(IRON, (0.52, 0.14), (0.54, -0.72), (0.62, -0.88), (0.7, -0.72), (0.66, 0.14))
    b.line("#ffd23f", 0.07, (0.46, 0.14), (0.74, 0.14))
    b.box("#aab4c6", -0.28, -0.74, 0.56, 0.58, 0.16)
    b.poly("#c0392b", (-0.05, -0.72), (0.05, -0.72), (0.02, -1.0), (-0.34, -0.94), line=0.04)
    b.box("#15101f", -0.2, -0.52, 0.4, 0.13, 0.03, 0)
    for side in (-1, 1): art.glow(b.painter, side * 0.09, -0.455, 0.1, "#63ecff", 1.0)
    b.painter.setPen(art.pen(0.03))
    for x in (-0.1, 0, 0.1): b.painter.drawLine(QPointF(x, -0.32), QPointF(x, -0.22))


def cube(b):
    push = 0.03 * math.sin(b.clock * 2.4)
    skin = QColor(110, 235, 170, 120)
    b.painter.save()
    skull(b, -0.24, 0.3, 0.17)
    b.painter.restore()
    b.line(BONE, 0.05, (0.14, 0.56), (0.44, 0.36))
    b.poly(IRON, (0.12, 0.2), (0.4, -0.3), (0.46, -0.26), (0.2, 0.24), line=0.03)
    b.blob(-0.36, -0.2, 0.09, 0.07, "#ffd23f", 0.03)
    b.painter.setPen(art.pen(0.05, "#2f8f62"))
    b.painter.setBrush(skin)
    b.painter.drawRoundedRect(QRectF(-0.68 - push, -0.5 + push, 1.36 + 2 * push, 1.28 - push), 0.12, 0.12)
    b.painter.setBrush(QColor(190, 255, 220, 130))
    b.painter.drawPolygon(art.shape((-0.66 - push, -0.46 + push), (-0.42, -0.8 + push), (0.86, -0.8 + push), (0.66 + push, -0.46 + push)))
    b.painter.drawPolygon(art.shape((0.68 + push, -0.44 + push), (0.88, -0.78 + push), (0.88, 0.5), (0.68 + push, 0.74)))
    for i in range(4):
        part = (b.clock * 0.25 + i / 4) % 1
        b.blob(-0.45 + 0.3 * i, 0.65 - 1.05 * part, 0.05, 0.05, QColor(230, 255, 240, 150), 0, True)


def mimic(b):
    gape = 0.1 + 0.05 * math.sin(b.clock * 3)
    b.box("#7d5230", -0.7, 0.12, 1.4, 0.66)
    b.blob(0, 0.12, 0.62, 0.16 + gape / 2, "#4a1426", 0.04, True)
    b.curve("#e8557a", 0.17, (0.0, 0.14), (0.2, 0.3), (0.5, 0.3), (0.62, 0.6 + gape / 2))
    b.painter.save()
    b.painter.translate(0, -gape)
    b.fill("#94643b")
    b.painter.drawChord(QRectF(-0.7, -0.7, 1.4, 1.3), 0, 180 * 16)
    for x in (-0.58, 0.44): b.box("#ffd23f", x, -0.4, 0.14, 0.34, 0.02)
    b.teeth(-0.66, -0.05, 1.32, 8, 0.18)
    b.eyes(0, -0.32, 0.22, 0.12)
    b.painter.restore()
    b.teeth(-0.62, 0.28, 1.24, 7, 0.16, False)
    for x in (-0.58, 0.44): b.box("#ffd23f", x, 0.34, 0.14, 0.42, 0.02)


def brute(b, skin, cloth, wide=0.5):
    """The body of the big ones."""
    for side in (-1, 1): b.line(skin, 0.2, (side * 0.22, 0.44), (side * 0.26, 0.72))
    b.blob(0, 0.14, wide, 0.46, skin)
    b.poly(cloth, (-wide * 0.94, 0.32), (wide * 0.94, 0.32), (wide * 0.8, 0.64), (0.14, 0.56), (0.0, 0.7), (-0.16, 0.56), (-wide * 0.8, 0.64))
    b.line(skin, 0.19, (-wide + 0.02, -0.06), (-wide - 0.18, 0.26), (-wide - 0.1, 0.46))


def club(b, skin, x=0.72):
    b.line(skin, 0.19, (0.46, -0.06), (x, 0.12))
    b.poly(WOOD, (x - 0.08, 0.2), (x - 0.14, -0.62), (x + 0.02, -0.8), (x + 0.2, -0.62), (x + 0.08, 0.2))
    for px, py in ((x - 0.12, -0.5), (x + 0.17, -0.56), (x + 0.02, -0.72)): b.blob(px, py, 0.05, 0.05, IRON, 0.02)


def ogre(b):
    brute(b, "#c29a6b", "#6b4a35")
    b.blob(0, -0.46, 0.33, 0.31, "#cfa776")
    for side in (-1, 1): b.blob(side * 0.34, -0.46, 0.09, 0.11, "#c29a6b")
    b.eyes(0, -0.52, 0.12, 0.07)
    b.blob(0, -0.42, 0.09, 0.07, "#b5855a", 0.03)
    b.box("#4a1f22", -0.18, -0.31, 0.36, 0.08, 0.03, 0.03)
    b.teeth(-0.17, -0.25, 0.1, 1, 0.13, False)
    b.teeth(0.07, -0.25, 0.1, 1, 0.13, False)
    club(b, "#c29a6b")


def minotaur(b):
    brute(b, "#8a5a3c", "#7a2430")
    for side in (-1, 1):
        b.curve(BONE, 0.11, (side * 0.24, -0.62), (side * 0.6, -0.6), (side * 0.72, -0.76), (side * 0.6, -1.0))
        b.poly("#8a5a3c", (side * 0.26, -0.5), (side * 0.54, -0.4), (side * 0.26, -0.34))
    b.blob(0, -0.52, 0.32, 0.28, "#99653f")
    b.blob(0, -0.28, 0.22, 0.18, "#c99a72")
    for side in (-1, 1): b.blob(side * 0.08, -0.29, 0.035, 0.05, "#2a1420", 0, True)
    b.painter.setBrush(Qt.BrushStyle.NoBrush)
    b.painter.setPen(art.pen(0.04, "#ffd23f"))
    b.painter.drawEllipse(QPointF(0, -0.18), 0.08, 0.08)
    b.eyes(0, -0.56, 0.14, 0.07, "#ff5a4d")
    b.line("#8a5a3c", 0.19, (0.46, -0.06), (0.7, 0.14))
    b.line(WOOD, 0.07, (0.7, 0.68), (0.74, -0.6))
    for side in (-1, 1): b.poly(IRON, (0.74 + side * 0.04, -0.58), (0.74 + side * 0.32, -0.72), (0.74 + side * 0.32, -0.14), (0.73 + side * 0.04, -0.28))


def troll(b):
    brute(b, "#5f8f6b", "#4b3a4f", 0.4)
    b.line("#5f8f6b", 0.15, (0.36, -0.1), (0.68, 0.2), (0.62, 0.56))
    for x in (-0.5, 0.62):
        for i in (-1, 0, 1): b.poly(BONE, (x + i * 0.09 - 0.03, 0.54), (x + i * 0.09 + 0.04, 0.54), (x + i * 0.12, 0.74), line=0.025)
    for i in range(5): b.line("#2f4a3b", 0.05, (-0.2 + 0.1 * i, -0.66), (-0.32 + 0.16 * i + 0.02 * math.sin(b.clock * 3 + i), -0.98 + 0.04 * abs(i - 2)))
    b.poly("#6ca07a", (-0.28, -0.66), (0.28, -0.66), (0.24, -0.24), (0.0, -0.1), (-0.24, -0.24))
    for side in (-1, 1): b.poly("#5f8f6b", (side * 0.26, -0.6), (side * 0.6, -0.72), (side * 0.27, -0.38))
    b.eyes(0, -0.52, 0.13, 0.07)
    b.curve("#5f8f6b", 0.1, (0, -0.48), (0.1, -0.4), (0.18, -0.34), (0.06, -0.28))
    b.teeth(-0.16, -0.2, 0.32, 4, 0.1)


def dragon(b):
    flap = 0.09 * math.sin(b.clock * 2.2)
    for side in (-1, 1): b.poly("#a02a2a", (side * 0.2, 0.0), (side * 0.62, -0.72 - flap), (side * 0.98, -0.5 - flap), (side * 0.88, -0.1), (side * 0.7, -0.2), (side * 0.6, 0.14), (side * 0.44, 0.0), (side * 0.3, 0.3))
    b.curve("#c0392b", 0.15, (-0.2, 0.56), (-0.7, 0.9), (-1.0, 0.6), (-0.84, 0.3))
    b.poly("#ffb52b", (-0.94, 0.34), (-0.74, 0.34), (-0.84, 0.08), line=0.04)
    for side in (-1, 1): b.blob(side * 0.32, 0.62, 0.2, 0.16, "#b03328")
    b.blob(0, 0.3, 0.38, 0.44, "#c0392b")
    b.blob(0, 0.36, 0.22, 0.33, "#f0b070", 0.03)
    b.line("#c0392b", 0.24, (0, 0.0), (0.02, -0.34))
    for side in (-1, 1): b.poly(BONE, (side * 0.1, -0.6), (side * 0.34, -1.0), (side * 0.28, -0.52), line=0.04)
    b.blob(0, -0.46, 0.3, 0.26, "#d1453a")
    b.poly("#dd5a48", (-0.18, -0.42), (0.18, -0.42), (0.13, -0.1), (-0.13, -0.1))
    for side in (-1, 1): b.blob(side * 0.07, -0.18, 0.025, 0.03, "#2a0f14", 0, True)
    b.eyes(0, -0.5, 0.16, 0.08)
    b.teeth(-0.13, -0.11, 0.26, 4, 0.08)
    art.glow(b.painter, 0, 0.0, 0.2 + 0.05 * math.sin(b.clock * 5), "#ff8a2b", 0.8)


def sweeper(b):
    """What the inn leaves behind: a coat full of dust, a lid for a head, and a broom."""
    sway = 0.04 * math.sin(b.clock * 2)
    b.poly("#5d5a6b", (-0.3, -0.24), (0.3, -0.24), (0.46, 0.5), (0.3, 0.78), (0.14, 0.6), (0.0, 0.8), (-0.16, 0.6), (-0.3, 0.78), (-0.46, 0.5))
    b.line("#5d5a6b", 0.15, (-0.28, -0.08), (-0.48, 0.2), (-0.36, 0.4))
    b.blob(sway, -0.36, 0.27, 0.25, "#1b1826")
    for side in (-1, 1): b.blob(sway + side * 0.1, -0.34, 0.05, 0.06, "#b9ffd2", 0, True)
    b.poly("#aab4c6", (sway - 0.42, -0.5), (sway + 0.42, -0.5), (sway + 0.3, -0.68), (sway - 0.3, -0.68))
    b.box("#8d97aa", sway - 0.09, -0.8, 0.18, 0.12)
    b.line("#5d5a6b", 0.15, (0.28, -0.08), (0.52, 0.06))
    b.line(WOOD, 0.06, (0.56, -0.7), (0.56, 0.44))
    b.poly("#d9b65f", (0.46, 0.42), (0.66, 0.42), (0.78, 0.8), (0.34, 0.8))
    for i in range(3):
        part = (b.clock * 0.4 + i / 3) % 1
        b.blob(-0.5 + 0.5 * i, 0.7 - 0.5 * part, 0.06, 0.05, QColor(180, 175, 190, round(130 * (1 - part))), 0, True)


# --- What stands in the scenes of quest_tale.py, and who talks in them ---

def keeper(b):
    """Readme, the innkeeper: a text file with an apron."""
    b.painter.translate(0, 0.02 * math.sin(b.clock * 3))
    b.poly("#fdfaf0", (-0.4, -0.86), (0.2, -0.86), (0.42, -0.62), (0.42, 0.7), (-0.4, 0.7))
    b.poly("#d8d2bd", (0.2, -0.86), (0.42, -0.62), (0.2, -0.62), line=0.04)
    b.painter.setPen(art.pen(0.03, "#b8b19a"))
    for i, wide in enumerate((0.5, 0.62, 0.4)): b.painter.drawLine(QPointF(-0.3, -0.7 + 0.09 * i), QPointF(-0.3 + wide * (0.8 if i < 2 else 1), -0.7 + 0.09 * i))
    b.eyes(0, -0.3, 0.14, 0.1, "#ffffff", False)
    talk = 0.04 + 0.05 * abs(math.sin(b.clock * 7)) # It never stops
    b.blob(0, -0.06, 0.13, talk, "#7a2430", 0.035, True)
    b.poly("#5b8def", (-0.4, 0.16), (0.42, 0.16), (0.42, 0.7), (-0.4, 0.7))
    b.box("#7da5f5", -0.16, 0.32, 0.34, 0.22)
    for side in (-1, 1): b.line("#fdfaf0", 0.09, (side * 0.42, 0.1), (side * 0.66, 0.26 + 0.06 * math.sin(b.clock * 4 + side)))


def counter(b):
    b.box("#6f4526", -0.72, -0.3, 1.44, 1.0, 0.02)
    b.box("#a9713f", -0.72, -0.44, 1.44, 0.26, 0.04)


def cup(b):
    counter(b)
    b.box("#e8edf5", -0.16, -0.62, 0.28, 0.26, 0.05, 0.04)
    b.painter.setPen(art.pen(0.03, QColor(255, 255, 255, 120)))
    for x in (-0.08, 0.04): b.painter.drawPolyline(art.shape(*((x + 0.03 * math.sin(b.clock * 3 + i), -0.68 - 0.08 * i) for i in range(4))))


def table(b):
    shadow(b, 0.6)
    b.box("#6f4526", -0.08, 0.2, 0.16, 0.5)
    b.blob(0, 0.06, 0.62, 0.36, "#a9713f")
    b.box("#efe6cf", -0.04, -0.2, 0.08, 0.2, 0.01, 0.03)
    art.glow(b.painter, 0, -0.26, 0.2 + 0.02 * math.sin(b.clock * 9), "#ffc36b", 0.9)


def barrel(b):
    shadow(b, 0.5)
    b.box("#8d5f36", -0.4, -0.5, 0.8, 1.24, 0.2)
    for y in (-0.24, 0.36): b.box("#4d5263", -0.42, y, 0.84, 0.1, 0.03, 0.03)


def cart(b):
    """On its side, with the letters all over the road."""
    for x, y, turn in ((-0.86, 0.5, 20), (-0.5, 0.86, -30), (0.72, 0.8, 12), (0.95, 0.3, -15), (-0.98, -0.1, 40), (0.2, 0.98, 5), (0.6, -0.7, 25)):
        b.painter.save()
        b.painter.translate(x, y)
        b.painter.rotate(turn)
        b.box("#fdfaf0", -0.15, -0.1, 0.3, 0.2, 0.01, 0.03)
        b.painter.setPen(art.pen(0.025, "#a9a08a"))
        b.painter.drawPolyline(art.shape((-0.15, -0.1), (0, 0.02), (0.15, -0.1)))
        b.painter.restore()
    b.painter.save()
    b.painter.rotate(-24)
    b.poly("#8d5f36", (-0.6, -0.36), (0.6, -0.36), (0.5, 0.32), (-0.5, 0.32))
    for y in (-0.14, 0.08): b.line("#6f4526", 0.03, (-0.54, y), (0.54, y))
    b.painter.restore()
    for x, y, speed in ((-0.44, 0.44, 0), (0.46, -0.44, 0.8)): # One wheel still turns
        b.painter.setPen(art.pen(0.09, "#4a3320"))
        b.painter.setBrush(Qt.BrushStyle.NoBrush)
        b.painter.drawEllipse(QPointF(x, y), 0.26, 0.26)
        b.painter.setPen(art.pen(0.04, "#4a3320"))
        for i in range(3):
            turn = i * math.pi / 3 + b.clock * speed
            b.painter.drawLine(QPointF(x - 0.24 * math.cos(turn), y - 0.24 * math.sin(turn)), QPointF(x + 0.24 * math.cos(turn), y + 0.24 * math.sin(turn)))


def tag(b):
    """Without its number: that is in the text."""
    b.box("#aab4c6", -0.5, -0.34, 1.0, 0.72, 0.16)
    b.blob(-0.34, 0.02, 0.08, 0.08, "#2b2a3a", 0.03, True)
    b.line("#8d97aa", 0.04, (-0.34, 0.02), (-0.7, -0.4), (-0.4, -0.8))
    b.painter.setPen(art.pen(0.03, "#7d8698"))
    for x, y in ((0.0, -0.1), (0.2, 0.14), (0.32, -0.14)): b.painter.drawLine(QPointF(x, y), QPointF(x + 0.12, y - 0.08))


def temp(b):
    """Temp (1): a small, crumpled file that sits on the floor."""
    b.poly("#efe9d8", (-0.44, -0.4), (-0.1, -0.52), (0.18, -0.42), (0.4, -0.2), (0.46, 0.5), (0.1, 0.62), (-0.4, 0.54), (-0.5, 0.1))
    b.poly("#cfc7ae", (0.18, -0.42), (0.4, -0.2), (0.14, -0.16), line=0.04)
    b.painter.setPen(art.pen(0.025, "#b8b19a"))
    for line in (((-0.4, 0.2), (-0.1, 0.32), (0.3, 0.24)), ((-0.3, 0.46), (0.1, 0.36), (0.36, 0.44))): b.painter.drawPolyline(art.shape(*line))
    b.eyes(-0.04, -0.1, 0.13, 0.09, "#ffffff", False)
    b.line("#2b2a3a", 0.035, (-0.12, 0.14), (-0.03, 0.1), (0.06, 0.14))
    b.line("#efe9d8", 0.1, (-0.36, 0.5), (-0.6, 0.3), (-0.66, 0.66))
    b.line("#efe9d8", 0.1, (0.3, 0.52), (0.62, 0.62))


def villager(b):
    """The old calculator on the bench."""
    b.box("#8d5f36", -0.86, 0.46, 1.72, 0.16, 0.03)
    for x in (-0.7, 0.58): b.box("#6f4526", x, 0.6, 0.12, 0.26, 0, 0.04)
    b.box("#c9b48a", -0.42, -0.72, 0.84, 1.2, 0.12)
    b.box("#b9d6a8", -0.32, -0.62, 0.64, 0.38, 0.04)
    b.eyes(0, -0.42, 0.13, 0.08, "#2b3a2a", False)
    for y in range(3):
        for x in range(3): b.box("#8d7a55" if (x, y) != (2, 2) else "#c0504d", -0.3 + 0.22 * x, -0.12 + 0.19 * y, 0.16, 0.12, 0.03, 0.02)
    b.line("#c9b48a", 0.1, (0.42, 0.0), (0.7, -0.2 + 0.1 * math.sin(b.clock * 5)))


def door(b):
    """A frame with four marks, and a new one."""
    b.box("#3a2a20", -0.5, -0.86, 1.0, 1.72, 0, 0.04)
    for x in (-0.68, 0.44): b.box("#a9713f", x, -0.9, 0.24, 1.8, 0.02)
    b.box("#a9713f", -0.72, -0.98, 1.44, 0.2, 0.02)
    for i in range(4): b.line("#4a3320", 0.035, (0.46, 0.06 + 0.05 * i), (0.66, 0.06 + 0.05 * i))
    b.line("#f3ddb0", 0.05, (0.44, -0.04), (0.68, -0.04))


def lamp(b):
    """Of the one before. It never blinks."""
    b.box("#7a3b4a", -0.7, 0.4, 1.4, 0.36, 0.16)
    art.glow(b.painter, 0, 0, 0.98, "#fff1c4", 1.0)
    b.blob(0, 0, 0.48, 0.48, "#5a6273")
    b.blob(0, 0, 0.36, 0.36, "#fff8df", 0.03)
    b.blob(-0.1, -0.12, 0.09, 0.07, "#ffffff", 0, True)


def collector(b):
    """The Garbage Collector, when nobody fights it: an old bin on the floor, with its broom."""
    shadow(b, 0.7)
    b.line(WOOD, 0.07, (0.86, -0.8), (0.66, 0.5))
    b.poly("#d9b65f", (0.52, 0.46), (0.8, 0.5), (0.86, 0.86), (0.4, 0.82))
    b.poly("#4f7f74", (-0.6, -0.16), (0.44, -0.16), (0.34, 0.8), (-0.5, 0.8))
    for x in (-0.36, -0.08, 0.2): b.line("#3c6259", 0.03, (x, 0.4), (x * 0.86 - 0.01, 0.72))
    b.box("#64968a", -0.7, -0.34, 1.24, 0.2, 0.07)
    b.box("#64968a", -0.22, -0.44, 0.28, 0.12, 0.04)
    for side in (-1, 1): b.line("#2b2a3a", 0.05, (-0.08 + side * 0.32, 0.08), (-0.08 + side * 0.12, 0.12)) # Tired eyes
    b.line("#2b2a3a", 0.035, (-0.2, 0.3), (0.04, 0.3))
    b.painter.setPen(art.pen(0.05, "#ffd23f"))
    b.painter.setBrush(Qt.BrushStyle.NoBrush)
    b.painter.drawEllipse(QPointF(-0.72, 0.36), 0.15, 0.15)
    for x in (-0.8, -0.7, -0.62): b.line("#ffd23f", 0.045, (x, 0.5), (x - 0.02, 0.68))


def shelf(b, number="", is_empty=False):
    """A place in the last room, with a robot whose eyes are off, or without one."""
    b.box("#4a3b33", -0.72, -1.0, 1.44, 1.9, 0.04)
    b.box("#1f1a24", -0.6, -0.88, 1.2, 1.5, 0.02, 0.03)
    b.box("#7a3b4a", -0.48, 0.44, 0.96, 0.16, 0.06, 0.03)
    if not is_empty:
        b.box("#8f96a3", -0.26, -0.08, 0.52, 0.5, 0.12)
        for side in (-1, 1): b.line("#8f96a3", 0.09, (side * 0.3, 0.0), (side * 0.36, 0.34))
        b.box("#a3aab7", -0.36, -0.66, 0.72, 0.54, 0.2)
        b.box("#14161f", -0.28, -0.56, 0.56, 0.32, 0.12, 0.03)
        for side in (-1, 1): b.line("#3a4152", 0.045, (side * 0.13 - 0.06, -0.4), (side * 0.13 + 0.06, -0.4))
        b.blob(0, 0.14, 0.08, 0.08, "#14161f", 0.03)
    b.box("#efe6cf", -0.34, 0.64, 0.68, 0.24, 0.02, 0.03)
    if number: art.write(b.painter, number, 0.24, 0, 0.76, "#2b2a3a")


PROPS = {prop.__name__: prop for prop in (keeper, counter, cup, table, barrel, cart, tag, temp, villager, door, lamp, collector)}
PICTURES = {picture.__name__: picture for picture in (rat, kobold, goblin, archer, wolf, skeleton, zombie, spider, magmin, specter, armor, cube, mimic, ogre, minotaur, troll, dragon, sweeper)}


def draw(painter, beast, clock, hurt=0.0, side=1):
    """side: where the heroes are. Below 0 it looks to the left."""
    painter.save()
    if side < 0: painter.scale(-1, 1)
    brush = Brush(painter, clock, hurt)
    if beast != "specter": shadow(brush, 0.8 if beast in ("dragon", "cube", "mimic", "spider") else 0.6)
    PICTURES[beast](brush)
    painter.restore()
