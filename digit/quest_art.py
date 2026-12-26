"""Draws what is on the board of Desktop Quest: heroes, monsters, buildings, dungeon floors and effects.

Everything is drawn around 0, 0 and is about one unit wide each way, like the creatures in creatures.py,
which are the monsters here too.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QImageReader, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient

import creatures
import quest_beasts as beasts

INK = QColor(25, 18, 38)
GOLD = QColor("#ffd23f")
LAMP = "#ffe9a8" # The light of Digit's chest lamp, the same one that its plant gets
COLORS = {"knight": "#5b8def", "wizard": "#9d6bff", "ranger": "#4caf6d", "cleric": "#f2c14e", "rogue": "#e0565b", "robot": "#63ecff"}
LOOKS = {"slash": "#ffffff", "whirl": "#ffffff", "shield": "#8fc1ff", "heal": "#7dff9a", "fire": "#ff8a2b", "frost": "#9be8ff", "lightning": "#ffe95c", "arrow": "#e8d9b0", "arrows": "#e8d9b0",
         "light": "#fff4b8", "smoke": "#b9b9c9", "cannon": "#63ecff", "spark": "#c79bff", "spit": "#ff6fae", "bite": "#ffffff", "web": "#e8ecf5", "thorns": "#7fb35a", "acid": "#8dff5a", "summon": "#ff4d8d", "burst": "#ff4d5e"}


def tint(color, alpha=1.0):
    color = QColor(color)
    color.setAlphaF(max(0.0, min(1.0, alpha)))
    return color


def pen(width=0.06, color=INK): return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def shape(*points): return QPolygonF([QPointF(x, y) for x, y in points])


def shade(color, top=-1.0, bottom=1.0):
    paint = QLinearGradient(QPointF(0, top), QPointF(0, bottom))
    paint.setColorAt(0, QColor(color).lighter(130))
    paint.setColorAt(1, QColor(color).darker(140))
    return paint


def glow(painter, x, y, size, color, strength=1.0):
    light = QRadialGradient(QPointF(x, y), size)
    for at, alpha in ((0, 0.85), (0.4, 0.4), (1, 0)): light.setColorAt(at, tint(color, alpha * strength))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(light)
    painter.drawEllipse(QPointF(x, y), size, size)


# --- Heroes: little figures on a base, as on a real table ---

def draw_base(painter, color, is_on=False):
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 90))
    painter.drawEllipse(QPointF(0.05, 0.86), 0.66, 0.2)
    painter.setPen(pen(0.05))
    painter.setBrush(shade(color, 0.6, 1.0))
    painter.drawEllipse(QPointF(0, 0.8), 0.6, 0.18)
    if is_on:
        painter.setPen(pen(0.05, GOLD))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(0, 0.8), 0.7, 0.23)


def draw_hero(painter, kind, clock=0.0, colors=None, is_on=False, species=""):
    """kind: a class in quest_rules.KINDS, or "familiar" for Digit without the robot's body."""
    color = QColor((colors or {}).get("energy", COLORS.get(kind, "#7fd0a8")))
    draw_base(painter, color, is_on)
    painter.save()
    painter.translate(0, 0.02 * math.sin(clock * 2.6))
    if kind == "robot": draw_robot(painter, colors or {}, color, clock)
    elif kind == "familiar": draw_familiar(painter, color, clock)
    else:
        size = SIZES.get(species, 1.0) # Everyone stands on the same base
        painter.translate(0, 0.78 * (1 - size))
        painter.scale(size + (0.12 if species == "dwarf" else 0), size)
        draw_human(painter, kind, color, species, clock)
    painter.restore()


def draw_robot(painter, colors, energy, clock):
    light, dark = QColor(colors.get("light", "#e2e4e9")), QColor(colors.get("dark", "#32353b"))
    painter.setPen(pen())
    painter.setBrush(shade(dark))
    for side in (-1, 1): painter.drawRoundedRect(QRectF(side * 0.2 - 0.12, 0.42, 0.24, 0.36), 0.08, 0.08)
    painter.setBrush(shade(dark))
    painter.drawRoundedRect(QRectF(-0.62, 0.02, 0.2, 0.4), 0.08, 0.08)
    painter.drawRoundedRect(QRectF(0.42, 0.06, 0.42, 0.2), 0.08, 0.08) # The cannon
    painter.setBrush(energy)
    painter.drawEllipse(QPointF(0.84, 0.16), 0.06, 0.09)
    painter.setBrush(shade(light))
    painter.drawRoundedRect(QRectF(-0.4, -0.06, 0.8, 0.56), 0.18, 0.18)
    painter.drawRoundedRect(QRectF(-0.52, -0.88, 1.04, 0.82), 0.3, 0.3)
    painter.setBrush(QColor("#10131a"))
    painter.drawRoundedRect(QRectF(-0.4, -0.72, 0.8, 0.5), 0.18, 0.18)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(energy)
    tall = 0.02 if clock % 4.3 < 0.12 else 0.12
    for side in (-1, 1): painter.drawEllipse(QPointF(side * 0.17, -0.47), 0.08, tall)
    painter.drawEllipse(QPointF(0, 0.2), 0.09, 0.09)


