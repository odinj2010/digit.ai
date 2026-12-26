"""The noises Digit makes besides talking: jets, portals, the blade, the cannon and so on.

They belong to the character, like its movements: each one is a .wav file in the "sounds" folder
next to the .vrm. A character without that folder is silent, and a missing file is no error.
The robot's sounds are made by digit-robot/source/sounds.py, so nobody else has rights to them.

Everything here runs in the window's thread. Qt plays the sounds, not PyAudio, which the voice and
the microphone use from threads of their own.
"""
import os
import time
import wave

os.environ.setdefault("QT_MEDIA_BACKEND", "windows" if os.name == "nt" else "ffmpeg") # Qt's own, which needs less memory

from PyQt6.QtCore import QObject, QTimer, QUrl

try:
    from PyQt6.QtMultimedia import QMediaDevices, QSoundEffect
except ImportError as e:
    print(f"Sound Warning: sounds are off ({e}).")
    QMediaDevices = QSoundEffect = None

import bodies
import typing_sense

DEFAULT_VOLUME = 50
WHILE_TALKING = 0.4 # Quieter, so the words can be understood
STEP_MS = 40

# Names of animations, and the sounds that go with them
MOVES = {"land": "land", "headspin": "spin", "powerdown": "powerdown", "powerup": "powerup", "cheer": "cheer",
         "startled": "startled", "fistbumpleft": "fistbump", "fistbumpright": "fistbump"}


class Sounds(QObject):
    def __init__(self, pet, is_speaking):
        super().__init__(pet)
        self.pet, self.is_speaking = pet, is_speaking
        self.files, self.effects = {}, {}
        self.last = {} # When each sound began
        self.last_at = 0.0 # When any of them could be heard
        self.wanted, self.heard = {}, {} # How loud each sound that goes on should be, and is
        self.full_screen, self.next_look = False, 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(STEP_MS)
        self.timer.timeout.connect(self.step)
        if QMediaDevices:
            self.devices = QMediaDevices(self)
            self.output = self.output_now()
            self.devices.audioOutputsChanged.connect(self.check_output)

    def use(self, character):
        """The sounds of this .vrm file, or none."""
        self.forget()
        self.files = bodies.files(character, "sounds", ".wav") if character else {}

    @staticmethod
    def output_now():
        return bytes(QMediaDevices.defaultAudioOutput().id())

    def check_output(self):
        """A sound stays with the output it was loaded for, so another default output needs new ones.
        Windows also sends this signal when a sound starts, and then nothing has changed."""
        output = self.output_now()
        if output != self.output:
            self.output = output
            self.forget()

    def forget(self):
        self.timer.stop()
        for effect in self.effects.values():
            effect.stop()
            effect.deleteLater()
        self.effects, self.wanted, self.heard = {}, {}, {}

    def volume(self, even_if_listening=False):
        """0 to 1."""
        config = self.pet.config
        if config.get("muted") or self.listens_for_user() and not even_if_listening: return 0.0
        now = time.monotonic()
        if now > self.next_look: # Not during a game, a film or a presentation
            self.full_screen, self.next_look = typing_sense.is_full_screen(), now + 2
        if self.full_screen: return 0.0
        loud = (config.get("sound_volume", DEFAULT_VOLUME) / 100) ** 1.5 # So the middle sounds like half
        return loud * (WHILE_TALKING if self.is_speaking() else 1)

    def listens_for_user(self):
        """The microphone is on because the user asked. In Open Mic it is nearly always on, and
        hearing.py's voice filter skips these sounds."""
        thread = self.pet.audio_thread
        return self.pet.is_called or bool(thread and thread.isRunning() and not self.pet.open_mic_active)

    def effect(self, name):
        if QSoundEffect is None or name not in self.files: return None
        if name not in self.effects:
            effect = self.effects[name] = QSoundEffect(self)
            effect.setSource(QUrl.fromLocalFile(str(self.files[name].resolve())))
        return self.effects[name]

    def play(self, name, loud=1.0, gap=0.06, even_if_listening=False):
        """Plays a sound once. gap: seconds before the same one may start again."""
        now = time.monotonic()
        if name not in self.files or now - self.last.get(name, -99) < gap: return
        volume = min(1.0, self.volume(even_if_listening) * loud)
        if volume <= 0: return
        self.last[name] = self.last_at = now
        effect = self.effect(name)
        if effect is None: return
        effect.setVolume(volume)
        effect.play()

    def can_hear(self, name):
        """Whether play() would make a sound now."""
        return name in self.files and QSoundEffect is not None and self.volume() > 0

    def play_as_voice(self, name):
        """Plays a sound that stands for words, as loud as the voice. Returns how many seconds it takes, or 0 if it can't be heard."""
        config, effect = self.pet.config, self.effect(name)
        volume = (config.get("voice_volume", 100) / 100) ** 1.5
        if effect is None or config.get("muted") or self.listens_for_user() or volume <= 0: return 0
        self.last_at = time.monotonic()
        effect.setVolume(min(1.0, volume))
        effect.play()
        with wave.open(str(self.files[name]), "rb") as file: return file.getnframes() / file.getframerate()

    def try_out(self, volume):
        """For the settings: one sound at this volume."""
        effect = self.effect("startled")
        if effect is None or volume <= 0: return
        effect.setVolume((volume / 100) ** 1.5)
        effect.play()

    def play_move(self, animation):
        if animation in MOVES: self.play(MOVES[animation], gap=0.4)

    def hold(self, name, loud):
        """Keeps a sound going at this loudness, 0 to 1. It swells and fades by itself."""
        if name not in self.files or self.wanted.get(name, 0) == loud: return
        self.wanted[name] = loud
        if not self.timer.isActive(): self.timer.start()

    def step(self):
        volume = self.volume()
        for name, wanted in list(self.wanted.items()):
            now = self.heard.get(name, 0.0)
            goal = wanted * volume
            now += max(-0.12, min(0.12, goal - now))
            self.heard[name] = now
            if now > 0: self.last_at = time.monotonic()
            effect = self.effect(name)
            if effect is None: continue
            effect.setVolume(now)
            if now > 0 and not effect.isPlaying():
                effect.setLoopCount(-2) # Until it is stopped
                effect.play()
            elif now <= 0:
                effect.stop()
                if not wanted: del self.wanted[name]
        if not self.wanted: self.timer.stop()
