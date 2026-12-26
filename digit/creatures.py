"""The creatures of the rare battle in battle.py, and what bursts and flickers around them.

They are cartoons and have to look like it: nothing here may pass for a virus warning, a window or a
broken screen. Each one is a small window that catches clicks on what shows of it.

To add one, write a class like the others, with the level it comes from and what it costs, and add it to
CREATURES or BOSSES. Lengths are in units of half its size, with 0, 0 in its middle.
"""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen, QPolygonF, QRadialGradient

import mischief

RED, HOT, PALE = QColor("#ff2d55"), QColor("#ff7a3d"), QColor("#ffe3ea")


# --- What there is to see. x_at and y_at are the middle of each window. ---

def faded(color, opacity):
    color = QColor(color)
    color.setAlphaF(max(0.0, min(1.0, opacity)))
    return color


class Thing(mischief.Layer):
    def __init__(self, x, y, wide, tall):
        super().__init__(on_top=True)
        self.x_at, self.y_at, self.age, self.over = x, y, 0.0, False
        self.setFixedSize(math.ceil(wide), math.ceil(tall))
        self.place()

    def place(self):
        self.move(round(self.x_at - self.width() / 2), round(self.y_at - self.height() / 2))

    def step(self, seconds):
        self.age += seconds
        self.live(seconds)
        self.place()
        self.update()

    def live(self, seconds):
        pass


class Rift(Thing):
    """A bad portal: a torn hole that flickers. Red, or a sick green when Digit's own portals are red."""

    def __init__(self, x, y, tall, is_green=False):
        super().__init__(x, y, tall * 0.95, tall * 1.25)
        self.tall, self.openness, self.opens, self.kick = tall, 0.0, True, 0.0
        self.edge = [random.uniform(0.78, 1.12) * (1 if i % 2 else 0.84) for i in range(22)]
        self.lean = random.uniform(-14, 14)
        self.colors = (QColor("#3dff5a"), QColor("#b6ff3d"), QColor("#f0ffe0")) if is_green else (RED, HOT, PALE)
        self.deep = (QColor(0, 12, 6, 250), QColor(0, 60, 20, 240)) if is_green else (QColor(12, 0, 8, 250), QColor(60, 0, 24, 240))

    def live(self, seconds):
        self.openness = max(0.0, min(1.0, self.openness + (seconds / 0.5 if self.opens else -seconds / 0.4)))
        self.kick = max(0.0, self.kick - seconds * 3)
        if not self.opens and self.openness == 0: self.over = True

    def tear(self, size):
        points, count = [], len(self.edge)
        for i, edge in enumerate(self.edge):
            angle = 2 * math.pi * i / count
            reach = edge * size * (1 + 0.05 * math.sin(self.age * 13 + i * 2.4))
            points.append(QPointF(math.cos(angle) * reach * self.tall * 0.27, math.sin(angle) * reach * self.tall * 0.5))
        return QPolygonF(points)

    def draw(self, painter):
        size = self.openness * (1 + 0.12 * self.kick) + 0.12 * math.sin(math.pi * self.openness)
        if size <= 0.02: return
        red, hot, pale = self.colors
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self.lean)
        painter.save()
        painter.scale(0.6, 1)
        glow = QRadialGradient(QPointF(0, 0), self.tall * 0.62)
        for at, strength in ((0.4, 0.5), (0.7, 0.28), (1, 0)): glow.setColorAt(at, faded(red, strength * self.openness))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(0, 0), self.tall * 0.62, self.tall * 0.62)
        painter.restore()
        # Now and then the picture slips sideways, in its own color and cyan
        slip = self.tall * 0.05 * random.choice([-1, 1]) if random.random() < 0.18 else 0
        hole = self.tear(size)
        if slip:
            painter.setPen(QPen(QColor(0, 240, 255, 150), 2))
            painter.drawPolygon(hole.translated(-slip, 0))
            hole.translate(slip, 0)
        inside = QRadialGradient(QPointF(0, 0), self.tall * 0.5)
        inside.setColorAt(0, self.deep[0])
        inside.setColorAt(0.6, self.deep[1])
        inside.setColorAt(1, faded(red, 0.85))
        painter.setBrush(inside)
        for color, width, opacity in ((red, 6, 0.4), (hot, 3, 0.9), (pale, 1.2, 1)):
            painter.setPen(QPen(faded(color, opacity), max(1, width * self.tall / 170), join=Qt.PenJoinStyle.MiterJoin))
            painter.drawPolygon(hole)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.addPolygon(hole)
        path.closeSubpath()
        painter.setClipPath(path)
        for i in range(6): # Loose lines that fall into it
            life = (self.age * 0.9 + i / 6) % 1
            painter.setPen(QPen(faded(hot, 0.6 * math.sin(math.pi * life)), 1.5))
            painter.drawPolygon(self.tear(size * (1 - life)))


class Pop(Thing):
    """Something bursts, with a word as in a comic."""
    SECONDS = 0.75

    def __init__(self, x, y, size, color, words=""):
        super().__init__(x, y, max(size * 3, 170 if words else 40), max(size * 3, 60))
        self.size_now, self.color, self.words = size, QColor(color), words
        self.bits = [(random.uniform(0, 6.28), random.uniform(0.5, 1.35), random.uniform(0.06, 0.17)) for _ in range(14)]
        self.lean = random.uniform(-14, 14)

    def live(self, seconds):
        if self.age >= self.SECONDS: self.over = True

    def draw(self, painter):
        part = min(1, self.age / self.SECONDS)
        out = 1 - (1 - part) ** 3
        painter.translate(self.width() / 2, self.height() / 2)
        painter.setPen(Qt.PenStyle.NoPen)
        if part < 0.35:
            painter.setBrush(faded("#ffffff", 0.8 * (1 - part / 0.35)))
            painter.drawEllipse(QPointF(0, 0), self.size_now * (0.4 + out * 0.5), self.size_now * (0.4 + out * 0.5))
        for angle, far, dot in self.bits:
            painter.setBrush(faded(self.color, 1 - part))
            size = self.size_now * dot * (1 - 0.6 * part)
            painter.drawEllipse(QPointF(math.cos(angle) * far * self.size_now * out, math.sin(angle) * far * self.size_now * out + self.size_now * 0.5 * part ** 2), size, size)
        if self.words:
            painter.translate(0, -self.size_now * 0.5 * out)
            painter.rotate(self.lean)
            grown = min(1, part / 0.15) * (1 + 0.25 * max(0, 1 - part / 0.3))
            painter.scale(grown, grown)
            write(painter, self.words, max(14, min(30, self.size_now * 0.42)), QColor("#fff27a"), 1 if part < 0.7 else (1 - part) / 0.3)