def draw_familiar(painter, color, clock):
    painter.setPen(pen())
    painter.setBrush(shade(color))
    for side in (-1, 1): painter.drawPolygon(shape((side * 0.16, -0.62), (side * 0.52, -1.0), (side * 0.52, -0.4)))
    painter.drawEllipse(QPointF(0, 0.4), 0.42, 0.36)
    painter.drawEllipse(QPointF(0, -0.28), 0.58, 0.48)
    painter.setBrush(QColor("#ffffff"))
    for side in (-1, 1): painter.drawEllipse(QPointF(side * 0.22, -0.32), 0.13, 0.15)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(INK)
    for side in (-1, 1): painter.drawEllipse(QPointF(side * 0.22 + 0.03 * math.sin(clock), -0.3), 0.06, 0.08)


SIZES = {"dwarf": 0.84, "gnome": 0.76, "halfling": 0.8, "goliath": 1.12, "orc": 1.05, "dragonborn": 1.05}
SKINS = {"elf": "#f3dcc0", "dwarf": "#e2ab84", "gnome": "#ecc7a0", "halfling": "#e6b98d", "orc": "#86a95f", "goliath": "#a7b0ba", "dragonborn": "#c8553a", "tiefling": "#d86a6a"}


def draw_ears(painter, species, skin):
    """What shows behind the head: ears, and the horns of a dragonborn."""
    painter.setBrush(shade(skin))
    painter.setPen(pen())
    for side in (-1, 1):
        if species == "elf": painter.drawPolygon(shape((side * 0.24, -0.5), (side * 0.74, -0.72), (side * 0.3, -0.24)))
        elif species == "orc": painter.drawPolygon(shape((side * 0.24, -0.46), (side * 0.6, -0.5), (side * 0.3, -0.24)))
        elif species == "gnome": painter.drawEllipse(QPointF(side * 0.44, -0.4), 0.18, 0.22)
        elif species == "halfling": painter.drawEllipse(QPointF(side * 0.36, -0.36), 0.11, 0.13)
        elif species == "dragonborn":
            painter.setBrush(QColor("#f0e2c0"))
            painter.drawPolygon(shape((side * 0.16, -0.6), (side * 0.5, -1.04), (side * 0.34, -0.46)))
        elif species == "tiefling": painter.drawPolygon(shape((side * 0.24, -0.46), (side * 0.56, -0.58), (side * 0.3, -0.26)))


def draw_face(painter, species, skin, kind):
    """What is in front of the face and the hat."""
    painter.setPen(pen(0.045))
    if species == "dwarf" and kind != "wizard" and kind != "rogue":
        painter.setBrush(shade("#b5562a", -0.3, 0.3))
        painter.drawPolygon(shape((-0.32, -0.3), (-0.12, -0.2), (0.12, -0.2), (0.32, -0.3), (0.26, 0.06), (0.0, 0.34), (-0.26, 0.06)))
    elif species == "gnome":
        painter.setBrush(QColor("#e89a86"))
        painter.drawEllipse(QPointF(0, -0.26), 0.1, 0.09)
    elif species == "orc":
        painter.setBrush(QColor("#fff8e0"))
        for side in (-1, 1): painter.drawPolygon(shape((side * 0.09, -0.16), (side * 0.18, -0.16), (side * 0.15, -0.32)))
    elif species == "goliath":
        painter.setPen(pen(0.05, "#4b6a8a"))
        for side in (-1, 1): painter.drawPolyline(shape((side * 0.24, -0.48), (side * 0.2, -0.3), (side * 0.27, -0.2)))
    elif species == "dragonborn":
        painter.setBrush(shade(skin.lighter(112), -0.4, 0.0))
        painter.drawRoundedRect(QRectF(-0.17, -0.3, 0.34, 0.24), 0.1, 0.1)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(INK)
        for side in (-1, 1): painter.drawEllipse(QPointF(side * 0.07, -0.23), 0.025, 0.02)
    elif species == "tiefling":
        painter.setBrush(shade("#4a2a3a", -1.0, -0.5))
        for side in (-1, 1): painter.drawPath(horn(side))
    elif species == "halfling" and kind not in ("knight", "rogue", "ranger", "wizard"):
        painter.setBrush(shade("#8a5a33", -0.8, -0.4))
        for x, y in ((-0.26, -0.58), (-0.1, -0.68), (0.1, -0.68), (0.26, -0.58)): painter.drawEllipse(QPointF(x, y), 0.13, 0.11)


def horn(side):
    path = QPainterPath(QPointF(side * 0.1, -0.64))
    path.cubicTo(QPointF(side * 0.2, -1.0), QPointF(side * 0.55, -1.0), QPointF(side * 0.52, -0.72))
    path.cubicTo(QPointF(side * 0.46, -0.86), QPointF(side * 0.34, -0.82), QPointF(side * 0.28, -0.56))
    path.closeSubpath()
    return path


