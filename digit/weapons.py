"""Digit's right hand turns into a blade and its left arm into a cannon.

weapons.js draws the arms. This decides where they point, and draws what leaves them: shots, sparks
and confetti, in small windows that clicks go through. Only for characters with "weapons" in their
effects.json. Nothing real is ever hit: the mouse pointer is only watched, never moved.

Positions are Qt's desktop pixels, like pet.x_pos. A target is (x, y), or a function that returns
that, for things that move. battle.py and mischief.py use this too.
"""
import math
import random
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QApplication

import desktop_icons
from mischief import Layer

CHANGE_SECONDS = 0.75 # As in weapons.js
CONTACT = {"slash": 0.55, "chop": 0.58, "fence": 0.7, "whirl": 0.45} # The part of each movement when the blade hits
CONFETTI = ["#ff5d73", "#ffd23f", "#3ddc97", "#63ecff", "#a58bff", "#ffffff"]
# What Digit does with them by itself or when asked: what it says
ROUTINES = {
    "blade": ["Blade out! Please keep your fingers away.", "Shing! I've always wanted to do that."],
    "cannon": ["Cannon ready. Don't worry, it's friendly.", "Pew pew mode is on."],
    "train": ["Watch my moves!", "Training time. The air won't know what hit it."],
    "duel": ["En garde! Bring your pointer over here.", "I challenge your mouse pointer to a duel!"],
    "practice": ["Hold your pointer still. Or don't, I like a challenge.", "Target practice! Move that pointer."],
    "charge": ["Stand back. This one is big.", "Full power! What could go wrong?"],
    "startled": ["What was that?!"],
    "confetti": ["Party time!"],
}


class Shot(Layer):
    """A ball of energy with a tail."""

    def __init__(self, x, y, target, size, speed, color, on_hit):
        super().__init__(on_top=True)
        self.x_at, self.y_at, self.target, self.size_now, self.speed, self.color, self.on_hit = x, y, target, size, speed, QColor(color), on_hit
        self.angle = 0.0
        self.setFixedSize(math.ceil(size * 7), math.ceil(size * 7))
        self.step(0)

    def goal(self):
        return self.target() if callable(self.target) else self.target

    def step(self, seconds):
        """Returns True once it has arrived."""
        x, y = self.goal()
        far, way = math.hypot(x - self.x_at, y - self.y_at), self.speed * seconds
        if far > 1: self.angle = math.degrees(math.atan2(y - self.y_at, x - self.x_at))
        if far <= way: self.x_at, self.y_at = x, y
        elif far: self.x_at, self.y_at = self.x_at + (x - self.x_at) / far * way, self.y_at + (y - self.y_at) / far * way
        self.move(round(self.x_at - self.width() / 2), round(self.y_at - self.height() / 2))
        self.update()
        return seconds > 0 and far <= way

    def draw(self, painter):
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self.angle)
        painter.setPen(Qt.PenStyle.NoPen)
        size = self.size_now
        for long, wide, alpha in ((3.3, 0.62, 70), (2.3, 0.4, 130), (1.4, 0.22, 230)):
            color = QColor(self.color) if alpha < 200 else QColor("#ffffff")
            color.setAlpha(alpha)
            tail = QPainterPath(QPointF(-size * long * random.uniform(0.85, 1), 0))
            tail.quadTo(QPointF(-size * 0.4, -size * wide), QPointF(size * 0.25, 0))
            tail.quadTo(QPointF(-size * 0.4, size * wide), QPointF(-size * long, 0))
            painter.fillPath(tail, color)
        ball = QRadialGradient(QPointF(0, 0), size)
        middle, rim, none = QColor("#ffffff"), QColor(self.color), QColor(self.color)
        rim.setAlpha(190)
        none.setAlpha(0)
        ball.setColorAt(0, middle)
        ball.setColorAt(0.35, middle)
        ball.setColorAt(0.6, rim)
        ball.setColorAt(1, none)
        painter.setBrush(ball)
        painter.drawEllipse(QPointF(0, 0), size, size)


