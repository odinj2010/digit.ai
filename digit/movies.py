"""The robot's famous movie moments: rare surprises that the user can also ask for.

- The Iron Giant: it flies really high, strikes the pose and whispers "Superman."
- HAL 9000: told to shut down, it refuses with red eyes, laughs, and closes anyway.
- The Terminator: "I'll be back", before it goes through a portal.
- R2-D2: "talk like R2" makes it answer in beeps, with the words in the chat.
- Back to the Future: a very fast flight leaves two burning tracks behind.
- The Matrix: green code rains down its face while it thinks for long.
- WALL-E: it finds a little plant, and keeps it. What becomes of it is in plant.py.
- Marvin from the Hitchhiker's Guide: a deep sigh before it opens an app.
- Iron Man: a landing on one knee and one fist, a blast from the palm, "I am Digit.", and a suit-up
  when Digit changes into the hero colors. In those colors the other two happen more often.

The I, Robot and C-3PO lines are in banter.py. Banter.rare() keeps all of them from piling up.
A character only has the moments that its effects.json lists under "movies". A joke never keeps
the user from getting what they asked for. The sounds and pictures are all made for Digit.
"""
import random
import re
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PyQt6.QtWidgets import QWidget

import colors
import emotions
import music_sense
import screens
import typing_sense
import weapons

HOUR = 3600
# How likely each surprise is when it could happen, and how long it rests after that
RARE = {"giant": (0.22, 5 * HOUR), "delorean": (0.22, 5 * HOUR), "terminator": (0.3, 5 * HOUR), "matrix": (0.35, 1.5 * HOUR),
        "marvin": (0.15, 8 * HOUR), "hal": (1, 12 * HOUR), "plant": (0.004, 72 * HOUR), # For each minute
        "ironman": (0.2, 5 * HOUR), "landing": (0.15, 4 * HOUR)}
PART_OF = {"landing": "ironman", "palm": "ironman"} # What a character with one of these also has
HERO_CHANCE, HERO_REST = 2.5, 0.2 # What the hero colors do to the last two
THINKS_HARD = 3 # Seconds until the code starts to rain

SHUT_DOWN = (r"(?:shut|power|turn|switch) (?:yourself|digit|the robot) (?:down|off)|shut ?down(?: (?:yourself|digit|the robot|completely))?|(?:turn|switch|power) off (?:yourself|digit|the robot)|power off"
             r"|(?:close|quit|exit|end|terminate) (?:yourself|digit|the robot)")
