"""Hide-and-seek on the real screens. games.py understands the words, and this plays it.

Digit hides: a character with "cloak" in its effects.json turns into a faint outline, anywhere on
the screens. Others peek out from the side of a screen. Either way Digit keeps perfectly still, so
that nothing gives it away, until someone clicks it.

Digit seeks: the user hides the mouse pointer.
"""
import random
import re
import time

from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

import screens

VANISH_SECONDS = 1.4
COUNT_SECONDS = 11 # How long Digit counts to ten
AWAY_SECONDS = 4 # Digit is nowhere to be seen
HINT_AFTER = (60, 120) # Seconds
HIDE_SECONDS = 180 # Then nobody finds Digit, and it comes out
SEEK_SECONDS = 150
PEEK = 0.55 # How much of the body shows beside the edge of a screen


class HideAndSeek:
    def __init__(self, pet, speak):
        self.pet, self.speak = pet, speak
        self.phase = None
        self.kind = "" # "hide" or "seek" while playing
        self.since = 0
        self.place = None # The screen Digit hides on
        self.hidden_at = (0, 0)
        self.hints = self.asked_hints = self.wrong_places = self.chases = 0
        self.jump = None
        self.goal = None

    @property
    def active(self):
        return self.phase is not None

    @property
    def holds(self):
        """Whether Digit has to stay exactly where it is."""
        return self.phase in ("vanish", "away", "hidden", "out")

    def enter(self, phase):
        self.phase, self.since = phase, time.monotonic()

    def start(self, kind):
        self.stop()
        if getattr(self.pet, "mischief", None): self.pet.mischief.end_now() # One game at a time
        self.kind = kind
        self.began = time.monotonic()
        self.hints = self.asked_hints = self.chases = 0
        self.wrong_places = random.randint(1, 2)
        self.enter("ready")

    def stop(self):
        """Ends the game right here, without a winner."""
        if not self.active: return
        held, self.phase, self.kind, self.place = self.holds, None, "", None
        pet = self.pet
        if held:
            pet.floor = None # It didn't fall there
            if pet.body: pet.body.set_cloak(None)
        elif pet.current_sprite_name == "sleeping" and not pet.is_sleeping:
            pet.set_sprite("idle") # It was counting

    def finish(self, text, emotion, open_chat=False):
        kind = self.kind
        won = "You win" in text or "You found me" in text
        found = re.search(r"You found me in \d+ seconds?", text)
        self.pet.core.diary.note_game("hide", "won" if won else "lost", found[0] + " when I was hiding." if found else "")
        self.stop()
        pet = self.pet
        pet.set_sprite(pet.resting_face())
        pet.change_happiness(5)
        pet.chat_bubble.add_remark(text)
        pet.say(text, emotion)
        if won: pet.weapons.celebrate()
        pet.chat_bubble.games.offer = kind # What "yes" starts now
        if open_chat: pet.open_chat_soon()

    # --- Every animation step ---

    def step(self):
        """Returns True while this decides where Digit is."""
        if not self.active: return False
        getattr(self, "_" + self.phase)(time.monotonic() - self.since)
        return self.holds

    def _ready(self, seconds):
        """Lets Digit finish talking, close the chat and come down."""
        pet = self.pet
        if seconds > 2.5 and pet.chat_bubble.isVisible(): pet.chat_bubble.hide()
        if pet.hover_timer.isActive(): pet.stop_hovering()
        if pet.walk_goal is not None: pet.forget_way()
        pet.is_walking = False
        if seconds > 15:
            self.stop()
        elif pet.is_steady() and not pet.is_dragged and not pet.chat_bubble.isVisible() and not pet.wrap and (not pet.talk_timer.isActive() or seconds > 8):
            if self.kind == "seek":
                self.enter("count")
                self.speak("Ten. Nine. Eight. Seven. Six. Five. Four. Three. Two. One.")
                return
            self.enter("vanish")
            if pet.body: pet.body.set_cloak("gone")
            pet.sounds.play("cloak")

    # Digit hides

    def _vanish(self, seconds):
        if seconds > VANISH_SECONDS or not self.pet.has_effect("cloak"):
            self.enter("away")
            self.choose_spot()
            if not self.pet.has_effect("cloak"): self.put(outside=True)

    def _away(self, seconds):
        if self.pet.has_effect("cloak"): self.put()
        if seconds > AWAY_SECONDS:
            self.enter("hidden")
            self.put()
            if self.pet.body: self.pet.body.set_cloak("outline")
            self.pet.raise_()
            self.speak("Ready!")

    def _hidden(self, seconds):
        self.put()
        if seconds > HIDE_SECONDS:
            self.come_out("Three minutes! I win. I was right here the whole time. Again?", "happy")
        elif self.hints < len(HINT_AFTER) and seconds > HINT_AFTER[self.hints]:
            self.hints += 1
            self.speak(self.hint())

    def choose_spot(self):
        """A place on any screen, not right beside the mouse."""
        pet, mouse = self.pet, QCursor.pos()
        places = pet.places()
        if not pet.has_effect("cloak"):
            # Out of the side of a screen where no other screen follows
            sides = [(p, side) for p in places for side in (screens.LEFT, screens.RIGHT) if not any(step.side == side for step in screens.steps_from(p, places))]
            self.place, side = random.choice(sides)
            area, half = self.place.screen.geometry(), pet.wide / 2 - pet.side_space
            inside = PEEK * 2 * half # Pixels that show
            x = area.left() + inside - half if side == screens.LEFT else area.right() + 1 - inside + half
            self.hidden_at = x, pet.standing_y(self.place.screen)
            self.outside = area.left() - 2 * pet.wide if side == screens.LEFT else area.right() + 2 * pet.wide
            return
        for _ in range(30):
            self.place = random.choice(places)
            area = self.place.screen.geometry()
            floor = pet.standing_y(self.place.screen)
            x = random.uniform(area.left() + pet.wide / 2, area.right() - pet.wide / 2)
            y = floor if random.random() < 0.35 else random.uniform(min(floor, area.top()), floor)
            self.hidden_at = x, round(y)
            if max(abs(x - mouse.x()), abs(y + pet.feet / 2 - mouse.y())) > max(200, 1.5 * pet.feet): break

    def put(self, outside=False):
        """Keeps Digit in its hiding place, also if its size or the taskbar changes."""
        pet, (x, y) = self.pet, self.hidden_at
        ground = pet.standing_y(self.place.screen)
        pet.is_walking = pet.is_falling = False
        pet.fall_height = 0
        pet.floor = (self.place.screen, ground + pet.feet)
        pet.x_pos = (self.outside if outside else x) - pet.wide / 2
        pet.y_pos = min(y, ground)

    def hint(self):
        """Which screen, then which way."""
        mouse = QCursor.pos()
        pet, screen = self.pet, QApplication.screenAt(mouse)
        self.asked_hints += 1
        if len(QApplication.screens()) > 1 and screen is not self.place.screen: return "Wrong screen! I'm on another one."
        dx, dy = pet.x_pos + pet.wide / 2 - mouse.x(), pet.y_pos + pet.feet / 2 - mouse.y()
        far = max(abs(dx), abs(dy)) / max(100, pet.feet)
        if len(QApplication.screens()) > 1 and self.asked_hints == 1 and far > 1: return "You're on the right screen. That's all you get."
        if far <= 1: return "Hot! Very hot! Don't touch anything!"
        if abs(dx) >= abs(dy): way = "right" if dx > 0 else "left"
        else: way = "down" if dy > 0 else "up"
        return f"{'Warm' if far < 4 else 'Cold'}. Try more to the {way}." if way in ("left", "right") else f"{'Warm' if far < 4 else 'Cold'}. Try further {way}."

    def clicked(self):
        """Someone pressed the mouse on Digit. Returns True if that found it."""
        if self.phase != "hidden": return self.holds
        seconds = max(1, round(time.monotonic() - self.since))
        comment = ("Do you have robot eyes?" if seconds < 10 else "Not bad for a human." if seconds < 45 else "I almost took a nap in here.")
        self.come_out(f"You found me in {seconds} second{'' if seconds == 1 else 's'}! {comment} Again?", "surprised", open_chat=True)
        return True

    def give_up(self):
        if self.phase == "hidden": self.come_out("*cheers* I win! I was right here. Again?", "happy")
        else: self.stop()

    def come_out(self, text, emotion, open_chat=False):
        pet = self.pet
        if pet.has_effect("cloak"): pet.sounds.play("uncloak")
        if pet.body: pet.body.set_cloak(None)
        if not pet.has_effect("cloak"):
            # Hops onto the screen
            area, room = self.place.screen.geometry(), pet.side_room(self.place.screen) + 0.4 * pet.feet
            x = self.hidden_at[0]
            self.jump = x, max(area.left() + room, min(area.right() - room, x)), text, emotion, open_chat
            self.enter("out")
        else:
            self.finish(text, emotion, open_chat)

    def _out(self, seconds):
        start, end, *news = self.jump
        share = min(1, seconds / 0.5)
        pet, ground = self.pet, self.pet.standing_y(self.place.screen)
        pet.x_pos = start + (end - start) * share - pet.wide / 2
        pet.y_pos = round(ground - 4 * share * (1 - share) * 0.35 * pet.feet)
        if share == 1: self.finish(*news)

    # Digit seeks

    def _count(self, seconds):
        pet = self.pet
        if self.interrupted(): return
        pet.is_walking = False
        if pet.current_sprite_name != "sleeping": pet.set_sprite("sleeping") # Closes its eyes
        if seconds > COUNT_SECONDS:
            pet.set_sprite("idle")
            self.speak("Ready or not, here I come!")
            self.look_somewhere()

    def interrupted(self):
        if self.pet.is_dragged or self.pet.chat_bubble.isVisible() or self.pet.is_sleeping:
            self.stop()
            return True
        if time.monotonic() - self.began > SEEK_SECONDS:
            self.finish("I give up. You hide like a ninja. You win! Again?", "surprised")
            return True
        return False

    def look_somewhere(self):
        """Looks in a wrong place first, or goes to the mouse."""
        pet, mouse = self.pet, QCursor.pos()
        if self.wrong_places > 0:
            self.wrong_places -= 1
            place = random.choice(pet.places())
            area, room = place.screen.geometry(), pet.side_room(place.screen)
            for _ in range(20):
                x = random.uniform(area.left() + room, area.right() - room)
                if QApplication.screenAt(mouse) is not place.screen or abs(x - mouse.x()) > area.width() / 4: break
            self.go(place, x)
            self.enter("search")
        else:
            self.approach()

    def go(self, place, x):
        """Flies, or walks quickly. Returns False if Digit can't, or is there already."""
        pet = self.pet
        if place.screen is not pet.current_screen(): went = pet.travel(place, x)
        elif abs(x - pet.x_pos - pet.wide / 2) > 2 * pet.wide and pet.can_fly(): went = pet.fly_to([], pet.place(), x)
        else: went = pet.walk_to(x)
        pet.pace = 1.7
        return went

    def arrived(self, seconds):
        pet = self.pet
        return seconds > 30 or pet.walk_goal is None and not pet.route and pet.is_steady()

    def _search(self, seconds):
        if self.interrupted() or not self.arrived(seconds): return
        if self.pet.talk_timer.isActive() and seconds < 30: return
        self.pet.forget_way()
        self.pet.say(random.choice(["Not here.", "Nope, only dust.", "Hmm. Empty.", "Not behind this icon either."]), "neutral")
        self.look_somewhere()

    def approach(self):
        pet, mouse = self.pet, QCursor.pos()
        screen = QApplication.screenAt(mouse) or pet.current_screen()
        place = next(p for p in pet.places() if p.screen is screen)
        area, room = screen.geometry(), pet.side_room(screen)
        self.goal = screen, max(area.left() + room, min(area.right() - room, mouse.x()))
        went = self.go(place, self.goal[1])
        if not went and screen is not pet.current_screen():
            self.finish("I can see you, but I can't get over there. You win! Again?", "sad")
        else:
            self.enter("approach")

    def _approach(self, seconds):
        if self.interrupted() or not self.arrived(seconds): return
        pet, mouse = self.pet, QCursor.pos()
        screen, x = self.goal
        area, room = screen.geometry(), pet.side_room(screen)
        moved = QApplication.screenAt(mouse) is not screen or abs(max(area.left() + room, min(area.right() - room, mouse.x())) - x) > max(150, 1.5 * pet.feet)
        if not moved:
            self.finish(f"*cheers* Found you{', even though you kept moving' if self.chases else ''}! Again?", "happy")
            return
        self.chases += 1
        if self.chases > 3:
            self.finish("You keep moving! That's cheating, but I respect it. You win. Again?", "surprised")
            return
        pet.say(random.choice(["Hey, you moved!", "Stop wiggling!", "I saw that!"]), "surprised")
        self.approach()
