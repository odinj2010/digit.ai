"""Waits for the wake word, such as "Hey Digit", on this computer.

The user was promised: nothing said before the wake word is kept, saved, logged, learned or shown,
and no sound leaves the computer. A small model (3.3 million numbers) only looks for the sounds of
the phrase in the last moment, so it needs no training for a new phrase and can run all day. After
the wake word, hearing.py turns what follows into text, as after pressing Listen. It also checks
that the wake word was really there, so a mix-up ends without a word.
"""
import collections
import difflib
import os
import re
import struct
import tempfile
import threading
import time
from types import SimpleNamespace

import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

import hearing
import music_sense
import paths

FOLDER = paths.MODELS / "wake"
MODEL_FILES = ("encoder.onnx", "decoder.onnx", "joiner.onnx", "tokens.txt", "bpe.model")
RATE = 16000
PIECE = RATE // 10 # Samples in each read
BOOST, NEEDED = 3, 0.1 # How much the model leans towards the phrase, and how sure it must be
BEFORE = 1.0 # Seconds kept in memory, besides the time the phrase takes
WAITS, PAUSE, LONGEST = 5.0, 0.9, 12.0 # Seconds: for the first word, for the end of the last one, and for all of it
CHIRP_AFTER, CHIRP_TAKES = 0.7, 0.6 # Someone who says only the wake word waits for a sign, which isn't their voice
RETRY = 10 # Seconds until the microphone is tried again
IDLE_ON_BATTERY, IDLE_PLUGGED_IN = 10 * 60, 30 * 60 # An open microphone keeps the computer from going to sleep

DIGITS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


# --- The phrase ---

def default_phrase(pet_name):
    return f"Hey {pet_name.strip() or 'Digit'}"


def chosen_phrase(config):
    """What the user wrote in the settings, or "Hey" and Digit's name."""
    return config.get("wake_phrase", "").strip() or default_phrase(config.get("pet_name", "Digit"))


def normal(text):
    """Only plain words in small letters: "Hey, Digit 5!" is "hey digit five"."""
    text = re.sub(r"\d", lambda digit: f" {DIGITS[int(digit[0])]} ", text.lower().replace("’", "'"))
    return " ".join(re.sub(r"[^a-z' ]", " ", text).replace("'", "").split())


def syllables(phrase):
    """About how many. A silent e at the end doesn't count."""
    count = 0
    for word in normal(phrase).split():
        parts = len(re.findall(r"[aeiouy]+", word))
        if parts > 1 and re.search(r"[^aeiouyl]e$", word): parts -= 1
        count += max(1, parts)
    return count


def advice(phrase):
    """(can be used, what to tell the user about this phrase)"""
    words = normal(phrase).split()
    if not words: return False, "Please use at least one English word."
    if sum(map(len, words)) < 3: return False, "That's too short. Three syllables or more work best, such as \"Hey Digit\"."
    if syllables(phrase) > 8:
        return False, "That's too long. Two to four words work best."
    if syllables(phrase) < 3:
        return True, "Short phrases are easy to miss, and other words sound like them. Three syllables or more work better, such as \"Hey Digit\"."
    if len(words) == 1:
        return True, "One word alone can come up in normal talk. \"Hey\" in front of it makes mix-ups rarer."
    return True, "Good phrase. English words work best."


def read_pieces(path):
    """{piece of a word: how common it is} from the model's own list, a SentencePiece file."""
    data, at, pieces = path.read_bytes(), 0, {}

    def number(at):
        value = shift = 0
        while True:
            byte = data[at]
            at += 1
            value |= (byte & 127) << shift
            shift += 7
            if byte < 128: return value, at
    while at < len(data):
        tag, at = number(at)
        if tag != 10: break # Only the pieces come first
        size, at = number(at)
        end, text, score = at + size, "", 0.0
        while at < end:
            tag, at = number(at)
            if tag == 10:
                size, at = number(at)
                text = data[at:at + size].decode("utf-8")
                at += size
            elif tag == 21:
                score = struct.unpack("<f", data[at:at + 4])[0]
                at += 4
            else: _, at = number(at)
        if not text.startswith("<"): pieces[text] = score
    return pieces


def split(phrase, pieces):
    """The phrase in the pieces that the model knows, in the most likely way."""
    text = "▁" + normal(phrase).upper().replace(" ", "▁")
    best = [(0.0, [])] + [None] * len(text)
    for end in range(1, len(text) + 1):
        for start in range(max(0, end - 16), end):
            piece = text[start:end]
            if best[start] is None or piece not in pieces: continue
            score = best[start][0] + pieces[piece]
            if best[end] is None or score > best[end][0]: best[end] = (score, best[start][1] + [piece])
    if best[-1] is None: raise hearing.HearingError("I can't listen for that wake word. Please pick other words in Settings > Audio.")
    return best[-1][1]