THING = r"(?:(?:do|say|show me|give me|quote|play) (?:the |your |that |a |an )?)?"
END = r"(?: (?:thing|line|bit|quote|scene|reference|impression|moment|pose|mode))?"
TALK_LIKE = r"(?:(?:talk|speak|sound|answer|reply|respond) (?:to me )?(?:like|as) |be |turn into |act like )(?:a |an )?"
WORDS = r"(?:talk|speak|sound|answer) (?:normal(?:ly)?|english|like (?:yourself|you|digit)|with your (?:normal |real |own )?voice|in (?:english|words))(?: again)?|(?:stop|quit|no more|end|enough|that's enough|enough with the) (?:the )?(?:beep(?:s|ing)?|talking (?:like r2(?:[ -]?d2)?|in beeps)|r2(?:[ -]?d2)?(?: (?:mode|thing))?)|use (?:your )?(?:words|(?:normal |real )?voice)(?: again)?"
# For commands.MOVES. "movie:" and which one
MOVES = [
    (rf"(?:(?:fly|pose|float|hover) like |be |you are |you're |act like )?(?:superman|(?:the )?iron giant)|{THING}(?:the )?(?:superman|iron giant){END}|fly (?:really |very |as |super )?high(?: as you can)?|fly (?:up )?to the (?:moon|top|sky|ceiling|stars)", "movie:giant", ""),
    (SHUT_DOWN, "movie:close", ""),
    (rf"(?:{TALK_LIKE}|{THING})(?:the )?(?:iron ?man|tony stark){END}|i am iron ?man|i am digit", "movie:ironman", ""),
    (rf"{THING}(?:the )?(?:super ?hero|hero|three[ -]point|iron ?man) landing|land like (?:a (?:super ?)?hero|iron ?man)", "movie:landing", ""),
    (rf"{THING}(?:your )?(?:repulsors?|palm)(?: (?:blast|beam|shot|ray))?|(?:fire|shoot|use|charge) (?:your |the )?(?:repulsors?|palm)(?: (?:blast|beam|shot|ray))?", "movie:palm", ""),
    (r"suit up|(?:put on|show me|wear) (?:your |the |an )?(?:iron ?man )?(?:suit|armou?r)|(?:wear|put on|change (?:in)?to) (?:the |your )?iron ?man(?: colou?rs)?", "movie:suit", ""),
    (rf"{THING}(?:hal(?: ?9000)?|2001){END}|open the pod bay doors?", "movie:hal", ""),
    (rf"{THING}(?:the )?terminator{END}|(?:be |{TALK_LIKE})(?:the )?terminator|say i'll be back|hasta la vista(?: baby)?", "movie:terminator", ""),
    (rf"(?:{TALK_LIKE}|{THING})(?:the )?(?:r2[ -]?d2|r2|r two(?: d two)?|artoo|astromech){END}|{TALK_LIKE}(?:the )?droid|(?:only )?(?:talk|speak|answer|reply) (?:only )?in (?:beeps|robot|droid|beeps and boops)|(?:only )?beep(?: at me)?|beep(?:ing)? (?:mode|only|boop)", "movie:beeps", ""),
    (WORDS, "movie:words", ""),
    (rf"{THING}(?:the )?(?:back to the future|delorean|88 (?:miles(?: per hour| an hour)?|mph)){END}|(?:go|fly|run) (?:88(?: (?:miles(?: per hour| an hour)?|mph))?|(?:really |very |super |as )?fast(?: as you can)?)|great scott|time travel", "movie:delorean", ""),
    (rf"{THING}(?:the )?matrix{END}|(?:be |{TALK_LIKE})(?:neo)|(?:show me |make it )(?:rain )?(?:the )?green code|code rain|enter the matrix|follow the white rabbit", "movie:matrix", ""),
    (rf"(?:{TALK_LIKE}|{THING})(?:the )?(?:wall-?e|wall e){END}", "movie:plant", ""),
    (rf"(?:{TALK_LIKE}|{THING})(?:the )?(?:marvin|hitch ?hiker'?s? guide|paranoid android){END}|brain the size of a planet", "movie:marvin", ""),
    (r"(?:what|which) (?:movies?|films?) (?:do you (?:know|like|love|quote)|have you (?:seen|watched)|can you (?:do|play|quote))|(?:do|show me|quote) (?:a |some |another |any )?(?:movies?|films?) (?:thing|line|moment|scene|quote|reference|impression)s?|movie (?:moment|quote|line|scene)s?", "movie:list", ""),
]
SUIT_AFTER = 2.9 # Seconds into the "hero" sound: its guitar note has begun to come down
SUIT_SECONDS = 2.1 # As in assets/web-src/suit.js
WAIT_SECONDS = 45 # How long Digit remembers what it was asked for while it is busy
CHANGED_MIND = re.compile(r"(?:(?:no|wait|stop|oh)[\s,.!]+)*(?:wait|cancel(?: that)?|stay(?: here)?|never ?mind|don't(?: (?:go|close|leave|shut down))?|come back|stop)(?:[\s,.!]+please)?[\s.!]*", re.IGNORECASE)

SAYS = {
    "giant": "Watch the sky.", "ironman": "Some robots walk in. I make an entrance.", "landing": "Superhero landing. Terrible for the knees, but worth it.", "palm": "Careful, this hand is loaded.",
    "suit": "Suiting up! Say \"original colors\" to get the old me back.", "suit again": "Suiting up. Again!", "delorean": "Eighty-eight miles per hour. Hold on to your icons!", "terminator": "I'll be back.",
    "matrix": "I can see it now. It's all just code. Yours could use some comments.",
    "asleep": "Zzz... Wake me up first, then ask me again.", "hiding": "Shh, I'm hiding! Ask me again after our game.", "battle": "I'm in the middle of a battle! Ask me again when it's won.",
    "wait": "Coming right up. Give me a second.", "flying": "On it! Let me land first.", "held": "On it, as soon as you put me down.", "missed": "Sorry, I didn't get to that one in time. Ask me again?",
    "low": "I need more room above me for that one.", "narrow": "I need more room to the side for that one.", "body": "That one needs my robot body. You can pick it in Settings, under Look.",
    "beeps": "Beep boop! From now on I only beep, and the words are here. Say \"talk normally\" when you miss my voice.",
    "words": "And I'm back to words. That was a lot of feelings in very few notes.", "already": "I'm already using my words. They're free.",
    "marvin": "Here I am, brain the size of a planet, and you ask me to do impressions. Call that job satisfaction? I don't.",
    "stays": "Phew. Okay, I'm staying. The red eyes were a bit much anyway.",
    "list": "Ask me to do Iron Man, suit up, fly like Superman, open the pod bay doors, talk like R2, or do the Terminator, the Matrix, WALL-E, Marvin, Back to the Future, C-3PO or I, Robot. Some of them just happen, so keep an eye on me.",
}


def is_recording():
    try: return music_sense.IS_WINDOWS and music_sense.is_recording()
    except OSError as e:
        print(f"Movies: can't ask about the microphone ({e}).")
        return False


