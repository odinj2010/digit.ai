"""Digit's body as a 3D character (.vrm file), drawn by a small transparent web page."""
import json
import time
from pathlib import Path

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QPoint, Qt, QUrl, pyqtSignal
from PyQt6.QtWebEngineCore import (QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestJob,
                                   QWebEngineUrlScheme, QWebEngineUrlSchemeHandler)
from PyQt6.QtWebEngineWidgets import QWebEngineView

import bodies
import colors
from paths import ASSETS, CHARACTERS

SCHEME = b"digit"
FLOOR_MARGIN = 12 # Pixels in the window below the character's feet, without jets

# Chromium needs to know the scheme before the QApplication exists
_scheme = QWebEngineUrlScheme(SCHEME)
_scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
_scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme | QWebEngineUrlScheme.Flag.CorsEnabled
                 | QWebEngineUrlScheme.Flag.FetchApiAllowed)
QWebEngineUrlScheme.registerScheme(_scheme)


class _Files(QWebEngineUrlSchemeHandler):
    """Gives the page its own files, the chosen character and the animations, and nothing else."""
    TYPES = {".html": b"text/html", ".js": b"text/javascript"}

    def __init__(self, parent):
        super().__init__(parent)
        self.files = {"index.html": ASSETS / "web/index.html", "viewer.js": ASSETS / "web/viewer.js"}

    def requestStarted(self, job):
        path = self.files.get(job.requestUrl().path().lstrip("/"))
        try:
            content = path.read_bytes()
        except (AttributeError, OSError):
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        buffer = QBuffer(job)
        buffer.setData(QByteArray(content))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(self.TYPES.get(path.suffix, b"application/octet-stream"), buffer)


class _Page(QWebEnginePage):
    reported = pyqtSignal(dict)

    def javaScriptConsoleMessage(self, level, message, line, source):
        if message.startswith("DIGIT:"):
            self.reported.emit(json.loads(message[6:]))
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            print(f"Character page: {message} ({source}:{line})")
            if "WebGL context" in message and "Error creating" in message:
                self.reported.emit({"event": "error", "message": "The graphics driver can't draw 3D characters."})


