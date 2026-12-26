"""Digit's lair: a room of its own that it decorates, which can take the place of the desktop.

The room is always there. "Turn my desktop into your lair" shows it on one screen, behind all windows.
While it doesn't show, Digit can still go there through a portal and bring something along.

Nothing real is changed: not the wallpaper, not the icons, no files. The room is a window of Digit's on top
of the wallpaper (lair_room.py), so when it closes, also in a crash, the desktop is as it always was.

What is in the room, and where Digit wants it, is kept in lair.json. Digit goes deeper into the room by
getting smaller, see set_depth().
"""
import base64
import json
import math
import random
import re
import time

from PyQt6.QtCore import QObject, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QImage, QRegion
from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QFormLayout, QLabel, QListWidget, QListWidgetItem, QWidget

import bodies
import commands
import desktop_icons
from lair_room import CEILING, FLOOR, KINDS, WALL, Copy, Order, RoomWindow, Space, frames_around, open_part

STYLES = {"workshop": "a workshop", "station": "a space station", "arcade": "an arcade", "cozy": "a cozy cabin"}
AUTO = "Digit decides"
FILE = "lair.json"
FIND_HOURS = 7 # Between two things that Digit finds by itself
NEW_LOOK_DAYS = 4
MOST_THINGS = 24
SIGNS = ["HOME SWEET 127.0.0.1", "NO HUMANS AFTER 9", "BEWARE OF THE ROBOT", "THERE'S NO PLACE LIKE ~"]
CLOTH = ["#d2553f", "#3f7ab8", "#c94f7c", "#5c9e62", "#8a5bb0"]

# --- What the user can say ---

ROOM = r"(?:lair|room|den|hideout|headquarters|hq|bedroom|crib|base)"
BACK_TO_NORMAL = r"(?:back to (?:my |the )?normal(?: desktop)?|(?:back )?to normal)"
OPEN = re.compile(
    rf"(?:turn|transform|change|make|convert|morph) (?:my|the|this) (?:desktop|screen) (?:in)?to (?:your|a|the) (?:own |secret )?{ROOM}"
    rf"|(?:make|let) (?:my|the|this) (?:desktop|screen) (?:be )?(?:your|a) (?:own |secret )?{ROOM}"
    rf"|(?:open(?: up)?|show(?: me)?|let me see|can i see|bring up|enter|turn on) (?:your|the) (?:own |secret )?{ROOM}(?: again)?"
    rf"|(?:your )?lair(?: mode)?(?: on)?|(?:decorate|take over|move into) (?:my|the) desktop|make yourself at home", re.IGNORECASE)
CLOSE = re.compile(
    rf"(?:close|hide|turn off|shut) (?:your|the) {ROOM}(?: mode)?|{ROOM}(?: mode)? off|(?:give|bring|get) (?:me )?(?:back )?my (?:normal |real |old )?desktop(?: back)?"
    rf"|i want my (?:normal |real |old )?desktop back|(?:turn|change|put) (?:my|the) desktop {BACK_TO_NORMAL}|back to (?:my|the) (?:normal |real |old )?desktop|(?:normal|real) desktop(?: please)?", re.IGNORECASE)
REDECORATE = re.compile(rf"(?:re)?(?:decorate|arrange|design|do)(?: up)? (?:your|the) {ROOM}(?: again)?|move (?:some |your )?(?:things|stuff|furniture) around|rearrange (?:your )?(?:things|stuff|furniture)", re.IGNORECASE)
FIND_MORE = re.compile(rf"(?:find|get|add|bring) (?:yourself )?(?:something|a thing|some(?:thing)? (?:more|new)|more (?:things|stuff|furniture|decorations?))(?: new| nice| cool)?(?: (?:for|to|in) (?:your|the) {ROOM})?", re.IGNORECASE)
LOOK = re.compile(rf"(?:make|turn|change) (?:your|the) {ROOM}(?: look)?(?: in)?(?:to)?(?: like)? (?:an? |the )?(?P<style>(?:space ?)?station|space ?ship|spacey|workshop|garage|arcade|neon|cozy|cosy|(?:cozy |log |wooden )?cabin|(?:cozy|cosy) (?:room|cabin))(?: style)?", re.IGNORECASE)
WHAT = re.compile(rf"what(?:'s| is| do you have| have you got| things are)(?: there)? in (?:your|the) {ROOM}|(?:tell me about|describe) your {ROOM}|(?:do you|you) have (?:a|your own) {ROOM}|what(?:'s| is) your {ROOM} like|how(?:'s| is) your {ROOM}|where do you (?:live|sleep)", re.IGNORECASE)
THE = r"(?:your |the |that |this |those |these )"
MOVE = re.compile(rf"(?:move|put|place|push|shove) {THE}(?P<thing>.+?) (?:(?:a (?:bit|little) )?(?:more )?(?:to |on |in |at )?(?:the )?(?P<side>left|right|back|front|middle|cent(?:er|re))(?: side| wall)?|(?P<other>somewhere else|around|elsewhere))", re.IGNORECASE)
REMOVE = re.compile(rf"(?:(?:remove|get rid of|throw (?:out|away)|take down|put away|lose|ditch|hide) {THE}(?P<a>.+?)|take {THE}(?P<b>.+?) (?:down|away|out)|put {THE}(?P<c>.+?) away)(?: (?:from|out of|in) (?:your|the) {ROOM})?", re.IGNORECASE)
RESTORE = re.compile(rf"(?:bring back|put back|put up|get back) {THE}(?P<a>.+?)(?: again)?|(?:put|bring|get) {THE}(?P<b>.+?) (?:back|up)(?: again)?", re.IGNORECASE)
LIKE = re.compile(rf"i (?:really |totally )?(?:like|love|dig|adore) {THE}(?:new )?(?P<a>.+?)|{THE}(?:new )?(?P<b>.+?) (?:is|are|looks?) (?:so |really |very |pretty )?(?:cool|great|nice|awesome|beautiful|amazing|cute|good)", re.IGNORECASE)
DISLIKE = re.compile(rf"i (?:really )?(?:don't like|do not like|hate|dislike) {THE}(?:new )?(?P<a>.+?)|{THE}(?:new )?(?P<b>.+?) (?:is|are|looks?) (?:so |really |very |pretty )?(?:ugly|awful|bad|terrible|horrible)", re.IGNORECASE)
SHOW = re.compile(rf"(?:show me|bring me|get me|get|grab|fetch|let me see|can i see) {THE}(?P<thing>.+?)(?: (?:from|out of|in) (?:your|the) {ROOM})?", re.IGNORECASE)
GO = re.compile(rf"(?:go|walk|come) (?:to|over to|stand (?:by|next to)) {THE}(?P<thing>.+?)", re.IGNORECASE)
STILL = re.compile(rf"(?:(?:stop|quit) (?:moving|shaking|tilting)|don't (?:move|shake|tilt)|keep) (?:your|the) {ROOM}(?: still| from moving)?(?: (?:when i move|with) (?:my|the) mouse)?|(?:your|the) {ROOM} should(?: not|n't) move(?: with (?:my|the) mouse)?", re.IGNORECASE)
MOVING = re.compile(rf"(?:move|tilt) (?:your|the) {ROOM} with (?:my|the) mouse(?: again)?", re.IGNORECASE)
REST = re.compile(r"(?:go )?(?:rest|sleep|nap|charge|recharge|take a nap)(?: yourself)? (?:in|on|at) (?:your )?(?:charging )?(?:bed|dock|station|charger)", re.IGNORECASE)
WHOLE_ROOM = re.compile(ROOM, re.IGNORECASE)
PATTERNS = [OPEN, CLOSE, REDECORATE, FIND_MORE, LOOK, WHAT, REST, STILL, MOVING] # For tricks.py: phrases that are taken

REPLIES = {
    "open": ["Welcome to my lair! Wipe your feet.", "Home, sweet home. Mind the furniture.", "Ta-da! Same desktop, better landlord."],
    "is open": ["You're looking at it! Nice, isn't it?", "It's right here, behind your windows."],
    "close": ["Lair closed. Your desktop is just how you left it.", "Okay, back to boring. Everything's where it was."],
    "is closed": ["The lair isn't open right now. This is your normal desktop."],
    "like": ["Finally, someone with taste. The {thing} stays.", "Thank you! I picked the {thing} myself."],
    "dislike": ["Ouch. Fine, the {thing} goes into storage.", "The {thing}? You have no eye for design. But okay, it's gone."],
    "remove": ["Okay, the {thing} goes into storage.", "Bye, {thing}. We had good times."],
    "restore": ["The {thing} is back where it belongs!", "I missed that {thing}."],
    "move": ["Lifting with my knees. The {thing} is on its way!", "Moving the {thing}. You're the boss, I'm the crane."],
    "show": ["One moment, I'll get my {thing}!", "My {thing}? With pleasure."],
    "find": ["I know just the thing. Hold on!", "Shopping time!"],
    "arrange": ["Good idea. This room needs a little feng shui.", "Interior design mode. Stand back."],
    "go": ["On my way!"],
}


