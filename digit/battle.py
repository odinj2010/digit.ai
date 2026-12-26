"""The rare battle: bad portals tear open, cartoon bugs and viruses come out, and Digit fights them.

It is a show and has nothing to do with real viruses. So it must never look like a warning: nothing
here may name a file or a program, imitate a window of Windows, or say that the computer is in danger.

As in mischief.py, nothing real is touched. Every creature is a small window of its own. The boss is
built out of pictures of the desktop icons, which fly home when it is beaten. The creatures catch
clicks, so that the user can help. Everything else lets clicks through.

Chance decides when it happens by itself, and fight() is the script. creatures.py has who comes out.

Every won battle is one level more. Higher levels bring more, faster and new creatures and other
bosses, but Digit gets quicker too. It can lose, which costs nothing but a plaster.
"""
import math
import random
import time

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

import colors
import desktop_icons
import mischief
import typing_sense
from creatures import BOSSES, CREATURES, Banner, Foe, Meter, Pop, Rift

# The setting: least days between two battles, and the chance per minute while everything else fits
HOW_OFTEN = {"Never": None, "Very, very rarely": (10, 1 / 150), "Rarely": (3, 1 / 60), "Now and then": (0.8, 1 / 25)}
DEFAULT_HOW_OFTEN = "Very, very rarely"
# The other setting: how strong the creatures are, compared to what fits Digit's level
STRENGTH = {"Easier": 0.75, "Normal": 1.0, "Harder": 1.15}
DEFAULT_STRENGTH = "Normal"
REPLIES = ["Something is coming through... Stand back. Or click them, I could use the help!", "Uh-oh. I know that sound. Cannon ready!",
           "Bad portals? On my desktop? Not today!"]
SPLATS = ["SPLAT!", "SQUISH!", "404'D!", "DEBUGGED!", "PATCHED!", "ZAP!", "BONK!", "POOF!"]
CLICK_COLOR = "#ffd23f"


class Chance:
    """Decides when a battle starts by itself. Several things have to come together."""
    HOURS = (21, 4)          # From 9 in the evening until 4 at night
    QUIET_MINUTES = 12       # Without typing or chatting
    AWAKE_MINUTES = 30       # Since Digit started
    WATCHING_SECONDS = 90    # The mouse moved this recently, so someone is there to see it
    BORED = 55
    LEAST_ENERGY = 25

    def __init__(self, rng=random):
        self.random = rng

    @classmethod
    def is_late(cls, hour):
        return hour >= cls.HOURS[0] or hour < cls.HOURS[1]

    def strikes(self, how_often, hour, quiet, awake, mouse_seconds, boredom, energy, days_since, minutes):
        """True if a battle starts now. minutes: how long ago this was asked last."""
        rule = HOW_OFTEN.get(how_often)
        if not rule: return False
        fits = (self.is_late(hour) and quiet >= self.QUIET_MINUTES and awake >= self.AWAKE_MINUTES
                and mouse_seconds <= self.WATCHING_SECONDS and boredom >= self.BORED
                and energy >= self.LEAST_ENERGY and days_since >= rule[0])
        return fits and self.random.random() < rule[1] * minutes


def keepsake_until(now):
    """When the trophy or scar goes away: at the end of the day. A battle late at night counts for the next day."""
    day = time.localtime(now + 8 * 3600)
    return time.mktime((day.tm_year, day.tm_mon, day.tm_mday + 1, 0, 0, 0, 0, 0, -1))


