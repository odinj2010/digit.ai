"""The portals through which a character leaves one side of the screens and comes in on the other."""
import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget


class Portal(QWidget):
    """A click-through window with a portal in it. At the left or right edge of a screen the edge
    cuts it in half, so it looks like a gate that stands across the way. Anywhere else it is whole
    and faces the viewer."""
    OPEN_SECONDS = 0.45
    NORMAL = ("#ffffff", "#ffd23f", "#ff5a1f") # Colors, if the character names none
    CLOSE_SECONDS = 0.35
    ROOM = 1.35          # Space around the ring for its glow and sparks
    RINGS = 4            # Waves that run into the middle
    STREAKS = 7
    SPARKS = 16
    PULSE_SECONDS = 0.6

    def __init__(self, colors):
        """colors: core, middle and edge, as for the jets."""
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.paint(colors)
        self.openness = 0.0  # 0 is closed and 1 is open
        self.inward = 1      # 1 at a left edge, -1 at a right one, and 0 for a whole portal
        self.pulsed = None   # When something went through it
        self.half_wide = self.half_tall = 1.0
        self.last_step = time.monotonic()

    def paint(self, colors):
        self.core, self.middle, self.outer = (QColor(color) for color in colors)

    def step(self, opens, edge=0, inward=1, floor=0, size=(1, 1)):
        """Call it on every step. opens: whether it should be open. edge: x of the screen's edge,
        or of the middle of a whole portal.
        floor: y of its lower end. size: half the ring's width and height.
        Returns True if it just appeared."""
        now = time.monotonic()
        passed, self.last_step = min(0.1, now - self.last_step), now
        change = passed / self.OPEN_SECONDS if opens else -passed / self.CLOSE_SECONDS
        self.openness = max(0.0, min(1.0, self.openness + change))
        if self.openness == 0:
            if not self.isHidden(): self.hide()
            return False
        if opens:
            self.inward, (self.half_wide, self.half_tall) = inward, size
            half, tall = math.ceil(self.half_wide * self.ROOM), math.ceil(2 * self.half_tall * self.ROOM)
            wide = half if inward else 2 * half
            self.setGeometry(round(edge) - {1: 0, -1: wide, 0: half}[inward], round(floor - self.half_tall - tall / 2), wide, tall)
        appears = self.isHidden()
        if appears: self.show()
        self.update()
        return appears

    def pulse(self):
        """A wave runs over the rim, because something just went through."""
        self.pulsed = time.monotonic()

    @staticmethod
    def faded(color, opacity):
        color = QColor(color)
        color.setAlphaF(max(0.0, min(1.0, opacity)))
        return color

    def grown(self):
        """The size of the ring right now. It opens a little too far and springs back."""
        left = 1 - self.openness
        return max(0.02, 1 - left ** 3 + 0.35 * left ** 2 * self.openness)

    def ring(self, radius, now):
        """The outline of the portal, or of a smaller copy, with waves in it."""
        path = QPainterPath()
        for i in range(49):
            angle = 2 * math.pi * i / 48
            wave = 1 + 0.025 * math.sin(angle * 5 + now * 7) + 0.018 * math.sin(angle * 9 - now * 11)
            point = QPointF(math.cos(angle) * self.half_wide * radius * wave, math.sin(angle) * self.half_tall * radius * wave)
            if i: path.lineTo(point)
            else: path.moveTo(point)
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        now, size = time.monotonic(), self.grown()
        light = min(1.0, self.openness * 2)
        pen = max(1.0, self.half_tall / 38)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate({1: 0, -1: self.width(), 0: self.width() / 2}[self.inward], self.height() / 2)
        painter.scale(self.inward or 1, 1)
        painter.setPen(Qt.PenStyle.NoPen)

        # The glow around it
        painter.save()
        painter.scale(self.half_wide / self.half_tall, 1)
        reach = self.half_tall * self.ROOM * size
        glow = QRadialGradient(QPointF(0, 0), reach)
        glow.setColorAt(0.6, self.faded(self.outer, 0.55 * light))
        glow.setColorAt(0.78, self.faded(self.outer, 0.3 * light))
        glow.setColorAt(1, self.faded(self.outer, 0))
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(0, 0), reach, reach)
        painter.restore()

        # The way through: dark in the middle, with waves and streaks that are drawn in
        ring = self.ring(size, now)
        painter.save()
        painter.setClipPath(ring)
        painter.save()
        painter.scale(self.half_wide / self.half_tall, 1)
        inside = QRadialGradient(QPointF(0, 0), self.half_tall * size)
        for at, share, alpha in ((0, 0.085, 245), (0.55, 0.23, 235)): # Almost black, with a little of the rim's color
            inside.setColorAt(at, QColor(*(round(share * part) for part in self.outer.getRgb()[:3]), round(alpha * light)))
        inside.setColorAt(1, self.faded(self.outer, 0.85 * light))
        painter.setBrush(inside)
        painter.drawEllipse(QPointF(0, 0), self.half_tall * size * 1.1, self.half_tall * size * 1.1)
        painter.restore()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(self.RINGS):
            life = (now * 0.7 + i / self.RINGS) % 1
            painter.setPen(QPen(self.faded(self.middle, 0.5 * math.sin(math.pi * life) * light), pen))
            painter.drawPath(self.ring(size * (1 - life), now + i))
        for i in range(self.STREAKS):
            radius = size * (0.25 + 0.65 * ((i * 0.618) % 1))
            box = QRectF(-self.half_wide * radius, -self.half_tall * radius, 2 * self.half_wide * radius, 2 * self.half_tall * radius)
            painter.setPen(QPen(self.faded(self.core, 0.5 * light), pen * 0.8, cap=Qt.PenCapStyle.RoundCap))
            painter.drawArc(box, round(16 * ((now * (200 - 110 * radius) + i * 137) % 360)), 16 * 34)
        painter.restore()

        # The burning rim
        for color, width, opacity in ((self.outer, 5, 0.55), (self.middle, 2.6, 0.9), (self.core, 1.1, 1)):
            painter.setPen(QPen(self.faded(color, opacity * light), pen * width, join=Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(ring)
        if self.pulsed is not None and now - self.pulsed < self.PULSE_SECONDS:
            life = (now - self.pulsed) / self.PULSE_SECONDS
            for radius, opacity in ((life, 0.9), (1 + 0.28 * life, 0.8)): # One wave inside, and one around it
                painter.setPen(QPen(self.faded(self.core, opacity * (1 - life) * light), pen * 2.5))
                painter.drawPath(self.ring(size * radius, now))
        painter.setPen(Qt.PenStyle.NoPen)
        for i in range(self.SPARKS):
            age = now * (1.1 + 0.05 * i) + i * 0.618
            life = age % 1
            angle = i * 2.4 + math.floor(age) * 1.7 + life * 0.9
            radius = size * (1 + 0.3 * life)
            dot = pen * 1.1 * (1 - 0.6 * life)
            painter.setBrush(self.faded(self.middle, (1 - life) * light))
            painter.drawEllipse(QPointF(math.cos(angle) * self.half_wide * radius, math.sin(angle) * self.half_tall * radius), dot, dot)
        painter.end()
