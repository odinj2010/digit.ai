"""The room behind Digit's lair: its size, where things fit, and the window that shows it.

The room is a box that the screen looks into. The front is as large as the screen, and the back wall
is farther away, so everything there is smaller. The walls and each thing are pictures that room.js
makes once. This window only puts them together, so it costs nothing while nothing changes.

The window lies on the wallpaper, below all other windows, and lets every click through. The real
icons show through openings in it, which look like screens on the wall. Never cover or move them.

Lengths are scaled pixels from the corner of the screen, unless they are in units of the room (Space.unit).
"""
import heapq
import math
import sys

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient, QRegion, QTransform
from PyQt6.QtWidgets import QApplication, QWidget

import mischief

IS_WINDOWS = sys.platform == "win32"
FLOOR, WALL, CEILING = "floor", "wall", "ceiling"


class Kind:
    def __init__(self, title, words, where, size, home, robot=None, starts=False, trophy=False, heavy=False, step=0.0):
        self.title = title # As Digit says it, after "my"
        self.words = words # What the user may call it
        self.where, self.size, self.home = where, size, home # size: width, height and depth in units. home: where Digit likes it, 0 to 1
        self.robot = robot # True: only in the robot's room. False: only in the others
        self.starts, self.trophy, self.heavy = starts, trophy, heavy
        self.step = step # How high Digit's feet are on it


