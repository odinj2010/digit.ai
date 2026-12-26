"""Photo mode: Digit strikes a pose, and the user saves a picture or a short clip of it.

Pictures show only Digit in front of a made-up background, drawn by web-src/studio.js. The desktop is
in one only if the user chooses that, each time again, and then nothing is saved before they have seen
the picture and said so. Files stay on this computer. Nothing here sends anything.

The poses belong to the character ("poses" in its effects.json). One without them uses SHARED_POSES,
which every character has the movements for.
"""
import base64
import io
import os
import queue
import random
import re
import subprocess
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QBuffer, QIODevice, QMimeData, QObject, QPointF, QRect, QSize, QStandardPaths, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QImage, QPixmap, QRadialGradient
from PyQt6.QtWidgets import QApplication, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import psutil

import commands
import printscreen
from mischief import Layer

PICTURE_HEIGHT = 1500 # Pixels. The width is four fifths of that
CLIP_HEIGHT = 900
CLIP_SECONDS = 5
CLIP_FPS = 30
DESKTOP_FPS = 20
DESKTOP_WIDTH = 1280 # Of a clip, at most
CLIP_NEEDS = 300_000_000 # Bytes of free memory. It really takes about 170 MB
POSE_AFTER = 1.7 # Seconds until every pose stands
QUICK_POSE = 0.7 # The same for the poses that Print Screen waits for
SHOW_POSE = 5 # Seconds that Digit holds a pose just for show

TITLES = {"peace": "Peace", "hero": "Superhero", "blade": "Blade", "cannon": "Cannon", "fly": "Flying", "portal": "Portal", "all": "Everything at once",
          "wave": "Waving", "cheer": "Cheering", "think": "Thinking", "dance": "Dancing"}
QUICK = ("peace", "hero", "cheer") # Those that need no gadgets first
SHARED_POSES = {"wave": {"animation": "wave", "face": "excited", "loop": True}, "cheer": {"animation": "cheer", "face": "excited", "loop": True},
                "think": {"animation": "think", "loop": True}, "dance": {"animation": "dance", "face": "excited", "loop": True}}
LOOKS = {
    "Night sky": {"colors": ["#0b1230", "#1c2f66", "#0d1330"], "glow": "#4fa8ff66", "sparkles": 90, "floor": "#05070f"},
    "Sunset": {"colors": ["#3b2a6b", "#d9577a", "#ffb56b"], "glow": "#fff0c066", "floor": "#5a2350"},
    "Blue sky": {"colors": ["#5fb4ff", "#bfe6ff", "#eaf7ff"], "glow": "#ffffff99", "floor": "#7fb7dd"},
    "White": {"colors": ["#ffffff", "#eef2f7"], "glow": "#ffffffff", "shadow": 0.35},
}
NO_LOOK = "See-through (for stickers)"
NEAR, WHOLE = "My desktop, around Digit", "My whole screen"
DESKTOP = (NEAR, WHOLE)

LINES = ["How's this?", "My good side. They're all good sides.", "Hold on, let me flex a servo."]
CHEESE = ["Say cheese!", "Make me famous.", "Ready for my close-up."]

# --- What the user can say ---

POSE_WORDS = {
    "all": r"(?:everything|all your (?:gadgets|weapons|gear|stuff))(?: (?:out|on|at once))?|full gear|(?:the |your )?(?:blade|sword) and (?:the |your )?(?:cannon|blaster)",
    "blade": r"(?:the |a |your )?(?:blade|sword)(?: out)?", "cannon": r"(?:the |a |your )?(?:cannon|blaster)(?: out)?|mega ?man",
    "fly": r"flying|hovering|in the air|(?:your )?jets(?: on)?", "portal": r"(?:(?:in|out|of|coming|stepping)+ )*(?:front of )?(?:a |the |your )?portal",
    "peace": r"(?:a |the )?peace(?: sign)?|two fingers", "hero": r"(?:a )?super ?hero|(?:a )?hero", "wave": r"waving", "cheer": r"cheering", "dance": r"dancing", "think": r"thinking",
}
LOOK_WORDS = {"Night sky": r"(?:the |a )?(?:night(?: sky)?|stars|space)", "Sunset": r"(?:a |the )?sunset", "Blue sky": r"(?:a |the )?(?:blue )?sky", "White": r"(?:a )?white(?: background)?",
              NO_LOOK: r"(?:no|without a|a? ?see[- ]through|a? ?transparent) background|see[- ]through|transparent",
              WHOLE: r"(?:my |the )?(?:whole |entire |full )?screen", NEAR: r"(?:my |the )?(?:desktop|wallpaper|taskbar)(?: (?:in it|too|behind you|in the background))?"}
