"""Digit's voice: which ones there are, and what makes them sound like a robot.

Piper turns text into speech on this computer. Then change() raises the pitch and adds a
metallic, even tone. Settings > Audio can change both. sounds.py makes the other noises.
"""
import atexit
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from queue import Queue

import numpy as np
from RealtimeTTS import PiperEngine, PiperVoice

import paths

FOLDER = paths.MODELS / "voice"
RATE = 22050 # What all voices are changed to, because the sound stream can't switch


@dataclass(frozen=True)
class Voice:
    model: str
    pitch: int = 100 # Percent. Higher also sounds smaller
    robot: int = 0 # Percent


VOICES = {
    "Little robot": Voice("en_US-kristin-medium", 116, 35),
    "Bolt": Voice("en_US-bryce-medium", 118, 40),
    "Classic robot": Voice("en_US-ljspeech-medium", 108, 90),
    "Kristin, natural": Voice("en_US-kristin-medium"),
    "Bryce, natural": Voice("en_US-bryce-medium"),
    "Kathleen (the first voice)": Voice("en_US-kathleen-low"),
}
DEFAULT = "Bolt"


def available():
    """The names of the voices whose files are there."""
    return [name for name, voice in VOICES.items() if all((FOLDER / f"{voice.model}.onnx{end}").is_file() for end in ("", ".json"))]


def current(config):
    """The chosen voice, or another one if its files are missing."""
    names = available()
    wanted = config.get("voice", DEFAULT)
    return wanted if wanted in names or not names else names[0]


# --- The robot sound ---

def level(sound):
    return float(np.sqrt(np.mean(sound ** 2))) if len(sound) else 0.0


def even_tone(sound, rate, hertz=190):
    """The words on one steady note: every short piece starts at the same point of its wave."""
    size, hop = 1024, round(rate / hertz)
    window = np.hanning(size).astype(np.float32)
    padded = np.concatenate([np.zeros(size, np.float32), sound, np.zeros(size * 2, np.float32)])
    result, weight = np.zeros_like(padded), np.zeros_like(padded)
    starts = np.arange(0, len(padded) - size, hop)
    for first in range(0, len(starts), 256): # In parts, to need little memory
        some = starts[first:first + 256]
        pieces = np.lib.stride_tricks.sliding_window_view(padded, size)[some] * window
        loud = np.abs(np.fft.rfft(pieces, axis=1))
        pieces = np.roll(np.fft.irfft(loud, size, axis=1), size // 2, axis=1).astype(np.float32) * window
        for start, piece in zip(some, pieces):
            result[start:start + size] += piece
            weight[start:start + size] += window ** 2
    result /= np.maximum(weight, weight.max() * 0.1)
    return result[size:size + len(sound)]


def metal(sound, rate, amount):
    """amount: 0 leaves the voice as it is, 1 is a full robot."""
    before = level(sound)
    if amount <= 0 or len(sound) < 512 or not before: return sound
    robot = even_tone(sound, rate)
    robot *= before / max(level(robot), 1e-6)
    mixed = (1 - 0.85 * amount) * sound + 0.85 * amount * robot
    # Two short echoes, like a voice in a metal case
    for milliseconds, share in ((3.1, 0.45), (7.3, 0.3)):
        late = round(rate * milliseconds / 1000)
        mixed[late:] += share * amount * mixed[:-late].copy()
    return mixed * (before / max(level(mixed), 1e-6))


def breathy(sound):
    """The same words as a whisper: every short piece keeps its sound, but loses its tone."""
    size, hop = 512, 128
    window = np.hanning(size).astype(np.float32)
    padded = np.concatenate([np.zeros(size, np.float32), sound, np.zeros(size * 2, np.float32)])
    starts = np.arange(0, len(padded) - size, hop)
    loud = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(padded, size)[starts] * window, axis=1))
    loud *= np.minimum(1, np.arange(loud.shape[1]) * RATE / size / 700) # The low part is what the throat adds
    turns = np.exp(2j * np.pi * np.random.default_rng(1).random(loud.shape))
    pieces = np.fft.irfft(loud * turns, size, axis=1).astype(np.float32) * window
    result = np.zeros_like(padded)
    for start, piece in zip(starts, pieces): result[start:start + size] += piece
    result = result[size:size + len(sound)]
    return result * (0.6 * level(sound) / max(level(result), 1e-6))


