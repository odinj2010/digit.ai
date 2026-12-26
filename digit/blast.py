"""What boot jets do to the taskbar or floor when a character hovers or flies low over it."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PyQt6.QtWidgets import QWidget


class Blast(QWidget):
    """A click-through window on the edge of the taskbar, or of the screen if the taskbar is
    hidden. The closer the jets, the brighter the glow and the further the flames spread."""
    ABOVE = 0.3          # Height above the edge, as a part of the half width
    NORMAL = ("#ffffff", "#ffd23f", "#ff5a1f") # Colors, if the character names none
    MAX_DEPTH = 60       # Pixels of a taskbar that light up
    SPLASH_FROM = 0.35   # Strength at which the flames touch the edge
    TONGUES = 6          # Flames on each side
    MOST_SPARKS = 26
    EASE_SECONDS = 0.12

    def __init__(self, colors):
        """colors: the jets' core, middle and edge."""
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.paint(colors)
        self.strength = 0.0
        self.reach = 1       # Half the window's width
        self.above = 1
        self.center = 0.0
        self.sparks = []     # [x, y, speed x, speed y, seconds left], from the middle of the edge
        self.last_step = time.monotonic()

    def paint(self, colors):
        self.core, self.middle, self.outer = (QColor(color) for color in colors)

    def blow(self, strength, x, edge, screen_bottom, reach):
        """strength: 0 (too high) to 1 (on the ground). x: the middle of the jets. Call it on every step."""
        now = time.monotonic()
        passed, self.last_step = min(0.1, now - self.last_step), now
        self.strength += (strength - self.strength) * min(1, passed / self.EASE_SECONDS)
        if strength <= 0 and self.strength < 0.03:
            self.strength = 0.0
            self.sparks = []
            if not self.isHidden(): self.hide()
            return
        self.reach, self.above = round(reach), round(reach * self.ABOVE)
        # Sparks stay where they are while the jets move on
        for spark in self.sparks: spark[0] -= x - self.center
        self.center = x
        self.move_sparks(passed)
        depth = max(0, min(self.MAX_DEPTH, round(screen_bottom - edge)))
        self.setGeometry(round(x) - self.reach, round(edge) - self.above, 2 * self.reach, self.above + depth)
        if self.isHidden():
            self.show()
            self.raise_() # In front of the taskbar
        self.update()

    def move_sparks(self, passed):
        splash = self.splash()
        if splash > 0 and len(self.sparks) < self.MOST_SPARKS and random.random() < passed * 45 * splash:
            side = random.choice((-1, 1))
            self.sparks.append([side * self.reach * 0.1, 0, side * self.reach * random.uniform(0.8, 2.4) * (0.5 + splash / 2),
                                -self.reach * random.uniform(0.2, 0.95), random.uniform(0.35, 0.8)])
        for spark in self.sparks:
            spark[0] += spark[2] * passed
            spark[1] += spark[3] * passed
            spark[3] += self.reach * 3.2 * passed
            if spark[1] > 0: # Bounces off the edge
                spark[1], spark[3] = 0, -0.45 * abs(spark[3])
            spark[4] -= passed
        self.sparks = [spark for spark in self.sparks if spark[4] > 0]

    def splash(self):
        return max(0.0, (self.strength - self.SPLASH_FROM) / (1 - self.SPLASH_FROM))

    @staticmethod
    def faded(color, opacity):
        color = QColor(color)
        color.setAlphaF(max(0.0, min(1.0, opacity)))
        return color

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.translate(self.reach, self.above)
        now, splash = time.monotonic(), self.splash()
        flicker = 0.9 + 0.1 * math.sin(now * 37) * math.sin(now * 23)
        self.paint_glow(painter, flicker)
        if splash > 0:
            self.paint_tongues(painter, now, splash)
            self.paint_hot_spot(painter, splash * flicker)
            for x, y, _, _, left in self.sparks:
                size = (0.8 + 1.3 * min(1, left * 2)) * min(1, max(0.3, self.reach / 120))
                painter.setBrush(self.faded(self.middle, left * 2.5))
                painter.drawEllipse(QPointF(x, y - size), size * 1.5, size)
        painter.end()

    def paint_glow(self, painter, flicker):
        """Light on the taskbar, with a bright line along its edge."""
        width = self.reach * (0.35 + 0.6 * self.strength)
        light = self.strength ** 1.2 * flicker
        depth = self.height() - self.above
        for top, height, brightness in ((0, depth, 0.85), (-self.above, self.above, 0.3)):
            if not height: continue
            painter.save()
            painter.setClipRect(QRectF(-self.reach, top, 2 * self.reach, height))
            painter.scale(1, min(1, 1.3 * height / width)) # A wide, flat pool of light
            glow = QRadialGradient(QPointF(0, 0), width)
            glow.setColorAt(0, self.faded(self.middle, brightness * light))
            glow.setColorAt(0.4, self.faded(self.outer, 0.6 * brightness * light))
            glow.setColorAt(1, self.faded(self.outer, 0))
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(0, 0), width, width)
            painter.restore()
        line = QLinearGradient(-width, 0, width, 0)
        for at, color, opacity in ((0, self.outer, 0), (0.3, self.middle, 0.6), (0.5, self.core, 1), (0.7, self.middle, 0.6), (1, self.outer, 0)):
            line.setColorAt(at, self.faded(color, opacity * light))
        painter.setBrush(line)
        painter.drawRect(QRectF(-width, -1 if depth else -2, 2 * width, 2))

    def paint_tongues(self, painter, now, splash):
        """Flames that run outward along the edge and curl up at their tips."""
        for side in (-1, 1):
            for i in range(self.TONGUES):
                life = (now * (1.7 + 0.23 * i) + i * 0.37 + side * 0.19) % 1 # Each one runs out and starts again
                length = self.reach * (0.3 + 0.62 * splash) * (0.45 + 0.55 * life) * (0.75 + 0.25 * math.sin(i * 2.4 + side))
                thick = self.above * (0.2 + 0.25 * splash) * (1 - 0.6 * life)
                curl = self.above * (0.15 + 0.5 * splash) * life * (0.6 + 0.4 * math.sin(i * 1.7 + now * 5))
                start = self.reach * 0.25 * life
                flame = QPainterPath(QPointF(side * start, 0))
                flame.cubicTo(QPointF(side * (start + length * 0.25), -thick * 1.3), QPointF(side * length * 0.7, -thick * 0.6),
                              QPointF(side * length, -curl))
                flame.cubicTo(QPointF(side * length * 0.8, -thick * 0.1), QPointF(side * length * 0.5, 0), QPointF(side * start, 0))
                heat = math.sin(math.pi * min(1, life + 0.25)) * (0.35 + 0.5 * splash)
                color = QLinearGradient(side * start, 0, side * length, 0)
                color.setColorAt(0, self.faded(self.core, heat))
                color.setColorAt(0.35, self.faded(self.middle, heat * 0.9))
                color.setColorAt(1, self.faded(self.outer, heat * 0.15))
                painter.setBrush(color)
                painter.drawPath(flame)

    def paint_hot_spot(self, painter, light):
        """Where the jets hit the edge."""
        width = self.reach * 0.36
        painter.save()
        painter.scale(1, 0.3)
        hot = QRadialGradient(QPointF(0, 0), width)
        hot.setColorAt(0, self.faded(self.core, light * 1.3))
        hot.setColorAt(0.35, self.faded(self.middle, light * 0.9))
        hot.setColorAt(1, self.faded(self.outer, 0))
        painter.setBrush(hot)
        painter.drawEllipse(QPointF(0, 0), width, width)
        painter.restore()