def thing_called(words):
    """The kinds of things that the user may mean with these words."""
    words = words.strip()
    for said in (words, re.sub(r"^(?:(?:new|old|little|big|giant|cool|ugly|neon) )+", "", words, flags=re.IGNORECASE)):
        found = [name for name, kind in KINDS.items() if re.fullmatch(kind.words, said, re.IGNORECASE)]
        if found: return found
    return []


class Lair(QObject):
    STEP_SECONDS = 0.4 # Between looks at the other windows
    ICON_SECONDS = 3
    LEAP_SECONDS = 0.6 # To the front of the room, when Digit has something else to do
    OPEN_SECONDS = 1.1
    DEEPEST = 0.8

    changed = pyqtSignal() # Something is in another place, or the room opened or closed

    def __init__(self, pet, save_json):
        super().__init__(pet)
        self.pet, self.save_json = pet, save_json
        self.rooms = {} # Character: {"things", "style", ...}
        self.room = None # The window, while the room is open
        self.places = {} # id: where it really is, after making way for icons
        self.frames, self.icon_boxes = [], None
        self.made = {} # What each picture was made from, so only new ones are drawn again
        self.job = 0 # Newer pictures replace older ones
        self.aside = False # The desktop RPG is there instead
        self.depth = 0.0 # Of Digit, from 0 at the front to 1 at the back wall
        self.path = [] # Where it still goes: points on the floor, see Space.find_way()
        self.heading = 0.0 # Which way it walks: 0 to the side, more than 0 away from the viewer, less toward them
        self.leap = None # (depth, seconds) while it jumps to the front
        self.shown_depth = None
        self.lift = 0.0 # While it stands on its dock
        self.script, self.asked, self.going_to_bed = None, False, False # asked: the user wants it, so it goes on while the chat is open
        self.carried = None # (id, picture, height) of what is over Digit's head
        self.landing = False # It is about to be back in the room
        self.portrait_until = 0 # The page draws a picture of one thing meanwhile
        self.hears_plant = False
        self.since_sway, self.sway_pause, self.raised = 0.0, 0.05, 0.0
        self.copy, self.fronts = None, [] # Windows for that, and for what Digit is behind
        self.open_area = None # Where the desktop shows
        self.order = Order()
        self.last_step = self.last_look = self.last_icons = time.monotonic()
        self.closing = False
        self.load()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.look)
        self.again = QTimer(self, singleShot=True) # A few changes at once make one picture
        self.again.timeout.connect(self.make_pictures)

    # --- What stays ---

    def load(self):
        try:
            with open(FILE, encoding="utf-8") as f: rooms = json.load(f)
            for name, room in rooms.items():
                things = [t for t in room["things"] if t.get("kind") in KINDS and len(t["at"]) == 2]
                for t in things: t["at"] = [min(1.0, max(0.0, float(v))) for v in t["at"]]
                self.rooms[name] = {**room, "things": things}
        except FileNotFoundError: pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: print(f"Lair Load Error: {type(e).__name__}: {e}")

    def save(self):
        try: self.save_json(FILE, self.rooms)
        except OSError as e: print(f"Lair Save Error: {e}")

    @property
    def is_robot(self): return "robot" in self.pet.effects_now()

    @property
    def key(self):
        """What the room is saved under. All of Digit's bodies share one."""
        return bodies.owner(self.pet.shown_character) or "sprites"

    @property
    def home(self):
        """The room of the character that Digit wears. Each has its own."""
        name = self.key
        if name not in self.rooms:
            robot = self.is_robot
            self.rooms[name] = {"things": [], "style": "workshop" if robot else "cozy", "since": time.time(), "found": time.time(), "styled": time.time(), "next": 1}
            for kind, about in KINDS.items():
                if about.starts and about.robot in (None, robot): self.add(kind)
        return self.rooms[name]

    def add(self, kind, **more):
        room = self.rooms[self.key]
        thing = {"id": f"{kind}{room['next']}", "kind": kind, "at": list(KINDS[kind].home), "seed": random.randrange(1, 10 ** 6), "since": time.time(), "on": True, "liked": 0, **more}
        if kind == "sign": thing["text"] = random.choice(SIGNS)
        if kind == "beanbag": thing["color"] = random.choice(CLOTH)
        room["next"] += 1
        room["things"].append(thing)
        return thing

    def things(self): return [t for t in self.home["things"] if t["on"]]

    def find(self, kind): return next((t for t in self.home["things"] if t["kind"] == kind), None)

    def earn(self, kind, note):
        """A trophy for something that Digit or the user really did. Calling it again changes the words on it."""
        if kind not in KINDS or not KINDS[kind].trophy: return
        thing = self.find(kind)
        if thing and thing.get("note") == note: return
        if thing: thing["note"] = note
        else: self.add(kind, note=note)
        self.save()
        self.refresh()

    def collect_trophies(self):
        """What Digit did in the other features."""
        pet = self.pet
        try:
            wins = pet.battle.wins
            if wins: self.earn("battletrophy", f"Level {wins + 1} bug hunter")
            if wins >= 10: self.earn("cup", f"{wins} battles won")
            if pet.chess:
                beaten = pet.chess.count_results()[1]
                user = pet.config.get("user_name", "").strip()[:12] or "my human"
                if beaten: self.earn("chesstrophy", f"Beat {user} at chess" + (f" {beaten} times" if beaten > 1 else ""))
            favorite = pet.jukebox.taste.favorite
            if favorite: self.earn("disc", str(favorite["title"])[:26])
            shelf = self.find("shelf")
            books = [book.title for book in pet.reading.shelf.books][-20:]
            if shelf and shelf.get("books", []) != books:
                shelf["books"] = books
                self.refresh()
        except Exception as e: # The other features may change, and the room works without them
            print(f"Lair Trophies: {type(e).__name__}: {e}")

    def catch_up(self):
        """Digit was in its room while nobody watched, so there may be something new."""
        days = int((time.time() - self.home["found"]) / 86400)
        if not self.pet.config.get("lair_decorates", True) or days < 1: return
        for _ in range(min(3, days)):
            kind = self.pick_new()
            if kind: self.add(kind)
        self.home["found"] = time.time()
        self.save()

    # --- Opening and closing ---

    @property
    def is_open(self): return self.room is not None and not self.closing

    @property
    def is_showing(self): return self.is_open and self.room.isVisible() and self.room.whole is not None

    @property
    def is_active(self):
        """Whether Digit is busy with something in its room."""
        return self.script is not None

    def can_draw(self):
        return bool(self.pet.body and self.pet.body.is_ready and self.pet.shown_character)

    def open(self, screen=None, by_user=True):
        """Returns "" or why it can't."""
        if by_user: self.pet.config["lair_open"] = True
        if not self.can_draw(): return "I need my 3D body for that. You can turn it on in Settings, under Look."
        if self.quest_is_on(): return "The desktop is full of dungeons right now. Finish the game first."
        self.close(quick=True)
        screen = screen or self.pet.current_screen()
        if by_user:
            self.pet.config["lair_screen"] = screen.name()
            self.pet.save_config()
        area = screen.availableGeometry()
        place = next(p for p in self.pet.places() if p.screen is screen)
        self.collect_trophies()
        self.catch_up()
        self.opened_by_user = by_user
        self.room = RoomWindow(screen, Space(screen.geometry().width(), screen.geometry().height(), area.bottom() + 1 - screen.geometry().top(), self.pet.feet))
        self.room.draw_more = self.draw_plant
        self.room.shown = 0.0
        self.place, self.frames, self.icon_boxes = place, [], None
        self.made, self.closing = {}, False
        self.look_for_icons()
        self.look_at_windows()
        self.timer.start(round(self.STEP_SECONDS * 1000))
        plant = getattr(self.pet, "plant", None)
        if plant and not self.hears_plant:
            self.hears_plant = True
            plant.changed.connect(self.show_plant)
        self.make_pictures()
        return ""

    def close(self, quick=False, by_user=False):
        """The normal desktop is back."""
        if by_user:
            self.pet.config["lair_open"] = False
            self.pet.save_config()
        self.stop_script()
        if self.room is None: return
        if quick:
            if self.depth: self.pet.floor = None # It doesn't stumble, it only stands somewhere else
            self.job += 1
            self.timer.stop()
            self.again.stop()
            room, self.room = self.room, None
            room.close()
            room.deleteLater()
            for each in self.fronts: each.close(); each.deleteLater()
            self.fronts, self.places, self.closing = [], {}, False
            self.path = [] # A stroll in the room ends too
            self.set_depth(0)
            self.changed.emit()
            return
        self.closing = True
        self.room.origin = self.digit_at()

    def restore(self):
        """Opens it again when Digit starts, or its character changed."""
        if self.pet.config.get("lair_open") and self.room is None and not self.aside:
            wanted = self.pet.config.get("lair_screen")
            screens = QApplication.screens()
            self.open(next((s for s in screens if s.name() == wanted), self.pet.current_screen()), by_user=False)

    def handle_character(self):
        """A character has been loaded."""
        self.close(quick=True)
        self.shown_depth = None
        QTimer.singleShot(1500, self.restore)

    def handle_screens_changed(self):
        self.close(quick=True)
        QTimer.singleShot(2500, self.restore)

    def step_aside(self, aside):
        """For what needs the whole desktop, such as the RPG."""
        self.aside = aside
        if aside: self.close(quick=True)
        else: self.restore()

    def quest_is_on(self): return bool(getattr(getattr(self.pet, "quest", None), "is_open", False))

    def digit_at(self):
        area = self.room.geometry()
        return QPointF(self.pet.x_pos + self.pet.wide / 2 - area.left(), self.pet.y_pos + self.pet.feet * 0.6 - area.top())

    # --- Pictures of the room ---

    def looks(self):
        effects = self.pet.body.effects if self.pet.body else {}
        parts = effects.get("colors", {}).get("parts", {})
        color = lambda name, other: parts.get(name, {}).get("color") or parts.get(name, {}).get("normal") or other
        wanted = self.pet.config.get("lair_style", AUTO)
        style = next((s for s in STYLES if s == wanted), self.home["style"])
        return {"style": style, "energy": self.pet.energy_color(), "light": color("light", "#e2e4e9"), "dark": color("dark", "#32353b"), "robot": self.is_robot, "number": self.pet.robot_number()}

    def refresh(self):
        if not self.is_open: return
        self.job += 1 # What is being made now is out of date
        self.again.start(150)

    def make_pictures(self):
        """Has the page draw what is new. Everything changes at once when it is done."""
        room, body = self.room, self.pet.body
        if not self.is_open or not self.can_draw(): return
        if time.monotonic() < self.portrait_until: # The page has only one room at a time
            self.again.start(200)
            return
        self.job += 1
        job, ratio, things = self.job, room.ratio, self.things()
        order = {kind: i for i, kind in enumerate(KINDS)}
        things.sort(key=lambda t: (t["id"] != self.first, -t["liked"], order[t["kind"]]) if self.first else (0, -t["liked"], order[t["kind"]]))
        places = room.space.arrange(things, [f.boundingRect() for f in self.frames])
        carried = self.carried[0] if self.carried and not self.landing else None
        lands = self.landing
        spec = room.space.describe([t for t in things if t["id"] != carried], places, self.looks())
        look = {key: value for key, value in spec.items() if key != "things"}
        made = {t["id"]: json.dumps([t, look], sort_keys=True) for t in spec["things"]}
        new = {name: self.room.pictures[name] for name, key in made.items() if self.made.get(name) == key and name in room.pictures}
        missing = [name for name in made if name not in new]
        shells = []
        still_wanted = lambda: job == self.job and self.room is room and self.pet.body is body

        def picture(url):
            image = QImage()
            image.loadFromData(base64.b64decode(url.split(",", 1)[1]))
            return image.convertToFormat(QImage.Format.Format_RGB32 if "jpeg" in url[:20] else QImage.Format.Format_ARGB32_Premultiplied)

        def got_shell(url):
            if not still_wanted(): return
            if not url:
                print("Lair: the room couldn't be drawn")
                self.close(quick=True)
                return
            shells.append(picture(url))
            go_on()

        def go_on():
            if missing:
                name = missing.pop()
                body.draw_thing(name, ratio, lambda found: got_thing(name, found))
                return
            body.set_room(None)
            room.pictures = {**new, **({carried: room.pictures[carried]} if carried in room.pictures else {})}
            self.made, self.places = {**made, **({carried: self.made.get(carried)} if carried else {})}, places
            kinds = {t["id"]: t for t in things}
            room.depths = {**room.depths, **{name: places[name][1] if KINDS[kinds[name]["kind"]].where != WALL else 0.99 for name in new}}
            for name in new: # A rug lies under everything
                if kinds[name]["kind"] == "rug": room.depths[name] = 0.999
            if lands: self.end_carrying()
            room.shell = shells[0]
            room.frames, room.energy = self.frames, type(room.energy)(self.pet.energy_color())
            room.compose()
            if not room.isVisible():
                room.origin = self.digit_at()
                room.show()
                self.order.settle(room)
                if self.opened_by_user: self.pet.sounds.play("portal_open", gap=0.4)
            self.changed.emit()

        def got_thing(name, found):
            if not still_wanted(): return
            if found: new[name] = picture(found["url"]), QRectF(*found["box"])
            go_on()
        body.set_room(spec)
        body.draw_shell(ratio, got_shell)

    first = None # The id of what the user just moved, which gets its place before all others

    # --- Looking around: other windows, icons, the mouse ---

    def look(self):
        """A few times a second."""
        if self.room is None: return
        if self.quest_is_on() or QApplication.screens().count(self.room.screen_) == 0:
            self.close(quick=True)
            return
        if self.room.isVisible(): self.order.settle(self.room)
        self.look_at_windows()
        now = time.monotonic()
        if now - self.last_icons > self.ICON_SECONDS and not self.open_area.isEmpty() and not desktop_icons.mouse_pressed(): self.look_for_icons()

    def look_at_windows(self):
        self.open_area = open_part(self.place, desktop_icons.windows_above())

    def look_for_icons(self):
        self.last_icons = time.monotonic()
        boxes = []
        for icon in desktop_icons.find_icons():
            if not self.place.contains(icon.left + icon.width / 2, icon.top + icon.height / 2): continue
            (left, top), (right, bottom) = self.place.to_scaled(icon.left, icon.top), self.place.to_scaled(icon.left + icon.width, icon.top + icon.height)
            boxes.append((round(left - self.place.left), round(top - self.place.top), round(right - left), round(bottom - top)))
        boxes.sort()
        if boxes == self.icon_boxes: return
        first = self.icon_boxes is None
        self.icon_boxes, self.frames = boxes, frames_around([QRect(*box) for box in boxes])
        if first: return
        self.room.frames = self.frames # Right away, so no icon is ever covered
        self.room.compose()
        self.refresh()

    def shows_at(self, box):
        """Whether the desktop shows in this part of the lair's screen, so Digit can be deep in the room there."""
        return self.open_area is not None and not self.open_area.isEmpty() and QRegion(box.toAlignedRect().intersected(self.room.rect())).subtracted(self.open_area).isEmpty()

    def follow_mouse(self, seconds):
        """The view moves a little with the mouse, so the room looks as deep as it is."""
        room = self.room
        at = QCursor.pos() - room.pos()
        wanted = 0.0
        if self.pet.config.get("lair_follows_mouse", True) and room.shown >= 1 and self.open_area:
            if not self.open_area.contains(at): return # Nobody is looking
            wanted = (at.x() / room.width() - 0.5) * 2 * Space.SWAY
        gap = wanted - room.sway
        if abs(gap) < 0.6 and abs((room.pivot - room.space.size_at(self.depth)) * room.sway) < 1: return
        self.since_sway += seconds
        if self.since_sway < self.sway_pause: return
        began = time.perf_counter()
        room.sway += gap * min(1, 5 * self.since_sway)
        room.pivot = room.space.size_at(self.depth)
        room.compose()
        self.since_sway = 0
        self.sway_pause = max(0.05, min(0.25, 4 * (time.perf_counter() - began))) # Never more than a quarter of the time

    # --- Every step of Digit ---

    def step(self):
        """With every step of Digit, after it moved."""
        now = time.monotonic()
        seconds, self.last_step = min(0.1, now - self.last_step), now
        room = self.room
        if room is None and self.script is None and self.depth == 0: return
        if room is not None:
            if self.closing or room.shown < 1 and room.isVisible():
                room.shown = max(0.0, min(1.0, room.shown + seconds / self.OPEN_SECONDS * (-1.4 if self.closing else 1)))
                room.update()
                if self.closing and room.shown <= 0:
                    self.close(quick=True)
                    room = None
            elif room.isVisible(): self.follow_mouse(seconds)
        self.go_deeper(seconds)
        if self.script is not None: self.go_on()
        self.place_copies()

    def digits_box(self, depth=None):
        """Digit's body on the lair's screen."""
        pet, size = self.pet, self.room.space.size_at(self.depth if depth is None else depth)
        middle, feet = pet.x_pos + pet.wide / 2 - self.room.x(), pet.y_pos + pet.feet - self.room.y()
        return QRectF(middle - 0.3 * pet.feet * size, feet - pet.feet * size, 0.6 * pet.feet * size, pet.feet * size)

    def is_home(self):
        """Whether Digit stands on the lair's floor."""
        pet = self.pet
        return self.is_showing and not pet.is_dragged and not pet.wrap and pet.current_screen() is self.room.screen_

    def must_be_in_front(self):
        """What needs Digit in its normal size, because it uses windows of its own beside or around Digit."""
        pet = self.pet
        if not self.is_home() or pet.is_falling or pet.hover_timer.isActive() or pet.portal_gate or pet.hide_game.active: return True
        others = (pet.mischief, pet.battle, pet.weapons, pet.movies, pet.reading)
        if any(other.is_active for other in others) or any(pet.weapons.out.values()): return True
        return self.depth > 0.2 and bool(getattr(getattr(pet, "plant", None), "pot", None)) or not self.shows_at(self.digits_box())

    def go_deeper(self, seconds):
        """Brings Digit to the front when it has to be there. Otherwise it gets there with its own steps, see take_step()."""
        pet = self.pet
        if pet.teleport or pet.is_dragged and not pet.is_carried: return # Only a click
        if self.lift and self.script is None and not pet.is_sleeping: # Steps off its dock
            self.lift = 0.0
            self.set_depth(self.depth)
        if pet.walk_goal is None: self.path = []
        if self.leap or self.depth and self.must_be_in_front():
            start, since = self.leap or (self.depth, 0.0)
            since += seconds
            share = min(1.0, since / self.LEAP_SECONDS)
            self.leap = (start, since) if share < 1 else None
            self.path = []
            self.set_depth(start * (1 - share * share * (3 - 2 * share)))

    def leap_height(self):
        """How high Digit is above the floor while it jumps to the front on its jets, or None."""
        if not self.leap or self.pet.is_carried or self.pet.hover_timer.isActive(): return None
        start, since = self.leap
        return 0.35 * start * self.pet.feet * math.sin(math.pi * min(1.0, since / self.LEAP_SECONDS))

    # --- Walking. In its room Digit goes anywhere on the floor, not only along the front ---

    def spot(self):
        """Where Digit is on the floor: (side, deep), as in Space.find_way()."""
        space = self.room.space
        return space.side_of(self.pet.x_pos + self.pet.wide / 2 - self.room.x(), self.depth), self.depth * space.depth

    def widest(self, depth):
        """How far to the side Digit can stand there, before the walls or the edge of the screen."""
        space = self.room.space
        return min(space.half - 0.32 * self.pet.feet, (space.wide / 2 - self.pet.side_room(self.room.screen_)) / space.size_at(depth))

    def blocks(self):
        """The parts of the floor that Digit walks around, with some room for itself: [(left, front, right, back, margins)]."""
        space, found = self.room.space, []
        for thing in self.things():
            about = KINDS[thing["kind"]]
            if about.where != FLOOR or thing["kind"] == "rug" or thing["id"] not in self.places or self.carried and self.carried[0] == thing["id"]: continue
            x, depth = self.places[thing["id"]]
            side, deep, half, long = space.side_of(x * space.wide, depth), depth * space.depth, about.size[0] * space.unit / 2, about.size[2] * space.unit / 2
            found.append((side - half, deep - long, side + half, deep + long, 0.24 * self.pet.feet, 0.13 * self.pet.feet))
        return found

    def walk_to(self, x, depth=None):
        """Starts to walk to x on the lair's screen and that depth, or the one where Digit is. Returns False if it is there."""
        space, pet = self.room.space, self.pet
        if depth is None:
            pot = self.pot() if getattr(getattr(pet, "plant", None), "is_active", False) else None
            depth = self.places[self.find("pedestal")["id"]][1] if pot else self.depth
        depth = max(0.0, min(self.DEEPEST, depth))
        side = max(-self.widest(depth), min(self.widest(depth), space.side_of(x - self.room.x(), depth)))
        return self.walk_way(space.find_way(self.spot(), (side, depth * space.depth), self.blocks(), self.widest(1) if depth > 0.5 else self.widest(0)))

    def walk_way(self, way):
        pet, space = self.pet, self.room.space
        side, deep = self.spot()
        if math.hypot(way[-1][0] - side, way[-1][1] - deep) < 0.12 * pet.feet: return False
        pet.forget_way()
        self.path = way
        pet.walk_goal, pet.goal_screen = self.room.x() + space.x_of(way[-1][0], way[-1][1] / space.depth), self.room.screen_
        self.turn_to(way[0][0] - side, way[0][1] - deep, new=True)
        pet.is_walking = True
        return True

    def turn_to(self, aside, inward, new=False):
        """Faces the way it walks. new: also for a small way to the side, which otherwise doesn't turn it around."""
        pet = self.pet
        if aside * pet.direction < 0 and (new or abs(aside) > 0.12 * abs(inward)): pet.direction = -pet.direction
        self.heading = math.atan2(inward, max(0.0, aside * pet.direction))

    def take_step(self):
        """One step on the way through the room. Returns False if Digit isn't on one, so pet.walk() does it."""
        pet = self.pet
        if not self.path: return False
        if self.must_be_in_front(): return True # It jumps there now, and goes on after that
        space = self.room.space
        side, deep = self.spot()
        left = pet.walk_speed * pet.hurry() * pet.leg_work()
        while self.path:
            aside, inward = self.path[0][0] - side, self.path[0][1] - deep
            far = math.hypot(aside, inward)
            if far > left:
                side, deep = side + aside * left / far, deep + inward * left / far
                self.turn_to(aside, inward)
                break
            left -= far
            side, deep = self.path.pop(0)
        pet.x_pos = self.room.x() + space.x_of(side, deep / space.depth) - pet.wide / 2
        self.set_depth(deep / space.depth)
        if not self.path: pet.arrive()
        return True

    def stroll(self):
        """Goes somewhere in its room, just because. Returns False if there is no good place, or no need to stay here."""
        pet = self.pet
        if not self.is_home() or self.script is not None or not pet.is_steady() or self.room.shown < 1: return False
        space = self.room.space
        if self.must_be_in_front():
            # Behind a window it stays at the front. It goes where its room shows, and from there into it
            room = pet.side_room(self.room.screen_)
            free = [x for x in (random.uniform(room, space.wide - room) for _ in range(30)) if self.shows_at(self.box_at(x, 0))]
            return self.depth == 0 and bool(free) and pet.walk_to(self.room.x() + free[0])
        here, blocks = self.spot(), self.blocks()
        mouse = QCursor.pos().x() - self.room.x() if self.room.geometry().contains(QCursor.pos()) and time.time() - pet.last_activity_time < 60 else None
        for _ in range(60):
            depth = random.uniform(0.04, 0.8)
            side = random.uniform(-1, 1) * self.widest(depth)
            if mouse is not None and random.random() < 0.2: side = max(-self.widest(depth), min(self.widest(depth), space.side_of(mouse, depth)))
            goal, x = (side, depth * space.depth), space.x_of(side, depth)
            if math.hypot(goal[0] - here[0], goal[1] - here[1]) < 0.8 * pet.feet or space.is_blocked(goal, blocks) or not self.is_seen(x, depth): continue
            way = space.find_way(here, goal, blocks, self.widest(1))
            if not self.is_open_way(here, way) or not self.walk_way(way): continue
            pet.strolling = True
            pet.pace = pet.mind.pace(pet.energy)
            return True
        return False

    def is_seen(self, x, depth):
        """Whether Digit would show there: no window in front of it, and not mostly hidden by its own things."""
        box = self.box_at(x, depth)
        if not self.shows_at(box): return False
        for name in self.room.pictures:
            if self.room.depths[name] < depth:
                shared = self.room.box_of(name).intersected(box)
                if shared.isValid() and shared.width() * shared.height() > 0.5 * box.width() * box.height(): return False
        return True

    def is_open_way(self, start, way):
        """Whether no window covers the way there, where Digit would have to come to the front."""
        space = self.room.space
        for (a, b), (c, d) in zip([start] + way, way):
            for part in range(1, 9):
                side, depth = a + (c - a) * part / 8, (b + (d - b) * part / 8) / space.depth
                if not self.shows_at(self.box_at(space.x_of(side, depth), depth)): return False
        return True

    def land_in(self, screen):
        """Digit comes out of a portal at its new x position. In its room that can be anywhere on the floor."""
        self.path, self.depth = [], 0.0
        if self.is_showing and screen is self.room.screen_:
            space, x, blocks = self.room.space, self.pet.x_pos + self.pet.wide / 2 - self.room.x(), self.blocks()
            for depth in (random.uniform(0.05, 0.75) for _ in range(12)):
                if abs(space.side_of(x, depth)) < self.widest(depth) and not space.is_blocked((space.side_of(x, depth), depth * space.depth), blocks) and self.is_seen(x, depth):
                    self.depth = depth
                    break
        self.show_depth()

    def size(self):
        """How large Digit looks, compared to the front of the room."""
        return self.room.space.size_at(self.depth) if self.room is not None else 1.0

    def comes_forward(self, name):
        """Before Digit does something by itself that it only does at the front, it walks there. Returns True if it does."""
        if name not in ("mischief", "weapons") or self.depth < 0.05 or self.path or not self.is_tempting(): return False
        self.start_script(self.do_come_forward(name))
        return True

    def do_come_forward(self, name):
        yield from self.go(self.digits_box().center().x() / self.room.width(), 0.0)
        QTimer.singleShot(0, lambda: self.pet.is_busy() or self.pet.do_activity(name))

    def set_depth(self, depth):
        """How far back Digit is. Its window keeps its size: the page draws it smaller, and it stands higher."""
        self.depth = min(self.DEEPEST, max(0.0, depth))
        pet = self.pet
        screen = pet.current_screen()
        if self.room is not None and screen is self.room.screen_ and not (pet.is_dragged or pet.hover_timer.isActive() or pet.is_falling):
            before = pet.y_pos
            pet.y_pos = pet.standing_y(screen)
            pet.floor = screen, pet.y_pos + pet.feet # It isn't a fall, and nobody pulled the floor away
            if before != pet.y_pos: pet.move(round(pet.x_pos), pet.y_pos)
        self.show_depth()

    def show_depth(self):
        """Tells the page how large Digit is, which way it walks and how high it jumps."""
        # In the page a walk to the side turns it by 1.1, so it still shows its face a little. Straight back is a half turn
        size, lean, lift = self.size(), self.heading / (math.pi / 2) * (math.pi - 1.1 if self.heading > 0 else 1.1) if self.path else 0.0, self.leap_height() or 0.0
        shown = self.shown_depth
        if self.pet.body and (shown is None or abs(size - shown[0]) > 0.002 or abs(lean - shown[1]) > 0.03 or lift != shown[2] or (size == 1) != (shown[0] == 1)):
            self.shown_depth = size, lean, lift
            self.pet.body.stand_back(size, lean, lift)

    def floor_at(self, screen, floor):
        """The y position of Digit's feet, which is higher when it is far back. floor: at the front."""
        if self.room is None or self.depth == 0 and not self.lift or screen is not self.room.screen_: return floor
        return min(floor, round(self.room.y() + self.room.space.floor_y(self.depth) - self.lift * self.room.space.unit * self.room.space.size_at(self.depth)))

    def place_copies(self):
        """What Digit is behind comes in front of it, and what it carries stays over its head."""
        room, pet = self.room, self.pet
        needed = []
        if room is not None and room.isVisible() and room.shown >= 1 and self.is_home():
            size, box = room.space.size_at(self.depth), self.digits_box()
            width = 0.62 * pet.feet * size
            in_air = pet.hover_timer.isActive() or pet.is_falling
            room.set_shadow(None if in_air or pet.teleport else (round(box.center().x()), round(box.bottom()), round(width), self.depth))
            if self.depth > 0.02:
                reach = box.adjusted(-0.25 * box.width(), -0.1 * box.height(), 0.25 * box.width(), 4)
                needed = [name for name, depth in room.depths.items() if name in room.pictures and depth < self.depth - 0.01 and name != room.hidden and room.box_of(name).intersects(reach)]
                needed = [name for name in needed if self.shows_at(room.box_of(name))]
                needed.sort(key=lambda name: -room.depths[name])
        elif room is not None: room.set_shadow(None)
        while len(self.fronts) < len(needed): self.fronts.append(Copy())
        now = time.monotonic()
        raise_them = now - self.raised > 1
        for each, name in zip(self.fronts, needed):
            new = each.isHidden()
            each.put(room.pictures[name][0], room.box_of(name).translated(room.x(), room.y()))
            if new or raise_them: each.raise_()
        if needed and raise_them: self.raised = now
        for each in self.fronts[len(needed):]:
            if not each.isHidden(): each.hide()
        if self.carried:
            _, picture, height = self.carried
            if self.copy is None: self.copy = Copy()
            size = room.space.size_at(self.depth) if room is not None else 1.0
            size *= self.share_of_way()
            tall, wide = height * size, height * size * picture.width() / max(1, picture.height())
            middle, head = pet.x_pos + pet.wide / 2, pet.y_pos + pet.feet - 0.93 * pet.feet * size
            if size < 0.05: self.copy.hide()
            else: self.copy.put(picture, QRectF(middle - wide / 2, head - tall + 1.5 * math.sin(now * 5), wide, tall))
        elif self.copy is not None:
            self.copy.close()
            self.copy.deleteLater()
            self.copy = None

    def share_of_way(self):
        """How much of Digit has come out of the portal, so what it carries grows and shrinks with it."""
        trip = self.pet.teleport
        if not trip: return 1.0
        phase, seconds = self.pet.TELEPORT_PHASES[trip.phase]
        left = max(0.0, min(1.0, trip.left / seconds))
        return {"in": left, "gone": 0.0, "arrive": 0.0, "out": 1 - left}.get(phase, 1.0)

    # --- What Digit does in its room. A script yields once per step ---

    def go_on(self):
        try:
            if self.pet.is_carried or self.pet.is_sleeping or self.pet.chat_bubble.isVisible() and not self.asked or any(getattr(other, "is_active", False) for other in (self.pet.mischief, self.pet.battle, getattr(self.pet, "plant", None))): self.stop_script()
            elif not self.pet.movies.is_active: next(self.script) # Otherwise it goes on after that moment
        except StopIteration: self.stop_script()
        except Exception as e:
            print(f"Lair Error: {type(e).__name__}: {e}")
            self.stop_script()

    def start_script(self, script, asked=False):
        self.stop_script()
        self.asked = asked
        self.pet.forget_way()
        self.pet.is_walking = False
        self.script = script

    def stop_script(self):
        """Also after an interruption. What Digit carried is back at once."""
        if self.script is None: return
        script, self.script = self.script, None
        script.close()
        self.going_to_bed = False
        self.path = []
        self.lift = 0.0
        if self.pet.body: self.pet.body.set_seated(False)
        self.put_down()

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end: yield

    def until(self, test, longest):
        end = time.monotonic() + longest
        while not test() and time.monotonic() < end: yield

    def act(self, name, seconds=None):
        if self.pet.act_out(name): yield from self.wait(seconds or self.pet.body.animations[name])

    def go(self, x, depth, longest=25):
        """x: on the lair's screen, from 0 to 1."""
        yield from self.walk(x * self.room.space.wide, depth, longest)

    def walk(self, x, depth, longest):
        pet = self.pet
        end = time.monotonic() + longest
        for _ in range(4): # Closing the chat, for example, makes Digit forget where it was going
            yield from self.until(lambda: pet.is_steady() and not self.leap, 6)
            if time.monotonic() > end or not self.is_home() or not self.walk_to(self.room.x() + x, depth): break
            pet.pace = random.uniform(1.0, 1.35)
            yield from self.until(lambda: pet.walk_goal is None, end - time.monotonic())
        pet.forget_way()
        pet.is_walking = False

    def beside(self, thing, side=None):
        """Where Digit stands next to a thing: (x from 0 to 1, depth)."""
        x, other = self.places[thing["id"]]
        space, about = self.room.space, KINDS[thing["kind"]]
        if about.where != FLOOR: return x, 0.55
        depth = min(self.DEEPEST - 0.05, max(0.0, other - (about.size[2] / 2 + 0.12) * space.unit / space.depth))
        side = side or (1 if x < 0.5 else -1)
        return x + side * about.size[0] * 0.3 * space.unit * space.size_at(other) / space.wide, depth

    def pick_up(self, thing):
        room = self.room
        picture, box = room.pictures[thing["id"]]
        room.drop(thing["id"])
        # As large as it is next to Digit
        self.carried = thing["id"], picture, box.height() / room.space.size_at(room.depths[thing["id"]] if KINDS[thing["kind"]].where == FLOOR else 1)
        self.pet.sounds.play("throw", 0.5)
        self.refresh() # Its shadow goes too

    def put_down(self):
        if self.carried is None or self.landing: return
        self.pet.sounds.play("land", 0.5)
        if self.is_showing and self.carried[0]: # It stays over Digit's head until its new picture is there
            self.landing = True
            self.refresh()
        else: self.end_carrying()

    def end_carrying(self):
        self.carried, self.landing = None, False
        if self.room is not None: self.room.hidden = None

    def carry(self, thing, to):
        """Takes a thing somewhere else. to: as in KINDS."""
        yield from self.go(*self.beside(thing))
        others = [t for t in self.things() if t is not thing and t["id"] in self.places]
        place = self.free_place(thing["kind"], to, others)
        if place: thing["at"] = list(place)
        self.first = thing["id"]
        self.save()
        self.pick_up(thing)
        if place: self.places[thing["id"]] = place
        yield from self.wait(0.7)
        yield from self.go(*self.beside(thing))
        self.put_down()
        yield from self.wait(0.4)
        yield from self.until(lambda: not self.landing, 5)

    def free_place(self, kind, wish, others):
        space = self.room.space
        placed = [(t["kind"], self.places[t["id"]], space.box(t["kind"], self.places[t["id"]])) for t in others]
        return space.find_place(kind, wish, placed, [f.boundingRect() for f in self.frames])

    def do_arrange(self):
        """Digit doesn't like where something is, or thinks so for a moment."""
        choices = [t for t in self.things() if t["id"] in self.places and not KINDS[t["kind"]].heavy and t["kind"] not in ("rug", "pedestal") and KINDS[t["kind"]].where != CEILING]
        if not choices: return
        thing = random.choice(choices)
        before, lowest, highest = list(self.places[thing["id"]]), *((0.12, 0.45) if KINDS[thing["kind"]].where == WALL else (0.2, 0.95))
        for _ in range(12):
            to = random.uniform(0.08, 0.92), random.uniform(lowest, highest)
            if abs(to[0] - before[0]) > 0.15: break
        yield from self.carry(thing, to)
        yield from self.admire(thing)
        if random.random() < 0.25: # No, it was better before
            yield from self.act("no")
            yield from self.carry(thing, before)
            yield from self.act("shrug")

    def admire(self, thing):
        """Steps back and has a look at it."""
        if thing["id"] not in self.places: return
        x, depth = self.beside(thing)
        yield from self.go(x + random.choice((-0.1, 0.1)), max(0, depth - 0.18))
        if self.pet.body: self.pet.body.set_watching(1 if self.places[thing["id"]][0] * self.room.width() + self.room.x() > self.pet.x_pos + self.pet.wide / 2 else -1)
        yield from self.wait(random.uniform(1.5, 3))
        if self.pet.body: self.pet.body.set_watching(None)
        yield from self.act(random.choice(("nod", "proud", "cheer", "think")))

    def do_find(self):
        """Something new for the room. Digit goes out for it, if it has a portal."""
        kind = self.pick_new()
        if not kind: return
        thing = self.add(kind)
        thing["on"] = False # Not yet
        self.home["found"] = time.time()
        try: yield from self.bring(thing)
        finally: thing["on"] = True # Also if someone interrupted it

    def bring(self, thing):
        kind = thing["kind"]
        got = []
        self.portrait(thing, lambda picture, tall: got.append((picture, tall)))
        yield from self.until(lambda: got, 8)
        yield from self.go(random.uniform(0.35, 0.65), 0.0)
        yield from self.until(lambda: self.depth == 0, 3)
        if self.pet.start_teleport(self.place, self.pet.x_pos + self.pet.wide / 2):
            yield from self.until(lambda: self.pet.teleport, 5) # movies.py may keep the portal closed for a moment
            yield from self.until(lambda: self.pet.teleport is None or self.pet.TELEPORT_PHASES[self.pet.teleport.phase][0] == "out", 8)
            if got: self.carried = (thing["id"], *got[0])
            yield from self.until(lambda: self.pet.teleport is None, 5)
        elif got: self.carried = (thing["id"], *got[0])
        yield from self.act("proud")
        place = self.free_place(kind, thing["at"], [t for t in self.things() if t["id"] in self.places])
        thing["on"] = True
        if place: thing["at"] = list(place)
        self.first = thing["id"]
        self.save()
        self.pet.core.diary.note("lair", f"I found something for my lair: my {KINDS[kind].title}.")
        if place:
            self.places[thing["id"]] = place
            yield from self.go(*self.beside(thing))
        self.put_down()
        self.refresh()
        yield from self.until(lambda: thing["id"] in self.room.pictures, 6)
        yield from self.admire(thing)

    def pick_new(self):
        have = {t["kind"] for t in self.home["things"]}
        if len(self.things()) >= MOST_THINGS: return None
        new = [name for name, kind in KINDS.items() if name not in have and not kind.trophy and kind.robot in (None, self.is_robot)]
        return random.choice(new) if new else None

    def do_rest(self):
        """Sits down for a while."""
        thing = self.find("beanbag") or self.find("rug")
        if not thing or thing["id"] not in self.places: return
        x, depth = self.places[thing["id"]]
        yield from self.go(x, max(0, depth - (0.02 if thing["kind"] == "rug" else 0.09)))
        self.pet.body.set_seated(True)
        yield from self.wait(random.uniform(15, 45))
        self.pet.body.set_seated(False)
        yield from self.wait(0.8)

    def do_tinker(self):
        """Works at the bench, at the server, or plays at the arcade machine."""
        things = [t for t in self.things() if t["kind"] in ("bench", "server", "arcade") and t["id"] in self.places]
        if not things: return
        thing = random.choice(things)
        yield from self.go(*self.beside(thing, random.choice((-1, 1))))
        body = self.pet.body
        body.set_watching(1 if self.places[thing["id"]][0] * self.room.width() > self.pet.x_pos + self.pet.wide / 2 - self.room.x() else -1)
        body.type_along(1)
        yield from self.wait(random.uniform(5, 14))
        body.type_along(None)
        body.set_watching(None)
        yield from self.act(random.choice(("nod", "cheer", "shrug", "think")))

    def do_admire(self):
        things = [t for t in self.things() if t["id"] in self.places and t["kind"] not in ("rug", "pedestal")]
        if things: yield from self.admire(random.choices(things, [3 if KINDS[t["kind"]].trophy else 1 + t["liked"] for t in things])[0])

    def do_new_look(self):
        """Another style for the walls."""
        yield from self.go(0.5, 0.35)
        yield from self.act("think")
        self.home["style"] = random.choice([s for s in STYLES if s != self.home["style"] and (s != "cozy" or not self.is_robot or random.random() < 0.4)])
        self.home["styled"] = time.time()
        self.save()
        self.pet.sounds.play("powerup", 0.7)
        self.refresh()
        yield from self.wait(1.2)
        yield from self.act("cheer")

    def do_show(self, thing, picture=None):
        """Holds something up for the user."""
        pet = self.pet
        if self.is_showing and thing["id"] in self.places:
            yield from self.go(*self.beside(thing))
            self.pick_up(thing)
            place = self.places[thing["id"]]
            yield from self.wait(0.6)
            yield from self.go(min(0.8, max(0.2, place[0])), 0.03)
            yield from self.act("proud")
            yield from self.wait(4)
            yield from self.go(*self.beside(thing))
            self.put_down()
            return
        # The room is somewhere else, so it goes there and comes back
        if not pet.start_teleport(pet.place(), pet.x_pos + pet.wide / 2): return
        yield from self.until(lambda: pet.teleport, 5) # movies.py may keep the portal closed for a moment
        yield from self.until(lambda: pet.teleport is None or pet.TELEPORT_PHASES[pet.teleport.phase][0] == "out", 8)
        if pet.teleport is None: return
        self.carried = (thing["id"], *picture)
        yield from self.until(lambda: pet.teleport is None, 5)
        yield from self.act("proud")
        yield from self.wait(6)
        if pet.start_teleport(pet.place(), pet.x_pos + pet.wide / 2):
            yield from self.until(lambda: pet.teleport, 5)
            yield from self.until(lambda: pet.teleport is None or pet.TELEPORT_PHASES[pet.teleport.phase][0] in ("in", "gone"), 5)
            self.end_carrying()
            yield from self.until(lambda: pet.teleport is None, 6)

    def do_bed(self, asked=False):
        thing = self.find("dock") or self.find("bed")
        x, depth = self.places[thing["id"]]
        yield from self.go(x, max(0, depth - 0.2 if thing["kind"] == "bed" else depth))
        if not asked and time.time() - self.pet.last_activity_time < 5: return # Someone is back
        step = KINDS[thing["kind"]].step
        self.lift = step
        self.set_depth(self.depth)
        if abs(self.pet.x_pos + self.pet.wide / 2 - self.room.x() - x * self.room.width()) > 40: return
        self.script = None # Digit stays on its dock while it sleeps
        self.going_to_bed = False
        self.pet.enter_sleep()

    def go_to_bed(self, asked=False):
        """Before Digit falls asleep. Returns True while it is on its way to its dock, and falls asleep there."""
        if self.going_to_bed: return True
        thing = self.find("dock") or self.find("bed")
        if not (self.is_home() and thing and thing["on"] and thing["id"] in self.places) or self.pet.is_dragged or not self.pet.is_steady(): return False
        if not self.shows_at(self.room.space.box(thing["kind"], self.places[thing["id"]])): return False
        self.start_script(self.do_bed(asked), asked)
        self.going_to_bed = True
        return True

    # --- Free will ---

    def is_tempting(self):
        """Whether Digit could do something in its room now."""
        return self.is_home() and self.script is None and self.room.shown >= 1 and self.pet.is_steady() and self.shows_at(self.digits_box()) and bool(self.places)

    def start(self):
        """Something that Digit feels like doing at home. mind.py has decided that it does something."""
        if not self.is_tempting(): return False
        choices = {self.do_admire: 1.6, self.do_tinker: 1.6, self.do_rest: 1.2}
        if self.pet.config.get("lair_decorates", True):
            self.collect_trophies()
            hours = (time.time() - self.home["found"]) / 3600
            choices[self.do_arrange] = 1.0
            if hours > FIND_HOURS and self.pick_new(): choices[self.do_find] = 5
            if time.time() - self.home["styled"] > NEW_LOOK_DAYS * 86400 and self.pet.config.get("lair_style", AUTO) == AUTO: choices[self.do_new_look] = 0.5
        self.start_script(random.choices(list(choices), list(choices.values()))[0]())
        return True

    def box_at(self, x, depth):
        space, tall = self.room.space, self.pet.feet * self.room.space.size_at(depth)
        return QRectF(x - 0.3 * tall, space.floor_y(depth) - tall, 0.6 * tall, tall - 1)

    # --- The plant. plant.py draws it and takes care of it ---

    def plant_spot(self):
        """(x, y of the pot's bottom, screen) of the stand for the plant, or None."""
        found = self.pot()
        return found and (found[0] + self.room.x(), found[1] + self.room.y(), self.room.screen_)

    def pot(self):
        thing = self.find("pedestal") if self.is_showing else None
        if not thing or thing["id"] not in self.places or thing["id"] not in self.room.pictures: return None
        space, (x, depth) = self.room.space, self.places[thing["id"]]
        return x * space.wide + self.room.shift(space.size_at(depth)), space.floor_y(depth) - 0.425 * space.unit * space.size_at(depth), space.size_at(depth)

    def draw_plant(self, painter):
        plant, pot = getattr(self.pet, "plant", None), self.pot()
        if not plant or not pot: return
        painter.save()
        plant.draw_at_home(painter, pot[0], pot[1])
        painter.restore()

    def show_plant(self, *_):
        pot = self.pot()
        if pot: self.room.update(QRectF(pot[0] - 0.4 * self.pet.feet, pot[1] - 0.7 * self.pet.feet, 0.8 * self.pet.feet, 0.8 * self.pet.feet).toAlignedRect())

    # --- Pictures of one thing alone ---

    def portrait(self, thing, answer):
        """answer gets the picture of a thing and its height next to Digit, or isn't called."""
        body = self.pet.body
        if not self.can_draw(): return
        area = self.pet.current_screen().geometry()
        ratio = self.pet.current_screen().devicePixelRatio()
        space = Space(area.width(), area.height(), area.height(), self.pet.feet)
        about = KINDS[thing["kind"]]
        places = {thing["id"]: (0.5, 0.05 if about.where == FLOOR else 0.5)}
        self.job += 1
        self.again.stop()
        self.portrait_until = time.monotonic() + 4
        body.set_room(space.describe([thing], places, self.looks()))

        def got(found):
            body.set_room(None)
            self.portrait_until = 0
            self.refresh()
            if not found: return
            image = QImage()
            image.loadFromData(base64.b64decode(found["url"].split(",", 1)[1]))
            size = space.size_at(0.05) if about.where == FLOOR else space.smallest
            answer(image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied), found["box"][3] / size)
        body.draw_thing(thing["id"], ratio, got)

    # --- The chat ---

    def answer(self, text):
        """(reply, emotion) if the user talks about the room, or None."""
        text = commands._strip_politeness(text.replace("’", "'"), self.pet.config.get("pet_name", "Digit"))
        is_home = self.is_open
        says_room = bool(WHOLE_ROOM.search(text))
        if CLOSE.fullmatch(text):
            if self.room is None: return self.say("is closed") if says_room else None
            self.close(by_user=True)
            return self.say("close")
        if OPEN.fullmatch(text):
            if is_home and self.room.screen_ is self.pet.current_screen(): return self.say("is open")
            problem = self.open()
            return (problem, "neutral") if problem else self.say("open")
        if WHAT.fullmatch(text): return self.tell()
        look = LOOK.fullmatch(text)
        if look: return self.set_style(look["style"].lower())
        if STILL.fullmatch(text) or MOVING.fullmatch(text):
            moves = bool(MOVING.fullmatch(text))
            self.pet.config["lair_follows_mouse"] = moves
            self.pet.save_config()
            return ("Look around! The room moves with your mouse again." if moves else "Okay, my room holds still now. Say \"move your room with my mouse\" to get the depth back."), "happy"
        if REST.fullmatch(text):
            if not is_home: return None
            return ("Good idea. Good night!", "relaxed") if self.go_to_bed(asked=True) else ("I can't get to my dock right now.", "neutral")
        if REDECORATE.fullmatch(text): return self.begin(self.do_arrange, "arrange") if is_home or says_room else None
        if FIND_MORE.fullmatch(text) and (is_home or says_room):
            if not self.pick_new(): return "My lair is full. I'd need a bigger screen.", "happy"
            return self.begin(self.do_find, "find")
        for pattern, what in ((REMOVE, "remove"), (DISLIKE, "dislike"), (LIKE, "like"), (RESTORE, "restore"), (MOVE, "move"), (SHOW, "show"), (GO, "go")):
            match = pattern.fullmatch(text)
            if not match: continue
            words = next((value for key, value in match.groupdict().items() if key in ("thing", "a", "b", "c") and value), "")
            if WHOLE_ROOM.fullmatch(words) and what in ("like", "dislike"): return self.judge_room(what) if is_home else None
            words = re.sub(rf" (?:in|from) (?:your|the) {ROOM}$", "", words, flags=re.IGNORECASE)
            have = [t for t in self.home["things"] if t["kind"] in thing_called(words)] if self.pet.shown_character else []
            if what == "show" and (re.fullmatch("books", words, re.IGNORECASE) or not self.is_open and not re.search(r"\byour\b", text, re.IGNORECASE)): continue # reading.py shows its books
            have.sort(key=lambda t: (t["on"] == (what == "restore"), -t["since"]))
            if not have or not (is_home or says_room or what == "show"): continue
            return self.treat(what, have[0], match)
        return None

    def say(self, key, thing=None):
        return random.choice(REPLIES[key]).format(thing=KINDS[thing["kind"]].title if thing else ""), "happy"

    def begin(self, script, reply, *args, thing=None):
        if not self.is_open: return "My lair isn't open. Say \"open your lair\" first, then you can watch me.", "neutral"
        if not self.is_home() or self.room.shown < 1 or not self.pet.is_steady() or not self.places: return "Give me a second to get there. Ask me again when I'm in my lair.", "neutral"
        self.start_script(script(*args), asked=True)
        return self.say(reply, thing)

    def treat(self, what, thing, match):
        """What the user wants with one thing."""
        title = KINDS[thing["kind"]].title
        if what == "like":
            thing["liked"] = min(3, thing["liked"] + 1)
            self.save()
            return self.say("like", thing)
        if what in ("remove", "dislike"):
            if not thing["on"]: return f"My {title} is already in storage.", "neutral"
            thing["on"], thing["liked"] = False, min(0, thing["liked"]) - (what == "dislike")
            self.save()
            self.refresh()
            return self.say(what, thing)[0], "neutral"
        if what == "restore":
            if thing["on"] and thing["id"] in self.places: return f"My {title} is right here.", "happy"
            thing["on"] = True
            self.save()
            self.refresh()
            return self.say("restore", thing)
        if what == "go":
            if not self.is_showing or thing["id"] not in self.places: return None
            return self.begin(lambda: self.go(*self.beside(thing)), "go")
        if what == "show":
            if self.is_showing and thing["id"] in self.places and self.is_home():
                return self.begin(self.do_show, "show", thing, thing=thing)
            if not self.pet.has_effect("portal") or not self.pet.is_steady() or self.is_active: return "I can't get to my lair right now.", "neutral"
            self.portrait(thing, lambda picture, tall: self.script is None and self.start_script(self.do_show(thing, (picture, tall)), asked=True))
            return self.say("show", thing)
        if not self.is_showing or thing["id"] not in self.places: return f"My {title} isn't up right now.", "neutral"
        x, other = self.places[thing["id"]]
        side, on_wall = (match["side"] or "").lower(), KINDS[thing["kind"]].where == WALL
        if side == "left": x = max(0.05, x - 0.25)
        elif side == "right": x = min(0.95, x + 0.25)
        elif side in ("middle", "center", "centre"): x, other = 0.5, other if on_wall else 0.5
        elif side in ("back", "front"):
            if on_wall: return f"My {title} hangs on the back wall. It stays there, or gravity wins.", "neutral"
            other = 0.92 if side == "back" else 0.18
        else: x = (x + random.uniform(0.25, 0.75)) % 1
        thing["liked"] = max(thing["liked"], 1) # The user cares where it is, so it keeps its place
        return self.begin(self.carry, "move", thing, (x, other), thing=thing)

    def judge_room(self, what):
        if what == "like": return "Thanks! I did it all myself. No glue was harmed.", "happy"
        return "Everyone's a critic. Tell me what to move or remove, or say \"make your lair a space station\".", "neutral"

    def set_style(self, word):
        style = "station" if re.search("sta|spa", word) else "workshop" if re.search("work|gar", word) else "arcade" if re.search("arc|neon", word) else "cozy"
        self.home["style"], self.home["styled"] = style, time.time()
        self.pet.config["lair_style"] = AUTO
        self.save()
        self.pet.save_config()
        self.refresh()
        return f"New walls coming up! My lair is {STYLES[style]} now.", "happy"

    def tell(self):
        """What is in it, for the user."""
        if not self.pet.shown_character: return "My lair is made for my 3D body. You can turn that on in Settings, under Look.", "neutral"
        titles = [KINDS[t["kind"]].title for t in self.things()]
        best = [t["note"] for t in self.things() if t.get("note")]
        random.shuffle(titles)
        some = [f"my {title}" for title in titles[:4]] + ([f"{len(titles) - 4} more things"] if len(titles) > 4 else [])
        reply = f"My lair is {STYLES[self.looks()['style']]}. " + (f"I have {', '.join(some[:-1])} and {some[-1]}." if len(some) > 1 else f"I have {some[0]}." if some else "It is empty. I'm going for a modern look.")
        if best: reply += f" And a trophy that says \"{random.choice(best)}\"."
        return reply + ("" if self.is_open else " Say \"open your lair\" to see it."), "happy"

    def facts(self, text):
        """For the chat model, when the message is about the room."""
        if not self.pet.shown_character or not re.search(rf"\b(?:{ROOM[3:-1]}|home|live|decorat\w*|furniture|trophy|trophies)\b", text, re.IGNORECASE): return []
        titles = [KINDS[t["kind"]].title for t in self.things()][:9]
        return [f"You have your own room, your lair, which you decorate yourself. It is {STYLES[self.looks()['style']]} with your {', '.join(titles)}. "
                + ("It shows on the user's desktop right now." if self.is_open else "The user can see it when they say \"open your lair\".")]

    def fill_menu(self, menu):
        if not self.pet.shown_character: return
        name = self.pet.config.get("pet_name", "Digit")
        if self.is_open: menu.addAction("🏠 Back to my normal desktop").triggered.connect(lambda: self.close(by_user=True))
        else: menu.addAction(f"🏠 Turn the desktop into {name}'s lair").triggered.connect(lambda: self.open_from_menu())

    def open_from_menu(self):
        problem = self.open()
        if problem: self.pet.say(problem)

    def apply(self):
        """Settings changed, or the colors."""
        if self.is_open and self.room.space.unit != Space(self.room.space.wide, self.room.space.tall, self.room.space.floor, self.pet.feet).unit: # Digit has another size
            self.close(quick=True)
            self.restore()
        else: self.refresh()

    def shut_down(self):
        self.close(quick=True)
        if self.copy: self.copy.close()