def after_phrase(text, phrase):
    """What was said after the wake word, or None if the text doesn't have it.
    The other model may write it differently, such as "Hey, did it", so close is enough."""
    wanted = normal(phrase).replace(" ", "")
    words = list(re.finditer(r"[^\s,.!?;:-]+", text))
    best = (0.0, 0)
    for first in range(min(len(words), 6)):
        for last in range(first, min(len(words), first + len(phrase.split()) + 3)):
            heard = normal(" ".join(word[0] for word in words[first:last + 1])).replace(" ", "")
            alike = difflib.SequenceMatcher(None, wanted, heard, autojunk=False).ratio()
            if alike > best[0]: best = (alike, words[last].end())
    if best[0] < 0.6: return None
    rest = text[best[1]:].strip(" ,.!?;:-\n")
    # "Hey Digit" can become "Hey, did you", and then "you" isn't part of the request
    if best[0] < 1: rest = re.sub(r"^(?:you|it)\b[\s,.!?;:-]*", "", rest, flags=re.IGNORECASE)
    return rest


# --- Listening ---

def check():
    """Raises HearingError if something is missing."""
    hearing.check()
    if not all((FOLDER / name).is_file() for name in MODEL_FILES):
        raise hearing.HearingError("I can't listen for my wake word yet, because its model is missing. The README explains how to download it.")


class Spotter:
    """Finds the phrase in the sound it is given, and keeps none of it."""

    def __init__(self, phrase):
        check()
        try:
            import onnxruntime # First: on Windows both packages bring an onnxruntime.dll, and this one is newer
            import sherpa_onnx
        except ImportError as e:
            raise hearing.HearingError("I can't listen for my wake word yet, because a package is missing. "
                                       "Run: pip install -r requirements.txt") from e
        line = f"{' '.join(split(phrase, read_pieces(FOLDER / 'bpe.model')))} :{BOOST} #{NEEDED}\n"
        handle, name = tempfile.mkstemp(prefix="digit_wake_", suffix=".txt")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file: file.write(line)
            self.model = sherpa_onnx.KeywordSpotter(
                tokens=str(FOLDER / "tokens.txt"), encoder=str(FOLDER / "encoder.onnx"), decoder=str(FOLDER / "decoder.onnx"),
                joiner=str(FOLDER / "joiner.onnx"), keywords_file=name, num_threads=1, provider="cpu")
        finally:
            os.unlink(name)
        self.start_over()

    def start_over(self):
        self.stream = self.model.create_stream()

    def hears_it(self, sound):
        """sound: numbers from -1 to 1. True once, at the end of the phrase."""
        self.stream.accept_waveform(RATE, sound)
        found = False
        while self.model.is_ready(self.stream):
            self.model.decode_stream(self.stream)
            if self.model.get_result(self.stream):
                self.model.reset_stream(self.stream)
                found = True
        return found


class Microphone:
    """The default microphone, 100 ms at a time."""

    def __init__(self):
        import pyaudio
        self.audio = pyaudio.PyAudio()
        try:
            self.stream = self.audio.open(format=pyaudio.paInt16, channels=1, rate=RATE, input=True, frames_per_buffer=PIECE)
        except Exception:
            self.audio.terminate()
            raise
        self.silent = 0

    def read(self):
        sound = np.frombuffer(self.stream.read(PIECE, exception_on_overflow=False), np.int16)
        self.silent = 0 if sound.any() else self.silent + 1
        if self.silent > 600: raise OSError("only silence for a minute") # Unplugged ones do that. Opens it again
        return sound

    def close(self):
        try: self.stream.close()
        finally: self.audio.terminate()


def loudness(sound):
    return float(np.sqrt(np.mean(np.square(sound, dtype=np.float32)))) if len(sound) else 0.0