def write(painter, words, size, color, opacity=1.0):
    """Thick comic letters around the middle."""
    font = QFont("Segoe UI Black")
    font.setBold(True)
    font.setPixelSize(round(size))
    path = QPainterPath()
    path.addText(0, 0, font, words)
    box = path.boundingRect()
    path.translate(-box.center().x(), -box.center().y())
    painter.setOpacity(max(0.0, opacity))
    painter.strokePath(path, QPen(QColor(30, 10, 40), size * 0.28, join=Qt.PenJoinStyle.RoundJoin))
    painter.fillPath(path, color)
    painter.setOpacity(1)


class Foe(Thing):
    """A creature. Clicks on what shows of it hit it, and don't reach what is behind it."""
    health = 1
    speed = 0.6              # Of Digit's height per second
    flies = False
    level = 1                # From which level on it comes
    cost = 1                 # How much of a wave it takes up
    wobble = 1.0             # How much it sways while it flies
    sound = "splat"          # When it is hit
    size_part = 0.3          # Of Digit's height
    colors = ["#7ed957"]

    def __init__(self, battle, x, y, push=(0, 0)):
        self.battle = battle
        self.size_now = max(26, min(110, battle.pet.feet * self.size_part)) * random.uniform(0.9, 1.15)
        self.color = QColor(random.choice(self.colors))
        super().__init__(x, y, self.size_now * 1.5, self.size_now * 1.5)
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, False)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.speed_x, self.speed_y = push
        self.clock, self.hurt, self.shots, self.born = random.uniform(0, 6), 0.0, [], 0.0 # shots: until when each one on its way counts
        self.pace = random.uniform(0.8, 1.2) * battle.haste
        self.pulled = None # The rift that takes it back

    @property
    def where(self):
        return self.x_at, self.y_at

    def live(self, seconds):
        battle, feet = self.battle, max(60, self.battle.pet.feet)
        self.clock += seconds
        self.hurt = max(0.0, self.hurt - seconds * 4)
        self.born = min(1.0, self.born + seconds / 0.35)
        if self.pulled:
            if self.born == 0: self.over = True
            self.x_at += (self.pulled[0] - self.x_at) * min(1, seconds * 9)
            self.y_at += (self.pulled[1] - self.y_at) * min(1, seconds * 9)
            self.born = max(0.0, self.born - seconds / 0.35 * 2)
            return
        goal_x, goal_y = battle.middle(), battle.heart()
        way = self.way()
        if self.flies:
            far = math.hypot(goal_x - self.x_at, goal_y - self.y_at) or 1
            wish_x = (goal_x - self.x_at) / far * self.speed * self.pace * feet + math.cos(self.clock * 1.9) * feet * 0.22 * self.wobble
            wish_y = (goal_y - self.y_at) / far * self.speed * self.pace * feet + math.sin(self.clock * 2.7) * feet * 0.4 * self.wobble
            self.speed_x += (wish_x - self.speed_x) * min(1, seconds * 2.2)
            self.speed_y += (wish_y - self.speed_y) * min(1, seconds * 2.2)
        else:
            on_floor = self.y_at >= self.floor() - 1
            self.speed_y += 1500 * seconds
            if on_floor:
                self.speed_x += (way * self.speed * self.pace * feet - self.speed_x) * min(1, seconds * 5)
                if random.random() < seconds * (1.6 if goal_y < self.y_at - feet * 0.5 else 0.5): # Jumps, higher if Digit flies
                    self.speed_y = -random.uniform(350, 560) * (1.5 if goal_y < self.y_at - feet * 0.5 else 1)
        self.x_at += self.speed_x * seconds
        self.y_at += self.speed_y * seconds
        area, room = battle.area, self.size_now / 2
        if not area.left() + room < self.x_at < area.right() - room:
            self.x_at = max(area.left() + room, min(area.right() - room, self.x_at))
            self.speed_x *= -0.6
        self.y_at = max(area.top() + room, self.y_at)
        if self.y_at >= self.floor():
            self.y_at = self.floor()
            self.speed_y = min(0, self.speed_y)
        self.act(seconds)

    def act(self, seconds):
        pass

    def way(self):
        """Which way it walks: 1 is right."""
        return 1 if self.battle.middle() > self.x_at else -1

    def is_ready(self):
        """Whether it can be hit now, so whether Digit aims at it."""
        return self.born >= 1

    def takes(self, power):
        """Something hits it. Returns the damage, or 0 if that does nothing."""
        return power

    def is_beaten(self):
        """It just burst. Some leave a surprise."""

    def laughs(self):
        """Hops for joy, because Digit gave up."""
        self.speed_y = -random.uniform(260, 420)

    def floor(self):
        return self.battle.floor() - self.size_now * 0.42

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.battle.clicked(self)
        elif event.button() == Qt.MouseButton.RightButton: self.battle.ask_to_stop(event.globalPosition().toPoint())

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        size = self.size_now * max(0.05, self.born) * (1 + 0.18 * self.hurt)
        painter.scale(size / 2, size / 2) # The body is about one unit wide each way
        if self.hurt > 0.5: painter.translate(random.uniform(-0.1, 0.1), 0)
        self.picture(painter)

    def eyes(self, painter, y, apart, size, angry=True):
        look = math.atan2(self.battle.heart() - self.y_at, self.battle.middle() - self.x_at)
        for side in (-1, 1):
            middle = QPointF(side * apart, y)
            painter.setPen(QPen(QColor(25, 15, 35), 0.05))
            painter.setBrush(QColor("#ffffff"))
            painter.drawEllipse(middle, size, size * 1.1)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(25, 15, 35))
            if self.hurt > 0.2: # Crossed out for a moment
                painter.setPen(QPen(QColor(25, 15, 35), 0.08))
                for tilt in (-1, 1): painter.drawLine(middle + QPointF(-size * 0.5, tilt * size * 0.5), middle + QPointF(size * 0.5, -tilt * size * 0.5))
            else:
                painter.drawEllipse(middle + QPointF(math.cos(look) * size * 0.45, math.sin(look) * size * 0.45), size * 0.48, size * 0.48)
            if angry:
                painter.setPen(QPen(QColor(25, 15, 35), 0.1, cap=Qt.PenCapStyle.RoundCap))
                painter.drawLine(middle + QPointF(-side * size * 1.0, -size * 0.75), middle + QPointF(side * size * 0.9, -size * 1.45))

    def shell(self, *stops):
        paint = QRadialGradient(QPointF(-0.25, -0.35), 1.3)
        base = QColor("#ffffff") if self.hurt > 0.6 else self.color
        paint.setColorAt(0, base.lighter(150))
        paint.setColorAt(0.5, base)
        paint.setColorAt(1, base.darker(180))
        return paint