class VrmBody(QWebEngineView):
    loaded = pyqtSignal(dict)
    failed = pyqtSignal(str)
    played = pyqtSignal(str) # The name of an animation that starts

    def __init__(self, parent=None, texture_size=512, fps=30, gpu="low-power"):
        super().__init__(parent)
        # The window handles the mouse, as it did with the sprites
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAcceptDrops(False)
        self.is_ready = False
        self.over_character = False
        self.walk_share = 0.0 # How much of a step the character shows: -1 to the left, 1 to the right
        self._waiting = None
        self._loads = 0
        self._asking = False
        self._held = False
        self._falling = False
        self._thrown = 0, 0
        self._scanning = 0
        self._watching = None
        self._type_speed = None
        self.is_seated = False
        self.effects = {} # From the character's own effects.json, with the user's colors in them
        self._own_effects = self._next_effects = {} # As they are in the file
        self._worn = ({}, None) # The colors and the number for the next character
        self.animations = {} # Names, and how many seconds each takes

        self._profile = QWebEngineProfile(self) # Keeps nothing on disk
        self._files = _Files(self._profile)
        self._profile.installUrlSchemeHandler(SCHEME, self._files)
        page = _Page(self._profile, self)
        page.setBackgroundColor(Qt.GlobalColor.transparent)
        page.reported.connect(self._on_event)
        page.renderProcessTerminated.connect(lambda *_: self._on_crash())
        self.setPage(page)
        self.load(QUrl(f"digit://app/index.html?floor={FLOOR_MARGIN}&texture={texture_size}&fps={fps}&gpu={gpu}"))

    def _on_event(self, event):
        kind = event.pop("event")
        if kind == "ready":
            self.is_ready = True
            if self._waiting:
                self.load_character(*self._waiting)
        elif kind == "loaded":
            self._own_effects = self._next_effects
            self.effects = colors.dress(self._own_effects, *self._worn)
            self.animations = event["animations"]
            self.loaded.emit(event)
        elif kind == "error":
            self.failed.emit(event["message"])
        else:
            print(event.get("message", event))

    def _on_crash(self):
        """The drawing process can die, for example when memory runs out."""
        self.is_ready = self.over_character = self._asking = False
        self.failed.emit("The character stopped, possibly because memory ran out.")

    def _call(self, name, *args, answer=None):
        if not self.is_ready: return
        script = f"digit.{name}({', '.join(json.dumps(a) for a in args)})"
        if answer:
            self.page().runJavaScript(script, answer)
        else:
            self.page().runJavaScript(script + "; 0")

    def load_character(self, character, picked=None, number=None):
        """Shows a .vrm file, with the .vrma animations in the "animations" folder next to it,
        those of the body it is like, or the shared ones if it has none. picked and number: what the user chose for it, see colors.py."""
        if not self.is_ready:
            self._waiting = character, picked, number
            return
        self._worn = picked or {}, number
        animations = bodies.files(character, "animations", ".vrma") or {path.stem: path for path in sorted((CHARACTERS / "animations").glob("*.vrma"))}
        self._next_effects = self._read_effects(character)
        self._loads += 1 # A new address each time, so nothing old is reused
        key = f"character-{self._loads}.vrm"
        self._files.files[key] = Path(character)
        urls = {}
        for name, path in animations.items():
            address = f"animation-{self._loads}-{len(urls)}.vrma"
            self._files.files[address] = path
            urls[name] = f"digit://app/{address}"
        number_url = None
        if "number" in self._next_effects:
            address = f"number-{self._loads}.glb"
            self._files.files[address] = Path(character).with_name(Path(self._next_effects["number"].get("file", "number.glb")).name)
            number_url = f"digit://app/{address}"
        self._call("load", f"digit://app/{key}", urls, colors.dress(self._next_effects, *self._worn), number_url)

    def dress(self, picked, number, by_piece=False):
        """Other colors, or another number on the chest, for the character on the screen. by_piece: the
        colors run over the body from the feet to the head."""
        self.effects = colors.dress(self._own_effects, picked, number)
        if "colors" in self.effects or "number" in self.effects: self._call("dress", self.effects, by_piece)

    @staticmethod
    def _read_effects(character):
        """Effects that belong to this character only, such as {"jets": {...}, "scorch": {...}}."""
        try:
            effects = bodies.read_effects(character)
            for name, needed in (("jets", ("length", "width")), ("scorch", ("feet",)), ("blast", ("reach", "width")), ("portal", ("height", "width")), ("hover", ("height",)), ("scan", ("length", "up"))):
                if name in effects and not all(isinstance(effects[name].get(key), (int, float)) for key in needed):
                    raise ValueError(f'"{name}" needs numbers for {" and ".join(needed)}')
            return effects
        except (OSError, ValueError, AttributeError, TypeError) as e:
            print(f"Effects skipped ({character}): {e}")
            return {}

    def floor_margin(self, height):
        """Pixels the window needs below the feet of a character of this height."""
        jets = self.effects.get("jets")
        return max(FLOOR_MARGIN, round(height * jets["length"])) if jets else FLOOR_MARGIN

    def set_floor_margin(self, pixels):
        self._call("setFloorMargin", pixels)

    def set_falling(self, pixels, hover=None):
        """pixels: how far below the feet the ground is, or None after landing.
        hover: None while falling, or the direction it hovers in: -1, 0 or 1."""
        if pixels is None and not self._falling: return
        self._falling = pixels is not None
        self._call("setFalling", pixels, hover)

    def set_thrown(self, lean, push):
        """lean: radians to the right in which it flies after a throw. push: how hard its jets burn, 0 to 1."""
        thrown = round(lean, 2), round(push, 2)
        if thrown == self._thrown: return
        self._thrown = thrown
        self._call("setThrown", *thrown)

    def set_scanning(self, direction):
        """Turns the scanning beam on to the left (-1) or right (1), or off (0)."""
        if direction != self._scanning and self.is_ready:
            self._scanning = direction
            self._call("setScanning", direction)

    def set_watching(self, direction):
        """Looks to the left (-1), right (1) or up (0) at what the user types, or at the mouse again (None)."""
        if direction != self._watching and self.is_ready:
            self._watching = direction
            self._call("setWatching", direction)

    def type_along(self, speed):
        """Types in the air, if the character has a "type" animation. 1 is its normal speed,
        0 holds the hands still, None stops."""
        if speed != self._type_speed and self.is_ready:
            self._type_speed = speed
            self._call("typeAlong", speed)

    def dance_to(self, name, beats=8, period=0.5, wait=0):
        """Dances an animation with so many beats to music, until dance_to(None). period: seconds per beat.
        wait: seconds until a beat on which the animation begins, or began if it is negative."""
        self._call("danceTo", name, beats, period, round(wait, 4))

    def mirror(self, place):
        """Copies the mouse with the whole body. place: (x, y) from -1 to 1, right and up on the screen, or None to stop."""
        self._call("mirror", *(place or (None, None)))

    def set_seated(self, seated):
        """Sits down and stays there, if the character has a "rest" animation. Walking or moves go on as usual meanwhile."""
        seated = seated and "rest" in self.animations
        if seated != self.is_seated and self.is_ready:
            self.is_seated = seated
            self._call("setSeated", seated)

    def set_mood(self, name, talking=False):
        self._call("setMood", name)
        self._call("setTalking", talking)

    def set_walking(self, direction, pixels_per_second=0):
        self._call("setWalking", direction, pixels_per_second)

    def go_through(self, phase, seconds=0):
        """The way through a portal behind the character: "turn" its back, walk "in", be "gone",
        and walk "out" of another one. None is the normal place."""
        self._call("goThrough", phase, seconds)

    def set_cloak(self, state):
        """"gone" makes the character invisible, "outline" freezes it as a faint outline, and None
        ends that. Without "cloak" in its effects.json, the character only keeps still."""
        self._call("setCloak", state)

    def set_weapon(self, name, out):
        """Turns the right hand into a "blade", or the left one into a "cannon", and back. See weapons.py."""
        self._call("setWeapon", name, out)

    def aim_at(self, place):
        """Points the cannon at (x, y) in this window, which may be outside of it. None lowers it."""
        self._call("aimAt", *(place or (None, None)))

    def charge_up(self, seconds):
        self._call("chargeUp", seconds)

    def fire(self, power, answer):
        """Recoil and muzzle flash. answer gets [x, y] of the muzzle in this window."""
        self._call("fire", power, answer=answer)

    def slash(self, name, side):
        self._call("slash", name, side)

    def strike(self, pose):
        """Strikes one of the character's poses and holds it until None ends it. See photo.py."""
        self._call("strike", pose)

    def shoot(self, look, height, answer):
        """A picture of the character alone, as a data address. look: its background, or None."""
        self._call("shoot", look, height, answer=answer)

    def film(self, look, height, seconds, answer):
        """The next picture of a clip, in which this many seconds have passed. end_shoot() ends the clip."""
        self._call("film", look, height, seconds, answer=answer)

    def end_shoot(self):
        self._call("endShoot")

    def set_keepsake(self, kind):
        """What the character wears after a battle: "medal", "plaster" or None."""
        self._call("setKeepsake", kind)

    def set_movie(self, name, on):
        """name: "palm" with 0 to 2, "eyes" or "code" with True or False, "plant" with "head", "hands" or False,
        "plantLook" with Life.look(), or "can" with "left", "right" or False. See movies.py and plant.py."""
        self._call("setMovie", name, on)

    def set_lamp(self, on):
        """The lamp in the chest. Use pet.lamp instead, because more than one thing can need it."""
        self._call("setLamp", bool(on))

    def palm(self, answer):
        """answer gets [x, y] of the glowing palm in this window."""
        self._call("palm", answer=answer)

    def stand_back(self, size, lean=0.0, lift=0.0):
        """Draws the character smaller, with its feet in the same place, because it is far back in its lair.
        lean: how much more it turns away from the viewer while it walks, in radians. lift: pixels above the floor, for a jump."""
        self._call("standBack", round(size, 4), round(lean, 3), round(lift, 1))

    def set_room(self, spec):
        """What draw_shell() and draw_thing() draw, or None afterwards. See lair_room.py."""
        self._call("setRoom", spec)

    def draw_shell(self, ratio, answer):
        """answer gets a picture of the empty room as a data address."""
        self._call("drawShell", ratio, answer=answer)

    def draw_thing(self, name, ratio, answer):
        """answer gets {"box": [left, top, width, height], "url"} of one thing in the room, or None."""
        self._call("drawThing", name, ratio, answer=answer)

    def set_held(self, held):
        if held != self._held and self.is_ready:
            self._held = held
            self._call("setHeld", held)

    def play(self, name):
        """Plays an animation once, for example "wave"."""
        self._call("play", name)
        if self.is_ready and name in self.animations: self.played.emit(name)

    def follow_mouse(self, position: QPoint):
        """Looks at the mouse, and updates over_character and walk_share for the next check."""
        if self._asking and time.monotonic() - self._asked_at < 5 or not self.is_ready: return
        self._asking, self._asked_at = True, time.monotonic() # An answer can get lost, so it asks again after a while

        def answered(result):
            self._asking = False
            self.over_character, self.walk_share = (bool(result[0]), float(result[1])) if result else (False, 0.0)
        point = self.mapFromGlobal(position)
        self._call("pointer", point.x(), point.y(), answer=answered)

    def stats(self, answer):
        self._call("stats", answer=lambda text: answer(json.loads(text) if text else {}))

    def shut_down(self):
        """The page has to go before its profile does."""
        self.is_ready = False
        page = self.page()
        self.setPage(None)
        page.deleteLater()
