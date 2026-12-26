"""The lamp in Digit's chest: a warm light that its plant grows in, and that shows the way in dungeons.

It belongs to the robot, not to one feature. Whoever needs it calls pet.lamp.turn(True, "plant") and later
turn(False, "plant"). It stays on for as long as anyone needs it. The page draws it (assets/web-src/lamp.js),
if the character has "lamp" in its effects.json. What it shines on is drawn by whoever turned it on, in color().
"""
import re

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QColor

THING = r"(?:your|the|that) (?:(?:chest|grow|plant|warm|little) )*(?:lamp|light|flashlight)(?: (?:in|on) your chest)?"
ON = re.compile(rf"(?:turn|switch|put) on {THING}|(?:turn|switch) {THING} on|(?:use|show(?: me)?) {THING}|(?:make|give me|give us) (?:some )?light with {THING}|(?:light|lamp) on|lumos", re.IGNORECASE)
OFF = re.compile(rf"(?:turn|switch|put) (?:off|out) {THING}|(?:turn|switch) {THING} off|(?:light|lamp)s? off|nox", re.IGNORECASE)
ANY_LIGHT = re.compile(r"\bthe light\b", re.IGNORECASE) # That can be the one in the user's room


class Lamp(QObject):
    USER_MINUTES = 10

    def __init__(self, pet):
        super().__init__()
        self.pet, self.needed_by, self.shown = pet, set(), False
        self.timer = QTimer(self) # Off again, when the user turned it on
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.turn(False, "user"))

    @property
    def is_there(self): return self.pet.has_effect("lamp")

    @property
    def is_on(self): return bool(self.needed_by)

    def turn(self, on, who):
        """who: a word for what needs the light. Returns whether this character has a lamp."""
        (self.needed_by.add if on else self.needed_by.discard)(who)
        self.show()
        return self.is_there

    def show(self, new_body=False):
        """new_body: the character was just loaded, so its lamp is still off."""
        body = self.pet.body
        if new_body: self.shown = False
        on = self.is_on and self.is_there
        if on == self.shown or not (body and body.is_ready): return
        self.shown = on
        body.set_lamp(on)

    def color(self):
        """Warm, with a touch of Digit's own color."""
        warm, own = QColor(self.pet.body.effects["lamp"].get("color", "#ffd48a") if self.is_there else "#ffd48a"), QColor(self.pet.energy_color())
        return QColor(*(round(a + (b - a) * 0.12) for a, b in zip(warm.getRgb()[:3], own.getRgb()[:3])))

    def answer(self, text, pet_name="Digit"):
        """Returns (what to say, emotion) if the user talks about the lamp, or None."""
        import commands # Here, because it loads most other files
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        on = bool(ON.fullmatch(text))
        if not on and not OFF.fullmatch(text) or ANY_LIGHT.search(text) and not self.is_on or not on and not self.is_on and not re.search(r"\byour\b", text, re.IGNORECASE): return None
        if not self.is_there: return "The lamp is in my robot chest. This body doesn't have one.", "neutral"
        if on:
            if self.pet.is_sleeping: self.pet.wake_up(force=True)
            self.timer.start(self.USER_MINUTES * 60000)
            self.turn(True, "user")
            self.pet.sounds.play("charge")
            return "Lamp on! I use it for my plant, and for dungeons.", "happy"
        was_on = "user" in self.needed_by
        self.timer.stop()
        self.turn(False, "user")
        return ("Lamp off." if not self.is_on else "I still need it right now. Then it goes off." ) if was_on or self.is_on else "It's already off.", "neutral"
