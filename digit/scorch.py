"""The burn mark that boot jets leave where a character lands."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget


class ScorchMark(QWidget):
    """A small click-through window on the edge of the taskbar, or of the screen if the
    taskbar is hidden. It follows the edge, and goes away if the taskbar does."""
    closed = pyqtSignal()
    STEP_MS = 33
    PAINT_STEPS = 3      # Repaints on every third step, but moves on each
    ABOVE = 46           # Pixels above the edge, for the smoke
    BAR_DEPTH = 20       # How far the mark reaches down a taskbar
    FLOOR_DEPTH = 9      # Its height on the bottom of the screen, where nothing fits below
    GLOW_SECONDS = 3.0
    SMOKE_SECONDS = 2.0

    def __init__(self, x, half_width, find_edge, screen_bottom, seconds=7, glow="#ff8a2b", grow_seconds=0, scale=1):
        """x: the middle of the mark. find_edge: returns where the edge is right now.
        grow_seconds: how long the mark takes to appear. scale: less than 1 for a small character."""
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.x_middle = x
        self.scale = scale
        self.above = max(8, round(self.ABOVE * scale))
        self.bar_depth = max(5, round(self.BAR_DEPTH * scale))
        self.floor_depth = max(3, round(self.FLOOR_DEPTH * scale))
        self.grow_seconds = grow_seconds
        self.find_edge = find_edge
        self.screen_bottom = screen_bottom
        self.edge = find_edge()
        self.on_taskbar = self.edge < screen_bottom
        self.seconds = seconds
        self.glow = QColor(glow)
        self.half_width = half_width
        self.steps = 0
        self.made = self.started = time.monotonic()
        depth = self.bar_depth if self.on_taskbar else 0
        self.setGeometry(round(x - half_width * 1.5), self.edge - self.above, round(half_width * 3), self.above + depth)
        self.shape = self.make_shape()
        self.embers = [(random.uniform(-0.9, 0.9), random.uniform(0.1, 0.8), random.uniform(0.8, 1.7), random.random())
                       for _ in range(16)]
        self.puffs = [(random.uniform(-0.8, 0.8), random.uniform(0, 0.5), random.uniform(-9, 9)) for _ in range(8)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(self.STEP_MS)

    def make_shape(self):
        """A ragged half circle that hangs from the taskbar's edge, or lies on the floor."""
        depth = 0.85 * self.bar_depth if self.on_taskbar else -self.floor_depth
        path = QPainterPath(QPointF(-self.half_width, 0))
        points = 26
        for i in range(1, points):
            angle = math.pi * i / points
            ragged = random.uniform(0.72, 1.0)
            path.lineTo(-math.cos(angle) * self.half_width * (0.9 + ragged / 10), math.sin(angle) ** 0.7 * depth * ragged)
        path.lineTo(self.half_width, 0)
        path.closeSubpath()
        return path

    def age(self):
        return time.monotonic() - self.started

    def keep_hot(self):
        """Call it while the jets are still on the mark. It cools down and smokes from then on."""
        self.started = time.monotonic()

    def step(self):
        self.steps += 1
        edge = self.find_edge()
        floor_gone = edge != self.edge and not (self.on_taskbar and edge < self.screen_bottom)
        if self.age() >= self.seconds or floor_gone:
            self.close()
            return
        if edge != self.edge:
            self.edge = edge
            self.move(self.x(), edge - self.above)
        if self.steps % self.PAINT_STEPS == 0:
            self.update()

    def closeEvent(self, event):
        self.timer.stop()
        self.closed.emit()
        super().closeEvent(event)

    def paintEvent(self, event):
        age = self.age()
        heat = max(0.0, 1 - age / self.GLOW_SECONDS)
        fade = min(1.0, max(0.0, self.seconds - age) / 2)
        if self.grow_seconds: fade *= min(1.0, (time.monotonic() - self.made) / self.grow_seconds)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.translate(self.width() / 2, self.above)

        painter.setOpacity(fade)
        depth = self.shape.boundingRect().height()
        soot = QRadialGradient(QPointF(0, 0), self.half_width)
        soot.setColorAt(0, QColor(8, 6, 5, 235))
        soot.setColorAt(0.7, QColor(26, 20, 17, 215))
        soot.setColorAt(1, QColor(60, 52, 46, 170))
        painter.setBrush(soot)
        painter.setPen(QPen(QColor(168, 156, 145, 150), max(0.6, 1.6 * self.scale))) # Ash, so it also shows on a dark taskbar
        painter.drawPath(self.shape)
        painter.setPen(Qt.PenStyle.NoPen)

        if heat > 0:
            hot = QRadialGradient(QPointF(0, 0), self.half_width * (0.35 + 0.65 * heat))
            for at, alpha in ((0, 255), (0.45, 190), (1, 0)):
                color = QColor("#fff1c4") if at == 0 and heat > 0.6 else QColor(self.glow)
                color.setAlphaF(alpha / 255 * heat ** 0.8)
                hot.setColorAt(at, color)
            painter.setBrush(hot)
            painter.drawPath(self.shape)
        down = 1 if self.on_taskbar else -1
        for x, y, size, phase in self.embers:
            ember = max(0.0, 1 - age / (self.GLOW_SECONDS * (1 + phase)))
            if ember > 0 and self.shape.contains(QPointF(x * self.half_width, y * depth * down)):
                color = QColor(self.glow)
                color.setAlphaF(ember * (0.65 + 0.35 * math.sin(age * 9 + phase * 6)))
                painter.setBrush(color)
                painter.drawEllipse(QPointF(x * self.half_width, y * depth * down), size * self.scale, size * self.scale)

        for x, delay, drift in self.puffs:
            life = (age - delay) / (self.SMOKE_SECONDS - 0.5)
            if 0 < life < 1:
                radius = (4 + 9 * life) * self.scale
                center = QPointF(x * self.half_width + drift * self.scale * life, (-6 - (self.ABOVE - 20) * life) * self.scale)
                smoke = QRadialGradient(center, radius)
                smoke.setColorAt(0, QColor(150, 146, 142, round(150 * math.sin(math.pi * life))))
                smoke.setColorAt(1, QColor(150, 146, 142, 0))
                painter.setBrush(smoke)
                painter.drawEllipse(QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius))
        painter.end()