OF_YOU = r"(?: of (?:you|yourself|digit))?"
MORE = r"(?P<more>(?: .+)?)"
AGAIN = r"(?: (?:some|a|an|another|one more|one))?(?: (?:quick|short|nice|cool|good|epic|little|funny|new))*"
PHOTO = re.compile(rf"(?:take|snap|shoot|make|get|grab)(?: me)?{AGAIN} (?:photos?|photographs?|pictures?|pics?|selfies?|snapshots?){OF_YOU}{MORE}|(?:photo|picture|selfie) time", re.IGNORECASE)
CLIP = re.compile(rf"(?:record|film|shoot|make|take)(?: me)?{AGAIN} (?:videos?|clips?|video clips?|movie clips?){OF_YOU}{MORE}|(?:record|film) yourself(?P<more2>(?: .+)?)", re.IGNORECASE)
POSE = re.compile(rf"(?:strike|do|make|show me|give me|hold){AGAIN} poses?{MORE}|pose(?P<more2>(?: .+)?)", re.IGNORECASE)
OPEN = re.compile(r"(?:(?:open|start|show(?: me)?|go to|turn on)(?: up)? )?(?:the |your )?photo ?(?:mode|booth|studio)", re.IGNORECASE)
JOINING = re.compile(r"\b(?:with|in|on|at|as|like|and|while|you're|you are|doing|for (?:me|the camera|a (?:photo|picture)|my friends)|(?:(?:a|the) )?background|holding|using|please|again|out of|front(?: of)?)\b|[,\s]+", re.IGNORECASE)


# "Photo with your blade", without "take a"
SHORT = re.compile(rf"(?:(?:a|an|another|one more)\s+)?(?P<what>photo|picture|pic|selfie|snapshot|clip|video)(?P<more>{OF_YOU} .+)", re.IGNORECASE)


def find_photo(text, pet_name):
    """Returns (what, pose, look) if the user asks for photo mode, or None. what: "photo", "clip", "pose" or "open"."""
    text = commands._strip_politeness(text.replace("’", "'"), pet_name)
    if OPEN.fullmatch(text): return "open", None, None
    short = SHORT.fullmatch(text)
    if short: text = f"take a {short['what']}{short['more']}"
    for what, pattern in (("photo", PHOTO), ("clip", CLIP), ("pose", POSE)):
        match = pattern.fullmatch(text)
        if not match: continue
        rest, pose, look = match.groupdict().get("more") or match.groupdict().get("more2") or "", None, None
        for name, words in POSE_WORDS.items():
            found = re.search(rf"\b(?:{words})\b", rest, re.IGNORECASE)
            if found:
                pose, rest = name, rest[:found.start()] + rest[found.end():]
                break
        for name, words in LOOK_WORDS.items():
            found = re.search(rf"(?:\b|(?<=\s))(?:of )?(?:{words})\b", rest, re.IGNORECASE)
            if found:
                look, rest = name, rest[:found.start()] + rest[found.end():]
                break
        # "Take a picture of my cat" is about something else
        return (what, pose, look) if not JOINING.sub("", rest) else None
    return None


def folder():
    """Where pictures go: Pictures\\Digit, unless Windows keeps that folder in OneDrive, which would upload them."""
    pictures = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation) or Path.home())
    clouds = [Path(os.environ[name]) for name in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(name)]
    if any(pictures.is_relative_to(cloud) for cloud in clouds): return Path.home() / "Digit Photos"
    return pictures / "Digit"


def save(data, ending):
    """Writes the file and returns where it is."""
    place = folder()
    place.mkdir(parents=True, exist_ok=True)
    name = time.strftime("Digit %Y-%m-%d %H.%M.%S")
    path = place / f"{name}{ending}"
    number = 2
    while path.exists():
        path = place / f"{name} ({number}){ending}"
        number += 1
    part = path.with_name(path.name + ".part") # So a full disk can't leave half a picture
    try:
        part.write_bytes(data)
        part.rename(path)
    except OSError:
        part.unlink(missing_ok=True)
        raise
    return path