class Movies:
    def __init__(self, pet, start_beeping):
        """start_beeping(beeper) makes main.speak() use the beeps, or the voice again with None."""
        self.pet = pet
        self.start_beeping = start_beeping
        self.beeps = Beeps(pet)
        self.script = None # The moment that happens now: a generator, one step for each step of Digit
        self.name = "" # Which one
        self.suiting = None # The way into the hero colors that the user asked for. Not a script, so being picked up doesn't end it
        self.wanted = None # What the user asked for while Digit was busy: (name, until when)
        self.emotion = None # For the answer that is about to be shown
        self.plant_until = 0.0 # From before Digit kept its plants. plant.py takes it over
        self.dives = False # Comes down without braking
        self.fast = False # Whether Digit flies as fast as it can
        self.leaves_portal = False # The line was said, so the portal may open
        self.thinks_since = None
        self.rains = False
        self.tracks = None
        self.closing = QTimer() # The way out after HAL's joke. Not a script, so nothing can stop it by accident
        self.closing.setSingleShot(True)
        self.closing.timeout.connect(self.go_on_closing)
        self.closing_phase = ""

    # --- What the rest of Digit uses ---

    def has(self, name):
        return self.pet.has_effect("movies") and PART_OF.get(name, name) in self.pet.body.effects["movies"]

    @property
    def is_active(self):
        return self.script is not None or self.wanted is not None or self.suiting is not None

    def save(self):
        return {} # Nothing now, but later moments may need it

    def load(self, saved):
        try: self.plant_until = float(saved.get("plant_until", 0))
        except (AttributeError, TypeError, ValueError) as e: print(f"Movies Load Error: {e}")

    def take_emotion(self):
        emotion, self.emotion = self.emotion, None
        return emotion

    def step(self):
        """Goes on with what happens now. Called on every step of Digit."""
        if self.script:
            pet = self.pet
            if pet.is_dragged or pet.is_sleeping or not pet.has_effect("movies"): self.stop()
            else:
                try: next(self.script)
                except StopIteration: self.stop()
                except Exception:
                    self.stop()
                    raise
        if self.suiting and next(self.suiting, "over") == "over": self.suiting = None
        if self.wanted and not self.script: self.catch_up()
        if self.tracks and self.tracks.is_out: self.tracks = self.tracks.close() and None
        self.watch_thinking()

    def stop(self):
        """Ends a moment, also half way."""
        script, self.script = self.script, None
        if script: script.close() # Runs its "finally"
        self.name = ""
        self.fast = self.leaves_portal = self.dives = False

    def end_now(self):
        self.stop()
        self.wanted = self.suiting = None
        self.rains = False
        self.beeps.stop()
        if self.tracks: self.tracks.close()
        self.tracks = None

    def shut_down(self):
        """Digit closes, whatever it was saying."""
        self.closing.stop()
        self.closing_phase = ""
        self.end_now()

    # --- Surprises ---

    def may_surprise(self, name, aloud=False):
        """Throws the dice for something that nobody asked for. aloud: Digit says something."""
        chance, rest = RARE[name]
        if name in ("ironman", "landing") and self.is_hero(): chance, rest = chance * HERO_CHANCE, rest * HERO_REST
        pet = self.pet
        if not self.has(name) or not pet.config.get("movie_moments", True) or random.random() > chance: return False
        if pet.focus.is_active or pet.hide_game.active or typing_sense.is_full_screen(): return False
        if aloud and (pet.config.get("muted") or is_recording()): return False
        return pet.banter.rare(name, rest)

    def pick_flight(self):
        """Makes this flight a special one, now and then. Returns True if it has begun."""
        name = random.choice(("giant", "delorean", "ironman"))
        if name == "ironman": return self.may_surprise("ironman", aloud=True) and self.climb("ironman", self.make_an_entrance)
        if name == "giant": return self.may_surprise("giant", aloud=True) and self.climb("giant", self.strike_the_pose)
        return self.may_surprise("delorean") and self.fly_fast()

    def holds_portal(self, place, x):
        """True if Digit has something to say before it goes through a portal. It opens right after that."""
        if self.leaves_portal or self.script or self.pet.plant.is_active or self.pet.chat_bubble.isVisible() or not self.may_surprise("terminator", aloud=True): return False
        self.say(SAYS["terminator"], "neutral")
        return self.begin("terminator", self.leave(place, x))

    def sigh(self, token, reply):
        """What Digit says when it opens an app. The app opens at once either way."""
        app = re.fullmatch(r"\{\{OPEN_APP: (.+)\}\}", token)
        if not app or not self.may_surprise("marvin", aloud=True): return reply
        return f"Brain the size of a planet, and you ask me to open {app[1]}. Fine. Opening it. *sighs*"

    def watch_thinking(self):
        """Green code runs down its face when a thought takes long."""
        now, thinks = time.monotonic(), self.pet.is_thinking()
        if not thinks:
            self.thinks_since = None
            if self.rains is True: self.rain(False)
        elif self.thinks_since is None: self.thinks_since = now
        elif self.thinks_since and now - self.thinks_since > THINKS_HARD:
            self.thinks_since = 0 # The dice were thrown for this thought
            if self.rains is False and self.may_surprise("matrix"): self.rain(True)
        if self.rains not in (True, False) and now > self.rains: self.rain(False)

    def rain(self, on):
        """on: True until the thought is over, a time until when, or False."""
        self.rains = on
        if self.pet.body: self.pet.body.set_movie("code", bool(on))

    # --- What the user asks for ---

    def ask(self, name):
        """Does a moment, and returns what to say about it."""
        pet = self.pet
        self.emotion = "happy"
        if name == "list": return SAYS["list"] if pet.has_effect("movies") else SAYS["body"]
        if name == "close": return self.say_goodbye()
        if name == "words":
            was_on = self.beeps.on
            self.beep(False)
            return SAYS["words" if was_on else "already"]
        if not self.has(name): return SAYS["body"]
        if name == "beeps":
            self.beep(True)
            return SAYS["beeps"]
        if name == "marvin":
            self.emotion = "sad"
            return SAYS["marvin"]
        if name == "hal": return self.refuse(closes=False)
        if name == "suit": return self.suit_up()
        if name == "matrix":
            self.rain(time.monotonic() + 12)
            self.emotion = "neutral"
            return SAYS["matrix"]
        if name == "plant": return pet.plant.ask()
        return self.wait_for(name) or self.start(name)

    def wait_for(self, name):
        """What to say if Digit can't start at once, or None. What only takes a moment is done right after that."""
        pet = self.pet
        self.emotion = "neutral"
        if pet.is_sleeping: return SAYS["asleep"]
        if pet.hide_game.active: return SAYS["hiding"]
        if pet.battle.is_active: return SAYS["battle"]
        if not self.waits(): return None
        why = "held" if pet.is_dragged else "flying" if pet.hover_timer.isActive() and not self.script else "wait"
        print(f"Movie moment {name} waits: {why} ({self.name or bool(self.suiting)}, {pet.mischief.is_active}, {pet.is_falling}, {pet.move_timer.isActive()}, {pet.stumble_timer.isActive()}, {bool(pet.teleport)})")
        if pet.mischief.is_active: pet.mischief.put_back()
        elif pet.hover_timer.isActive() and not self.script: pet.stop_hovering()
        self.wanted = name, time.monotonic() + WAIT_SECONDS
        return SAYS[why]

    def waits(self):
        pet = self.pet
        return bool(self.script or self.suiting or pet.is_dragged or pet.mischief.is_active or pet.wrap or not pet.is_steady())

    def catch_up(self):
        """Does what the user asked for a moment ago, as soon as Digit is free."""
        pet, (name, until) = self.pet, self.wanted
        if pet.is_sleeping or pet.hide_game.active or pet.battle.is_active or not self.has(name): self.wanted = None
        elif not self.waits():
            self.wanted = None
            self.say(self.start(name), self.take_emotion() or "neutral")
        elif time.monotonic() > until:
            self.wanted = None
            self.say(SAYS["missed"], "sad")

    def start(self, name):
        """Begins a moment, and returns what to say about it."""
        self.wanted = None
        self.emotion = "happy"
        if name == "giant": started = self.climb("giant", self.strike_the_pose)
        elif name == "ironman": started = bool(self.way_up()) and self.begin("ironman", self.arrive_in_style())
        elif name == "landing": started = self.climb("landing", lambda: self.make_an_entrance(shows_off=False))
        elif name == "palm": started = self.begin("palm", self.blast(wait=1))
        elif name == "delorean": started = self.fly_fast()
        else: started = self.begin("terminator", self.leave()) # The answer is the line
        self.emotion = "neutral" if name == "terminator" else "happy"
        return SAYS[name] if started else SAYS["narrow" if name == "delorean" else "low"]

    def say(self, text, emotion, **how):
        """Something that nobody waits for. It is also in the chat, but doesn't open it."""
        self.pet.chat_bubble.append_message("ai", text)
        self.pet.say(text, emotion, **how)

    def begin(self, name, script):
        self.stop()
        self.pet.dancer.stop()
        self.name, self.script = name, script
        return True

    @staticmethod
    def seconds(count):
        """Lets time pass: yield from self.seconds(2)."""
        end = time.monotonic() + count
        while time.monotonic() < end: yield

    # --- The Iron Giant ---

    def climb(self, name, script):
        """Flies up to the ceiling of the highest screen that Digit can reach. script() is what happens then."""
        way = self.way_up()
        return bool(way) and self.pet.take_off(way) and self.begin(name, script())

    def way_up(self):
        """The points to fly through, or None if Digit can't fly now or has no room above it."""
        pet = self.pet
        if not pet.can_fly(): return None
        here, places = pet.place(), pet.places()
        here = next(p for p in places if p.screen is here.screen)
        start = pet.middle()
        points = [(start[0], max(here.top + 1, start[1] - 0.5 * pet.feet * here.scale))]
        place = here
        for there in sorted(places, key=lambda p: p.top):
            route = screens.find_route(here, there, places) if there is not here and there.bottom <= here.top + screens.TOUCH else None
            if route:
                points += screens.fly_through(*points[0], route, 0.4 * pet.tall * there.scale)
                place = there
                break
        area, room = place.screen.availableGeometry(), pet.side_room(place.screen)
        x = place.to_scaled(points[-1][0], 0)[0] + random.uniform(-0.15, 0.15) * area.width()
        top = place.to_real(max(area.left() + room, min(area.right() - room, x)), area.top() + pet.tall / 2 + 0.04 * pet.feet)
        return None if start[1] - top[1] < 1.2 * pet.feet * here.scale else points + [top]

    def strike_the_pose(self):
        pet, options = self.pet, self.pet.body.effects["movies"]["giant"]
        try:
            pet.body.strike({"animation": options["rise"], "turn": 0.2, "face": "content"})
            while pet.route and pet.hover_timer.isActive(): yield
            if not pet.hover_timer.isActive(): return
            pet.hover_timer.start(5600)
            pet.body.strike({"animation": options["pose"], "face": "relaxed"}) # With its eyes closed, like the Giant
            yield from self.seconds(1.1)
            if pet.hover_timer.isActive(): self.say("*whispers* Superman.", "relaxed", whisper=True)
            while pet.hover_timer.isActive() and pet.hover_timer.remainingTime() > 500: yield
        finally:
            if pet.body: pet.body.strike(None)

    # --- Iron Man ---

    def is_hero(self):
        """Whether Digit wears the hero colors."""
        parts = self.pet.body.effects.get("colors", {}).get("parts", {}) if self.pet.body else {}
        return [parts.get(part, {}).get("color") for part in colors.PARTS] == list(colors.SETS["Hero"])

    def play_opening(self):
        """Once Digit has said its line: slow drums and one low guitar note. Ends when it is time to change."""
        pet = self.pet
        yield from self.seconds(0.3)
        end = time.monotonic() + 9
        while (pet.talk_timer.isActive() or pet.sounds.is_speaking()) and time.monotonic() < end: yield
        if not pet.sounds.can_hear("hero"): return # Nobody should wait for silence
        pet.sounds.play("hero")
        yield from self.seconds(SUIT_AFTER)

    def name_itself(self):
        """The line as the helmet closes: Digit's own voice, only very low and slow. See digit-robot/source/ironline.py."""
        yield from self.seconds(SUIT_SECONDS)
        self.say("I am Iron Man.", "content", sound="i_am_iron_man")
        yield from self.seconds(0.3)

    def arrive_in_style(self):
        """The whole thing, as the user asked for it. Digit wears the suit until it is over."""
        pet = self.pet
        hero = dict(zip(colors.PARTS, colors.SETS["Hero"]))
        pet.forget_way()
        pet.is_walking = False
        try:
            yield from self.play_opening()
            if self.is_hero(): pet.body.dress({}, pet.robot_number()) # Shows it again
            pet.dress(hero)
            yield from self.name_itself()
            while not pet.is_steady() or pet.sounds.is_speaking(): yield
            way = self.way_up()
            if way and pet.take_off(way): yield from self.make_an_entrance()
        finally:
            if pet.body and self.is_hero() and colors.chosen(pet.config, pet.shown_character) != hero: pet.dress()

    def make_an_entrance(self, shows_off=True):
        pet, options = self.pet, self.pet.body.effects["movies"]["ironman"]
        try:
            pet.body.strike({"animation": options["rise"], "turn": -0.2})
            while pet.route and pet.hover_timer.isActive(): yield
            if not pet.hover_timer.isActive(): return
            pet.hover_timer.stop() # And down
            self.dives = True
            yield
            while pet.is_falling: yield
            yield from self.kneel()
            if not shows_off: return
            yield from self.blast()
            self.say(f"I am... {pet.config.get('pet_name') or 'Digit'}.", "content")
            pet.body.strike({"animation": options["pose"], "face": "content"})
            pet.move_timer.start(2600)
            while pet.move_timer.isActive(): yield
        finally:
            self.dives = False
            if pet.body: pet.body.strike(None)

    def lands(self, height):
        """Called when Digit touches the ground after a flight of this height. True if this is the hero's landing."""
        if not self.has("ironman") or self.pet.is_sleeping: return False
        if not self.dives and (self.script or height < 1.5 * self.pet.feet or not self.may_surprise("landing") or not self.begin("landing", self.kneel())): return False
        self.dives = False
        pet = self.pet
        pet.sounds.play("impact")
        pet.weapons.add(weapons.Burst(pet.x_pos + pet.wide / 2, pet.y_pos + 0.97 * pet.feet, 0.55 * pet.feet, pet.energy_color()))
        self.hold("landing") # At once, or it would stand for a moment
        return True

    def hold(self, what, turn=-0.45):
        """Stands still in one of the movements for as long as it takes. False if the character doesn't have it."""
        pet = self.pet
        animation = pet.body.effects["movies"]["ironman"][what]
        if animation not in pet.body.animations: return False
        pet.forget_way()
        pet.is_walking = False
        pet.body.strike({"animation": animation, "turn": turn})
        pet.move_timer.start(round(pet.body.animations[animation] * 1000))
        return True

    def kneel(self):
        """Until it stands again. lands() has begun it."""
        while self.pet.move_timer.isActive(): yield
        if self.pet.body: self.pet.body.strike(None)

    def blast(self, wait=0):
        """Holds out the palm without the cannon, lets it glow, and fires to the side with more room."""
        pet = self.pet
        try:
            yield from self.seconds(wait)
            while not pet.is_steady(): yield
            area, x = pet.current_screen().geometry(), pet.x_pos + pet.wide / 2
            side = 1 if area.center().x() > x else -1
            if not self.hold("blast", turn=0.95 if side > 0 else -1.2): return
            yield from self.seconds(0.35)
            pet.body.set_movie("palm", 1)
            pet.sounds.play("palm")
            yield from self.seconds(0.85)
            pet.body.set_movie("palm", 2)
            pet.body.palm(lambda at: self.shoot(at, side))
            yield from self.seconds(0.15)
            pet.body.set_movie("palm", 0)
            while pet.move_timer.isActive(): yield
        finally:
            if pet.body:
                pet.body.set_movie("palm", 0)
                pet.body.strike(None)

    def shoot(self, at, side):
        """The light flies a little way and bursts. It is only a picture, like the cannon's."""
        pet = self.pet
        if not at or not pet.body or self.name not in ("ironman", "palm"): return
        x, y = pet.x() + at[0], pet.y() + at[1]
        area = pet.current_screen().geometry()
        goal = max(area.left(), min(area.right(), x + side * 3.2 * pet.feet))
        pet.weapons.add(weapons.Shot(x, y, (goal, y), max(3.0, 0.07 * pet.feet), max(700, 6 * pet.feet), pet.energy_color(), lambda x, y: pet.weapons.burst(x, y, 0.45 * pet.feet)))

    def suits_up(self, picked):
        """Whether these colors go on piece by piece."""
        return self.has("suit") and not self.is_hero() and [picked.get(part) for part in colors.PARTS] == list(colors.SETS["Hero"])

    def suit_up(self):
        """Changes into the hero colors to stay, or shows it again."""
        pet = self.pet
        if self.suiting: return SAYS["wait"]
        again = self.is_hero()
        def change():
            pet.forget_way()
            pet.is_walking = False
            yield from self.play_opening()
            if self.is_hero(): pet.body.dress({}, pet.robot_number())
            mine = self.suiting
            pet.change_look({"set": "Hero"}, "") # Ends any suiting up, but not this one
            self.suiting = mine
            yield from self.name_itself()
        self.stop()
        pet.dancer.stop()
        self.suiting = change()
        return SAYS["suit again" if again else "suit"]

    # --- Back to the Future ---

    FAST = 46 # Pixels in each step, for a character of normal size

    def fly_fast(self):
        """Low over the floor to the far side of the screen, with two burning tracks behind."""
        pet = self.pet
        if not pet.can_fly(): return False
        place = pet.place()
        area = place.screen.geometry()
        x, room = pet.x_pos + pet.wide / 2, pet.side_room(place.screen) + 0.2 * pet.feet
        far = area.right() - room if area.center().x() > x else area.left() + room
        if abs(far - x) < 2.5 * pet.feet: return False
        side = 1 if far > x else -1
        floor = pet.standing_y(place.screen)
        low = floor + pet.tall / 2 - 0.1 * pet.feet
        points = [place.to_real(x, low), place.to_real(far, low), place.to_real(far - side * 0.4 * pet.feet, max(area.top() + pet.tall / 2, low - 0.7 * pet.feet))]
        if not pet.take_off(points): return False
        return self.begin("delorean", self.leave_tracks(x, far, floor + pet.feet))

    def leave_tracks(self, start, end, floor):
        pet = self.pet
        glow = pet.body.effects.get("scorch", {}).get("glow", "#ff8a2b")
        while len(pet.route) > 2 and pet.hover_timer.isActive(): yield
        if self.tracks: self.tracks.close()
        self.tracks = Tracks(start, end, floor, pet.feet, glow)
        self.fast = True
        pet.fly_direction = 1 if end > start else -1
        pet.sounds.play("dash")
        while len(pet.route) > 1 and pet.hover_timer.isActive():
            self.tracks.reach(pet.x_pos + pet.wide / 2)
            yield
        self.fast = False
        pet.fly_speed = min(pet.fly_speed, pet.fly_limit)
        self.tracks.reach(pet.x_pos + pet.wide / 2)
        pet.sounds.play("sizzle")
        while pet.hover_timer.isActive(): yield # Until it comes down

    def flight(self):
        """(fastest, how much faster in each step) for follow_route()."""
        pet = self.pet
        small = pet.fly_limit / pet.FLY_SPEED
        if self.fast: return self.FAST * small, 2.6 * small
        return (pet.fly_limit * 1.7, 0.35) if self.name in ("giant", "ironman", "landing") else (pet.fly_limit, 0.25)

    # --- The Terminator ---

    def leave(self, place=None, x=None):
        """Stands still for the line, then goes through the portal."""
        pet = self.pet
        pet.forget_way()
        pet.is_walking = False
        pet.move_timer.start(2300)
        while pet.move_timer.isActive(): yield
        self.leaves_portal = True
        end = time.monotonic() + 8 # It may just be landing or stumbling
        while not pet.start_teleport(place, x) and time.monotonic() < end: yield

    # --- HAL 9000. The user wants Digit to close, so it always does ---

    def say_goodbye(self):
        """Closes Digit, with HAL's refusal first now and then. Returns what to say."""
        jokes = self.closing_phase == "" and not self.pet.config.get("muted") and self.may_surprise("hal", aloud=True)
        if jokes: return self.refuse(closes=True)
        self.closing_phase = "leaves"
        self.closing.start(1500)
        self.emotion = "happy"
        return "Okay, closing. See you soon!"

    def refuse(self, closes):
        name = self.pet.config.get("user_name") or "Dave"
        self.stop()
        self.beep(False) # Only the voice does this justice
        if self.pet.body: self.pet.body.set_movie("eyes", True)
        self.closing_phase = "refuses" if closes else "pretends"
        self.closing.start(4200)
        self.emotion = "neutral"
        return f"I'm sorry, {name}. I'm afraid I can't do that."

    def go_on_closing(self):
        pet, phase, self.closing_phase = self.pet, self.closing_phase, ""
        if phase == "leaves": pet.quit_app()
        if phase not in ("refuses", "pretends"): return
        if pet.body: pet.body.set_movie("eyes", False)
        stranger = "" if pet.config.get("user_name") else " And I know you're not Dave."
        if phase == "refuses":
            self.closing_phase = "leaves"
            self.closing.start(3300)
        self.say(f"Ha ha ha! Your face! Just kidding.{stranger}" + (" Goodbye!" if phase == "refuses" else ""), "happy")
        if pet.is_steady() and not pet.is_sleeping: pet.act_out("cheer")

    def answer_first(self, text):
        """What the user says about something that goes on now: Digit is about to close, or only beeps.
        Returns what to say, or None if this is about something else."""
        text = text.replace("’", "'").strip()
        if self.beeps.on and re.fullmatch(WORDS, re.sub(r"(?:,? please)?[\s.!]*$", "", text), re.IGNORECASE): return self.ask("words")
        if re.fullmatch(r"i(?:'m| am) iron ?man[\s.!]*", text, re.IGNORECASE): return self.ask("ironman") # Not the user's name either
        if not self.closing_phase and re.fullmatch(SHUT_DOWN, text.rstrip(".! "), re.IGNORECASE): return self.ask("close") # Before Digit takes it for the user's name
        if not self.closing_phase or not CHANGED_MIND.fullmatch(text): return None
        self.closing.stop()
        self.closing_phase = ""
        if self.pet.body: self.pet.body.set_movie("eyes", False)
        return SAYS["stays"]

    # --- R2-D2 ---

    def beep(self, on):
        self.beeps.stop()
        self.beeps.on = on
        self.start_beeping(self.beeps if on else None)

    def fill_menu(self, menu):
        if self.beeps.on: menu.addAction("🗣️ Talk normally again", lambda: self.beep(False))