def change(pcm, rate, pitch=1.0, robot=0.0, volume=1.0, whisper=False):
    """Takes and returns 16-bit sound. rate is what comes in; RATE comes out."""
    sound = np.frombuffer(pcm[:len(pcm) // 2 * 2], np.int16).astype(np.float32) / 32768
    if len(sound) < 2: return b""
    step = pitch * rate / RATE
    if abs(step - 1) > 0.001:
        sound = np.interp(np.arange(0, len(sound) - 1, step), np.arange(len(sound)), sound).astype(np.float32)
    sound = breathy(sound) if whisper else metal(sound, RATE, robot)
    top = float(np.abs(sound).max())
    if top > 0.85: sound = sound * (0.85 / top) # Leaves room for a sound at the same time
    return (sound * volume * 32767).astype(np.int16).tobytes()


# --- Piper ---

class ChangedSound(Queue):
    """Passes Piper's sound on as Digit's voice."""

    def __init__(self, engine):
        super().__init__()
        self.engine = engine

    def put(self, item, *args, **options):
        if isinstance(item, bytes):
            try:
                item = change(item, self.engine.piper_rate, self.engine.pitch, self.engine.robot, self.engine.volume, self.engine.whisper)
            except Exception as e: # Better a plain voice than none
                print(f"Voice Sound Error: {type(e).__name__}: {e}")
        super().put(item, *args, **options)


class DigitVoice(PiperEngine):
    def __init__(self):
        program = FOLDER / "piper" / ("piper.exe" if os.name == "nt" else "piper")
        self.pitch = self.volume = 1.0
        self.whisper = False # For what is said next
        self.robot, self.piper_rate = 0.0, RATE
        self.settings_folder = None
        super().__init__(piper_path=str(program), voice=None)
        self.queue = ChangedSound(self)

    def get_stream_info(self):
        sample_format, channels, _ = super().get_stream_info()
        return sample_format, channels, RATE

    def use(self, config):
        """Takes the voice, its sound and its speed from the settings. The next sentence uses them."""
        name = current(config)
        chosen = VOICES.get(name) or VOICES[DEFAULT]
        # The sliders belong to the voice they were set for
        own = config.get("voice") == name
        pitch = (config.get("voice_pitch") if own else None) or chosen.pitch
        robot = config.get("voice_robot") if own else None
        speed = max(25, config.get("tts_speed", 100)) / 100
        model = FOLDER / f"{chosen.model}.onnx"
        with open(f"{model}.json", encoding="utf-8") as file: settings = json.load(file)

        # PiperEngine has no speed option, but Piper reads "length_scale" (higher is slower) from the
        # voice's settings file, so point it at an adjusted copy. A raised pitch plays faster, so
        # Piper talks that much slower first.
        inference = settings.setdefault("inference", {})
        inference["length_scale"] = inference.get("length_scale", 1) * pitch / 100 / speed
        if self.settings_folder is None:
            self.settings_folder = tempfile.mkdtemp(prefix="digit_voice_")
            atexit.register(shutil.rmtree, self.settings_folder, ignore_errors=True)
        path = Path(self.settings_folder, f"{chosen.model}-{pitch}-{round(speed * 100)}.json")
        path.write_text(json.dumps(settings), encoding="utf-8")

        self.piper_rate = settings.get("audio", {}).get("sample_rate", RATE)
        self.pitch, self.robot = pitch / 100, (chosen.robot if robot is None else robot) / 100
        self.volume = (config.get("voice_volume", 100) / 100) ** 1.5 # So the middle sounds like half
        self.set_voice(PiperVoice(model_file=str(model), config_file=str(path)))