# home is (x, depth) on the floor and (x, y) on the wall. things.js draws them
KINDS = {
    "dock": Kind("charging dock", r"(?:charging |charge )?(?:dock|station|charger)|bed", FLOOR, (0.92, 1.18, 0.9), (0.79, 0.4), robot=True, starts=True, heavy=True, step=0.1),
    "bed": Kind("bed", r"bed", FLOOR, (1.6, 0.62, 0.76), (0.78, 0.62), robot=False, starts=True, heavy=True),
    "bench": Kind("workbench", r"(?:work ?)?bench|(?:work ?)?table|desk", FLOOR, (1.5, 1.08, 0.56), (0.5, 0.86), starts=True, heavy=True),
    "shelf": Kind("bookshelf", r"(?:book ?)?(?:shelf|shelves|case)|books", FLOOR, (0.92, 1.28, 0.28), (0.3, 0.93), starts=True, heavy=True),
    "lamp": Kind("lamp", r"(?:floor )?lamp", FLOOR, (0.42, 1.32, 0.42), (0.645, 0.84), starts=True),
    "rug": Kind("rug", r"rug|carpet", FLOOR, (1.86, 0.02, 1.86), (0.5, 0.42), starts=True),
    "pedestal": Kind("plant stand", r"(?:plant )?(?:stand|pedestal)", FLOOR, (0.36, 0.44, 0.36), (0.63, 0.14), starts=True),
    "beanbag": Kind("beanbag", r"bean ?bag|(?:arm)?chair|sofa|couch", FLOOR, (0.86, 0.6, 0.84), (0.35, 0.45)),
    "server": Kind("server", r"servers?(?: rack)?|computer", FLOOR, (0.62, 1.4, 0.54), (0.9, 0.86), robot=True, heavy=True),
    "arcade": Kind("arcade machine", r"arcade(?: machine| cabinet| game)?|bug blaster", FLOOR, (0.66, 1.44, 0.72), (0.18, 0.72), heavy=True),
    "speaker": Kind("speaker", r"(?:loud ?)?speakers?", FLOOR, (0.48, 1.0, 0.36), (0.93, 0.55)),
    "tv": Kind("old TV", r"(?:old )?(?:tv|television)", FLOOR, (0.6, 1.04, 0.4), (0.7, 0.9)),
    "crates": Kind("crates", r"crates?|boxes|box", FLOOR, (0.98, 0.78, 0.5), (0.1, 0.5)),
    "duck": Kind("giant rubber duck", r"(?:giant |rubber )*(?:duck|ducky)", FLOOR, (0.62, 0.64, 0.5), (0.24, 0.3)),
    "cone": Kind("traffic cone", r"(?:traffic )?cone", FLOOR, (0.42, 0.54, 0.42), (0.93, 0.26)),
    "rocket": Kind("rocket", r"(?:model |toy )?rocket", FLOOR, (0.64, 1.14, 0.64), (0.4, 0.86)),
    "telescope": Kind("telescope", r"telescope", FLOOR, (0.66, 1.04, 0.62), (0.6, 0.66)),
    "battletrophy": Kind("bug in a jar", r"bug(?: in (?:a|the) jar| jar| trophy)?|battle trophy", FLOOR, (0.38, 1.0, 0.38), (0.42, 0.93), trophy=True),
    "chesstrophy": Kind("chess trophy", r"(?:chess )?(?:trophy|king)", FLOOR, (0.38, 1.14, 0.38), (0.72, 0.93), trophy=True),
    "cup": Kind("champion's cup", r"(?:champion's |golden? )?(?:cup|goblet)", FLOOR, (0.38, 1.0, 0.38), (0.58, 0.95), trophy=True),
    "d20": Kind("giant die", r"(?:giant |20.sided )?(?:die|dice|d20)", FLOOR, (0.38, 0.95, 0.38), (0.66, 0.95), trophy=True),
    "disc": Kind("golden record", r"(?:golden? )?(?:record|disc|vinyl)", FLOOR, (0.42, 1.04, 0.38), (0.8, 0.95), trophy=True),
    "number": Kind("number sign", r"(?:neon )?(?:number|05)(?: sign)?|neon(?: light)?", WALL, (0.96, 0.64, 0.05), (0.5, 0.27), robot=True, starts=True),
    "window": Kind("space window", r"(?:space )?(?:window|porthole)", WALL, (1.12, 1.12, 0.1), (0.69, 0.27), starts=True),
    "planetposter": Kind("Mars poster", r"(?:mars |planet )?poster|picture", WALL, (0.6, 0.82, 0.05), (0.37, 0.28), starts=True),
    "eyeposter": Kind("poster of my face", r"(?:face |eye |obey )?poster|poster of your(?:self| face)", WALL, (0.68, 0.68, 0.05), (0.3, 0.3), robot=True),
    "plansposter": Kind("blueprint", r"blue ?print|plans", WALL, (0.8, 0.62, 0.05), (0.58, 0.45), robot=True),
    "lights": Kind("fairy lights", r"(?:fairy |string |party )?lights", WALL, (2.62, 0.3, 0.08), (0.4, 0.12)),
    "sign": Kind("neon sign", r"(?:neon )?sign", WALL, (1.52, 0.32, 0.05), (0.52, 0.14)),
    "sword": Kind("crossed swords", r"(?:crossed )swords?|swords|sword trophy|shield", WALL, (0.72, 1.0, 0.1), (0.62, 0.35), trophy=True),
    "discoball": Kind("disco ball", r"disco ?ball|mirror ?ball", CEILING, (0.36, 1.34, 0.36), (0.45, 0.4)),
}


