"""The book that Digit holds while it reads, with pages that fly by and letters that stream into its eyes."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget


class BookView(QWidget):
    """A click-through window in front of Digit. All lengths are parts of Digit's height."""
    OPEN_SECONDS = 0.35
    WIDE, TALL = 0.9, 0.8 # Of the window
    HALF, HIGH = 0.155, 0.17 # Of one cover
    FLIPS = 5.5 # Pages in a second
    COVERS = ("#7a2f3b", "#28527a", "#2f6b4f", "#6a4a86", "#8a5a2b")

    def __init__(self, glow):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.glow = QColor(glow)
        self.openness, self.opens, self.last_step = 0.0, True, time.monotonic()
        self.title, self.cover, self.letters = "", QColor(self.COVERS[0]), False
        self.part, self.words, self.stream, self.size_of_digit = 0.0, "", [], 300
        self.closing = None

    def begin(self, title, letters):
        """letters: whether they stream up into the eyes, which is for robots."""
        self.title, self.letters = title, letters
        self.cover = QColor(self.COVERS[sum(map(ord, title)) % len(self.COVERS)])
        self.part, self.words, self.opens = 0.0, "", True

    def set_title(self, title): self.title = title

    def show_progress(self, part, words):
        self.part = part
        if words: self.words = words

    def finish(self):
        """Claps shut and goes away."""
        self.opens = False
        self.closing = self.startTimer(33)

    def timerEvent(self, event):
        if event.timerId() != self.closing: return
        self.advance()
        if self.openness <= 0 or self.opens:
            self.killTimer(self.closing)
            self.closing = None
            if not self.opens: self.hide()

    def hold(self, x, y, digit_height, screen, hidden=False):
        """Call it on every step. (x, y): where the hands are on the screen."""
        self.size_of_digit = digit_height
        wide, tall = round(digit_height * self.WIDE), round(digit_height * self.TALL)
        self.setGeometry(round(x - wide / 2), round(y - tall * 0.62), wide, tall)
        self.advance()
        if hidden: self.hide()
        elif self.isHidden():
            self.show()
            self.raise_()

    def advance(self):
        now = time.monotonic()
        passed, self.last_step = min(0.1, now - self.last_step), now
        self.openness = max(0.0, min(1.0, self.openness + (passed if self.opens else -passed) / self.OPEN_SECONDS))
        if self.letters and self.opens and self.openness == 1 and self.size_of_digit > 80 and random.random() < passed * 26:
            source = self.words.replace(" ", "") or "input0123456789"
            self.stream.append((random.choice(source), now, random.uniform(-1, 1), random.uniform(0.6, 1.0)))
        self.stream = [s for s in self.stream if now - s[1] < s[3]]
        self.update()

    @staticmethod
    def faded(color, opacity):
        color = QColor(color)
        color.setAlphaF(max(0.0, min(1.0, opacity)))
        return color

    def leaf(self, side, lift, wide, high):
        """A page or cover seen from its back. side: -1 or 1. lift: 0 lies open, 1 stands up to the viewer's side."""
        width, rise = wide * math.cos(lift * math.pi / 2), high * 0.16 * math.sin(lift * math.pi / 2)
        path = QPainterPath(QPointF(0, -high / 2))
        path.quadTo(QPointF(side * width * 0.5, -high / 2 - high * 0.08 - rise), QPointF(side * width, -high / 2 - rise * 0.6 + high * 0.03))
        path.lineTo(QPointF(side * width, high / 2 - rise * 0.6 + high * 0.03))
        path.quadTo(QPointF(side * width * 0.5, high / 2 - high * 0.08 - rise), QPointF(0, high / 2))
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        now, size, o = time.monotonic(), self.size_of_digit, self.openness
        if o <= 0: return
        ease = o * o * (3 - 2 * o)
        half, high = size * self.HALF, size * self.HIGH
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(min(1.0, o * 2.5))
        painter.translate(self.width() / 2, self.height() * 0.62)
        painter.rotate(1.2 * math.sin(now * 2.1))
        painter.setPen(Qt.PenStyle.NoPen)

        # The light that falls out of the open book onto Digit
        light = QRadialGradient(QPointF(0, -high * 0.45), size * 0.24)
        light.setColorAt(0, self.faded(self.glow, 0.34 * ease))
        light.setColorAt(1, self.faded(self.glow, 0))
        painter.setBrush(light)
        painter.drawEllipse(QPointF(0, -high * 0.45), size * 0.24, size * 0.24)

        # The pages stick out behind the covers, and some fly by
        paper, edge = QColor("#fbf5e4"), QPen(QColor(120, 100, 70, 130), max(0.5, size / 500))
        painter.setPen(edge)
        painter.setBrush(paper)
        for side in (-1, 1):
            painter.save()
            painter.translate(0, -high * 0.06)
            painter.drawPath(self.leaf(side, 1 - ease, half * 0.96, high * 0.99))
            painter.restore()
        if self.opens:
            for i in range(3):
                turn = (now * self.FLIPS + i / 3) % 1 # From one side to the other
                angle = 1 - abs(2 * turn - 1)
                painter.save()
                painter.translate(0, -high * (0.06 + 0.24 * angle))
                painter.setBrush(paper.darker(100 + round(8 * angle)))
                painter.drawPath(self.leaf(1 if turn < 0.5 else -1, angle, half * 0.94, high * 0.97))
                painter.restore()

        # The covers, which face the user
        painter.setPen(QPen(self.cover.darker(150), max(0.6, size / 260)))
        for side in (-1, 1):
            painter.setBrush(self.cover if side < 0 else self.cover.darker(108))
            painter.drawPath(self.leaf(side, 1 - ease, half, high))
        painter.setBrush(self.cover.darker(135))
        spine = max(1.5, size * 0.012)
        painter.drawRoundedRect(QRectF(-spine, -high / 2, 2 * spine, high), spine / 2, spine / 2)
        if size >= 150 and ease > 0.9: # The title on the front, which is on the left from here
            font = QFont("Georgia")
            font.setBold(True)
            for pixels in range(max(6, round(size * 0.024)), 4, -1): # As small as the longest word needs
                font.setPixelSize(pixels)
                if max((QFontMetricsF(font).horizontalAdvance(word) for word in self.title[:48].split()), default=0) < half * 0.76: break
            painter.setFont(font)
            painter.setPen(QColor("#f3dfa6"))
            painter.drawText(QRectF(-half * 0.92, -high * 0.36, half * 0.8, high * 0.62), Qt.AlignmentFlag.AlignCenter.value | Qt.TextFlag.TextWordWrap.value, self.title[:48])
            # How far it is
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.faded(QColor("#f3dfa6"), 0.3))
            bar = QRectF(half * 0.18, high * 0.2, half * 0.62, max(1.5, size * 0.008))
            painter.drawRoundedRect(bar, 1, 1)
            painter.setBrush(self.glow)
            painter.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * self.part, bar.height()), 1, 1)

        # The words go in through the eyes
        font = QFont("Consolas")
        font.setBold(True)
        for letter, born, spot, seconds in self.stream:
            k = min(1.0, (now - born) / seconds)
            font.setPixelSize(max(5, round(size * 0.036 * (1.15 - 0.5 * k))))
            painter.setFont(font)
            painter.setPen(self.faded(self.glow.lighter(125), math.sin(math.pi * min(1, k * 1.05)) * 0.95))
            x = spot * half * 0.9 * (1 - k) ** 1.4 + math.sin(now * 5 + spot * 9) * size * 0.008
            painter.drawText(QPointF(x, -high * 0.55 - k * size * 0.27), letter)