class Work(QThread):
    """Runs something slow outside of the window's thread."""
    done = pyqtSignal(object)

    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        try: self.done.emit(self.work())
        except Exception as e: self.done.emit(e)


class ClipMaker(QThread):
    """Turns pictures into an .mp4 (H.264), which phones, chats and browsers can play. Keeps the finished clip in memory.

    add() takes a data address or a QImage. At most a few pictures wait here, so memory stays small.
    """
    done = pyqtSignal(object) # The clip, or an exception

    def __init__(self, fps):
        super().__init__()
        self.fps, self.waiting, self.cancelled = fps, queue.Queue(4), False
        self.preview = [] # Small .jpg files, to play in the photo window

    def has_room(self): return not self.waiting.full()
    def add(self, picture, times=1): self.waiting.put((picture, times))
    def finish(self): self.waiting.put(None)

    def cancel(self):
        self.cancelled = True
        while not self.waiting.empty():
            try: self.waiting.get_nowait()
            except queue.Empty: break
        self.waiting.put(None)

    def run(self):
        try: self.done.emit(self.make())
        except Exception as e: self.done.emit(e)
        while self.isRunning(): # add() must never wait for a thread that gave up
            try:
                if self.waiting.get(timeout=0.5) is None: break
            except queue.Empty: break

    def make(self):
        import av # Slow to load, and only needed here
        import numpy as np
        file, number, count = io.BytesIO(), 0, 0
        with av.open(file, "w", format="mp4") as clip:
            stream = None
            while (item := self.waiting.get()) is not None:
                picture, times = item
                image = QImage.fromData(base64.b64decode(picture.split(",", 1)[1])) if isinstance(picture, str) else picture
                image = image.convertToFormat(QImage.Format.Format_RGB888)
                if stream is None:
                    wide, tall = image.width() // 2 * 2, image.height() // 2 * 2 # The format needs even numbers
                    stream = clip.add_stream("libx264", rate=self.fps, options={"crf": "19", "preset": "veryfast", "profile": "high", "rc-lookahead": "10"})
                    stream.width, stream.height, stream.pix_fmt = wide, tall, "yuv420p"
                    stream.codec_context.thread_count = 2
                    for name in ("color_primaries", "color_trc", "colorspace", "color_range"): setattr(stream.codec_context, name, 1) # Or some players show other colors
                pixels = np.frombuffer(image.constBits().asstring(image.sizeInBytes()), np.uint8).reshape(image.height(), image.bytesPerLine())[:tall, :wide * 3].reshape(tall, wide, 3)
                frame = av.VideoFrame.from_ndarray(np.ascontiguousarray(pixels), "rgb24").reformat(format="yuv420p", dst_colorspace="ITU709", dst_color_range="MPEG")
                for _ in range(times):
                    frame.pts, frame.time_base = number, stream.codec_context.time_base
                    number += 1
                    for packet in stream.encode(frame): clip.mux(packet)
                if count % 2 == 0: self.preview.append(small_jpg(image))
                count += 1
            if self.cancelled or stream is None: return None
            for packet in stream.encode(): clip.mux(packet)
        return file.getvalue()


PREVIEW = QSize(340, 425)

