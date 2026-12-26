"""What a bored Digit does to the desktop: it borrows icons, builds with them and draws on the wallpaper.

Nothing real is ever touched. Digit plays with pictures of the icons, in windows of its own that
clicks go through, while a piece of wallpaper hides each real icon. So there is nothing to restore:
when these windows close, also in a crash, everything is as it was, and a hidden icon still
opens when it is clicked. Never move the real icons instead.

A trick is a generator that yields once per step. Mischief runs it and handles everything that can
get in the way. To add one, write it, and add it to TRICKS, commands.py and the character's effects.json.
"""
import math
import random
import time

from PyQt6.QtCore import QObject, QPointF, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient, QTransform
from PyQt6.QtWidgets import QApplication, QWidget

import desktop_icons
import diary
import front

# Name: what Settings calls it
TRICKS = {
    "carry": "Pick up an icon and carry it around",
    "tower": "Stack icons into a wobbly tower",
    "cube": "Assimilate icons into a Borg cube",
    "juggle": "Juggle icons",
    "orbit": "Be a sun with icons as planets",
    "graffiti": "Write on the wallpaper with light",
    "crack": "Pretend to crack the screen",
    "slice": "Slice icons in two with its blade",
    "shoot": "Shoot at icons with its cannon",
    "carve": "Carve its name into the wallpaper",
}
NEEDS_ICONS = {"carry": 1, "tower": 2, "cube": 1, "juggle": 2, "orbit": 1, "slice": 1, "shoot": 1}
USES_WEAPONS = ("slice", "shoot", "carve") # Only for characters that have them
MOST_TARGETS = 5
# The setting, and how strongly a bored Digit feels like it
HOW_OFTEN = {"Never": 0.0, "Now and then": 0.5, "Often": 1.2, "All the time": 3.0}
DEFAULT_HOW_OFTEN = "Now and then"
MOST_ICONS = 12
WRITINGS = ["{pet} WAS HERE", "HELLO, WORLD", "NOT A BUG", "404: BOREDOM NOT FOUND", "I LIVE HERE NOW", "THIS SPACE FOR RENT",
            "SEND BATTERIES", "I DREW THIS", "{pet} + {user}", "HI, {user}"]
REPLIES = {
    "carry": ["I'll just borrow this. You weren't using it.", "This one looks heavy. Perfect."],
    "tower": ["Architecture time. What could go wrong?", "I'm building up. Please don't sneeze."],
    "cube": ["We are the Borg. Your icons will be assimilated. Resistance is futile. Also adorable.",
             "Your icons will be added to our collective. Don't worry, I give them back."],
    "juggle": ["Watch this! I've never dropped a file. These are icons, so no promises.", "Step right up!"],
    "orbit": ["Fine, I'm the center of the universe now.", "Gravity is on. By me."],
    "graffiti": ["It's not vandalism, it's a signature.", "Your wallpaper needed a little something."],
    "slice": ["Fresh icon, finely sliced. I fix them afterwards, promise.", "Hold still, little icon."],
    "shoot": ["Target practice! They respawn, I checked.", "Incoming! Don't worry, they're only copies."],
    "carve": ["Every artist signs their work.", "This wallpaper is about to become a collector's item."],
    "crack": ["Oops.", "Let me test how strong this glass is."],
}


class Layer(QWidget):
    """A click-through window, either in front of everything or just above the wallpaper."""
    is_part_of_digit = True # For front.py, also when it can be clicked

    def __init__(self, on_top):
        level = Qt.WindowType.WindowStaysOnTopHint if on_top else Qt.WindowType.WindowStaysOnBottomHint
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | level
                         | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

    def setVisible(self, visible):
        super().setVisible(visible)
        if visible: front.keep(moved=True) # Or it would come up in front of the menu

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        try:
            self.draw(painter)
        except Exception as e: # An error that leaves a paintEvent would close Digit
            print(f"Mischief Drawing Error: {e}")
        finally:
            painter.end()

    def draw(self, painter):
        raise NotImplementedError


class Cover(Layer):
    """A piece of wallpaper in front of a borrowed icon, with a note on it."""

    def __init__(self, area, picture, color):
        super().__init__(on_top=False)
        self.picture, self.color = QPixmap.fromImage(picture), color
        self.setGeometry(area)

    def draw(self, painter):
        painter.drawPixmap(self.rect(), self.picture)
        # A dashed outline shows that something belongs here
        size = min(self.width(), self.height())
        box = QRectF(self.width() * 0.5 - size * 0.27, size * 0.08, size * 0.54, size * 0.54)
        color = QColor(self.color)
        color.setAlpha(120)
        painter.setPen(QPen(color, 1.3, Qt.PenStyle.DashLine))
        painter.setBrush(QColor(0, 0, 0, 30))
        painter.drawRoundedRect(box, 6, 6)
        font = QFont("Segoe UI")
        font.setPixelSize(max(8, round(size * 0.11)))
        painter.setFont(font)
        words = QRectF(0, box.bottom() + 3, self.width(), size * 0.32)
        for shift, ink in ((1, QColor(0, 0, 0, 170)), (0, QColor(255, 255, 255, 235))):
            painter.setPen(ink)
            painter.drawText(words.translated(shift, shift), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, "borrowed.\nback soon")