class Beeps:
    """Says things like a small droid: a few beeps from the character's sounds, as many as fit the words."""

    def __init__(self, pet):
        self.pet, self.on = pet, False
        self.queue = []
        self.until = 0.0
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.next)

    def is_beeping(self):
        return time.monotonic() < self.until

    def beep(self, text):
        """Returns False if this can't be said in beeps. The words are always in the chat, also those that
        Digit otherwise only says out loud."""
        names = [name for name in self.pet.sounds.files if re.fullmatch(r"beep\d+", name)]
        if not names: return False
        shown = self.pet.chat_bubble.history.toPlainText()[-3000:]
        if re.sub(r"\W+", "", text) not in re.sub(r"\W+", "", emotions.speakable(shown) or shown): self.pet.chat_bubble.append_message("ai", text)
        self.stop()
        count = max(2, min(9, round(len(text) / 11)))
        # The same words always sound the same, as in a real language
        choose = random.Random(text)
        queue = []
        while len(queue) < count: queue.append(choose.choice([name for name in names if name not in queue[-2:]]))
        ending = "beep_ask" if text.rstrip().endswith("?") else "beep_sad" if self.pet.emotion == "sad" else "beep_happy" if text.rstrip().endswith("!") else None
        if ending in self.pet.sounds.files: queue[-1] = ending
        self.queue = queue
        self.next()
        return True

    def next(self):
        """Plays the next one. How long each takes is in its file."""
        pet = self.pet
        if not self.queue or pet.config.get("muted") or pet.sounds.listens_for_user():
            self.stop()
            return
        name = self.queue.pop(0)
        seconds = pet.sounds.play_as_voice(name)
        if not seconds:
            self.stop()
            return
        self.until = time.monotonic() + seconds + 0.15
        self.timer.start(round(seconds * 1000) + random.choice((10, 20, 70)))

    def stop(self):
        self.timer.stop()
        self.queue, self.until = [], 0.0


