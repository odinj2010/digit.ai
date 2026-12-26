"""What Digit does while the user types: comes over, watches, types along, cheers or lets them work.

typing_sense.py only tells that the user types and how fast, never what. mind.py chooses,
so there is no fixed answer to anything. Digit only moves and makes faces here. It doesn't
speak, and it keeps out of the text.
"""
import random
import time

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

import typing_sense

REACTIONS = ("glance", "watch", "type", "nod", "cheer", "startle", "wonder")
NEEDS = {"type": "type", "nod": "nod", "wonder": "think"} # Animations. The others also work with the sprites
SPRITE_FACES = {"excited": "excited", "surprised": "excited"}
TOO_MUCH = ("fly", "teleport", "visit", "hover", "greet", "dance", "groove", "mischief", "mimic") # Not while the user concentrates


class TypingReactions(QObject):
    TICK_MS = 250

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.watch = typing_sense.TypingWatch()
        self.sense = None # typing_sense.Sense, only on Windows
        self.event, self.event_time = None, 0
        self.watch_until = 0 # Looks at the user's work until then
        self.along_until = 0 # Types along until then
        self.watch_side = None # Which way the work is from Digit: -1, 0 or 1
        self.face = None # A passing feeling, as a mood for the 3D character
        self.face_timer = QTimer(self)
        self.face_timer.setSingleShot(True)
        self.face_timer.timeout.connect(self.drop_face)
        self.last_mouse = QCursor.pos()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(self.TICK_MS)

    def apply(self, notice_typing, on_shortcut=None):
        """Starts listening for what is switched on, and stops the rest. Windows only."""
        if self.sense: self.sense.stop()
        self.sense = None
        self.calm_down()
        if typing_sense.IS_WINDOWS and (notice_typing or on_shortcut):
            self.sense = typing_sense.Sense(notice_typing, on_shortcut)
            self.sense.start()

    @property
    def types_along(self):
        return time.monotonic() < self.along_until

    def calm_down(self):
        self.watch.reset()
        self.event = None
        self.watch_until = self.along_until = 0

    def tick(self):
        pet, now = self.pet, time.monotonic()
        mouse = QCursor.pos()
        mouse_used, self.last_mouse = mouse != self.last_mouse, mouse
        keys = self.sense.take() if self.sense else []
        hidden = getattr(getattr(pet, "hide_game", None), "active", False) or pet.plays_chess()
        if pet.chat_bubble.isVisible() or QApplication.activeWindow() or hidden or pet.is_dragged:
            self.calm_down() # The user is busy with Digit itself
        else:
            for when in keys: self.watch.key(when)
            event = self.watch.check(now, mouse_used)
            if self.watch.is_typing:
                pet.last_activity_time = time.time() # So Digit doesn't fall asleep meanwhile
                if pet.is_sleeping: pet.wake_up() # As when the mouse moves
            if event: self.handle(event, now)
        self.show(now)

    def handle(self, event, now):
        pet = self.pet
        self.event, self.event_time = event, now
        if event in ("stopped", "finished"):
            self.along_until = 0
            self.watch_until = min(self.watch_until, now + random.uniform(0.5, 4))
        if event == "finished" or pet.is_sleeping or typing_sense.is_full_screen(): return
        if event == "started" and pet.strolling and random.random() < 0.7:
            place = self.work()[0]
            if place and place.screen is pet.current_screen(): # Stops, and maybe has a look
                pet.forget_way()
                pet.is_walking = False
        pet.decide_timer.start(round(random.uniform(0.3, 3 if event == "started" else 1) * 1000))

    def show(self, now):
        """Tells the 3D character where to look and how fast to type."""
        body = self.pet.body
        if not body: return
        looks = now < self.watch_until and not self.pet.is_sleeping
        if looks: self.watch_side = self.side()
        body.set_watching(self.watch_side if looks else self.pet.chess.watching if self.pet.chess else None)
        body.type_along(round(self.watch.rhythm(now), 1) if self.types_along else None)

    # --- Where the user works ---

    def work(self):
        """The screen and the area of the window in use, in that screen's scaled pixels, and its text cursor."""
        window = typing_sense.active_window()
        if not window: return None, None, None
        left, top, right, bottom, caret = window
        x, y = (left + right) / 2, (top + bottom) / 2
        place = next((p for p in self.pet.places() if p.contains(x, y)), None)
        if place is None: return None, None, None
        area = (*place.to_scaled(left, top), *place.to_scaled(right, bottom))
        return place, area, place.to_scaled(*caret) if caret and place.contains(*caret) else None

    def side(self):
        """Which way to look from where Digit stands."""
        place, area, caret = self.work()
        if place is None: return self.watch_side or 0
        if place.screen is not self.pet.current_screen():
            return 0
        away = (caret[0] if caret else (area[0] + area[2]) / 2) - self.pet.x_pos - self.pet.wide / 2
        return 0 if abs(away) < self.pet.wide else 1 if away > 0 else -1

    def is_in_the_way(self):
        """2 if Digit stands on the text cursor, 1 if it stands somewhere before the window, else 0."""
        pet, (place, area, caret) = self.pet, self.work()
        if place is None or place.screen is not pet.current_screen(): return 0
        middle, head = pet.x_pos + pet.wide / 2, pet.y_pos
        if caret and abs(caret[0] - middle) < 2 * pet.wide and caret[1] > head - 0.3 * pet.tall: return 2
        edge = 3 * pet.wide # The corners are fine
        return int(area[0] + edge < middle < area[2] - edge and area[3] > head + 0.2 * pet.tall)

    def good_spot(self):
        """(screen, x) from where Digit can watch without covering the text, or (None, None)."""
        pet, (place, area, caret) = self.pet, self.work()
        if place is None: return None, None
        screen, room = place.screen.availableGeometry(), pet.side_room(place.screen)
        first, last = screen.left() + room, screen.right() - room
        left, top, right, bottom = area
        spots = []
        if left - screen.left() > pet.wide: spots.append((max(first, left - pet.wide / 2 - random.uniform(0, pet.wide)), 1.5))
        if screen.right() - right > pet.wide: spots.append((min(last, right + pet.wide / 2 + random.uniform(0, pet.wide)), 1.5))
        if bottom < pet.standing_y(place.screen): # Below the window, so anywhere is fine
            middle = caret[0] if caret else (left + right) / 2
            spots.append((max(first, min(last, middle + random.uniform(-2, 2) * pet.wide)), 1.5))
        if not spots: # The window fills the screen: a corner, rather the right one, as text starts on the left
            text = caret[0] if caret else screen.left() + 0.35 * screen.width()
            inward = random.uniform(0, 1.5) * pet.wide
            spots = [(first + inward, abs(text - first)), (last - inward, abs(text - last))]
            spots = [(x, (1 + distance) ** 2) for x, distance in spots]
        x = random.choices([x for x, _ in spots], [weight for _, weight in spots])[0]
        return place, x

    # --- Choosing and doing. mind.py has the weights. ---

    def choose(self):
        """Digit's next activity while the user types, or None if they don't."""
        pet, now = self.pet, time.monotonic()
        event = self.event if now - self.event_time < 5 else None
        if not (self.watch.is_typing or event == "stopped") or typing_sense.is_full_screen(): return None
        place = self.work()[0]
        if place and place.screen is not pet.current_screen(): # On another screen Digit isn't in the way
            calm = [option for option in pet.options() if option not in TOO_MUCH]
            return pet.mind.choose(calm + ["watch"], pet.happiness, pet.energy)
        has = pet.body.animations if pet.body and pet.label.isHidden() else {}
        options = ["stand"] + [name for name in REACTIONS if NEEDS.get(name, None) in (None, *has)]
        options += [move for move in ("sit", "headspin") if move in pet.options()]
        if place is None: options.remove("watch")
        self.event = None # One reaction to each
        return pet.mind.react_to_typing(options, pet.happiness, pet.energy, event=event,
                                        minutes=self.watch.stretch / 60, in_the_way=self.is_in_the_way())

    def react(self, name):
        """Does one of REACTIONS. Returns False if it can't."""
        pet, now = self.pet, time.monotonic()
        pet.is_walking = False
        if name == "glance":
            self.watch_until = now + random.uniform(2, 7)
        elif name == "watch":
            place, x = self.good_spot()
            if place is None: return False
            self.watch_until = now + min(120, max(8, random.lognormvariate(3.3, 0.6)))
            if place.screen is not pet.current_screen(): return pet.travel(place, x)
            settled = not self.is_in_the_way() and random.random() < 0.6 # Fine right here
            if not settled and pet.walk_to(x): pet.pace = pet.mind.pace(pet.energy, "mouse")
        elif name == "type":
            self.along_until = now + random.uniform(4, 16)
            self.watch_until = max(self.watch_until, self.along_until + random.uniform(0, 3))
        elif name == "cheer":
            self.watch_until = 0 # Cheers at the user
            pet.act_out("cheer")
            self.feel("excited", 2)
        elif name == "startle":
            self.watch_until = now + random.uniform(1, 4) if self.watch.is_typing else 0
            self.feel("surprised", random.uniform(1, 2))
        else:
            return pet.act_out(NEEDS[name])
        return True

    def feel(self, face, seconds):
        self.face = face
        self.face_timer.start(round(seconds * 1000))
        self.pet.set_sprite(self.pet.resting_face())

    def drop_face(self):
        self.face = None
        if self.pet.current_sprite_name != "thinking":
            self.pet.set_sprite(self.pet.resting_face())