class Space:
    """The measures of the room on one screen."""
    FAR = 0.72 # From the viewer to the front of the room, compared to the screen's width
    DEPTH = 0.59 # From the front to the back wall
    HORIZON = 0.4 # Height of the viewer's eyes, from the top of the screen
    SWAY = 34 # Most that the view moves with the mouse

    def __init__(self, wide, tall, floor, feet):
        self.wide, self.tall, self.floor = wide, tall, floor
        self.far, self.depth = self.FAR * wide, self.DEPTH * wide
        self.horizon = self.HORIZON * tall
        self.eye = floor - self.horizon
        self.smallest = self.size_at(1) # Of things at the back wall
        self.half = 0.625 * wide # Half the room, a little wider than the screen
        self.high = self.eye + (self.horizon - 0.045 * tall) / self.smallest
        self.unit = min(0.36 * tall, max(180, min(312, 1.2 * feet)))

    def key(self): return self.wide, self.tall, self.floor, round(self.unit)

    def size_at(self, z):
        """How large something looks. z: 0 at the front, 1 at the back wall."""
        return self.far / (self.far + z * self.depth)

    def floor_y(self, z): return self.horizon + self.eye * self.size_at(z)

    def x_of(self, side, z):
        """side: how far right of the middle it is in the room, in pixels."""
        return self.wide / 2 + side * self.size_at(z)

    def side_of(self, x, z): return (x - self.wide / 2) / self.size_at(z)

    def back(self):
        """The back wall on the screen."""
        half, top, bottom = self.half * self.smallest, self.horizon - (self.high - self.eye) * self.smallest, self.floor_y(1)
        return QRectF(self.wide / 2 - half, top, 2 * half, bottom - top)

    def spot(self, kind, place):
        """(x, y, z) in the room, in units, for a place as in KINDS."""
        x, other = place
        where = KINDS[kind].where
        if where == WALL:
            size = self.smallest
            return self.side_of(x * self.wide, 1) / self.unit, (self.eye - (other * self.tall - self.horizon) / size) / self.unit, -self.depth / self.unit
        return self.side_of(x * self.wide, other) / self.unit, 0 if where == FLOOR else self.high / self.unit, -other * self.depth / self.unit

    def box(self, kind, place):
        """Where a thing shows on the screen."""
        x, y, z = (value * self.unit for value in self.spot(kind, place))
        w, h, d = (value * self.unit for value in KINDS[kind].size)
        where = KINDS[kind].where
        low, high = (y, y + h) if where == FLOOR else (y - h, y) if where == CEILING else (y - h / 2, y + h / 2)
        near, far = (z + d, z) if where == WALL else (z + d / 2, z - d / 2)
        area = QRectF()
        for at in (near, far):
            size = self.far / (self.far - at)
            area |= QRectF(self.wide / 2 + (x - w / 2) * size, self.horizon + (self.eye - high) * size, w * size, (high - low) * size)
        return area

    def fits(self, kind, place, others, frames):
        """others: [(kind, place, box)] that are already there. frames: where the user's icons are."""
        about, box = KINDS[kind], self.box(kind, place)
        flat = kind == "rug"
        if about.where == WALL:
            wall = self.back()
            if not QRectF(wall.left() + 12, 0.055 * self.tall, wall.width() - 24, wall.bottom() - 0.62 * self.unit * self.smallest - 0.055 * self.tall).contains(box): return False
        elif not QRectF(6, -self.tall, self.wide - 12, 2.2 * self.tall).contains(box): return False
        elif about.where == FLOOR and place[1] * self.depth + about.size[2] / 2 * self.unit > self.depth: return False # Into the wall
        for frame in frames:
            shared = box.intersected(frame)
            if shared.isValid() and shared.width() * shared.height() > (0.3 if flat else 0.02) * box.width() * box.height(): return False
        x, _, z = self.spot(kind, place)
        for other, its_place, its_box in others:
            its = KINDS[other]
            if flat or other == "rug":
                if flat and other == "rug": return False
                continue
            shared = box.adjusted(-6, -6, 6, 6).intersected(its_box)
            overlap = shared.width() * shared.height() / min(box.width() * box.height(), its_box.width() * its_box.height()) if shared.isValid() else 0
            if about.where == its.where == WALL and overlap: return False
            if about.where != its.where and overlap > 0.08: return False
            if about.where == its.where == FLOOR:
                if overlap > 0.35: return False
                its_x, _, its_z = self.spot(other, its_place)
                beside = 0.6 if "pedestal" in (kind, other) else 0.1 # Digit stands next to its plant
                if abs(x - its_x) < (about.size[0] + its.size[0]) / 2 + beside and abs(z - its_z) < (about.size[2] + its.size[2]) / 2 + 0.12: return False
        return True

    def find_place(self, kind, wish, others, frames):
        """The free place closest to the one that Digit has in mind, or None."""
        lowest, highest = {FLOOR: (0.14, 0.96), WALL: (0.1, 0.6), CEILING: (0.3, 0.7)}[KINDS[kind].where]
        places = [(0.03 + 0.94 * i / 31, lowest + (highest - lowest) * j / 9) for i in range(32) for j in range(10)]
        places.sort(key=lambda place: (place[0] - wish[0]) ** 2 * 1.6 + (place[1] - wish[1]) ** 2)
        return next((place for place in [tuple(wish)] + places if self.fits(kind, place, others, frames)), None)

    def arrange(self, things, frames):
        """{id: place} for everything that fits. The first ones choose first."""
        places, others = {}, []
        for thing in things:
            place = self.find_place(thing["kind"], thing["at"], others, frames)
            if place is None: continue
            places[thing["id"]] = place
            others.append((thing["kind"], place, self.box(thing["kind"], place)))
        return places

    @staticmethod
    def _inside(point, block, share=1.0):
        left, front, right, back, wide, long = block
        return left - share * wide < point[0] < right + share * wide and front - share * long < point[1] < back + share * long

    def is_blocked(self, point, blocks): return any(self._inside(point, block) for block in blocks)

    def find_way(self, start, goal, blocks, widest):
        """The shortest way around the blocks, as the points where Digit turns. The last one is goal.
        Points are (side, deep): pixels from the middle of the room and from its front, as large as they are at the front.
        blocks: [(left, front, right, back, room beside it, room before and behind it)]."""
        walls = []
        for block in blocks:
            for share in (1.0, 0.6, 0.3, 0.0): # Less room next to a thing where it starts or ends
                if not self._inside(start, block, share) and not self._inside(goal, block, share):
                    left, front, right, back, wide, long = block
                    walls.append((left - share * wide, front - share * long, right + share * wide, back + share * long))
                    break

        def is_free(a, b):
            for left, front, right, back in walls:
                least, most = 0.0, 1.0 # The part of the line that is between the sides, and then also between front and back
                for at, way, low, high in ((a[0], b[0] - a[0], left, right), (a[1], b[1] - a[1], front, back)):
                    if abs(way) < 1e-6:
                        if not low < at < high: least, most = 1.0, 0.0
                        continue
                    one, two = (low - at) / way, (high - at) / way
                    least, most = max(least, min(one, two)), min(most, max(one, two))
                if most - least > 1e-6: return False
            return True
        if is_free(start, goal): return [goal]
        corners = [(x, y) for left, front, right, back in walls for x in (left - 1, right + 1) for y in (front - 1, back + 1)
                   if abs(x) < widest and 0 <= y < 0.9 * self.depth and not any(l < x < r and f < y < b for l, f, r, b in walls)]
        # Dijkstra: always goes on from the closest point that it knows
        far, came, left = {start: 0.0}, {}, set(corners) | {goal}
        waiting = [(0.0, start)]
        while waiting:
            length, here = heapq.heappop(waiting)
            if here == goal:
                way = [goal]
                while came[way[0]] != start: way.insert(0, came[way[0]])
                return way
            if length > far[here]: continue
            left.discard(here)
            for there in left:
                longer = length + math.dist(here, there)
                if longer < far.get(there, math.inf) and is_free(here, there):
                    far[there], came[there] = longer, here
                    heapq.heappush(waiting, (longer, there))
        return [goal] # Walled in, so it climbs over something

    def describe(self, things, places, looks):
        """What room.js needs to draw it."""
        unit = self.unit
        drawn = []
        for thing in things:
            if thing["id"] not in places: continue
            x, y, z = self.spot(thing["kind"], places[thing["id"]])
            turn = max(-0.5, min(0.5, -0.16 * x)) if KINDS[thing["kind"]].where == FLOOR and thing["kind"] not in ("rug", "shelf") else 0 # A little toward the middle
            drawn.append({"id": thing["id"], "kind": thing["kind"], "x": x, "y": y, "z": z, "turn": turn, "seed": thing["seed"],
                          **{key: thing[key] for key in ("note", "text", "color", "books") if thing.get(key)}})
        return {"width": 2 * self.half / unit, "height": self.high / unit, "depth": self.depth / unit, "eye": self.eye / unit, "far": self.far / unit,
                "pixels": unit, "middle": self.wide / 2, "floor": self.floor, "left": -self.SWAY - 6, "right": self.wide + self.SWAY + 6, "top": 0, "bottom": self.tall,
                "things": drawn, **looks}


