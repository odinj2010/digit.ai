"""The bag of Desktop Quest: one window with two tabs, what the party carries and who wears what. And the pictures of all items.

Items can be clicked or dragged. What they do is decided in quest_gear.py. This only shows it.
"""
import math
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPen

import quest_art as art
import quest_beasts as beasts
import quest_gear as gear
import quest_rules as rules
import quest_srd as srd

TEXT, SOFT, GOOD, BAD, GOLD = QColor("#eef2fb"), QColor("#a4afc6"), QColor("#7dff9a"), QColor("#ff6b7a"), QColor("#ffd23f")
CELL = 74
HARMS = {"fire": "#ff8a2b", "cold": "#9be8ff", "poison": "#8dff5a", "radiant": "#fff4b8", "force": "#c79bff", "piercing": "#e8d9b0"}
LEFT, RIGHT = ("head", "weapon", "trinket"), ("armor", "off", "trinket2") # Where the slots are around the hero


def color_of(item):
    """Its own color: of what it does if it's magic, or from its name."""
    magic = srd.ITEMS.get(item["name"], {}) if item.get("magic") else {}
    return QColor(HARMS[magic["harm"]]) if magic.get("harm") in HARMS else QColor.fromHsv(sum(map(ord, item["name"])) * 37 % 360, 130, 215)