def small_jpg(image):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.scaled(PREVIEW, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(buffer, "JPG", 85)
    return bytes(buffer.data())


class Flash(Layer):
    """One soft camera flash around Digit, after the picture was taken."""
    IN, OUT = 0.07, 0.5

    def __init__(self, x, y, size):
        super().__init__(on_top=True)
        self.age = 0.0
        self.setFixedSize(round(2 * size), round(2 * size))
        self.move(round(x - size), round(y - size))

    def step(self, seconds):
        self.age += min(0.05, seconds)
        self.update()
        return self.age >= self.IN + self.OUT

    def draw(self, painter):
        light = min(1, self.age / self.IN) if self.age < self.IN else max(0, 1 - (self.age - self.IN) / self.OUT) ** 2
        middle = QPointF(self.width() / 2, self.height() / 2)
        glow = QRadialGradient(middle, self.width() / 2)
        for at, alpha in ((0, 0.85), (0.35, 0.6), (0.7, 0.18), (1, 0)): glow.setColorAt(at, QColor(255, 255, 255, round(255 * alpha * light)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(middle, self.width() / 2, self.height() / 2)


class PhotoMode(QObject):
    key_pressed = pyqtSignal() # Print Screen, from the thread that waits for it
    picture_taken = pyqtSignal()

    STEP_MS = 16

    def __init__(self, pet, start_thread):
        super().__init__(pet)
        self.pet, self.start_thread = pet, start_thread
        self.window = None
        self.script = None # What is going on, as a generator that yields once per step
        self.pose = None # Its name, while Digit holds one
        self.pose_ends = 0.0
        self.last_pose = None
        self.flashes = []
        self.clip = None
        self.last_step = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.step)
        self.print_screen = printscreen.PrintScreen(self.key_pressed.emit, self.picture_taken.emit)
        self.key_pressed.connect(self.answer_key)
        self.picture_taken.connect(self.flash)

    # --- What the rest of Digit uses ---

    @property
    def is_active(self):
        return self.script is not None or self.pose is not None

    def apply(self, config):
        if config.get("pose_for_print_screen", True): self.print_screen.start()
        else: self.print_screen.stop()

    def shut_down(self):
        self.print_screen.stop()
        self.stop()

    def answer(self, text, pet_name):
        """Does what the user asks for, and returns what to say about it. None if it is about something else."""
        asked = find_photo(text, pet_name)
        if asked is None: return None
        what, pose, look = asked
        if what == "open":
            self.open()
            return "Photo mode! Pick a pose. I'll do the hard part."
        problem = self.why_not()
        if problem: return problem
        if pose and pose not in self.poses(): return "I can't do that one with this body."
        if what == "pose":
            self.begin(self.show(pose or self.pick()))
            return random.choice(LINES)
        window = self.open(pose, look)
        if look in DESKTOP: return "This one shows your desktop. Check the preview first, then press the button."
        window.shoot(what == "clip")
        return random.choice(CHEESE)

    def open(self, pose=None, look=None):
        if self.window is None: self.window = PhotoWindow(self)
        self.window.present(pose, look)
        return self.window

    # --- Poses ---

    def poses(self):
        """The poses of the character on screen."""
        pet = self.pet
        if not (pet.body and pet.label.isHidden()): return {}
        poses = pet.body.effects.get("poses") or SHARED_POSES
        return {name: pose for name, pose in poses.items() if pose.get("animation") in pet.body.animations}

    def pick(self, quick=False):
        """A pose that isn't the last one."""
        names = [name for name in self.poses() if not quick or name in QUICK] or list(self.poses())
        return random.choice([name for name in names if name != self.last_pose] or names)

    def why_not(self):
        """What to say if there can't be a pose now, or ""."""
        pet = self.pet
        if not self.poses(): return "I need my 3D body for that."
        if (self.script or pet.battle.is_active or pet.mischief.is_active or pet.weapons.is_active or pet.hide_game.active or pet.is_dragged): return "I'm a little busy. Ask me again in a moment!"
        return ""

    def strike(self, name, seconds, still=True):
        """Poses for this long. Digit has to stand still. still: doesn't blink, for a picture."""
        pet, pose = self.pet, self.poses()[name]
        pet.forget_way()
        pet.is_walking = False
        pet.weapons.put_away()
        pet.weapons.hold = True
        pet.move_timer.start(round(seconds * 1000)) # Digit stays where it is
        pet.body.strike({**pose, "still": still})
        for gadget, sound in (("cannon", "cannon_out"), ("blade", "blade_out"), ("portal", "portal_open")):
            if pose.get(gadget): pet.sounds.play(sound, 0.7)
        self.pose = self.last_pose = name
        self.pose_ends = time.monotonic() + seconds
        self.wake()

    def relax(self):
        """The end of a pose."""
        if self.pose is None: return
        pose = self.poses().get(self.pose, {})
        self.pose = None
        if self.pet.body: self.pet.body.strike(None)
        self.pet.weapons.hold = False
        self.pet.move_timer.start(400) # Until it stands normally again
        for gadget, sound in (("cannon", "cannon_in"), ("portal", "portal_close")):
            if pose.get(gadget): self.pet.sounds.play(sound, 0.7)

    def flash(self):
        """Only once there really is a picture."""
        pet = self.pet
        pet.sounds.play("shutter")
        if pet.is_sleeping or not pet.isVisible() or pet.hide_game.holds: return
        flash = Flash(pet.x_pos + pet.wide / 2, pet.y_pos + 0.5 * pet.feet, max(60, 1.5 * pet.feet))
        self.flashes.append(flash)
        flash.show()
        self.wake()

    # --- Print Screen ---

    def answer_key(self):
        """The screenshot waits for this answer, so it has to be quick."""
        pet = self.pet
        can = not self.is_active and not self.why_not() and not pet.is_sleeping and pet.is_steady() and not pet.plays_chess()
        if not can:
            self.print_screen.answer(0)
            return
        self.strike(self.pick(quick=True), QUICK_POSE + 3)
        self.print_screen.answer(QUICK_POSE)

    # --- Each step ---

    def wake(self):
        if not self.timer.isActive():
            self.last_step = time.monotonic()
            self.timer.start(self.STEP_MS)

    def begin(self, script):
        self.script = script
        self.wake()

    def stop(self):
        self.script = None
        if self.clip:
            self.clip.cancel()
            self.clip = None
        if self.pet.body: self.pet.body.end_shoot()
        self.relax()

    def step(self):
        now = time.monotonic()
        seconds, self.last_step = now - self.last_step, now
        for flash in list(self.flashes):
            if flash.step(seconds):
                self.flashes.remove(flash)
                flash.close()
                flash.deleteLater()
        try:
            if self.is_active and (self.pet.is_dragged or self.pet.is_sleeping or not self.poses()):
                self.stop()
                if self.window: self.window.fail("I couldn't finish that one. Try again?")
            if self.script: next(self.script)
        except StopIteration:
            self.script = None
        except Exception as e:
            print(f"Photo Error: {type(e).__name__}: {e}")
            self.stop()
            if self.window: self.window.fail("That didn't work, sorry.")
        if self.pose and now > self.pose_ends: self.relax()
        if not (self.script or self.pose or self.flashes): self.timer.stop()

    @staticmethod
    def wait(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end: yield

    @staticmethod
    def until(test, seconds, problem):
        end = time.monotonic() + seconds
        while not test():
            if time.monotonic() > end: raise TimeoutError(problem)
            yield

    def stand_still(self):
        """Comes down from the air, or finishes a movement."""
        pet = self.pet
        if pet.is_sleeping: pet.wake_up(force=True)
        pet.forget_way()
        pet.is_walking = False
        if pet.hover_timer.isActive(): pet.stop_hovering()
        yield from self.until(pet.is_steady, 12, "Digit doesn't stand still")

    def show(self, name):
        yield from self.stand_still()
        self.strike(name, SHOW_POSE)

    def ask_page(self, ask):
        """Waits for a picture from the page. ask(answer) requests it."""
        got = []
        ask(got.append)
        yield from self.until(lambda: got, 20, "no picture came")
        if not isinstance(got[0], str) or not got[0].startswith("data:image/"): raise RuntimeError("the page made no picture")
        return got[0]

    def work(self, action):
        """Waits for something slow in a thread of its own."""
        got = []
        thread = Work(action)
        thread.done.connect(got.append)
        self.start_thread(thread)
        yield from self.until(lambda: got, 60, "it took too long")
        if isinstance(got[0], Exception): raise got[0]
        return got[0]

    def picture(self, name, look):
        """A picture of Digit alone, which is saved right away."""
        yield from self.stand_still()
        self.strike(name, POSE_AFTER + 2.5)
        yield from self.wait(POSE_AFTER)
        address = yield from self.ask_page(lambda answer: self.pet.body.shoot(LOOKS.get(look), PICTURE_HEIGHT, answer))
        self.pet.body.end_shoot()
        self.flash()
        kind, data = address.split(",", 1)
        data = base64.b64decode(data)
        path = yield from self.work(lambda: save(data, ".png" if "png" in kind else ".jpg"))
        self.window.show_result(QImage.fromData(data), path)

    def film(self, name, look):
        """A clip of Digit alone. Digit moves as fast as the pictures can be made, and the clip has the right speed."""
        yield from self.stand_still()
        body, pictures = self.pet.body, CLIP_SECONDS * CLIP_FPS
        clip = self.clip = ClipMaker(CLIP_FPS)
        got = []
        clip.done.connect(got.append)
        self.start_thread(clip)
        self.strike(name, 60, still=False)
        for number in range(pictures):
            clip.add((yield from self.ask_page(lambda answer: body.film(LOOKS.get(look), CLIP_HEIGHT, 1 / CLIP_FPS, answer))))
            self.window.show_progress((number + 1) / pictures)
            yield from self.until(lambda: clip.has_room() or got, 20, "the clip got stuck")
            if got: break
        body.end_shoot()
        self.relax()
        yield from self.finish_clip(clip, got, saves=True)

    def finish_clip(self, clip, got, saves):
        clip.finish()
        yield from self.until(lambda: got, 60, "the clip got stuck")
        self.clip = None
        if isinstance(got[0], Exception) or not got[0]: raise got[0] or RuntimeError("the clip is empty")
        self.flash()
        path = (yield from self.work(lambda: save(got[0], ".mp4"))) if saves else None
        self.window.show_result(clip.preview, path, got[0], ".mp4")

    # --- With the desktop ---

    def area(self, look):
        """The part of Digit's screen that the picture shows."""
        pet, screen = self.pet, self.pet.current_screen().geometry()
        if look == WHOLE: return screen
        wide = min(screen.width(), max(720, round(4.4 * pet.feet)))
        tall = min(screen.height(), round(wide * 10 / 16))
        left = round(pet.x_pos + pet.wide / 2 - wide / 2)
        return QRect(max(screen.left(), min(screen.right() + 1 - wide, left)), max(screen.top(), min(screen.bottom() + 1 - tall, round(pet.y_pos + pet.feet + 60 - tall))), wide, tall)

    def grab(self, area):
        screen = self.pet.current_screen()
        at = area.topLeft() - screen.geometry().topLeft()
        return screen.grabWindow(0, at.x(), at.y(), area.width(), area.height()).toImage()

    def look_first(self, look):
        """What such a picture would show right now. It is only shown, and forgotten."""
        self.pet.chat_bubble.hide()
        yield from self.wait(0.3) # The photo window has just gone out of the way
        self.window.show_desktop(self.grab(self.area(look)))

    def desktop_picture(self, name, look):
        yield from self.stand_still()
        self.pet.chat_bubble.hide()
        self.strike(name, POSE_AFTER + 2)
        yield from self.wait(POSE_AFTER)
        image = self.grab(self.area(look))
        self.flash()
        yield from self.wait(0.7)
        def pack():
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            image.save(buffer, "PNG")
            return bytes(buffer.data())
        data = yield from self.work(pack)
        self.window.show_result(image, None, data, ".png")

    def desktop_film(self, name, look):
        yield from self.stand_still()
        self.pet.chat_bubble.hide()
        area = self.area(look)
        clip = self.clip = ClipMaker(DESKTOP_FPS)
        got = []
        clip.done.connect(got.append)
        self.start_thread(clip)
        yield from self.wait(0.3)
        self.strike(name, CLIP_SECONDS + 0.5, still=False)
        began, sent = time.monotonic(), 0
        while (passed := time.monotonic() - began) < CLIP_SECONDS and not got:
            due = int(passed * DESKTOP_FPS) + 1
            if due > sent and clip.has_room():
                image = self.grab(area)
                if image.width() > DESKTOP_WIDTH: image = image.scaledToWidth(DESKTOP_WIDTH, Qt.TransformationMode.SmoothTransformation)
                clip.add(image, due - sent) # A slow computer shows some pictures longer
                sent = due
            yield
        yield from self.finish_clip(clip, got, saves=False)


class PhotoWindow(QDialog):
    """Pose, background, and the last picture."""

    def __init__(self, mode):
        super().__init__(mode.pet)
        self.mode = mode
        self.setWindowTitle("Photo mode")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint) # Like Digit, which would be in front of it
        self.path = self.data = None # The last picture: where it is, or what it is while it isn't saved
        self.ending = ""
        self.image = None
        self.frames = []
        self.clean_look = next(iter(LOOKS))
        self.player = QTimer(self)
        self.player.timeout.connect(self.play)

        self.preview = QLabel()
        self.preview.setFixedSize(PREVIEW)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("background: #11182b; color: #cfe3ff; border-radius: 10px; padding: 0;")
        self.pose = QComboBox()
        self.look = QComboBox()
        self.look.addItems([*LOOKS, NO_LOOK, *DESKTOP])
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setMinimumHeight(self.fontMetrics().lineSpacing() * 6)
        self.note.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.photo_button, self.clip_button = QPushButton("📷 Take a picture"), QPushButton(f"🎬 Record a clip ({CLIP_SECONDS} seconds)")
        self.keep_button, self.drop_button = QPushButton("Save it"), QPushButton("Throw it away")
        self.folder_button, self.copy_button = QPushButton("Show in folder"), QPushButton("Copy")
        for button, action in ((self.photo_button, lambda: self.shoot(False)), (self.clip_button, lambda: self.shoot(True)), (self.keep_button, self.keep),
                               (self.drop_button, self.drop), (self.folder_button, self.show_folder), (self.copy_button, self.copy)):
            button.clicked.connect(action)
            button.setAutoDefault(False)

        form = QFormLayout()
        form.addRow("Pose:", self.pose)
        form.addRow("Background:", self.look)
        side = QVBoxLayout()
        side.addLayout(form)
        side.addWidget(self.photo_button)
        side.addWidget(self.clip_button)
        side.addSpacing(8)
        side.addWidget(self.note)
        side.addStretch()
        for pair in ((self.keep_button, self.drop_button), (self.folder_button, self.copy_button)):
            row = QHBoxLayout()
            for button in pair: row.addWidget(button)
            side.addLayout(row)
        panel = QWidget()
        panel.setLayout(side)
        panel.setFixedWidth(300)
        layout = QHBoxLayout(self)
        layout.addWidget(self.preview)
        layout.addWidget(panel)
        self.look.currentTextChanged.connect(self.look_changed)

    # --- Showing ---

    def present(self, pose=None, look=None):
        poses = self.mode.poses()
        now = pose or self.pose.currentData()
        self.pose.clear()
        self.pose.addItem("Surprise me", "")
        for name in poses: self.pose.addItem(TITLES.get(name, name.capitalize()), name)
        self.pose.setCurrentIndex(max(0, self.pose.findData(now)))
        self.forget()
        self.tell("Pictures show just Digit, and are saved on this computer. Nothing is uploaded.")
        self.preview.setText("Your picture will show up here.")
        look = look or self.clean_look
        self.appear()
        if look != self.look.currentText(): self.look.setCurrentText(look)
        elif look in DESKTOP: self.look_changed(look)
        self.activateWindow()

    def appear(self):
        """Comes up beside Digit, not over it."""
        if self.isVisible(): return
        pet, area = self.mode.pet, self.mode.pet.current_screen().availableGeometry()
        self.adjustSize()
        middle = pet.x_pos + pet.wide / 2
        gap = round(0.7 * pet.feet) + 20
        x = middle + gap if middle < area.center().x() else middle - gap - self.width()
        self.move(round(max(area.left(), min(area.right() - self.width(), x))), max(area.top(), area.bottom() - self.height() - 60))
        self.show()

    def tell(self, text):
        self.note.setText(text)
        busy, unsaved, saved = self.mode.script is not None, self.data is not None, self.path is not None
        for button, shows in ((self.keep_button, unsaved), (self.drop_button, unsaved), (self.folder_button, saved), (self.copy_button, saved)): button.setVisible(shows)
        for thing in (self.photo_button, self.pose, self.look): thing.setEnabled(not busy and not unsaved)
        self.clip_button.setEnabled(not busy and not unsaved and self.look.currentText() != NO_LOOK)
        self.clip_button.setToolTip("Clips need a background." if self.look.currentText() == NO_LOOK else "")

    def show_picture(self, image):
        self.preview.setPixmap(QPixmap.fromImage(image.scaled(PREVIEW * self.devicePixelRatioF(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
        self.preview.pixmap().setDevicePixelRatio(self.devicePixelRatioF())

    def forget(self):
        """Lets go of the last picture. One that wasn't saved is gone."""
        self.player.stop()
        self.frames, self.image, self.data, self.path = [], None, None, None
        self.preview.clear()

    def play(self):
        self.frames.append(self.frames.pop(0))
        self.preview.setPixmap(QPixmap.fromImage(QImage.fromData(self.frames[0])))

    # --- Taking pictures ---

    def look_changed(self, look):
        self.forget()
        if look not in DESKTOP:
            self.clean_look = look
            self.preview.setText("Your picture will show up here.")
            self.tell("Pictures show just Digit, and are saved on this computer. Nothing is uploaded.")
            return
        if self.mode.why_not():
            self.fail(self.mode.why_not())
            return
        self.tell("One moment, let me look what it would show...")
        self.hide() # Or it would be in the picture
        self.mode.begin(self.mode.look_first(look))
        self.tell(self.note.text())

    def show_desktop(self, image):
        self.mode.script = None
        self.show_picture(image)
        self.appear()
        self.tell("⚠️ Everything you see here would be in the picture, also open windows and messages. Close what is private first. "
                  "You see the result before anything is saved, and only this one picture or clip shows your desktop.")

    def shoot(self, is_clip):
        problem = self.mode.why_not()
        if problem:
            self.tell(problem)
            return
        if is_clip and psutil.virtual_memory().available < CLIP_NEEDS:
            self.tell("The computer's memory is nearly full, and a clip needs some. Close a program or two and try again.")
            return
        look = self.look.currentText()
        if is_clip and look == NO_LOOK: look = self.clean_look = next(iter(LOOKS))
        self.forget()
        self.preview.setText("Say cheese...")
        name = self.pose.currentData() or self.mode.pick()
        with_desktop = look in DESKTOP
        if with_desktop: self.hide()
        mode = self.mode
        mode.begin({(False, False): mode.picture, (False, True): mode.film, (True, False): mode.desktop_picture, (True, True): mode.desktop_film}[with_desktop, is_clip](name, look))
        self.tell("Filming..." if is_clip else "Digit is posing...")

    def show_progress(self, share):
        self.preview.setText(f"Filming... {share:.0%}")

    def show_result(self, result, path, data=None, ending=""):
        """result: the picture, or small pictures to play. path is None until the user saves it."""
        self.mode.script = None
        self.forget()
        self.path = path
        self.data, self.ending = (None, "") if path else (data, ending)
        if isinstance(result, list):
            self.frames = result
            if result:
                self.play()
                self.player.start(round(2000 / (CLIP_FPS if path else DESKTOP_FPS)))
        else:
            self.image = result if path else None
            self.show_picture(result)
        self.appear()
        if path: self.tell(f"Saved: {path}")
        else: self.tell("⚠️ This one shows your desktop. Look closely before you save it. It isn't saved yet.")

    def fail(self, text):
        self.forget()
        self.preview.setText("🤖")
        self.appear()
        self.tell(text)

    # --- Afterwards ---

    def keep(self):
        data, ending = self.data, self.ending
        def saving():
            try:
                path = yield from self.mode.work(lambda: save(data, ending))
            except OSError as e:
                self.mode.script = None
                self.tell(f"I couldn't save it: {e.strerror or e}")
                return
            self.mode.script = None
            self.path, self.data = path, None
            self.back_to_clean()
            self.tell(f"Saved: {path}")
        self.mode.begin(saving())
        self.tell("Saving...")
        self.keep_button.setEnabled(False)
        QTimer.singleShot(1500, lambda: self.keep_button.setEnabled(True))

    def drop(self):
        self.forget()
        self.back_to_clean()
        self.preview.setText("Gone. Nothing was saved.")
        self.tell("Gone. Nothing was saved.")

    def back_to_clean(self):
        """The desktop is only for one picture."""
        self.look.blockSignals(True)
        self.look.setCurrentText(self.clean_look)
        self.look.blockSignals(False)

    def show_folder(self):
        if sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{self.path}"')
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path.parent)))

    def copy(self):
        """For a chat or an e-mail: the file, and the picture itself."""
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(self.path))])
        if self.image is not None: data.setImageData(self.image)
        QApplication.clipboard().setMimeData(data)
        self.tell("Copied. Paste it wherever you like.")

    def reject(self):
        """Escape and the window's X both end here."""
        if self.mode.script: self.mode.stop()
        self.forget()
        self.back_to_clean()
        super().reject()