def frames_around(boxes, room=13, gap=46):
    """Outlines around the icons, one for each group of them that is close together."""
    whole = QPainterPath()
    for box in boxes:
        path = QPainterPath()
        path.addRoundedRect(QRectF(box).adjusted(-room, -room, room, room), 16, 16)
        whole = whole.united(path)
    for i, one in enumerate(boxes): # Neighbors share a frame, also with the usual gap between two icons
        for two in boxes[i + 1:]:
            across, down = min(one.right(), two.right()) - max(one.left(), two.left()), min(one.bottom(), two.bottom()) - max(one.top(), two.top())
            if across > 20 and -gap < down < 0: bridge = QRectF(max(one.left(), two.left()) - room, min(one.bottom(), two.bottom()) - 16, across + 2 * room, 32 - down)
            elif down > 20 and -gap < across < 0: bridge = QRectF(min(one.right(), two.right()) - 16, max(one.top(), two.top()) - room, 32 - across, down + 2 * room)
            else: continue
            path = QPainterPath()
            path.addRect(bridge)
            whole = whole.united(path)
    outlines = []
    for shape in whole.simplified().toSubpathPolygons():
        path = QPainterPath()
        path.addPolygon(shape)
        path.closeSubpath()
        outlines.append(path)
    # Not the gaps in the middle of a group
    outlines.sort(key=lambda path: -path.boundingRect().width() * path.boundingRect().height())
    kept = []
    for path in outlines:
        if not any(other.contains(path.boundingRect().center()) and other.boundingRect().contains(path.boundingRect()) for other in kept): kept.append(path)
    return kept