def draw_human(painter, kind, color, species="", clock=0.0):
    skin, steel, wood = QColor(SKINS.get(species, "#f0c9a0")), QColor("#cfd6e2"), QColor("#8a5a33")
    # What is behind the body
    painter.setPen(pen())
    if kind == "ranger":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(pen(0.1, wood))
        painter.drawArc(QRectF(0.3, -0.7, 0.55, 1.3), -80 * 16, 160 * 16)
        painter.setPen(pen(0.03, "#ffffff"))
        painter.drawLine(QPointF(0.62, -0.68), QPointF(0.62, 0.58))
    elif kind == "wizard":
        painter.setPen(pen(0.1, wood))
        painter.drawLine(QPointF(0.62, 0.7), QPointF(0.62, -0.62))
        glow(painter, 0.62, -0.72, 0.36, "#c79bff", 0.8)
        painter.setPen(pen(0.04))
        painter.setBrush(QColor("#d9b8ff"))
        painter.drawEllipse(QPointF(0.62, -0.72), 0.13, 0.13)
    painter.setPen(pen())
    painter.setBrush(shade(color))
    body = QPainterPath(QPointF(-0.3, -0.12))
    body.cubicTo(QPointF(-0.55, 0.3), QPointF(-0.52, 0.6), QPointF(-0.46, 0.76))
    body.lineTo(0.46, 0.76)
    body.cubicTo(QPointF(0.52, 0.6), QPointF(0.55, 0.3), QPointF(0.3, -0.12))
    body.closeSubpath()
    painter.drawPath(body)
    if species == "tiefling": # Its tail
        painter.setPen(pen(0.07, skin.darker(130)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        tail = QPainterPath(QPointF(-0.3, 0.6))
        tail.cubicTo(QPointF(-0.75, 0.75), QPointF(-0.8, 0.35), QPointF(-0.62 + 0.05 * math.sin(clock * 2), 0.1))
        painter.drawPath(tail)
    draw_ears(painter, species, skin)
    painter.setPen(pen())
    painter.setBrush(shade(skin))
    painter.drawEllipse(QPointF(0, -0.38), 0.34, 0.34)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(INK)
    for side in (-1, 1): painter.drawEllipse(QPointF(side * 0.13, -0.36), 0.045, 0.06)
    painter.setPen(pen())
    if kind == "knight":
        painter.setBrush(shade(steel))
        painter.drawChord(QRectF(-0.4, -0.84, 0.8, 0.84), 0, 180 * 16)
        painter.drawRect(QRectF(-0.05, -0.46, 0.1, 0.26))
        painter.setBrush(QColor("#e0565b"))
        painter.drawPolygon(shape((-0.06, -0.8), (0.1, -1.06), (0.42, -0.98), (0.12, -0.78)))
        painter.setBrush(shade(steel))
        painter.drawPolygon(shape((0.5, 0.2), (0.56, -0.72), (0.63, -0.86), (0.7, -0.72), (0.66, 0.2))) # Sword
        painter.setPen(pen(0.1, wood))
        painter.drawLine(QPointF(0.42, 0.2), QPointF(0.76, 0.2))
        painter.setPen(pen())
        painter.setBrush(shade("#5b8def"))
        painter.drawPolygon(shape((-0.82, -0.02), (-0.28, -0.02), (-0.3, 0.38), (-0.55, 0.62), (-0.8, 0.38)))
        painter.setBrush(GOLD)
        painter.drawEllipse(QPointF(-0.55, 0.22), 0.1, 0.1)
    elif kind == "wizard":
        painter.setBrush(QColor("#ffffff"))
        painter.drawPolygon(shape((-0.24, -0.24), (0.24, -0.24), (0.0, 0.26))) # Beard
        painter.setBrush(shade(color))
        painter.drawPolygon(shape((-0.36, -0.56), (0.1, -1.24), (0.36, -0.56)))
        painter.drawEllipse(QPointF(0, -0.56), 0.52, 0.11)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(GOLD)
        painter.drawEllipse(QPointF(0.02, -0.82), 0.07, 0.07)
    elif kind == "ranger":
        painter.setBrush(shade(color.darker(115)))
        hood = QPainterPath(QPointF(-0.42, -0.1))
        hood.cubicTo(QPointF(-0.56, -0.9), QPointF(0.56, -0.98), QPointF(0.42, -0.1))
        hood.lineTo(0.26, -0.2)
        hood.cubicTo(QPointF(0.32, -0.66), QPointF(-0.32, -0.66), QPointF(-0.26, -0.2))
        hood.closeSubpath()
        painter.drawPath(hood)
    elif kind == "cleric":
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(pen(0.08, GOLD))
        painter.drawEllipse(QPointF(0, -0.86), 0.3, 0.09)
        painter.setPen(pen())
        painter.setBrush(QColor("#ffffff"))
        painter.drawPolygon(shape(*[(x, y + 0.32) for x, y in ((-0.07, -0.22), (0.07, -0.22), (0.07, -0.07), (0.22, -0.07), (0.22, 0.07), (0.07, 0.07), (0.07, 0.24), (-0.07, 0.24), (-0.07, 0.07), (-0.22, 0.07), (-0.22, -0.07), (-0.07, -0.07))]))
        painter.setPen(pen(0.09, wood))
        painter.drawLine(QPointF(0.62, 0.5), QPointF(0.62, -0.2))
        painter.setPen(pen())
        painter.setBrush(shade(steel))
        painter.drawEllipse(QPointF(0.62, -0.32), 0.17, 0.17)
    elif kind == "rogue":
        painter.setBrush(shade("#3a3346"))
        painter.drawChord(QRectF(-0.4, -0.8, 0.8, 0.8), 0, 180 * 16)
        painter.drawRect(QRectF(-0.33, -0.28, 0.66, 0.16)) # A mask
        painter.setBrush(shade(steel))
        for side in (-1, 1): painter.drawPolygon(shape((side * 0.5, 0.3), (side * 0.62, -0.22), (side * 0.72, 0.28)))
    elif not kind: # Without a class yet
        painter.setPen(pen(0.05))
        painter.setBrush(shade({"elf": "#e8d27a", "orc": "#2b2b33", "human": "#7a4a2a", "dwarf": "#b5562a", "gnome": "#f2f2f2"}.get(species, "#00000000"), -0.8, -0.4))
        if species in ("elf", "human", "orc", "dwarf", "gnome"): painter.drawChord(QRectF(-0.36, -0.76, 0.72, 0.62), 10 * 16, 160 * 16)
    draw_face(painter, species, skin, kind)


# --- Monsters ---

class Watched:
    """What the creatures want to know about the battle: where to look."""

    def __init__(self): self.x, self.y = -1.0, 0.0

    def middle(self): return self.x

    def heart(self): return self.y


def draw_collector(painter, clock, hurt):
    """The last boss: a bin that eats everything."""
    base = QColor("#ffffff") if hurt > 0.6 else QColor("#4f7f74")
    lid = 0.14 + 0.1 * abs(math.sin(clock * 1.8))
    painter.setPen(pen(0.05))
    for i in range(3): # Paper that flies around it
        angle = clock * 1.1 + i * 2.1
        painter.save()
        painter.translate(math.cos(angle) * 0.98, -0.3 + math.sin(angle) * 0.35)
        painter.rotate(clock * 80 + i * 40)
        painter.setBrush(QColor("#fff4d6"))
        painter.drawRect(QRectF(-0.09, -0.12, 0.18, 0.24))
        painter.restore()
    painter.setBrush(shade(base))
    painter.drawPolygon(shape((-0.72, -0.3), (0.72, -0.3), (0.56, 0.86), (-0.56, 0.86)))
    painter.setPen(pen(0.05, base.darker(170)))
    for x in (-0.3, 0.0, 0.3): painter.drawLine(QPointF(x * 1.2, 0.42), QPointF(x, 0.76))
    painter.setPen(pen(0.05))
    painter.setBrush(QColor("#2a0d1e")) # The mouth is between lid and bin
    painter.drawPolygon(shape((-0.74, -0.3), (0.74, -0.3), (0.74, -0.3 - lid * 1.6), (-0.74, -0.3 - lid * 1.6)))
    painter.setBrush(QColor("#ffffff"))
    for i in range(6):
        x = -0.66 + i * 0.24
        painter.drawPolygon(shape((x, -0.32), (x + 0.2, -0.32), (x + 0.1, -0.52)))
    painter.save()
    painter.translate(0, -0.3 - lid * 1.6)
    painter.rotate(4 * math.sin(clock * 1.8))
    painter.setBrush(shade(base.lighter(115)))
    painter.drawRoundedRect(QRectF(-0.84, -0.22, 1.68, 0.24), 0.08, 0.08)
    painter.drawRoundedRect(QRectF(-0.2, -0.34, 0.4, 0.14), 0.05, 0.05)
    painter.restore()
    for side in (-1, 1):
        painter.setBrush(QColor("#ffe95c"))
        painter.drawEllipse(QPointF(side * 0.28, 0.04), 0.19, 0.2)
        painter.setBrush(INK)
        painter.drawEllipse(QPointF(side * 0.28 + 0.05 * math.sin(clock * 1.3), 0.06), 0.07, 0.11)
        painter.drawLine(QPointF(side * 0.5, -0.24), QPointF(side * 0.1, -0.1))


class Monsters:
    """Borrows the pictures of creatures.py, without their windows: only picture() is called."""

    def __init__(self): self.battle, self.known = Watched(), {}

    def draw(self, painter, foe, clock, hurt=0.0):
        look = foe.rules.look
        if look.startswith("picture "): return draw_picture(painter, look[8:], clock, self.battle.x)
        if look.startswith("figure "): return draw_somebody(painter, look[7:], clock)
        if look in beasts.PICTURES: return beasts.draw(painter, look, clock, hurt, self.battle.x)
        if look == "Collector": return draw_collector(painter, clock, hurt)
        if foe.id not in self.known:
            kind = getattr(creatures, look)
            creature = kind.__new__(kind) # A real one would be a window
            luck = random.Random(foe.id + foe.name)
            creature.battle, creature.color = self.battle, QColor(luck.choice(kind.colors))
            creature.x_at = creature.y_at = 0.0
            creature.gone = creature.dash = 0
            creature.next_throw, creature.most = 1e9, 1
            creature.bar = lambda *_: None # The board shows its health
            self.known[foe.id] = creature
        creature = self.known[foe.id]
        creature.clock, creature.hurt, creature.health = clock, hurt, max(1, min(4, math.ceil(4 * foe.health / foe.most_health))) if look == "Worm" else 9
        if look == "Worm": painter.scale(0.62, 0.62), painter.translate(0.9 if self.battle.x > 0 else -0.9, 0)
        creature.picture(painter)


# --- Pictures from the files of a campaign ---

files = {} # {path: QPixmap, or None if it can't be read}


def draw_picture(painter, path, clock=0.0, side=1):
    """A picture of a campaign, as big as a figure. side: below 0 it looks to the left. quest_campaign.py has made sure that it's in the campaign's folder."""
    if path not in files:
        if len(files) > 200: files.clear()
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        size, picture = reader.size(), None
        if size.isValid() and max(size.width(), size.height()) <= 4096:
            if max(size.width(), size.height()) > 256: reader.setScaledSize(size.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio))
            picture = reader.read()
        files[path] = QPixmap.fromImage(picture) if picture is not None and not picture.isNull() else None
    picture = files[path]
    if picture is None: return write(painter, "?", 1.2, 0, 0, "#c9ced8")
    most = max(picture.width(), picture.height())
    wide, tall = 1.9 * picture.width() / most, 1.9 * picture.height() / most
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if side < 0: painter.scale(-1, 1)
    painter.drawPixmap(QRectF(-wide / 2, 0.92 - tall + 0.02 * math.sin(clock * 2.4), wide, tall), picture, QRectF(picture.rect()))
    painter.restore()


def draw_somebody(painter, name, clock=0.0):
    """One of the game's own figures by its name: a prop such as "keeper", or a class and a species."""
    if name in beasts.PROPS: return beasts.PROPS[name](beasts.Brush(painter, clock, 0))
    kind, _, species = name.partition(" ")
    draw_hero(painter, kind, clock, species=species)


# --- Buildings ---

def draw_place(painter, kind, clock, is_used=False, is_cleared=False, is_open=False, theme=""):
    stone, wood, roof = QColor("#8b90a3"), QColor("#9a6a3c"), QColor("#c0504d")
    if is_used: stone, wood, roof = (QColor.fromHsv(c.hue(), c.saturation() // 3, c.value() * 2 // 3) for c in (stone, wood, roof))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(0, 0, 0, 80))
    painter.drawEllipse(QPointF(0.04, 0.8), 0.86, 0.18)
    painter.setPen(pen(0.05))
    if kind == "dungeon" and theme not in ("", "halls"): draw_gate(painter, theme, clock, is_cleared)
    elif kind == "dungeon":
        painter.setBrush(shade(stone))
        painter.drawPolygon(shape((-0.86, 0.82), (-0.78, -0.3), (-0.4, -0.78), (0.4, -0.78), (0.78, -0.3), (0.86, 0.82)))
        gate = QPainterPath(QPointF(-0.5, 0.82))
        gate.lineTo(-0.5, -0.02)
        gate.cubicTo(QPointF(-0.5, -0.66), QPointF(0.5, -0.66), QPointF(0.5, -0.02))
        gate.lineTo(0.5, 0.82)
        painter.setBrush(QColor("#0d0b16"))
        painter.drawPath(gate)
        for side in (-1, 1):
            painter.setPen(pen(0.07, wood))
            painter.drawLine(QPointF(side * 0.66, 0.2), QPointF(side * 0.66, -0.04))
            glow(painter, side * 0.66, -0.12, 0.22 + 0.03 * math.sin(clock * 9 + side), "#8dff9a" if is_cleared else "#ff9a3d")
    elif kind == "castle":
        painter.setBrush(shade(QColor("#a9afc4")))
        painter.drawRect(QRectF(-0.56, -0.2, 1.12, 1.02))
        for x in (-0.86, 0.46):
            painter.drawRect(QRectF(x, -0.5, 0.4, 1.32))
            for i in range(3): painter.drawRect(QRectF(x + i * 0.15, -0.62, 0.1, 0.14))
        painter.setBrush(shade(QColor("#5b8def")))
        painter.drawPolygon(shape((-0.36, -0.2), (0, -0.7), (0.36, -0.2)))
        painter.drawLine(QPointF(0, -0.7), QPointF(0, -0.98))
        wave = 0.05 * math.sin(clock * 4)
        painter.setBrush(GOLD)
        painter.drawPolygon(shape((0, -0.98), (0.34, -0.9 + wave), (0, -0.8)))
    elif kind == "lair":
        painter.setBrush(shade(QColor("#5d5168")))
        painter.drawPolygon(shape((-0.9, 0.82), (-0.7, -0.1), (-0.82, -0.72), (-0.4, -0.3), (0, -0.92), (0.4, -0.3), (0.82, -0.72), (0.7, -0.1), (0.9, 0.82)))
        painter.setBrush(QColor("#12060f"))
        painter.drawEllipse(QPointF(0, 0.34), 0.56, 0.48)
        glow(painter, 0, 0.34, 0.6 + 0.05 * math.sin(clock * 3), "#7dff9a" if is_open else "#ff4d5e", 0.8)
    elif kind in ("inn", "house", "trainer", "gambler"):
        color = {"inn": "#e0a458", "house": "#c0504d", "trainer": "#5f9e6e", "gambler": "#8e6bbf"}[kind]
        painter.setBrush(shade(QColor("#e9dcc0") if not is_used else QColor("#8d8778")))
        painter.drawRect(QRectF(-0.64, -0.1, 1.28, 0.92))
        painter.setBrush(shade(QColor(color) if not is_used else roof))
        painter.drawPolygon(shape((-0.84, -0.08), (-0.4, -0.78), (0.4, -0.78), (0.84, -0.08)))
        painter.drawRect(QRectF(0.34, -0.96, 0.18, 0.3))
        if not is_used:
            for i in range(3): # Smoke
                part = (clock * 0.3 + i / 3) % 1
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 255, 255, round(110 * (1 - part))))
                painter.drawEllipse(QPointF(0.43 + 0.08 * math.sin(part * 6), -1.0 - part * 0.35), 0.05 + 0.07 * part, 0.05 + 0.07 * part)
    elif kind == "shop":
        painter.setBrush(shade(wood))
        painter.drawRect(QRectF(-0.72, -0.14, 1.44, 0.96))
        for i in range(6):
            painter.setBrush(QColor("#e0565b") if i % 2 else QColor("#ffffff"))
            painter.drawPolygon(shape((-0.6 + i * 0.2, -0.66), (-0.4 + i * 0.2, -0.66), (-0.56 + i * 0.28, -0.06), (-0.84 + i * 0.28, -0.06)))
    elif kind == "chest":
        painter.setBrush(shade(wood))
        painter.drawRoundedRect(QRectF(-0.7, 0.06, 1.4, 0.74), 0.06, 0.06)
        painter.drawChord(QRectF(-0.7, -0.44, 1.4, 1.0), 0, 180 * 16)
        painter.setBrush(GOLD if not is_used else stone)
        for x in (-0.6, 0.46): painter.drawRect(QRectF(x, -0.12, 0.14, 0.92))
        painter.drawRoundedRect(QRectF(-0.12, 0.0, 0.24, 0.26), 0.05, 0.05)
    elif kind == "shrine":
        painter.setBrush(shade(QColor("#d6dbe8") if not is_used else stone))
        painter.drawPolygon(shape((-0.84, -0.44), (0, -0.92), (0.84, -0.44)))
        for x in (-0.7, 0.48): painter.drawRect(QRectF(x, -0.44, 0.22, 1.1))
        painter.drawRect(QRectF(-0.84, 0.64, 1.68, 0.18))
        if not is_used: glow(painter, 0, 0.14, 0.52 + 0.05 * math.sin(clock * 2), "#9be8ff", 0.8)
    elif kind == "scroll":
        painter.setBrush(shade(QColor("#f3e3b5") if not is_used else QColor("#a39a80")))
        painter.drawRect(QRectF(-0.56, -0.6, 1.12, 1.24))
        for y in (-0.72, 0.6): painter.drawRoundedRect(QRectF(-0.7, y, 1.4, 0.22), 0.11, 0.11)
    elif kind == "stage":
        for i in range(6):
            painter.setBrush(QColor("#8e6bbf") if i % 2 else QColor("#ffd23f"))
            painter.drawPolygon(shape((0, -0.92), (-0.84 + i * 0.28, 0.8), (-0.56 + i * 0.28, 0.8)))
        if not is_used:
            for i in range(2):
                part = (clock * 0.4 + i / 2) % 1
                write(painter, "♪", 0.44, -0.8 + 1.4 * i + 0.1 * math.sin(clock * 3), -0.2 - 0.8 * part, tint("#ffffff", 1 - part))


def draw_gate(painter, theme, clock, is_cleared):
    """The ways into dungeons that aren't a plain stone gate. Each looks like what is behind it, see THEMES in quest_land.py."""
    black, fire = QColor("#0b0912"), "#8dff9a" if is_cleared else "#ff9a3d"
    def mouth(x, y, wide, tall):
        hole = QPainterPath(QPointF(x - wide, y))
        hole.cubicTo(QPointF(x - wide * 1.05, y - tall * 1.35), QPointF(x + wide * 1.05, y - tall * 1.35), QPointF(x + wide, y))
        hole.closeSubpath()
        painter.setBrush(black)
        painter.drawPath(hole)
    if theme == "cave":
        painter.setBrush(shade(QColor("#8d7a6b")))
        painter.drawPolygon(shape((-0.95, 0.82), (-0.86, 0.2), (-0.6, -0.1), (-0.52, -0.5), (-0.12, -0.78), (0.3, -0.62), (0.5, -0.2), (0.82, 0.08), (0.95, 0.82)))
        mouth(0, 0.82, 0.5, 0.86)
        painter.setBrush(QColor("#a8927f"))
        for x, y in ((-0.3, 0.02), (0.02, -0.08), (0.28, 0.06)): painter.drawPolygon(shape((x - 0.09, y - 0.02), (x + 0.09, y - 0.02), (x, y + 0.24)))
        glow(painter, 0.68, 0.62, 0.3 + 0.03 * math.sin(clock * 2), "#8dff9a" if is_cleared else "#57d5ff")
    elif theme == "crypt":
        painter.setBrush(shade(QColor("#7f87a6")))
        painter.drawRect(QRectF(-0.74, -0.24, 1.48, 1.06))
        painter.drawPolygon(shape((-0.9, -0.22), (0, -0.8), (0.9, -0.22)))
        painter.setBrush(black)
        painter.drawRect(QRectF(-0.3, 0.06, 0.6, 0.76))
        painter.setBrush(shade(QColor("#a4acc9")))
        for x in (-0.66, 0.44): painter.drawRect(QRectF(x, -0.2, 0.22, 1.02))
        painter.setBrush(QColor("#e8e6da"))
        painter.drawEllipse(QPointF(0, -0.44), 0.14, 0.13)
        painter.setBrush(black)
        for x in (-0.055, 0.055): painter.drawEllipse(QPointF(x, -0.45), 0.03, 0.035)
        glow(painter, 0, 0.5, 0.36 + 0.03 * math.sin(clock * 2.4), "#8dff9a" if is_cleared else "#a07bff", 0.6)
    elif theme == "mine":
        painter.setBrush(shade(QColor("#8a6a48")))
        painter.drawPolygon(shape((-0.98, 0.82), (-0.74, 0.0), (-0.36, -0.56), (0.1, -0.74), (0.52, -0.5), (0.8, 0.06), (0.98, 0.82)))
        painter.setBrush(black)
        painter.drawRect(QRectF(-0.42, -0.06, 0.84, 0.88))
        painter.setBrush(shade(QColor("#b98648")))
        for x in (-0.56, 0.4): painter.drawRect(QRectF(x, -0.12, 0.16, 0.94))
        painter.drawRect(QRectF(-0.66, -0.26, 1.32, 0.18))
        painter.setPen(pen(0.05, "#9aa0ad"))
        for x in (-0.16, 0.16): painter.drawLine(QPointF(x * 0.7, 0.3), QPointF(x * 1.5, 0.86))
        glow(painter, 0.3, 0.06, 0.26 + 0.02 * math.sin(clock * 8), fire)
    elif theme == "temple":
        painter.setBrush(shade(QColor("#a5ab90")))
        for i in range(3): painter.drawRect(QRectF(-0.95 + 0.1 * i, 0.68 - 0.14 * i, 1.9 - 0.2 * i, 0.16))
        painter.drawRect(QRectF(-0.8, -0.62, 1.6, 0.24))
        painter.setBrush(black)
        painter.drawRect(QRectF(-0.62, -0.38, 1.24, 0.78))
        painter.setBrush(shade(QColor("#c2c7aa")))
        for x in (-0.72, -0.3, 0.12, 0.52): painter.drawRect(QRectF(x, -0.38, 0.2, 0.78))
        painter.setPen(pen(0.07, "#4f8a3c"))
        for x, tall in ((-0.66, 0.5), (-0.18, 0.26), (0.36, 0.62), (0.7, 0.34)): painter.drawLine(QPointF(x, -0.6), QPointF(x + 0.04, -0.6 + tall))
        glow(painter, 0, 0.1, 0.34, fire, 0.7)
    else: # ember
        painter.setBrush(shade(QColor("#5b4a50")))
        painter.drawPolygon(shape((-0.98, 0.82), (-0.6, 0.0), (-0.34, -0.66), (0.34, -0.66), (0.62, 0.02), (0.98, 0.82)))
        painter.setPen(pen(0.07, "#ff7a1f"))
        painter.drawPolyline(shape((-0.2, -0.62), (-0.3, -0.3), (-0.5, 0.0), (-0.6, 0.4)))
        painter.drawPolyline(shape((0.16, -0.62), (0.32, -0.24), (0.54, 0.2)))
        painter.setPen(pen(0.05))
        mouth(0, 0.82, 0.36, 0.62)
        glow(painter, 0, 0.74, 0.4, "#8dff9a" if is_cleared else "#ff5a1f", 0.8)
        glow(painter, 0, -0.68, 0.5 + 0.05 * math.sin(clock * 3), "#ff7a1f", 0.8)


def write(painter, words, size, x, y, color, bold=True):
    """Letters around a point, in these small units."""
    font = QFont("Segoe UI")
    font.setBold(bold)
    font.setPixelSize(40)
    painter.save()
    painter.translate(x, y)
    painter.scale(size / 40, size / 40)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRectF(-400, -40, 800, 80), Qt.AlignmentFlag.AlignCenter, words)
    painter.restore()