class Battle(mischief.Mischief):
    """Runs the fight. Borrowing icons, flying around and cleaning up come from Mischief."""
    finished = pyqtSignal(dict) # After a battle that was fought to its end: won, level, boss, bumps, helped, asked
    LONGEST = 200            # Seconds
    BOSS_AFTER = 85          # Then no new creatures come, only the boss
    BOSS_SECONDS = 70        # Then Digit ends it with the big shot
    HEARTS = 9               # Bumps that Digit can take
    MOST_FOES = 9            # At once
    CHECK_MS = 20000         # Between two throws of the dice
    MOST_ICONS = 8           # In the boss's armor

    def __init__(self, pet):
        super().__init__(pet)
        self.cast = []       # Everything except the icons
        self.last_battle = 0 # As time.time()
        self.wins = self.losses = 0
        self.last_boss = ""
        self.keepsake, self.keepsake_ends = None, 0
        self.shown_keepsake = None
        self.chance = Chance()
        self.started = self.quiet_since = self.last_look = time.monotonic()
        self.look_timer = QTimer(self)
        self.look_timer.timeout.connect(self.look)
        self.look_timer.start(self.CHECK_MS)

    # --- What the rest of Digit uses ---

    def options(self):
        return self.pet.body.effects["battle"] if self.pet.has_effect("battle") else {}

    def can_fight(self):
        weapons = getattr(self.pet, "weapons", None)
        return bool(self.options() and weapons and weapons.available())

    def save(self):
        return {"last": self.last_battle, "wins": self.wins, "losses": self.losses, "last_boss": self.last_boss, "keepsake": self.keepsake, "keepsake_ends": self.keepsake_ends}

    def load(self, saved):
        try:
            self.last_battle, self.keepsake_ends = float(saved.get("last", 0)), float(saved.get("keepsake_ends", 0))
            self.wins, self.losses = (max(0, int(saved.get(name, 0))) for name in ("wins", "losses"))
            self.last_boss = str(saved.get("last_boss", ""))
            self.keepsake = saved.get("keepsake") if saved.get("keepsake") in ("medal", "plaster") else None
        except (AttributeError, TypeError, ValueError) as e:
            print(f"Battle Load Error: {e}")

    # --- The level ---

    @property
    def level(self):
        return self.wins + 1

    def set_level(self):
        """How strong both sides are. It levels off, so that a battle never gets endless."""
        steps, strength = min(9, self.level - 1), STRENGTH.get(self.pet.config.get("battle_strength"), 1.0)
        self.haste = (1 + 0.03 * steps) * strength ** 0.5    # Speed of the creatures
        self.toughness = (1 + 0.07 * steps) * strength       # Health of a boss
        self.crowd = (1 + 0.12 * steps) * strength           # Size of a wave
        self.fury = (1 + 0.06 * steps) * strength            # How often they throw things and attack
        self.safe_seconds = 2.5 - 0.09 * steps               # After a bump, nothing can bump Digit again
        self.skill = 1 + 0.05 * steps                        # How quickly Digit shoots

    def describe_level(self):
        """For the chat."""
        if not self.wins and not self.losses: return "Level 1. I haven't fought a single bad portal yet!"
        lost = f" and lost {self.losses}" if self.losses else ""
        times = "1 battle" if self.wins == 1 else f"{self.wins} battles"
        return f"I'm at level {self.level}! I've won {times}{lost}."

    def cast_waves(self):
        """Who comes in the three waves. A creature that is new at this level comes for sure."""
        known = [kind for kind in CREATURES if kind.level <= self.level]
        waves = []
        for number, size in enumerate((5.5, 9.5, 12.5)):
            left, wave = size * self.crowd, []
            if number: wave += [kind for kind in known if kind.level == self.level > 1]
            left -= sum(kind.cost for kind in wave)
            choices = [kind for kind in known if kind.cost < 1.5] if number == 0 else known
            while left > 0.5 and len(wave) < 20:
                kind = random.choices(choices, [1 / kind.cost ** 0.7 for kind in choices])[0]
                wave.append(kind)
                left -= kind.cost
            random.shuffle(wave)
            waves.append(wave)
        return waves

    def pick_boss(self):
        """A new boss the first time its level is reached, then any that Digit knows, but not the same twice."""
        known = [kind for kind in BOSSES if kind.level <= self.level]
        new = [kind for kind in known if kind.level == self.level]
        return random.choice(new or [kind for kind in known if kind.title != self.last_boss] or known)

    def look(self):
        """Every now and then: is this the moment? Also takes off an old trophy."""
        now, pet = time.monotonic(), self.pet
        minutes, self.last_look = min(1, (now - self.last_look) / 60), now
        self.show_keepsake()
        if pet.typing.watch.is_typing or pet.chat_bubble.isVisible() or typing_sense.is_full_screen(): self.quiet_since = now
        # Without noticing typing, only a mouse that moves right now shows that the user isn't typing
        watching = pet.config.get("notice_typing", True) or time.time() - pet.last_activity_time < 12
        if self.is_active or pet.is_busy() or not watching or not self.can_fight() or pet.happiness < 30: return
        if QApplication.activeModalWidget() or desktop_icons.mouse_pressed(): return
        if self.chance.strikes(pet.config.get("battle", DEFAULT_HOW_OFTEN), time.localtime().tm_hour, (now - self.quiet_since) / 60, (now - self.started) / 60,
                               time.time() - pet.last_activity_time, pet.mind.boredom, pet.energy, (time.time() - self.last_battle) / 86400, minutes):
            self.start()

    def start(self, asked=False):
        """Returns "" if the battle starts, or else why it can't."""
        pet = self.pet
        if not self.options() or not getattr(pet, "weapons", None): return "This body isn't made for fighting."
        if self.is_active: return "I'm already in the middle of it!"
        if not self.can_fight() or not pet.is_steady() or pet.is_sleeping or pet.is_dragged or pet.wrap or pet.mischief.is_active or pet.weapons.is_active or pet.hide_game.active:
            return "I can't fight right now. Ask me again in a moment."
        if typing_sense.is_full_screen(): return "Not while something fills your screen."
        pet.forget_way()
        pet.is_walking = False
        self.screen, self.place = pet.current_screen(), pet.place()
        self.area = self.screen.geometry()
        self.color = "#ff2d55"
        self.chosen = []
        most = min(self.MOST_ICONS, int(pet.config.get("mischief_icons", 6)))
        if pet.config.get("mischief", mischief.DEFAULT_HOW_OFTEN) != "Never": # Never: hands off the icons
            here = [icon for icon in self.free_icons() if icon[1].screen is self.screen]
            self.chosen = self.prepare(random.sample(here, min(most, len(here)))) # Before anything is in front of them
        self.asked, self.began, self.last_step = asked, time.monotonic(), time.monotonic()
        self.hits = self.helped = 0
        self.safe_until, self.is_lost = 0.0, False
        self.set_level()
        self.boss_kind = self.pick_boss()
        self.boss, self.armor, self.loose, self.mover = None, [], [], None
        self.meter = None
        self.weapons = pet.weapons
        self.weapons.hold = True
        self.weapons.draw("blade")
        self.weapons.draw("cannon")
        self.script = self.battle()
        self.timer.start(self.STEP_MS)
        self.last_battle = time.time()
        pet.save_state() # Also counts if the computer is switched off
        print("Battle: it begins")
        return ""

    def put_back(self):
        if self.script is None or self.going_home: return
        self.script = self.retreat()
        self.going_home = True

    def ask_to_stop(self, where):
        """A right-click on a creature gives the same menu as one on Digit."""
        QTimer.singleShot(0, lambda: self.pet.show_menu(where)) # After the click, because the creature can be gone before the menu closes

    def end_now(self):
        for thing in self.cast:
            thing.close()
            thing.deleteLater()
        fought, self.cast = self.script is not None, []
        super().end_now()
        if fought:
            self.weapons.hold = False
            self.weapons.end_now()
            self.boss, self.armor, self.loose, self.mover = None, [], [], None

    # --- Each step ---

    def is_disturbed(self, now):
        """True if the user needs the screen, or Digit. Clicks are fine here, because they are how the user helps."""
        pet = self.pet
        if self.going_home: return False
        if pet.is_dragged or pet.is_sleeping or pet.teleport or pet.hide_game.active or not self.options() or now - self.began > self.LONGEST: return True
        # Someone who asked for it may still have typed a moment ago
        if pet.typing.watch.is_typing and (not self.asked or now - self.began > 8): return True
        return typing_sense.is_full_screen()

    def play_on(self):
        """Moves everything one step, next to what the script does."""
        for thing in list(self.cast):
            thing.step(self.seconds)
            if thing.over: self.drop(thing)
        for toy in list(self.loose):
            self.fly_home(toy)
        if self.mover:
            try: next(self.mover)
            except StopIteration: self.mover = None
        for foe in self.foes():
            if foe is not self.boss and foe.born >= 1: self.maybe_bumped(foe)

    def add(self, thing):
        self.cast.append(thing)
        thing.show()
        return thing

    def drop(self, thing):
        if thing in self.cast: self.cast.remove(thing)
        thing.close()
        thing.deleteLater()

    def foes(self):
        return [thing for thing in self.cast if isinstance(thing, Foe) and not thing.pulled]

    def heart(self):
        """The height of Digit's middle."""
        return self.pet.y_pos + 0.5 * self.pet.feet

    def distance(self, foe):
        return math.hypot(foe.x_at - self.middle(), foe.y_at - self.heart())

    def is_close(self, foe):
        return self.distance(foe) < 0.6 * self.pet.feet + 0.25 * foe.size_now

    # --- Hits ---

    def clicked(self, foe):
        """The user helps. The boss's last bit of health is Digit's."""
        if self.going_home or foe not in self.cast: return
        self.helped += 1
        if foe is self.boss and foe.health <= 1:
            foe.hurt = 1.0
            return
        self.hit(foe, 1, CLICK_COLOR)

    def hit(self, foe, power=1, color=None):
        if foe not in self.cast or foe.pulled: return
        power = foe.takes(power)
        if not power: return
        self.pet.sounds.play(foe.sound)
        foe.health -= power
        foe.hurt = 1.0
        if foe is self.boss:
            foe.health = max(1, foe.health) # The last bit takes the big shot
            self.add(Pop(foe.x_at + random.uniform(-0.3, 0.3) * foe.size_now, foe.y_at + random.uniform(-0.3, 0.3) * foe.size_now, 40, color or foe.color, random.choice(["CRACK!", "OUCH!", "BAM!", "POW!"])))
            if self.armor and foe.health < foe.most * len(self.armor) / (len(self.chosen) + 1): self.release(self.armor.pop())
            return
        away = 1 if foe.x_at > self.middle() else -1
        if foe.health > 0:
            foe.speed_x, foe.speed_y = away * 320, -180
            return
        self.drop(foe)
        self.add(Pop(foe.x_at, foe.y_at, foe.size_now, color or foe.color, random.choice(SPLATS)))
        foe.is_beaten()

    def maybe_bumped(self, foe):
        """A creature that reaches Digit bumps into it."""
        now = time.monotonic()
        if now < self.safe_until or self.going_home or self.distance(foe) > 0.2 * self.pet.feet + 0.4 * foe.size_now: return
        away = 1 if foe.x_at > self.middle() else -1
        foe.speed_x, foe.speed_y = away * 380, -260
        self.bumped()

    def bumped(self):
        self.safe_until = time.monotonic() + self.safe_seconds
        self.hits += 1
        if self.meter in self.cast: self.meter.age = 0.0
        else: self.meter = self.add(Meter(self))
        self.pet.sounds.play("bump")
        self.add(Pop(self.middle(), self.heart(), self.pet.feet * 0.3, self.pet.energy_color(), random.choice(["OOF!", "HEY!", "RUDE!"])))
        if self.pet.hover_timer.isActive(): self.act("balance")
        else: self.pet.lose_balance()

    def slice(self, reach=1.0):
        for foe in self.foes():
            if self.distance(foe) < reach * 0.75 * self.pet.feet + 0.3 * foe.size_now: self.hit(foe, 2)

    # --- The icons of the boss ---

    def release(self, toy):
        """An icon is free again, and flies home."""
        if toy not in self.loose:
            self.loose.append(toy)
            toy.let_go(self.floor(), random.uniform(-250, 250), random.uniform(-420, -150), random.uniform(-300, 300))
            toy.leaves = time.monotonic() + random.uniform(0.5, 1.1)

    def fly_home(self, toy):
        if time.monotonic() < toy.leaves: return
        toy.straighten()
        toy.fly_to(toy.home, 9)
        toy.scale += (1 - toy.scale) * 0.2
        toy.angle *= 0.82
        toy.glow = max(0.0, min(0.7, math.hypot(toy.x_at - toy.home[0], toy.y_at - toy.home[1]) / 60))
        if toy.is_near(*toy.home, room=1.2):
            for window, those in ((toy, self.toys), (toy.cover, self.covers)):
                those.remove(window)
                window.close()
                window.deleteLater()
            self.loose.remove(toy)

    def steal(self):
        """Icons fly to the boss and become its armor."""
        windows = desktop_icons.windows_above()
        for number in range(len(self.chosen)):
            if desktop_icons.is_covered(*self.real_box(self.chosen[number][3]), windows): continue # A window opened over it
            toy = self.borrow(number)
            toy.glow, toy.spin = 1.0, random.choice([-1, 1]) * random.uniform(40, 120)
            self.armor.append(toy)
            start = random.uniform(0, 0.3)
            toy.fly_to(lambda toy=toy, start=start: self.armor_spot(toy, start), random.uniform(3.5, 5))
            yield from self.wait(random.uniform(0.15, 0.35))
        yield from self.wait(1.0)
        for toy in self.armor: toy.pull, toy.glow = 11, 0.45

    def armor_spot(self, toy, wobble):
        if self.boss is None or toy not in self.armor: return toy.home
        return self.boss.armor_spot(self.armor.index(toy), len(self.armor), wobble, toy.size_now)

    # --- The script ---

    def battle(self):
        script = self.fight()
        while True:
            self.play_on()
            if self.hits >= self.HEARTS and not self.is_lost:
                self.is_lost = True
                script = self.lose()
            try: next(script)
            except StopIteration: return
            yield

    def tear_open(self, count, tall=0.95):
        """Bad portals at random places, not on top of Digit."""
        size = max(80, min(330, self.pet.feet * tall))
        rifts = []
        for _ in range(count):
            spots = [(random.uniform(self.area.left() + size * 0.6, self.area.right() - size * 0.6),
                      random.uniform(self.area.top() + size * 0.7, max(self.area.top() + size * 0.7, self.floor() - size * 0.6))) for _ in range(14)]
            others = [(r.x_at, r.y_at) for r in rifts] + [(self.middle(), self.heart())]
            x, y = max(spots, key=lambda spot: min(math.hypot(spot[0] - a, spot[1] - b) for a, b in others) * random.uniform(0.6, 1))
            rifts.append(self.add(Rift(x, y, size, colors.looks_bad(self.pet.energy_color()))))
        self.pet.sounds.play("rift")
        return rifts

    def wave(self, kinds, rifts):
        """The creatures come out one after the other, while Digit already fights."""
        coming, next_one = list(kinds), time.monotonic() + 0.7
        fighting = self.duel(lambda: not coming)
        for rift in rifts[:1]: self.weapons.aim((rift.x_at, rift.y_at))
        while True:
            now = time.monotonic()
            if coming and now > next_one and len(self.foes()) < self.MOST_FOES:
                rift = random.choice(rifts)
                rift.kick = 1.0
                way = 1 if self.middle() > rift.x_at else -1
                self.add(coming.pop(0)(self, rift.x_at, rift.y_at, (way * random.uniform(60, 260), -random.uniform(40, 260))))
                next_one = now + random.uniform(0.25, 0.9)
                if not coming:
                    for rift in rifts: rift.opens = False
            if now - self.began > self.BOSS_AFTER:
                coming.clear()
                for rift in rifts: rift.opens = False
            try: next(fighting)
            except StopIteration: return
            yield

    def duel(self, all_here):
        """Digit fights until nobody is left. The blade is for who comes close, the cannon for the rest."""
        while self.foes() or not all_here():
            if self.mover is None: self.mover = self.dodge()
            foes = self.foes()
            near = [foe for foe in foes if foe is not self.boss and self.is_close(foe)]
            if near:
                foe = min(near, key=self.distance)
                yield from self.cut(1 if foe.x_at > self.middle() else -1, "whirl" if len(near) > 1 else random.choice(["slash", "chop"]))
                continue
            targets = [foe for foe in foes if foe.is_ready() and sum(end > time.monotonic() for end in foe.shots) < foe.health]
            if targets:
                foe = min(targets, key=lambda one: self.distance(one) * random.uniform(0.7, 1.3))
                yield from self.shoot(foe)
                continue
            yield

    def cut(self, side, kind):
        reach = 1.25 if kind == "whirl" else 1.0
        seconds = self.weapons.slash(kind, side, on_hit=lambda: None if self.going_home else self.slice(reach))
        yield from self.wait(max(0.35, seconds or 0))

    def shoot(self, foe, power=1):
        """target follows the creature, so shots arrive also when it moves."""
        self.weapons.aim(lambda: foe.where)
        yield from self.wait(random.uniform(0.12, 0.3) / self.skill)
        if foe not in self.cast: return
        counts = time.monotonic() + 2.5 # In case it never arrives

        def arrives(*_):
            if counts in foe.shots: foe.shots.remove(counts)
            if not self.going_home: self.hit(foe, power, self.pet.energy_color())
        if self.weapons.fire(lambda: foe.where, on_hit=arrives, power=power): foe.shots.append(counts)
        yield from self.wait(random.uniform(0.3, 0.55) / self.skill)

    def dodge(self):
        """Digit keeps moving: a flight to somewhere else, a landing, or a few steps."""
        yield from self.wait(random.uniform(1.2, 3))
        choice = random.random()
        x = random.uniform(self.area.left() + 0.12 * self.area.width(), self.area.right() - 0.12 * self.area.width())
        if choice < 0.6 and self.options().get("flies", True):
            yield from self.go(x, random.uniform(self.area.top() + 0.35 * self.area.height(), self.floor() - 0.8 * self.pet.feet), longest=4)
        elif choice < 0.8:
            yield from self.come_down()
        else:
            x = self.middle() + random.choice([-1, 1]) * random.uniform(0.5, 1.5) * self.pet.feet
            yield from self.go(x, longest=3)

    def throw(self, foe):
        """A creature brings another one into play, if there aren't too many."""
        if len(self.foes()) > self.MOST_FOES or self.going_home or self.is_lost: foe.deleteLater()
        else:
            self.add(foe)
            self.pet.sounds.play("throw")

    def fight(self):
        """The whole battle."""
        portals = self.options().get("portals", 3)
        self.add(Banner(self, f"LEVEL {self.level}"))
        for number, kinds in enumerate(self.cast_waves()):
            if time.monotonic() - self.began > self.BOSS_AFTER: break
            yield from self.wave(kinds, self.tear_open(portals if number else min(2, portals)))
            yield from self.wait(random.uniform(0.6, 1.4))
        yield from self.boss_fight()
        self.mover = None
        yield from self.celebrate()

    def boss_fight(self):
        rift = self.tear_open(1, tall=1.5)[0]
        self.pet.sounds.play("boss")
        self.add(Banner(self, f"VS. {self.boss_kind.title}", "#ff7a9c"))
        yield from self.wait(0.9)
        rift.kick = 1.0
        self.boss = boss = self.add(self.boss_kind(self, rift.x_at, rift.y_at))
        self.weapons.aim(lambda: boss.where)
        self.panic("boss", 0.35)
        yield from self.wait(1.0)
        rift.opens = False
        yield from boss.arrive()
        began = time.monotonic()
        next_attack = began + 2
        while boss.health > 1 and time.monotonic() - began < self.BOSS_SECONDS:
            if self.mover is None: self.mover = self.dodge()
            if time.monotonic() > next_attack:
                yield from boss.attack()
                next_attack = time.monotonic() + random.uniform(3, 5) / self.fury
                continue
            others = [foe for foe in self.foes() if foe is not boss]
            near = [foe for foe in others if self.is_close(foe)]
            if near:
                yield from self.cut(1 if near[0].x_at > self.middle() else -1, "whirl" if len(near) > 1 else "slash")
                continue
            targets = [foe for foe in others if foe.is_ready() and sum(end > time.monotonic() for end in foe.shots) < foe.health]
            if boss.is_ready() and (not targets or random.random() < 0.5): yield from self.shoot(boss)
            elif targets: yield from self.shoot(min(targets, key=self.distance))
            else: yield
        # One big shot ends it
        self.mover = None
        boss.health, boss.shake = 1, 1.0
        self.safe_until = math.inf
        self.weapons.aim(lambda: boss.where)
        self.pet.body.charge_up(1.2)
        self.pet.sounds.play("charge")
        yield from self.wait(1.4)
        ends = []
        self.weapons.fire(lambda: boss.where, on_hit=lambda *_: ends.append(1), power=3)
        yield from self.until(lambda: ends, 3)
        x, y = boss.where
        self.drop(boss)
        self.boss = None
        self.add(Pop(x, y, boss.size_now * 1.2, boss.color, "K.O.!"))
        self.pet.sounds.play("big_shot")
        for color in ("#ffd23f", self.pet.energy_color(), "#ff7a3d", "#7ed957"):
            self.add(Pop(x + random.uniform(-1, 1) * boss.size_now, y + random.uniform(-1, 1) * boss.size_now, boss.size_now * 0.5, color))
            yield from self.wait(0.08)
        for foe in self.foes(): # Without the boss, the others give up
            self.drop(foe)
            self.add(Pop(foe.x_at, foe.y_at, foe.size_now, foe.color))
        while self.armor: self.release(self.armor.pop())

    def parry_chance(self):
        """How well Digit defends itself against an attack of the boss."""
        return min(0.9, 0.7 + 0.02 * min(9, self.level - 1))

    def parry(self, x, y):
        """Something comes for Digit. Mostly the blade is quicker."""
        if random.random() < self.parry_chance():
            yield from self.cut(1 if x > self.middle() else -1, "slash")
            self.add(Pop(x, y, 34, CLICK_COLOR, "PARRIED!"))
            self.pet.sounds.play("hit")
        elif time.monotonic() > self.safe_until:
            self.bumped()

    def thrown_icon(self, toy):
        """The boss throws a piece of its armor. Digit parries it, most of the time."""
        self.armor.remove(toy)
        toy.glow = 1.0
        self.pet.sounds.play("throw")
        toy.fly_to(lambda: (self.middle(), self.heart()), 4.5)
        yield from self.until(lambda: toy.is_near(self.middle(), self.heart(), room=0.55 * self.pet.feet + toy.size_now * 0.3), 1.6)
        if random.random() < self.parry_chance():
            yield from self.cut(1 if toy.x_at > self.middle() else -1, "slash")
            self.add(Pop(toy.x_at, toy.y_at, 34, CLICK_COLOR, "PARRIED!"))
            self.pet.sounds.play("hit")
        elif time.monotonic() > self.safe_until:
            self.bumped()
        self.release(toy)

    def celebrate(self):
        yield from self.until(lambda: not self.loose, 5)
        self.weapons.aim(None)
        self.weapons.put_away()
        yield from self.come_down()
        yield from self.until(lambda: self.weapons.knock is None and self.pet.is_steady(), 4) # The last shot can throw Digit over
        self.act(random.choice(["cheer", "dance"]))
        self.pet.sounds.play("win")
        self.wins += 1
        self.add(Banner(self, f"LEVEL {self.level}!", "#7ed957"))
        self.wear("plaster" if self.hits >= 4 else "medal")
        yield from self.wait(2.4)
        if self.helped: yield from self.fist_bump()
        self.finish(won=True)

    def panic(self, about, chance):
        """Digit sometimes loses its nerve like C-3PO."""
        words = self.pet.banter.panic(about, chance)
        if words: self.pet.say(words[1], words[0])

    def lose(self):
        """Too many bumps. The creatures laugh, and go home. Nothing is lost but Digit's pride."""
        self.mover, self.safe_until = None, math.inf
        self.pet.sounds.play("lose")
        self.pet.body.charge_up(0)
        self.weapons.aim(None)
        self.weapons.put_away()
        for foe in self.foes():
            foe.laughs()
            if foe is self.boss or random.random() < 0.5: self.add(Pop(foe.x_at, foe.y_at - foe.size_now * 0.6, 40, foe.color, "HA HA!"))
        while self.armor: self.release(self.armor.pop())
        yield from self.come_down()
        self.act("sheepish")
        self.panic("doomed", 0.6)
        yield from self.wait(1.6)
        for thing in self.cast:
            if isinstance(thing, Rift): thing.opens = False
        for foe in self.foes():
            foe.pulled = foe.where
            self.pet.sounds.play("blink")
            yield from self.wait(0.12)
        self.boss = None
        self.losses += 1
        self.add(Banner(self, "REMATCH?", "#ffd23f"))
        self.wear("plaster")
        yield from self.until(lambda: not self.loose, 5)
        yield from self.wait(1.6)
        self.finish(won=False)

    def wear(self, kind):
        self.keepsake, self.keepsake_ends = kind, keepsake_until(time.time())
        self.show_keepsake()
        self.last_boss = self.boss_kind.title
        self.pet.save_state()

    def finish(self, won):
        self.pet.mind.had_company()
        print(f"Battle: {'won' if won else 'lost'}. {self.hits} bumps, {self.helped} hits by the user, now level {self.level}")
        self.finished.emit({"won": won, "level": self.level - won, "boss": self.boss_kind.title.title().replace("The ", "the "), "bumps": self.hits, "helped": self.helped, "asked": self.asked})

    def fist_bump(self):
        """Thanks for the help. Digit comes to the mouse and bumps it."""
        mouse = QCursor.pos()
        side, arm = 1 if mouse.x() > self.middle() else -1, 0.31 * self.pet.feet
        if QApplication.screenAt(mouse) is self.screen:
            y = mouse.y() + self.pet.tall / 2 - 0.52 * self.pet.feet
            on_floor = y > self.floor() - self.pet.feet * 0.8
            yield from self.go(mouse.x() - side * arm, None if on_floor else y, longest=7)
        side = 1 if QCursor.pos().x() > self.middle() else -1
        self.pet.direction = side
        self.act(f"fistbump{'left' if side > 0 else 'right'}")
        yield from self.wait(0.75) # The moment of contact in the clip
        self.add(Pop(self.middle() + side * arm, self.pet.y_pos + 0.52 * self.pet.feet, max(24, self.pet.feet * 0.2), CLICK_COLOR, "BUMP!"))
        yield from self.wait(1.3)

    def retreat(self):
        """Everything goes back through the portals, right now."""
        self.pet.body.charge_up(0)
        self.scans, self.mover = 0, None
        for rift in [thing for thing in self.cast if isinstance(thing, Rift)]: rift.opens = False
        for foe in self.foes(): foe.pulled = foe.where
        self.weapons.aim(None)
        self.weapons.put_away()
        for toy in self.toys:
            if toy not in self.loose: self.loose.append(toy)
            toy.leaves = 0
        self.armor = []
        end = time.monotonic() + 1.4
        while time.monotonic() < end and (self.loose or time.monotonic() < end - 0.8):
            self.play_on()
            for toy in self.loose: toy.pull = 14
            yield

    # --- The trophy or scar ---

    def show_keepsake(self):
        """Digit wears a medal or a plaster for the rest of the day."""
        if self.keepsake and time.time() > self.keepsake_ends: self.keepsake = None
        body = self.pet.body
        if body and body.is_ready and self.pet.has_effect("battle"): body.set_keepsake(self.keepsake)