class Sheet(QWidget):
    """A click-through window that never takes the focus."""
    is_part_of_digit = True # For front.py

    def __init__(self, more=Qt.WindowType.Widget):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus | more)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


class RoomWindow(Sheet):
    """The room on one screen."""

    def __init__(self, screen, space):
        # Windows doesn't get WindowStaysOnBottomHint, because Qt would then undo what order.settle() does
        super().__init__(Qt.WindowType.Widget if IS_WINDOWS else Qt.WindowType.WindowStaysOnBottomHint)
        self.space, self.screen_, self.ratio = space, screen, screen.devicePixelRatio()
        self.shell = None # The picture of the empty room
        self.pictures = {} # id: (picture, box), of each thing in it
        self.depths = {} # id: how far back it is
        self.frames = []
        self.sway, self.pivot = 0.0, 1.0 # Where the viewer is, and the size of what doesn't move with that
        self.whole = None # Everything together
        self.energy = QColor("#63ecff")
        self.shown = 1.0 # 0 to 1 while it opens and closes
        self.origin = QPointF(space.wide / 2, space.floor)
        self.shadow = None # (x, y, width) of Digit's shadow
        self.hidden = None # The id of what Digit carries
        self.draw_more = lambda painter: None # The plant
        self.setGeometry(screen.geometry())

    def shift(self, size): return -self.sway * (size - self.pivot)

    def drop(self, thing):
        """A thing is out of the room, for now."""
        self.hidden = thing
        self.compose()

    def compose(self):
        """Puts the pictures together. Call it whenever something in the room changes."""
        if self.shell is None: return
        space, ratio = self.space, self.ratio
        size = self.size() * ratio
        if self.whole is None or self.whole.size() != size: self.whole = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
        painter = QPainter(self.whole)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.scale(ratio, ratio)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, abs(self.sway) > 0.01)
        area = QRectF(-space.SWAY - 6, 0, space.wide + 2 * space.SWAY + 12, space.tall)
        base = painter.transform()
        sway, pivot, middle, back = self.sway, self.pivot, space.wide / 2, space.back()
        painter.translate(self.shift(space.smallest), 0)
        painter.drawImage(area, self.shell)
        if abs(sway) > 0.01: # What is closer to the viewer moves more. For flat walls that is a simple slant
            out = 1.6
            left, right, top, bottom = middle - out * space.half, middle + out * space.half, space.horizon - out * (space.high - space.eye), space.horizon + out * space.eye
            a, b, c, d = back.topLeft(), back.topRight(), back.bottomRight(), back.bottomLeft()
            A, B, C, D = QPointF(left, top), QPointF(right, top), QPointF(right, bottom), QPointF(left, bottom)
            up = space.high - space.eye
            for corners, slant in (([A, a, d, D], QTransform(1 + sway / space.half, 0, 0, 1, sway * pivot - sway * middle / space.half, 0)),
                                   ([b, B, C, c], QTransform(1 - sway / space.half, 0, 0, 1, sway * pivot + sway * middle / space.half, 0)),
                                   ([A, B, b, a], QTransform(1, 0, sway / up, 1, sway * pivot - sway * space.horizon / up, 0)),
                                   ([d, c, C, D], QTransform(1, 0, -sway / space.eye, 1, sway * pivot + sway * space.horizon / space.eye, 0))):
                path = QPainterPath()
                path.addPolygon(QPolygonF(corners))
                painter.setTransform(slant * base)
                painter.setClipPath(path)
                painter.drawImage(area, self.shell)
                painter.setClipping(False)
        painter.setTransform(base)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        for name in sorted(self.pictures, key=lambda name: -self.depths.get(name, 0)):
            if name != self.hidden: self.draw_thing(painter, name)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for path in self.frames: self.draw_frame(painter, path)
        painter.end()
        self.update()

    def box_of(self, name):
        """Where a thing shows right now."""
        return self.pictures[name][1].translated(self.shift(self.space.size_at(self.depths[name])), 0)

    def draw_thing(self, painter, name): painter.drawImage(self.box_of(name), self.pictures[name][0])

    def draw_frame(self, painter, path):
        """A screen on the wall that shows the real desktop with the icons."""
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for width, color in ((26, QColor(0, 0, 0, 34)), (20, QColor(0, 0, 0, 60)), (14, QColor(18, 21, 26)), (11, QColor(58, 65, 76)), (8, QColor(26, 30, 36))):
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        painter.fillPath(path, Qt.GlobalColor.black)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        for width, strength in ((5, 0.25), (1.6, 0.95)):
            color = QColor(self.energy)
            color.setAlphaF(strength)
            painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.drawPath(path)

    def set_shadow(self, shadow):
        """shadow: (x, y, width, how far back) under Digit, or None."""
        if shadow == self.shadow: return
        for each in (self.shadow, shadow):
            if each: self.update(QRectF(each[0] - each[2], each[1] - each[2] * 0.3, 2 * each[2], each[2] * 0.6).toAlignedRect())
        self.shadow = shadow

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            if self.whole is None or self.shown <= 0: return
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.shown < 1: # Grows out of the place where Digit stands
                reach = math.hypot(self.width(), self.height()) * self.shown ** 1.6
                circle = QPainterPath()
                circle.addEllipse(self.origin, reach, reach)
                painter.setClipPath(circle)
            area = QRectF(event.rect())
            ratio = self.ratio
            painter.drawImage(area, self.whole, QRectF(area.x() * ratio, area.y() * ratio, area.width() * ratio, area.height() * ratio))
            if self.shadow: self.draw_shadow(painter)
            self.draw_more(painter)
            if self.shown < 1:
                painter.setClipping(False)
                for width, strength in ((22, 0.18), (10, 0.5), (3, 1)):
                    color = QColor(self.energy if width > 3 else "#ffffff")
                    color.setAlphaF(strength)
                    painter.setPen(QPen(color, width))
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawEllipse(self.origin, reach, reach)
        except Exception as e: # An error that leaves a paintEvent would close Digit
            print(f"Lair Drawing Error: {type(e).__name__}: {e}")
        finally:
            painter.end()

    def draw_shadow(self, painter):
        x, y, wide, depth = self.shadow
        dark = QRadialGradient(QPointF(0, 0), 1)
        dark.setColorAt(0, QColor(0, 0, 0, 120))
        dark.setColorAt(0.5, QColor(0, 0, 0, 62))
        dark.setColorAt(1, QColor(0, 0, 0, 0))
        painter.save()
        holes = QPainterPath()
        for frame in self.frames: holes.addPath(frame)
        whole = QPainterPath()
        whole.addRect(QRectF(self.rect()))
        if self.shown >= 1: painter.setClipPath(whole.subtracted(holes))
        painter.translate(x, y)
        painter.scale(wide * 0.5, wide * 0.13)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dark)
        painter.drawEllipse(QPointF(0, 0), 1, 1)
        painter.restore()
        box = QRectF(x - wide, y - wide * 0.3, 2 * wide, wide * 0.6)
        for name in sorted(self.pictures, key=lambda name: -self.depths.get(name, 0)): # What stands in front of it
            if name != self.hidden and self.depths[name] < depth and self.box_of(name).intersects(box):
                painter.save()
                painter.setClipRect(box, Qt.ClipOperation.IntersectClip)
                self.draw_thing(painter, name)
                painter.restore()