class WakeEars(QThread):
    """Runs while the wake word is on. The window's thread sets what it needs to know."""
    woke = pyqtSignal() # The wake word was heard, and Digit listens to what follows
    waits = pyqtSignal() # Nothing followed yet
    heard = pyqtSignal(str) # What followed, or "" if nothing did
    was_nothing = pyqtSignal() # It wasn't the wake word after all
    cannot_hear = pyqtSignal(str) # Something the user has to fix

    def __init__(self, phrase, is_covered, open_microphone=Microphone):
        """is_covered(): whether Digit must not listen now, for example because it talks."""
        super().__init__()
        self.phrase, self.is_covered, self.open_microphone = phrase, is_covered, open_microphone
        self.ending = threading.Event()
        self.is_taking = False # The user talks to Digit now
        self.resting = False # Nobody is there, so the microphone is off

    def stop(self):
        self.ending.set()

    def run(self):
        try:
            self.spotter = Spotter(self.phrase)
        except Exception as e:
            print(f"Wake Word Error: {type(e).__name__}: {e}")
            self.cannot_hear.emit(str(e) if isinstance(e, hearing.HearingError) else "I can't listen for my wake word. My log says why.")
            return
        if music_sense.IS_WINDOWS:
            try: music_sense.ole32.CoInitializeEx(None, 0) # For is_playing()
            except OSError: pass # This thread is ready already
        print("Waiting for the wake word.")
        problem = ""
        while not self.ending.is_set():
            microphone = None
            try: # An error that leaves this thread would close all of Digit
                if self.nobody_there():
                    self.ending.wait(2)
                    continue
                microphone = self.open_microphone()
                problem = ""
                self.listen(microphone)
            except Exception as e: # No microphone, or it was unplugged
                if str(e) != problem: print(f"Wake Word Microphone Error: {type(e).__name__}: {e}")
                problem = str(e)
                self.ending.wait(RETRY)
            finally:
                if microphone: microphone.close()

    def nobody_there(self):
        """The microphone rests after a while without mouse or keyboard, unless something plays."""
        import chess_training
        import psutil
        idle = chess_training.idle_seconds()
        battery = psutil.sensors_battery()
        resting = idle is not None and idle > (IDLE_ON_BATTERY if battery and not battery.power_plugged else IDLE_PLUGGED_IN)
        if resting and music_sense.IS_WINDOWS:
            try: resting = not music_sense.is_playing()
            except OSError: pass
        if resting != self.resting:
            print("Wake word: nobody is there, so the microphone is off." if resting else "Wake word: listening again.")
        self.resting = resting
        return resting

    def listen(self, microphone):
        # Only as much as the phrase needs. Older sound is gone for good
        keep = BEFORE + 0.25 * syllables(self.phrase)
        recent = collections.deque(maxlen=round(keep * RATE / PIECE))
        self.spotter.start_over()
        looked, was_covered = time.monotonic(), False
        while not self.ending.is_set():
            sound = microphone.read()
            if self.is_covered():
                recent.clear()
                was_covered = True
                continue
            if was_covered:
                self.spotter.start_over()
                was_covered = False
            recent.append(sound)
            if self.spotter.hears_it(sound.astype(np.float32) / 32768):
                self.take(microphone, recent)
                recent.clear()
                self.spotter.start_over()
            if time.monotonic() - looked > 5:
                looked = time.monotonic()
                if self.nobody_there(): return

    def take(self, microphone, recent):
        """Listens to what follows the wake word, until the user stops talking."""
        self.is_taking = True
        try:
            self.woke.emit()
            hearing.warm_up()
            pieces = list(recent)
            # The wake word tells how loud this voice is, and the quietest moment how loud the room is
            levels = sorted(loudness(piece) for piece in pieces)
            voice, room = levels[-2] if len(levels) > 1 else 0, levels[0]
            talks_above = max(room * 1.8, room + 0.22 * (voice - room), 60)
            quiet = seconds = 0.0
            loud_pieces, spoke, chirped = 0, False, None
            while seconds < LONGEST and not self.ending.is_set():
                sound = microphone.read()
                pieces.append(sound)
                seconds += PIECE / RATE
                if chirped is not None and seconds < chirped + CHIRP_TAKES: continue
                if loudness(sound) > talks_above:
                    loud_pieces, quiet = loud_pieces + 1, 0.0
                    if loud_pieces >= 2: spoke = True
                else:
                    loud_pieces, quiet = 0, quiet + PIECE / RATE
                if spoke and quiet >= PAUSE or seconds >= WAITS and not spoke: break
                if not spoke and chirped is None and seconds >= CHIRP_AFTER:
                    chirped = seconds
                    self.waits.emit()
            if self.ending.is_set(): return
            sound = np.concatenate(pieces)
            text = hearing.transcribe(SimpleNamespace(get_raw_data=lambda convert_rate, convert_width: sound.tobytes()))
            followed = after_phrase(text, self.phrase)
            if followed is None: self.was_nothing.emit() # The text isn't logged: it wasn't meant for Digit
            else: self.heard.emit(followed)
        except hearing.HearingError as e:
            self.cannot_hear.emit(str(e))
            self.ending.set()
        except Exception:
            self.was_nothing.emit() # So Digit doesn't look as if it still listens
            raise
        finally:
            self.is_taking = False
