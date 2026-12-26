"""The board of Desktop Quest: a window over the desktop that shows the game and takes clicks and keys.

It covers the real desktop and never touches it. There is nothing to put back: when this window closes, also
in a crash, the desktop is as it was. Escape closes it at once.

The rules are in quest_rules.py. Every method of Game returns events, and this shows them one after the
other. `seen` holds what the user has seen so far, which is a little behind the game itself. What has to do
with Digit or files goes out as signals to quest.py.
"""
import math
import random
import time

from PyQt6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen, QTextOption
from PyQt6.QtWidgets import QWidget

import quest_art as art
import quest_bag
import quest_beasts
import quest_gear
import quest_land as land
import quest_rules as rules
import quest_scenery as scenery
import quest_shelf
import quest_srd as srd
import quest_story as story
from quest_rules import KINDS, SKILLS, STATS, STATUSES, describe_item, far, modifier, needed_for, spot

FRAME_MS, IDLE_MS = 33, 125
STEP_SECONDS = 0.24 # From one tile to the next, so everyone can be seen walking
TILE = 76 # Pixels, about the space between desktop icons
PAPER, DARK, LINE = QColor(24, 26, 42, 242), QColor(14, 15, 26), QColor(255, 255, 255, 46)
TEXT, SOFT, GOOD, BAD, GOLD = QColor("#eef2fb"), QColor("#a4afc6"), QColor("#7dff9a"), QColor("#ff6b7a"), QColor("#ffd23f")
MOVE_KEYS = {Qt.Key.Key_Up: (0, -1), Qt.Key.Key_W: (0, -1), Qt.Key.Key_Down: (0, 1), Qt.Key.Key_S: (0, 1), Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_A: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_D: (1, 0)}
# Kinds of attacks that fly through the air
FRIENDLY = ("heal", "revive", "boon") # Kinds of skills that are for friends
SPOTS = ("area", "zone", "step") # And those that need a tile
FLIES = {"arrow", "spark", "cannon", "spit", "frost", "lightning", "light"}
NOISES = {"slash": "slash", "bite": "throw", "whirl": "slash", "cannon": "shot", "spark": "shot", "arrow": "throw", "spit": "throw", "fire": "big_shot", "burst": "big_shot", "heal": "uncloak", "summon": "rift", "lightning": "sizzle",
          "frost": "sizzle", "light": "shot", "shield": "clang", "smoke": "cloak", "arrows": "throw", "web": "throw", "thorns": "sizzle", "acid": "big_shot"}


class Seen:
    """A figure as the user sees it now."""

    def __init__(self, unit):
        self.unit, self.x, self.y, self.health, self.up = unit, float(unit.x), float(unit.y), unit.health, unit.is_up
        self.hurt = self.fade = 0.0
        self.hop = self.stride = 0.0 # How high the step is now, and how many tiles it has walked
        self.side = 1 # Which way it looks: 1 right, -1 left


