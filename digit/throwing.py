"""Digit flies on when the user throws it: when the mouse is fast at the moment it lets go.

A slow release drops Digit as before. A throw keeps the mouse's speed and direction, and gravity brings
Digit down. A character with jets brakes its way down with them. After a really fast throw it lights
them at once and shoots off, before it slows down and lands. Left and right go round as always, and
only the lowest floor and the highest ceiling stop it.
"""
import math
import time
from collections import deque

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtWidgets import QApplication

import screens

LOOK_BACK = 0.1   # The mouse's speed over the last seconds counts, so that stopping first is no throw
THROW_FROM = 450  # Speeds are in scaled pixels per second
JETS_FROM = 1900
JET_SPEED = (2600, 4200) # Slowest and fastest while the jets burn
BURN_SECONDS = (0.5, 1.4)
FASTEST_THROW = 5000
GRAVITY = 2000
CALM_SPEED = 420  # Slower than this, a flight turns into a landing
BOUNCE_FROM = 420
STEP_MS = 15      # Smoother than Digit's other movements, because it is so fast
LONGEST_STEP = 0.05 # Seconds. After a hiccup Digit goes on from where it was
MOST_SECONDS = 12


class Throw(QObject):
    """Follows the mouse while it holds Digit, then moves Digit until the flight is over."""

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.trail = deque(maxlen=60) # (seconds, x, y) of the mouse, in real pixels
        self.vx = self.vy = 0.0
        self.y = 0.0          # Like pet.y_pos, but exact
        self.burns = 0.0      # Seconds of full power that are left
        self.has_jets = self.is_lit = False
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.step)

    @property
    def is_active(self):
        return self.timer.isActive()

    # --- The mouse ---

    def grab(self):
        self.end()
        self.trail.clear()

    def follow(self, point, stamp):
        """The mouse holds Digit and is at this point. stamp: the event's time in milliseconds, or 0."""
        screen = QApplication.screenAt(point)
        if screen is None: return
        place = screens.arrange([screen])[0] # Scaled pixels jump from screen to screen
        self.trail.append((stamp / 1000 or time.monotonic(), *place.to_real(point.x(), point.y())))

    def speed(self, stamp):
        """The mouse's speed right now, in scaled pixels per second."""
        now = stamp / 1000 or time.monotonic()
        recent = [spot for spot in self.trail if 0 <= now - spot[0] <= LOOK_BACK]
        if len(recent) < 2: return 0, 0
        seconds = max(0.03, now - recent[0][0]) * self.pet.place().scale
        vx, vy = ((recent[-1][i] - recent[0][i]) / seconds for i in (1, 2))
        shrink = min(1, FASTEST_THROW / max(1, math.hypot(vx, vy)))
        return vx * shrink, vy * shrink

    # --- The flight ---

    def release(self, stamp=0):
        """Returns False if the mouse was too slow for a throw."""
        self.vx, self.vy = self.speed(stamp)
        speed = math.hypot(self.vx, self.vy)
        if speed < THROW_FROM: return False
        pet = self.pet
        self.has_jets = pet.flies_back()
        self.is_lit = self.has_jets and speed >= JETS_FROM
        self.burns = 0
        if self.is_lit:
            power = (speed - JETS_FROM) / (FASTEST_THROW - JETS_FROM)
            self.burns = BURN_SECONDS[0] + power * (BURN_SECONDS[1] - BURN_SECONDS[0])
            self.top_speed = JET_SPEED[0] + power * (JET_SPEED[1] - JET_SPEED[0])
        self.y = float(pet.y_pos)
        self.started = self.last_step = time.monotonic()
        pet.is_falling = True
        self.timer.start(STEP_MS)
        pet.raise_() # In front of the taskbar
        return True

    def end(self):
        """Something else moves Digit from here on."""
        self.timer.stop()
        self.vx = self.vy = self.burns = 0
        self.is_lit = False

    def step(self):
        now = time.monotonic()
        seconds, self.last_step = min(LONGEST_STEP, now - self.last_step), now
        pet = self.pet
        screen = pet.current_screen()
        ground = pet.standing_y(screen)
        pet.floor = (screen, ground + pet.feet)
        self.change_speed(seconds, ground)
        is_down = self.move_up_or_down(seconds, ground)
        if not is_down: self.move_sideways(seconds)
        pet.hover_y = self.y
        pet.move(round(pet.x_pos), pet.y_pos)
        if pet.wrap: pet.show_other_half() # It has to keep up
        if is_down or now - self.started > MOST_SECONDS: self.finish()

    def change_speed(self, seconds, ground):
        speed = math.hypot(self.vx, self.vy) or 1
        if self.burns > 0: # Full power, straight on
            self.burns -= seconds
            wanted = speed + (self.top_speed - speed) * min(1, 6 * seconds)
            self.vx, self.vy = self.vx * wanted / speed, self.vy * wanted / speed
        elif self.is_lit and speed > CALM_SPEED: # Slows down, and levels out
            self.vx *= math.exp(-2.4 * seconds)
            self.vy *= math.exp(-3.5 * seconds)
            self.stay_off_ground(ground)
        elif self.is_lit: # Comes down on its jets, the slower it gets the more
            self.vx *= math.exp(-2.4 * seconds)
            slowest, fastest = (pixels * 1000 / self.pet.BODY_STEP_MS for pixels in self.pet.JET_SPEED)
            sinks = max(slowest, min(fastest, (ground - self.y) * 2.7)) * max(0, 1 - abs(self.vx) / CALM_SPEED)
            self.vy += (sinks - self.vy) * min(1, 5 * seconds)
            self.stay_off_ground(ground)
        else:
            self.vx *= math.exp(-0.5 * seconds)
            self.vy += GRAVITY * seconds
            if self.has_jets and self.vy > 0: self.is_lit = True # From the highest point on

    def stay_off_ground(self, ground):
        """The jets keep it in the air until it has almost stopped, or it would slide over the floor."""
        if abs(self.vx) > 0.35 * CALM_SPEED and ground - self.y < 0.25 * self.pet.feet: self.vy = min(self.vy, -160)

    def move_up_or_down(self, seconds, ground):
        """Returns True once Digit is on the ground."""
        pet = self.pet
        place, ceiling = pet.place(), pet.current_screen().geometry().top()
        was, self.y = self.y, self.y + self.vy * seconds
        side = screens.UP if self.vy < 0 else screens.DOWN
        goes_on = self.neighbor(side, place) if side == screens.UP or self.burns > 0 else None
        if goes_on:
            x, y = pet.x_pos + pet.wide / 2, self.y + pet.tall / 2
            real_x, real_y = place.to_real(x, y)
            if goes_on.contains(real_x, real_y):
                pet.put_middle(goes_on, real_x, real_y)
                self.y = float(pet.y_pos)
        elif self.vy < 0 and self.y < ceiling:
            self.y = max(self.y, min(was, float(ceiling)))
            self.bump(0.35)
        elif self.vy > 0 and self.y >= ground:
            if was > ground + pet.OUT_OF_PLACE: return True # It was thrown from below the floor. finish() brings it back
            self.y = float(ground)
            if self.is_lit and not self.burns > 0 or self.vy < BOUNCE_FROM and abs(self.vx) < BOUNCE_FROM: return True
            self.bump(0.4)
            self.vy = min(self.vy, -0.35 * abs(self.vx)) # Skips over the floor like a stone over water
            if not self.burns > 0: self.vx *= 0.6
        pet.y_pos = round(self.y)
        return False

    def bump(self, keeps):
        """Bounces off the ceiling or the floor. The jets go out if it flew straight against it."""
        if abs(self.vy) > abs(self.vx): self.burns = 0
        self.vy *= -keeps

    def neighbor(self, side, place):
        """The next screen on that side, if Digit gets there from where it is."""
        pet = self.pet
        if pet.lair.is_open: return None
        x, y = place.to_real(pet.x_pos + pet.wide / 2, self.y + pet.tall / 2)
        along = x if side in (screens.UP, screens.DOWN) else y
        return next((step.place for step in pet.steps_from(place) if step.side == side and step.start <= along < step.end), None)

    def move_sideways(self, seconds):
        pet = self.pet
        pet.x_pos += self.vx * seconds
        if not self.vx: return
        pet.direction = direction = 1 if self.vx > 0 else -1
        if pet.wrap and pet.wrap[2] != direction: pet.wrap = None
        screen = pet.current_screen()
        area, middle = screen.geometry(), pet.x_pos + pet.wide / 2
        beyond = middle - area.right() - 1 if direction > 0 else area.left() - middle
        if beyond < -pet.wide / 2: return
        place, side = pet.place(), screens.RIGHT if direction > 0 else screens.LEFT
        there = self.neighbor(side, place)
        if there:
            if beyond >= 0:
                y = place.to_real(0, self.y + pet.tall / 2)[1]
                pet.put_middle(there, there.left if direction > 0 else there.right, y)
                pet.x_pos += beyond * direction
                self.y = float(pet.y_pos)
        elif pet.lair.is_open or any(step.side == side for step in pet.steps_from(place)): # A wall
            if beyond >= 0:
                pet.x_pos -= beyond * direction
                self.vx *= -0.5
        else:
            if pet.wrap is None or pet.has_wrapped: # Also on the next lap
                pet.wrap, pet.has_wrapped = (place, self.other_end(place, direction), direction), False
            if beyond >= 0:
                pet.slip_round(beyond)
                self.y = float(pet.y_pos)

    def other_end(self, place, direction):
        return screens.far_end(place, screens.LEFT if direction > 0 else screens.RIGHT, self.pet.places())

    def finish(self):
        pet = self.pet
        self.end()
        if pet.is_out_of_place():
            pet.return_speed = 0
            pet.is_falling = False
        elif pet.y_pos >= pet.standing_y(pet.current_screen()): # It lands with the next step
            pet.fall_height = max(pet.fall_height, pet.MIN_BIG_FALL)

    # --- For the others ---

    def next_gate(self):
        """For find_gate(): (screen it leaves, screen it enters, direction, height of the middle at the edge
        in real pixels) if it soon goes round, or None."""
        pet = self.pet
        if not self.is_active or abs(self.vx) < 60 or pet.lair.is_open: return None
        direction = 1 if self.vx > 0 else -1
        place, area = pet.place(), pet.current_screen().geometry()
        side = screens.RIGHT if direction > 0 else screens.LEFT
        if any(step.side == side for step in pet.steps_from(place)): return None
        middle = pet.x_pos + pet.wide / 2
        left = area.right() + 1 - middle if direction > 0 else middle - area.left()
        if left > max(0.55 * pet.feet, 0.5 * abs(self.vx)): return None # A portal takes half a second to open
        if not self.burns > 0 and left > 0.4 * abs(self.vx): return None # Doesn't get that far
        y = self.y + self.vy * left / abs(self.vx)
        y = max(area.top(), min(pet.standing_y(pet.current_screen()), y))
        return place, self.other_end(place, direction), direction, place.to_real(0, y + pet.tall / 2)[1]

    def pose(self):
        """(lean, power): how far it leans to the right in radians, and how hard the jets push, 0 to 1."""
        speed = math.hypot(self.vx, self.vy)
        lean = math.atan2(self.vx, abs(self.vy) if self.vy > 0 else -self.vy) if speed else 0
        return lean * min(1, speed / 1500), min(1, max(0, speed - CALM_SPEED) / JET_SPEED[0]) if self.is_lit else 0