class Toy(Layer):
    """A picture of an icon that can fly, spin and fall. x and y are its middle."""

    def __init__(self, picture, size, home, color):
        super().__init__(on_top=True)
        self.picture, self.size_now, self.color = picture, size, QColor(color)
        self.home = home
        self.x_at, self.y_at = home
        self.speed_x = self.speed_y = self.spin = self.angle = 0.0
        self.scale = self.light = 1.0
        self.glow = 0.0
        self.goal = None # (x, y), or a function that gives it. None is free fall
        self.pull = 9.0 # How quickly it gets there
        self.floor = None # Free fall ends here
        self.resting = False
        self.shown = None
        side = math.ceil(size * 1.9)
        self.setFixedSize(side, side)
        self.move_there()

    def move_there(self):
        self.move(round(self.x_at - self.width() / 2), round(self.y_at - self.height() / 2))
        looks = (round(self.angle), round(self.scale, 2), round(self.glow, 2), round(self.light, 2))
        if looks != self.shown: # Moving alone needs no new picture
            self.shown = looks
            self.update()

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        if self.glow > 0.02:
            reach = self.width() / 2
            halo = QRadialGradient(QPointF(0, 0), reach)
            for at, strength in ((0, 0.55), (0.55, 0.4), (1, 0)):
                color = QColor(self.color)
                color.setAlphaF(strength * min(1, self.glow))
                halo.setColorAt(at, color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(QPointF(0, 0), reach, reach)
        painter.rotate(self.angle)
        side = self.size_now * self.scale
        painter.setOpacity(self.light)
        painter.drawPixmap(QRectF(-side / 2, -side / 2, side, side), self.picture, QRectF(self.picture.rect()))

    def step(self, seconds):
        if self.goal is not None:
            x, y = self.goal() if callable(self.goal) else self.goal
            # A spring that stops without swinging
            for _ in range(2):
                half = seconds / 2
                self.speed_x += (self.pull ** 2 * (x - self.x_at) - 2 * self.pull * self.speed_x) * half
                self.speed_y += (self.pull ** 2 * (y - self.y_at) - 2 * self.pull * self.speed_y) * half
                self.x_at += self.speed_x * half
                self.y_at += self.speed_y * half
            self.angle += self.spin * seconds
        elif not self.resting:
            self.speed_y += 1500 * seconds
            self.x_at += self.speed_x * seconds
            self.y_at += self.speed_y * seconds
            self.angle += self.spin * seconds
            if self.floor is not None and self.y_at > self.floor - self.size_now / 2:
                self.y_at = self.floor - self.size_now / 2
                self.speed_y *= -0.42
                self.speed_x *= 0.6
                self.spin *= 0.5
                if abs(self.speed_y) < 60:
                    self.speed_x = self.speed_y = self.spin = 0
                    self.resting = True
        self.move_there()

    def fly_to(self, goal, pull=9.0):
        self.goal, self.pull, self.resting = goal, pull, False

    def let_go(self, floor, speed_x=0.0, speed_y=0.0, spin=0.0):
        self.goal, self.floor, self.resting = None, floor, False
        self.speed_x, self.speed_y, self.spin = speed_x, speed_y, spin

    def straighten(self):
        self.spin = 0
        self.angle = (self.angle + 180) % 360 - 180

    def is_near(self, x, y, room=4):
        return math.hypot(x - self.x_at, y - self.y_at) < room


class Shards(Layer):
    """An icon that bursts into little squares and comes back together."""
    ROWS = 5

    def __init__(self, toy, lean):
        super().__init__(on_top=True)
        self.toy, self.picture, self.size_now, self.color = toy, toy.picture, toy.size_now, QColor(toy.color)
        self.away = 0.0 # 0 is whole
        self.pieces = []
        for number in range(self.ROWS ** 2):
            x, y = number % self.ROWS - self.ROWS // 2, number // self.ROWS - self.ROWS // 2
            self.pieces.append((x, y, x * random.uniform(0.3, 0.9) + lean * random.uniform(0.3, 2.2), y * random.uniform(0.3, 0.9) + random.uniform(-0.9, 0.4), random.uniform(-260, 260)))
        side = math.ceil(self.size_now * 6)
        self.setFixedSize(side, side)
        self.move(round(toy.x_at - side / 2), round(toy.y_at - side / 2))

    def step(self, seconds):
        self.update()

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        side, cut = self.size_now / self.ROWS, self.picture.width() / self.ROWS
        out = self.away
        for x, y, far_x, far_y, turn in self.pieces:
            painter.save()
            painter.translate((x + far_x * out * 2.2) * side, (y + far_y * out * 2.2 + 1.6 * out * out) * side)
            painter.rotate(turn * out)
            small = 1 - 0.35 * out
            painter.drawPixmap(QRectF(-side * small / 2, -side * small / 2, side * small + 0.4, side * small + 0.4), self.picture,
                               QRectF((x + self.ROWS // 2) * cut, (y + self.ROWS // 2) * cut, cut, cut))
            painter.restore()


class Cube(Layer):
    """A turning cube with icons on its sides, in the style of a certain collective."""
    GREEN = QColor("#5dff6e")
    SIDES = [((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)), ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
             ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 1, 0), (1, 0, 0), (0, 0, -1))]

    def __init__(self, x, y, side, pictures):
        super().__init__(on_top=True)
        self.x_at, self.y_at, self.side = x, y, side
        self.pictures = pictures
        self.rows = 3
        self.tiles = [(n % 6, n // 6 % 3, n // 18) for n in range(54)]
        random.shuffle(self.tiles)
        self.filled = {} # Tile: picture
        self.turn, self.tilt = 0.5, -0.45
        self.power, self.swell = 0.0, 1.0
        self.words = ""
        wide, tall = math.ceil(side * 2.6), math.ceil(side * 2.35)
        self.setFixedSize(wide, tall)

    def add(self, number, tiles):
        for _ in range(min(tiles, len(self.tiles))):
            self.filled[self.tiles.pop()] = self.pictures[number]

    def step(self, seconds):
        self.turn += seconds * 0.8
        self.move(round(self.x_at - self.width() / 2), round(self.y_at - self.height() / 2))
        self.update()

    def flat(self, point):
        x, y, z = point
        cos, sin = math.cos(self.turn), math.sin(self.turn)
        x, z = x * cos + z * sin, z * cos - x * sin
        cos, sin = math.cos(self.tilt), math.sin(self.tilt)
        return x, y * cos + z * sin, z * cos - y * sin

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        reach = self.width() / 2
        glow = QRadialGradient(QPointF(0, 0), reach)
        for at, strength in ((0, 0.6), (0.5, 0.35), (1, 0)):
            color = QColor(self.GREEN)
            color.setAlphaF(strength * min(1, self.power))
            glow.setColorAt(at, color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(0, 0), reach, reach)
        half, cell = self.side / 2 * self.swell, 2 / self.rows
        for side, (normal, right, down) in enumerate(self.SIDES):
            facing = self.flat(normal)[2]
            if facing <= 0.02: continue
            r, d, n = (self.flat(v) for v in (right, down, normal))
            painter.save()
            # From the side's own square, -1 to 1, to the window
            painter.setTransform(QTransform(r[0] * half, r[1] * half, d[0] * half, d[1] * half, n[0] * half, n[1] * half), True)
            has_tiles = [tile for tile in self.filled if tile[0] == side]
            if len(self.filled) > 30: painter.fillRect(QRectF(-1, -1, 2, 2), QColor(8, 20, 12, 245))
            for tile in has_tiles:
                box = QRectF(-1 + tile[1] * cell, -1 + tile[2] * cell, cell, cell)
                painter.fillRect(box, QColor(10, 26, 16, 240))
                picture = self.filled[tile]
                painter.drawPixmap(box.adjusted(0.09, 0.09, -0.09, -0.09), picture, QRectF(picture.rect()))
                painter.fillRect(box, QColor(0, 0, 0, round(130 * (1 - facing))))
                line = QColor(self.GREEN)
                line.setAlphaF(0.35 + 0.5 * min(1, self.power))
                painter.setPen(QPen(line, 0.03))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(box)
            painter.restore()
        if self.words:
            font = QFont("Consolas")
            font.setStyleHint(QFont.StyleHint.Monospace)
            font.setBold(True)
            font.setPixelSize(max(9, round(self.side * 0.13)))
            painter.setFont(font)
            area = QRectF(-self.width() / 2, self.height() / 2 - font.pixelSize() * 1.6, self.width(), font.pixelSize() * 1.5)
            for shift, ink in ((1, QColor(0, 0, 0, 200)), (0, self.GREEN)):
                painter.setPen(ink)
                painter.drawText(area.translated(shift, shift), Qt.AlignmentFlag.AlignCenter, self.words)


class Writing(Layer):
    """Letters of light on the wallpaper, drawn as with a pen."""

    def __init__(self, words, middle_x, top, size, widest, color, carved=False):
        super().__init__(on_top=False)
        self.carved = carved # Cut into the wallpaper instead of written with light
        font = QFont("Segoe Print")
        font.setStyleHint(QFont.StyleHint.Cursive)
        font.setBold(True)
        font.setPixelSize(size)
        wide = QFontMetricsF(font).horizontalAdvance(words)
        if wide > widest:
            font.setPixelSize(max(8, int(size * widest / wide)))
        measure = QFontMetricsF(font)
        room = font.pixelSize()
        self.color = QColor(color)
        self.lines = [] # Outlines, from left to right
        path = QPainterPath()
        path.addText(QPointF(room, room * 0.6 + measure.ascent()), font, words)
        for shape in path.toSubpathPolygons():
            self.lines.append(shape)
        self.lines.sort(key=lambda shape: shape.boundingRect().left())
        self.lengths = [sum(math.hypot(b.x() - a.x(), b.y() - a.y()) for a, b in zip(list(line), list(line)[1:])) for line in self.lines]
        self.whole = path
        self.done = 0.0 # 0 to 1
        self.light = 1.0
        self.pen = QPointF(room, room)
        self.setFixedSize(math.ceil(measure.horizontalAdvance(words) + 2 * room), math.ceil(measure.height() + 1.2 * room))
        self.move(round(middle_x - self.width() / 2), round(top))

    def draw(self, painter):
        left = sum(self.lengths) * self.done
        path = QPainterPath()
        for line, length in zip(self.lines, self.lengths):
            if left <= 0: break
            points = list(line)
            if length <= left:
                path.addPolygon(line)
            else:
                part = [points[0]]
                for a, b in zip(points, points[1:]):
                    if left <= 0: break
                    part.append(b)
                    left -= math.hypot(b.x() - a.x(), b.y() - a.y())
                path.addPolygon(QPolygonF(part))
                self.pen = part[-1]
                break
            left -= length
        if self.carved:
            self.draw_cut(painter, path)
            return
        for width, strength in ((9, 0.16), (5, 0.35), (2, 1)):
            color = QColor(self.color if width > 2 else "#ffffff")
            color.setAlphaF(strength * self.light)
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
        if self.done >= 1:
            fill = QColor(self.color)
            fill.setAlphaF(0.4 * self.light)
            painter.fillPath(self.whole, fill)


    def draw_cut(self, painter, path):
        """A groove with a bright lower rim, still hot where the blade is."""
        thick = max(2.0, self.height() * 0.022)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for shift, width, color in ((thick * 0.55, thick, QColor(255, 255, 255, round(120 * self.light))), (0, thick * 1.25, QColor(12, 14, 20, round(215 * self.light)))):
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path.translated(shift, shift))
        if 0 < self.done < 1:
            heat = QRadialGradient(self.pen, thick * 7)
            for at, color, alpha in ((0, "#ffffff", 1), (0.25, "#ffd98a", 0.9), (1, "#ff8a2b", 0)):
                color = QColor(color)
                color.setAlphaF(alpha * self.light)
                heat.setColorAt(at, color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(heat)
            painter.drawEllipse(self.pen, thick * 7, thick * 7)
            painter.setPen(QPen(QColor("#ffe2a8"), max(1.0, thick * 0.4)))
            for _ in range(5):
                angle, far = random.uniform(0, 2 * math.pi), thick * random.uniform(4, 11)
                way = QPointF(math.cos(angle), math.sin(angle))
                painter.drawLine(self.pen + way * far * 0.6, self.pen + way * far)


class Crack(Layer):
    """A crack in the glass, which isn't one."""

    def __init__(self, x, y, size, color):
        super().__init__(on_top=False)
        self.color, self.grown, self.healed, self.words = QColor(color), 0.0, 0.0, ""
        self.setFixedSize(size, size)
        self.move(round(x - size / 2), round(y - size / 2))
        self.rays = []
        count = random.randint(9, 13)
        for i in range(count):
            angle = 2 * math.pi * (i + random.uniform(-0.3, 0.3)) / count
            far, ray = random.uniform(0.55, 0.95) * size / 2, [QPointF(0, 0)]
            for part in range(1, 7):
                angle += random.uniform(-0.16, 0.16)
                ray.append(QPointF(math.cos(angle) * far * part / 6, math.sin(angle) * far * part / 6))
            self.rays.append(ray)
        # Pieces of rings between neighboring rays
        self.rings = [(i, part) for i in range(count) for part in (1, 2, 4) if random.random() < 0.6]

    def draw(self, painter):
        size = self.width()
        painter.translate(size / 2, size / 2)
        light = 1 - self.healed
        shown = self.grown * 6
        lines = QPainterPath()
        for ray in self.rays:
            lines.moveTo(ray[0])
            for part in range(1, 7):
                if shown >= part: lines.lineTo(ray[part])
        for i, part in self.rings:
            if shown >= part:
                lines.moveTo(self.rays[i][part])
                lines.lineTo(self.rays[(i + 1) % len(self.rays)][part])
        for width, color, shift in ((3.2, QColor(0, 0, 0, round(110 * light)), 1.2), (1.4, QColor(235, 245, 255, round(230 * light)), 0)):
            painter.setPen(QPen(color, width))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(lines.translated(shift, shift))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, round(90 * light)))
        painter.drawEllipse(QPointF(0, 0), size * 0.02, size * 0.02)
        if 0 < self.healed < 1: # A ring of light mends it from the outside
            color = QColor(self.color)
            color.setAlphaF(0.8)
            painter.setPen(QPen(color, 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(0, 0), size * 0.47 * (1 - self.healed), size * 0.47 * (1 - self.healed))


class Mischief(QObject):
    STEP_MS = 33
    CHECK_SECONDS = 0.4 # Between looks for windows in front of the borrowed icons
    LONGEST = 75 # Seconds that a trick may take

    was_stopped = False

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.toys, self.covers, self.scenery = [], [], []
        self.script = None
        self.going_home = False
        self.stays_up = False # Digit keeps hovering
        self.scans = 0 # Where Digit's scanning beam points
        self.last_trick = None
        self.waiting = None # (trick, since when) until Digit gets to the screen with the icons
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)

    # --- What the rest of Digit uses ---

    @property
    def is_active(self):
        return self.script is not None or self.waiting is not None

    def options(self):
        return self.pet.body.effects["mischief"] if self.pet.has_effect("mischief") else {}

    def allowed(self):
        """The tricks that are on in Settings and that this character can do."""
        off = self.pet.config.get("mischief_off", [])
        return [name for name in self.options().get("tricks", []) if name in TRICKS and name not in off and (name not in USES_WEAPONS or self.pet.has_effect("weapons"))]

    def playfulness(self):
        return HOW_OFTEN.get(self.pet.config.get("mischief", DEFAULT_HOW_OFTEN), 0.0) if self.allowed() else 0.0

    def start(self, name="any", asked=False):
        """Returns "" if Digit starts, or else why it can't."""
        pet = self.pet
        if not self.options().get("tricks"): return "This body isn't made for that."
        if self.is_active or pet.weapons.is_active: return "I'm already at it!"
        if desktop_icons.mouse_pressed(): return "Not while you're holding the mouse button."
        if not pet.is_steady() or pet.is_sleeping or pet.is_dragged or pet.wrap: return "I can't do that one right now."
        choices = self.allowed() if name == "any" else [name] if name in self.options()["tricks"] else []
        if not choices: return "All my tricks are off. You can turn them on in Settings, under Play."
        icons = self.free_icons()
        here = [icon for icon in icons if icon[1].screen is pet.current_screen()]
        possible = [c for c in choices if len(here) >= NEEDS_ICONS.get(c, 0) and (c in NEEDS_ICONS or self.free_space())]
        if not possible:
            elsewhere = [icon[1] for icon in icons if icon[1].screen is not pet.current_screen()]
            if asked and elsewhere and pet.travel(elsewhere[0]):
                self.waiting = (name, time.monotonic())
                self.timer.start(self.STEP_MS)
                return ""
            return "I'd need to see your desktop for that. There are windows in front of it."
        fresh = [c for c in possible if c != self.last_trick] or possible
        self.last_trick = trick = random.choices(fresh, [pet.core.fondness(c) for c in fresh])[0] # More of what the user enjoys
        pet.forget_way()
        pet.is_walking = False
        pet.pause_timer.stop()
        self.screen, self.place = pet.current_screen(), pet.place()
        self.area = self.screen.geometry()
        self.color = self.options().get("colors", ["#ffffff", "#ffd23f"])[1]
        self.all_icons, self.wallpaper = here, None
        if trick in NEEDS_ICONS: # Before Digit stands in front of them
            most = max(NEEDS_ICONS[trick], min(MOST_ICONS, int(pet.config.get("mischief_icons", 6))))
            count = 1 if trick == "carry" else random.randint(1, min(len(here), most, MOST_TARGETS)) if trick in USES_WEAPONS else random.randint(min(len(here), max(2, most // 2)), min(len(here), most))
            self.chosen = self.prepare(random.sample(here, max(1, count)))
            if len(self.chosen) < min(NEEDS_ICONS[trick], len(here)):
                self.end_now()
                return "I couldn't get a good grip on your icons."
        self.asked, self.began, self.last_step = asked, time.monotonic(), time.monotonic()
        self.next_check = self.began + self.CHECK_SECONDS
        self.mouse_was_down = self.was_stopped = False
        self.script = getattr(self, f"do_{trick}")()
        self.timer.start(self.STEP_MS)
        print(f"Mischief: {trick}")
        return ""

    def put_back(self):
        """Everything flies home, right now but nicely."""
        if self.waiting: # Still on the way to the icons
            self.end_now()
            return
        if self.script is None or self.going_home: return
        self.script = self.go_home(quick=True)
        self.going_home = self.was_stopped = True

    def write_down(self):
        """A trick went well, so it goes in the diary."""
        if self.last_trick in diary.TRICKS: self.pet.core.diary.note("trick", diary.TRICKS[self.last_trick])

    def end_now(self):
        """Everything is gone at once, and the desktop is as it always was."""
        self.timer.stop()
        for window in self.toys + self.covers + self.scenery:
            window.close()
            window.deleteLater()
        self.toys, self.covers, self.scenery, self.all_icons, self.chosen = [], [], [], [], []
        self.pet.weapons.aim(None)
        self.pet.weapons.put_away()
        self.wallpaper = self.script = self.waiting = None
        self.going_home, self.scans = False, 0
        if self.stays_up:
            self.stays_up = False
            self.pet.stop_hovering()

    # --- Each step ---

    def step(self):
        try:
            if self.waiting:
                self.wait_for_arrival()
                return
            now = time.monotonic()
            self.seconds, self.last_step = min(0.06, now - self.last_step), now
            if self.is_disturbed(now): self.put_back()
            if self.pet.current_screen() is not self.screen and not self.going_home and not self.pet.is_dragged: self.put_back()
            if self.stays_up and self.pet.hover_timer.isActive(): self.pet.hover_timer.start(3000)
            next(self.script)
            for thing in self.toys + [s for s in self.scenery if isinstance(s, (Cube, Toy, Shards))]: thing.step(self.seconds)
        except StopIteration:
            if not self.was_stopped: self.write_down()
            self.end_now()
        except Exception as e:
            print(f"Mischief Error: {type(e).__name__}: {e}")
            self.end_now()

    def wait_for_arrival(self):
        name, since = self.waiting
        pet = self.pet
        if pet.is_steady() and pet.walk_goal is None and time.monotonic() - since > 0.5:
            self.waiting = None
            self.timer.stop()
            self.start(name, asked=True) # No second trip: asked again only if still elsewhere
            if self.waiting: self.end_now()
        elif time.monotonic() - since > 40 or pet.is_dragged or pet.is_sleeping:
            self.end_now()

    def is_disturbed(self, now):
        """True if the user needs the desktop, or Digit."""
        pet = self.pet
        if self.going_home: return False
        if pet.is_dragged or pet.is_sleeping or not self.options() or now - self.began > self.LONGEST: return True
        down = desktop_icons.mouse_pressed()
        clicked, self.mouse_was_down = down and not self.mouse_was_down, down
        # A click on this screen, but not on Digit or its chat
        if clicked and QApplication.screenAt(pet.cursor().pos()) is self.screen and isinstance(QApplication.widgetAt(pet.cursor().pos()), (type(None), Layer)): return True
        if not self.asked and pet.typing.watch.is_typing and self.user_is_here(): return True
        if now >= self.next_check:
            self.next_check = now + self.CHECK_SECONDS
            windows = desktop_icons.windows_above()
            for window in self.covers + [s for s in self.scenery if isinstance(s, (Writing, Crack))]:
                if desktop_icons.is_covered(*self.real_box(window.geometry()), windows): return True
        return False

    def user_is_here(self):
        """Whether the window the user types in may be on Digit's screen."""
        import typing_sense
        found = typing_sense.active_window()
        if not found: return True
        return self.place.contains((found[0] + found[2]) / 2, (found[1] + found[3]) / 2)

    # --- Icons and places ---

    def real_box(self, box):
        left, top = self.place.to_real(box.x(), box.y())
        return left, top, left + box.width() * self.place.scale, top + box.height() * self.place.scale

    def free_icons(self):
        """(icon, screen, area in scaled pixels) of each icon that shows and has nothing in front of it."""
        icons = desktop_icons.find_icons()
        if not icons: return []
        places, windows, found = self.pet.places(), desktop_icons.windows_above(), []
        own = [w.geometry() for w in QApplication.topLevelWidgets() if w.isVisible() and not isinstance(w, Layer)]
        def home_of(icon):
            return next((p for p in places if p.contains(icon.left + icon.width / 2, icon.top + icon.height / 2)), None)
        for icon in icons:
            place = home_of(icon)
            if not place: continue
            desktop_icons.place_pictures([icon], lambda _: place.scale)
            left, top = place.to_scaled(icon.left, icon.top)
            right, bottom = place.to_scaled(icon.left + icon.width, icon.top + icon.height)
            area = QRect(math.floor(left), math.floor(top), math.ceil(right) - math.floor(left), math.ceil(bottom) - math.floor(top))
            if any(area.intersects(box) for box in own) or not place.screen.geometry().contains(area): continue
            if desktop_icons.is_covered(icon.left, icon.top, icon.left + icon.width, icon.top + icon.height, windows): continue
            found.append((icon, place, area))
        return found

    def free_space(self):
        """A box in the upper part of this screen where only the wallpaper and maybe icons show, or None."""
        place, windows = self.pet.place(), desktop_icons.windows_above()
        area = place.screen.geometry()
        wide, tall = area.width() * 0.42, area.height() * 0.34
        for _ in range(12):
            box = QRect(round(random.uniform(area.left() + 10, area.right() - wide - 10)),
                        round(area.top() + random.uniform(0.06, 0.4) * area.height()), round(wide), round(tall))
            left, top = place.to_real(box.x(), box.y())
            if not desktop_icons.is_covered(left, top, left + wide * place.scale, top + tall * place.scale, windows): return box
        return None

    def prepare(self, icons):
        """Takes pictures of the icons and of the wallpaper behind them. [(picture, size, middle, area, background)]"""
        ready = []
        ratio = self.screen.devicePixelRatio()
        details = desktop_icons.wallpaper(self.place.left, self.place.top)
        whole = desktop_icons.paint_wallpaper(details, round(self.place.width), round(self.place.height))
        for icon, place, area in icons:
            picture = desktop_icons.load_picture(icon, icon.picture_size)
            if picture is None or picture.isNull(): continue
            shot = self.screen.grabWindow(0, area.x() - self.area.x(), area.y() - self.area.y(), area.width(), area.height()).toImage()
            shot.setDevicePixelRatio(1)
            patch = None
            if whole is not None:
                patch = whole.copy(round((area.x() - self.area.x()) * ratio), round((area.y() - self.area.y()) * ratio), shot.width(), shot.height())
            size = icon.picture_size / place.scale
            left, top = place.to_scaled(icon.picture_left, icon.picture_top)
            ready.append((QPixmap.fromImage(picture), size, (left + size / 2, top + size / 2), area, desktop_icons.background_behind(shot, patch)))
        return ready

    def borrow(self, number):
        """The chosen icon comes loose, and a piece of wallpaper takes its place."""
        picture, size, middle, area, background = self.chosen[number]
        cover, toy = Cover(area, background, self.color), Toy(picture, size, middle, self.color)
        self.covers.append(cover)
        self.toys.append(toy)
        toy.cover = cover
        toy.goal = middle
        toy.show()
        cover.show()
        return toy

    # --- What tricks are made of ---

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end: yield

    def until(self, test, longest):
        end = time.monotonic() + longest
        while not test() and time.monotonic() < end: yield

    def middle(self):
        return self.pet.x_pos + self.pet.wide / 2

    def over_head(self, size, more=0.0):
        """Where an icon is that Digit holds up."""
        return self.middle(), self.pet.y_pos + 0.09 * self.pet.feet - size / 2 - more

    def floor(self):
        return self.pet.standing_y(self.screen) + self.pet.feet

    def go(self, x, y=None, longest=12):
        """Digit goes to x. With y, it flies there so that its middle is at that height, and stays in the air."""
        pet = self.pet
        room = pet.side_room(self.screen)
        x = max(self.area.left() + room, min(self.area.right() - room, x))
        if y is None:
            yield from self.come_down()
            if pet.walk_to(x):
                if pet.goes_round: # Not through a portal with its hands full
                    pet.goes_round = False
                    pet.direction = -pet.direction
                pet.pace = random.uniform(1.0, 1.5)
                yield from self.until(lambda: pet.walk_goal is None, longest)
            pet.forget_way()
            pet.is_walking = False
            return
        y = max(self.area.top() + pet.tall / 2, min(self.floor() - pet.feet + pet.tall / 2 - 0.2 * pet.feet, y))
        point = self.place.to_real(x, y)
        if not pet.hover_timer.isActive(): # Digit may still be landing from the last trick
            yield from self.until(pet.is_steady, 8)
        if pet.hover_timer.isActive():
            pet.route = [point]
        elif not pet.can_fly() or not pet.take_off([point]):
            return
        self.stays_up = True
        yield from self.until(lambda: not pet.route, longest)

    def come_down(self):
        if self.stays_up:
            self.stays_up = False
            self.pet.stop_hovering()
        yield from self.until(self.pet.is_steady, 8)

    def act(self, name):
        if self.pet.body: self.pet.body.play(name)

    def go_home(self, quick=False):
        """The last part of every trick."""
        self.going_home = True
        self.scans = 0
        self.pet.weapons.aim(None)
        self.pet.weapons.put_away()
        for scene in list(self.scenery):
            if isinstance(scene, (Cube, Toy, Shards)): # Lets go of what is in it
                for toy in self.toys: toy.show()
                scene.close()
                scene.deleteLater()
                self.scenery.remove(scene)
        late = list(self.toys)
        random.shuffle(late)
        for number, toy in enumerate(late):
            toy.straighten()
            toy.leaves = time.monotonic() + (0 if quick else number * random.uniform(0.1, 0.3))
        fades = [s for s in self.scenery if isinstance(s, (Writing, Crack))]
        end = time.monotonic() + (1.6 if quick else 9)
        while (late or fades) and time.monotonic() < end:
            for toy in list(late):
                if time.monotonic() < toy.leaves: continue
                toy.fly_to(toy.home, 14 if quick else 7)
                toy.scale += (1 - toy.scale) * 0.2
                toy.light += (1 - toy.light) * 0.2
                toy.angle *= 0.82
                toy.glow = max(0.0, min(0.8, math.hypot(toy.x_at - toy.home[0], toy.y_at - toy.home[1]) / 60))
                if toy.is_near(*toy.home, room=1.2):
                    toy.close()
                    toy.cover.close() # The real icon was there all the time
                    self.toys.remove(toy)
                    self.covers.remove(toy.cover)
                    toy.deleteLater()
                    toy.cover.deleteLater()
                    late.remove(toy)
            for scene in list(fades):
                if isinstance(scene, Writing):
                    scene.light -= self.seconds / (0.5 if quick else 1.5)
                    gone = scene.light <= 0
                    scene.light = max(0, scene.light)
                else:
                    scene.healed = min(1, scene.healed + self.seconds / (0.5 if quick else 1.2))
                    gone = scene.healed >= 1
                scene.update()
                if gone: fades.remove(scene)
            yield
        if self.stays_up:
            self.stays_up = False
            self.pet.stop_hovering()

    # --- The tricks ---

    def do_carry(self):
        """Flies up to an icon, takes it down, shows it around, and throws it back."""
        pet = self.pet
        picture, size, (x, y), *_ = self.chosen[0]
        yield from self.go(x, y + size / 2 + pet.feet * 0.45)
        toy = self.borrow(0)
        toy.glow = 0.9
        yield from self.wait(random.uniform(0.3, 0.7))
        toy.fly_to(lambda: self.over_head(size), 11)
        yield from self.wait(0.6)
        far = [x for x in (self.area.left() + random.uniform(0.15, 0.85) * self.area.width() for _ in range(8)) if abs(x - self.middle()) > self.area.width() * 0.25]
        goal = random.choice(far or [self.area.center().x()])
        if random.random() < 0.35: yield from self.go(goal, self.area.top() + random.uniform(0.3, 0.6) * self.area.height())
        toy.glow = 0.35
        yield from self.go(goal, longest=20)
        ending = random.choice(["throw", "admire", "hat"])
        if ending == "admire":
            side = random.choice([-1, 1])
            spot = max(self.area.left() + size, min(self.area.right() - size, self.middle() + side * (pet.feet * 0.3 + size)))
            toy.fly_to((spot, self.floor() - size / 2), 7)
            toy.glow = 0
            yield from self.wait(0.8)
            self.act(random.choice(["think", "nod", "shrug", "no"]))
            yield from self.wait(random.uniform(2.5, 4))
            self.scans = 1 if spot > self.middle() else -1
            yield from self.wait(1.8)
            self.scans = 0
        elif ending == "hat":
            toy.glow = 0
            toy.fly_to(lambda: self.over_head(size, -size * 0.12), 22)
            self.act(random.choice(["dance", "cheer", "headspin"]))
            yield from self.wait(random.uniform(3, 4.5))
        toy.fly_to(lambda: self.over_head(size), 14)
        yield from self.wait(0.5)
        # Throws it so that it comes down at home
        self.act("cheer")
        flight = random.uniform(0.9, 1.2)
        rise = (toy.home[1] - toy.y_at - 750 * flight ** 2) / flight
        toy.let_go(None, (toy.home[0] - toy.x_at) / flight, rise, random.choice([-1, 1]) * 360 / flight)
        yield from self.wait(flight * 0.93)
        yield from self.go_home()

    def do_tower(self):
        """Stacks icons until the tower falls over, or until it is time to be proud of it."""
        pet = self.pet
        side = 1 if self.middle() < self.area.center().x() else -1
        base = max(self.area.left() + 80, min(self.area.right() - 80, self.middle() + side * (pet.feet * 0.35 + 50)))
        self.scans = side
        height, stack, lean = 0.0, [], 0.0
        for number in range(len(self.chosen)):
            toy = self.borrow(number)
            toy.glow, size = 0.9, toy.size_now
            lean += random.uniform(-0.13, 0.13) * size
            above = (base + lean, self.floor() - height - size * 1.6)
            toy.fly_to(above, random.uniform(5, 7))
            yield from self.until(lambda: toy.is_near(*above, room=8), 3)
            toy.fly_to((base + lean, self.floor() - height - size / 2), 16)
            yield from self.wait(0.25)
            toy.glow = 0
            toy.angle = random.uniform(-4, 4)
            stack.append((toy, base + lean, self.floor() - height - size / 2))
            height += size * 0.97
            yield from self.wait(random.uniform(0.1, 0.5))
        self.scans = 0
        falls = random.random() < 0.65
        self.act("think" if falls else "cheer")
        begin, length = time.monotonic(), random.uniform(2.2, 4)
        while time.monotonic() - begin < length: # It sways, more and more if it is going to fall
            part = (time.monotonic() - begin) / length
            sway = math.sin(part * length * 4) * (0.05 + 0.3 * part * falls)
            for level, (toy, x, y) in enumerate(stack):
                toy.fly_to((x + sway * toy.size_now * level * 0.6, y), 30)
                toy.angle = sway * 14
            yield
        if falls:
            way = random.choice([-1, 1])
            for level, (toy, x, y) in enumerate(stack):
                toy.let_go(self.floor(), way * (40 + 55 * level) * random.uniform(0.6, 1.3), -60 * random.random(), way * random.uniform(90, 420))
            yield from self.wait(0.5)
            self.act("shrug")
            yield from self.wait(random.uniform(2, 3.2))
        yield from self.go_home()

    def do_cube(self):
        """Resistance is futile."""
        pet = self.pet
        side = max(70, min(200, pet.feet * 0.42))
        x = self.area.left() + random.uniform(0.3, 0.7) * self.area.width()
        y = self.area.top() + random.uniform(0.3, 0.45) * self.area.height()
        way = random.choice([-1, 1]) # Where the cube is, seen from Digit
        yield from self.go(x - way * (side + pet.feet * 0.35), y + pet.feet * 0.15)
        cube = Cube(x, y, side, [chosen[0] for chosen in self.chosen])
        self.scenery.append(cube)
        self.scans = 1 if x > self.middle() else -1
        cube.step(0)
        cube.show()
        each, count = math.ceil(54 / len(self.chosen)), len(self.chosen)
        coming = []
        for number in range(count):
            toy = self.borrow(number)
            toy.color, toy.glow = QColor(Cube.GREEN), 1
            toy.spin = random.choice([-1, 1]) * random.uniform(60, 200)
            toy.fly_to((x, y), random.uniform(3, 4.5))
            coming.append((number, toy))
            for _ in self.wait(random.uniform(0.25, 0.7)):
                self.take_in(cube, coming, each)
                yield
        end = time.monotonic() + 5
        while coming and time.monotonic() < end:
            self.take_in(cube, coming, each)
            yield
        for number, toy in coming: # Anything that is late
            toy.hide()
            cube.add(number, each)
        cube.add(0, 54)
        self.scans = 0
        cube.words = "RESISTANCE IS FUTILE"
        begin, length, start_x, start_y = time.monotonic(), random.uniform(5, 8), x, y
        drift = way * self.area.width() * random.uniform(0.05, 0.12)
        self.act(random.choice(["cheer", "nod"]))
        while time.monotonic() - begin < length:
            passed = time.monotonic() - begin
            cube.power = 0.55 + 0.35 * math.sin(passed * 5)
            cube.swell = 1 + 0.02 * math.sin(passed * 5)
            cube.x_at = start_x + drift * math.sin(passed / length * math.pi)
            cube.y_at = start_y + 6 * math.sin(passed * 1.7)
            if passed > length * 0.7: cube.words = "...OK, FUN'S OVER"
            yield
        # It bursts, and everyone is free again
        cube.words = ""
        for _ in self.wait(0.4):
            cube.power, cube.swell = 1, cube.swell * 0.975
            yield
        for toy in self.toys:
            toy.x_at, toy.y_at = cube.x_at, cube.y_at
            angle, speed = random.uniform(0, 2 * math.pi), random.uniform(250, 620)
            toy.let_go(self.floor(), math.cos(angle) * speed, math.sin(angle) * speed - 250, random.uniform(-400, 400))
            toy.show()
        self.scenery.remove(cube)
        cube.close()
        cube.deleteLater()
        yield from self.wait(random.uniform(0.7, 1.4))
        yield from self.go_home()

    @staticmethod
    def take_in(cube, coming, each):
        cube.power = max(0.25, cube.power * 0.93)
        for number, toy in list(coming):
            toy.scale = max(0.45, min(1, math.hypot(toy.x_at - cube.x_at, toy.y_at - cube.y_at) / 200))
            if toy.is_near(cube.x_at, cube.y_at, room=cube.side * 0.3):
                toy.hide()
                cube.add(number, each)
                cube.power = 1
                coming.remove((number, toy))

    def do_juggle(self):
        pet = self.pet
        count = min(len(self.chosen), random.choice([3, 3, 4, 5]))
        toys = []
        for number in range(count):
            toy = self.borrow(number)
            toy.glow = 0.8
            toy.fly_to(lambda n=number: self.over_head(toy.size_now, more=n * 8), 7)
            toys.append(toy)
            yield from self.wait(random.uniform(0.15, 0.4))
        yield from self.wait(1.0)
        wide, tall = max(26, pet.feet * 0.28), max(60, pet.feet * random.uniform(0.7, 1.0))
        begin, length, turn = time.monotonic(), random.uniform(6, 10), random.uniform(1.3, 1.7)
        pace, clock = 1.0, 0.0
        drops = random.random() < 0.4
        for toy in toys: toy.glow, toy.spin = 0.25, random.choice([-1, 1]) * random.uniform(120, 300)
        while time.monotonic() - begin < length:
            part = (time.monotonic() - begin) / length
            pace = 1 + 0.7 * part # It gets carried away
            clock += self.seconds * pace / turn
            for number, toy in enumerate(toys):
                at = clock + number / count
                hand, up = (1 if int(at) % 2 else -1), at % 1
                x = self.middle() + hand * wide * (1 - 2 * up) # A throw from one hand to the other
                y = pet.y_pos + 0.3 * pet.feet - 4 * tall * up * (1 - up)
                toy.fly_to((x, y), 26)
            yield
        if drops:
            for toy in toys: toy.let_go(self.floor(), random.uniform(-160, 160), random.uniform(-300, 0), random.uniform(-300, 300))
            yield from self.wait(0.6)
            self.act("shrug")
            yield from self.wait(1.8)
        else:
            self.act("cheer")
        yield from self.go_home()

    def do_orbit(self):
        pet = self.pet
        x = self.area.left() + random.uniform(0.3, 0.7) * self.area.width()
        yield from self.go(x, self.area.top() + random.uniform(0.4, 0.6) * self.area.height())
        planets = []
        clock = 0.0
        begin, length = None, random.uniform(7, 11)
        waiting = list(range(len(self.chosen)))
        next_one = 0.0
        while begin is None or time.monotonic() - begin < length:
            clock += self.seconds
            if waiting and clock >= next_one:
                toy = self.borrow(waiting.pop(0))
                level = len(planets) % 3
                planets.append((toy, pet.feet * (0.5 + 0.17 * level) + toy.size_now * 0.6, 2.1 - 0.5 * level, random.uniform(0, 6.3), random.uniform(-0.25, 0.25)))
                next_one = clock + random.uniform(0.2, 0.5)
                if not waiting: begin = time.monotonic()
            for toy, far, speed, start, lean in planets:
                angle = start + clock * speed
                depth = math.sin(angle) # 1 is in front
                across = math.cos(angle) * far
                toy.fly_to((self.middle() + across, pet.y_pos + 0.45 * pet.feet + depth * far * 0.28 + across * lean), 12)
                toy.scale, toy.light, toy.glow = 0.85 + 0.2 * depth, 0.75 + 0.25 * depth, 0.3 + 0.2 * depth
            yield
        self.act("headspin")
        yield from self.wait(0.6)
        yield from self.go_home()

    def do_graffiti(self, carved=False):
        """Digit flies along and writes with light."""
        pet, box = self.pet, self.free_space()
        if box is None: return
        user = pet.config.get("user_name", "").strip()[:14]
        words = random.choice([w for w in WRITINGS if user or "{user}" not in w]).format(pet=pet.config.get("pet_name", "Digit").upper()[:14], user=user.upper())
        if carved: words = pet.config.get("pet_name", "Digit").upper()[:14]
        writing = Writing(words, box.center().x(), box.top(), round(max(26, min(74, box.height() * 0.28))), box.width() * 0.9, self.color, carved)
        self.scenery.append(writing)
        yield from self.go(writing.x() + writing.pen.x(), writing.y() + writing.height() + pet.feet * 0.5)
        if carved: yield from self.wait(pet.weapons.draw("blade") or 0)
        writing.show()
        next_cut = 0
        seconds = max(3.5, len(words) * random.uniform(0.28, 0.4))
        while writing.done < 1:
            writing.done = min(1, writing.done + self.seconds / seconds)
            writing.update()
            if carved and time.monotonic() > next_cut:
                next_cut = time.monotonic() + (pet.weapons.slash(random.choice(["slash", "chop"]), 1) or 1) + random.uniform(0, 0.3)
            # Follows its own pen
            if pet.hover_timer.isActive():
                x, y = writing.x() + writing.pen.x(), writing.y() + writing.height() + pet.feet * 0.45
                pet.route = [self.place.to_real(max(self.area.left() + 5, min(self.area.right() - 5, x)), min(y, self.floor() - pet.feet * 0.6))]
            yield
        pet.route = []
        self.act("cheer")
        yield from self.wait(random.uniform(4, 7))
        yield from self.go_home()

    def drop(self, scene):
        self.scenery.remove(scene)
        scene.close()
        scene.deleteLater()

    def show_scene(self, scene):
        self.scenery.append(scene)
        scene.step(0)
        scene.show()
        return scene

    @staticmethod
    def halves(picture, angle):
        """The two parts of a picture that is cut through its middle at this angle."""
        size, parts = picture.width(), []
        for side in (-1, 1):
            half = QPixmap(picture.size())
            half.fill(Qt.GlobalColor.transparent)
            painter = QPainter(half)
            area = QPainterPath()
            area.addRect(QRectF(-2 * size, 0 if side > 0 else -2 * size, 4 * size, 2 * size))
            painter.setClipPath(QTransform().translate(size / 2, size / 2).rotate(angle).map(area))
            painter.drawPixmap(0, 0, picture)
            painter.end()
            parts.append(half)
        return parts

    def do_slice(self):
        """Icons fly over one by one and get cut in two. Then the halves snap back together."""
        pet, weapons = self.pet, self.pet.weapons
        yield from self.come_down()
        yield from self.wait(weapons.draw("blade") or 0)
        for number in range(len(self.chosen)):
            side = random.choice([-1, 1]) # Where there is room for it
            if self.middle() - self.area.left() < pet.feet: side = 1
            elif self.area.right() - self.middle() < pet.feet: side = -1
            toy = self.borrow(number)
            toy.glow, size = 0.7, toy.size_now
            spot = lambda: (self.middle() + side * (0.42 * pet.feet + size * 0.3), pet.y_pos + 0.42 * pet.feet)
            toy.spin = random.choice([-1, 1]) * random.uniform(40, 160)
            toy.fly_to(spot, random.uniform(4.5, 7))
            yield from self.until(lambda: toy.is_near(*spot(), room=12), 3)
            yield from self.wait(random.uniform(0.1, 0.5))
            cut = []
            kind = random.choice(["slash", "chop"])
            weapons.slash(kind, side, lambda: cut.append(1))
            yield from self.until(lambda: cut, 3)
            # Cut along the way of the blade, wherever the icon has turned to
            toy.straighten()
            angle = (side * (48 if kind == "slash" else 82)) - toy.angle
            weapons.burst(toy.x_at, toy.y_at, max(26, size * 1.1))
            pieces = []
            for part, half in zip((-1, 1), self.halves(toy.picture, angle)):
                piece = Toy(half, size, (toy.x_at, toy.y_at), self.color)
                piece.angle, piece.glow = toy.angle, 0.5
                across = math.radians(angle + toy.angle + 90)
                piece.let_go(self.floor(), part * math.cos(across) * 170 + side * 40, part * math.sin(across) * 90 - 190, part * random.uniform(60, 200))
                pieces.append(self.show_scene(piece))
            toy.hide()
            for _ in self.wait(random.uniform(1.0, 1.5)):
                for piece in pieces: piece.glow *= 0.93
                yield
            # And whole again
            where = (sum(p.x_at for p in pieces) / 2, self.floor() - size * 1.1)
            begin, first = time.monotonic(), [p.angle % 360 for p in pieces]
            for piece in pieces:
                piece.spin = 0
                piece.fly_to(where, 10)
            while time.monotonic() - begin < 0.65:
                part = (time.monotonic() - begin) / 0.65
                for piece, turned in zip(pieces, first):
                    piece.angle = turned * (1 - part) + (360 if turned > 180 else 0) * part
                    piece.glow = part
                yield
            for piece in pieces: self.drop(piece)
            toy.x_at, toy.y_at, toy.angle, toy.speed_x, toy.speed_y = *where, 0.0, 0.0, 0.0
            toy.spin = 0
            toy.fly_to(where)
            toy.glow = 1
            toy.show()
            weapons.burst(*where, max(20, size * 0.8))
            yield from self.wait(random.uniform(0.2, 0.6))
            toy.fly_to(toy.home, 6)
        yield from self.wait(weapons.slash("whirl") or 0)
        yield from self.go_home()

    def do_shoot(self):
        """Icons float up as targets. They burst when they are hit, and come back together."""
        pet, weapons = self.pet, self.pet.weapons
        yield from self.come_down()
        toys, spots, broken = [], [], []
        for number in range(len(self.chosen)):
            toy = self.borrow(number)
            toy.glow = 0.5
            way = random.uniform(0, 6.3)
            low = max(self.area.top() + 90, self.floor() - 2.2 * pet.feet - 160)
            x = self.area.left() + random.uniform(0.1, 0.9) * self.area.width()
            if abs(x - self.middle()) < 0.7 * pet.feet: x = self.middle() + (1 if self.middle() < self.area.center().x() else -1) * 1.1 * pet.feet
            y = random.uniform(low, max(low + 10, self.floor() - 0.75 * pet.feet))
            toy.fly_to(lambda x=x, y=y, way=way: (x + 30 * math.sin(time.monotonic() * 1.1 + way), y + 14 * math.sin(time.monotonic() * 1.9 + way)), 4)
            toys.append(toy)
        weapons.aim(lambda: (toys[0].x_at, toys[0].y_at))
        yield from self.wait(1.6)

        def hit(toy):
            if self.going_home or toy not in self.toys: return
            shards = self.show_scene(Shards(toy, 1 if toy.x_at > self.middle() else -1))
            broken.append((shards, time.monotonic()))
            weapons.burst(toy.x_at, toy.y_at, max(36, toy.size_now * 1.5))
            toy.hide()

        def fly_apart():
            for shards, since in broken: shards.away = 1 - math.exp(-3.2 * (time.monotonic() - since))
        for toy in sorted(toys, key=lambda t: abs(t.x_at - self.middle())):
            target = lambda t=toy: (t.x_at, t.y_at)
            weapons.aim(target)
            for _ in self.wait(random.uniform(0.6, 1.1)):
                fly_apart()
                yield
            count = len(broken)
            weapons.fire(target, lambda x, y, t=toy: hit(t))
            for _ in self.until(lambda: len(broken) > count, 2.5):
                fly_apart()
                yield
        for _ in self.wait(1.0):
            fly_apart()
            yield
        weapons.aim(None)
        weapons.put_away()
        # Time runs backwards for them
        begin = time.monotonic()
        start = [shards.away for shards, _ in broken]
        while time.monotonic() - begin < 0.8:
            part = (time.monotonic() - begin) / 0.8
            for (shards, _), away in zip(broken, start): shards.away = away * (1 - part * part)
            yield
        for shards, _ in broken:
            toy = shards.toy
            toy.x_at, toy.y_at = shards.x() + shards.width() / 2, shards.y() + shards.height() / 2
            toy.show()
            self.drop(shards)
            toy.glow = 1
        self.act("cheer")
        yield from self.wait(0.7)
        yield from self.go_home()

    def do_carve(self):
        yield from self.do_graffiti(carved=True)

    def do_crack(self):
        pet, box = self.pet, self.free_space()
        if box is None: return
        size = round(min(box.width(), box.height()) * random.uniform(0.95, 1.1))
        x, y = box.center().x(), box.center().y()
        yield from self.go(x, y + pet.feet * 0.45)
        self.act("headspin")
        yield from self.wait(1.1)
        crack = Crack(x, y, size, self.color)
        self.scenery.append(crack)
        crack.show()
        while crack.grown < 1:
            crack.grown = min(1, crack.grown + self.seconds / 0.16)
            crack.update()
            yield
        yield from self.wait(random.uniform(0.6, 1.2))
        self.act("shrug")
        yield from self.wait(random.uniform(1.8, 3))
        self.scans = random.choice([-1, 1]) # Mends it
        yield from self.go_home()