class Bug(Foe):
    """Six legs, no manners."""
    colors = ["#7ed957", "#ff9f43", "#c86bff", "#ff5e7a", "#3ec6ff"]
    speed, size_part = 0.62, 0.27

    def picture(self, painter):
        ink = QColor(25, 15, 35)
        painter.setPen(QPen(ink, 0.1, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for side in (-1, 1):
            for leg in range(3):
                swing = 0.16 * math.sin(self.clock * 17 + leg * 2.1 + side)
                hip = QPointF(side * 0.55, 0.12 + leg * 0.16)
                painter.drawPolyline(QPolygonF([hip, QPointF(side * 0.98, 0.0 + leg * 0.2 + swing), QPointF(side * (1.08 + swing * 0.4), 0.82)]))
            path = QPainterPath(QPointF(side * 0.2, -0.65))
            path.quadTo(QPointF(side * 0.3, -1.05), QPointF(side * 0.55 + 0.05 * math.sin(self.clock * 6), -1.15))
            painter.drawPath(path)
        painter.setPen(QPen(ink, 0.07))
        painter.setBrush(self.shell())
        painter.drawEllipse(QPointF(0, 0.08), 0.8, 0.74)
        painter.drawLine(QPointF(0, 0.2), QPointF(0, 0.8))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(faded(ink, 0.55))
        for x, y, size in ((-0.42, 0.38, 0.14), (0.42, 0.42, 0.13), (-0.22, 0.62, 0.09), (0.24, 0.18, 0.08)): painter.drawEllipse(QPointF(x, y), size, size)
        self.eyes(painter, -0.3, 0.3, 0.26)


class Virus(Foe):
    """A spiky ball that floats and grins."""
    colors = ["#a4e635", "#ff4d8d", "#9d6bff"]
    cost = 1.7
    health, speed, size_part, flies = 2, 0.5, 0.3, True

    def picture(self, painter, spikes=11):
        ink = QColor(25, 15, 35)
        for i in range(spikes):
            angle = 2 * math.pi * i / spikes + self.clock * 0.7
            reach = 0.98 + 0.07 * math.sin(self.clock * 6 + i * 1.7)
            tip = QPointF(math.cos(angle) * reach, math.sin(angle) * reach)
            painter.setPen(QPen(ink, 0.17))
            painter.drawLine(QPointF(0, 0), tip)
            painter.setPen(QPen(ink, 0.05))
            painter.setBrush(self.color.lighter(125))
            painter.drawEllipse(tip, 0.13, 0.13)
        painter.setPen(QPen(ink, 0.07))
        painter.setBrush(self.shell())
        painter.drawEllipse(QPointF(0, 0), 0.74, 0.74)
        self.eyes(painter, -0.16, 0.27, 0.22)
        self.mouth(painter, 0.3)

    def mouth(self, painter, y):
        grin = QPainterPath(QPointF(-0.36, y - 0.04))
        grin.quadTo(QPointF(0, y + 0.42), QPointF(0.36, y - 0.04))
        grin.closeSubpath()
        painter.setPen(QPen(QColor(25, 15, 35), 0.05))
        painter.setBrush(QColor(70, 10, 40))
        painter.drawPath(grin)
        painter.setBrush(QColor("#ffffff"))
        for x in (-0.17, 0.06): painter.drawPolygon(QPolygonF([QPointF(x, y - 0.03), QPointF(x + 0.12, y - 0.03), QPointF(x + 0.06, y + 0.11)]))


class Horse(Foe):
    """A wooden horse on wheels, with bugs in its belly."""
    colors = ["#c98a4b"]
    cost = 3.5
    health, speed, size_part = 3, 0.33, 0.42

    def picture(self, painter):
        painter.scale(1 if self.battle.middle() > self.x_at else -1, 1)
        ink, wood = QColor(50, 28, 14), QLinearGradient(QPointF(0, -1), QPointF(0, 0.8))
        base = QColor("#ffffff") if self.hurt > 0.6 else self.color
        wood.setColorAt(0, base.lighter(130))
        wood.setColorAt(1, base.darker(135))
        painter.setPen(QPen(ink, 0.06, join=Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(wood)
        for x in (-0.55, 0.3): painter.drawRect(QRectF(x, 0.2, 0.2, 0.5)) # Legs
        painter.drawPolygon(QPolygonF([QPointF(*p) for p in ((0.2, 0.0), (0.38, -0.75), (0.55, -0.95), (0.95, -0.62), (0.9, -0.42), (0.68, -0.45), (0.62, 0.1))]))
        painter.drawRoundedRect(QRectF(-0.75, -0.3, 1.4, 0.62), 0.2, 0.2)
        painter.drawLine(QPointF(-0.75, 0.0), QPointF(0.62, 0.0))
        painter.setBrush(QColor("#d64545"))
        for i in range(4): painter.drawEllipse(QPointF(0.36 - i * 0.05, -0.82 + i * 0.19), 0.1, 0.1) # Mane
        painter.setBrush(QColor(30, 14, 8)) # A hatch, with someone in it
        painter.drawRect(QRectF(-0.4, -0.2, 0.42, 0.34))
        painter.setPen(Qt.PenStyle.NoPen)
        if math.sin(self.clock * 2.3) > -0.6:
            painter.setBrush(QColor("#fff27a"))
            for x in (-0.28, -0.1): painter.drawEllipse(QPointF(x, -0.03), 0.055, 0.055)
        painter.setPen(QPen(ink, 0.05))
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QPointF(0.62, -0.68), 0.11, 0.11)
        painter.setBrush(ink)
        painter.drawEllipse(QPointF(0.65, -0.67), 0.04, 0.04)
        for x in (-0.45, 0.4): # Wheels
            painter.save()
            painter.translate(x, 0.72)
            painter.rotate(self.x_at * 2)
            painter.setBrush(QColor("#d64545"))
            painter.drawEllipse(QPointF(0, 0), 0.2, 0.2)
            for turn in (0, 90):
                painter.rotate(turn)
                painter.drawLine(QPointF(-0.2, 0), QPointF(0.2, 0))
            painter.restore()


    def is_beaten(self):
        for _ in range(3): self.battle.add(Bug(self.battle, self.x_at, self.y_at, (random.uniform(-260, 260), -random.uniform(250, 450))))


class Moth(Foe):
    """Small, quick and hard to hit."""
    colors = ["#ffd166", "#8be9fd", "#ff9ecd"]
    level, cost = 2, 1.3
    speed, size_part, flies, wobble = 0.8, 0.25, True, 2.2

    def act(self, seconds):
        if random.random() < seconds * 1.5: # Darts away
            angle, feet = random.uniform(0, 2 * math.pi), max(60, self.battle.pet.feet)
            self.speed_x += math.cos(angle) * feet * 1.3
            self.speed_y += math.sin(angle) * feet * 1.3

    def picture(self, painter):
        ink, flap = QColor(25, 15, 35), 0.45 + 0.55 * abs(math.sin(self.clock * 16))
        for side in (-1, 1):
            painter.save()
            painter.scale(side * flap, 1)
            painter.setPen(QPen(ink, 0.07))
            painter.setBrush(self.shell())
            for x, y, wide, tall, tilt in ((0.72, -0.32, 0.6, 0.45, -28), (0.55, 0.38, 0.42, 0.34, 30)):
                painter.save()
                painter.translate(x, y)
                painter.rotate(tilt)
                painter.drawEllipse(QPointF(0, 0), wide, tall)
                painter.setBrush(faded(ink, 0.5))
                painter.drawEllipse(QPointF(0.12, 0), wide * 0.35, tall * 0.4)
                painter.setBrush(self.shell())
                painter.restore()
            painter.restore()
            painter.setPen(QPen(ink, 0.08, cap=Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(side * 0.12, -0.5), QPointF(side * 0.4, -1.05))
        painter.setPen(QPen(ink, 0.07))
        painter.setBrush(self.color.darker(150))
        painter.drawEllipse(QPointF(0, 0.12), 0.3, 0.72)
        self.eyes(painter, -0.28, 0.21, 0.22)


class Worm(Foe):
    """Loses a piece of its tail with every hit."""
    colors = ["#ff8fa3", "#b8e986", "#c3a6ff"]
    level, cost = 3, 2.4
    health, speed, size_part = 4, 0.5, 0.23

    def __init__(self, *place):
        super().__init__(*place)
        self.setFixedSize(math.ceil(self.size_now * 4.6), math.ceil(self.size_now * 1.7))

    def picture(self, painter):
        painter.scale(self.way(), 1)
        ink = QColor(25, 15, 35)
        for part in range(self.health - 1, 0, -1):
            size = 0.62 - 0.07 * part
            painter.setPen(QPen(ink, 0.07))
            painter.setBrush(self.shell() if part % 2 else self.color.darker(125))
            painter.drawEllipse(QPointF(-0.9 * part, 0.18 + 0.2 * math.sin(self.clock * 9 - part * 1.3)), size, size)
        painter.setPen(QPen(ink, 0.07))
        painter.setBrush(self.shell())
        painter.drawEllipse(QPointF(0, 0), 0.76, 0.76)
        painter.setBrush(QColor("#ffffff"))
        for x in (-0.12, 0.14): painter.drawPolygon(QPolygonF([QPointF(x, 0.36), QPointF(x + 0.2, 0.36), QPointF(x + 0.1, 0.62)]))
        painter.scale(self.way(), 1) # The eyes know where Digit is
        self.eyes(painter, -0.16, 0.28, 0.25)


class Letter(Foe):
    """Junk mail with wings. The can throws it."""
    colors = ["#fff4d6"]
    speed, size_part, flies, wobble, level = 1.15, 0.17, True, 0.3, 99

    def picture(self, painter):
        ink, flap = QColor(25, 15, 35), 0.35 * math.sin(self.clock * 20)
        painter.setPen(QPen(ink, 0.08, join=Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor("#ffffff"))
        for side in (-1, 1): painter.drawPolygon(QPolygonF([QPointF(side * 0.75, -0.1), QPointF(side * 1.4, -0.55 + flap), QPointF(side * 1.25, 0.1 + flap * 0.5), QPointF(side * 0.75, 0.25)]))
        painter.setBrush(self.shell())
        painter.drawRect(QRectF(-0.85, -0.55, 1.7, 1.15))
        painter.drawPolyline(QPolygonF([QPointF(-0.85, -0.55), QPointF(0, 0.12), QPointF(0.85, -0.55)]))
        self.eyes(painter, 0.0, 0.3, 0.2)


class Can(Foe):
    """A can of junk mail. Keeps its distance and throws letters."""
    colors = ["#5b8def", "#ef6f5b"]
    level, cost = 4, 3
    health, speed, size_part = 3, 0.35, 0.36

    def __init__(self, *place):
        super().__init__(*place)
        self.next_throw = self.clock + random.uniform(1.2, 2.4)

    def way(self):
        toward = super().way()
        return toward if abs(self.battle.middle() - self.x_at) > 2.2 * self.battle.pet.feet else -toward

    def act(self, seconds):
        if self.clock > self.next_throw and self.born >= 1:
            self.next_throw = self.clock + random.uniform(2.4, 3.8) / self.battle.fury
            self.battle.throw(Letter(self.battle, self.x_at, self.y_at - self.size_now * 0.5, (random.uniform(-60, 60), -260)))

    def picture(self, painter):
        ink, lid = QColor(25, 15, 35), max(0.0, 1 - (self.next_throw - self.clock) / 0.5)
        painter.setPen(QPen(ink, 0.07, join=Qt.PenJoinStyle.RoundJoin))
        steel = QLinearGradient(QPointF(-0.7, 0), QPointF(0.7, 0))
        for at, color in ((0, "#8b95a5"), (0.35, "#f2f5fa"), (1, "#6d7787")): steel.setColorAt(at, QColor(color))
        for x in (-0.35, 0.35): painter.drawLine(QPointF(x, 0.75), QPointF(x + 0.08 * math.sin(self.clock * 12 + x * 9), 0.98)) # Legs
        painter.setBrush(steel)
        painter.drawRoundedRect(QRectF(-0.66, -0.75, 1.32, 1.55), 0.18, 0.18)
        painter.setBrush(self.shell())
        painter.drawRect(QRectF(-0.66, -0.42, 1.32, 0.95))
        painter.save() # The lid opens before a throw
        painter.translate(-0.66, -0.75)
        painter.rotate(-55 * lid)
        painter.setBrush(steel)
        painter.drawRoundedRect(QRectF(0, -0.16, 1.36, 0.18), 0.08, 0.08)
        painter.restore()
        self.eyes(painter, -0.16, 0.27, 0.21)
        painter.save()
        painter.translate(0, 0.3)
        painter.scale(0.02, 0.02)
        write(painter, "JUNK", 17, QColor("#ffffff"))
        painter.restore()


class Ghost(Foe):
    """Fades away, and nothing can hit it then."""
    colors = ["#dfe7ff", "#d6ffe9"]
    level, cost = 5, 2.6
    health, speed, size_part, flies, wobble = 2, 0.55, 0.32, True, 1.4

    def solid(self):
        return max(0.0, min(1.0, 0.5 + 0.9 * math.sin(self.clock * 1.7)))

    def is_ready(self):
        return self.born >= 1 and self.solid() > 0.6

    def takes(self, power):
        if self.solid() > 0.4: return power
        self.battle.add(Pop(self.x_at, self.y_at, 30, self.color, "MISSED!"))
        return 0

    def picture(self, painter):
        ink = QColor(60, 60, 110)
        painter.setOpacity(0.16 + 0.8 * self.solid())
        body = QPainterPath(QPointF(-0.72, 0.8))
        body.lineTo(-0.72, -0.1)
        body.cubicTo(QPointF(-0.72, -1.15), QPointF(0.72, -1.15), QPointF(0.72, -0.1))
        body.lineTo(0.72, 0.8)
        for i in range(4):
            x = 0.72 - 0.36 * i
            body.quadTo(QPointF(x - 0.09, 0.62 + 0.4 * math.sin(self.clock * 7 + i)), QPointF(x - 0.36, 0.8))
        painter.setPen(QPen(ink, 0.07))
        painter.setBrush(self.shell())
        painter.drawPath(body)
        self.eyes(painter, -0.22, 0.27, 0.23, angry=False)
        painter.setBrush(ink)
        painter.drawEllipse(QPointF(0, 0.26), 0.14, 0.19 + 0.05 * math.sin(self.clock * 5))
        painter.setOpacity(1)


class Tank(Bug):
    """A beetle in steel. The first shots only dent it."""
    level, cost = 6, 3
    health, speed, size_part = 5, 0.42, 0.36

    def takes(self, power):
        if self.health > 2: self.battle.add(Pop(self.x_at, self.y_at, 34, "#dfe6f0", "CLANG!"))
        return power

    @property
    def sound(self):
        return "clang" if self.health > 2 else "splat"

    def picture(self, painter):
        super().picture(painter)
        if self.health <= 2: return
        steel = QLinearGradient(QPointF(-0.6, -0.8), QPointF(0.6, 0.8))
        for at, color in ((0, "#f4f7fb"), (0.5, "#9aa7b8"), (1, "#5a6677")): steel.setColorAt(at, QColor(color))
        painter.setPen(QPen(QColor(25, 15, 35), 0.07, join=Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(steel)
        plate = QPainterPath(QPointF(-0.86, 0.12))
        plate.cubicTo(QPointF(-0.8, 1.05), QPointF(0.8, 1.05), QPointF(0.86, 0.12))
        plate.closeSubpath()
        painter.drawPath(plate)
        painter.drawPolygon(QPolygonF([QPointF(-0.5, -0.55), QPointF(0, -1.05), QPointF(0.5, -0.55)]))
        painter.setBrush(QColor("#3b4452"))
        for x in (-0.55, -0.18, 0.18, 0.55): painter.drawEllipse(QPointF(x, 0.3), 0.055, 0.055)
        if self.health <= 4: painter.drawPolyline(QPolygonF([QPointF(-0.1, 0.2), QPointF(0.08, 0.42), QPointF(-0.05, 0.55), QPointF(0.12, 0.78)]))



class Boss(Virus):
    """The king of the viruses, in an armor of borrowed icons. The other bosses build on it."""
    title = "KING VIRUS"
    sound = "hit"
    colors = ["#e0245e"]
    health, speed, size_part = 14, 0.0, 0.8

    def __init__(self, battle, x, y):
        super().__init__(battle, x, y)
        self.size_now = max(70, min(230, battle.pet.feet * self.size_part))
        self.setFixedSize(math.ceil(self.size_now * 1.75), math.ceil(self.size_now * 1.75))
        self.health = self.most = max(6, round(self.health * battle.toughness))
        self.goal, self.next_goal = (x, y), 0.0
        self.shake = 0.0

    def live(self, seconds):
        self.clock += seconds
        self.hurt = max(0.0, self.hurt - seconds * 4)
        self.born = max(0.0, self.born - seconds * 3) if self.pulled else min(1.0, self.born + seconds / 0.8)
        area, feet = self.battle.area, max(60, self.battle.pet.feet)
        if self.clock > self.next_goal: # Floats to and fro, never too close to Digit
            self.next_goal = self.clock + random.uniform(1.5, 3)
            room = self.size_now * 0.95
            spots = [(random.uniform(area.left() + room, area.right() - room), random.uniform(area.top() + room, max(area.top() + room, self.battle.floor() - 0.6 * self.size_now))) for _ in range(6)]
            self.goal = max(spots, key=lambda spot: min(2.4 * feet, math.hypot(spot[0] - self.battle.middle(), spot[1] - self.battle.heart())) - 0.4 * math.hypot(spot[0] - self.x_at, spot[1] - self.y_at))
        goal = self.pulled or self.goal
        self.x_at += (goal[0] - self.x_at) * min(1, seconds * 1.1)
        self.y_at += (goal[1] - self.y_at) * min(1, seconds * 1.1)
        if self.shake: self.x_at += random.uniform(-5, 5) * self.shake

    def armor_spot(self, number, count, wobble, size):
        """Where a borrowed icon belongs."""
        angle = 2 * math.pi * number / count + self.clock * 0.9 + wobble
        reach = self.size_now * 0.62 + size * 0.3
        return self.x_at + math.cos(angle) * reach, self.y_at + math.sin(angle) * reach

    def arrive(self):
        """What it does before the fight begins, as a part of the script."""
        yield from self.battle.steal()

    def attack(self):
        """What it does every few seconds. The king throws a piece of its armor."""
        if self.battle.armor: yield from self.battle.thrown_icon(self.battle.armor[-1])

    def picture(self, painter):
        painter.scale(0.92, 0.92)
        painter.translate(0, 0.08)
        super().picture(painter, spikes=15)
        self.crown(painter, -0.62)
        self.bar(painter)

    def crown(self, painter, y, size=1.0):
        painter.setPen(QPen(QColor(90, 60, 0), 0.05, join=Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor("#ffd23f"))
        painter.drawPolygon(QPolygonF([QPointF(a * size, y + b * size) for a, b in ((-0.42, 0), (-0.5, -0.5), (-0.22, -0.26), (0, -0.58), (0.22, -0.26), (0.5, -0.5), (0.42, 0))]))
        painter.setBrush(QColor("#ff4d8d"))
        painter.drawEllipse(QPointF(0, y - 0.16 * size), 0.08 * size, 0.08 * size)

    def left(self):
        """The part of its health that is left."""
        return max(0, self.health) / self.most

    def bar(self, painter, y=1.0):
        """Its health, as in an old game."""
        left = self.left()
        painter.setPen(QPen(QColor(25, 15, 35), 0.06))
        painter.setBrush(QColor(25, 15, 35))
        painter.drawRect(QRectF(-0.6, y, 1.2, 0.11))
        painter.fillRect(QRectF(-0.6, y, 1.2 * left, 0.11), QColor("#7ed957") if left > 0.5 else QColor("#ff9f43") if left > 0.25 else RED)


class Queen(Boss):
    """Lays bugs and moths, and they are hungry."""
    title = "THE BUG QUEEN"
    colors = ["#ffb52e"]
    level, health = 2, 13

    def arrive(self):
        yield from self.attack()

    def attack(self):
        for _ in range(2):
            kind = random.choice([Bug, Bug, Moth])
            self.hurt = 0.4
            self.battle.throw(kind(self.battle, self.x_at, self.y_at + self.size_now * 0.35, (random.uniform(-240, 240), 80)))
            yield from self.battle.wait(0.35)

    def picture(self, painter):
        ink = QColor(25, 15, 35)
        painter.scale(0.9, 0.9)
        for side in (-1, 1): # Wings
            painter.save()
            painter.translate(side * 0.45, -0.25)
            painter.rotate(side * (28 + 16 * math.sin(self.clock * 30)))
            painter.setPen(QPen(ink, 0.04))
            painter.setBrush(QColor(210, 240, 255, 190))
            painter.drawEllipse(QPointF(side * 0.62, -0.2), 0.68, 0.28)
            painter.restore()
        painter.setPen(QPen(ink, 0.06))
        painter.setBrush(self.shell())
        body = QPainterPath()
        body.addEllipse(QPointF(0, 0.32), 0.62, 0.72)
        painter.drawPath(body)
        painter.save()
        painter.setClipPath(body)
        for y in (0.3, 0.6, 0.88): painter.fillRect(QRectF(-0.7, y, 1.4, 0.14), ink)
        painter.restore()
        painter.setBrush(self.shell())
        painter.drawEllipse(QPointF(0, -0.32), 0.56, 0.5)
        self.eyes(painter, -0.36, 0.23, 0.2)
        painter.setPen(QPen(ink, 0.05, cap=Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(-0.2, -0.22, 0.4, 0.24), 200 * 16, 140 * 16)
        self.crown(painter, -0.74, 0.8)
        self.bar(painter, 1.16)


class Segment(Thing):
    """A piece of the big worm, where there are too few icons."""

    def __init__(self, worm, number, count):
        self.worm, self.number, self.count = worm, number, count
        self.size_now = worm.size_now * (0.5 - 0.02 * number)
        super().__init__(worm.x_at, worm.y_at, self.size_now * 1.2, self.size_now * 1.2)

    def live(self, seconds):
        if self.worm.battle.boss is not self.worm or self.worm.pulled or self.number >= self.worm.length(): self.over = True
        self.x_at, self.y_at = self.worm.behind(self.number + 1)

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(self.size_now / 2, self.size_now / 2)
        painter.setPen(QPen(QColor(25, 15, 35), 0.1))
        painter.setBrush(self.worm.shell())
        painter.drawEllipse(QPointF(0, 0), 0.92, 0.92)
        painter.setBrush(faded("#ffffff", 0.3))
        painter.drawEllipse(QPointF(-0.25, -0.3), 0.3, 0.22)


class Serpent(Boss):
    """A flying worm. Its tail is made of borrowed icons, and gets shorter with every hit."""
    title = "THE MEGA WORM"
    colors = ["#39c98d"]
    level, health, size_part = 4, 15, 0.6
    PIECES = 9

    def __init__(self, battle, x, y):
        super().__init__(battle, x, y)
        self.trail = [(x, y)] # The newest is first, a few pixels apart
        self.dash = None # Where it storms to

    def length(self):
        """Pieces it has left."""
        return math.ceil(self.PIECES * self.health / self.most)

    def live(self, seconds):
        old = self.x_at, self.y_at
        super().live(seconds)
        if not self.pulled:
            area, feet = self.battle.area, max(60, self.battle.pet.feet)
            self.x_at, self.y_at = old
            # It never stands still: a loop over the upper part of the screen
            x = area.center().x() + 0.4 * area.width() * math.sin(self.clock * 0.55)
            y = area.top() + area.height() * (0.36 + 0.2 * math.sin(self.clock * 1.25))
            goal_x, goal_y = self.dash or (x, y)
            far, fast = math.hypot(goal_x - old[0], goal_y - old[1]) or 1, feet * (2.6 if self.dash else 1.3) * self.battle.haste
            step = min(far, fast * seconds)
            self.x_at += (goal_x - old[0]) / far * step + (random.uniform(-5, 5) * self.shake if self.shake else 0)
            self.y_at += (goal_y - old[1]) / far * step
        last = self.trail[0]
        if math.hypot(self.x_at - last[0], self.y_at - last[1]) > 6: self.trail.insert(0, (self.x_at, self.y_at))
        del self.trail[400:]

    def behind(self, piece):
        """The place of a piece on the way that the head took."""
        left, before = piece * self.size_now * 0.42 + self.size_now * 0.1, (self.x_at, self.y_at)
        for point in self.trail:
            left -= math.hypot(point[0] - before[0], point[1] - before[1])
            if left <= 0: return point
            before = point
        return before

    def armor_spot(self, number, count, wobble, size):
        return self.behind(number + 1)

    def arrive(self):
        yield from self.battle.steal()
        for number in range(len(self.battle.armor), self.PIECES): self.battle.add(Segment(self, number, self.PIECES))
        self.raise_() # The head is in front of its tail

    def attack(self):
        battle = self.battle
        self.hurt = 0.3
        yield from battle.wait(0.5)
        self.dash = battle.middle(), battle.heart()
        yield from battle.until(lambda: battle.distance(self) < 0.35 * battle.pet.feet + 0.4 * self.size_now, 1.6)
        yield from battle.parry(self.x_at, self.y_at)
        self.dash = None

    def picture(self, painter):
        ink = QColor(25, 15, 35)
        for side in (-1, 1): # Horns
            painter.setPen(QPen(ink, 0.06, join=Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(QColor("#ffe9a8"))
            painter.drawPolygon(QPolygonF([QPointF(side * 0.3, -0.7), QPointF(side * 0.85, -1.25), QPointF(side * 0.68, -0.45)]))
        painter.setBrush(self.shell())
        painter.drawEllipse(QPointF(0, 0), 0.85, 0.82)
        self.eyes(painter, -0.22, 0.32, 0.26)
        wide = 0.3 + 0.12 * math.sin(self.clock * 5) + (0.2 if self.dash else 0)
        painter.setPen(QPen(ink, 0.05))
        painter.setBrush(QColor(90, 12, 40))
        painter.drawEllipse(QPointF(0, 0.38), 0.45, wide)
        painter.setBrush(QColor("#ffffff"))
        for x in (-0.28, 0.0, 0.28): painter.drawPolygon(QPolygonF([QPointF(x - 0.1, 0.4 - wide * 0.8), QPointF(x + 0.1, 0.4 - wide * 0.8), QPointF(x, 0.58 - wide * 0.8)]))
        self.crown(painter, -0.68, 0.6)
        self.bar(painter, 1.05)


class Blocks(Boss):
    """A clump of colored blocks that hops from place to place and leaves copies of itself."""
    title = "THE GLITCH"
    colors = ["#7a5cff"]
    level, health, size_part = 6, 14, 0.66
    FACE = ["..####..", ".######.", "########", "#..##..#", "#..##..#", "########", "#.#..#.#", ".#.##.#."]

    def __init__(self, battle, x, y):
        super().__init__(battle, x, y)
        self.gone = 0.0 # Seconds until it is back

    def arrive(self):
        yield from self.battle.wait(0.5)

    def is_ready(self):
        return self.born >= 1 and not self.gone

    def takes(self, power):
        return 0 if self.gone else power

    def live(self, seconds):
        super().live(seconds)
        self.gone = max(0.0, self.gone - seconds)

    def attack(self):
        """Vanishes. Several come back, and only one of them is real."""
        battle, area, room = self.battle, self.battle.area, self.size_now
        for decoy in [foe for foe in battle.foes() if isinstance(foe, Copy)]: decoy.over = True
        battle.pet.sounds.play("blink")
        battle.add(Pop(self.x_at, self.y_at, 40, self.color))
        self.gone = 0.7
        yield from battle.wait(0.6)
        count = 2 if battle.level < 9 else 3
        wide = (area.width() - 2 * room) / (count + 1)
        places = [(area.left() + room + wide * (n + random.uniform(0.2, 0.8)), random.uniform(area.top() + room, max(area.top() + room, battle.floor() - 0.8 * room))) for n in range(count + 1)]
        random.shuffle(places)
        self.x_at, self.y_at = self.goal = places.pop()
        self.next_goal = self.clock + 2
        for place in places: battle.throw(Copy(battle, *place))
        battle.pet.sounds.play("blink")
        yield from battle.wait(0.3)

    def picture(self, painter):
        if self.gone: return
        self.blocks(painter)
        self.crown(painter, -0.78, 0.7)
        self.bar(painter, 0.98)

    def blocks(self, painter):
        size = 0.2
        painter.setPen(Qt.PenStyle.NoPen)
        for shift, color in ((0.05, QColor(0, 240, 255, 150)), (-0.05, QColor(255, 45, 85, 150)), (0, None)):
            for row, line in enumerate(self.FACE):
                slip = 0.14 * math.sin(self.clock * 31 + row) if math.sin(self.clock * 3 + row * 1.9) > 0.88 else 0
                for column, mark in enumerate(line):
                    eye = mark == "." and row in (3, 4) and column not in (0, 7)
                    if mark == "." and not eye: continue
                    tint = color or (QColor("#fff27a") if eye else QColor("#ffffff") if self.hurt > 0.6 else self.color.lighter(100 + (row * 3 + column * 5) % 4 * 14))
                    painter.fillRect(QRectF(-0.8 + column * size + shift + slip, -0.8 + row * size, size * 0.96, size * 0.96), tint)
        ink, look = QColor(25, 15, 35), self.battle.middle() - self.x_at
        for left in (-0.6, 0.2): painter.fillRect(QRectF(left + (0.2 if look > 0 else 0), -0.1, size, size), ink) # Pupils
        painter.setPen(QPen(ink, 0.1))
        for side in (-1, 1): painter.drawLine(QPointF(side * 0.66, -0.42), QPointF(side * 0.12, -0.2)) # Brows


class Copy(Blocks):
    """Looks like the glitch, but comes closer and bursts at the first hit."""
    level = 99

    def __init__(self, battle, x, y):
        super().__init__(battle, x, y)
        self.health = 1
        if battle.boss: # As big as the real one
            self.size_now = battle.boss.size_now
            self.setFixedSize(battle.boss.size())

    def live(self, seconds):
        self.goal, self.next_goal = (self.battle.middle(), self.battle.heart()), math.inf
        super().live(seconds)

    def left(self):
        return self.battle.boss.left() if self.battle.boss else 0

    def is_beaten(self):
        self.battle.add(Pop(self.x_at, self.y_at, 40, self.color, "FAKE!"))


# Who can come, and who waits at the end
CREATURES = [Bug, Virus, Horse, Moth, Worm, Can, Ghost, Tank]
BOSSES = [Boss, Queen, Serpent, Blocks]


class Banner(Thing):
    """A line at the top of the screen, as in an arcade game."""
    SECONDS = 2.2

    def __init__(self, battle, words, color="#ffffff"):
        area = battle.area
        self.words, self.color = words, QColor(color)
        self.size_now = max(26, min(64, area.width() * 0.035))
        super().__init__(area.center().x(), area.top() + area.height() * 0.2, min(area.width(), self.size_now * (len(words) + 2)), self.size_now * 2.2)

    def live(self, seconds):
        if self.age >= self.SECONDS: self.over = True

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        grown = min(1, self.age / 0.18) * (1 + 0.3 * max(0, 1 - self.age / 0.35))
        painter.scale(grown, grown)
        write(painter, self.words, self.size_now, self.color, min(1, (self.SECONDS - self.age) / 0.4))


class Meter(Thing):
    """How many bumps Digit can still take. It shows for a moment after each."""
    SECONDS = 1.8

    def __init__(self, battle):
        self.battle = battle
        self.size_now = max(7, min(14, battle.pet.feet * 0.05))
        super().__init__(battle.middle(), battle.heart(), self.size_now * (battle.HEARTS + 1), self.size_now * 2.2)

    def live(self, seconds):
        self.x_at, self.y_at = self.battle.middle(), self.battle.pet.y_pos - self.size_now * 0.4
        if self.age >= self.SECONDS: self.over = True

    def draw(self, painter):
        painter.setOpacity(max(0.0, min(1, (self.SECONDS - self.age) / 0.4)))
        full, size = self.battle.HEARTS - self.battle.hits, self.size_now
        for number in range(self.battle.HEARTS):
            color = QColor(25, 15, 35, 190) if number >= full else QColor(self.battle.pet.energy_color()) if full > 3 else RED
            painter.setPen(QPen(QColor(25, 15, 35), 1.5))
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(size * (number + 0.5), size * 0.4, size * 0.8, size * 1.3), 2, 2)