class Burst(Layer):
    """Sparks and a ring of light where something was hit."""
    SECONDS = 0.45

    def __init__(self, x, y, size, color, sparks=14):
        super().__init__(on_top=True)
        self.age, self.color = 0.0, QColor(color)
        self.sparks = [(random.uniform(0, 2 * math.pi), random.uniform(0.45, 1), random.uniform(0.1, 0.24)) for _ in range(sparks)]
        self.setFixedSize(math.ceil(size * 2), math.ceil(size * 2))
        self.move(round(x - size), round(y - size))

    def step(self, seconds):
        self.age += seconds / self.SECONDS
        self.update()
        return self.age >= 1

    def draw(self, painter):
        reach, age = self.width() / 2, min(1, self.age)
        out, light = 1 - (1 - age) ** 3, 1 - age
        painter.translate(reach, reach)
        flash = QRadialGradient(QPointF(0, 0), reach * 0.6)
        for at, alpha in ((0, 1), (0.4, 0.5), (1, 0)):
            color = QColor("#ffffff" if at == 0 else self.color)
            color.setAlphaF(alpha * light ** 2)
            flash.setColorAt(at, color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(flash)
        painter.drawEllipse(QPointF(0, 0), reach * 0.6, reach * 0.6)
        color = QColor(self.color)
        color.setAlphaF(light * 0.8)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, max(1.0, reach * 0.06 * light)))
        painter.drawEllipse(QPointF(0, 0), reach * 0.75 * out, reach * 0.75 * out)
        white = QColor("#ffffff")
        white.setAlphaF(light)
        painter.setPen(QPen(white, max(1.0, reach * 0.045), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for angle, far, long in self.sparks:
            a, b = reach * far * out * 0.95, reach * max(0, far * out * 0.95 - long * light)
            painter.drawLine(QPointF(math.cos(angle) * a, math.sin(angle) * a), QPointF(math.cos(angle) * b, math.sin(angle) * b))


class Confetti(Layer):
    """Paper that shoots up and sails down."""
    SECONDS = 3.6

    def __init__(self, x, y, size, lean=0.0):
        super().__init__(on_top=True)
        self.age, self.size_now = 0.0, size
        self.bits = []
        for _ in range(70):
            angle, speed = math.radians(random.gauss(-90 + lean, 17)), random.uniform(1.1, 2.5) * size
            self.bits.append([0.0, 0.0, math.cos(angle) * speed, math.sin(angle) * speed, random.uniform(0, 360), random.uniform(-400, 400),
                              random.uniform(0.7, 1.3), QColor(random.choice(CONFETTI)), random.uniform(0, 6.3)])
        self.setFixedSize(math.ceil(size * 2.4), math.ceil(size * 2.6))
        self.move(round(x - self.width() / 2), round(y - size * 1.5))

    def step(self, seconds):
        self.age += seconds
        for bit in self.bits:
            slow = math.exp(-seconds * 2.6)
            bit[2] *= slow
            bit[3] = bit[3] * slow + 0.95 * self.size_now * seconds
            bit[0] += (bit[2] + math.sin(self.age * 5 + bit[8]) * 0.12 * self.size_now) * seconds
            bit[1] += bit[3] * seconds
            bit[4] += bit[5] * seconds
        self.update()
        return self.age >= self.SECONDS

    def draw(self, painter):
        painter.translate(self.width() / 2, self.size_now * 1.5)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setOpacity(max(0, min(1, (self.SECONDS - self.age) / 0.8)))
        side = max(3.0, self.size_now * 0.035)
        for x, y, _, _, angle, _, scale, color, start in self.bits:
            painter.save()
            painter.translate(x, y)
            painter.rotate(angle)
            painter.scale(1, max(0.12, abs(math.cos(self.age * 6 + start)))) # Tumbles
            painter.fillRect(QRectF(-side * scale, -side * scale * 0.6, 2 * side * scale, 1.2 * side * scale), color)
            painter.restore()


class Weapons(QObject):
    STEP_MS = 16
    PUT_AWAY_AFTER = 6 # Seconds without a use
    LONGEST = 45 # Seconds that a routine may take
    SURPRISE_EVERY = 480 # Seconds between two frights about a new window, at least

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.out = {"blade": False, "cannon": False}
        self.hold = False # True while something else, such as a battle, is in charge
        self.target = None # Where the cannon points
        self.pointed = None # What the page knows about that
        self.flying = [] # Shots, sparks and confetti
        self.later = [] # (when, what to do)
        self.script = None
        self.knock = None # (began, from, to) while a big shot throws Digit back
        self.last_use = self.last_step = self.began = 0.0
        self.asked = False
        self.last_routine = None
        self.windows = None # How many windows there were at the last look
        self.next_look = self.next_surprise = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.step)

    # --- What the rest of Digit uses ---

    def available(self):
        pet = self.pet
        return pet.has_effect("weapons") and not (pet.is_sleeping or pet.is_dragged or pet.teleport or pet.hide_game.active)

    @property
    def is_active(self):
        """Whether Digit is busy with them, so it doesn't start something else."""
        return self.hold or self.script is not None or self.knock is not None

    @property
    def color(self):
        return self.pet.body.effects["weapons"].get("color", "#63ecff") if self.pet.has_effect("weapons") else "#63ecff"

    def draw(self, name):
        """Turns an arm into the "blade" or "cannon". Returns the seconds until it is ready, or None if it can't."""
        if not self.available(): return None
        self.used()
        if self.out[name]: return 0
        self.out[name] = True
        self.pet.body.set_weapon(name, True)
        self.pet.sounds.play(f"{name}_out")
        return CHANGE_SECONDS

    def put_away(self, name=None):
        for each in [name] if name else list(self.out):
            if not self.out[each]: continue
            self.out[each] = False
            if self.pet.body: self.pet.body.set_weapon(each, False)
            self.pet.sounds.play(f"{each}_in")
            if each == "cannon": self.target = self.pointed = None

    def aim(self, target):
        """Points the cannon at a target and follows it. None lowers it."""
        if target is not None and self.draw("cannon") is None: return False
        self.target = target
        if target is None:
            self.pointed = None
            if self.pet.body: self.pet.body.aim_at(None)
        else:
            self.point()
        return True

    def fire(self, target=None, on_hit=None, power=1.0, shot=True):
        """Shoots at the target, or where the cannon points. on_hit(x, y) runs when the shot arrives.
        With shot=False only the arm moves, and on_hit gets the place of the muzzle at once."""
        target = target if target is not None else self.target
        if target is None or not self.available() or not self.out["cannon"]: return False
        self.used()
        pet, size = self.pet, max(3.0, self.pet.feet * 0.045 * power ** 0.6)

        def leave(at):
            if not at or not pet.body: return
            x, y = pet.x() + at[0], pet.y() + at[1]
            if not shot:
                if on_hit: on_hit(x, y)
                return
            self.add(Shot(x, y, target, size, max(500, 2.6 * pet.feet ** 0.5 * 75) * min(1.3, 0.8 + 0.2 * power), self.color, on_hit))
        pet.body.fire(power, leave)
        pet.sounds.play("big_shot" if power >= 2 else "shot")
        if power >= 2 and pet.is_steady():
            x, _ = target() if callable(target) else target
            self.throw_back(-1 if x > pet.x_pos + pet.wide / 2 else 1)
        return True

    def slash(self, kind="slash", side=0, on_hit=None):
        """Swings the blade: "slash", "chop", "fence" or "whirl". side: -1 left, 1 right, 0 to the front.
        on_hit() runs when it cuts. Returns the seconds the movement takes, or None if it can't."""
        wait = self.draw("blade")
        if wait is None or kind not in self.pet.body.animations: return None
        long = self.pet.body.animations[kind]
        def swing():
            if self.out["blade"] and self.pet.body: self.pet.body.slash(kind, side)
        self.after(wait, swing)
        self.after(wait + max(0, CONTACT[kind] * long - 0.1), lambda: self.pet.sounds.play("slash"))
        if on_hit: self.after(wait + CONTACT[kind] * long, on_hit)
        self.last_use = time.monotonic() + wait + long
        return wait + long

    def startle(self, target):
        """Jumps, spins around and aims."""
        pet = self.pet
        if not self.available() or not pet.is_steady() or not pet.act_out("startled"): return False
        self.after(0.45, lambda: self.aim(target))
        return True

    def burst(self, x, y, size=80, color=None):
        self.add(Burst(x, y, size, color or self.color))
        self.pet.sounds.play("hit")

    def end_now(self):
        """Everything is gone at once."""
        self.timer.stop()
        for window in self.flying:
            window.close()
            window.deleteLater()
        self.flying, self.later = [], []
        self.script = self.knock = None
        self.hold = False
        self.aim(None)
        self.put_away()

    # --- Each step ---

    def used(self):
        self.last_use = time.monotonic()
        if not self.timer.isActive():
            self.last_step = self.last_use
            self.timer.start(self.STEP_MS)

    def after(self, seconds, action):
        self.used()
        self.later.append((time.monotonic() + seconds, action))

    def add(self, window):
        self.used()
        self.flying.append(window)
        window.show()

    def point(self):
        if self.target is None or not self.pet.body: return
        x, y = self.target() if callable(self.target) else self.target
        place = round(x - self.pet.x()), round(y - self.pet.y())
        if place != self.pointed:
            self.pointed = place
            self.pet.body.aim_at(place)

    def step(self):
        try:
            now = time.monotonic()
            seconds, self.last_step = min(0.05, now - self.last_step), now
            if any(self.out.values()) and not self.available():
                self.end_now()
                return
            for item in [item for item in self.later if item[0] <= now]:
                self.later.remove(item)
                item[1]()
            for window in list(self.flying):
                if window.step(seconds):
                    self.flying.remove(window)
                    if isinstance(window, Shot):
                        self.burst(window.x_at, window.y_at, window.size_now * 4.5)
                        if window.on_hit: window.on_hit(window.x_at, window.y_at)
                    window.close()
                    window.deleteLater()
            if self.knock: self.fly_back(now)
            self.point()
            if self.script:
                if now - self.began > self.LONGEST or not self.available(): self.stop()
                else:
                    try: next(self.script)
                    except StopIteration: self.stop()
            elif not self.hold and not self.pet.mischief.is_active and any(self.out.values()) and now - self.last_use > self.PUT_AWAY_AFTER:
                self.put_away()
            if not (self.flying or self.later or self.script or self.knock or any(self.out.values())): self.timer.stop()
        except Exception as e:
            print(f"Weapons Error: {type(e).__name__}: {e}")
            self.end_now()

    def throw_back(self, side):
        """A strong shot throws Digit through the air, onto its behind."""
        pet = self.pet
        if not pet.act_out("knockback"): return
        pet.forget_way()
        pet.is_walking = False
        area, room = pet.current_screen().geometry(), pet.side_room(pet.current_screen())
        goal = max(area.left() + room, min(area.right() - room, pet.x_pos + pet.wide / 2 + side * 0.95 * pet.feet)) - pet.wide / 2
        self.knock = time.monotonic(), pet.x_pos, goal
        self.aim(None)

    def fly_back(self, now):
        began, start, goal = self.knock
        part = min(1, (now - began) / 0.52) # While it is in the air
        self.pet.x_pos = start + (goal - start) * (1 - (1 - part) ** 1.6)
        if part >= 1 or self.pet.is_dragged: self.knock = None

    # --- What Digit does with them by itself, and when the user asks ---

    def start(self, name="any", asked=False):
        """Returns "" if Digit starts, or else why it can't."""
        pet = self.pet
        if not pet.has_effect("weapons"): return "This body has no gadgets in its arms."
        if self.is_active or pet.mischief.is_active: return "One thing at a time!"
        if not self.available() or not pet.is_steady() or pet.wrap: return "I can't do that one right now."
        if name == "any":
            choices = ["train", "practice", "charge", "startled"] + (["duel"] if self.pointer_is_near() else [])
            name = random.choice([c for c in choices if c != self.last_routine])
        self.last_routine = name
        pet.forget_way()
        pet.is_walking = False
        pet.pause_timer.stop()
        self.asked, self.began = asked, time.monotonic()
        self.script = getattr(self, f"do_{name}")()
        self.used()
        print(f"Weapons: {name}")
        return ""

    def stop(self):
        """Ends the routine. The hands come back."""
        self.script = None
        self.aim(None)
        self.put_away()

    def look_for_surprises(self):
        """Now and then, a window that pops up scares Digit. Only counts windows, and never reads what is in them."""
        now = time.monotonic()
        if now < self.next_look: return
        self.next_look = now + 1
        playfulness = self.pet.mischief.playfulness()
        if not playfulness or not self.pet.has_effect("weapons"): return
        before, windows = self.windows, desktop_icons.windows_above()
        self.windows = windows
        if before is None or len(windows) <= len(before) or now < self.next_surprise or self.pet.is_busy(): return
        new = [w for w in windows if w not in before and w[2] - w[0] > 250 and w[3] - w[1] > 150]
        if not new or random.random() > 0.5 * playfulness: return
        middle = (new[0][0] + new[0][2]) / 2, (new[0][1] + new[0][3]) / 2
        place = next((p for p in self.pet.places() if p.contains(*middle)), None)
        if not place or place.screen is not self.pet.current_screen(): return
        self.next_surprise = now + self.SURPRISE_EVERY
        if self.start("startled") == "": self.script = self.do_startled(place.to_scaled(*middle))

    def middle(self):
        return self.pet.x_pos + self.pet.wide / 2, self.pet.y_pos + 0.42 * self.pet.feet

    def pointer(self):
        at = QCursor.pos()
        return at.x(), at.y()

    def pointer_is_near(self):
        x, y = self.pointer()
        return QApplication.screenAt(QCursor.pos()) is self.pet.current_screen() and abs(x - self.middle()[0]) < 4 * self.pet.feet and abs(y - self.middle()[1]) < 1.2 * self.pet.feet

    def wait(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end: yield

    def swing(self, kind, side=0, on_hit=None):
        yield from self.wait(self.slash(kind, side, on_hit) or 0)

    def free_side(self):
        """The side of the screen with more room."""
        return 1 if self.middle()[0] < self.pet.current_screen().geometry().center().x() else -1

    def do_blade(self):
        yield from self.wait(self.draw("blade") or 0)
        yield from self.wait(0.5)
        yield from self.swing("slash", self.free_side())
        yield from self.wait(3)

    def do_cannon(self):
        x, y = self.middle()
        side = self.free_side()
        self.aim((x + side * 900, y - 120))
        yield from self.wait(1.6)
        yield from self.shoot_past(side)
        self.aim((x + side * 600, y - 500))
        yield from self.wait(2.5)

    def shoot_past(self, side, power=1):
        """A shot at nothing, which ends at the edge of the screen."""
        area, (x, y) = self.pet.current_screen().geometry(), self.middle()
        end = (area.right() - 25 if side > 0 else area.left() + 25, max(area.top() + 30, y - random.uniform(0.1, 0.6) * self.pet.feet))
        self.aim(end)
        yield from self.wait(0.4)
        self.fire(end, power=power)

    def do_train(self):
        yield from self.wait(self.draw("blade") or 0)
        side = random.choice([-1, 1])
        kinds = ["slash", "chop", "fence"]
        random.shuffle(kinds)
        for kind in kinds:
            yield from self.swing(kind, side)
            yield from self.wait(random.uniform(0.1, 0.5))
            side = -side
        yield from self.swing("whirl")
        yield from self.wait(0.6)

    def do_duel(self):
        """Fences with the mouse pointer when it comes close. The real pointer isn't touched."""
        pet = self.pet
        yield from self.wait(self.draw("blade") or 0)
        end, last, clashes = time.monotonic() + (30 if self.asked else 16), self.pointer(), 0
        still_since = time.monotonic()
        while time.monotonic() < end and time.monotonic() - still_since < 9:
            now, (x, y), (mx, my) = time.monotonic(), self.pointer(), self.middle()
            if math.hypot(x - last[0], y - last[1]) > 12: last, still_since = (x, y), now
            if QApplication.screenAt(QCursor.pos()) is not pet.current_screen() or not pet.is_steady():
                yield
                continue
            side = 1 if x > mx else -1
            if abs(x - mx) < 0.62 * pet.feet and abs(y - my) < 0.7 * pet.feet:
                pet.forget_way()
                pet.is_walking = False
                kind = random.choice(["slash", "slash", "chop", "fence"])
                def clash():
                    px, py = self.pointer()
                    if abs(px - self.middle()[0]) < 0.85 * pet.feet and abs(py - self.middle()[1]) < 0.85 * pet.feet:
                        self.burst(px, py, max(18, 0.2 * pet.feet), "#ffd98a")
                yield from self.swing(kind, side, clash)
                clashes += 1
                yield from self.wait(random.uniform(0.05, 0.5))
            elif abs(x - mx) > 0.6 * pet.feet and abs(y - my) < 1.5 * pet.feet and pet.walk_goal is None and now - still_since < 3:
                if pet.walk_to(x - side * 0.4 * pet.feet):
                    pet.goes_round = False
                    pet.direction = side
                    pet.pace = 1.5
            yield
        pet.forget_way()
        pet.is_walking = False
        yield from self.swing("whirl")
        if self.asked: pet.say(random.choice([f"{clashes} hits! Same time tomorrow?", "A worthy opponent."]) if clashes else "Scared? I'd be too.", "happy")

    def do_practice(self):
        """Shoots at the mouse pointer. A pointer that moves away in time isn't hit."""
        pet = self.pet
        self.aim(self.pointer)
        yield from self.wait(1.3)
        shots, hits = random.randint(5, 7), []
        for _ in range(shots):
            at = self.pointer()
            def arrived(x, y):
                px, py = self.pointer()
                if math.hypot(px - x, py - y) < 45:
                    hits.append(1)
                    self.burst(px, py, max(30, 0.35 * pet.feet), "#ffd98a")
            self.fire(at, arrived)
            yield from self.wait(random.uniform(0.7, 1.4))
        yield from self.wait(0.8)
        if self.asked: pet.say(f"{len(hits)} out of {shots}. " + ("Bullseye!" if len(hits) > shots * 0.7 else "You're quick!" if len(hits) < shots * 0.35 else "Not bad."), "happy")
        if not hits: self.stop(); pet.act_out("sheepish")

    def do_charge(self):
        """Gathers energy for a shot that is too big for a small robot."""
        pet, area, (x, y) = self.pet, self.pet.current_screen().geometry(), self.middle()
        side = self.free_side()
        end = (area.right() - 30 if side > 0 else area.left() + 30, max(area.top() + 40, y - random.uniform(0.3, 1.2) * pet.feet))
        self.aim(end)
        yield from self.wait(1)
        pet.body.charge_up(1.5)
        pet.sounds.play("charge")
        yield from self.wait(1.8)
        self.fire(end, lambda x, y: self.burst(x, y, max(60, 0.9 * pet.feet)), power=3)
        yield from self.wait(1.2)
        self.put_away()
        yield from self.wait(2)

    def do_startled(self, target=None):
        pet, (x, y) = self.pet, self.middle()
        target = target or (x + self.free_side() * random.uniform(300, 900), y - random.uniform(-50, 400))
        self.startle(target)
        yield from self.wait(random.uniform(2.6, 3.6))
        # False alarm
        self.aim(None)
        self.put_away()
        yield from self.wait(0.5)
        pet.act_out("sheepish")
        yield from self.wait(2.4)

    def do_confetti(self):
        pet = self.pet
        side = self.free_side()
        def up():
            x, y = self.middle()
            return x + side * 90, y - 700
        self.aim(up)
        yield from self.wait(0.95)
        self.fire(up, lambda x, y: self.add(Confetti(x, y, max(70, 1.1 * pet.feet), side * 8)), shot=False)
        yield from self.wait(1.6)
        self.stop()
        pet.act_out("cheer")

    def celebrate(self):
        """The user won a game."""
        self.after(1.2, lambda: self.start("confetti"))