class QuestBoard(quest_bag.BagPage, quest_shelf.ShelfPage, QWidget):
    is_part_of_digit = True # For front.py: Digit, the game master, stands in front of the board

    left = pyqtSignal()
    changed = pyqtSignal() # Time to save
    noise = pyqtSignal(str)
    happened = pyqtSignal(str) # Something Digit may say a word about
    wants_folder = pyqtSignal(object) # A place, or ("down", path, name)
    wants_start = pyqtSignal(str, list, str, bool) # Class, scores, name, real names
    wants_hero = pyqtSignal(int) # One who waits, see pick["others"]
    wants_realm = pyqtSignal() # The desktop has to be read again
    shoots = pyqtSignal(object, object) # Digit's own shot: where to, and what to do when it arrives

    def __init__(self, digit_name="Digit"):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle("Desktop Quest")
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.digit_name = digit_name
        self.game, self.page = None, "title" # title, game, sheet or bag
        self.icons, self.wallpaper = {}, None # {number: QPixmap}
        self.digit_colors, self.digit_kind = {}, "robot"
        self.digit_can_shoot = lambda: False
        self.seat = 0, 0 # How wide and tall Digit is, so nothing important is behind it
        self.panel_on_right = True
        self.monsters = art.Monsters()
        self.buttons = [] # (box, what to do, enabled) of the last drawing
        self.mouse, self.under = QPointF(-1, -1), None
        self.queue, self.playing, self.steps = [], None, []
        self.seen, self.floats, self.effects, self.log = {}, [], [], []
        self.die = None # The throw on the table: (Roll or faces, when, words)
        self.lamp_color = QColor(art.LAMP)
        self.aiming = None # The skill the user picks a target for
        self.new_bag()
        self.new_shelf()
        self.shows_world, self.lore_number = False, 0 # In the journal of a campaign
        self.shows_spells = False # The list of spells is open
        self.member, self.shows_journal = 0, False # On the sheet
        self.banner, self.warning = ("", 0.0), "" # warning: above the buttons, for as long as the mouse is there
        self.ground, self.ground_key = None, None
        self.dark = self.dark_goal = self.dark_for = None # What lies over each tile of a dungeon: now, soon, and what that was made from
        self.route = None, [] # The way to the tile under the mouse
        self.is_loading, self.hides_names, self.message = False, False, ("", 0.0)
        self.scene_since = self.last = time.monotonic()
        self.next_play = self.next_save = 0.0
        self.is_unsaved = False # Something happened since the last save
        self.used = time.monotonic() # When the user last did something
        self.pick = {"species": "human", "kind": "knight", "rolls": [], "name": "", "names": True, "typing": False, "has_save": False, "others": [], "campaign": "", "title": quest_shelf.OURS}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # --- Where things are ---

    @property
    def clock(self): return time.monotonic() - self.scene_since

    @property
    def panel_wide(self): return max(230, min(320, round(self.width() * 0.2)))

    @property
    def bar_tall(self): return 74

    def table(self):
        """The part of the window for the map."""
        left = 0 if self.panel_on_right else self.panel_wide
        return QRectF(left, 0, self.width() - self.panel_wide, self.height() - self.bar_tall)

    def size_for_realm(self):
        """How many tiles fit."""
        table = self.table()
        return max(12, min(28, round(table.width() / TILE))), max(8, min(16, round(table.height() / TILE)))

    def grid(self):
        """(left, top, tile size) of the map."""
        ground, table = self.game.ground, self.table()
        cell = min(table.width() / ground.cols, table.height() / ground.rows)
        return table.left() + (table.width() - cell * ground.cols) / 2, table.top() + (table.height() - cell * ground.rows) / 2, cell

    def middle_of(self, x, y):
        left, top, cell = self.grid()
        return QPointF(left + (x + 0.5) * cell, top + (y + 0.5) * cell)

    def tile_at(self, point):
        if not self.game or not self.game.ground or not self.table().contains(point): return None
        left, top, cell = self.grid()
        x, y = math.floor((point.x() - left) / cell), math.floor((point.y() - top) / cell)
        return (x, y) if 0 <= x < self.game.ground.cols and 0 <= y < self.game.ground.rows else None

    @property
    def is_busy(self): return bool(self.queue or self.playing or self.is_loading)

    @property
    def fight(self): return self.game.fight if self.game else None

    @property
    def is_users_turn(self): return bool(self.fight and self.fight.is_users_turn and not self.is_busy and not self.game.card)

    # --- What quest.py uses ---

    def show_title(self, has_save, name="", others=()):
        """others: what to call the heroes who wait."""
        self.page = "title"
        self.pick.update(has_save=has_save, others=list(others), name=name[:16] or "Hero")
        if not self.pick["rolls"]: self.pick["rolls"] = rules.roll_stats(rules.Dice())
        self.wake()

    def show_game(self, game, events=()):
        self.game, self.page, self.is_loading = game, "game", False
        self.queue, self.playing, self.steps, self.floats, self.effects, self.die, self.aiming = [], None, [], [], [], None, None
        self.new_scene()
        self.do(list(events))
        self.wake()

    def tell(self, text, color=TEXT, who=""):
        """A line in the log."""
        if text: self.log = (self.log + [(text, QColor(color), who)])[-60:]
        self.update()

    def log_to_save(self): return [[text, color.name(), who] for text, color, who in self.log[-40:]]

    def log_from_save(self, lines):
        self.log = [(str(text), QColor(color), str(who)) for text, color, who in lines]

    def show_message(self, text):
        self.message = text, time.monotonic() + max(3.5, len(text) / 16)
        self.update()

    def new_scene(self):
        self.scene_since = time.monotonic()
        self.ground_key = self.dark = self.dark_for = None
        self.monsters.known.clear()
        self.sync()

    def sync(self):
        """Shows everyone where they are in the game."""
        units = self.game.party + [f for f in (self.fight.foes if self.fight else []) + self.game.foes if f.is_up]
        self.seen = {unit.id: Seen(unit) for unit in units}

    def do(self, events):
        """Shows what happened. Everything the user does ends here."""
        self.used, self.is_unsaved = time.monotonic(), True
        self.queue += events
        self.wake()

    def wake(self):
        self.timer.start(FRAME_MS)
        self.update()

    # --- Time ---

    def tick(self):
        now = time.monotonic()
        seconds, self.last = max(0.0, min(0.2, now - self.last)), now
        if not self.isVisible() or self.isMinimized():
            self.timer.start(500)
            return
        try:
            if self.game and self.page not in ("title", "shelf"): self.go_on(now, seconds)
        except Exception as e: # The game must never close Digit
            print(f"Quest Error: {type(e).__name__}: {e}")
            self.queue, self.playing, self.steps = [], None, []
            self.sync()
        if self.game and self.page not in ("title", "shelf") and self.is_unsaved and not self.is_busy and now > self.next_save: # Also in the middle of a walk, so a crash costs nothing
            self.is_unsaved, self.next_save = False, now + 2
            self.changed.emit()
        calm = not (self.is_busy or self.steps or self.floats or self.effects or self.die or self.clock < 1.6 or now < self.banner[1] or self.fight and not self.is_users_turn or self.is_fading)
        self.timer.setInterval((IDLE_MS if self.isActiveWindow() else 400) if calm else FRAME_MS)
        self.update()

    @property
    def is_fading(self): return bool(self.game and self.game.dungeon and self.dark is not None and self.dark is not self.dark_goal)

    def go_on(self, now, seconds):
        if self.is_fading: # The light follows whoever carries it
            if self.dark.shape != self.dark_goal.shape: self.dark = self.dark_goal # Another dungeon
            self.dark = self.dark + (self.dark_goal - self.dark) * min(1.0, seconds * 9)
            if abs(self.dark - self.dark_goal).max() < 1.5: self.dark = self.dark_goal
        for seen in self.seen.values():
            seen.hurt = max(0.0, seen.hurt - seconds * 2.6)
            if not seen.up: seen.fade = min(1.0, seen.fade + seconds * 2.5)
        self.floats = [f for f in self.floats if now < f["until"]]
        self.effects = [e for e in self.effects if now < e["until"]]
        if self.die and now > self.die["until"]: self.die = None
        if self.playing:
            if self.advance(now): self.playing = None
        while not self.playing and self.queue:
            event = self.queue.pop(0)
            self.playing = self.begin(event, now)
            if self.playing and self.advance(now): self.playing = None
        if self.is_busy or not self.game: return
        if self.steps: self.walk_on()
        elif self.game.card: pass
        elif self.fight and not self.fight.is_users_turn and now > self.next_play and self.page == "game":
            self.queue += self.game.after(self.fight.play())
            self.is_unsaved = True
            self.next_play = now + 0.25
        elif self.is_users_turn and self.fight.steps_left <= 0 and not self.fight.can_do_more() and not self.aiming and not self.shows_spells: self.end_turn()

    def begin(self, event, now):
        """Starts to show an event. Returns what is going on now, or None if it is over at once."""
        kind, seen = event["kind"], self.seen.get(event.get("id"))
        if kind == "move" and seen:
            path = [(seen.x, seen.y)] + [tuple(tile) for tile in event["path"]]
            each, runs = STEP_SECONDS, 1
            if not self.fight or self.queue and any(e["kind"] == "fight" for e in self.queue): # Everybody walks at the same time
                together, runs = [(seen, path)], 3 # Whoever has to catch up is in a hurry
                while self.queue and self.queue[0]["kind"] == "move" and self.queue[0]["id"] in self.seen:
                    other = self.queue.pop(0)
                    figure = self.seen[other["id"]]
                    together.append((figure, [(figure.x, figure.y)] + [tuple(tile) for tile in other["path"]]))
            else: together = [(seen, path)]
            return {"kind": "move", "since": now, "paths": together, "seconds": each * max(1, max(len(p) - 1 for _, p in together) / runs)}
        if kind == "roll":
            roll = event["roll"]
            quick = roll.who not in [m.name for m in self.game.party]
            self.tell(f"{roll.who}, {roll.label}: {roll.describe()}. {'Critical!' if roll.is_critical else 'Fumble!' if roll.is_fumble else 'Yes!' if roll.works else 'No.'}", GOLD if roll.is_critical else GOOD if roll.works else BAD)
            self.die = {"roll": roll, "since": now, "rolls": 0.35 if quick else 0.55, "until": now + (1.5 if quick else 2.3)}
            self.noise.emit("chess_move")
            return {"kind": "roll", "since": now, "event": event, "seconds": 0.6 if quick else 1.0, "part": 0}
        if kind == "dice":
            self.die = {"faces": event["faces"], "since": now, "rolls": 0.7, "until": now + 2.6}
            self.tell(event["text"], GOLD)
            self.noise.emit("chess_move")
            return {"kind": "wait", "until": now + 1.4}
        if kind == "log": self.tell(event["text"], SOFT)
        elif kind == "hit" and seen:
            seen.health, seen.hurt = event["health"], 1.0
            self.float(seen, f"-{event['damage']}{'!' if event['critical'] else ''}", GOLD if event["critical"] else BAD if not seen.unit.is_foe else TEXT, 1.5 if event["critical"] else 1.0)
            self.noise.emit("hit" if seen.unit.is_foe else "bump")
            if event["critical"] and seen.unit.is_foe: self.happened.emit("critical")
            return {"kind": "wait", "until": now + 0.22}
        elif kind == "miss" and seen:
            self.float(seen, "Fumble!" if event["fumble"] else "Miss", SOFT)
            if event["fumble"]: self.happened.emit("fumble")
            return {"kind": "wait", "until": now + 0.2}
        elif kind == "heal" and seen:
            seen.health = event["health"]
            if event["amount"]: self.float(seen, f"+{event['amount']}", GOOD)
            self.effect("heal", spot(seen.unit), 0, 0.7)
            self.noise.emit("uncloak")
            return {"kind": "wait", "until": now + 0.12}
        elif kind == "fall" and seen:
            seen.up = False
            self.noise.emit("boss" if event["boss"] else "splat" if event["is_foe"] else "lose")
            self.tell(f"{rules.title_of(seen.unit, self.shows_names)} {'is beaten' if event['is_foe'] else 'is down'}!", TEXT if event["is_foe"] else BAD)
            if not event["is_foe"]: self.happened.emit("digit down" if seen.unit.id == "digit" else "down")
            return {"kind": "wait", "until": now + 0.3}
        elif kind == "rise" and seen:
            seen.up, seen.fade, seen.health = True, 0.0, event["health"]
            seen.x, seen.y = spot(seen.unit)
            self.tell(f"{seen.unit.name} is back on their feet.", GOOD)
        elif kind == "combo" and seen:
            self.show_banner(f"{'NEW COMBO: ' if event['is_new'] else ''}{event['name'].upper()}!")
            self.effect(event["look"], event["tile"], event["radius"], 0.9)
            self.noise.emit("big_shot")
            self.happened.emit("new combo" if event["is_new"] else "combo")
            return {"kind": "wait", "until": now + (1.0 if event["is_new"] else 0.6)}
        elif kind == "status" and seen: self.float(seen, STATUSES[event["status"]], QColor("#9be8ff"), 0.8)
        elif kind == "spawn":
            unit = (self.fight.unit(event["id"]) if self.fight else None) or next((f for f in self.game.foes if f.id == event["id"]), None)
            if unit:
                self.seen[unit.id] = Seen(unit)
                self.effect("summon", spot(unit), 0, 0.6)
                self.noise.emit("rift")
        elif kind == "skill" and seen:
            for tile in event.get("tiles", []): self.effect(event["look"], tuple(tile), 0, 0.75)
            if event["radius"] or event["look"] in ("heal", "shield", "smoke", "whirl"): self.effect(event["look"], event["tile"], event["radius"] if event["radius"] < 9 else 1, 0.75)
            self.float(seen, event["name"], art.LOOKS.get(event["look"], "#ffffff"), 0.9)
            self.tell(f"{rules.title_of(seen.unit, self.shows_names)}: {event['name']}!", art.LOOKS.get(event["look"], "#ffffff"))
            self.noise.emit(NOISES.get(event["look"], ""))
            return {"kind": "wait", "until": now + (0.5 if event["radius"] else 0.25)}
        elif kind == "fight":
            self.steps, self.aiming, self.shows_spells = [], None, False
            for foe in self.fight.foes if self.fight else []: self.seen.setdefault(foe.id, Seen(foe))
            self.show_banner("BOSS FIGHT!" if event["boss"] else "FIGHT!")
            self.noise.emit("boss" if event["boss"] else "startled")
            self.happened.emit("boss" if event["boss"] else "fight")
            return {"kind": "wait", "until": now + 0.9}
        elif kind == "turn" and seen:
            self.aiming, self.shows_spells = None, False
            if self.is_mine(seen.unit): self.changed.emit()
        elif kind == "won":
            self.show_banner("VICTORY!")
            self.tell(f"You won! {event['experience']} experience and {event['gold']} gold.", GOLD)
            self.noise.emit("win" if event["boss"] else "cheer")
            self.happened.emit("boss won" if event["boss"] else "won")
            return {"kind": "wait", "until": now + 0.7}
        elif kind == "lost":
            self.show_banner("DEFEATED")
            self.tell(f"Everyone wakes up at the inn. {event['gold']} gold is gone.", BAD)
            self.noise.emit("lose")
            self.happened.emit("lost")
            return {"kind": "wait", "until": now + 1.6}
        elif kind == "level" and seen:
            skill = f" New skill: {event['skill']}!" if event["skill"] else ""
            self.tell(f"{seen.unit.name} is level {event['level']} now!{skill}{' Spend your stat point on the sheet.' if seen.unit.points else ''}", GOLD)
            self.float(seen, "LEVEL UP!", GOLD, 1.3)
            self.effect("light", spot(seen.unit), 0, 0.9)
            self.noise.emit("powerup")
            if seen.unit is self.game.hero: self.happened.emit("level")
            return {"kind": "wait", "until": now + 0.35}
        elif kind == "found":
            self.tell(event["text"], GOLD)
            self.noise.emit("chess_check")
            if event["what"] == "item": self.happened.emit("item")
        elif kind == "key":
            self.show_banner(f"KEY {event['count']} OF {rules.KEYS_NEEDED}")
            self.tell(story.KEY_FOUND, GOLD)
            self.happened.emit("key")
            return {"kind": "wait", "until": now + 0.9}
        elif kind == "dew":
            self.show_banner("THE DEWDROP OF DAWN")
            self.tell(story.DEW_FOUND, GOLD)
            self.noise.emit("win")
            self.happened.emit("dew")
            self.changed.emit()
            return {"kind": "wait", "until": now + 1.8}
        elif kind == "no dew": self.tell(story.DEW_NOT_YET[min(event["tries"], 2) - 1], "#9be8ff")
        elif kind == "chapter":
            self.show_banner(f"CHAPTER {event['chapter']}")
            self.tell(event.get("told") or story.CHAPTER_WON, GOLD)
            self.noise.emit("powerup" if event.get("told") else "win")
            self.happened.emit("chapter told" if event.get("told") else "chapter")
            self.wants_realm.emit()
            return {"kind": "wait", "until": now + 1.5}
        elif kind == "enter":
            self.show_banner((event["title"] if self.shows_names else "Into the dungeon") + (f", floor {event['depth']}" if event["depth"] > 1 else ""))
            self.noise.emit("portal_open")
            self.happened.emit("enter")
            return {"kind": "wait", "until": now + 0.8}
        elif kind == "night":
            self.show_banner(f"DAY {event['day']}")
            self.tell("Everyone slept well. New monsters are about, and new wares are in the shop.", GOOD)
            self.happened.emit("night")
        elif kind == "joined":
            member = next(m for m in self.game.party if m.id == event["id"])
            self.seen[member.id] = Seen(member)
            self.tell(f"{member.name} the {member.class_name} joins you!", GOLD)
            self.noise.emit("cheer")
            self.happened.emit("joined")
        elif kind == "banner": # An empty one is only its noise
            if event["text"]: self.show_banner(event["text"])
            self.noise.emit(event["noise"])
            if event["text"]: return {"kind": "wait", "until": now + 0.8}
        elif kind == "pause": return {"kind": "wait", "until": now + event["seconds"]}
        elif kind == "says": self.happened.emit(event["what"])
        elif kind == "scene": self.new_scene()
        elif kind == "look":
            self.drop_gone()
            if not self.queue:
                for member in self.game.party: self.sync_health(member)
        elif kind in ("dark", "dim", "lit", "noise"):
            self.tell(event["text"], GOLD)
            if kind == "lit":
                self.effect("light", spot(seen.unit), 0, 0.9)
                self.noise.emit("uncloak")
            else: self.show_message(event["text"])
        elif kind == "card":
            self.steps = []
            self.noise.emit("blink")
        if kind in ("scene", "won", "level", "found", "key", "joined", "lost"): self.changed.emit()
        return None

    def advance(self, now):
        """Goes on with what is being shown. Returns True when it is over."""
        show = self.playing
        if show["kind"] == "wait": return now >= show["until"]
        part = min(1.0, (now - show["since"]) / show["seconds"])
        if show["kind"] == "move":
            for seen, path in show["paths"]:
                at = part * (len(path) - 1)
                i = min(int(at), len(path) - 2)
                (ax, ay), (bx, by), share = path[i], path[i + 1], at - i
                seen.x, seen.y, seen.hop = ax + (bx - ax) * share, ay + (by - ay) * share, math.sin(math.pi * share) if part < 1 else 0.0
                seen.stride = i + share if part < 1 else 0.0
                if bx != ax: seen.side = 1 if bx > ax else -1
                if part >= 1: seen.x, seen.y = path[-1]
            return part >= 1
        if show["kind"] == "roll":
            if show["part"] == 0 and part >= 1:
                event = show["event"]
                a, b, look = self.seen.get(event["id"]), self.seen.get(event.get("target")), event.get("look")
                if not (a and b and look): return True
                show["part"] = 1
                a.hop = 0.0
                if event["id"] == "digit" and look == "cannon" and self.digit_can_shoot():
                    show.update(part=2, until=now + 2.2)
                    self.shoots.emit(self.mapToGlobal(self.middle_of(b.x, b.y).toPoint()), lambda *_: show.update(until=0))
                    return False
                flies = look in FLIES
                self.effects.append({"look": look, "from": (a.x, a.y), "to": (b.x, b.y), "since": now, "until": now + (0.28 if flies else 0.3), "flies": flies})
                self.noise.emit(NOISES.get(look, "throw"))
                show.update(part=2, until=now + 0.26)
                return False
            return show["part"] == 2 and now >= show["until"]
        return True

    def drop_gone(self):
        """Forgets the figures that aren't in the game any more."""
        ids = {unit.id: unit for unit in self.game.party + self.game.foes}
        self.seen = {id: seen for id, seen in self.seen.items() if id in ids}
        for id, unit in ids.items():
            if id not in self.seen: self.seen[id] = Seen(unit)
            elif not self.is_busy: self.seen[id].x, self.seen[id].y = spot(unit)

    def float(self, seen, text, color, size=1.0):
        crowd = sum(f["seen"] is seen for f in self.floats)
        self.floats.append({"seen": seen, "text": text, "color": QColor(color), "size": size, "since": time.monotonic(), "until": time.monotonic() + 1.3, "row": crowd})

    def effect(self, look, tile, radius, seconds):
        now = time.monotonic()
        self.effects.append({"look": look, "to": tuple(tile), "radius": radius, "since": now, "until": now + seconds, "flies": False})

    def show_banner(self, text): self.banner = text, time.monotonic() + 1.5

    @property
    def shows_names(self): return self.game.uses_names and not self.hides_names

    def is_mine(self, unit): return not unit.is_foe and not unit.plays_itself

    # --- What the user does ---

    def walk_on(self):
        """The next step of a longer way."""
        if self.fight or self.game.card:
            self.steps = []
            return
        tile = self.steps.pop(0)
        events = self.game.step(*tile)
        if not events or any(e["kind"] not in ("move", "look") for e in events): self.steps = []
        self.do(events)

    def go_to(self, tile):
        """A click on the map while nobody fights."""
        path = self.game.path_to(*tile)
        blocked = not self.game.ground.is_floor(*tile)
        self.steps = path + ([tile] if blocked and (path and far(path[-1], tile) == 1 or not path and far(spot(self.game.hero), tile) == 1) else [])
        self.wake()

    def act(self, skill=None):
        """A button for an attack or skill."""
        self.shows_spells = False
        if not self.is_users_turn: return
        problem = self.fight.why_not(skill)
        if problem: return self.show_message(problem)
        if skill and (skill.kind in ("buff", "heal all", "again", "rush") or skill.kind in ("area", "zone") and not skill.reach or skill.kind == "heal" and not skill.reach):
            events = self.fight.use(skill, self.fight.now)
            if events: self.do(self.game.after(events))
            else: self.show_message("That does nothing right now.")
            return
        self.aiming = None if self.aiming is skill else skill
        if skill: self.show_message(f"{skill.name}: pick {'a friend' if skill.kind in FRIENDLY else 'a direction' if skill.shape else 'a spot' if skill.kind in SPOTS else 'a target'}.")
        self.update()

    def click_in_fight(self, tile):
        fight, unit, skill = self.fight, self.fight.now, self.aiming
        friendly = skill and skill.kind in FRIENDLY
        target = next((u for u in fight.units if spot(u) == tile and (u.is_foe and u.is_up and fight.is_seen(u) if not friendly else not u.is_foe and (skill.lifts or u.is_up == (skill.kind != "revive")))), None)
        if skill and skill.kind in SPOTS:
            if fight.why_not(skill): return self.show_message(fight.why_not(skill))
            events = fight.use(skill, tile=tile)
            if not events: return self.show_message("That doesn't work there.")
        elif target:
            if fight.why_not(skill): return self.show_message(fight.why_not(skill))
            events, reach = [], fight.reach_of(unit, skill)
            if target is not unit and not fight.in_reach(spot(unit), target, reach): # Goes closer first
                ways = {t: path for t, path in fight.reachable().items() if fight.in_reach(t, target, reach)}
                if not ways: return self.show_message("Too far away for this turn. Move closer first.")
                goal = min(ways, key=lambda t: (sum(map(len, fight.partings(unit, ways[t]).values())), len(ways[t])))
                events = fight.move(goal)
                if spot(unit) != goal or fight.result: # A parting attack got in the way
                    self.aiming = None
                    return self.do(self.game.after(events))
            events += fight.use(skill, target)
            if not events: return self.show_message(f"{target.name} is fine already." if friendly else "That's out of reach.")
        else:
            unseen = next((f for f in fight.foes if f.is_up and spot(f) == tile and not fight.is_seen(f)), None)
            if unseen: # As far towards the noise as it gets
                ways = fight.reachable()
                path = [t for t in fight.way_to(unit, unseen) if t in ways and t != spot(unit)]
                if path: tile = path[-1]
            events = fight.move(tile)
            if not events: return self.show_message("Too far for this turn." if fight.steps_left else "No steps left in this turn.")
        self.aiming, self.message = None, ("", 0.0)
        self.do(self.game.after(events))

    def end_turn(self):
        if self.is_users_turn: self.do(self.game.after(self.fight.next_turn()))

    def drink(self, what):
        game, unit = self.game, self.fight.now if self.fight else None
        if self.fight:
            if not self.is_users_turn: return
            if self.fight.has_acted: return self.show_message(self.fight.why_not(None))
            down = next((m for m in game.party if not m.is_up and far(spot(m), spot(unit)) <= 1), None) if what == "potions" else None
            events = game.after(self.fight.drink(game.bag, what, down or unit))
        else:
            if self.is_busy or game.card: return
            who = min(game.party, key=lambda m: m.health / m.most_health if what == "potions" else min(m.energy / m.most_energy, m.charge / land.LAMP_CHARGE if m.lamp else 1))
            events = game.drink(what, who)
        if events: self.do(events)
        else: self.show_message("There's none left." if not game.bag[what] else "Nobody needs that right now.")

    def spells_of(self):
        """Who the list of spells is about, and what they know."""
        unit = self.fight.now if self.fight and self.fight.now and self.is_mine(self.fight.now) else self.game.party[min(self.member, len(self.game.party) - 1)]
        return unit, [s for s in unit.spells if not (self.fight and s.kind == "utility")]

    def open_spells(self):
        self.shows_spells, self.aiming = not self.shows_spells, None
        self.wake()

    def mend(self):
        """Someone heals the one who needs it most, outside of a fight."""
        if self.fight or self.is_busy or self.game.card: return
        events = self.game.mend()
        if events: self.do(events)
        else: self.show_message("Nobody is hurt." if all(m.health >= m.most_health for m in self.game.party) else "Nobody can heal now. That takes a healing skill and energy. Potions work too.")

    def make_light(self):
        """A torch, a lantern or a spell, or out with it."""
        game = self.game
        if not game.dungeon: return self.show_message("It's bright enough out here.")
        if self.is_busy or game.card or self.fight and not self.is_users_turn: return
        events = game.ask_light()
        if events: self.do(events)
        else: self.show_message(self.fight.why_not(None) if self.fight and self.fight.has_acted else "Nothing left that gives light. Shops sell torches.")

    def flee(self):
        if not self.is_users_turn: return
        events = self.fight.flee()
        if events: self.do(self.game.after(events))
        else: self.show_message(self.fight.why_not(None))

    def choose(self, action):
        if self.is_busy or not self.game.card: return
        if action[0] == "enter" or action[0] == "down":
            self.game.card, self.is_loading = None, True
            self.wants_folder.emit(self.game.place if action[0] == "enter" else action)
        elif action[0] == "open bag": self.open_bag("bag") # The shop's card stays behind it
        else: self.do(self.game.choose(action))
        self.update()

    def switch_digit(self):
        self.game.digit.plays_itself = not self.game.digit.plays_itself
        self.changed.emit()

    def open_journal(self):
        """The story so far, and the combos that the user found."""
        self.page, self.shows_journal = "sheet", True
        self.wake()

    def open_sheet(self, number=0):
        self.shows_journal = False
        self.page, self.member = ("sheet", number) if self.page in ("game", "bag") or number != self.member else ("game", 0)
        self.wake()

    def mousePressEvent(self, event):
        self.used = time.monotonic()
        if event.button() == Qt.MouseButton.RightButton:
            self.aiming, self.steps, self.shows_spells = None, [], False
            if self.page in ("sheet", "bag"): self.page = "game"
            self.wake()
            return
        if event.button() != Qt.MouseButton.LeftButton: return
        self.pick["typing"] = False
        for box, action, enabled in reversed(self.buttons):
            if box.contains(event.position()):
                if enabled and action: action()
                self.wake()
                return
        if self.page == "bag" and self.game and not self.is_busy: return self.bag_press(event.position())
        if self.page != "game" or not self.game or self.game.card: return
        if self.playing: # Hurry up
            if self.playing["kind"] == "wait": self.playing["until"] = 0
            elif self.playing["kind"] == "roll" and self.playing["part"] == 0: self.playing["seconds"] = 0.01
            self.steps = []
            return
        tile = self.tile_at(event.position())
        if tile is None or self.is_busy: return
        if self.fight:
            if self.is_users_turn: self.click_in_fight(tile)
        else: self.go_to(tile)

    def mouseReleaseEvent(self, event):
        if self.page == "bag" and event.button() == Qt.MouseButton.LeftButton: self.bag_release(event.position())

    def mouseMoveEvent(self, event):
        self.mouse = event.position()
        if self.page == "bag": self.update()
        over = next((box for box, action, enabled in reversed(self.buttons) if enabled and action and box.contains(self.mouse)), None)
        under = over and (over.x(), over.y()) or self.tile_at(self.mouse)
        self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.ArrowCursor)
        if under != self.under:
            self.under = under
            self.update()

    def keyPressEvent(self, event):
        key = event.key()
        self.used = time.monotonic()
        if key == Qt.Key.Key_Escape: return self.leave()
        if self.page == "title": return self.type_name(event)
        if self.page == "shelf": return
        if not self.game: return
        if key == Qt.Key.Key_J: return self.open_journal() if self.page == "game" or not self.shows_journal else self.open_sheet(self.member)
        if key in (Qt.Key.Key_C, Qt.Key.Key_Tab): return self.open_sheet(self.member if self.page == "sheet" else 0)
        if key == Qt.Key.Key_I: return self.open_bag()
        if self.page in ("sheet", "bag"): return
        if self.game.card:
            number = key - Qt.Key.Key_1
            options = self.game.card["options"]
            if 0 <= number < len(options): self.choose(options[number][1])
            return
        if key == Qt.Key.Key_M: return self.open_spells()
        if self.shows_spells and Qt.Key.Key_1 <= key <= Qt.Key.Key_9:
            spells = self.spells_of()[1]
            if key - Qt.Key.Key_1 < len(spells): self.act(spells[key - Qt.Key.Key_1])
            return
        if key in MOVE_KEYS:
            dx, dy = MOVE_KEYS[key]
            unit = self.fight.now if self.fight else self.game.hero
            tile = unit.x + dx, unit.y + dy
            if self.fight:
                if self.is_users_turn: self.click_in_fight(tile)
            elif not self.is_busy: self.steps = [tile]
            elif not event.isAutoRepeat() or not self.steps: # The next step follows right after this one
                if self.playing and self.playing["kind"] == "move" and not self.queue: self.steps = [tile]
        elif self.is_users_turn and Qt.Key.Key_1 <= key <= Qt.Key.Key_6:
            choices = [None] + self.fight.now.skills
            if key - Qt.Key.Key_1 < len(choices): self.act(choices[key - Qt.Key.Key_1])
        elif key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter): self.end_turn()
        elif key == Qt.Key.Key_Q: self.drink(self.game.quick)
        elif key == Qt.Key.Key_P: self.drink("potions")
        elif key == Qt.Key.Key_B: self.drink("batteries")
        elif key == Qt.Key.Key_R: self.flee()
        elif key == Qt.Key.Key_L: self.make_light()
        elif key == Qt.Key.Key_H: self.mend()
        self.wake()

    def focusNextPrevChild(self, _): return False # Tab opens the sheet

    def type_name(self, event):
        name = self.pick["name"]
        if event.key() == Qt.Key.Key_Backspace: self.pick["name"] = name[:-1]
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.pick["has_save"] and not self.pick["typing"]: return self.wants_start.emit("", [], "", True)
            self.pick["typing"] = False
        elif event.text().isprintable() and event.text(): self.pick.update(name=(name + event.text())[:16], typing=True)
        self.update()

    def leave(self):
        """Out of the game at once. Everything is saved, and the desktop was there all the time."""
        self.hide()
        self.timer.stop()
        self.left.emit()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.timer.stop()
        self.left.emit()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow(): self.wake()

    # --- Drawing ---

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.TextAntialiasing)
        self.buttons = []
        try:
            painter.fillRect(self.rect(), DARK)
            if self.page == "shelf": self.draw_shelf(painter)
            elif self.page == "title" or not self.game: self.draw_title(painter)
            else:
                self.draw_map(painter)
                self.draw_panel(painter)
                self.draw_bar(painter)
                self.draw_die(painter)
                self.draw_banner(painter)
                if self.game.card and not self.is_busy and self.page == "game": self.draw_card(painter, self.game.card)
                if self.page == "sheet": self.draw_sheet(painter)
                if self.page == "bag": self.draw_bag(painter)
                if self.is_loading: self.words(painter, self.table(), "Opening the folder...", 24, TEXT, Qt.AlignmentFlag.AlignCenter, bold=True)
            self.draw_message(painter)
        except Exception as e: # An error that leaves a paintEvent would close Digit
            print(f"Quest Drawing Error: {type(e).__name__}: {e}")
        finally:
            painter.end()

    def words(self, painter, box, text, size, color=TEXT, align=Qt.AlignmentFlag.AlignLeft, bold=False, wrap=False):
        font = QFont("Segoe UI")
        font.setPixelSize(round(size))
        font.setBold(bold)
        painter.setFont(font)
        painter.setPen(QColor(color))
        if wrap:
            option = QTextOption(align)
            option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
            painter.drawText(box, text, option)
        else: painter.drawText(box, align, QFontMetricsF(font).elidedText(text, Qt.TextElideMode.ElideRight, box.width()))

    def wide_of(self, text, size, bold=True):
        font = QFont("Segoe UI")
        font.setPixelSize(max(8, round(size)))
        font.setBold(bold)
        return QFontMetricsF(font).horizontalAdvance(text)

    def tall_of(self, text, size, wide, bold=False):
        font = QFont("Segoe UI")
        font.setPixelSize(round(size))
        font.setBold(bold)
        return QFontMetricsF(font).boundingRect(QRectF(0, 0, wide, 9999), Qt.TextFlag.TextWordWrap | Qt.TextFlag.TextWrapAnywhere, text).height() + 2

    def plate(self, painter, box, color=PAPER, edge=LINE, round_=10):
        painter.setPen(QPen(QColor(edge), 1.2))
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(box, round_, round_)

    def button(self, painter, box, text, action, enabled=True, is_on=False, note="", size=14, color="#38405f"):
        over = enabled and box.contains(self.mouse)
        fill = QColor("#6a5cff") if is_on else QColor(color).lighter(135) if over else QColor(color)
        if not enabled: fill = QColor(40, 42, 58, 200)
        self.plate(painter, box, fill, QColor(255, 255, 255, 110 if over or is_on else 40), 8)
        ink = TEXT if enabled else QColor("#6d7488")
        inner = box.adjusted(8, 2, -8, -2)
        if note:
            self.words(painter, QRectF(inner.x(), inner.y() + inner.height() / 2 - size * 1.25, inner.width(), size * 1.4), text, size, ink, Qt.AlignmentFlag.AlignHCenter, bold=True)
            self.words(painter, QRectF(inner.x(), inner.y() + inner.height() / 2 + size * 0.12, inner.width(), size * 1.3), note, size * 0.8, SOFT if enabled else ink, Qt.AlignmentFlag.AlignHCenter)
        else: self.words(painter, inner, text, size, ink, Qt.AlignmentFlag.AlignCenter, bold=True)
        self.buttons.append((QRectF(box), action, enabled))

    def meter(self, painter, box, part, color, text=""):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 150))
        painter.drawRoundedRect(box, 3, 3)
        painter.setBrush(QColor(color))
        if part > 0: painter.drawRoundedRect(QRectF(box.x(), box.y(), max(3.0, box.width() * min(1.0, part)), box.height()), 3, 3)
        if text: self.words(painter, box, text, box.height() * 0.8, "#ffffff", Qt.AlignmentFlag.AlignCenter, bold=True)

    def at(self, painter, point, size):
        """From here on, 0, 0 is at this point, and one unit is half of size."""
        painter.save()
        painter.translate(point)
        painter.scale(size / 2, size / 2)

    # The map

    def draw_map(self, painter):
        game, table = self.game, self.table()
        left, top, cell = self.grid()
        ratio = self.devicePixelRatioF()
        key = game.ground, hash(tuple(game.dungeon.grid)) if game.dungeon else 0, round(table.width()), round(table.height()), ratio
        if key != self.ground_key:
            self.ground_key = key
            self.ground = (scenery.paint_dungeon(game.dungeon, cell, ratio, rules.number_from(game.dungeon.key, game.dungeon.title)) if game.dungeon
                           else scenery.paint_realm(game.realm, game.chapter, cell, left - table.left(), top - table.top(), table.width(), table.height(), ratio))
        painter.save()
        painter.setClipRect(table)
        painter.drawPixmap(QPointF(left, top) if game.dungeon else table.topLeft(), self.ground)
        if game.dungeon: scenery.draw_flames(painter, game.dungeon, self.clock, self.middle_of, cell, game.dungeon.sight)
        else: scenery.draw_glints(painter, game.realm, self.clock, self.middle_of, cell)
        if self.fight: self.draw_zones(painter, left, top, cell)
        if self.is_users_turn and self.page == "game": self.draw_reach(painter, left, top, cell)
        elif self.page == "game": self.draw_route(painter, cell)
        if game.dungeon: self.draw_things(painter, cell)
        else: self.draw_places(painter, cell)
        now = time.monotonic()
        for seen in sorted(self.seen.values(), key=lambda s: (s.y, s.x)): self.draw_figure(painter, seen, cell, now)
        if game.dungeon:
            self.draw_dark(painter, left, top, cell)
            self.draw_noises(painter, cell)
        else: self.draw_names(painter, cell)
        self.draw_goal(painter, cell)
        for effect in self.effects: self.draw_effect(painter, effect, cell, now)
        for note in self.floats:
            part = (now - note["since"]) / 1.3
            at = self.middle_of(note["seen"].x, note["seen"].y) - QPointF(0, cell * (0.45 + 0.5 * part) + note["row"] * 18)
            at.setY(max(table.top() + 18, at.y()))
            color = QColor(note["color"])
            color.setAlphaF(min(1.0, 2.2 * (1 - part)))
            for shift, ink in ((1.5, QColor(0, 0, 0, round(200 * color.alphaF()))), (0, color)):
                self.words(painter, QRectF(at.x() - 110 + shift, at.y() - 16 + shift, 220, 34), note["text"], max(13, cell * 0.27) * note["size"], ink, Qt.AlignmentFlag.AlignCenter, bold=True)
        if self.page == "game" and not game.card: self.draw_tip(painter, cell)
        painter.restore()

    def tile_box(self, tile, left, top, cell): return QRectF(left + tile[0] * cell + 2, top + tile[1] * cell + 2, cell - 4, cell - 4)

    def draw_zones(self, painter, left, top, cell):
        """Webs, roots, thorns and spirits on the ground."""
        for zone in self.fight.zones:
            for x, y in self.fight.tiles_of(zone):
                at, luck = self.middle_of(x, y), random.Random(x * 97 + y)
                if zone["look"] == "light":
                    turn = self.clock * 1.6 + x + y * 2
                    art.glow(painter, at.x() + math.cos(turn) * cell * 0.25, at.y() + math.sin(turn) * cell * 0.2, cell * 0.3, "#fff4b8", 0.6)
                    continue
                painter.setPen(QPen(QColor(235, 238, 245, 170) if zone["look"] == "web" else QColor(84, 130, 58, 235), max(1.2, cell * (0.02 if zone["look"] == "web" else 0.05)), cap=Qt.PenCapStyle.RoundCap))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                if zone["look"] == "web":
                    for i in range(4):
                        turn = i * math.pi / 4 + luck.random() * 0.3
                        painter.drawLine(at - QPointF(math.cos(turn), math.sin(turn)) * cell * 0.5, at + QPointF(math.cos(turn), math.sin(turn)) * cell * 0.5)
                    for size in (0.18, 0.36): painter.drawEllipse(at, cell * size, cell * size)
                else:
                    for _ in range(6):
                        foot = at + QPointF(luck.uniform(-0.42, 0.42), luck.uniform(-0.3, 0.45)) * cell
                        painter.drawLine(foot, foot + QPointF(luck.uniform(-0.1, 0.1), -luck.uniform(0.15, 0.3)) * cell)

    def draw_reach(self, painter, left, top, cell):
        """Where the one whose turn it is can go, and whom it can hit."""
        fight, unit, skill = self.fight, self.fight.now, self.aiming
        over = self.tile_at(self.mouse)
        ways = fight.reachable()
        painter.setPen(QPen(QColor(255, 255, 255, 105), 1.2)) # The grid is only here, and only while somebody chooses
        if not (skill and skill.kind in SPOTS):
            for tile in ways:
                painter.setBrush(QColor(110, 190, 255, 110 if tile == over else 50))
                painter.drawRect(QRectF(left + tile[0] * cell, top + tile[1] * cell, cell, cell))
            if over in ways:
                self.draw_dots(painter, ways[over], cell)
                for foe in {f.id: f for foes in fight.partings(unit, ways[over]).values() for f in foes if fight.is_seen(f)}.values():
                    self.words(painter, self.tile_box(spot(foe), left, top, cell).adjusted(0, -4, 0, 0), "!", cell * 0.42, BAD, Qt.AlignmentFlag.AlignLeft, bold=True)
                    self.warning = "Whoever has a red ! gets a parting attack if you walk there."
        if fight.why_not(skill): return
        reach = fight.reach_of(unit, skill)
        friendly = skill and skill.kind in FRIENDLY
        if skill and skill.kind in SPOTS:
            aims = over and far(spot(unit), over) <= reach and over != spot(unit)
            for x in range(fight.ground.cols):
                for y in range(fight.ground.rows):
                    if far(spot(unit), (x, y)) <= reach + (skill.radius if aims else 0) and not fight.ground.blocks_sight(x, y) and fight.ground.sees(spot(unit), (x, y)):
                        close = aims and ((x, y) == over if skill.kind == "step" else fight.in_area(skill, spot(unit), over, (x, y)))
                        if not close and far(spot(unit), (x, y)) > reach: continue
                        painter.setBrush(QColor(255, 120, 40, 130) if close else QColor(255, 190, 90, 38))
                        painter.drawRect(QRectF(left + x * cell, top + y * cell, cell, cell))
            return
        for other in fight.targets(skill) if friendly else [f for f in fight.foes if f.is_up and fight.is_seen(f)]:
            near = fight.in_reach(spot(unit), other, reach) or friendly
            if not near and not any(fight.in_reach(tile, other, reach) for tile in ways): continue
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(GOOD if friendly else QColor("#ff4d5e") if near else QColor("#ffb14d"), 3))
            painter.drawRoundedRect(self.tile_box(spot(other), left, top, cell), 8, 8)
            if skill and rules.find_combo(other, skill): self.words(painter, self.tile_box(spot(other), left, top, cell), "★", cell * 0.34, GOLD, Qt.AlignmentFlag.AlignRight, bold=True)

    def draw_places(self, painter, cell):
        game, clock = self.game, self.clock
        for number, place in enumerate(game.realm.places):
            part = max(0.0, min(1.0, (clock - 0.02 * number) / 0.35)) if clock < 2.5 else 1.0 # They drop onto the board
            if part <= 0: continue
            at = self.middle_of(place["x"], place["y"]) - QPointF(0, cell * 1.2 * (1 - part) ** 2)
            painter.setOpacity(part)
            used = game.is_done(place)
            is_big = place["kind"] in ("dungeon", "castle", "lair")
            self.at(painter, at - QPointF(0, cell * (0.12 if is_big else 0.02)), cell * (1.16 if is_big else 0.96))
            art.draw_place(painter, place["kind"], clock + number, used, place["kind"] == "dungeon" and bool(game.done.get(place["key"])), place["kind"] == "lair" and len(game.keys) >= rules.KEYS_NEEDED,
                           land.theme_of(place["key"]) if place["kind"] == "dungeon" else "")
            painter.restore()
            painter.setOpacity(1)
            if place["key"] in game.keys: self.words(painter, QRectF(at.x() + cell * 0.12, at.y() - cell * 0.48, cell * 0.34, cell * 0.3), "✓", cell * 0.26, GOOD, Qt.AlignmentFlag.AlignCenter, bold=True)
            painter.setOpacity(1)

        cart = game.cart()
        if cart:
            self.at(painter, self.middle_of(*cart), cell * 0.95)
            art.draw_thing(painter, "cart", clock)
            painter.restore()

    def draw_goal(self, painter, cell):
        """Points at where the story goes on."""
        tile = self.game.goal()[1]
        if not tile or self.game.card or self.clock < 1: return
        at = self.middle_of(*tile) - QPointF(0, cell * (0.72 + 0.07 * math.sin(self.clock * 4)))
        at.setY(max(self.table().top() + cell * 0.2, at.y()))
        painter.setPen(QPen(QColor(25, 18, 38), 2))
        painter.setBrush(GOLD)
        painter.drawPolygon(art.shape((at.x() - cell * 0.16, at.y() - cell * 0.16), (at.x() + cell * 0.16, at.y() - cell * 0.16), (at.x(), at.y() + cell * 0.12)))

    def draw_names(self, painter, cell):
        """Real names under the places, so every icon can still be found. Its picture is next to the name."""
        if self.hides_names or self.clock < 0.6: return
        size = max(10.0, min(14.0, cell * 0.16))
        font = QFont("Segoe UI")
        font.setPixelSize(round(size))
        font.setBold(True)
        metrics = QFontMetricsF(font)
        for place in self.game.realm.places:
            name = place["title"] if "own" in place else place["name"] if self.shows_names else ""
            if not name: continue
            for ending in (".lnk", ".url"): name = name[:-4] if name.lower().endswith(ending) else name
            picture = self.icons.get(place["icon"]) if place["kind"] != "dungeon" and "own" not in place else None
            more = size * 1.25 if picture is not None else 0
            name = metrics.elidedText(name, Qt.TextElideMode.ElideRight, cell * 1.12 - more)
            wide, at = metrics.horizontalAdvance(name) + more + 8, self.middle_of(place["x"], place["y"])
            box = QRectF(at.x() - wide / 2, at.y() + cell * 0.36, wide, size * 1.4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(14, 15, 26, 165))
            painter.drawRoundedRect(box, 4, 4)
            if picture is not None: painter.drawPixmap(QRectF(box.x() + 3, box.center().y() - size * 0.55, size * 1.1, size * 1.1), picture, QRectF(picture.rect()))
            self.words(painter, box.adjusted(4 + more, 0, 0, 0), name, size, TEXT, Qt.AlignmentFlag.AlignVCenter, bold=True)

    def draw_things(self, painter, cell):
        for thing in self.game.dungeon.things:
            if (thing["x"], thing["y"]) not in self.game.dungeon.seen or thing.get("hidden") or thing["kind"] == "spot": continue
            self.at(painter, self.middle_of(thing["x"], thing["y"]), cell * (0.86 if thing["kind"] == "person" else 0.72))
            campaign = self.game.campaign
            if thing["kind"] == "person": campaign and self.draw_somebody(painter, self.game.picture_of_who(thing["who"]), self.clock + thing["x"], thing["who"])
            elif thing["kind"] == "picture": campaign and art.draw_picture(painter, campaign.picture(thing["file"]), 0)
            elif thing["kind"] == "item": campaign and thing["item"] in (*campaign.items, *srd.ITEMS) and quest_bag.draw_item(painter, campaign.make_item(thing["item"]), self.clock)
            else: art.draw_thing(painter, thing["kind"], self.clock + thing["x"])
            painter.restore()

    def draw_dark(self, painter, left, top, cell):
        """Everything that nobody sees. The rules decide that, see Dungeon.look()."""
        dungeon = self.game.dungeon
        if self.dark_for is not dungeon.sight: # look() always makes a new one
            self.dark_for, self.dark_goal = dungeon.sight, scenery.darkness(dungeon, self.game.party)
            if self.dark is None: self.dark = self.dark_goal
        box = QRectF(left, top, cell * dungeon.cols, cell * dungeon.rows)
        painter.drawImage(box, scenery.dark_picture(self.dark))

    def draw_noises(self, painter, cell):
        """A question mark where someone in the fight can only be heard."""
        for foe in self.fight.foes if self.fight else []:
            if not foe.is_up or self.fight.is_seen(foe): continue
            at, beat = self.middle_of(*spot(foe)), 0.5 + 0.5 * math.sin(self.clock * 4 + foe.x)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 120, 130, round(150 * (1 - beat))), 2))
            painter.drawEllipse(at, cell * (0.2 + 0.3 * beat), cell * (0.2 + 0.3 * beat))
            self.words(painter, QRectF(at.x() - cell / 2, at.y() - cell / 2, cell, cell), "?", cell * 0.5, QColor(255, 150, 155, 230), Qt.AlignmentFlag.AlignCenter, bold=True)

    def draw_route(self, painter, cell):
        """Outside of a fight: small dots along the way to the tile under the mouse."""
        game, tile = self.game, self.tile_at(self.mouse)
        if self.steps: path = self.steps
        elif tile is None or self.is_busy or game.card or any(b.contains(self.mouse) for b, *_ in self.buttons): return
        else:
            key = tile, spot(game.hero), id(game.ground.land or game.ground.sight)
            if self.route[0] != key: self.route = key, game.path_to(*tile)
            path = self.route[1]
        self.draw_dots(painter, path, cell)

    def draw_dots(self, painter, path, cell):
        painter.setPen(Qt.PenStyle.NoPen)
        for number, tile in enumerate(path):
            at, is_last = self.middle_of(*tile), number == len(path) - 1
            painter.setBrush(QColor(0, 0, 0, 90))
            painter.drawEllipse(at + QPointF(1, 1.5), cell * 0.07, cell * 0.06)
            painter.setBrush(QColor(255, 255, 255, 220))
            painter.drawEllipse(at, cell * 0.06, cell * 0.05)
            if is_last:
                painter.setPen(QPen(QColor(255, 255, 255, 200), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(at, cell * 0.3, cell * 0.24)

    def draw_figure(self, painter, seen, cell, now):
        unit = seen.unit
        if seen.fade >= 1 and unit.is_foe: return
        if unit.is_foe and not self.game.ground.shows(round(seen.x), round(seen.y)): return # Something may be there
        at = self.middle_of(seen.x, seen.y) - QPointF(0, cell * 0.12 * seen.hop)
        big = 1.25 if getattr(unit, "is_boss", False) else 0.72 if unit.is_foe else 0.86
        painter.save()
        painter.setOpacity(1 - seen.fade if unit.is_foe else 1 - 0.55 * seen.fade)
        if seen.hurt: at += QPointF(random.uniform(-1, 1) * 5 * seen.hurt, 0)
        is_on = bool(self.fight and self.fight.now is unit and seen.up)
        self.at(painter, at, cell * big)
        if unit.is_foe:
            if is_on: art.glow(painter, 0, 0, 1.25, "#ff4d5e", 0.7)
            hero = self.seen.get("hero")
            if hero: self.monsters.battle.x, self.monsters.battle.y = (hero.x - seen.x) or 0.01, hero.y - seen.y
            self.monsters.draw(painter, unit, now % 1000 + len(unit.id), seen.hurt)
        else:
            if not seen.up: painter.rotate(80 * seen.fade)
            painter.scale(seen.side, 1) # The way it walks
            if seen.stride: self.draw_step(painter, seen.stride)
            if unit.light and seen.up: art.glow(painter, 0, 0.1, 1.3, self.lamp_color if unit.light["kind"] == unit.lamp else "#ff9a3d", 0.55)
            if "invisible" in unit.status: painter.setOpacity(0.35)
            for i in range(unit.notes.get("images", 0) if "images" in unit.status else 0): # Its copies
                painter.save()
                painter.setOpacity(0.35)
                painter.translate((-0.7, 0.7, 0)[i] + 0.06 * math.sin(self.clock * 3 + i), (0.1, 0.1, -0.35)[i])
                self.draw_member(painter, unit, now % 1000, plain=True)
                painter.restore()
            weapon = unit.gear["weapon"]
            if weapon and weapon.get("magic"): art.glow(painter, 0.6, -0.3, 0.5, quest_bag.color_of(weapon), 0.7) # What burns or freezes can be seen
            self.draw_member(painter, unit, now % 1000 + len(unit.name), is_on or unit is self.game.hero and not self.fight)
        painter.restore()
        painter.restore()
        shown = next((name for name in ("held", "asleep", "restrained", "afraid", "prone", "slowed", "hasted", "outlined", "barrier") if name in unit.status), "") if seen.up else ""
        if shown: self.words(painter, QRectF(at.x() - cell, at.y() + cell * (0.56 if big > 1 else 0.46), cell * 2, 16), STATUSES[shown], 11, QColor("#9be8ff"), Qt.AlignmentFlag.AlignHCenter, bold=True)
        if unit.is_foe and self.fight and seen.up and unit in self.fight.foes or not unit.is_foe and seen.up and seen.health < unit.most_health:
            wide = cell * (0.9 if big > 1 else 0.64)
            part = max(0, seen.health) / unit.most_health
            self.meter(painter, QRectF(at.x() - wide / 2, at.y() + cell * (0.5 if big > 1 else 0.4), wide, 5), part, GOOD if part > 0.5 else "#ffb14d" if part > 0.25 else BAD)

    def draw_step(self, painter, stride):
        """It leans from one foot to the other while it walks, with a little dust behind it."""
        swing = math.sin(stride * 2 * math.pi)
        painter.setPen(Qt.PenStyle.NoPen)
        for foot in (-1, 1): # Below the body
            painter.setBrush(QColor(20, 20, 34, 230))
            painter.drawEllipse(QPointF(0.2 * foot + 0.06, 0.86 - 0.1 * max(0.0, swing * foot)), 0.17, 0.1)
        painter.setBrush(QColor(255, 255, 255, round(70 * (1 - stride % 1))))
        painter.drawEllipse(QPointF(-0.5 - 0.3 * (stride % 1), 0.86), 0.09 + 0.08 * (stride % 1), 0.06 + 0.05 * (stride % 1))
        painter.rotate(6 * swing)

    def draw_member(self, painter, member, clock, is_on=False, plain=False):
        """Somebody of the party. plain: without its colors, for a copy made of magic."""
        if member.picture: self.draw_somebody(painter, member.picture, clock, member.id)
        else: art.draw_hero(painter, self.kind_of(member), clock, self.digit_colors if member.id == "digit" and not plain else None, is_on, member.species)

    def draw_somebody(self, painter, what, clock, id="card"):
        """Who or what a campaign shows. what: from picture_of_who() in quest_teller.py. Returns False if that isn't something to draw here."""
        kind, _, name = what.partition(" ")
        if kind == "picture": art.draw_picture(painter, name, clock)
        elif kind == "figure": art.draw_somebody(painter, name, clock)
        elif kind == "foe" and name in rules.BEASTS: self.monsters.draw(painter, rules.make_foe("", name, 1, id, True), clock)
        elif what == "digit": art.draw_hero(painter, self.digit_kind, clock, self.digit_colors)
        elif what in self.STORY_PICTURES: art.draw_thing(painter, what, clock)
        else: return False
        return True

    def kind_of(self, member): return self.digit_kind if member.id == "digit" else member.kind

    def draw_effect(self, painter, effect, cell, now):
        part = min(1.0, (now - effect["since"]) / (effect["until"] - effect["since"]))
        look, color = effect["look"], QColor(art.LOOKS.get(effect["look"], "#ffffff"))
        b = self.middle_of(*effect["to"])
        if "from" in effect:
            a = self.middle_of(*effect["from"])
            if effect["flies"]:
                head, tail = a + (b - a) * part, a + (b - a) * max(0.0, part - 0.35)
                painter.setPen(QPen(art.tint(color, 0.5), cell * 0.09, cap=Qt.PenCapStyle.RoundCap))
                painter.drawLine(tail, head)
                art.glow(painter, head.x(), head.y(), cell * 0.26, color)
            else: # A cut across the target
                painter.setPen(QPen(art.tint(color, 1 - part), cell * 0.09 * (1.2 - part), cap=Qt.PenCapStyle.RoundCap))
                box = QRectF(b.x() - cell * 0.42, b.y() - cell * 0.42, cell * 0.84, cell * 0.84)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawArc(box, round(60 * 16 - part * 150 * 16), 100 * 16)
            return
        size = cell * (effect["radius"] + 0.5) * (0.4 + 0.75 * (1 - (1 - part) ** 2))
        art.glow(painter, b.x(), b.y(), size * 1.15, color, 1 - part)
        painter.setPen(QPen(art.tint(color, 1 - part), 3))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(b, size, size)
        luck = random.Random(int(effect["since"] * 1000))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(art.tint(color.lighter(130), 1 - part))
        for _ in range(9): # Sparks, or little lights that rise
            angle, reach = luck.uniform(0, 6.28), luck.uniform(0.3, 1.1) * size
            up = cell * 0.5 * part if look in ("heal", "light") else 0
            painter.drawEllipse(QPointF(b.x() + math.cos(angle) * reach, b.y() + math.sin(angle) * reach - up), 3.2, 3.2)

    def draw_tip(self, painter, cell):
        """What is under the mouse."""
        if self.die: return
        tile = self.tile_at(self.mouse)
        if tile is None or self.game.dungeon and tile not in self.game.dungeon.seen: return
        seen = next((s for s in self.seen.values() if s.up and spot(s.unit) == tile and (not s.unit.is_foe or self.game.ground.shows(*tile))), None)
        lines = []
        if seen:
            unit = seen.unit
            lines = [rules.title_of(unit, self.shows_names) + (f", level {unit.level}" if not unit.is_foe else ""), f"Health {seen.health} of {unit.most_health}, armor {unit.armor}"]
            if unit.is_foe:
                lines.append(f"Danger {unit.danger}, hits for {unit.dice} + {unit.damage_bonus()}")
                lore, about = self.game.totals.get("lore", {}).get(unit.beast, []), unit.rules
                for name, harms in (("Double damage", about.weak), ("Half damage", about.resists), ("No damage", about.immune)): # What was found out by trying
                    if any(h in lore for h in harms): lines.append(f"{name} from {', '.join(h for h in harms if h in lore)}")
                if self.game.totals.get("kinds", {}).get(unit.beast): lines += [srd.TRAITS[trait] for trait in about.traits]
                if self.is_users_turn:
                    chance = max(5, min(95, 5 * (21 + sum(v for _, v in self.fight.now.hit_parts()) - unit.armor))) / 100
                    better, worse = self.fight.edges(self.fight.now, unit, self.aiming)
                    if bool(better) != bool(worse): chance = 1 - (1 - chance) ** 2 if better else chance ** 2
                    lines.append(f"{self.fight.now.name} hits it {round(100 * chance)}% of the time")
                    lines += [f"Advantage: {why}" for why in better] + [f"Disadvantage: {why}" for why in worse]
            if unit.status: lines.append(", ".join(STATUSES.get(s, "Misses a turn") for s in unit.status))
            if unit.is_foe and self.is_users_turn:
                ready = [(skill, rules.find_combo(unit, skill)) for skill in self.fight.now.moves if skill.cost <= self.fight.now.energy and skill.kind != "utility"]
                lines += [f"Combo! {skill.name} sets off {combo.name}" for skill, combo in ready if combo]
        elif self.game.dungeon:
            thing = self.game.dungeon.thing_at(*tile)
            if thing and not thing.get("hidden") and thing["kind"] in ("person", "item"): lines = [self.name_of_thing(thing)]
            elif thing and not thing.get("hidden") and thing["kind"] not in ("spot", "picture"): lines = [{"chest": "A chest", "potion": "A potion", "battery": "A battery", "gold": "Gold", "torch": "A torch", "keeper": "Readme, the innkeeper", "counter": "The counter", "cup": "A cup. It's still warm", "table": "A table", "barrel": "A barrel", "trap": "A trap. Step on it to disarm it", "camp": "A quiet corner to rest", "stairs": "Stairs into the next folder", "exit": "The way out"}.get(thing["kind"], thing["kind"].capitalize())]
        else:
            place = self.game.realm.at(*tile)
            if place:
                lines = [self.game.title_of_place(place) if not self.hides_names else "A place"]
                if self.shows_names and place["name"] and place["name"] not in lines[0]: lines.append(place["name"])
                if place["danger"]: lines.append(f"Danger {place['danger']}")
                if place["kind"] == "dungeon" and self.game.wish == "dead" and not self.game.has_dew and self.game.is_worthy(place["danger"]): lines.append(story.DEW_HERE)
                if self.game.is_done(place): lines.append("Come back tomorrow")
        if not lines: return
        font = QFont("Segoe UI")
        font.setPixelSize(13)
        wide = min(320, max(QFontMetricsF(font).horizontalAdvance(line) for line in lines) * 1.08 + 24)
        tall, table = 19 * len(lines) + 12, self.table()
        at = self.middle_of(*tile)
        box = QRectF(max(table.left() + 6, min(table.right() - wide - 6, at.x() - wide / 2)), at.y() - cell * 0.62 - tall, wide, tall)
        if box.top() < 4: box.moveTop(at.y() + cell * 0.62)
        self.plate(painter, box)
        for i, line in enumerate(lines): self.words(painter, QRectF(box.x() + 11, box.y() + 5 + 19 * i, wide - 18, 19), line, 13, TEXT if i == 0 else SOFT, bold=i == 0)

    def name_of_thing(self, thing):
        campaign = self.game.campaign
        if not campaign: return "Something"
        return campaign.people.get(thing["who"], {}).get("name", "Somebody") if thing["kind"] == "person" else campaign.name_of_item(thing["item"])

    # Around the map

    def draw_panel(self, painter):
        game, wide = self.game, self.panel_wide
        left = self.width() - wide if self.panel_on_right else 0
        painter.fillRect(QRectF(left, 0, wide, self.height()), QColor(20, 21, 36))
        painter.fillRect(QRectF(left if self.panel_on_right else left + wide - 2, 0, 2, self.height()), QColor(255, 255, 255, 30))
        x, w, y = left + 12, wide - 24, 10
        self.words(painter, QRectF(x, y, w, 24), "DESKTOP QUEST", 17, GOLD, bold=True)
        self.words(painter, QRectF(x, y + 23, w, 18), self.shorten(f"Day {game.day}, {game.campaign.title}", 12.5, w, False) if game.campaign else f"Chapter {game.chapter}, day {game.day}   Keys {len(game.keys)}/{rules.KEYS_NEEDED}", 12.5, SOFT)
        self.words(painter, QRectF(x, y + 41, w, 18), f"{game.bag['gold']} gold   Potions {game.bag['potions']}   Batteries {game.bag['batteries']}", 12.5, TEXT, bold=True)
        light = next((m.light for m in game.party if m.light), None)
        lamp = next((m for m in game.party if m.light and m.light["kind"] == m.lamp), None)
        burning = f"   {'Lamp' if lamp.lamp == 'lamp' else 'Glow'} on, {lamp.charge} steps left" if lamp else f"   {land.LIGHTS[light['kind']][0].split(' ', 1)[1].capitalize()} lit" + (f", {light['left']} steps left" if light["left"] else "") if light else "   No light" if game.dungeon and not game.dungeon.lights else ""
        self.words(painter, QRectF(x, y + 59, w, 18), f"Torches {game.bag['torches']}" + ("   Lantern" if game.bag["lantern"] and not light else "") + burning, 12.5, GOLD if light else BAD if game.dungeon else SOFT)
        y += 84
        for number, member in enumerate(game.party):
            seen = self.seen.get(member.id)
            health = max(0, seen.health if seen else member.health)
            box = QRectF(x, y, w, 58)
            is_on = bool(self.fight and self.fight.now is member)
            self.plate(painter, box, QColor("#3a3f66") if box.contains(self.mouse) or is_on else QColor("#262a44"), GOLD if is_on else LINE, 8)
            self.at(painter, QPointF(x + 26, y + 29), 42)
            self.draw_member(painter, member, 1.0)
            painter.restore()
            inner = w - 62
            self.words(painter, QRectF(x + 54, y + 4, inner, 17), f"{member.name}  {member.class_name} {member.level}", 12.5, TEXT, bold=True)
            part = health / member.most_health
            self.meter(painter, QRectF(x + 54, y + 23, inner, 12), part, "#3fae5a" if part > 0.5 else "#d98a2b" if part > 0.25 else "#d8404f", f"{health} / {member.most_health}")
            self.meter(painter, QRectF(x + 54, y + 38, inner, 10), member.energy / member.most_energy, "#4a7dd6", f"{member.energy} / {member.most_energy}")
            if member.lamp: # The charge of its light. Bright while it's on
                on = bool(member.light and member.light["kind"] == member.lamp)
                self.meter(painter, QRectF(x + 54, y + 51, inner, 5), member.charge / land.LAMP_CHARGE, self.lamp_color if on else "#8a7c50")
            if member.points: self.words(painter, QRectF(x + w - 26, y + 2, 22, 18), "+", 18, GOLD, Qt.AlignmentFlag.AlignRight, bold=True)
            self.buttons.append((box, lambda n=number: self.open_sheet(n), True))
            y += 63
        if self.fight:
            order = [self.fight.unit(id) for id in self.fight.order[self.fight.turn:] + self.fight.order[:self.fight.turn]] if self.fight.turn >= 0 else []
            self.words(painter, QRectF(x, y, w, 16), f"Round {self.fight.round}. Next: " + ", ".join(u.name if not u.is_foe else u.rules.title for u in [u for u in order if u and u.is_up][1:4]), 11.5, SOFT)
            y += 18
        goal = self.game.goal()[0]
        if goal:
            tall = self.tall_of(goal, 13, w - 20, bold=True)
            self.plate(painter, QRectF(x, y, w, tall + 14), QColor(74, 62, 24, 190), QColor(255, 210, 63, 120), 8)
            self.words(painter, QRectF(x + 10, y + 6, w - 20, tall + 4), goal, 13, GOLD, bold=True, wrap=True)
            y += tall + 20
        # The log, newest at the bottom. It ends where Digit stands
        bottom = self.height() - min(self.height() * 0.42, self.seat[1] + 12)
        painter.save()
        painter.setClipRect(QRectF(left, y, wide, max(0, bottom - y)))
        for text, color, who in reversed(self.log):
            text = f"{who}: \"{text}\"" if who else text
            tall = self.tall_of(text, 12.5, w)
            bottom -= tall + 4
            if bottom + tall < y: break
            self.words(painter, QRectF(x, bottom, w, tall + 2), text, 12.5, color, wrap=True)
        painter.restore()

    def draw_bar(self, painter):
        game, table = self.game, self.table()
        area = QRectF(table.left(), self.height() - self.bar_tall, table.width(), self.bar_tall)
        painter.fillRect(area, QColor(16, 17, 30))
        painter.fillRect(QRectF(area.x(), area.y(), area.width(), 1), QColor(255, 255, 255, 40))
        buttons = [] # (text, note, action, enabled, is on)
        quick, fresh = quest_gear.used_up()[game.quick][0].split()[-1], sum(bool(item.get("new")) for item in game.pack)
        if self.fight:
            unit, mine = self.fight.now, self.is_users_turn
            if unit and self.is_mine(unit):
                ready = mine and not self.fight.has_acted
                again = mine and not self.fight.why_not(None)
                buttons.append(("1 Attack", f"{unit.dice}, reach {unit.reach}", lambda: self.act(None), again, again and self.aiming is None and not self.shows_spells))
                for number, skill in enumerate(unit.skills):
                    buttons.append((f"{number + 2} {skill.name}", f"{skill.cost} energy", lambda s=skill: self.act(s), mine and not self.fight.why_not(skill), self.aiming is skill))
                known = self.spells_of()[1]
                if known: buttons.append(("M Magic", f"{len(known)} spell{'s' if len(known) > 1 else ''}", self.open_spells, mine, self.shows_spells or self.aiming in known))
                buttons += [(f"Q {quick}", f"{game.bag[game.quick]} left", lambda: self.drink(game.quick), ready and game.bag[game.quick] > 0, False), ("I Bag", "Items and gear", self.open_bag, mine, self.page == "bag"),
                            ("R Run", "Stealth", self.flee, ready, False)] + ([("L Light", f"{game.bag['torches']} torches", self.make_light, ready, False)] if game.dungeon and not game.has_light() else []) + [("End turn", "Space", self.end_turn, mine, bool(mine and not self.fight.can_do_more()))]
            else: self.words(painter, area, f"{self.called(unit)} is up..." if unit else "", 17, SOFT, Qt.AlignmentFlag.AlignCenter, bold=True)
        elif not game.card:
            calm = not self.is_busy
            buttons = [("C Character", "Stats and records", self.open_sheet, True, any(m.points for m in game.party)), ("J Journal", "Story and combos", self.open_journal, True, False), ("I Bag", f"{fresh} new" if fresh else "Items and gear", self.open_bag, True, self.page == "bag" or fresh > 0),
                       (f"Q {quick}", f"{game.bag[game.quick]} left", lambda: self.drink(game.quick), calm and game.bag[game.quick] > 0, False),
                       *([("H Heal", "With a skill", self.mend, calm, False)] if any(s.kind == "heal" for m in game.party for s in m.moves) else []),
                       ("M Magic", "Spells", self.open_spells, True, self.shows_spells),
                       *([("L Light", "Put it out" if game.has_light() else f"{game.bag['torches']} torches", self.make_light, calm, not game.has_light())] if game.dungeon else []),
                       (f"{game.digit.name}'s figure", "Plays itself" if game.digit.plays_itself else "You play it", self.switch_digit, True, False)]
        buttons.append(("Esc Leave", "Saves the game", self.leave, True, False))
        gap = 8
        wide = min(170, (area.width() - 24 - gap * (len(buttons) - 1)) / len(buttons))
        x = area.x() + 12
        for i, (text, note, action, enabled, is_on) in enumerate(buttons):
            if i == len(buttons) - 1: x = max(x, area.right() - 12 - wide)
            self.button(painter, QRectF(x, area.y() + 11, wide, self.bar_tall - 22), text, action, enabled, is_on, note, 13 if wide > 110 else 11)
            x += wide + gap
        over = next((s for i, s in enumerate([None] + self.fight.now.skills) if s and i < len(self.buttons) and any(b.contains(self.mouse) and b.y() > area.y() and t[0].endswith(s.name) for b, t in zip([b for b, *_ in self.buttons[-len(buttons):]], buttons))), None) if self.fight and self.fight.now and self.is_mine(self.fight.now) else None
        if over: self.note_above(painter, area, over.text)
        elif self.warning: self.note_above(painter, area, self.warning)
        self.warning = ""
        if self.shows_spells and not game.card and self.page == "game": self.draw_spells(painter, area)

    def draw_spells(self, painter, bar):
        """What someone can cast, right above the buttons. In a fight a click casts it, outside it's for reading."""
        unit, spells = self.spells_of()
        across = 2 if bar.width() > 760 else 1
        rows = max(1, math.ceil(len(spells) / across))
        tall, wide = 52, (min(1060, bar.width() - 24) - 28 - 8 * (across - 1)) / across
        box = QRectF(bar.center().x() - (wide * across + 28 + 8 * (across - 1)) / 2, bar.y() - rows * (tall + 6) - 58, wide * across + 28 + 8 * (across - 1), rows * (tall + 6) + 50)
        self.plate(painter, box, QColor(28, 24, 52, 250), QColor(199, 155, 255, 130), 12)
        self.words(painter, QRectF(box.x() + 16, box.y() + 10, box.width() - 200, 24), f"{unit.name}'s spells, {unit.energy} of {unit.most_energy} energy" + ("" if spells else ". None yet"), 16, GOLD, bold=True)
        if not self.fight and len(self.game.party) > 1: self.button(painter, QRectF(box.right() - 150, box.y() + 8, 136, 26), "Next hero", lambda: setattr(self, "member", (self.member + 1) % len(self.game.party)), size=12)
        for number, spell in enumerate(spells):
            at = QRectF(box.x() + 14 + (number % across) * (wide + 8), box.y() + 42 + (number // across) * (tall + 6), wide, tall)
            ready = bool(self.fight) and self.is_users_turn and not self.fight.why_not(spell)
            self.plate(painter, at, QColor("#4b3f86") if ready and at.contains(self.mouse) else QColor("#352f5c") if ready or not self.fight else QColor(40, 38, 58), QColor(art.LOOKS.get(spell.look, "#ffffff")), 8)
            extra = [f"{spell.cost} energy"] + ["quick"] * spell.bonus + ["concentration"] * spell.holds
            self.words(painter, QRectF(at.x() + 12, at.y() + 4, wide - 20, 20), f"{f'{number + 1} ' if self.fight else ''}{spell.name}   {', '.join(extra)}", 13.5, TEXT if ready or not self.fight else SOFT, bold=True)
            self.words(painter, QRectF(at.x() + 12, at.y() + 24, wide - 20, 26), spell.text, 12 if len(spell.text) * 6 < wide else 11, SOFT, wrap=True)
            self.buttons.append((at, lambda s=spell: self.act(s), ready))

    def note_above(self, painter, area, text):
        box = QRectF(area.center().x() - 230, area.y() - 40, 460, 32)
        self.plate(painter, box)
        self.words(painter, box.adjusted(10, 0, -10, 0), text, 13.5, TEXT, Qt.AlignmentFlag.AlignCenter)

    def called(self, unit): return self.fight.called(unit) if self.fight else rules.title_of(unit, self.shows_names)

    def draw_die(self, painter):
        if not self.die: return
        now, table = time.monotonic(), self.table()
        age, left = now - self.die["since"], self.die["until"] - now
        rolls = age < self.die["rolls"]
        painter.save()
        painter.setOpacity(min(1.0, left / 0.3))
        if "faces" in self.die: faces = self.die["faces"]
        else: faces = [self.die["roll"].die]
        for i, face in enumerate(faces):
            x = table.center().x() + (i - (len(faces) - 1) / 2) * 130
            y = table.top() + 74 - (abs(math.sin(age * 11)) * 40 * (1 - age / self.die["rolls"]) if rolls else 0)
            color = "#5b4bd6" if rolls or "roll" not in self.die else "#c9962b" if face == 20 else "#c23a4a" if face == 1 else "#2f9e5a" if self.die["roll"].works else "#8a3d5c"
            self.at(painter, QPointF(x, y), 92)
            art.draw_die(painter, random.randint(1, 20) if rolls else face, age * 720 if rolls else 0, color)
            painter.restore()
        if not rolls and "roll" in self.die:
            roll = self.die["roll"]
            ending = "CRITICAL!" if roll.is_critical else "FUMBLE!" if roll.is_fumble else "SUCCESS" if roll.works else "FAIL"
            box = QRectF(table.center().x() - 250, table.top() + 124, 500, 48)
            self.plate(painter, box, QColor(16, 17, 30, 235))
            self.words(painter, QRectF(box.x(), box.y() + 4, box.width(), 20), f"{roll.who}, {roll.label}: {ending}", 14, GOLD if roll.is_critical else GOOD if roll.works else BAD, Qt.AlignmentFlag.AlignHCenter, bold=True)
            self.words(painter, QRectF(box.x(), box.y() + 24, box.width(), 20), roll.describe(), 13.5, TEXT, Qt.AlignmentFlag.AlignHCenter)
        painter.restore()

    def draw_banner(self, painter):
        text, until = self.banner
        left = until - time.monotonic()
        if left <= 0: return
        table = self.table()
        painter.save()
        painter.setOpacity(min(1.0, left / 0.35))
        grown = 1 + 0.5 * max(0.0, (left - 1.3) / 0.2)
        box = QRectF(table.left(), table.center().y() - 46, table.width(), 92)
        painter.fillRect(box, QColor(10, 10, 22, 190))
        self.words(painter, box, text, min(50, table.width() / max(8, len(text)) * 1.5) * grown, GOLD, Qt.AlignmentFlag.AlignCenter, bold=True)
        painter.restore()

    def draw_message(self, painter):
        text, until = self.message
        if time.monotonic() > until: return
        table = self.table()
        wide = min(620, table.width() - 24)
        tall = self.tall_of(text, 14, wide - 24, bold=False)
        box = QRectF(table.center().x() - wide / 2, self.height() - self.bar_tall - 30 - tall, wide, tall + 16)
        self.plate(painter, box)
        self.words(painter, box.adjusted(12, 8, -12, -4), text, 14, TEXT, Qt.AlignmentFlag.AlignHCenter, wrap=True)

    STORY_PICTURES = ("digit", *quest_beasts.PROPS, "shelf", "empty shelf") # Who or what a scene of quest_story.py is about

    def draw_card(self, painter, card):
        table = self.table()
        long = len(card["text"]) > 650 or len(card["options"]) > 5 # Some campaigns have a lot to say
        wide = min(860 if card.get("what") == "species" or long else 560, table.width() - 40)
        beside = 60 if card.get("what") not in (None, "", "species") else 0 # Room for the picture
        tall_text = max(self.tall_of(card["text"], 15, wide - 60 - beside), beside * 0.6)
        tall = 74 + tall_text + 44 * len(card["options"]) + 12
        box = QRectF(table.center().x() - wide / 2, max(8, table.center().y() - tall / 2), wide, tall)
        self.plate(painter, box, QColor(30, 32, 54, 250), QColor(255, 210, 63, 120), 14)
        x = box.x() + 24
        if card.get("what") == "species": pass
        elif card.get("what", "").startswith(("foe ", "picture ", "figure ")) or card.get("what") in self.STORY_PICTURES:
            self.at(painter, QPointF(box.right() - 44, box.y() + 43), 60)
            self.draw_somebody(painter, card["what"], self.clock)
            painter.restore()
        elif card.get("what"):
            self.at(painter, QPointF(box.right() - 44, box.y() + 38), 48)
            art.draw_place(painter, card["what"], self.clock)
            painter.restore()
        self.words(painter, QRectF(x, box.y() + 16, wide - 110, 28), card["title"] if not self.hides_names else "", 20, GOLD, bold=True)
        self.words(painter, QRectF(x, box.y() + 52, wide - 48 - beside, tall_text + 4), card["text"] if not self.hides_names else "", 15, TEXT, wrap=True)
        y = box.y() + 64 + tall_text
        for number, (label, action) in enumerate(card["options"]):
            label, _, note = label.partition(": ") if card.get("what") == "species" else (label, "", "")
            self.button(painter, QRectF(x, y, wide - 48, 39 if note else 37), f"{number + 1}  {label}", lambda a=action: self.choose(a), size=14, note=note)
            if note:
                self.at(painter, QPointF(x + 26, y + 21), 34)
                art.draw_hero(painter, self.game.hero.kind, 0, species=action[1])
                painter.restore()
            y += 44

    # The sheet

    def draw_sheet(self, painter):
        """Everything about one member, with where each number comes from."""
        game, table = self.game, self.table().adjusted(12, 12, -12, -12)
        self.member = min(self.member, len(game.party) - 1)
        member = game.party[self.member]
        self.buttons = [b for b in self.buttons if b[0].y() > table.bottom() or not table.contains(b[0].center())]
        self.plate(painter, table, QColor(24, 26, 44, 252), QColor(255, 210, 63, 110), 12)
        tab = min(170, (table.width() - 240) / len(game.party) - 6)
        for number, each in enumerate(game.party): self.button(painter, QRectF(table.x() + 14 + number * (tab + 6), table.y() + 12, tab, 32), each.name, lambda n=number: (setattr(self, "member", n), setattr(self, "shows_journal", False)), is_on=number == self.member and not self.shows_journal)
        self.button(painter, QRectF(table.right() - 206, table.y() + 12, 102, 32), "J Journal", self.open_journal, is_on=self.shows_journal)
        self.button(painter, QRectF(table.right() - 96, table.y() + 12, 82, 32), "Close", lambda: setattr(self, "page", "game"))
        if self.shows_journal: return self.draw_journal(painter, table)
        top, third = table.y() + 58, (table.width() - 56) / 3
        x, scale = table.x() + 16, min(1.0, (table.height() - 60) / 590)
        row = 21 * scale
        size = 13.5 * scale
        # Left: who, and the stats
        self.at(painter, QPointF(x + 34, top + 36), 64)
        self.draw_member(painter, member, self.clock)
        painter.restore()
        self.words(painter, QRectF(x + 78, top + 4, third - 78, 26), member.name, 20, GOLD, bold=True)
        self.words(painter, QRectF(x + 78, top + 30, third - 78, 20), f"{member.class_name}, level {member.level}", 14, TEXT)
        if QRectF(x, top, third, 76).contains(self.mouse) and member.species: self.note_above(painter, QRectF(table.x(), top + 126, table.width(), 1), rules.SPECIES[member.species]["text"])
        after, before = needed_for(min(rules.TOP_LEVEL, member.level + 1)), needed_for(member.level)
        self.meter(painter, QRectF(x + 78, top + 53, third - 90, 13), (member.experience - before) / max(1, after - before), "#8a6bff", f"{member.experience} / {after} experience" if member.level < rules.TOP_LEVEL else "Top level")
        y = top + 82
        if member.points: self.words(painter, QRectF(x, y - 4, third, 20), f"{member.points} stat point{'s' if member.points > 1 else ''} to spend!", 14, GOLD, bold=True)
        y += 18
        each = 38 * scale
        for stat, name in STATS.items():
            score, mod = member.score(stat), member.mod(stat)
            box = QRectF(x, y, third - 8, each - 4)
            self.plate(painter, box, QColor("#2c3152"), LINE, 6)
            self.words(painter, QRectF(x + 10, y, third * 0.5, each - 4), name + ("  *" if stat == member.main else ""), size + 1, TEXT, Qt.AlignmentFlag.AlignVCenter, bold=stat == member.main)
            self.words(painter, QRectF(x + third * 0.5, y, third * 0.17, each - 4), str(score), size + 4, TEXT, Qt.AlignmentFlag.AlignCenter, bold=True)
            self.words(painter, QRectF(x + third * 0.67, y, third * 0.16, each - 4), f"{mod:+d}", size + 3, GOOD if mod > 0 else BAD if mod < 0 else SOFT, Qt.AlignmentFlag.AlignCenter, bold=True)
            if member.points and member.stats[stat] < 20:
                self.button(painter, QRectF(box.right() - 32, y + 3, 28, each - 10), "+", lambda s=stat: (game.spend(member, s), self.sync_health(member), self.changed.emit()), color="#7a5c1e", size=15)
            y += each
        self.words(painter, QRectF(x, y + 1, third - 8, 18), "* decides attacks. Every 2 points above 10 add 1 to rolls.", 11.5 * scale, SOFT)
        y += 24
        self.heading(painter, x, y, third, "Gear", size)
        for slot, name in quest_gear.SLOTS.items():
            item = member.gear[slot]
            if not item: continue
            y += row
            self.words(painter, QRectF(x, y, third - 8, row), f"{name}: {describe_item(item)}", size - 0.5, TEXT)
        self.button(painter, QRectF(x, y + row * 1.15, 150, 28 * scale), "Change equipment", lambda: self.open_bag("gear"), size=12.5)
        # Middle: where the numbers come from, and what the member can do
        x, y = x + third + 12, top
        kind = member.rules
        self.heading(painter, x, y, third, "In a fight", size)
        attack = sum(value for _, value in member.hit_parts())
        dex = min(kind.most_dex, member.mod("DEX"))
        rows = [("Health", f"{member.health} of {member.most_health}"), ("Energy", f"{member.energy} of {member.most_energy}"),
                ("Armor", f"{member.armor} = {kind.armor} {kind.title}" + (f" {dex:+d} DEX" if dex else "") + (f" {gained:+d} gear" if (gained := member.armor - kind.armor - dex) else "")),
                ("To hit", f"d20 {attack:+d} = " + " ".join(f"{value:+d} {name}" for name, value in member.hit_parts() if value)),
                ("Damage", f"{member.dice} {member.damage_bonus():+d}, reach {member.reach}"), ("Moves", f"{member.speed} tiles a turn, sees {max(1, member.eyes)} in the dark"), ("Goes first", f"d20 {member.dodge:+d}")]
        for name, value in rows:
            y += row
            self.words(painter, QRectF(x, y, third * 0.26, row), name, size, SOFT)
            self.words(painter, QRectF(x + third * 0.26, y, third * 0.74, row), value, size, TEXT)
        y += row * 1.4
        self.heading(painter, x, y, third, "Checks", size)
        y += row
        for number, (skill, stat) in enumerate(SKILLS.items()):
            at = QRectF(x + (number % 2) * third / 2, y + (number // 2) * row, third / 2, row)
            trained = skill in member.trained
            self.words(painter, at, f"{skill} {sum(v for _, v in member.skill_parts(skill)):+d} ({stat}{', trained' if trained else ''})", size - 1, TEXT if trained else SOFT)
        y += row * 3.4
        self.heading(painter, x, y, third, "Skills", size)
        y += row
        for skill in kind.skills:
            known = skill.level <= member.level
            self.words(painter, QRectF(x, y, third, row), skill.name + (f", {skill.cost} energy" if known else f", from level {skill.level}"), size, TEXT if known else QColor("#6d7488"), bold=known)
            text = skill.text
            tall = self.tall_of(text, size - 1.5, third)
            self.words(painter, QRectF(x, y + row * 0.9, third, tall + 2), text, size - 1.5, SOFT if known else QColor("#5a6074"), wrap=True)
            y += row * 0.95 + tall + 3 * scale
        known = member.spells
        if known: self.words(painter, QRectF(x, y, third, 44 * scale), "Spells (M to read them): " + ", ".join(s.name for s in known), size - 1.5, QColor("#c79bff"), wrap=True)
        # Right: the record
        x, y = x + third + 12, top
        self.heading(painter, x, y, third, f"{member.name}'s record", size)
        r = member.record
        thrown = r.get("hits", 0) + r.get("misses", 0)
        for name, value in (("Monsters beaten", r.get("kills", 0)), ("Damage dealt", r.get("damage", 0)), ("Biggest hit", r.get("biggest", 0)), ("Attacks that hit", f"{r.get('hits', 0)} of {thrown}" + (f" ({100 * r.get('hits', 0) // thrown}%)" if thrown else "")),
                            ("Rolled a 20 / a 1", f"{r.get('criticals', 0)} / {r.get('fumbles', 0)}"), ("Health given back", r.get("healed", 0)), ("Skills used", r.get("skills", 0)), ("Knocked out", r.get("falls", 0))):
            y += row
            self.words(painter, QRectF(x, y, third * 0.6, row), name, size, SOFT)
            self.words(painter, QRectF(x + third * 0.6, y, third * 0.38, row), str(value), size, TEXT, bold=True)
        y += row * 1.5
        self.heading(painter, x, y, third, "All your heroes so far", size)
        for name, value in game.lifetime():
            y += row
            if y + row > table.bottom() - 4: break
            self.words(painter, QRectF(x, y, third * 0.6, row), name, size, SOFT)
            self.words(painter, QRectF(x + third * 0.6, y, third * 0.4, row), str(value), size, TEXT, bold=True)

    def draw_journal(self, painter, table):
        game, half = self.game, (table.width() - 48) / 2
        x, top = table.x() + 16, table.y() + 58
        self.heading(painter, x, top, half, "The story so far", 13.5)
        bottom = table.bottom() - 10
        if self.shows_names or not game.uses_names: # It can name folders
            for part in reversed(game.story): # The newest at the bottom
                text = f"Day {part['day']}: {part['text']}"
                tall = self.tall_of(text, 13, half - 8)
                if bottom - tall < top + 28: break
                bottom -= tall + 5
            bottom = top + 28 if game.story and part is game.story[0] else bottom
            shown = game.story if bottom == top + 28 else game.story[game.story.index(part) + 1:]
            for part in shown:
                text = f"Day {part['day']}: {part['text']}"
                tall = self.tall_of(text, 13, half - 8)
                self.words(painter, QRectF(x, bottom, half - 8, tall + 2), text, 13, TEXT, wrap=True)
                bottom += tall + 5
        x += half + 16
        if game.campaign:
            for number, name in enumerate(("Combos", "The world")): self.button(painter, QRectF(table.right() - 232 + number * 110, top - 10, 104, 28), name, lambda n=number: setattr(self, "shows_world", bool(n)), is_on=self.shows_world == bool(number), size=12.5)
            if self.shows_world: return self.draw_world(painter, QRectF(x, top + 28, half - 8, table.bottom() - top - 38))
        known = game.totals.get("known_combos", {})
        self.heading(painter, x, top, half, f"Combos, {len(known)} of {len(rules.COMBOS)} found", 13.5)
        self.words(painter, QRectF(x, top + 26, half - 8, 38), "A skill leaves a trace on a monster. The next skill that fits sets it off, with 1d6 more damage if a friend left the trace.", 12.5, SOFT, wrap=True)
        row = min(25.0, (table.bottom() - top - 72) / len(rules.COMBOS))
        for number, combo in enumerate(rules.COMBOS):
            y, count = top + 66 + number * row, known.get(combo.name, 0)
            self.words(painter, QRectF(x, y, half * 0.3, row), combo.name if count else "???", 13, GOLD if count else QColor("#6d7488"), Qt.AlignmentFlag.AlignVCenter, bold=bool(count))
            hint = f"{combo.text} {combo.dice}, used {count}x" if count else f"Something on a {STATUSES[combo.trace].lower()} monster..."
            self.words(painter, QRectF(x + half * 0.3, y, half * 0.7 - 8, row), hint, 12, SOFT if count else QColor("#5a6074"), Qt.AlignmentFlag.AlignVCenter)

    def draw_world(self, painter, area):
        """What the user has learned about the world of a campaign: titles, and the text of one of them."""
        told, y = self.game.told_lore(), area.y()
        if not told: return self.words(painter, area, "Nothing yet. Talk to people and look around.", 13.5, SOFT)
        self.lore_number = min(self.lore_number, len(told) - 1)
        across, first = 3, self.lore_number // 12 * 12
        wide = (area.width() + 6) / across - 6
        for number, (title, _) in enumerate(told[first:first + 12]):
            self.button(painter, QRectF(area.x() + number % across * (wide + 6), y + number // across * 34, wide, 29), self.shorten(title, 12, wide - 14), lambda n=first + number: setattr(self, "lore_number", n), is_on=first + number == self.lore_number, size=12)
        y += (min(12, len(told) - first) + across - 1) // across * 34 + 6
        if len(told) > 12:
            self.button(painter, QRectF(area.x(), y, area.width(), 27), f"More ({first // 12 + 1} of {(len(told) - 1) // 12 + 1})", lambda: setattr(self, "lore_number", (first + 12) if first + 12 < len(told) else 0), size=12)
            y += 34
        title, text = told[self.lore_number]
        self.words(painter, QRectF(area.x(), y, area.width(), 26), title, 17, GOLD, bold=True)
        room, size = QRectF(area.x(), y + 28, area.width(), area.bottom() - y - 28), 14.0
        while size > 9.5 and self.tall_of(text, size, area.width()) > room.height(): size -= 0.5
        self.words(painter, room, text, size, TEXT, wrap=True)

    def sync_health(self, member):
        if member.id in self.seen: self.seen[member.id].health = member.health

    def heading(self, painter, x, y, wide, text, size):
        y -= 5
        self.words(painter, QRectF(x, y, wide, size * 1.5), text, size + 1.5, GOLD, bold=True)
        painter.fillRect(QRectF(x, y + size * 1.55, wide - 8, 1), QColor(255, 210, 63, 70))

    # The first page

    def draw_title(self, painter):
        pick, wide, tall = self.pick, self.width(), self.height()
        table = QRectF(self.table())
        if self.wallpaper is not None:
            painter.drawImage(QRectF(0, 0, wide, tall), self.wallpaper, QRectF(0, 0, wide * self.devicePixelRatioF(), tall * self.devicePixelRatioF()))
            painter.fillRect(self.rect(), QColor(10, 11, 24, 200))
        middle = table.center().x()
        scale = min(1.0, tall / (890 + 40 * pick["has_save"] + 40 * bool(pick["others"])))
        self.words(painter, QRectF(table.x(), 18 * scale, table.width(), 62 * scale), "DESKTOP QUEST", 50 * scale, GOLD, Qt.AlignmentFlag.AlignCenter, bold=True)
        self.words(painter, QRectF(table.x(), 78 * scale, table.width(), 24), f"Your desktop is the board. {self.digit_name} is your first companion, and also the game master.", 15 * scale, SOFT, Qt.AlignmentFlag.AlignCenter)
        y = 116 * scale
        if pick["has_save"]:
            self.button(painter, QRectF(middle - 170, y, 340, 46 * scale), "Continue your quest", lambda: self.wants_start.emit("", [], "", True), color="#2f7d4a", size=17)
            y += 56 * scale
            self.words(painter, QRectF(table.x(), y, table.width(), 20), "Or start with a new hero. This one waits here until you come back.", 13, SOFT, Qt.AlignmentFlag.AlignCenter)
            y += 26 * scale
        if pick["others"]:
            part = min(200, (table.width() - 40) / len(pick["others"]) - 8)
            x = middle - (part + 8) * len(pick["others"]) / 2 + 4
            for number, (name, about) in enumerate(pick["others"]):
                self.button(painter, QRectF(x, y, part, 40 * scale), f"Play {name}", lambda n=number: self.wants_hero.emit(n), note=about, size=13 * scale, color="#2c4a5c")
                x += part + 8
            y += 48 * scale
        # First who, then what
        each = min(118, (table.width() - 40) / len(srd.SPECIES) - 6)
        x = middle - (each + 6) * len(srd.SPECIES) / 2 + 3
        for name, about in srd.SPECIES.items():
            box, is_on = QRectF(x, y, each, 80 * scale), pick["species"] == name
            self.plate(painter, box, QColor("#3b3f6e") if is_on else QColor("#2b2f50") if box.contains(self.mouse) else QColor("#20233c"), GOLD if is_on else LINE, 8)
            self.at(painter, QPointF(box.center().x(), y + 34 * scale), 50 * scale)
            art.draw_hero(painter, "", self.clock, species=name)
            painter.restore()
            self.words(painter, QRectF(x, y + 60 * scale, each, 18), about["title"], 12.5 * scale, TEXT, Qt.AlignmentFlag.AlignHCenter, bold=True)
            self.buttons.append((box, lambda n=name: pick.update(species=n), True))
            x += each + 6
        y += 84 * scale
        over = next((n for n, b in zip(srd.SPECIES, [b for b, *_ in self.buttons[-len(srd.SPECIES):]]) if b.contains(self.mouse)), pick["species"])
        self.words(painter, QRectF(table.x(), y, table.width(), 20 * scale), srd.SPECIES[over]["text"], 13 * scale, SOFT, Qt.AlignmentFlag.AlignHCenter)
        y += 26 * scale
        kinds = [kind for kind in KINDS if kind != "robot"]
        each = min(210, (table.width() - 60) / len(kinds) - 10)
        x = middle - (each + 10) * len(kinds) / 2 + 5
        card = 212 * scale
        for kind in kinds:
            about, box = KINDS[kind], QRectF(x, y, each, card)
            is_on = pick["kind"] == kind
            self.plate(painter, box, QColor("#3b3f6e") if is_on else QColor("#2b2f50") if box.contains(self.mouse) else QColor("#20233c"), GOLD if is_on else LINE, 10)
            self.at(painter, QPointF(box.center().x(), y + 50 * scale), 74 * scale)
            art.draw_hero(painter, kind, self.clock, is_on=is_on, species=pick["species"])
            painter.restore()
            self.words(painter, QRectF(x, y + 90 * scale, each, 24), about.title, 17 * scale, TEXT, Qt.AlignmentFlag.AlignHCenter, bold=True)
            self.words(painter, QRectF(x + 8, y + 116 * scale, each - 16, 44 * scale), about.text, 12.5 * scale, SOFT, Qt.AlignmentFlag.AlignHCenter, wrap=True)
            self.words(painter, QRectF(x + 6, y + 164 * scale, each - 12, 18), f"Health die d{about.health}, armor {about.armor}", 12 * scale, TEXT, Qt.AlignmentFlag.AlignHCenter)
            self.words(painter, QRectF(x + 6, y + 184 * scale, each - 12, 18), f"First skill: {about.skills[0].name}", 12 * scale, TEXT, Qt.AlignmentFlag.AlignHCenter)
            self.buttons.append((box, lambda k=kind: pick.update(kind=k), True))
            x += each + 10
        y += card + 16 * scale
        # The stats: six throws of four dice each, without the lowest one
        stats = rules.deal_stats(pick["kind"], [score for score, _ in pick["rolls"]])
        thrown = dict(zip(KINDS[pick["kind"]].order, pick["rolls"]))
        part = min(110, (table.width() - 200) / 6 - 8)
        x = middle - (part + 8) * 3 - 70
        for stat in STATS:
            box = QRectF(x, y, part, 84 * scale)
            self.plate(painter, box, QColor("#20233c"), LINE, 8)
            self.words(painter, QRectF(x, y + 5 * scale, part, 16), STATS[stat], 11.5 * scale, SOFT, Qt.AlignmentFlag.AlignHCenter)
            self.words(painter, QRectF(x, y + 20 * scale, part, 32 * scale), f"{stats[stat]} ({modifier(stats[stat]):+d})", 20 * scale, TEXT, Qt.AlignmentFlag.AlignCenter, bold=True)
            dice = thrown[stat][1]
            self.words(painter, QRectF(x, y + 58 * scale, part, 18), f"{dice[0]} + {dice[1]} + {dice[2]}, not {dice[3]}", 11 * scale, SOFT, Qt.AlignmentFlag.AlignHCenter)
            x += part + 8
        self.button(painter, QRectF(x + 4, y + 14 * scale, 132, 54 * scale), "Roll again", self.roll_again, note="4 dice, best 3")
        y += 100 * scale
        # The name, and whether the game may read real ones
        box = QRectF(middle - 330, y, 200, 44 * scale)
        self.button(painter, box, pick["name"] + ("|" if self.pick["typing"] and time.monotonic() % 1 < 0.5 else ""), lambda: pick.update(typing=True), note="Hero's name, just type", size=14)
        self.button(painter, QRectF(middle - 120, y, 450, 44 * scale), "Real names: yes" if pick["names"] else "Real names: no", lambda: pick.update(names=not pick["names"]), is_on=pick["names"], size=14,
                    note="Click to change")
        y += 50 * scale
        told = ("Icons and files become places and monsters. The game reads their names, types and sizes, and a folder only when you go in. It never opens, moves or changes anything, and nothing leaves this computer."
                if pick["names"] else "No name is read, and no folder. Luck decides what each icon is, and the dungeons are made up.")
        self.words(painter, QRectF(middle - 330, y, 660, 40 * scale), told, 12.5 * scale, SOFT, Qt.AlignmentFlag.AlignHCenter, wrap=True)
        y += 46 * scale
        self.button(painter, QRectF(middle - 330, y, 322, 48 * scale), self.shorten(pick["title"], 15, 300), self.open_shelf, note="Click to pick or make a campaign", size=15, color="#2c4a5c")
        self.button(painter, QRectF(middle + 8, y, 322, 48 * scale), "Start the adventure", lambda: self.wants_start.emit(pick["kind"], [score for score, _ in pick["rolls"]], pick["name"].strip() or "Hero", pick["names"]), color="#6a4bd6", size=17)
        self.button(painter, QRectF(table.right() - 142, tall - 52, 130, 40), "Esc Leave", self.leave)
        credit = f"{srd.CREDIT} {srd.CHANGES}"
        room = QRectF(table.x() + 12, tall - self.tall_of(credit, 9.5, table.width() - 180) - 6, table.width() - 180, 60)
        self.words(painter, room, credit, 9.5, QColor("#7d86a0"), wrap=True)

    def roll_again(self):
        self.pick["rolls"] = rules.roll_stats(rules.Dice())
        self.noise.emit("chess_move")