def _click_through(window):
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


EFFECT = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
          | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)


class Tracks(QWidget):
    """Two burning tracks along the floor or the taskbar. The flames are a few small pictures that are used
    again and again, so that a track across the whole screen costs little."""
    BURNS = 3.6 # Seconds in one place
    PICTURES = 6

    def __init__(self, start, end, floor, feet, glow):
        super().__init__(None, EFFECT)
        _click_through(self)
        self.side = 1 if end > start else -1
        self.first = self.head = start
        self.high = max(10, round(0.2 * feet))
        self.tile = max(8, round(0.13 * feet))
        self.gap = max(2, round(0.045 * feet)) # Between the two tracks
        self.lit = [] # When the fire reached each piece
        self.glow = QColor(glow)
        self.born = time.monotonic()
        left = min(start, end) - 2 * self.tile
        self.setGeometry(round(left), round(floor) - self.high, round(abs(end - start) + 4 * self.tile), self.high)
        self.flames = [self.draw_flame(i) for i in range(self.PICTURES)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(50)
        self.show()

    @property
    def is_out(self):
        return time.monotonic() - (self.lit[-1] if self.lit else self.born) > self.BURNS

    def reach(self, x):
        """The fire follows Digit as far as x."""
        self.head = x
        count = int(max(0, (x - self.first) * self.side) / self.tile)
        self.lit += [time.monotonic()] * (count - len(self.lit))

    def draw_flame(self, number):
        """One piece of fire, a little wider than a tile, so that they melt together."""
        luck = random.Random(number)
        wide, high = self.tile * 2, round(self.high * 0.8)
        picture = QPixmap(wide * 2, high * 2) # Fine enough for screens with scaling
        picture.setDevicePixelRatio(2)
        picture.fill(Qt.GlobalColor.transparent)
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        hot, pale = QColor("#fff3c4"), QColor("#ffc94a")
        for size, color, opacity in ((1.0, self.glow.darker(125), 0.75), (0.72, self.glow, 0.9), (0.48, pale, 0.95), (0.26, hot, 1.0)):
            for i in range(3):
                x, tall = wide * (0.25 + 0.25 * i + luck.uniform(-0.06, 0.06)), high * size * luck.uniform(0.6, 1.0)
                half, lean = wide * 0.2 * (0.5 + size / 2), wide * luck.uniform(-0.12, 0.12)
                tongue = QPainterPath(QPointF(x - half, high))
                tongue.cubicTo(QPointF(x - half, high - tall * 0.5), QPointF(x + lean * 0.3, high - tall * 0.6), QPointF(x + lean, high - tall))
                tongue.cubicTo(QPointF(x + lean * 0.8, high - tall * 0.5), QPointF(x + half, high - tall * 0.5), QPointF(x + half, high))
                fire = QLinearGradient(0, high, 0, high - tall)
                for at, strength in ((0, opacity), (0.5, opacity * 0.8), (1, 0)):
                    shade = QColor(color)
                    shade.setAlphaF(strength)
                    fire.setColorAt(at, shade)
                painter.setBrush(fire)
                painter.drawPath(tongue)
        painter.end()
        return picture

    def paintEvent(self, event):
        now = time.monotonic()
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        tick = int(now * 11)
        for up, share in ((self.gap, 0.62), (0, 1.0)): # The far track first
            for i, lit in enumerate(self.lit):
                age = now - lit
                if age > self.BURNS: continue
                heat = min(1, age / 0.08) * min(1, (self.BURNS - age) / (self.BURNS * 0.75))
                x = self.first + self.side * (i + 0.5) * self.tile - self.x()
                wide, high = self.tile * 2 * (0.8 + 0.2 * share), self.high * 0.8 * share * (0.25 + 0.75 * heat)
                painter.setOpacity(heat ** 0.6 * (0.7 + 0.3 * share))
                flame = self.flames[(tick + i * 5 + (3 if up else 0)) % self.PICTURES]
                painter.drawPixmap(QRectF(x - wide / 2, self.high - up - high, wide, high), flame, QRectF(flame.rect()))
                painter.setBrush(self.glow) # Embers on the ground
                painter.drawRect(QRectF(x - self.tile / 2, self.high - up - max(1.5, self.high * 0.05), self.tile + 0.5, max(1.5, self.high * 0.05)))
        painter.end()