def draw_thing(painter, kind, clock):
    """What lies on a dungeon's floor."""
    painter.setPen(pen(0.06))
    if kind == "chest": draw_place(painter, "chest", clock)
    elif kind in ("potion", "battery"):
        glow(painter, 0, 0.1, 0.8, "#ff6f8e" if kind == "potion" else "#7dff9a", 0.5 + 0.15 * math.sin(clock * 3))
        painter.setPen(pen(0.06))
        if kind == "potion":
            painter.setBrush(QColor("#ff4d6d"))
            painter.drawEllipse(QPointF(0, 0.2), 0.36, 0.36)
            painter.setBrush(QColor("#e9f2ff"))
            painter.drawRect(QRectF(-0.12, -0.36, 0.24, 0.24))
        else:
            painter.setBrush(QColor("#4caf6d"))
            painter.drawRoundedRect(QRectF(-0.26, -0.26, 0.52, 0.8), 0.08, 0.08)
            painter.drawRect(QRectF(-0.1, -0.38, 0.2, 0.12))
            write(painter, "+", 0.5, 0, 0.14, "#ffffff")
    elif kind == "torch":
        glow(painter, 0.2, -0.3, 0.7, "#ff9a3d", 0.4 + 0.1 * math.sin(clock * 6))
        painter.setPen(pen(0.16, "#8a5a33"))
        painter.drawLine(QPointF(-0.3, 0.5), QPointF(0.14, -0.16))
        painter.setPen(pen(0.05))
        painter.setBrush(QColor("#ff9a3d"))
        painter.drawEllipse(QPointF(0.2, -0.3), 0.17, 0.2)
    elif kind == "trap":
        painter.setBrush(QColor(40, 36, 48, 200))
        painter.drawRect(QRectF(-0.6, -0.6, 1.2, 1.2))
        painter.setBrush(QColor("#c9ced8"))
        for x in (-0.3, 0.0, 0.3):
            for y in (-0.15, 0.2, 0.5): painter.drawPolygon(shape((x - 0.1, y), (x + 0.1, y), (x, y - 0.32)))
    elif "shelf" in kind: beasts.shelf(beasts.Brush(painter, clock, 0), kind.partition("shelf ")[2], kind.startswith("empty"))
    elif kind in beasts.PROPS: beasts.PROPS[kind](beasts.Brush(painter, clock, 0))
    elif kind == "gold":
        glow(painter, 0, 0.2, 0.8, "#ffd23f", 0.5)
        painter.setPen(pen(0.05))
        painter.setBrush(GOLD)
        for x, y in ((-0.26, 0.4), (0.24, 0.42), (0.0, 0.2)): painter.drawEllipse(QPointF(x, y), 0.26, 0.18)
    elif kind == "camp":
        glow(painter, 0, 0.1, 0.95 + 0.08 * math.sin(clock * 8), "#ff9a3d", 0.8)
        painter.setPen(pen(0.14, "#8a5a33"))
        painter.drawLine(QPointF(-0.4, 0.56), QPointF(0.4, 0.4))
        painter.drawLine(QPointF(0.4, 0.56), QPointF(-0.4, 0.4))
        painter.setPen(Qt.PenStyle.NoPen)
        for color, size in (("#ff8a2b", 1), ("#ffe95c", 0.55)):
            painter.setBrush(QColor(color))
            lean = 0.06 * math.sin(clock * 11)
            painter.drawPolygon(shape((-0.3 * size, 0.4), (-0.2 * size, 0.0), (lean, -0.56 * size), (0.22 * size, 0.0), (0.3 * size, 0.4)))
    elif kind in ("stairs", "exit"):
        for i in range(5):
            painter.setPen(pen(0.04))
            painter.setBrush(QColor("#c9d6ff").darker(100 + 60 * i) if kind == "exit" else QColor("#b99a6b").darker(100 + 70 * i))
            painter.drawRect(QRectF(-0.66 + 0.1 * i, 0.5 - 0.3 * i, 1.32 - 0.2 * i, 0.28) if kind == "exit" else QRectF(-0.66 + 0.1 * i, -0.76 + 0.3 * i, 1.32 - 0.2 * i, 0.28))
        write(painter, "↑" if kind == "exit" else "↓", 0.9, 0, 0, tint("#ffffff", 0.75 + 0.2 * math.sin(clock * 3)))


# --- Dice ---

def draw_die(painter, face, turn=0.0, color="#5b4bd6", size=1.0):
    """A twenty-sided die with a number on it."""
    painter.save()
    painter.scale(size, size)
    painter.save()
    painter.rotate(turn)
    corners = [(math.cos(math.radians(60 * i - 90)), math.sin(math.radians(60 * i - 90))) for i in range(6)]
    inner = [(0.58 * math.cos(math.radians(120 * i - 90)), 0.58 * math.sin(math.radians(120 * i - 90))) for i in range(3)]
    base = QColor(color)
    painter.setPen(pen(0.05, base.darker(190)))
    painter.setBrush(base.darker(125))
    painter.drawPolygon(shape(*corners))
    painter.setBrush(base.lighter(118))
    painter.drawPolygon(shape(*inner))
    for i in range(3):
        for corner in (2 * i - 1, 2 * i, 2 * i + 1): painter.drawLine(QPointF(*inner[i]), QPointF(*corners[corner % 6]))
    painter.restore()
    write(painter, str(face), 0.62 if face < 10 else 0.54, 0, 0.04, "#ffffff")
    painter.restore()