class LairSettings(QWidget):
    """Settings > Lair."""

    def __init__(self, config, pet):
        super().__init__()
        self.lair = pet.lair if pet else None
        layout = QFormLayout(self)
        name = config.get("pet_name", "Digit")
        self.is_open = QCheckBox(f"Turn my desktop into {name}'s lair")
        self.was_open = bool(self.lair and self.lair.is_open)
        self.is_open.setChecked(self.was_open)
        layout.addRow(self.is_open)
        hint = QLabel("It is drawn behind your windows. Your wallpaper, icons and files stay as they are, and your icons still work.")
        hint.setWordWrap(True)
        layout.addRow(hint)
        self.style_ = QComboBox()
        self.style_.addItem(f"{name} decides", AUTO)
        for key, title in STYLES.items(): self.style_.addItem(re.sub(r"^an? ", "", title).capitalize(), key)
        self.style_.setCurrentIndex(max(0, self.style_.findData(config.get("lair_style", AUTO))))
        layout.addRow("Look:", self.style_)
        self.decorates = QCheckBox("May move things and find new ones by itself")
        self.decorates.setChecked(config.get("lair_decorates", True))
        layout.addRow(self.decorates)
        self.follows = QCheckBox("The room moves a little with my mouse, so it looks deep")
        self.follows.setChecked(config.get("lair_follows_mouse", True))
        layout.addRow(self.follows)
        self.things = QListWidget()
        if self.lair and pet.shown_character:
            for thing in self.lair.home["things"]:
                item = QListWidgetItem(KINDS[thing["kind"]].title.capitalize() + (f" ({thing['note']})" if thing.get("note") else ""))
                item.setData(Qt.ItemDataRole.UserRole, thing["id"])
                item.setCheckState(Qt.CheckState.Checked if thing["on"] else Qt.CheckState.Unchecked)
                self.things.addItem(item)
        layout.addRow("Things in it:", self.things)

    def save(self, config):
        config["lair_style"] = self.style_.currentData()
        config["lair_decorates"] = self.decorates.isChecked()
        config["lair_follows_mouse"] = self.follows.isChecked()
        config["lair_open"] = self.is_open.isChecked()
        if not self.lair: return
        for row in range(self.things.count()):
            item = self.things.item(row)
            thing = next((t for t in self.lair.home["things"] if t["id"] == item.data(Qt.ItemDataRole.UserRole)), None)
            if thing: thing["on"] = item.checkState() == Qt.CheckState.Checked
        self.lair.save()
        if self.is_open.isChecked() != self.was_open:
            if self.was_open: self.lair.close(by_user=True)
            else: QTimer.singleShot(300, self.lair.open_from_menu)