class Copy(mischief.Layer):
    """The picture of one thing in front of everything: Digit carries it, or walks behind it."""

    def __init__(self):
        super().__init__(on_top=True)
        self.picture = None

    def put(self, picture, box):
        if picture is not self.picture:
            self.picture = picture
            self.update()
        area = box.toAlignedRect()
        if self.size() != area.size(): self.setFixedSize(area.size())
        if self.pos() != area.topLeft(): self.move(area.topLeft())
        if self.isHidden(): self.show()

    def draw(self, painter):
        if self.picture: painter.drawImage(QRectF(self.rect()), self.picture)


# --- The order of the windows. Only Windows needs this ---

if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    import desktop_icons # Prepares the functions of user32

    user32 = ctypes.WinDLL("user32")
    user32.EnumWindows.argtypes = [desktop_icons.ENUM_WINDOWS, wintypes.LPARAM]
    user32.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowExW.restype = user32.GetWindow.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, *[ctypes.c_int] * 4, wintypes.UINT]
    dwmapi = ctypes.WinDLL("dwmapi")
    dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    BOTTOM, ABOVE = wintypes.HWND(1), 3
    ONLY_ORDER = 0x1 | 0x2 | 0x10 | 0x200


class Order:
    """Keeps the room right above the desktop and below everything else, also after "show desktop",
    which moves the desktop in front of all windows for a while."""

    def __init__(self): self.stubborn = set() # Windows that always go below, such as other desktop decorations

    def settle(self, window):
        if not IS_WINDOWS: return
        mine, order = int(window.winId()), []

        def look(handle, _):
            if user32.IsWindowVisible(handle) and not user32.IsIconic(handle): order.append(handle)
            return True
        user32.EnumWindows(desktop_icons.ENUM_WINDOWS(look), 0)
        if mine not in order: return
        desktop = next((handle for handle in order if user32.FindWindowExW(handle, None, "SHELLDLL_DefView", None)), None)
        at = order.index(mine)
        if desktop is not None and order.index(desktop) < at:
            above = user32.GetWindow(desktop, ABOVE)
            user32.SetWindowPos(mine, above or 0, 0, 0, 0, 0, ONLY_ORDER)
            return
        below = {handle for handle in order[at + 1:] if handle not in self.stubborn and self.counts(handle)}
        if below:
            user32.SetWindowPos(mine, BOTTOM, 0, 0, 0, 0, ONLY_ORDER)
            if below == getattr(self, "last", None): self.stubborn |= below
        self.last = below

    @staticmethod
    def counts(handle):
        name, cloaked = ctypes.create_unicode_buffer(64), wintypes.DWORD()
        user32.GetClassNameW(handle, name, 64)
        dwmapi.DwmGetWindowAttribute(handle, 14, ctypes.byref(cloaked), 4)
        return name.value not in ("Progman", "WorkerW") and not cloaked.value


def open_part(place, windows):
    """The part of a screen where the desktop shows, from its corner. windows: see desktop_icons.windows_above()."""
    whole = QRegion(QRect(0, 0, round(place.width / place.scale), round(place.height / place.scale)))
    for left, top, right, bottom in windows:
        whole -= QRegion(QRectF((left - place.left) / place.scale, (top - place.top) / place.scale, (right - left) / place.scale, (bottom - top) / place.scale).toAlignedRect())
    return whole