def edge_of(item):
    """The color of its frame, which says how good it is."""
    return QColor("#c79bff") if item.get("magic") else QColor(["#8b93ab", "#6fcf7f", "#5fa8ff", "#ffb52b"][min(3, item["price"] // 200)])


# --- Pictures, each about one unit wide around 0, 0 ---

def draw_item(painter, item, clock=0.0):
    """item: from the game, or the name of something that is used up."""
    b = beasts.Brush(painter, clock, 0)
    if isinstance(item, str): return {"potions": potion, "batteries": battery, "torches": torch, "lantern": lantern}[item](b)
    color, name = color_of(item), item["name"].lower()
    own = srd.ITEMS.get(item["name"], {}).get("picture") if item.get("magic") else ""
    if own: return art.draw_picture(painter, own, clock)
    if item.get("magic"): art.glow(painter, 0, 0, 0.95, color, 0.45 + 0.1 * math.sin(clock * 2))
    picture = next((picture for words, picture in LOOKS.items() if any(word in name for word in words.split())), None) or {"weapon": sword, "armor": vest, "off": shield, "head": helmet, "story": pearl}.get(item["slot"], ring)
    picture(b, color)


def potion(b):
    b.box("#e9f2ff", -0.14, -0.72, 0.28, 0.4, 0.04)
    b.blob(0, 0.2, 0.5, 0.48, "#e9f2ff")
    b.blob(0, 0.27, 0.4, 0.36, "#ff4d6d", 0)
    b.box(beasts.WOOD, -0.17, -0.84, 0.34, 0.16, 0.04)


def battery(b):
    b.box("#c9ced8", -0.13, -0.78, 0.26, 0.18, 0.04)
    b.box("#4caf6d", -0.38, -0.62, 0.76, 1.36, 0.12)
    b.poly("#ffe95c", (0.08, -0.42), (-0.22, 0.12), (0.0, 0.12), (-0.08, 0.52), (0.24, -0.06), (0.02, -0.06), line=0.03)


def torch(b):
    art.glow(b.painter, 0.24, -0.42, 0.6, "#ff9a3d", 0.6)
    b.line(beasts.WOOD, 0.16, (-0.44, 0.7), (0.16, -0.18))
    b.poly("#ff8a2b", (0.0, -0.2), (-0.02, -0.5), (0.22, -0.92), (0.46, -0.52), (0.4, -0.16))
    b.poly("#ffe95c", (0.12, -0.22), (0.12, -0.44), (0.22, -0.64), (0.34, -0.42), (0.3, -0.2), line=0)


def lantern(b):
    art.glow(b.painter, 0, 0.1, 0.8, "#ffd98a", 0.6)
    b.curve(beasts.IRON, 0.05, (-0.26, -0.44), (-0.26, -0.96), (0.26, -0.96), (0.26, -0.44))
    b.box("#5a6273", -0.36, -0.5, 0.72, 0.18)
    b.box("#ffe9a8", -0.28, -0.32, 0.56, 0.8, 0.02)
    b.box("#5a6273", -0.36, 0.48, 0.72, 0.2)


def sword(b, color):
    b.poly(beasts.IRON, (-0.32, 0.28), (0.48, -0.74), (0.7, -0.8), (0.64, -0.58), (-0.16, 0.42))
    b.line(color, 0.05, (-0.18, 0.28), (0.5, -0.58))
    b.line("#ffd23f", 0.12, (-0.46, 0.14), (-0.02, 0.56))
    b.line(beasts.WOOD, 0.13, (-0.28, 0.4), (-0.58, 0.74))


def daggers(b, color):
    for side in (-1, 1):
        b.poly(beasts.IRON, (side * -0.06, 0.18), (side * 0.4, -0.66), (side * 0.58, -0.78), (side * 0.54, -0.56), (side * 0.12, 0.28))
        b.line(color, 0.09, (side * -0.14, 0.1), (side * 0.16, 0.34))
        b.line(beasts.WOOD, 0.11, (side * -0.02, 0.28), (side * -0.24, 0.66))


def staff(b, color):
    b.line(beasts.WOOD, 0.13, (-0.44, 0.8), (0.24, -0.38))
    art.glow(b.painter, 0.34, -0.54, 0.42, color, 0.8)
    b.blob(0.34, -0.54, 0.22, 0.22, color)


def wand(b, color):
    b.line("#5b3a20", 0.12, (-0.5, 0.6), (0.3, -0.34))
    art.glow(b.painter, 0.42, -0.48, 0.5, color, 0.9)
    b.poly(color, (0.42, -0.84), (0.5, -0.58), (0.76, -0.48), (0.5, -0.38), (0.42, -0.12), (0.34, -0.38), (0.08, -0.48), (0.34, -0.58), line=0.03)


def bow(b, color):
    b.curve(color, 0.11, (-0.5, -0.66), (0.66, -0.66), (0.66, 0.66), (-0.5, 0.66))
    b.painter.setPen(art.pen(0.03, "#ffffff"))
    b.painter.drawLine(QPointF(-0.5, -0.66), QPointF(-0.5, 0.66))
    b.line(beasts.WOOD, 0.05, (-0.7, 0), (0.7, 0))
    b.poly(beasts.IRON, (0.66, -0.12), (0.92, 0), (0.66, 0.12), line=0.03)


def mace(b, color):
    b.line(beasts.WOOD, 0.13, (-0.52, 0.74), (0.18, -0.2))
    for i in range(8): b.line(beasts.IRON, 0.09, (0.3, -0.36), (0.3 + 0.42 * math.cos(i * math.pi / 4), -0.36 + 0.42 * math.sin(i * math.pi / 4)))
    b.blob(0.3, -0.36, 0.3, 0.3, color)


def cannon(b, color):
    b.box("#e4e9f2", -0.7, -0.3, 0.9, 0.62, 0.2)
    b.box("#4d5263", 0.16, -0.22, 0.44, 0.46, 0.05)
    b.box(color, -0.5, -0.12, 0.5, 0.24, 0.1)
    art.glow(b.painter, 0.66, 0.01, 0.34, color, 1.0)


def vest(b, color):
    b.poly(color, (-0.34, -0.66), (-0.14, -0.5), (0.14, -0.5), (0.34, -0.66), (0.72, -0.36), (0.5, -0.06), (0.46, 0.7), (-0.46, 0.7), (-0.5, -0.06), (-0.72, -0.36))
    b.line("#2b2a3a", 0.03, (0, -0.46), (0, 0.68))
    for y in (-0.16, 0.14, 0.44): b.blob(0.1, y, 0.05, 0.05, "#ffd23f", 0.02)


def cloak(b, color):
    b.poly(color, (-0.26, -0.68), (0.26, -0.68), (0.66, 0.72), (0.3, 0.56), (0.0, 0.76), (-0.3, 0.56), (-0.66, 0.72))
    b.poly(QColor(color).darker(150), (-0.1, -0.5), (0.1, -0.5), (0.2, 0.62), (0.0, 0.74), (-0.2, 0.62), line=0.03)
    b.blob(0, -0.52, 0.1, 0.1, "#ffd23f", 0.03)


def plate(b, color):
    b.poly("#aab4c6", (-0.4, -0.66), (-0.16, -0.5), (0.16, -0.5), (0.4, -0.66), (0.62, -0.3), (0.46, 0.0), (0.4, 0.62), (0.0, 0.8), (-0.4, 0.62), (-0.46, 0.0), (-0.62, -0.3))
    b.line(color, 0.07, (-0.3, 0.1), (0, 0.3), (0.3, 0.1))
    b.line("#8d97aa", 0.03, (0, -0.44), (0, 0.7))


def shield(b, color):
    b.poly("#c3cad6", (0, -0.82), (0.66, -0.56), (0.6, 0.16), (0, 0.84), (-0.6, 0.16), (-0.66, -0.56))
    b.poly(color, (0, -0.6), (0.48, -0.4), (0.44, 0.1), (0, 0.6), (-0.44, 0.1), (-0.48, -0.4), line=0.03)
    b.blob(0, -0.04, 0.16, 0.16, "#ffd23f", 0.04)


def deflector(b, color):
    art.glow(b.painter, 0, 0, 0.9, color, 0.5)
    b.poly(QColor(color).lighter(130), *((0.72 * math.cos(math.radians(60 * i)), 0.72 * math.sin(math.radians(60 * i))) for i in range(6)))
    b.poly("#e4e9f2", *((0.36 * math.cos(math.radians(60 * i)), 0.36 * math.sin(math.radians(60 * i))) for i in range(6)), line=0.04)


def orb(b, color):
    art.glow(b.painter, 0, -0.1, 0.95, color, 0.7)
    b.poly("#ffd23f", (-0.36, 0.74), (0.36, 0.74), (0.22, 0.4), (-0.22, 0.4))
    b.blob(0, -0.1, 0.54, 0.54, color)
    b.blob(-0.18, -0.3, 0.13, 0.1, "#ffffff", 0, True)


def quiver(b, color):
    for x in (-0.16, 0.02, 0.2):
        b.line(beasts.WOOD, 0.04, (x, -0.2), (x + 0.14, -0.8))
        b.poly("#fdfaf0", (x + 0.05, -0.62), (x + 0.24, -0.72), (x + 0.2, -0.9), (x + 0.06, -0.82), line=0.025)
    b.poly(color, (-0.3, -0.36), (0.42, -0.28), (0.2, 0.8), (-0.32, 0.72))
    b.line("#ffd23f", 0.05, (-0.3, -0.12), (0.36, -0.04))


def helmet(b, color):
    b.painter.setBrush(Qt.BrushStyle.NoBrush)
    b.fill("#aab4c6")
    b.painter.drawChord(QRectF(-0.62, -0.7, 1.24, 1.5), 0, 180 * 16)
    b.box("#8d97aa", -0.68, 0.0, 1.36, 0.2, 0.06)
    b.poly("#aab4c6", (-0.1, 0.1), (0.1, 0.1), (0.07, 0.6), (-0.07, 0.6), line=0.04)
    b.line(color, 0.1, (0, -0.7), (0, -0.06))


def hood(b, color):
    b.poly(color, (0, -0.8), (0.5, -0.44), (0.62, 0.68), (-0.62, 0.68), (-0.5, -0.44))
    b.blob(0, 0.06, 0.34, 0.44, "#1b1826", 0.04, True)


def cap(b, color):
    b.fill(color)
    b.painter.drawChord(QRectF(-0.62, -0.56, 1.14, 1.3), 0, 180 * 16)
    b.poly(QColor(color).darker(130), (0.3, 0.02), (0.86, 0.1), (0.84, 0.26), (0.24, 0.22))
    b.blob(-0.05, -0.56, 0.08, 0.06, "#ffd23f", 0.03)


def goggles(b, color):
    b.line("#6f4526", 0.12, (-0.84, -0.1), (0.84, -0.1))
    for x in (-0.36, 0.36):
        b.blob(x, 0, 0.34, 0.34, "#5a6273")
        b.blob(x, 0, 0.23, 0.23, "#7dff9a", 0.03)


def band(b, color):
    b.curve("#ffd23f", 0.14, (-0.7, -0.1), (-0.4, 0.34), (0.4, 0.34), (0.7, -0.1))
    b.poly("#c79bff", (0, -0.02), (0.18, 0.2), (0, 0.44), (-0.18, 0.2), line=0.04)


def ring(b, color):
    b.painter.setBrush(Qt.BrushStyle.NoBrush)
    for wide, ink in ((0.27, art.INK), (0.19, "#ffd23f")):
        b.painter.setPen(art.pen(wide, ink))
        b.painter.drawEllipse(QPointF(0, 0.2), 0.42, 0.42)
    b.poly(color, (-0.24, -0.4), (-0.12, -0.64), (0.12, -0.64), (0.24, -0.4), (0, -0.12))


def amulet(b, color):
    b.curve("#ffd23f", 0.05, (-0.5, -0.76), (-0.46, 0.0), (-0.1, 0.1), (0, 0.14))
    b.curve("#ffd23f", 0.05, (0.5, -0.76), (0.46, 0.0), (0.1, 0.1), (0, 0.14))
    b.blob(0, 0.36, 0.3, 0.3, "#ffd23f")
    b.blob(0, 0.36, 0.18, 0.18, color, 0.03)


def stick(b, color):
    b.box("#c9ced8", -0.2, -0.8, 0.4, 0.4, 0.02)
    b.box(color, -0.3, -0.42, 0.6, 1.14, 0.12)
    for x in (-0.09, 0.09): b.box("#2b2a3a", x - 0.04, -0.68, 0.08, 0.1, 0, 0)


def coin(b, color):
    b.blob(0, 0, 0.62, 0.62, "#ffd23f")
    b.blob(0, 0, 0.46, 0.46, "#ffe58a", 0.03)
    art.write(b.painter, "1", 0.7, 0, 0.02, "#a8761b")


def badge(b, color):
    b.poly(color, *(((0.7 if i % 2 else 0.5) * math.cos(math.radians(22.5 * i)), (0.7 if i % 2 else 0.5) * math.sin(math.radians(22.5 * i))) for i in range(16)))
    b.blob(0, 0, 0.3, 0.3, "#fff4b8", 0.03)


def pearl(b, color):
    b.poly("#d9b3c9", (-0.74, 0.2), (0.74, 0.2), (0.4, 0.66), (-0.4, 0.66))
    art.glow(b.painter, 0, -0.06, 0.7, "#dff3ff", 0.8)
    b.blob(0, -0.06, 0.36, 0.36, "#f4f8ff")


def boots(b, color):
    for x in (-0.44, 0.16): b.poly(color, (x, -0.6), (x + 0.32, -0.6), (x + 0.32, 0.2), (x + 0.6, 0.36), (x + 0.6, 0.62), (x, 0.62))


def gloves(b, color):
    for side in (-1, 1):
        b.box("#8d97aa", side * 0.4 - 0.26, 0.1, 0.52, 0.56, 0.06)
        b.blob(side * 0.4, -0.16, 0.3, 0.32, "#aab4c6")
        b.line("#8d97aa", 0.1, (side * 0.14, -0.1), (side * 0.06, -0.36))


def globe(b, color):
    art.glow(b.painter, 0, 0, 0.98, "#ffe9a8", 1.0)
    b.blob(0, 0.03 * math.sin(b.clock * 2), 0.4, 0.4, "#fff4d0")


# Words in a name, and what it looks like. The first one that fits counts
LOOKS = {"daggers dagger": daggers, "staff": staff, "wand": wand, "oathbow bow": bow, "mace": mace, "cannon": cannon, "cloak": cloak, "adamantine plates case": plate, "vest hoodie": vest, "shield": shield, "deflector": deflector, "orb": orb, "quiver": quiver,
         "goggles visor": goggles, "headband": band, "hood": hood, "cap": cap, "helmet": helmet, "boots": boots, "gauntlets": gloves, "pearl": pearl, "driftglobe": globe, "amulet": amulet, "stick": stick, "coin": coin, "badge": badge, "tongue brand sword": sword}


class BagPage:
    """The part of QuestBoard that shows the bag. page "bag"; bag_tab: bag or gear."""

    def new_bag(self):
        self.bag_tab, self.picked_item, self.things, self.dragged = "bag", None, [], None # things: [(box, kind, value)], where kind is item, use or slot
        self.asks_drop = False

    def open_bag(self, tab=""):
        """tab: which one, or an empty text to close it, or to open the last one."""
        if self.page == "bag" and tab in ("", self.bag_tab): self.page = "game"
        elif self.game and not self.is_loading: self.page, self.bag_tab, self.shows_spells = "bag", tab or self.bag_tab, False
        self.picked_item, self.asks_drop, self.dragged = None, False, None
        if self.page != "bag" and self.game: # Everything has been seen
            for item in self.game.pack: item.pop("new", None)
        self.steps = []
        self.wake()

    def tell_or_do(self, answer):
        """answer: (events, what is wrong)."""
        events, problem = answer
        if problem: self.show_message(problem)
        else:
            for event in events:
                if event["kind"] == "log": self.show_message(event["text"])
            self.noise.emit("clang")
            self.do(self.game.after(events) if self.fight else events)
            if self.fight: self.page = "game" # It was this turn's action
        for each in self.game.party: self.sync_health(each)

    def wearer(self):
        self.member = min(self.member, len(self.game.party) - 1)
        return self.game.party[self.member]

    # --- The mouse ---

    def thing_under(self, point): return next(((box, kind, value) for box, kind, value in reversed(self.things) if box.contains(point)), None)

    def bag_press(self, point):
        found = self.thing_under(point)
        self.dragged = (*found[1:], QPointF(point)) if found else None

    def bag_release(self, point):
        """A click, or the end of a pull."""
        held, self.dragged = self.dragged, None
        if not held: return
        kind, value, start = held
        found = self.thing_under(point)
        if (point - start).manhattanLength() > 10:
            if kind == "item" and found and found[1] == "slot":
                fits = found[2] == value["slot"] or value["slot"] == "trinket" == found[2][:7]
                self.tell_or_do(self.game.wear(self.wearer(), value, found[2]) if fits else ([], f"{value['name']} doesn't go there."))
            elif kind == "slot" and (not found or found[1] == "item"): self.tell_or_do(self.game.take_off(self.wearer(), value))
        elif self.bag_tab == "gear": self.tell_or_do(self.game.wear(self.wearer(), value) if kind == "item" else self.game.take_off(self.wearer(), value))
        else:
            self.picked_item, self.asks_drop = value, False
            if kind == "item": value.pop("new", None)
        self.wake()

    # --- Pictures ---

    def draw_bag(self, painter):
        game, table = self.game, self.table().adjusted(12, 12, -12, -12)
        self.buttons = [b for b in self.buttons if b[0].y() > table.bottom() or not table.contains(b[0].center())]
        self.things = []
        self.plate(painter, table, QColor(24, 26, 44, 252), QColor(255, 210, 63, 110), 12)
        for number, (tab, name) in enumerate((("bag", "Bag"), ("gear", "Equipment"))): self.button(painter, QRectF(table.x() + 14 + number * 146, table.y() + 12, 138, 34), name, lambda t=tab: self.open_bag(t) if t != self.bag_tab else None, is_on=self.bag_tab == tab, size=15)
        self.words(painter, QRectF(table.x() + 320, table.y() + 12, table.width() - 440, 34), f"{game.bag['gold']} gold" + ("   You're in the shop, so you can sell things" if game.is_at_shop else ""), 14, GOLD, Qt.AlignmentFlag.AlignVCenter, bold=True)
        self.button(painter, QRectF(table.right() - 96, table.y() + 12, 82, 34), "Close", self.open_bag)
        inside = table.adjusted(16, 60, -16, -14)
        if self.bag_tab == "bag": self.draw_items(painter, inside)
        else: self.draw_gear(painter, inside)
        if self.dragged and (self.mouse - self.dragged[2]).manhattanLength() > 10:
            held = self.dragged[1] if self.dragged[0] == "item" else self.wearer().gear.get(self.dragged[1]) if self.dragged[0] == "slot" else None
            if held: self.picture_of(painter, held, self.mouse, 58)

    def picture_of(self, painter, item, point, size):
        self.at(painter, point, size)
        draw_item(painter, item, self.clock)
        painter.restore()

    def cell(self, painter, box, item, kind, value, count=0, is_on=False, dim=False):
        """One square with an item in it, or an empty one."""
        over = box.contains(self.mouse)
        self.plate(painter, box, QColor("#3b3f6e") if is_on else QColor("#2f3458") if over and item else QColor("#1c1e33"), GOLD if is_on else edge_of(item) if isinstance(item, dict) else QColor(255, 255, 255, 60 if item else 28), 8)
        if item:
            painter.setOpacity(0.35 if dim else 1)
            self.picture_of(painter, item, box.center(), box.width() * 0.66)
            painter.setOpacity(1)
        if count > 1: self.words(painter, box.adjusted(0, 0, -6, -3), str(count), 15, TEXT, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, bold=True)
        if isinstance(item, dict) and item.get("new"):
            painter.setPen(QPen(art.INK, 1.5))
            painter.setBrush(GOLD)
            painter.drawEllipse(QPointF(box.right() - 9, box.y() + 9), 5.5, 5.5)
        if kind: self.things.append((box, kind, value))
        return over

    def grid_of(self, painter, area, found):
        """Squares next to each other. found: [(item, kind, value, count, dim)]. Returns what is under the mouse."""
        across, under = max(3, int((area.width() + 8) // (CELL + 8))), None
        rows = max(1, int((area.height() + 8) // (CELL + 8)))
        while len(found) < across * min(rows, 3): found.append((None, "", None, 0, False))
        size = CELL if len(found) <= across * rows else CELL * math.sqrt(across * rows / len(found)) * 0.94 # Everything fits, however much it is
        across = max(3, int((area.width() + 8) // (size + 8)))
        for number, (item, kind, value, count, dim) in enumerate(found):
            box = QRectF(area.x() + number % across * (size + 8), area.y() + number // across * (size + 8), size, size)
            if self.cell(painter, box, item, kind, value, count, value is not None and value is self.picked_item, dim) and item: under = item
        return under

    def draw_items(self, painter, area):
        game = self.game
        wide = area.width() * 0.56
        found = [(what, "use", what, game.bag[what], False) for what in gear.used_up() if game.bag.get(what)] + [(item, "item", item, 0, False) for item in game.pack]
        if self.picked_item is not None and not any(value is self.picked_item for _, _, value, _, _ in found): self.picked_item = None
        if self.picked_item is None and found: self.picked_item = found[0][2]
        self.grid_of(painter, QRectF(area.x(), area.y(), wide, area.height()), found)
        box = QRectF(area.x() + wide + 18, area.y(), area.width() - wide - 18, area.height())
        self.plate(painter, box, QColor("#20233c"), QColor(255, 255, 255, 40), 10)
        item = self.picked_item
        if item is None: return self.words(painter, box, "Your bag is empty.", 15, SOFT, Qt.AlignmentFlag.AlignCenter)
        inner, y = box.adjusted(16, 14, -16, -14), box.y() + 14
        self.picture_of(painter, item, QPointF(inner.x() + 44, y + 44), 74)
        if isinstance(item, str): self.draw_use(painter, item, inner, y)
        else: self.draw_about(painter, item, inner, y)

    def title(self, painter, inner, y, name, text, color=GOLD):
        """Next to the picture. Returns where to go on."""
        x, wide = inner.x() + 98, inner.width() - 98
        tall = self.tall_of(name, 18, wide, bold=True)
        self.words(painter, QRectF(x, y + 4, wide, tall + 4), name, 18, color, bold=True, wrap=True)
        more = self.tall_of(text, 13.5, wide)
        self.words(painter, QRectF(x, y + tall + 10, wide, more + 4), text, 13.5, TEXT, wrap=True)
        return y + max(98, tall + more + 24)

    def draw_use(self, painter, what, inner, y):
        """Something that is used up: who gets it?"""
        game, count = self.game, self.game.bag[what]
        name, text = gear.used_up()[what]
        y = self.title(painter, inner, y, f"{name}" + (f", {count} left" if what != "lantern" else ""), text)
        if what in ("torches", "lantern"):
            can = bool(game.dungeon and not game.has_light() and not self.is_busy and not game.card and (not self.fight or self.is_users_turn and not self.fight.has_acted))
            kind = "torch" if what == "torches" else "lantern"
            self.button(painter, QRectF(inner.x(), y, inner.width(), 40), "Light it", lambda: (setattr(self, "page", "game"), self.do(game.do_light(kind, "hero"))), can, note="" if can else "It's bright enough here" if not game.dungeon else "There's light already" if game.has_light() else "Not now")
            return
        for member in game.party:
            part, most = (member.health, member.most_health) if what == "potions" else (member.energy, member.most_energy)
            can = not self.is_busy and not game.card and (part < most or what == "batteries" and member.lamp and member.charge <= rules.land.LAMP_CHARGE - 30)
            if self.fight: can = can and self.is_users_turn and not self.fight.has_acted and rules.far(rules.spot(self.fight.now), rules.spot(member)) <= 1
            self.button(painter, QRectF(inner.x(), y, inner.width(), 42), f"Use it on {member.name}", lambda m=member: self.use_on(what, m), can, note=f"{part} of {most} {'health' if what == 'potions' else 'energy'}")
            y += 48
        if self.fight: self.words(painter, QRectF(inner.x(), y, inner.width(), 36), "In a fight this takes your action, and only works on you or somebody right next to you.", 12.5, SOFT, wrap=True)
        y += 40
        self.button(painter, QRectF(inner.x(), y, inner.width(), 34), "On the quick button" if game.quick == what else "Put it on the quick button", lambda: setattr(game, "quick", what), game.quick != what, game.quick == what, size=13)

    def use_on(self, what, member):
        """A potion or battery for someone the user picked."""
        game = self.game
        events = game.after(self.fight.drink(game.bag, what, member)) if self.fight else game.drink(what, member)
        if self.fight or events and any(e["kind"] == "won" for e in events): self.page = "game"
        self.do(events)

    def draw_about(self, painter, item, inner, y):
        """A piece of gear: who can wear it, and what it changes."""
        game, x, wide = self.game, inner.x(), inner.width()
        if item["slot"] == "story": return self.title(painter, inner, y, item["name"], gear.special_of(item) or "It must be good for something.")
        y = self.title(painter, inner, y, item["name"], rules.describe_item(item)[len(item["name"]) + 2:-1] + f". Worth {item['price'] // 2} gold.", edge_of(item).lighter(115))
        for member in game.party:
            problem = gear.why_not(member, item)
            slot = gear.slot_for(member, item)
            if problem:
                self.words(painter, QRectF(x + 4, y, wide, 20), f"{member.name}: {problem[0].lower()}{problem[1:]}", 12.5, QColor("#6d7488"))
                y += 24
                continue
            self.button(painter, QRectF(x, y, wide, 32), f"Give it to {member.name}", lambda m=member: self.tell_or_do(game.wear(m, item)), not self.is_busy, size=13.5)
            y = self.draw_changes(painter, x + 6, y + 35, wide - 6, gear.changes(member, item, slot), gear.special_of(member.gear[slot])) + 7
        y = max(y, inner.bottom() - 36)
        half = (wide - 8) / 2
        if game.is_at_shop: self.button(painter, QRectF(x, y, half, 34), f"Sell it for {item['price'] // 2} gold", lambda: self.do(game.sell(item)), color="#7a5c1e", size=13)
        self.button(painter, QRectF(x + half + 8, y, half, 34), "Really? It's gone then" if self.asks_drop else "Throw it away", lambda: self.do(game.throw_away(item)) if self.asks_drop else setattr(self, "asks_drop", True), color="#8a2f3c" if self.asks_drop else "#38405f", size=13)

    def draw_changes(self, painter, x, y, wide, changed, lost=""):
        """What gets better and what gets worse, in green and red."""
        at = x
        if not changed and not lost: self.words(painter, QRectF(x, y, wide, 18), "Changes no numbers", 12.5, SOFT)
        for name, before, after in changed:
            text = f"{name} {before} to {after}"
            much = self.wide_of(text, 13) + 16
            if at > x and at + much > x + wide: at, y = x, y + 18
            self.words(painter, QRectF(at, y, much, 18), text, 13, GOOD if after > before else BAD, bold=True)
            at += much
        y += 20
        if lost:
            tall = self.tall_of(f"Loses: {lost}", 12, wide)
            self.words(painter, QRectF(x, y, wide, tall + 2), f"Loses: {lost}", 12, BAD, wrap=True)
            y += tall + 4
        return y

    def draw_gear(self, painter, area):
        """One hero, the slots around them, and what fits from the bag."""
        game, member = self.game, self.wearer()
        tab = min(150, area.width() / len(game.party) - 6)
        for number, each in enumerate(game.party): self.button(painter, QRectF(area.x() + number * (tab + 6), area.y(), tab, 30), each.name, lambda n=number: setattr(self, "member", n), is_on=each is member, size=13)
        area = area.adjusted(0, 42, 0, 0)
        names = gear.ROBOT_SLOTS if member.id == "digit" and member.lamp == "lamp" else gear.SLOTS
        left = QRectF(area.x(), area.y(), min(430, area.width() * 0.46), area.height())
        size, gap = min(86.0, (left.height() - 150) / 3 - 26), 26
        middle, under, held = left.center().x(), None, self.dragged[1] if self.dragged and self.dragged[0] == "item" else None
        for x, slots in ((left.x() + 18, LEFT), (left.right() - size - 18, RIGHT)):
            for row, slot in enumerate(slots):
                box = QRectF(x, area.y() + row * (size + gap), size, size)
                fits = held and (held["slot"] == slot or held["slot"] == slot[:7] == "trinket") and not gear.why_not(member, held)
                if self.cell(painter, box, member.gear[slot], "slot", slot, is_on=bool(fits)): under = slot
                if not member.gear[slot]: # What belongs there, very faint
                    painter.setOpacity(0.13)
                    self.picture_of(painter, {"name": "", "slot": slot[:7], "price": 0}, box.center(), size * 0.6)
                    painter.setOpacity(1)
                self.words(painter, QRectF(x - 24, box.bottom() + 2, size + 48, 18), names[slot], 12, SOFT, Qt.AlignmentFlag.AlignHCenter)
        tall = 3 * (size + gap)
        self.at(painter, QPointF(middle, area.y() + tall * 0.42), min(170, left.width() - 2 * size - 70))
        self.draw_member(painter, member, self.clock)
        painter.restore()
        self.words(painter, QRectF(left.x(), area.y() + tall * 0.8, left.width(), 20), member.class_name, 13, TEXT, Qt.AlignmentFlag.AlignHCenter, bold=True)
        self.words(painter, QRectF(left.x(), area.y() + tall * 0.8 + 18, left.width(), 18), f"level {member.level}", 12, SOFT, Qt.AlignmentFlag.AlignHCenter)
        # What is in the bag for this hero
        right = QRectF(left.right() + 18, area.y(), area.right() - left.right() - 18, area.height())
        fitting = sorted((i for i in game.pack if i["slot"] in gear.SLOTS), key=lambda i: (bool(gear.why_not(member, i)), list(gear.SLOTS).index(i["slot"]), -i["price"]))
        self.words(painter, QRectF(right.x(), right.y() - 2, right.width() - 160, 20), "In your bag. Click it, or drag it onto a slot", 13, SOFT)
        self.button(painter, QRectF(right.right() - 150, right.y() - 8, 150, 30), "Wear the best", lambda: self.wear_best(member), not self.fight and any(gear.is_better(member, i) for i in game.pack), size=12.5)
        over = self.grid_of(painter, QRectF(right.x(), right.y() + 30, right.width(), right.height() * 0.5), [(i, "item", i, 0, bool(gear.why_not(member, i))) for i in fitting])
        # What the mouse is on, and what it would change. Otherwise the numbers as they are
        y = right.y() + 40 + right.height() * 0.5
        box = QRectF(right.x(), y, right.width(), area.bottom() - y)
        self.plate(painter, box, QColor("#20233c"), QColor(255, 255, 255, 40), 10)
        x, y, wide = box.x() + 14, box.y() + 10, box.width() - 28
        about = member.gear[under] if under else over if isinstance(over, dict) else held
        if about:
            text = rules.describe_item(about)
            tall = self.tall_of(text, 14, wide, bold=True)
            self.words(painter, QRectF(x, y, wide, tall + 4), text, 14, edge_of(about).lighter(115), bold=True, wrap=True)
            y += tall + 8
            problem = gear.why_not(member, about)
            slot = under or gear.slot_for(member, about)
            if problem: self.words(painter, QRectF(x, y, wide, 20), problem, 13, BAD, bold=True)
            else:
                self.words(painter, QRectF(x, y, wide, 18), "Click to take it off:" if under else f"Instead of {member.gear[slot]['name']}:" if member.gear[slot] else "If you wear it:", 12.5, SOFT)
                self.draw_changes(painter, x, y + 20, wide, gear.changes(member, None if under else about, slot), gear.special_of(member.gear[slot]))
        else:
            for number, (name, value) in enumerate(n for n in gear.numbers(member).items() if n[0] not in rules.STATS.values()):
                at = QRectF(x + number % 2 * wide / 2, y + number // 2 * 22, wide / 2, 20)
                self.words(painter, at, name, 13, SOFT)
                self.words(painter, at.adjusted(wide * 0.27, 0, 0, 0), f"{value:+d}" if name in ("To hit", "Damage", "Saves") else str(value), 13.5, TEXT, bold=True)

    def wear_best(self, member):
        events = self.game.dress([member])
        self.tell_or_do((events, ""))
        self.message = f"{member.name} is wearing the best there is.", time.monotonic() + 2.5
