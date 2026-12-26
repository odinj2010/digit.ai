"""Digit itself: its window, chat, settings and life. The main.py in the folder above starts it."""
import sys
import time
import threading
import os
import random
import json
import math
import subprocess
import shutil
import re
import webbrowser
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from RealtimeTTS import TextToAudioStream
import speech_recognition as sr
from pynput import keyboard
from system_stats import SystemMonitor
import app_control
import assistant
import banter
import battle
import commands
import curiosity
import dancing
import desktop_icons
import bodies
import colors
import core
import core_chat
import diary
import core_review
import core_settings
import emotions
import front
import games
import graphics_chip
import hearing
import honesty
import lore
import hide_and_seek
import jukebox
import lair
import mind
import mimic
import mischief
import movies
import plant
import lamp
import weapons
import tidy
import tricks
import tricks_settings
import online_brain
import online_settings
import paths
import pc_tasks
import updates
import playground
import persona
import photo
import quest
import reading
import rundown
import portal
import blast
import scorch
import screens
import sounds
import startup
import taskbar
import throwing
import twin
import typing_reactions
import typing_sense
import voice
import wake
import web_lookup

# Windows can't print emoji when output goes to a file; show "?" instead of crashing
for stream in (sys.stdout, sys.stderr):
    if stream is not None:
        stream.reconfigure(errors="replace")

# Handle Display Environment for Linux
if sys.platform == "linux" and "DISPLAY" not in os.environ:
    os.environ["DISPLAY"] = ":0"

try:
    import pyautogui
except Exception as e:
    print(f"Vision Warning: pyautogui failed to load ({e}). Vision disabled.")
    pyautogui = None

from PyQt6.QtCore import Qt, QPoint, QSize, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QIcon, QPixmap, QAction, QCursor, QRegion, QTextCursor
from PyQt6.QtWidgets import (QApplication, QMainWindow, QLabel, QDialog, QVBoxLayout, 
                             QLineEdit, QTextEdit, QMenu, QSlider, QCheckBox, QFormLayout, 
                             QPushButton, QWidget, QComboBox, QTabWidget, QGroupBox, QTableWidget, 
                             QTableWidgetItem, QHBoxLayout, QHeaderView, QSpinBox, QFileDialog)
try:
    import chess_match
    import chess_brains
    import chess_training
except ImportError as e:
    print(f"Chess Warning: chess is off ({e}). It needs: pip install chess onnxruntime")
    chess_match = None
try:
    from vrm_body import VrmBody, CHARACTERS
except ImportError as e:
    print(f"3D Warning: 3D characters are off, using the sprites instead ({e}).")
    VrmBody = None
import ollama
from memory import MemoryManager

# -------------------------------------------------------------------------
# VOICE ENGINE (Piper for speed & compatibility)
# -------------------------------------------------------------------------
TTS_ENGINE = TTS_STREAM = None
muted = False

try:
    print("Initializing Piper TTS...")
    if not voice.available(): raise FileNotFoundError("no voice in models/voice, see the README")
    TTS_ENGINE = voice.DigitVoice()
    TTS_ENGINE.use({})
    # Stream might fail if no audio device is found (headless/server)
    try:
        TTS_STREAM = TextToAudioStream(TTS_ENGINE)
        print("TTS Engine Loaded Successfully.")
    except Exception as audio_error:
        print(f"TTS Warning: Audio output device not found ({audio_error}). Voice disabled.")
except Exception as e:
    print(f"TTS Init Failed: {e}")

def set_voice(config):
    """Takes the voice, how it sounds and whether Digit may be heard from the settings."""
    global muted
    muted = config.get("muted", False)
    if muted and TTS_STREAM: interrupt_speech()
    if TTS_ENGINE is None: return
    try:
        TTS_ENGINE.use(config)
    except Exception as e:
        print(f"Voice Error: {e}")

SPEECH_LOCK = threading.Lock() # Held while Digit talks
LONGEST_SPEECH = 90 # Seconds. After this, the voice must be stuck
latest_speech = 0
speech_began = speech_ended = 0.0
recording_until = 0.0 # When a line that is one of the character's sounds will be over
last_speech = "" # What Digit said, or is saying
beeper = None # Says everything in beeps while the user wants that. See Beeps in movies.py

def start_beeping(beeps):
    global beeper
    beeper = beeps

def is_speaking():
    """Whether Digit's voice can be heard now, which can be longer than its mouth moves."""
    if beeper and beeper.is_beeping() or time.monotonic() < recording_until: return True
    return SPEECH_LOCK.locked() and time.monotonic() - speech_began < LONGEST_SPEECH

def is_own_voice(text, since):
    """Whether the microphone, which listens since then, heard Digit itself."""
    if not is_speaking() and speech_ended < since:
        return False
    heard, said = re.findall(r"\w+", text.lower()), set(re.findall(r"\w+", last_speech.lower()))
    return len(heard) > 2 and sum(word in said for word in heard) >= 0.7 * len(heard)

def interrupt_speech():
    """Asks the thread that is speaking to finish early.

    Calling TTS_STREAM.stop() from another thread crashes: both threads then
    close the same audio stream. This only sets the flags that stop() sets.
    """
    for event in list(TTS_STREAM.abort_events):
        event.set()
    TTS_STREAM.player.immediate_stop.set()

def note_recording(text, seconds):
    """A line that is one of the character's sounds began, so the microphone shouldn't take it for the user."""
    global last_speech, speech_ended, recording_until
    last_speech = text
    speech_ended = recording_until = time.monotonic() + seconds

def speak(text, words=False, whisper=False):
    """Says the text, cutting off anything Digit is still saying. words: not in beeps, whatever the user chose."""
    global latest_speech, last_speech
    text = emotions.speakable(text) # Without *actions*, formatting and emoji
    text = re.sub(r"\$(?=[^\W\d])|(?<=[^\W\d])\$", "s", text) # "$uicideboy$" isn't "dollar uicideboy dollar"
    if not text:
        return
    if beeper and not words and not muted and beeper.beep(text):
        latest_speech += 1 # Nothing else will be said
        if SPEECH_LOCK.locked(): interrupt_speech()
        return
    if beeper: beeper.stop()
    if TTS_STREAM and not muted:
        latest_speech += 1
        speech = latest_speech
        last_speech = text

        # Run in thread so it doesn't block UI
        def play_audio():
            global speech_began, speech_ended
            try:
                while not SPEECH_LOCK.acquire(timeout=0.1):
                    if speech != latest_speech:
                        return # Something newer will be said instead
                    interrupt_speech()
                try:
                    speech_began = time.monotonic()
                    if speech == latest_speech:
                        TTS_STREAM.player.immediate_stop.clear() # May be left over from interrupting
                        TTS_ENGINE.whisper = whisper
                        TTS_STREAM.feed(text).play()
                        if speech != latest_speech:
                            TTS_STREAM.stop() # Drops the words that were cut off
                finally:
                    speech_ended = time.monotonic()
                    SPEECH_LOCK.release()
            except Exception as e:
                print(f"Audio Playback Error: {e}")

        threading.Thread(target=play_audio, daemon=True).start()
    else:
        print(f"SILENT: {text}")

busy_threads = []

def start_thread(thread):
    """Starts a QThread and keeps it until it is done. Qt closes the whole app when
    one that still runs is replaced, for example by a second question."""
    busy_threads[:] = [each for each in busy_threads if not each.isFinished()] + [thread]
    thread.start()

def save_json(path, data):
    """Writes a new file first, so that a crash or a full disk can't leave half a file."""
    with open(f"{path}.new", "w") as f:
        json.dump(data, f, indent=4)
    os.replace(f"{path}.new", path)

# -------------------------------------------------------------------------
# THE VISION BRAIN (Background Thread for Seeing)
# -------------------------------------------------------------------------
class VisionBrain(QThread):
    """Looks at the screen, to make a comment or to answer the user's question about it."""
    observation_ready = pyqtSignal(str, str) # type (SPEAK/SILENT), content

    def __init__(self, model_name="llama3.2-vision", character="You are a desktop companion.", look="", place=None, question="", area=None, pet_name="Digit", user_name="", windows=None):
        super().__init__()
        self.pet_name = pet_name
        self.user_name = user_name
        self.windows = windows   # The titles of the open windows there, or None if that isn't known. Never saved or logged
        self.model_name = model_name
        self.character = character
        self.look = look         # What Digit looks like, to recognize itself
        self.place = place       # Where Digit is on the screen: (x, y) from 0 to 1, or None
        self.question = question
        self.area = area         # The screen to look at in real pixels: (left, top, right, bottom), or None for the main one

    def take_picture(self):
        if self.area and sys.platform == "win32":
            from PIL import ImageGrab # pyautogui only sees the main screen on Windows
            return ImageGrab.grab(self.area, all_screens=True)
        picture = pyautogui.screenshot()
        return picture.crop(self.area) if self.area else picture

    def run(self):
        # Every path must emit, or Digit is left with its "thinking" face
        if not pyautogui:
            self.observation_ready.emit("SILENT", "I can't see the screen here.")
            return

        try:
            # 1. Take a screenshot
            screenshot = self.take_picture()
            
            # Check if image is basically black/empty
            extrema = screenshot.convert("L").getextrema()
            if extrema == (0, 0):
                self.observation_ready.emit("SILENT", "The screen is blank.")
                return

            # A smaller picture is much faster for the model to look at
            screenshot.thumbnail((1280, 1280))

            # Save to buffer
            screenshot.save("vision_cache.png")
            
            # 2. Ask the model what it sees, and if that is worth interrupting the user for
            response = startup.chat(model=self.model_name, think=False, options=persona.OPTIONS,
                                   format=persona.LOOK_FORMAT, messages=[{
                'role': 'user',
                'content': persona.look_prompt(self.character, self.look, self.place, self.question, self.pet_name, self.windows),
                'images': ['vision_cache.png']
            }])
            speaks, text = persona.read_look(response['message']['content'])
            text = persona.not_to_itself(persona.without_wrong_windows(text, self.windows), self.pet_name, self.user_name)
            self.observation_ready.emit("SPEAK" if text and (speaks or self.question) else "SILENT", text)
            
        except Exception as e:
            print(f"Vision Error: {e}")
            self.observation_ready.emit("SILENT", "I couldn't look at the screen just now.")

# -------------------------------------------------------------------------
# THE BRAIN (Background Thread for Chat)
# -------------------------------------------------------------------------
class AIBrain(QThread):
    response_ready = pyqtSignal(str, object) # text, emotion (None if unclear)

    def __init__(self, user_input, chat_history, memory_manager, system_stats=None, pet_name="Digit", system_prompt=None, model_name="llama3.2", app_names=(), mood="", remember=True, look="", user_name="", lore=()):
        super().__init__()
        self.user_input = user_input
        self.chat_history = chat_history
        self.memory = memory_manager
        self.system_stats = system_stats # A function that reads them, because that can take a second
        self.model_name = model_name
        self.app_names = ", ".join(app_names)
        
        self.pet_name = pet_name
        self.system_prompt = system_prompt
        self.mood = mood
        self.look = look # What Digit looks like now
        self.lore = lore # What is true about Digit and fits the message
        self.user_name = user_name
        self.remember = remember # False if user_input isn't from the user

    def run(self):
        try:
            # 1. Retrieve relevant memories, except what is still in the chat
            recent = {m['content'] for m in self.chat_history}
            memories, told_before, fix = [], [], None
            if self.remember:
                memories, told_before = self.memory.recall(self.user_input, recent, user_name=self.user_name)
                fix = self.memory.core.fitting_fix(self.user_input)
                memories += self.memory.core.diary.fitting(self.user_input)
                memories += reading.fitting(self.memory.core.library, self.user_input)
            wishes = self.memory.core.wishes()
            banned = core_chat.banned_words(wishes) # Not in the instructions: small models would say them even more
            wishes = [w["text"] for w in wishes if not core_chat.banned_words([w])]

            stats = self.system_stats() if self.system_stats and persona.ABOUT_COMPUTER.search(self.user_input) else None

            # 2. Build Message List (Instructions + History, which ends with the current message)
            def build(history):
                return persona.build_messages(
                    history, self.pet_name, self.system_prompt, self.app_names,
                    self.mood, stats, memories, self.look, self.user_name, told_before, wishes, fix and fix["right"], self.lore)

            # 3. Ask the model
            emotion, reply = self.ask(build(self.chat_history))
            reply = self.without_filler(reply, emotion)
            # Answers about the earlier chat may repeat what was said
            if persona.asks_back(self.user_input):
                # The answer may repeat what was said, but it comes first, and old replies follow it
                counts = re.search(r"\bhow (?:many|much|long)\b|\bwhen should\b", self.user_input, re.IGNORECASE) # The result comes last
                new_part = reply = " ".join(persona.sentences(reply)[:4 if counts else 2])
            else:
                new_part = persona.drop_repeats(reply, self.chat_history)
            if not new_part or len(new_part) < len(reply) / 2:
                # Stuck on earlier replies, so ask again without the earlier chat
                emotion, full_reply = self.ask(build(self.chat_history[-1:]))
                reply = self.without_filler(full_reply, emotion) or full_reply
            else:
                reply = new_part
            if not fix: emotion, reply = self.more_to_their_taste(emotion, reply, build(self.chat_history))
            if banned: reply = core_chat.without_banned(reply, banned) or "Hmm. I had something to say, but you don't like that word."

            # 4. Save to Memory (Long-term)
            # Only what the user said: Digit's own old replies would teach it to repeat them
            if self.remember and persona.is_about_user(self.user_input):
                self.memory.add_memory(self.user_input)

            self.response_ready.emit(reply, emotion)
        except Exception as e:
            self.response_ready.emit(f"Error: {e}", "sad")

    def more_to_their_taste(self, emotion, reply, messages):
        """Tries once more if the user probably won't like the reply. Only once Core 01 has seen enough reactions."""
        kind = "reply" if self.remember else "remark"
        chance = self.memory.core.would_enjoy(kind, reply)
        if chance is None or chance > 0.3: return emotion, reply
        other_emotion, other = self.ask(messages)
        other = persona.drop_repeats(self.without_filler(other, other_emotion), self.chat_history)
        return (other_emotion, other) if other and self.memory.core.would_enjoy(kind, other) > chance else (emotion, reply)

    def without_filler(self, reply, emotion):
        # "I'm here for you" is right when the user is sad
        return reply if emotion == "sad" else persona.drop_filler(reply, self.user_input, self.pet_name)

    def ask(self, messages):
        """Returns (emotion, reply) from the model, without a sad face that has no reason."""
        emotion, reply = self.ask_model(messages)
        reply = re.sub(rf"\b(sorry),? {re.escape(self.pet_name)}\b", r"\1", reply, flags=re.IGNORECASE) # Digit isn't the one who had bad news
        reply = persona.not_to_itself(reply, self.pet_name, self.user_name) or reply
        said = [m["content"] for m in self.chat_history if m["role"] == "user"][-3:]
        return None if emotion == "sad" and not emotions.is_really_sad(reply, said, self.pet_name) else emotion, reply

    def ask_model(self, messages):
        options = persona.RECALL_OPTIONS if persona.asks_back(self.user_input) else persona.OPTIONS
        try:
            response = startup.chat(model=self.model_name, messages=messages, think=False,
                                   format=persona.REPLY_FORMAT, options=options)
            emotion, reply = persona.read_reply(response['message']['content'], response.get('done_reason') == "length")
            if reply:
                return emotion, reply
        except ollama.ResponseError as e:
            if e.status_code == 404: # The model isn't installed
                raise
            print(f"Chat Error, trying again: {e}")

        # Some models get stuck on the JSON format, so ask once more without it
        response = startup.chat(model=self.model_name, messages=messages, options=options)
        emotion, reply = persona.read_reply(response['message']['content'], response.get('done_reason') == "length")
        return emotion, reply or "Hmm, I lost my train of thought. Say that again?"

class LookupBrain(QThread):
    """Looks something up online, and has the model answer from what it finds."""
    answer_ready = pyqtSignal(str, str, str) # text, emotion, the sites it came from

    def __init__(self, query, pet_name="Digit", system_prompt=None, model_name="llama3.2"):
        super().__init__()
        self.query = query
        self.pet_name = pet_name
        self.system_prompt = system_prompt
        self.model_name = model_name

    def run(self):
        try:
            results = web_lookup.look_up(self.query)
            reply = self.ask(results)
            sites = list(dict.fromkeys(r.site for r in results if r.site))
            self.answer_ready.emit(reply, "neutral", ", ".join(sites[:3]))
        except web_lookup.NothingFound as e:
            self.answer_ready.emit(str(e), "sad", "")
        except Exception as e:
            self.answer_ready.emit(f"Error: {e}", "sad", "")

    def ask(self, results):
        messages = persona.build_lookup_messages(self.query, results, self.pet_name, self.system_prompt, time.strftime("%A, %B %d, %Y"))
        for _ in range(2):
            response = startup.chat(model=self.model_name, messages=messages, think=False,
                                   format=persona.LOOKUP_FORMAT, options=persona.OPTIONS)
            _, reply = persona.read_reply(response['message']['content'], response.get('done_reason') == "length")
            reply = persona.not_to_itself(persona.clean_lookup_reply(reply), self.pet_name)
            made_up = persona.made_up(reply, self.query, results, self.pet_name)
            if reply and not made_up:
                return reply
            print(f"Lookup: dropped an answer with facts that weren't found: {made_up}")
        reply = persona.without_made_up(reply, self.query, results, self.pet_name)
        if len(reply) > 30:
            return reply
        # Better the real text than a made-up answer
        return f"I'm not sure, but here's what I found. {web_lookup.first_sentences(results[0].text)}"

class WeatherWorker(QThread):
    """Asks wttr.in for the weather, which can take a while."""
    weather_ready = pyqtSignal(str) # "" if it didn't work

    def __init__(self, location):
        super().__init__()
        self.location = location

    def run(self):
        try:
            self.weather_ready.emit(rundown.fetch_weather(self.location))
        except Exception as e:
            print(f"Weather Error: {e}")
            self.weather_ready.emit("")

# -------------------------------------------------------------------------
# EAR (Background Thread for Listening)
# -------------------------------------------------------------------------
class TidyWorker(QThread):
    """Moves files in the background, after the user said yes."""
    finished_tidying = pyqtSignal(object)

    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        self.finished_tidying.emit(self.work())

class AudioListener(QThread):
    transcription_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    cannot_hear = pyqtSignal(str) # Something the user has to fix

    def run(self):
        recognizer = sr.Recognizer()
        try:
            hearing.check() # Before recording for nothing
            hearing.warm_up()
            with sr.Microphone() as source:
                print("Listening...")
                # Adjust for ambient noise briefly
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
            print("Processing audio...")
            text = hearing.transcribe(audio)
            if text:
                self.transcription_ready.emit(text)
            else:
                self.error_occurred.emit("I couldn't understand that.")
        except hearing.HearingError as e:
            self.cannot_hear.emit(str(e))
        except sr.WaitTimeoutError:
            self.error_occurred.emit("No speech detected.")
        except Exception as e:
            # Includes a missing or busy microphone
            self.error_occurred.emit(f"Audio Error: {e}")

# -------------------------------------------------------------------------
# SETTINGS UI
# -------------------------------------------------------------------------
class ChessSettings(QWidget):
    """Who the user plays chess against."""
    def __init__(self, config):
        super().__init__()
        layout = QFormLayout(self)
        self.brain = QComboBox()
        self.brain.addItem("Trained brain", chess_brains.TRAINED)
        if chess_brains.has_own(): self.brain.addItem(f"{chess_brains.OWN_NAME}, Digit's own brain", chess_brains.OWN)
        now = chess_brains.current(config)
        self.brain.setCurrentIndex(max(0, self.brain.findData(chess_brains.OWN if now == chess_brains.OWN else chess_brains.TRAINED)))
        layout.addRow("Digit plays with:", self.brain)

        self.level = QComboBox()
        for level, (rating, _) in chess_brains.LEVELS.items():
            self.level.addItem(f"{level} (plays like {rating})", level)
        self.level.setCurrentIndex(max(0, self.level.findData(config.get("chess_level", chess_brains.DEFAULT_LEVEL))))
        layout.addRow("Difficulty:", self.level)
        hint = QLabel("The trained brain learned from millions of games between people, so it also makes their kind of mistakes. "
                      "To play, say \"let's play chess\".")
        hint.setWordWrap(True)
        layout.addRow(hint)
        self.brain.currentIndexChanged.connect(self.show_choice)
        self.show_choice()

    def show_choice(self):
        self.level.setEnabled(self.brain.currentData() == chess_brains.TRAINED)

    def save(self, config):
        config["chess_brain"] = self.brain.currentData()
        config["chess_level"] = self.level.currentData()

class WakeSettings(QWidget):
    """The wake word, and whether Digit waits for it."""
    def __init__(self, config, mic_mode):
        super().__init__()
        self.mic_mode, self.usual = mic_mode, wake.default_phrase(config.get("pet_name", "Digit"))
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.on = QCheckBox("Wait for a wake word")
        self.on.setChecked(config.get("wake_word", False))
        layout.addRow(self.on)
        self.phrase = QLineEdit(config.get("wake_phrase", ""))
        self.phrase.setPlaceholderText(self.usual)
        self.phrase.setMaxLength(40)
        layout.addRow("Wake Word:", self.phrase)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addRow(self.hint)
        self.on.toggled.connect(self.explain)
        self.phrase.textChanged.connect(self.explain)
        mic_mode.currentTextChanged.connect(self.explain)
        self.explain()

    def explain(self):
        phrase = self.phrase.text().strip() or self.usual
        self.phrase.setEnabled(self.on.isChecked())
        usable, advice = wake.advice(phrase)
        if "Open Mic" in self.mic_mode.currentText():
            text = "Open Mic already hears everything you say, so the wake word is only used in the other two modes."
        elif self.on.isChecked():
            text = (f"{advice if self.phrase.text().strip() else ''} Say \"{phrase}, play a song\", or \"{phrase}\" and then what you want. "
                    "The microphone stays on for this, but everything is heard on this computer. What you say before the wake word is thrown away.").strip()
            if not usable: text = advice
        else:
            text = f"When this is on, you can say \"{phrase}\" instead of clicking."
        self.hint.setText(text)

    def save(self, config):
        phrase = " ".join(self.phrase.text().split())
        config["wake_word"] = self.on.isChecked()
        config["wake_phrase"] = phrase if wake.advice(phrase)[0] else ""


class SoundSettings(QWidget):
    """How Digit sounds."""
    def __init__(self, config, speed):
        super().__init__()
        self.config, self.speed = config, speed
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.muted = QCheckBox("Mute Digit (voice and sounds)")
        self.muted.setChecked(config.get("muted", False))
        layout.addRow(self.muted)

        self.voice = QComboBox()
        self.voice.addItems(voice.available() or ["No voice installed"])
        self.voice.setCurrentText(voice.current(config))
        layout.addRow("Voice:", self.voice)
        chosen = self.preset()
        self.voice_volume = self.slider(layout, "Voice Volume:", 0, 100, config.get("voice_volume", 100))
        layout.addRow("Voice Speed (%):", speed)
        self.pitch = self.slider(layout, "Voice Pitch (%):", 70, 150, config.get("voice_pitch") or chosen.pitch)
        robot = config.get("voice_robot")
        self.robot = self.slider(layout, "Robot Sound:", 0, 100, chosen.robot if robot is None else robot)
        self.sound_volume = self.slider(layout, "Sound Effects:", 0, 100, config.get("sound_volume", sounds.DEFAULT_VOLUME))

        self.listen = QPushButton("Hear it")
        self.listen.clicked.connect(self.try_out)
        layout.addRow(self.listen)
        self.voice.currentIndexChanged.connect(self.show_preset)

    @staticmethod
    def slider(layout, label, least, most, value):
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(least, most)
        slider.setValue(int(value))
        layout.addRow(label, slider)
        return slider

    def preset(self):
        return voice.VOICES.get(self.voice.currentText(), voice.VOICES[voice.DEFAULT])

    def show_preset(self):
        self.pitch.setValue(self.preset().pitch)
        self.robot.setValue(self.preset().robot)

    def save(self, config):
        if voice.available(): config["voice"] = self.voice.currentText()
        config["voice_pitch"], config["voice_robot"] = self.pitch.value(), self.robot.value()
        config["voice_volume"], config["tts_speed"] = self.voice_volume.value(), self.speed.value()
        config["sound_volume"], config["muted"] = self.sound_volume.value(), self.muted.isChecked()

    def try_out(self):
        """Plays the voice and a sound as they are set here. Without Save, the old ones come back."""
        trial = dict(self.config)
        self.save(trial)
        trial["muted"] = False
        set_voice(trial)
        speak("Hi, I'm Digit! How do I sound?")
        pet = self.window().parent()
        if pet: pet.sounds.try_out(trial["sound_volume"])

class SettingsDialog(QDialog):
    def __init__(self, parent=None, config=None):
        super().__init__(parent)
        self.setWindowTitle("Brain Surgery (Settings)")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint) # Like Digit, which would be in front of it
        self.resize(500, 500)
        self.config = config or {}
        
        layout = QVBoxLayout()
        self.tabs = QTabWidget()
        
        # --- TAB 1: BEHAVIOR ---
        behavior_tab = QWidget()
        behavior_layout = QFormLayout()
        
        self.boredom_slider = QSlider(Qt.Orientation.Horizontal)
        self.boredom_slider.setRange(0, 20)
        self.boredom_slider.setValue(self.config.get("boredom_rate", 5))
        behavior_layout.addRow("Boredom Rate (0-20):", self.boredom_slider)

        self.idle_timeout = QSpinBox()
        self.idle_timeout.setRange(0, 60)
        self.idle_timeout.setValue(int(self.config.get("idle_timeout", 5)))
        self.idle_timeout.setSuffix(" min")
        self.idle_timeout.setSpecialValueText("Disabled")
        behavior_layout.addRow("Idle Timeout:", self.idle_timeout)

        self.chk_typing = QCheckBox("React when I type")
        self.chk_typing.setChecked(self.config.get("notice_typing", True))
        self.chk_typing.setEnabled(typing_sense.IS_WINDOWS)
        behavior_layout.addRow("Typing:", self.chk_typing)
        typing_hint = QLabel("Digit notices that you type and how fast, but never what you type." if typing_sense.IS_WINDOWS else "This only works on Windows.")
        typing_hint.setWordWrap(True)
        behavior_layout.addRow("", typing_hint)

        behavior_tab.setLayout(behavior_layout)
        self.tabs.addTab(behavior_tab, "Behavior")
        
        # --- ASSISTANT ---
        self.assistant_choice = assistant.AssistantSettings(self.config)
        self.tabs.addTab(self.assistant_choice, "Assistant")

        # --- LOOK ---
        look_tab = QWidget()
        look_layout = QFormLayout()

        self.character = QComboBox()
        for name, value in DesktopPet.list_characters(self.config.get("character", "")):
            self.character.addItem(name, value)
        self.character.setCurrentIndex(max(0, self.character.findData(self.config.get("character", ""))))
        look_layout.addRow("Character:", self.character)

        self.body_choice = QComboBox()
        self.body_choice.setIconSize(QSize(40, 58))
        self.bodies = bodies.every()
        for each in self.bodies:
            self.body_choice.addItem(QIcon(str(each.picture)), each.title, each.character)
            self.body_choice.setItemData(self.body_choice.count() - 1, each.about, Qt.ItemDataRole.ToolTipRole)
        self.body_choice.setCurrentIndex(max(0, self.body_choice.findData(self.config.get("character", ""))))
        self.body_choice.currentIndexChanged.connect(self.choose_body)
        look_layout.addRow("Body:", self.body_choice)
        self.look_layout = look_layout

        self.btn_character = QPushButton("Choose a .vrm file...")
        self.btn_character.clicked.connect(self.choose_character)
        look_layout.addRow("", self.btn_character)

        self.character_size = QComboBox()
        self.character_size.addItems(DesktopPet.CHARACTER_SIZES)
        self.character_size.setCurrentText(self.config.get("character_size", "Medium"))
        look_layout.addRow("3D Size:", self.character_size)

        self.color_choice = colors.ColorSettings(self.config, self.parent())
        look_layout.addRow(self.color_choice)
        self.character.currentIndexChanged.connect(self.show_character)
        self.show_character()

        if VrmBody is None:
            self.btn_character.setEnabled(False)
            look_layout.addRow(QLabel("3D characters need one more package: pip install PyQt6-WebEngine"))

        look_tab.setLayout(look_layout)
        self.tabs.addTab(look_tab, "Look")

        # --- PLAY ---
        play_tab = QWidget()
        play_layout = QFormLayout()

        self.mischief_rate = QComboBox()
        self.mischief_rate.addItems(mischief.HOW_OFTEN)
        self.mischief_rate.setCurrentText(self.config.get("mischief", mischief.DEFAULT_HOW_OFTEN))
        play_layout.addRow("Play when bored:", self.mischief_rate)

        self.mischief_icons = QSpinBox()
        self.mischief_icons.setRange(1, mischief.MOST_ICONS)
        self.mischief_icons.setValue(int(self.config.get("mischief_icons", 6)))
        play_layout.addRow("Most icons at once:", self.mischief_icons)

        self.mischief_tricks = {}
        for name, title in mischief.TRICKS.items():
            box = QCheckBox(title)
            box.setChecked(name not in self.config.get("mischief_off", []))
            play_layout.addRow("Tricks:" if not self.mischief_tricks else "", box)
            self.mischief_tricks[name] = box

        self.battle_rate = QComboBox()
        self.battle_rate.addItems(battle.HOW_OFTEN)
        self.battle_rate.setCurrentText(self.config.get("battle", battle.DEFAULT_HOW_OFTEN))
        play_layout.addRow("Surprise battles:", self.battle_rate)

        self.battle_strength = QComboBox()
        self.battle_strength.addItems(battle.STRENGTH)
        self.battle_strength.setCurrentText(self.config.get("battle_strength", battle.DEFAULT_STRENGTH))
        self.battle_strength.setToolTip("Every won battle brings Digit one level up, and stronger enemies with it.")
        play_layout.addRow("Enemies:", self.battle_strength)

        self.music_rate = QComboBox()
        self.music_rate.addItems(dancing.HOW_OFTEN)
        self.music_rate.setCurrentText(self.config.get("music", dancing.DEFAULT_HOW_OFTEN))
        play_layout.addRow("Dance to music:", self.music_rate)
        music_hint = QLabel("Digit finds the beat in the sound that this computer plays. It doesn't use the microphone for this, "
                            "and keeps no sound. \"Never\" turns that off.")
        music_hint.setWordWrap(True)
        play_layout.addRow("", music_hint)

        self.movie_moments = QCheckBox("Surprise me with movie moments, very rarely")
        self.movie_moments.setChecked(self.config.get("movie_moments", True))
        self.movie_moments.setToolTip("Such as the Iron Giant's pose. You can ask for them either way: say \"movie moments\" to hear which.")
        play_layout.addRow("Movies:", self.movie_moments)

        self.plant_choice = plant.PlantSettings(self.config, self.parent())
        self.plant_choice.add_to(play_layout)

        self.pose_for_key = QCheckBox("Strike a pose when I press Print Screen")
        self.pose_for_key.setChecked(self.config.get("pose_for_print_screen", True))
        self.pose_for_key.setToolTip("Your screenshot is taken a moment later, once Digit stands still. Windows only.")
        self.pose_for_key.setEnabled(typing_sense.IS_WINDOWS)
        play_layout.addRow("Screenshots:", self.pose_for_key)

        play_hint = QLabel("Digit plays with pictures of your icons. The real ones never move, and no file is touched. "
                           "To end it, click the desktop or say \"put it back\".")
        play_hint.setWordWrap(True)
        play_layout.addRow(play_hint)

        play_tab.setLayout(play_layout)
        self.tabs.addTab(play_tab, "Play")

        # --- LAIR ---
        self.lair_choice = lair.LairSettings(self.config, self.parent())
        self.tabs.addTab(self.lair_choice, "Lair")

        # --- MUSIC ---
        self.music_choice = jukebox.JukeboxSettings(self.config)
        self.tabs.addTab(self.music_choice, "Music")

        # --- TRICKS ---
        self.tabs.addTab(tricks_settings.TricksSettings(self.parent()), "Tricks")

        # --- CHESS ---
        self.chess_choice = None
        if chess_match:
            self.chess_choice = ChessSettings(self.config)
            self.tabs.addTab(self.chess_choice, "Chess")

        # --- DIGIT'S OWN BRAIN ---
        training = self.parent().chess_training
        self.core = core_settings.CoreSettings(self.config, self.parent(), chess_training.Progress(core.NAME, self.config, training) if training else None)
        self.tabs.addTab(self.core, core.NAME)

        # --- TAB 2: AUDIO ---
        audio_tab = QWidget()
        audio_layout = QFormLayout()
        
        self.mic_mode = QComboBox()
        self.mic_mode.addItems(["Manual (Right Click)", "Hotkey (Ctrl+Shift+L)", "Open Mic (Continuous)"])
        current_mode = self.config.get("mic_mode", "Manual (Right Click)")
        self.mic_mode.setCurrentText(current_mode)
        audio_layout.addRow("Microphone Mode:", self.mic_mode)
        self.wake_choice = WakeSettings(self.config, self.mic_mode)
        audio_layout.addRow(self.wake_choice)
        
        self.chk_continuous = QCheckBox("Continuous Conversation")
        self.chk_continuous.setChecked(self.config.get("continuous_conversation", False))
        audio_layout.addRow("Conversation Mode:", self.chk_continuous)
        
        self.tts_speed = QSlider(Qt.Orientation.Horizontal)
        self.tts_speed.setRange(50, 150)
        self.tts_speed.setValue(int(self.config.get("tts_speed", 100)))
        self.sound_choice = SoundSettings(self.config, self.tts_speed)
        audio_layout.addRow(self.sound_choice)

        audio_tab.setLayout(audio_layout)
        self.tabs.addTab(audio_tab, "Audio")
        
        # --- TAB 3: SYSTEM (New) ---
        sys_tab = QWidget()
        sys_layout = QFormLayout()
        
        self.chk_logging = QCheckBox("Enable Historical Logging (CSV)")
        self.chk_logging.setChecked(self.config.get("enable_logging", False))
        sys_layout.addRow("Stat Tracking:", self.chk_logging)

        self.chk_start = None
        if startup.IS_WINDOWS:
            self.chk_start = QCheckBox("Start Digit when Windows starts")
            self.chk_start.setChecked(startup.starts_with_windows())
            sys_layout.addRow("Starting:", self.chk_start)

            self.btn_shortcut = QPushButton("Put a Digit shortcut on the desktop")
            self.btn_shortcut.clicked.connect(self.add_shortcut)
            sys_layout.addRow("", self.btn_shortcut)

        self.update_choice = updates.UpdateSettings(self.config, self.parent().updates)
        sys_layout.addRow("Updates:", self.update_choice)
        
        sys_tab.setLayout(sys_layout)
        self.tabs.addTab(sys_tab, "System")
        
        # --- TAB 4: PERSONALITY ---
        persona_tab = QWidget()
        persona_layout = QVBoxLayout()
        
        persona_layout.addWidget(QLabel("Pet Name:"))
        self.pet_name_input = QLineEdit()
        self.pet_name_input.setText(self.config.get("pet_name", "Digit"))
        persona_layout.addWidget(self.pet_name_input)

        persona_layout.addWidget(QLabel("Your Name:"))
        self.user_name_input = QLineEdit()
        self.user_name_input.setMaxLength(persona.LONGEST_NAME)
        self.user_name_input.setPlaceholderText("Or tell Digit in the chat: \"my name is...\"")
        self.user_name_input.setText(self.config.get("user_name", ""))
        persona_layout.addWidget(self.user_name_input)

        persona_layout.addWidget(QLabel("System Persona:"))
        self.system_prompt = QTextEdit()
        self.system_prompt.setPlaceholderText("You are a helpful assistant...")
        self.system_prompt.setText(self.config.get("system_prompt") or persona.DEFAULT_PROMPT)
        persona_layout.addWidget(self.system_prompt)
        persona_hint = QLabel("Start a line with words in [brackets], such as [food, eat], for a detail that Digit "
                              "should only think of when you mention one of them. Clear the text to get the original back.")
        persona_hint.setWordWrap(True)
        persona_layout.addWidget(persona_hint)
        
        persona_tab.setLayout(persona_layout)
        self.tabs.addTab(persona_tab, "Personality")
        
        # --- TAB 4: APPS (New) ---
        apps_tab = QWidget()
        apps_layout = QVBoxLayout()
        
        apps_layout.addWidget(QLabel("Trusted Apps (Voice Command -> System Command)"))
        
        self.apps_table = QTableWidget()
        self.apps_table.setColumnCount(2)
        self.apps_table.setHorizontalHeaderLabels(["Voice Trigger", "System Command"])
        self.apps_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # Populate Table
        apps_map = self.config.get("apps_map", {})
        self.apps_table.setRowCount(len(apps_map))
        for i, (key, val) in enumerate(apps_map.items()):
            self.apps_table.setItem(i, 0, QTableWidgetItem(key))
            self.apps_table.setItem(i, 1, QTableWidgetItem(val))
            
        apps_layout.addWidget(self.apps_table)
        
        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_add_app = QPushButton("Add App")
        self.btn_add_app.clicked.connect(self.add_app_row)
        self.btn_remove_app = QPushButton("Remove Selected")
        self.btn_remove_app.clicked.connect(self.remove_app_row)
        btn_layout.addWidget(self.btn_add_app)
        btn_layout.addWidget(self.btn_remove_app)
        
        apps_layout.addLayout(btn_layout)
        apps_tab.setLayout(apps_layout)
        self.tabs.addTab(apps_tab, "Apps")

        # --- TAB 5: MODELS ---
        models_tab = QWidget()
        models_layout = QFormLayout()

        # Fetch Models via API (More robust than library)
        # 127.0.0.1, because Windows wastes 2 seconds trying IPv6 for "localhost"
        self.available_models = []
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode())
                    # API returns {"models": [{"name": "...", ...}, ...]}
                    self.available_models = [m["name"] for m in data.get("models", [])]
                else:
                    print(f"Ollama API Error: {response.status}")
        except Exception as e:
            print(f"Error fetching models from API: {e}")
            # Fallback
            self.available_models = ["llama3.2:latest", "llama3.2-vision:latest"]
            
        # Ensure current config values are in the list even if fetch failed or they are custom
        current_chat = self.config.get("chat_model", "llama3.2")
        current_vision = self.config.get("vision_model", "llama3.2-vision")
        
        if current_chat not in self.available_models:
            self.available_models.append(current_chat)
        if current_vision not in self.available_models:
            self.available_models.append(current_vision)

        self.available_models = sorted(list(set(self.available_models)))

        self.combo_chat_model = QComboBox()
        self.combo_chat_model.addItems(self.available_models)
        self.combo_chat_model.setEditable(True) # Allow custom entry if needed
        self.combo_chat_model.setCurrentText(current_chat)
        models_layout.addRow("Chat Model:", self.combo_chat_model)

        self.combo_vision_model = QComboBox()
        self.combo_vision_model.addItems(self.available_models)
        self.combo_vision_model.setEditable(True)
        self.combo_vision_model.setCurrentText(current_vision)
        models_layout.addRow("Vision Model:", self.combo_vision_model)

        models_tab.setLayout(models_layout)
        self.tabs.addTab(models_tab, "Models")
        self.online_choice = online_settings.OnlineSettings(self.config, start_thread)
        self.tabs.addTab(self.online_choice, "Online")
        
        layout.addWidget(self.tabs)
        
        # --- SAVE BUTTON ---
        self.save_btn = QPushButton("Save & Apply")
        self.save_btn.clicked.connect(self.save_settings)
        layout.addWidget(self.save_btn)
        
        self.setLayout(layout)
        self.resize(max(self.width(), self.tabs.tabBar().sizeHint().width() + 40), self.height()) # Shows all tabs

    def show_character(self):
        """Offers what the chosen character lets the user pick. Only Digit itself has bodies."""
        character = self.character.currentData()
        self.look_layout.setRowVisible(self.body_choice, len(self.bodies) > 1 and bodies.is_body(character))
        self.color_choice.show_character(character)

    def choose_body(self):
        """Digit stays one entry in the list of characters, in the body that is picked here."""
        self.character.setItemData(self.character.currentIndex(), self.body_choice.currentData())
        self.show_character()

    def choose_character(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a character", str(paths.CHARACTERS), "VRM characters (*.vrm)")
        if path:
            if self.character.findData(path) < 0:
                self.character.addItem(os.path.splitext(os.path.basename(path))[0], path)
            self.character.setCurrentIndex(self.character.findData(path))

    def add_shortcut(self):
        try:
            startup.add_desktop_shortcut()
            self.btn_shortcut.setText("Done, Digit is on your desktop")
        except OSError as e:
            print(f"Shortcut Error: {e}")
            self.btn_shortcut.setText("That didn't work. Try again?")

    def add_app_row(self):
        row = self.apps_table.rowCount()
        self.apps_table.insertRow(row)
        self.apps_table.setItem(row, 0, QTableWidgetItem("new_app"))
        self.apps_table.setItem(row, 1, QTableWidgetItem("command"))

    def remove_app_row(self):
        row = self.apps_table.currentRow()
        if row >= 0:
            self.apps_table.removeRow(row)

    def save_settings(self):
        # Update Config
        self.config["character"] = self.character.currentData()
        self.config["character_size"] = self.character_size.currentText()
        self.color_choice.save(self.config)
        self.config["mischief"] = self.mischief_rate.currentText()
        self.assistant_choice.save(self.config)
        self.lair_choice.save(self.config)
        self.music_choice.save(self.config)
        if self.chess_choice: self.chess_choice.save(self.config)
        self.core.save(self.config)
        self.config["mischief_icons"] = self.mischief_icons.value()
        self.config["battle"] = self.battle_rate.currentText()
        self.config["pose_for_print_screen"] = self.pose_for_key.isChecked()
        self.config["movie_moments"] = self.movie_moments.isChecked()
        self.plant_choice.save(self.config)
        self.config["battle_strength"] = self.battle_strength.currentText()
        self.config["music"] = self.music_rate.currentText()
        self.config["mischief_off"] = [name for name, box in self.mischief_tricks.items() if not box.isChecked()]
        self.config["pet_name"] = self.pet_name_input.text()
        # Only if it was changed here: Digit may have forgotten it meanwhile in the Core 01 tab
        if self.user_name_input.isModified() and self.parent(): self.parent().set_user_name(self.user_name_input.text())
        self.config["idle_timeout"] = self.idle_timeout.value()
        self.config["boredom_rate"] = self.boredom_slider.value()
        self.config["notice_typing"] = self.chk_typing.isChecked()
        self.config["continuous_conversation"] = self.chk_continuous.isChecked()
        self.config["mic_mode"] = self.mic_mode.currentText()
        self.sound_choice.save(self.config)
        self.wake_choice.save(self.config)
        self.online_choice.save(self.config)
        self.update_choice.save(self.config)
        self.config["system_prompt"] = self.system_prompt.toPlainText().strip() or persona.DEFAULT_PROMPT
        self.config["enable_logging"] = self.chk_logging.isChecked()
        self.config["chat_model"] = self.combo_chat_model.currentText()
        self.config["vision_model"] = self.combo_vision_model.currentText()
        
        # Kept by Windows, not in config.json
        if self.chk_start and self.chk_start.isChecked() != startup.starts_with_windows():
            try:
                startup.set_start_with_windows(self.chk_start.isChecked())
            except OSError as e:
                print(f"Start With Windows Error: {e}")
        
        # Rebuild Apps Map
        new_apps_map = {}
        for i in range(self.apps_table.rowCount()):
            key_item = self.apps_table.item(i, 0)
            val_item = self.apps_table.item(i, 1)
            if key_item and val_item:
                new_apps_map[key_item.text().strip()] = val_item.text().strip()
        self.config["apps_map"] = new_apps_map
        
        # Apply to Parent immediately
        if self.parent():
            self.parent().apply_settings(self.config)
            
        self.accept()

# -------------------------------------------------------------------------
# THE CHAT BUBBLE (Pop-up UI)
# -------------------------------------------------------------------------
class ChatBubble(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet("background-color: #ffffff; color: #333; border: 1px solid #ccc; border-radius: 10px;")
        self.resize(300, 400)
        
        self.layout = QVBoxLayout()
        self.layout.setContentsMargins(10, 10, 10, 10)
        
        self.history = QTextEdit()
        self.history.setReadOnly(True)
        self.history.setStyleSheet("border: none;")
        # Enable Rich Text
        self.history.setAcceptRichText(True)
        self.history.document().setMaximumBlockCount(600) # Drops the oldest messages after days of chatting
        
        self.input = QLineEdit()
        self.input.setPlaceholderText("Talk to me...")
        self.input.setStyleSheet("border: 1px solid #ccc; border-radius: 15px; padding: 5px 10px;")
        self.input.returnPressed.connect(self.send_message)
        
        # What the user thinks of the last thing Digit said, for core.py
        self.thumbs = [QPushButton(face) for face in ("👍", "👎")]
        for liked, button in zip((True, False), self.thumbs):
            button.setToolTip("More like this" if liked else "Less like this")
            button.setFixedSize(32, 30)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setStyleSheet("QPushButton { border: none; font-size: 15px; } QPushButton:hover { background-color: #eee; border-radius: 8px; } QPushButton:disabled { color: #ccc; }")
            button.setEnabled(False)
            button.clicked.connect(lambda _, liked=liked: self.rate(liked))

        self.layout.addWidget(self.history)
        input_row = QHBoxLayout()
        for widget in (self.input, *self.thumbs): input_row.addWidget(widget)
        self.layout.addLayout(input_row)
        self.setLayout(self.layout)
        
        self.ai_thread = None
        self.tidier = tidy.Tidier()
        self.tidy_worker = None
        self.games = games.Games(lambda lines: self.parent().banter.pick(lines) if self.parent() else random.choice(lines))
        
        # Memory & History
        self.memory_manager = MemoryManager()
        self.last_said = -math.inf # When the user last wrote or said something (time.monotonic)
        self.chat_history = [] # List of {'role': ..., 'content': ...}
        self.core = self.memory_manager.core
        self.core_chat = core_chat.CoreChat(self.memory_manager, lambda: self.chat_history, lambda on: self.parent().set_learning(on), lambda: self.parent().config.get("user_name", ""), lambda name: self.parent().set_user_name(name))
        self.diary_chat = diary.DiaryChat(self.core.diary)
        self.last_kind = "" # Of what Digit said last: "reply" from the model, "joke", "remark" by itself, or "" for the rest

    def append_message(self, sender, text):
        """Adds a styled message bubble to the chat."""
        text = emotions.as_html(text)
        if sender == "user":
            # Right aligned, Greenish
            message = (
                f'<div style="text-align: right; margin-bottom: 5px;">'
                f'<span style="background-color: #DCF8C6; color: #000; padding: 8px; border-radius: 10px; font-size: 14px;">'
                f'{text}</span></div>'
            )
        else:
            # Left aligned, Gray
            message = (
                f'<div style="text-align: left; margin-bottom: 5px;">'
                f'<span style="background-color: #F0F0F0; color: #000; padding: 8px; border-radius: 10px; font-size: 14px;">'
                f'{text}</span></div>'
            )
        
        self.history.append(message)
        # Qt gives a new message the side of the one before
        cursor = QTextCursor(self.history.document().lastBlock())
        layout = cursor.blockFormat()
        layout.setAlignment(Qt.AlignmentFlag.AlignRight if sender == "user" else Qt.AlignmentFlag.AlignLeft)
        cursor.setBlockFormat(layout)
        # Scroll to bottom
        scrollbar = self.history.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def send_message(self):
        text = self.input.text()
        if not text: return
        
        self.last_said = time.monotonic()
        self.append_message("user", text)
        self.input.clear()
        self.input.setDisabled(True)

        # Get System Stats if available
        sys_stats = None
        mood = ""
        if self.parent():
            # Auto-wake if sleeping
            if self.parent().is_sleeping:
                self.parent().wake_up(force=True)
            
            self.parent().change_happiness(5) # Interaction Boost
            self.parent().take_to_heart(text)
            self.core_chat.react(text, self.parent().config.get("pet_name", "Digit"))
            
            # A yes to something that can't be undone, or "stop" before the computer shuts down. Before anything else could take it
            if self.parent().pc.answer_first(text): return
            if self.parent().updates.answer_first(text): return

            # Copying the user's words comes first, or Digit would do what it should only repeat
            self.parent().mimic.hear(text)
            answer = self.parent().mimic.answer(text)
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            # Digit only looks things up online when the user's own words ask for it
            config = self.parent().config
            said_before = next((m['content'] for m in reversed(self.chat_history) if m['role'] == 'user'), "")
            digit_said = next((m['content'] for m in reversed(self.chat_history) if m['role'] == 'assistant'), "")
            move = lore.accepted(text, digit_said)
            if move or commands.says_please(text, digit_said): text = move or said_before or text

            # "Wait, stay" right after Digit was told to close, or "talk normally" while it only beeps
            answer = self.parent().movies.answer_first(text)
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(answer, self.parent().movies.take_emotion() or "happy")
                return

            # Then Desktop Quest, while its board is open: "attack" is about the monster there
            answer = self.parent().quest.answer(commands.clean_answer(text, config.get("pet_name", "Digit")))
            if answer:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(answer)
                return

            # New versions of Digit itself
            if self.parent().updates.answer(text): return

            # Tricks the user taught Digit. Only here, so nothing but the user's own words can teach or start one
            answer = self.parent().tricks.answer(text)
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            answer = self.parent().plant.answer(text, config.get("pet_name", "Digit")) or self.parent().lamp.answer(text, config.get("pet_name", "Digit"))
            if answer:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            # Writing programs. Before the games, and before "make" and "run" could mean something else
            if self.parent().playground.answer(text): return

            dance = commands.find_dance(text, config.get("pet_name", "Digit"), self.parent().dancer.is_active)
            if dance is not None:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(self.parent().answer_dance(dance), "happy")
                return

            answer = self.parent().photo.answer(text, config.get("pet_name", "Digit"))
            if answer:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(answer, "happy")
                return

            # Before tidying, which also knows "put it back"
            trick = commands.find_mischief(text, config.get("pet_name", "Digit"), self.parent().mischief.is_active or self.parent().weapons.is_active or self.parent().battle.is_active)
            if trick:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(self.parent().answer_mischief(trick), "happy")
                return

            # Digit's lair: opening it, and what is in it
            answer = self.parent().lair.answer(text)
            if answer:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            # Then the chess board, if it is open: "take it back" is about a move there
            chess = self.parent().chess
            reply = chess.answer(commands.clean_answer(text, config.get("pet_name", "Digit"))) if chess else None
            if reply is not None:
                self.tidier.forget()
                self.chat_history.append({'role': 'user', 'content': text})
                if reply: self.show_reply(reply)
                else: self.input.setDisabled(False)
                return

            # What the user gave Digit to read
            if self.parent().reading.answer(text): return

            # What Digit is curious about, and what it thinks of things
            if self.parent().curiosity.answer(text): return

            # To-dos, reminders, the rundown, focus time and help with copied text
            if self.parent().assistant.answer(text): return

            # The song that plays now: next, pause and so on
            if self.parent().pc.answer_music(text): return

            # Songs. Before the games, which would say that they can't play that
            if self.parent().jukebox.answer(text): return

            # The computer itself: the recycle bin, volume, brightness, locking and so on
            if self.parent().pc.answer(text): return

            # Tidying comes first, because "yes" may be the answer to its plan
            answer = self.tidier.answer(text, config.get("pet_name", "Digit"))
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.handle_tidy_answer(answer)
                return

            last_reply = next((m['content'] for m in reversed(self.chat_history) if m['role'] == 'assistant'), "")
            answer = self.games.answer(text, config.get("pet_name", "Digit"), last_reply, self.parent().hide_game.kind)
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.handle_game_answer(answer)
                return

            # What the two did
            answer = self.diary_chat.answer(text, config.get("pet_name", "Digit"))
            if answer:
                reply, emotion, pages = answer
                self.chat_history.append({'role': 'user', 'content': text, 'local': True})
                if pages: self.append_message("ai", pages)
                self.show_reply(reply, emotion)
                self.chat_history[-1]['local'] = True # What Digit learned never leaves this computer
                return

            # What Digit has learned, and corrections
            answer = self.core_chat.answer(text, config.get("pet_name", "Digit"), self.last_kind)
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            # The online brain, also only when the user's own words ask for it
            question = online_brain.find_question(text, config.get("pet_name", "Digit"), self.chat_history)
            if question is not None:
                self.ask_online(text, question)
                return

            query = commands.find_lookup(text, config.get("pet_name", "Digit"), said_before)
            if query is not None:
                self.look_up(text, query)
                return

            screen_name = commands.asks_to_look(text, config.get("pet_name", "Digit"))
            if screen_name:
                self.chat_history.append({'role': 'user', 'content': text})
                self.parent().look_at_screen(question=text, name=screen_name)
                return

            # Plain commands run right away, without asking the model
            command = commands.parse(text, config.get("pet_name", "Digit"), config["apps_map"])
            if command:
                token, reply = command
                self.chat_history.append({'role': 'user', 'content': text})
                self.handle_response(f"{self.parent().movies.sigh(token, reply)} {token}")
                return

            # The character's own moves, such as hovering
            move = commands.find_move(text, config.get("pet_name", "Digit"))
            if move:
                self.chat_history.append({'role': 'user', 'content': text})
                reply = self.parent().answer_move(*move)
                self.show_reply(reply, self.parent().movies.take_emotion() or "happy")
                return

            closed = next((m['content'][8:-1] for m in reversed(self.chat_history) if m['role'] == 'assistant' and re.fullmatch(r"Closing [^.!?]+!", m['content'])), "")
            blamed = self.parent().banter.blamed(text, config.get("pet_name", "Digit"), closed)
            if blamed:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(blamed[1], blamed[0])
                if banter.MURDER in blamed[1]: self.parent().protest()
                return

            admits = honesty.caught(text, self.chat_history, config.get("pet_name", "Digit"))
            if admits:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(admits, "sad")
                return

            droid = self.parent().banter.droid(text, config.get("pet_name", "Digit")) if "robot" in self.parent().effects_now() else None
            if droid:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(droid[1], droid[0])
                return

            # What Digit is and has. Small models deny their own blade
            answers = self.parent().what_to_say(text)
            if answers:
                self.chat_history.append({'role': 'user', 'content': text})
                emotion, reply = random.choice([a for a in answers if a[1] != digit_said] or answers)
                self.show_reply(reply, emotion)
                return

            # The model makes up abilities, so this answer is ready-made too
            abilities = commands.describe_abilities(text, config.get("pet_name", "Digit"), config["apps_map"], self.chat_history)
            if abilities:
                self.chat_history.append({'role': 'user', 'content': text})
                gear = lore.gear(self.parent().effects_now())
                self.show_reply(f"{abilities} Oh, and I have {gear}." if gear and "\"" not in abilities else abilities, "happy")
                return

            # Jokes and comebacks are ready-made, because small models are bad at them
            is_robot = "robot" in (config.get("system_prompt") or "").lower()
            answer = self.parent().banter.answer(text, config.get("pet_name", "Digit"), last_reply, comebacks=is_robot)
            if answer:
                emotion, reply = answer
                self.chat_history.append({'role': 'user', 'content': text})
                counted = self.core_chat.count_tease(text)
                self.show_reply(reply + counted, emotion, kind="" if counted else "joke")
                return

            # Nothing else understood it, so it may be a guess at a riddle
            answer = self.games.guess(text, config.get("pet_name", "Digit"))
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.handle_game_answer(answer)
                return

            if self.parent().reading.follow(text): return

            answer = self.core_chat.answer_wish(text, config.get("pet_name", "Digit"))
            if answer:
                self.chat_history.append({'role': 'user', 'content': text})
                self.show_reply(*answer)
                return

            self.parent().mimic.hear(text, sayings=True)
            self.parent().curiosity.hear(text)
            sys_stats = self.parent().system_monitor.get_ai_context_string
            mood = self.parent().describe_mood()

        # Pass history and memory manager to the brain
        pet_name = "Digit"
        system_prompt = None
        chat_model = "llama3.2"
        app_names = ()
        look = user_name = ""
        
        if self.parent():
            user_name = self.parent().config.get("user_name", "")
            look = self.parent().describe_look()
            pet_name = self.parent().config.get("pet_name", "Digit")
            system_prompt = self.parent().config.get("system_prompt")
            chat_model = self.parent().config.get("chat_model", "llama3.2")
            app_names = self.parent().config["apps_map"]
            about_digit = self.parent().what_is_true(text, said_before)
        else: about_digit = ()

        # Update local history with user message
        self.chat_history.append({'role': 'user', 'content': text})

        self.ai_thread = AIBrain(text, list(self.chat_history), self.memory_manager, sys_stats, pet_name, system_prompt, chat_model, app_names, mood, look=look, user_name=user_name, lore=about_digit)
        self.ai_thread.response_ready.connect(self.handle_model_response)
        start_thread(self.ai_thread)

    def handle_game_answer(self, answer):
        if answer.board:
            self.append_message("ai", answer.board)
        if self.games.just_won:
            self.games.just_won = False
            self.parent().weapons.celebrate()
        if self.games.finished:
            self.core.diary.note_game(*self.games.finished)
            self.games.finished = None
        hiding = self.parent().hide_game
        if answer.action in ("hide", "seek"):
            self.core.count("game:hide-and-seek")
            self.show_reply(answer.text, answer.emotion)
            hiding.start(answer.action)
        elif answer.action == "hint":
            self.show_reply(hiding.hint() if hiding.phase == "hidden" else "I'm not even hidden yet!")
            QTimer.singleShot(2500, self.hide) # Clicks have to reach Digit again
        elif answer.action == "give up":
            self.input.setDisabled(False)
            hiding.give_up()
        elif answer.action == "stop":
            hiding.stop()
            self.show_reply("Okay, game over. That was fun!", "happy")
        elif answer.action == "quest":
            self.core.count("game:Desktop Quest")
            self.input.setDisabled(False)
            self.parent().play_quest()
        elif answer.action == "chess":
            self.core.count("game:chess")
            self.input.setDisabled(False)
            self.parent().play_chess()
        else:
            self.show_reply(answer.text, answer.emotion)
            if answer.act: self.parent().act_out_game(answer.act)

    def handle_tidy_answer(self, answer):
        """Shows a plan or result. File names are only shown: the model never gets them."""
        if self.tidier.moved:
            files = f"{abs(self.tidier.moved)} file{'' if abs(self.tidier.moved) == 1 else 's'}"
            self.core.diary.note("tidy", f"I sorted {files} into folders for you." if self.tidier.moved > 0 else f"I put {files} back where you had them.")
            self.tidier.moved = 0
        if answer.details:
            self.append_message("ai", answer.details)
        if not answer.work:
            self.show_reply(answer.text, answer.emotion)
            return
        self.append_message("ai", answer.text)
        self.parent().set_sprite("thinking")
        self.tidy_worker = TidyWorker(answer.work)
        self.tidy_worker.finished_tidying.connect(self.handle_tidy_answer)
        start_thread(self.tidy_worker)

    def look_up(self, text, query):
        """Answers the user's message from the web, in the background."""
        # Keeps the topic, not "look it up", so the chat still makes sense later
        self.chat_history.append({'role': 'user', 'content': query or text})
        if not query:
            self.show_reply("Look what up? Say \"look up\" and the topic.")
            return
        self.append_message("ai", f"Looking up \"{query}\" online...")
        self.parent().set_sprite("thinking")
        config = self.parent().config
        self.ai_thread = LookupBrain(query, pet_name=config.get("pet_name", "Digit"), system_prompt=config.get("system_prompt"),
                                     model_name=config.get("chat_model", "llama3.2"))
        self.ai_thread.answer_ready.connect(self.handle_answer)
        start_thread(self.ai_thread)

    def ask_online(self, text, question):
        """Sends this one question to the online brain, if the user turned that on."""
        config = self.parent().config
        self.chat_history.append({'role': 'user', 'content': question or text})
        if not config.get("online_brain", False):
            self.show_reply("My online brain is off. You can turn it on in Settings, under Online.")
            return
        if not question:
            self.show_reply("Ask it what? Say \"ask online\" and your question.")
            return
        self.append_message("ai", f"Asking Google Gemini: \"{question}\"")
        self.parent().set_sprite("thinking")
        self.ai_thread = online_settings.Asker(question, config.get("pet_name", "Digit"))
        self.ai_thread.answered.connect(lambda answer, worked: self.handle_answer(answer, "neutral" if worked else "sad", "Google Gemini. It can be wrong." if worked else ""))
        start_thread(self.ai_thread)

    def handle_answer(self, text, emotion, sites):
        # Skips handle_response: text from the web must never run tools
        self.show_reply(text, emotion)
        if sites:
            self.append_message("ai", f"From: {sites}")

    def handle_model_response(self, text, emotion=None):
        """Drops tools that don't fit what the user said, then handles the rest."""
        asked = next((m['content'] for m in reversed(self.chat_history) if m['role'] == 'user'), "")
        def check(match):
            if persona.may_run(match[0], asked):
                return match[0]
            print(f"Ignored a tool nobody asked for: {match[0]}")
            return ""
        text = re.sub(r"\{\{.*?\}\}", check, text)
        if "{{" not in text: text = honesty.honest(text, asked) # Without a tool, nothing happens, whatever the model says
        self.handle_response(text.strip() or "Hmm, I can't do that by myself. Ask me in other words?", emotion, kind="reply")
        if self.chat_history and "{{" not in text: self.chat_history[-1]['model'] = True # Only words: see honesty.caught()

    def handle_response(self, text, emotion=None, kind=""):
        # --- TOOL PARSING ---
        # Find all occurrences of {{...}}
        tools_found = re.findall(r"\{\{.*?\}\}", text)
        
        if self.parent():
            for tool in tools_found:
                self.parent().execute_command(tool)
                text = text.replace(tool, "")
        
        text = text.strip()
        # --------------------
        self.show_reply(text, emotion, kind)

    def trim_history(self):
        """Keeps the chat short enough for the model."""
        self.chat_history = self.chat_history[-persona.KEPT_MESSAGES:]

    def add_remark(self, text):
        """Keeps something Digit said by itself, so the user can answer it."""
        self.tidier.forget() # A "yes" is about the remark now
        self.append_message("ai", text)
        self.chat_history.append({'role': 'assistant', 'content': emotions.speakable(text) or text, 'remark': True})
        self.trim_history()
        self.showed("remark", text)

    def should_ask_name(self, reply):
        """Digit asks for the user's name once, at the end of a reply, and never by itself."""
        pet = self.parent()
        if not pet or not self.core.learning or pet.config.get("user_name") or pet.config.get("asked_name") or reply.rstrip().endswith("?"): return False
        if sum(m["role"] == "user" for m in self.chat_history) < 2: return False # Not right away
        pet.config["asked_name"] = True
        pet.save_config()
        return True

    def showed(self, kind, text):
        """Remembers what the user's next reaction is about."""
        self.last_kind = kind
        self.core.showed(kind, text)
        for button in self.thumbs: button.setEnabled(bool(kind) and self.core.learning)

    def rate(self, liked):
        self.core.reacted(liked, limit=None)
        for button in self.thumbs: button.setEnabled(False)
        if self.parent() and self.parent().body: self.parent().body.play("cheer" if liked else "shrug")

    def show_reply(self, text, emotion=None, kind=""):
        """Shows and speaks a reply, and keeps it for the chat. kind is what the user may like or not, as in last_kind."""
        shown, moment = text, ""
        asked = next((m['content'] for m in reversed(self.chat_history) if m['role'] == 'user'), "")
        is_local = kind == "reply" and bool(self.core.diary.fitting(asked)) # Then the model had it from the diary
        if kind == "reply" and emotion != "sad" and self.should_ask_name(text):
            question, _ = self.core_chat.ask_name("By the way, what's your name?")
            text = f"{text} {question}"
        elif kind == "reply" and emotion != "sad" and not is_local and not text.rstrip().endswith("?"):
            moment = self.core.diary.bring_up(asked, self.parent().config.get("pet_name", "Digit") if self.parent() else "Digit")
            if moment: text, is_local = f"{text} {moment}", True
        plain = text # The history keeps it without the user's phrases, so the model doesn't repeat them
        if kind in ("reply", "joke") and self.parent(): text = self.parent().mimic.in_your_words(text, asked, emotion, core_chat.banned_words(self.core.wishes()))
        self.append_message("ai", text)
        self.showed(kind, shown)
        self.input.setDisabled(False)
        self.input.setFocus()
        
        # Update local history with AI response
        # (without *actions* and emoji, or the model writes more and more of them)
        self.chat_history.append({'role': 'assistant', 'content': emotions.speakable(plain) or plain})
        if is_local: # Digit's diary never leaves this computer
            for message in self.chat_history[-2:]: message['local'] = True
        
        self.trim_history()

        # Speak the response (using Parent's mouth for animation)
        if self.parent():
            self.parent().say(text, emotion)
        else:
            speak(text)

    def showEvent(self, event):
        super().showEvent(event)
        # A popup gets all clicks, so Digit would never hear that the mouse button was let go
        if self.parent() and self.parent().is_dragged:
            self.parent().let_go()

    def hideEvent(self, event):
        if self.parent() and not self.parent().is_sleeping:
            self.parent().carry_on()
        super().hideEvent(event)

import random

# -------------------------------------------------------------------------
# THE BODY (3D Character or Desktop Sprite)
# -------------------------------------------------------------------------
@dataclass
class Teleport:
    """One trip through a portal behind Digit."""
    place: screens.Place # The screen where it comes out
    x: float
    phase: int = -1 # Which of DesktopPet.TELEPORT_PHASES
    changes: str = "" # The body that it comes out in, if it's another one
    left: float = 0 # Seconds of this phase
    last_step: float = 0


class DesktopPet(QMainWindow):
    is_part_of_digit = True # For front.py
    shortcut_pressed = pyqtSignal() # From the thread that waits for it

    LIFE_TICK_MS = 5000
    SAVE_SECONDS = 300 # Between two saves of Digit's mood
    ENERGY_DRAIN_PER_HOUR = 12    # Awake: full to empty in about 8 hours
    ENERGY_RECHARGE_PER_HOUR = 20 # Asleep or closed
    CONTENT = 60 # The happiness that Digit always returns to
    CALM_DOWN_PER_HOUR = 20 # From cheerful to content in about 2 hours
    CHEER_UP_PER_HOUR = 300 # From sad to content in about 9 minutes
    HURT = 15 # Happiness after something sad. Below 30 it shows
    STEP_MS = 50        # Time between animation steps, and pixels walked in each
    WALK_SPEED = 2
    BODY_STEP_MS = 33   # A 3D character moves more smoothly
    BODY_WALK_SPEED = 2.3
    FALL_SPEED = 16 # Pixels per animation step
    STUMBLE_MS = 850 # Length of balance.vrma
    MIN_BIG_FALL = 60 # Pixels. Shorter falls get no jets, landing or burn mark
    MAX_STEP = 60 # Pixels Digit can step up onto the next screen. It has to fly to higher ones
    FLY_SPEED = 8
    OUT_OF_PLACE = 3 # Pixels too low that nobody sees
    RETURN_HEIGHT = 0.2 # How far above the floor it flies before it lands, compared to its height
    FLIGHT_LIMIT_MS = 60000
    PORTAL_PACE = 1.6
    PORTAL_BELOW = 0.18 # How far below its feet the portal begins while it flies, compared to its height
    # What Digit does for how many seconds
    TELEPORT_PHASES = [("open", 0.5), ("turn", 0.4), ("in", 1.0), ("gone", 0.4), ("arrive", 0.5), ("out", 1.0)]
    JET_SPEED = (3, 12) # Slowest and fastest fall with jets, which brake near the ground

    # How each emotion looks while Digit talks. Others use the "speaking" face.
    EMOTION_SPRITES = {"happy": "excited", "surprised": "excited", "sad": "sad", "relaxed": "idle"}

    DEFAULT_CHARACTER = "characters/digit/digit.vrm" # Relative paths start from Digit's folder
    # Window heights in pixels
    CHARACTER_SIZES = {"Super Extra Small": 25, "Extra Small": 100, "Small": 200, "Medium": 300, "Large": 440}
    FULL_SPEED_FROM = 200 # Smaller characters are slower, but not as much as they are smaller
    LEAST_WIDTH = 44 # Of the window, so the mouse can also catch a tiny character
    CHARACTER_TIMEOUT_MS = 30000 # Show the sprites if a character takes longer than this
    # Movements a character can act out when a reply has them, as in *waves*
    GESTURES = {"wav": "wave", "danc": "dance", "nod": "nod", "shrug": "shrug", "cheer": "cheer", "spin": "headspin"}

    def __init__(self):
        super().__init__()
        
        # 1. VISUAL SETUP
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        # 2. LOAD SPRITES
        self.sprites = {}
        for name in ["idle", "thinking", "speaking", "sleeping", "sad", "excited"]:
            pix = QPixmap(str(paths.ASSETS / f"sprites/{name}.png"))
            if pix.isNull():
                print(f"Warning: sprites/{name}.png missing. Using green box.")
                pix = QPixmap(100, 100)
                pix.fill(Qt.GlobalColor.green)
            self.sprites[name] = pix

        self.current_sprite_name = "idle"
        self.label = QLabel(self)
        self.label.setPixmap(self.sprites["idle"])
        self.resize(self.sprites["idle"].size())
        self.label.resize(self.size()) # Otherwise only a strip of the sprite shows
        
        # 3. BODY: a 3D character, or None while Digit is a sprite
        self.body = None
        self.sounds = sounds.Sounds(self, is_speaking)
        self.shown_character = None # The one on screen
        self.wanted_character = None # The one that is loading
        self.crashes = [] # When the 3D character stopped by itself
        self.shown_walk = None
        self.passes_clicks = False
        self.setAcceptDrops(True)
        self.character_timer = QTimer(self)
        self.character_timer.setSingleShot(True)
        self.character_timer.timeout.connect(self.handle_slow_character)

        # 4. POSITIONING
        self.hide_game = hide_and_seek.HideAndSeek(self, lambda text: speak(text, words=True)) # Counting in beeps would be unfair
        self.lair = lair.Lair(self, save_json) # Its own room, which can take the place of the desktop
        self.is_dragged = False # The mouse button is down on Digit
        self.last_held = 0 # When the button was last seen down
        self.is_carried = False # The mouse is moving Digit
        self.is_falling = False
        self.return_speed = None # A number while Digit comes back from below the taskbar. See come_back()
        self.throw = throwing.Throw(self) # After the user threw it
        self.fly_limit = self.FLY_SPEED
        self.floor = None # The screen Digit stands on, and the height of its floor
        self.fall_height = 0 # Pixels Digit is falling, or 0 on the ground
        self.scorch_marks = [] # The newest is last
        self.blast = None # Glow and flames below the jets when they are near the ground
        self.linger = None # (x, since when) while the jets heat one place
        self.move_timer = QTimer(self) # Runs while Digit stands still for a movement, such as a landing
        self.move_timer.setSingleShot(True)
        self.hover_timer = QTimer(self) # Runs while Digit hovers on its jets
        self.hover_timer.setSingleShot(True)
        self.hover_timer.timeout.connect(self.stop_hovering)
        self.hover_y = 0.0 # Like y_pos, but exact, because hovering is slow
        self.hover_height = None # Pixels above the ground, or None for the character's own height
        self.route = [] # Points to fly through, in real pixels
        self.fly_speed = 0
        self.fly_direction = 0
        self.last_move = None
        self.twin = twin.Twin(lambda: self.body if self.body and self.label.isHidden() else self.label)
        self.wrap = None # While Digit is half out: the screen it leaves, the one it enters, and 1 for right or -1
        self.has_wrapped = False
        self.portals = None # Where Digit goes out, and where it comes in
        self.portal_gate = None # The last answer of find_gate()
        self.teleport = None # While Digit goes through a portal behind it: Teleport(...)
        self.pause_timer = QTimer(self) # Runs while Digit stops on the way to somewhere
        self.pause_timer.setSingleShot(True)
        self.pause_timer.timeout.connect(self.walk_on)
        self.forget_way()
        QApplication.instance().screenAdded.connect(self.watch_screen)
        for change in (QApplication.instance().screenAdded, QApplication.instance().screenRemoved, QApplication.instance().primaryScreenChanged):
            change.connect(self.handle_screens_changed)
        for screen in QApplication.screens(): self.watch_screen(screen)
        self.stumble_timer = QTimer(self) # Runs while Digit is off balance
        self.stumble_timer.setSingleShot(True)
        self.stumble_timer.timeout.connect(lambda: self.set_sprite(self.current_sprite_name))
        self.wear_sprites()
        self.x_pos = 200
        self.y_pos = self.standing_y(QApplication.primaryScreen())
        self.move(self.x_pos, self.y_pos)
        
        # 5. BEHAVIOR
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(self.STEP_MS)
        
        self.direction = 1
        self.is_walking = False
        self.chat_bubble = ChatBubble(self)

        # 6. CONSCIOUSNESS (The new Brain Loop)
        self.boredom = 0
        self.energy = 100
        self.happiness = 100
        self.is_sleeping = False
        self.emotion = "neutral" # What Digit feels in what it is saying
        self.talk_timer = QTimer(self) # Runs while Digit is talking
        self.talk_timer.setSingleShot(True)
        self.talk_timer.timeout.connect(self.finish_talking)
        self.vision_thread = None
        self.thought_worker = None
        self.audio_thread = None
        self.wake_ears = None # Waits for the wake word, if the user wants that
        self.is_called = False # The wake word was just heard, and the user talks
        self.listens_since = 0
        self.converse_timer = QTimer(self) # Until Digit listens again in a conversation
        self.converse_timer.setSingleShot(True)
        self.converse_timer.timeout.connect(self.continue_conversation)
        self.weather_worker = None
        self.hotkey_listener = None
        self.open_mic_active = False
        self.open_mic_timer = QTimer(self)
        self.open_mic_timer.setSingleShot(True)
        self.open_mic_timer.timeout.connect(self.open_mic_loop)
        self.system_monitor = SystemMonitor()
        
        # Input Controller (for Media Keys - more reliable on Windows)
        try:
            self.keyboard_controller = keyboard.Controller()
        except Exception as e:
            print(f"Keyboard Controller Init Failed: {e}")
            self.keyboard_controller = None
        
        self.last_mouse_pos = pyautogui.position() if pyautogui else (0,0)
        self.last_activity_time = time.time()
        self.mind = mind.Mind()
        self.last_decision = time.monotonic()
        self.last_progress = (0, 0) # Where Digit was on its way to somewhere, and when it got there
        self.decide_timer = QTimer(self)
        self.decide_timer.setSingleShot(True)
        self.decide_timer.timeout.connect(self.live)
        self.decide_timer.start(8000)
        self.typing = typing_reactions.TypingReactions(self)
        self.mischief = mischief.Mischief(self) # Plays with the desktop
        self.chess = chess_match.ChessMatch(self) if chess_match else None
        self.chess_training = chess_training.Training(self) if chess_match else None # Practices while nobody is there
        self.quest = quest.Quest(self, save_json, start_thread) # A role-playing game on the desktop
        self.battle = battle.Battle(self) # Now and then, bad portals open
        self.dancer = dancing.Dancer(self) # Dances when music plays
        if hasattr(self.battle, "finished"): self.battle.finished.connect(self.chat_bubble.core.diary.note_battle)
        self.core = self.chat_bubble.core
        self.learner = core_review.Learner(self) # Lets the core learn while Digit sleeps
        self.photo = photo.PhotoMode(self, start_thread) # Poses, pictures and clips
        self.weapons = weapons.Weapons(self) # A blade and a cannon in its arms
        self.tricks = tricks.Tricks(self, is_speaking, save_json) # What the user taught Digit
        self.pc = pc_tasks.PcTasks(self, start_thread)
        self.movies = movies.Movies(self, start_beeping) # Rare moments from famous films
        self.lamp = lamp.Lamp(self) # In its chest
        self.plant = plant.Plant(self) # Finds one, and takes care of it
        self.shortcut_pressed.connect(self.handle_shortcut)
        self.assistant = assistant.Assistant(self, save_json, start_thread, lambda text: speak(text, words=True))
        self.focus = self.assistant.focus # While it is active, Digit stays quiet
        self.jukebox = jukebox.Jukebox(self, save_json, start_thread) # Finds and plays songs, and has favorites
        self.reading = reading.Reading(self, start_thread) # Reads what the user gives it
        self.playground = playground.Playground(self, save_json, start_thread) # Writes small programs and tries them
        self.mimic = mimic.Mimic(self) # Copies the user's mouse, words and sayings
        self.updates = updates.Updates(self, start_thread) # Finds and installs new versions
        self.curiosity = curiosity.Curiosity(self, start_thread) # Its interests, questions and opinions

        # Load Config
        self.config = {
            "pet_name": "Digit",
            "chat_model": "llama3.2",
            "vision_model": "llama3.2-vision",
            "character": self.DEFAULT_CHARACTER,
            "character_size": "Medium",
            "colors": {}, # What the user picked for each character, see colors.py
            "robot_number": lore.DEFAULT_NUMBER,
            "idle_timeout": 5,
            "boredom_rate": 5,
            "movie_moments": True,
            "own_plant": True,
            "update_check": False, # Once a day, by itself. See updates.py
            "rundown_auto": False,
            "rundown_weather": False,
            "weather_city": "",
            "focus_minutes": assistant.focus.DEFAULT_MINUTES,
            "break_minutes": assistant.focus.DEFAULT_BREAK,
            "focus_shows_time": True,
            "notice_typing": True,
            "core_learning": True,
            "mischief": mischief.DEFAULT_HOW_OFTEN,
            "mischief_icons": 6,
            "mischief_off": [],
            "lair_open": False,
            "lair_style": lair.AUTO,
            "lair_decorates": True,
            "lair_follows_mouse": True,
            "battle": battle.DEFAULT_HOW_OFTEN,
            "pose_for_print_screen": True,
            "battle_strength": battle.DEFAULT_STRENGTH,
            "music": dancing.DEFAULT_HOW_OFTEN,
            "own_music": False,
            "own_music_volume": jukebox.QUIET,
            "own_music_often": jukebox.DEFAULT_HOW_OFTEN,
            "music_folders": [],
            "mic_mode": "Manual (Right Click)",
            "wake_word": False,
            "wake_phrase": "", # Empty: "Hey" and Digit's name
            "tts_speed": 100,
            "voice": voice.DEFAULT,
            "voice_volume": 100,
            "sound_volume": sounds.DEFAULT_VOLUME,
            "muted": False,
            "continuous_conversation": False,
            "system_prompt": persona.DEFAULT_PROMPT,
            "apps_map": dict(app_control.DEFAULT_APPS)
        }
        self.load_config()
        self.apply_settings(self.config) # Apply initial settings
        
        # Load State (Soul)
        self.load_state()
        self.last_save = time.monotonic()
        QApplication.instance().commitDataRequest.connect(lambda *_: self.save_state()) # Windows shuts down
        
        # Life Timer
        self.life_timer = QTimer(self)
        self.life_timer.timeout.connect(self.life_tick)
        self.life_timer.start(self.LIFE_TICK_MS)

    def load_config(self):
        if os.path.exists("config.json"):
            try:
                with open("config.json", "r") as f:
                    saved = json.load(f)
                    # Merge saved config into default (preserves new keys if defaults updated)
                    self.config.update(saved)
                    if self.config["system_prompt"] == persona.OLD_DEFAULT_PROMPT:
                        self.config["system_prompt"] = persona.DEFAULT_PROMPT
                    # Digit's look is now added by describe_look(), to fit the character it wears
                    self.config["system_prompt"] = self.config["system_prompt"].replace(persona.OLD_LOOK_LINE, "").replace(persona.OLD_CREATOR_LINE, persona.NEW_CREATOR_LINES).replace(persona.OLD_STORY, persona.NEW_STORY)
            except Exception as e:
                print(f"Config Load Error: {e}")
        app_control.upgrade_apps(self.config)

    def load_state(self):
        self.banter = banter.Banter()
        self.banter.choose = lambda lines: self.core.choose_line(lines, random)
        self.core.lines = [line for _, line in banter.all_lines()]
        self.mind.fondness = self.core.fondness
        if os.path.exists("pet_state.json"):
            try:
                with open("pet_state.json", "r") as f:
                    state = json.load(f)
                    self.energy = state.get("energy", 100)
                    self.happiness = state.get("happiness", 100)
                    self.boredom = state.get("boredom", 0)
                    self.banter.used = state.get("used_jokes", [])
                    self.banter.rare_moments = state.get("rare") or {"murder": state.get("last_murder", 0), "droid": state.get("last_droid", 0)}
                    self.movies.load(state.get("movies", {}))
                    self.plant.load(state.get("plant", {}), found_today=self.movies.plant_until)
                    self.mind.load(state.get("mind", {}))
                    self.battle.load(state.get("battle", {}))
                    last_seen = state.get("last_seen", time.time())
                    
                    # Offline Calculation
                    elapsed = time.time() - last_seen
                    hours_passed = elapsed / 3600
                    
                    # Recharge Energy
                    recharge = int(hours_passed * self.ENERGY_RECHARGE_PER_HOUR)
                    self.energy = min(100, self.energy + recharge)
                    
                    # Calms down (5 per hour), but never starts out sad
                    calmed = int(hours_passed * 5)
                    self.happiness = max(self.CONTENT, self.happiness - calmed)
                    
                    print(f"Soul Loaded: Offline for {hours_passed:.1f}h.")
                    print(f"  - Recharged {recharge}% Energy.")
                    print(f"  - Current: Energy={self.energy:.0f}, Happiness={self.happiness:.0f}")
            except Exception as e:
                print(f"State Load Error: {e}")

    def save_state(self):
        state = {
            "energy": self.energy,
            "happiness": self.happiness,
            "boredom": self.boredom,
            "used_jokes": self.banter.used,
            "rare": self.banter.rare_moments,
            "movies": self.movies.save(),
            "plant": self.plant.save(),
            "mind": self.mind.save(),
            "battle": self.battle.save(),
            "last_seen": time.time()
        }
        try:
            save_json("pet_state.json", state)
            print("Soul Saved.")
        except Exception as e:
            print(f"State Save Error: {e}")

    def closeEvent(self, event):
        super().closeEvent(event)
        self.quit_app() # Qt doesn't quit by itself when a tool window closes

    def apply_settings(self, new_config):
        self.config = new_config
        self.boredom_rate = self.config["boredom_rate"]
        set_voice(self.config)
        
        self.apply_look()

        if self.chess: self.chess.settings_changed()
        self.photo.apply(self.config)
        self.plant.settings_changed()
        self.dancer.apply()
        self.jukebox.apply()
        self.lair.apply()
        self.core.learning = self.config.get("core_learning", True)

        # Apply System Logging
        if self.system_monitor:
            self.system_monitor.set_logging(self.config.get("enable_logging", False))
        
        self.save_config()
            
        # Apply Mic Mode
        mode = self.config["mic_mode"]
        print(f"Applying Mic Mode: {mode}")
        
        # Reset Listeners
        if self.hotkey_listener:
            self.hotkey_listener.stop()
            self.hotkey_listener = None
        self.open_mic_active = False
        self.open_mic_timer.stop()
        
        wants_hotkey = "Hotkey" in mode
        # On Windows this also waits for the hotkey, without seeing any other key
        self.typing.apply(self.config.get("notice_typing", True), self.shortcut_pressed.emit if wants_hotkey else None)
        if wants_hotkey and not typing_sense.IS_WINDOWS:
            self.setup_hotkey()
        elif "Open Mic" in mode:
            self.open_mic_active = True
            self.open_mic_timer.start(1000) # Start loop
        self.apply_wake_word()

    def apply_wake_word(self):
        """Starts, changes or ends the waiting for the wake word, as the settings say."""
        phrase = wake.chosen_phrase(self.config)
        if not self.config.get("wake_word") or "Open Mic" in self.config["mic_mode"] or not wake.advice(phrase)[0]: phrase = ""
        ears = self.wake_ears
        if ears and ears.isRunning() and ears.phrase == phrase: return
        self.stop_wake_word()
        if not phrase: return
        ears = self.wake_ears = wake.WakeEars(phrase, self.covers_wake_word)
        # An old one can still send something while it ends
        def on(signal, answer): signal.connect(lambda *said: answer(*said) if self.wake_ears is ears else None)
        on(ears.woke, self.handle_wake_word)
        on(ears.waits, lambda: self.sounds.play("beep_ask", even_if_listening=True))
        on(ears.heard, self.handle_wake_request)
        on(ears.was_nothing, lambda: self.handle_wake_request(""))
        on(ears.cannot_hear, self.handle_no_wake_word)
        start_thread(ears)

    def stop_wake_word(self):
        if self.wake_ears: self.wake_ears.stop()
        self.wake_ears, self.is_called = None, False

    def covers_wake_word(self):
        """Whether Digit would hear itself, or already listens. The thread of the wake word asks this."""
        thread = self.audio_thread
        return is_speaking() or time.monotonic() - speech_ended < 0.4 or bool(thread and thread.isRunning())

    def handle_wake_word(self):
        print("Heard the wake word.")
        self.is_called = True
        self.converse_timer.stop()
        self.listens_since = time.monotonic()
        self.last_activity_time = time.time()
        if self.is_sleeping: self.wake_up(force=True, quiet=True)
        self.set_sprite("thinking") # Look like listening

    def handle_wake_request(self, text):
        """text: what followed the wake word, or "" if nothing did."""
        self.is_called = False
        if text: self.handle_listening_result(text)
        else: self.set_sprite(self.resting_face())

    def handle_no_wake_word(self, message):
        self.stop_wake_word()
        self.set_sprite(self.resting_face())
        self.show_chat()
        self.chat_bubble.append_message("ai", message)

    def set_wake_word(self, on):
        self.config["wake_word"] = on
        self.save_config()
        self.apply_wake_word()

    def save_config(self):
        try:
            save_json("config.json", self.config)
        except OSError as e:
            print(f"Config Save Error: {e}")

    def handle_shortcut(self):
        print("Hotkey Triggered!")
        self.start_listening()

    def setup_hotkey(self):
        """For Linux and Mac. pynput sees every key, so Windows uses typing_sense.py instead."""
        def on_activate():
            print("Hotkey Triggered!")
            # We need to trigger this on the main thread
            # pynput runs on a separate thread. 
            # QMetaObject.invokeMethod is one way, or we use a flag.
            # Simplest safe way in PyQt without complex signals setup in this snippet:
            # We'll just call start_listening. 
            # WARNING: Calling GUI methods from non-GUI thread is dangerous.
            # We should emit a signal. But DesktopPet is a QMainWindow.
            # Let's use a hack: set a flag and check it in animate or life_tick? 
            # No, let's do it properly. We need a signal.
            # Since we are in the class, we can't easily add a signal dynamically.
            # We'll rely on `QTimer.singleShot` with 0 delay which pushes to event loop.
            QTimer.singleShot(0, self.start_listening)

        try:
            self.hotkey_listener = keyboard.GlobalHotKeys({
                '<ctrl>+<shift>+l': on_activate
            })
            self.hotkey_listener.start()
            print("Hotkey Listener Started (Ctrl+Shift+L)")
        except Exception as e:
            print(f"Hotkey Error: {e}")

    def open_mic_loop(self):
        """Checks if we should listen, and if so, starts listening."""
        if not self.open_mic_active: return
        if self.audio_thread and self.audio_thread.isRunning():
            # Already listening or processing
            self.open_mic_timer.start(1000)
            return
            
        # Don't listen while asleep (it would wake Digit), speaking or thinking
        if self.is_sleeping or self.is_thinking() or self.talk_timer.isActive() or is_speaking():
            # Wait and try again
            self.open_mic_timer.start(2000)
        else:
            print("Open Mic: Starting listen cycle...")
            self.start_listening()

    def is_thinking(self):
        """True while a model is working on a reply, a look at the screen or a thought."""
        workers = (self.chat_bubble.ai_thread, self.chat_bubble.tidy_worker, self.pc.worker, self.vision_thread, self.thought_worker, self.playground.coder)
        return any(w is not None and w.isRunning() for w in workers)

    def contextMenuEvent(self, event):
        self.show_menu(event.globalPos())

    def show_menu(self, where):
        menu = QMenu(self)
        
        # Dynamic Mic Options
        if self.config.get("mic_mode") == "Open Mic (Continuous)":
            if self.open_mic_active:
                action_stop = QAction("🛑 Stop Listening", menu)
                action_stop.triggered.connect(self.stop_listening)
                menu.addAction(action_stop)
            else:
                action_start = QAction("🎤 Start Listening", menu)
                action_start.triggered.connect(self.start_looping_mic)
                menu.addAction(action_start)
        else:
            action_listen = QAction("🎤 Listen", menu)
            action_listen.triggered.connect(self.start_listening)
            menu.addAction(action_listen)
            action_wake = QAction(f"👂 Wait for \"{wake.chosen_phrase(self.config)}\"", menu)
            action_wake.setCheckable(True)
            action_wake.setChecked(self.config.get("wake_word", False))
            action_wake.triggered.connect(self.set_wake_word)
            menu.addAction(action_wake)
        
        if self.battle.is_active:
            action_play = QAction("🏳️ Stop the battle", menu)
            action_play.triggered.connect(self.battle.put_back)
            menu.addAction(action_play)
        elif self.mischief.is_active:
            action_play = QAction("↩️ Put everything back", menu)
            action_play.triggered.connect(self.mischief.put_back)
            menu.addAction(action_play)
        elif self.mischief.allowed():
            action_play = QAction("🎲 Play with my desktop", menu)
            action_play.triggered.connect(lambda: self.play_from_menu())
            menu.addAction(action_play)

        menu.addSeparator()
        self.assistant.fill_menu(menu)
        menu.addAction("📖 Give me something to read").triggered.connect(lambda: self.reading.pick())
        self.jukebox.fill_menu(menu)
        self.movies.fill_menu(menu)
        menu.addSeparator()

        action_game = QAction("🎮 Play a game", menu)
        action_game.triggered.connect(self.offer_games)
        menu.addAction(action_game)

        action_photo = QAction("📷 Photo mode", menu)
        action_photo.triggered.connect(lambda: self.photo.open())
        menu.addAction(action_photo)

        if self.chess:
            action_chess = QAction("♟️ Play chess", menu)
            action_chess.triggered.connect(self.play_chess)
            menu.addAction(action_chess)

        menu.addAction("🐉 Play Desktop Quest").triggered.connect(self.play_quest)

        self.lair.fill_menu(menu)
        action_mute = QAction("🔊 Unmute" if self.config.get("muted") else "🔇 Mute", menu)
        action_mute.triggered.connect(lambda: self.set_muted(not self.config.get("muted")))
        menu.addAction(action_mute)

        action_settings = QAction("⚙️ Settings", menu)
        action_settings.triggered.connect(self.open_settings)
        menu.addAction(action_settings)
        
        action_quit = QAction("❌ Close", menu)
        action_quit.triggered.connect(self.quit_app)
        menu.addAction(action_quit)
        
        menu.exec(where)
        menu.deleteLater()

    def answer_dance(self, name):
        """name: a move, "" for any, or "stop". Returns what to say."""
        if name == "stop": return self.dancer.ask_to_stop()
        self.core.asked_for("groove")
        return self.dancer.ask(name)

    def set_muted(self, muted):
        self.config["muted"] = muted
        set_voice(self.config)
        self.save_config()

    def play_from_menu(self):
        problem = self.mischief.start(asked=True)
        if problem: self.say(problem)

    def open_settings(self):
        dialog = SettingsDialog(self, self.config)
        if not dialog.exec(): # Another voice or other colors may have been tried out
            set_voice(self.config)
            self.dress()
        dialog.deleteLater()

    def offer_games(self):
        if self.is_sleeping: self.wake_up(force=True)
        self.open_chat()
        self.chat_bubble.handle_game_answer(self.chat_bubble.games.start("menu"))

    def play_quest(self):
        """Opens the role-playing game over the desktop, with the saved party if there is one."""
        if self.is_sleeping: self.wake_up(force=True)
        self.chat_bubble.hide()
        self.hide_game.stop()
        self.mischief.end_now()
        if self.chess and self.chess.is_open: self.chess.window.showMinimized()
        self.quest.open()

    def play_chess(self):
        """Opens the board, with the game that isn't finished yet if there is one."""
        if self.is_sleeping: self.wake_up(force=True)
        self.chat_bubble.hide()
        self.hide_game.stop()
        self.mischief.end_now()
        self.quest.close()
        before, how = self.core.diary.last("chess"), self.chess.open()
        emotion, line = self.chess.opening_words() if how == "start" else self.banter.pick(chess_match.LINES[how])
        if how == "start" and before and time.time() - before["when"] > 1800:
            line = f"{line} {diary.after('Last time,', before['text'])}"
        self.chat_bubble.add_remark(line)
        self.chat_bubble.chat_history[-1]['local'] = True # It can hold a line from the diary
        self.say(line, emotion)

    def quit_app(self):
        self.save_state()
        ears = self.wake_ears
        self.stop_wake_word()
        if ears: ears.wait(3000)
        self.movies.shut_down()
        self.plant.end_now()
        self.photo.shut_down()
        self.assistant.shut_down()
        self.pc.shut_down()
        self.quest.shut_down()
        self.lair.shut_down()
        if self.chess: self.chess.shut_down()
        if self.chess_training: self.chess_training.stop(wait=True)
        self.learner.stop()
        self.dancer.shut_down()
        self.jukebox.shut_down()
        self.reading.shut_down()
        self.playground.shut_down()
        self.updates.shut_down()
        self.curiosity.shut_down()
        self.core.save()
        if self.chat_bubble.tidy_worker:
            self.chat_bubble.tidy_worker.wait() # Let it finish moving files
        if self.hotkey_listener:
            self.hotkey_listener.stop()
        self.timer.stop()
        self.twin.close()
        self.remove_body()
        QApplication.quit()

    def stop_listening(self):
        self.open_mic_active = False
        self.open_mic_timer.stop()
        print("Open Mic: Stopped by user.")
        self.set_sprite(self.resting_face())

    def start_looping_mic(self):
        self.open_mic_active = True
        self.open_mic_loop()

    def start_listening(self):
        # Auto-wake if sleeping
        if self.is_sleeping:
            self.wake_up(force=True)

        # If already listening, ignore
        if self.is_called or self.audio_thread and self.audio_thread.isRunning():
            return

        self.set_sprite("thinking") # Look like listening
        # speak("I'm listening...") # removed so Open Mic isn't annoying
        
        self.audio_thread = AudioListener()
        self.audio_thread.transcription_ready.connect(self.handle_listening_result)
        self.audio_thread.error_occurred.connect(self.handle_listening_error)
        self.audio_thread.cannot_hear.connect(self.handle_cannot_hear)
        self.listens_since = time.monotonic()
        start_thread(self.audio_thread)

    def handle_listening_result(self, text):
        if is_own_voice(text, self.listens_since):
            self.handle_listening_error("That was me.")
            return
        if self.sounds.last_at > self.listens_since and re.fullmatch(r"(?:(?:h+m+|m+|u+h+|a+h+|o+h+)\W*)+", text, re.IGNORECASE):
            self.handle_listening_error("That was one of my sounds.")
            return
        print(f"Heard: {text}")
        # Open chat bubble with this text as if user typed it
        self.show_chat()
        self.chat_bubble.input.setText(text)
        self.chat_bubble.send_message()
        self.set_sprite(self.resting_face())
        
        # If Open Mic, loop continues via the timer in open_mic_loop checking status
        if self.open_mic_active:
             self.open_mic_timer.start(100)

    def handle_listening_error(self, error_msg):
        # print(error_msg) # Reduce spam for open mic
        self.set_sprite(self.resting_face())
        # If Open Mic, keep trying (less often if the mic is failing)
        if self.open_mic_active:
             self.open_mic_timer.start(5000 if error_msg.startswith("Audio Error") else 100)

    def handle_cannot_hear(self, message):
        self.stop_listening() # Open Mic would fail again and again
        self.show_chat()
        self.chat_bubble.append_message("ai", message)

    def show_weather(self, weather):
        if weather:
            self.show_chat()
            self.chat_bubble.append_message("ai", f"☁️ {weather}")
            speak(rundown.spoken_weather(weather))
        else:
            self.chat_bubble.append_message("ai", "I couldn't check the weather right now.") # Also for when Digit is muted
            speak("I couldn't check the weather right now.")

    def trigger_reminder(self, message):
        self.assistant.tell(assistant.planner.Answer(f"Reminder: {message}", "happy", move="wave"))

    def execute_command(self, token):
        print(f"Executing Tool: {token}")
        try:
            # Media Controls
            if token == "{{MEDIA_PLAY_PAUSE}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "play-pause"], check=True)
                        print("playerctl: play-pause")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_play_pause)
                else:
                    # Windows/Mac (Prefer pynput over pyautogui for media keys)
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_play_pause)

            elif token == "{{MEDIA_NEXT}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "next"], check=True)
                        print("playerctl: next")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_next)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_next)

            elif token == "{{MEDIA_PREV}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "previous"], check=True)
                        print("playerctl: previous")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_previous)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_previous)

            elif token == "{{MEDIA_VOL_UP}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "volume", "0.05+"], check=True)
                        print("playerctl: volume up")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_volume_up)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_volume_up)

            elif token == "{{MEDIA_VOL_DOWN}}":
                if sys.platform == 'linux':
                    try:
                        subprocess.run(["playerctl", "volume", "0.05-"], check=True)
                        print("playerctl: volume down")
                    except (FileNotFoundError, subprocess.CalledProcessError):
                        if self.keyboard_controller:
                            self.keyboard_controller.tap(keyboard.Key.media_volume_down)
                else:
                    if self.keyboard_controller:
                        self.keyboard_controller.tap(keyboard.Key.media_volume_down)
            
            elif token == "{{GO_TO_SLEEP}}":
                self.enter_sleep()

            elif token in ("{{MUTE}}", "{{UNMUTE}}"):
                self.set_muted(token == "{{MUTE}}")

            # App Controls
            elif token.startswith("{{OPEN_APP:"):
                app_name = token.replace("{{OPEN_APP:", "").replace("}}", "").strip()
                self.core.count(f"app:{app_name}")
                app_control.open_app(self.config["apps_map"], app_name)
                
            elif token.startswith("{{CLOSE_APP:"):
                app_name = token.replace("{{CLOSE_APP:", "").replace("}}", "").strip()
                app_control.close_app(self.config["apps_map"], app_name)

            # Web Search
            elif token.startswith("{{SEARCH:"):
                query = token.replace("{{SEARCH:", "").replace("}}", "").strip()
                print(f"Searching: {query}")
                webbrowser.open(f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}")
            
            # Weather
            elif token.startswith("{{WEATHER:"):
                location = token.replace("{{WEATHER:", "").replace("}}", "").strip()
                print(f"Checking weather for: {location}")
                self.weather_worker = WeatherWorker(location)
                self.weather_worker.weather_ready.connect(self.show_weather)
                start_thread(self.weather_worker)

            # Reminders
            elif token.startswith("{{REMIND:"):
                # Format: {{REMIND: 60 message...}}
                content = token.replace("{{REMIND:", "").replace("}}", "").strip()
                parts = content.split(" ", 1)
                if len(parts) >= 2:
                    try:
                        seconds = int(parts[0])
                        msg = parts[1]
                        print(f"Setting reminder for {seconds}s: {msg}")
                        self.assistant.plan.remind(datetime.now() + timedelta(seconds=seconds), msg[:1].upper() + msg[1:])
                    except ValueError:
                        print("Reminder Error: Invalid time format")
                
        except app_control.AppError as e:
            print(f"App Error: {e}")
            self.chat_bubble.append_message("ai", str(e))
        except Exception as e:
            print(f"Command Error: {e}")

    # --- LOOK ---
    @classmethod
    def list_characters(cls, current):
        """(name, value of the "character" setting) for each look in Settings. "" means the sprites."""
        found = [("Digit (3D)", current if bodies.is_body(current) else cls.DEFAULT_CHARACTER), ("Classic sprites (least memory)", "")]
        if VrmBody is not None:
            for path in sorted(CHARACTERS.rglob("*.vrm")):
                value = path.relative_to(CHARACTERS.parent).as_posix()
                if not bodies.is_body(value):
                    found.append((path.stem, value))
        if current not in [value for _, value in found]:
            found.append((os.path.splitext(os.path.basename(current))[0], current))
        return found

    def apply_look(self):
        """Shows the character and size from the settings."""
        character = self.config.get("character", "")
        if not character or VrmBody is None:
            self.character_timer.stop()
            self.remove_body()
            self.wear_sprites()
            return
        if self.body is None:
            self.body = VrmBody(self)
            self.body.loaded.connect(self.handle_character_loaded)
            self.body.failed.connect(self.handle_character_failed)
            self.body.played.connect(self.sounds.play_move)
            self.wear_body()
        elif self.label.isHidden():
            self.wear_body() # The size may have changed
        if self.teleport and self.teleport.changes == character: return # On its way
        if character not in (self.shown_character, self.wanted_character):
            if bodies.is_body(character) and bodies.is_body(self.shown_character) and self.change_in_portal(character): return
            self.load_character(character)
        elif not self.wanted_character:
            self.dress()

    def load_character(self, character):
        """Puts this character on the screen as soon as it is loaded."""
        self.wanted_character = character
        self.body.load_character(CHARACTERS.parent / character, colors.chosen(self.config, character), self.robot_number())
        self.character_timer.start(self.CHARACTER_TIMEOUT_MS)

    def change_in_portal(self, character):
        """Digit walks into a portal and comes out of it in another body. Returns False if it can't now."""
        return not self.is_acting() and self.start_teleport(self.place(), self.x_pos + self.wide / 2, changes=character)

    def is_acting(self):
        """Whether Digit is in the middle of something that its present body has begun."""
        return any(each.is_active for each in (self.dancer, self.mischief, self.battle, self.weapons, self.photo, self.movies, self.plant, self.lair)) or self.hide_game.active

    def change_body(self, wanted, reply):
        """What the user asked for in the chat, as bodies.find() understood it. Returns what to say."""
        worn = self.shown_character if self.body and self.label.isHidden() else ""
        every = bodies.every()
        if wanted == "which": return bodies.list_them(worn)
        if VrmBody is None or not every: return "I can't change my body on this computer."
        if self.teleport or self.wanted_character: return "Hold on, I'm still changing!"
        if wanted == "next":
            at = next((i for i, body in enumerate(every) if body.character == worn), -1)
            body = every[(at + 1) % len(every)]
        else:
            body = next(body for body in every if body.folder == wanted)
        if body.character == worn: return "This is the only body I have so far." if wanted == "next" else f"I'm already wearing my {body.title} body!"
        self.config["character"] = body.character
        self.save_config()
        self.apply_look()
        return reply

    def dress(self, picked=None, number=None):
        """Puts on these colors and this number, or the ones from the settings."""
        if not (self.body and self.shown_character): return
        if picked is None: picked = colors.chosen(self.config, self.shown_character)
        by_piece = self.movies.suits_up(picked)
        self.body.dress(picked, number or self.robot_number(), by_piece)
        if by_piece: self.sounds.play("suit")
        self.lair.apply()
        for each in self.portals or (): each.paint(self.body.effects.get("portal", {}).get("colors", each.NORMAL))
        if self.blast: self.blast.paint(self.body.effects.get("jets", {}).get("colors", self.blast.NORMAL))

    def energy_color(self):
        """The color of what glows on Digit."""
        return self.body.effects["weapons"].get("color", "#63ecff") if self.has_effect("weapons") else "#63ecff"

    def change_look(self, change, reply):
        """What the user asked for in the chat, as colors.find() understood it. Returns what to say."""
        if "unknown" in change or "unknown number" in change: return reply
        if not self.has_effect("number" if "number" in change else "colors"): return "This look can't change that. My robot body can, in Settings > Look."
        if "number" in change:
            self.config["robot_number"] = change["number"]
        else:
            picked = colors.SETS[change["set"]] if "set" in change else None
            wears = {part: color for part, color in zip(colors.PARTS, picked) if color} if picked else {**colors.chosen(self.config, self.shown_character), **change}
            self.config["colors"] = {**(self.config.get("colors") or {}), colors.key(self.shown_character): wears}
        self.save_config()
        self.movies.suiting = None # The user may have changed their mind on the way into the suit
        self.dress()
        return reply

    def resize_to(self, wide, tall):
        # Kept, because Qt changes the real size for a moment between screens with different scaling
        self.wide, self.tall = wide, tall
        self.setFixedSize(wide, tall)

    def keep_feet(self, change):
        """Runs a change of size with Digit's feet in the same place."""
        before = (self.x_pos + self.wide / 2, self.y_pos + self.feet) if hasattr(self, "feet") else None
        change()
        if before: self.x_pos, self.y_pos = before[0] - self.wide / 2, before[1] - self.feet

    def wear_sprites(self):
        def change():
            sprite = self.sprites[self.current_sprite_name]
            self.label.setPixmap(sprite)
            self.label.show()
            self.resize_to(sprite.width(), sprite.height())
            self.setMask(sprite.mask())
            # The sprite's feet, without the empty space below them
            shape = QRegion(self.sprites["idle"].mask()).boundingRect()
            self.feet = shape.bottom() + 1
            self.side_space = shape.left() # Empty space beside Digit, which may leave the screen
            self.walk_speed = self.WALK_SPEED
        self.keep_feet(change)
        self.let_clicks_through(False)
        if self.body: self.body.hide()

    def wear_body(self):
        def change():
            height = self.CHARACTER_SIZES.get(self.config.get("character_size"), self.CHARACTER_SIZES["Medium"])
            self.label.hide()
            self.clearMask()
            build = bodies.build(self.body.effects)
            height = round(height * build["size"])
            margin = self.body.floor_margin(height)
            self.resize_to(max(self.LEAST_WIDTH, round(height * build["width"])), height + margin)
            self.body.set_floor_margin(margin)
            self.body.setGeometry(0, 0, self.wide, self.tall)
            self.body.show()
            self.feet = height
            self.side_space = round(self.wide / 2 - height * build["half"])
            smallness = min(1, height / self.FULL_SPEED_FROM)
            self.walk_speed = self.BODY_WALK_SPEED * build["pace"] * smallness ** 0.7
            self.fly_limit = self.FLY_SPEED * smallness ** 0.4
        self.keep_feet(change)
        self.shown_walk = None
        self.timer.start(self.BODY_STEP_MS)

    def remove_body(self):
        if self.body is None: return
        self.movies.end_now()
        self.lair.close(quick=True)
        self.plant.end_now()
        self.photo.stop()
        self.mischief.end_now()
        self.battle.end_now()
        self.weapons.end_now()
        self.hide_game.stop()
        self.hover_timer.stop()
        self.remove_scorch_marks()
        self.remove_blast()
        self.remove_portals()
        self.sounds.use(None)
        self.body.shut_down()
        self.body.deleteLater()
        self.body = self.shown_character = self.wanted_character = None
        self.timer.setInterval(self.STEP_MS)

    def handle_character_loaded(self, details):
        print(f"Character Loaded: {details['name'] or self.wanted_character}")
        self.character_timer.stop()
        self.hide_game.stop()
        self.movies.end_now()
        self.plant.end_now()
        self.weapons.end_now()
        self.shown_character, self.wanted_character = self.wanted_character, None
        self.sounds.use(CHARACTERS.parent / self.shown_character)
        self.wear_body()
        self.set_sprite(self.current_sprite_name)
        self.body.play("wave")
        self.lair.handle_character()
        self.lamp.show(new_body=True)

    def handle_character_failed(self, message):
        """Keeps the character on screen, or shows the sprites if there is none."""
        print(f"Character Error ({self.wanted_character or self.shown_character}): {message}")
        self.character_timer.stop()
        keeps_old = self.shown_character and self.body.is_ready
        if self.shown_character and not keeps_old: # It worked until now, so it may work again
            self.crashes = [at for at in self.crashes if time.monotonic() - at < 3600] + [time.monotonic()]
            if len(self.crashes) <= 3:
                QTimer.singleShot(60000, self.apply_look)
                message += " I'll try again in a minute."
        if keeps_old:
            self.wanted_character = None
            self.config["character"] = self.shown_character
            self.save_config()
        else:
            QTimer.singleShot(0, self.apply_failed_look) # The body can't be removed inside its own signal
        self.chat_bubble.append_message("ai", f"I couldn't use that 3D character. {message}")

    def apply_failed_look(self):
        """Falls back to the sprites. The setting stays, so the next start tries again."""
        self.remove_body()
        self.wear_sprites()

    def handle_slow_character(self):
        print("Character Error: loading takes too long, showing the sprites for now.")
        if not self.shown_character: self.wear_sprites()

    def dragEnterEvent(self, event):
        if self.dropped_character(event) or self.reading.readable(event.mimeData()):
            event.setDropAction(Qt.DropAction.CopyAction) # The file stays where it is
            event.accept()

    def dropEvent(self, event):
        path = self.dropped_character(event)
        if path:
            self.config["character"] = path
            self.save_config()
            self.apply_look()
            return
        papers = self.reading.readable(event.mimeData())
        if papers:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            QTimer.singleShot(0, lambda: self.reading.dropped(papers)) # First the other program gets its answer

    def dropped_character(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls()]
        return next((path for path in paths if path.lower().endswith(".vrm")), None) if VrmBody else None

    def let_clicks_through(self, passes):
        """Whether clicks reach what is behind Digit's window. Sprites use a mask instead."""
        if passes != self.passes_clicks and self.windowHandle():
            self.passes_clicks = passes
            self.windowHandle().setFlag(Qt.WindowType.WindowTransparentForInput, passes)

    def pose_body(self, face):
        """Shows one of the sprite faces on the 3D character, which has more emotions."""
        if face in ("thinking", "sleeping"):
            self.body.set_mood(face)
        elif self.talk_timer.isActive():
            mood = {"neutral": "idle", "happy": "excited"}.get(self.emotion, self.emotion)
            self.body.set_mood(mood, talking=True)
        elif self.stumble_timer.isActive():
            self.body.set_mood("surprised")
        elif self.typing.face:
            self.body.set_mood(self.typing.face)
        else:
            # Happy eyes are closed on many characters, so a good mood alone looks content.
            # Characters without a "content" face look neutral.
            self.body.set_mood("sad" if face == "sad" else "content")

    def set_sprite(self, name):
        """Changes Digit's face, on the sprite or the 3D character."""
        if self.body and name in self.sprites:
            self.current_sprite_name = name
            self.pose_body(name)
            if self.label.isHidden(): return
            self.label.setPixmap(self.sprites[name]) # Shown until the character has loaded
            self.setMask(self.sprites[name].mask())
        elif name in self.sprites and name != self.current_sprite_name:
            self.current_sprite_name = name
            self.label.setPixmap(self.sprites[name])
            self.setMask(self.sprites[name].mask())
            self.label.repaint() # Right now, also before slow work

    def resting_face(self):
        """The face Digit wears when it isn't busy."""
        if self.is_sleeping: return "sleeping"
        if self.talk_timer.isActive(): return self.EMOTION_SPRITES.get(self.emotion, "speaking")
        if self.typing.face: return typing_reactions.SPRITE_FACES[self.typing.face] # A passing feeling
        if self.happiness > 80: return "excited"
        if self.happiness < 30: return "sad"
        return "idle"

    def describe_mood(self):
        return persona.describe_mood(self.happiness, self.energy, time.localtime().tm_hour) + (self.chess.describe() if self.chess else "") + self.quest.describe()

    def say(self, text, emotion=None, whisper=False, sound=None):
        """Speaks the text and shows the emotion in it while talking. sound: one of the character's
        sounds that already says it, in a voice for that moment."""
        self.emotion = emotion or emotions.find_emotion(text) or "neutral"
        seconds = self.sounds.play_as_voice(sound) if sound and not (beeper and beeper.on) else 0
        if seconds: note_recording(text, seconds)
        else: speak(text, whisper=whisper)
        
        # Calculate how long to keep the talking face (approx 80ms per spoken character)
        # Minimum 2.5 seconds, so an emotion can be seen, Max 10 seconds
        speed = self.config.get("tts_speed", 100) / 100
        duration = int(max(2500, min(len(emotions.speakable(text)) * 80, 10000)) / speed)
        self.talk_timer.start(duration)
        self.set_sprite(self.resting_face())
        if self.body:
            gesture = re.search(rf"\*({'|'.join(self.GESTURES)})", text, re.IGNORECASE)
            if gesture: self.body.play(self.GESTURES[gesture[1].lower()])
        
        # Continuous Conversation
        if self.config.get("continuous_conversation", False):
            # Only listen if not already listening
            if not (self.audio_thread and self.audio_thread.isRunning()):
                self.converse_timer.start(duration + 500)

    def protest(self):
        """Pounds the air like Sonny in I, Robot, and then looks hurt."""
        def hurt():
            if self.is_sleeping or not self.talk_timer.isActive() or self.emotion != "angry": return
            self.emotion = "sad"
            self.set_sprite(self.resting_face())
            if self.effects_now() and self.is_steady(): self.act_out("no")
        if "robot" in self.effects_now() and self.is_steady(): self.act_out("chop")
        QTimer.singleShot(2000, hurt)

    def finish_talking(self):
        # A new "thinking" face stays until that work is done
        if self.current_sprite_name != "thinking":
            self.set_sprite(self.resting_face())

    def continue_conversation(self):
        # Listening wakes Digit, so don't if the reply was "going to sleep"
        if self.is_sleeping: return
        if is_speaking(): # Or it would hear itself
            self.converse_timer.start(500)
        else:
            self.start_listening()

    def enter_sleep(self):
        self.hide_game.stop()
        self.stop_hovering()
        self.end_teleport()
        self.forget_way()
        self.is_sleeping = True
        self.is_walking = False
        self.set_sprite("sleeping")
        self.act_out("powerdown")
        print("Going to sleep...")
        
        # Deep Sleep: Unload VRAM
        threading.Thread(target=self.unload_vram, daemon=True).start()

    def unload_vram(self):
        # Force Ollama to unload both models by setting keep_alive to 0
        models = {
            self.config.get("chat_model", "llama3.2"),
            self.config.get("vision_model", "llama3.2-vision")
        }
        for model in models:
            try:
                data = json.dumps({
                    "model": model,
                    "keep_alive": 0
                }).encode('utf-8')
                
                # Use standard /api/generate with empty prompt
                req = urllib.request.Request(
                    "http://127.0.0.1:11434/api/generate", 
                    data=data, 
                    headers={'Content-Type': 'application/json'}
                )
                with urllib.request.urlopen(req, timeout=30) as response:
                    pass # We just wanted to send the signal
                    
                print(f"🧠 {model} (VRAM) Unloaded for Sleep.")
            except Exception as e:
                print(f"VRAM Unload Error ({model}): {e}")

    def dozed_off(self):
        """True if Digit fell asleep while a model was still working.
        Its answer should be dropped, and the model unloaded again."""
        if self.is_sleeping:
            threading.Thread(target=self.unload_vram, daemon=True).start()
        return self.is_sleeping

    def change_happiness(self, amount):
        self.happiness = max(0, min(100, self.happiness + amount))
        if amount > 0:
            self.mind.had_company()
            self.mind.liked(self.spot_here(), 0.3)
        print(f"Happiness: {self.happiness:.0f}%")

    def take_to_heart(self, text):
        """Digit is only sad for a reason: something hurtful or sad that the user says."""
        feeling = emotions.find_impact(text, self.config.get("pet_name", "Digit"))
        if feeling == "sad":
            self.happiness = min(self.happiness, self.HURT)
        elif feeling == "comforted":
            self.happiness = max(self.happiness, self.CONTENT)
        if feeling: self.set_sprite(self.resting_face())

    def settle_mood(self):
        """Brings Digit back to content, quickly from sad and slowly from cheerful."""
        hours = self.LIFE_TICK_MS / 3600000
        if self.happiness > self.CONTENT:
            self.happiness = max(self.CONTENT, self.happiness - self.CALM_DOWN_PER_HOUR * hours)
        else:
            self.happiness = min(self.CONTENT, self.happiness + self.CHEER_UP_PER_HOUR * hours)

    def wake_up(self, force=False, quiet=False):
        """quiet: without a word, because the user is talking."""
        if not self.is_sleeping: return
        
        if quiet:
            pass
        elif force:
            complaints = [
                "Ugh, five more minutes...", 
                "I was dreaming of electric sheep...", 
                "This better be important.", 
                "Yawn... I'm up, I'm up."
            ]
            speak(random.choice(complaints))
            self.change_happiness(-10)
        else:
            speak(self.learner.dream() or self.chess_training and self.chess_training.dream() or "I'm awake!")
            self.change_happiness(20)

        self.is_sleeping = False
        self.carry_on()
        self.set_sprite(self.resting_face())
        self.act_out("powerup")
        print("Waking up!")

    def notice_letting_go(self):
        """Windows doesn't always tell Digit that the mouse button came up. It would hang there, held by nobody."""
        now = time.monotonic()
        if not self.is_dragged or desktop_icons.mouse_pressed(): self.last_held = now
        elif now - self.last_held > 0.5:
            print("Nobody holds Digit anymore.")
            self.let_go()

    def animate(self):
        if taskbar.IS_WINDOWS: self.notice_letting_go()
        if not self.is_dragged and self.hide_game.step():
            self.move(round(self.x_pos), self.y_pos)
        elif not self.is_dragged and not self.throw.is_active: # A throw moves Digit by itself
            if self.return_speed is None: self.stay_on_screens()
            if self.return_speed is not None:
                self.come_back()
            elif self.hover_timer.isActive() and self.route:
                self.follow_route()
            elif self.hover_timer.isActive():
                self.hover()
            else:
                self.stay_on_floor()
            if self.is_walking and not self.route and (self.is_steady() or self.hover_timer.isActive()):
                self.walk()
            target = QPoint(round(self.x_pos), self.y_pos)
            if self.pos() != target:
                self.move(target)
        self.show_portals()
        self.show_other_half()
        self.weapons.look_for_surprises()
        self.movies.step()
        self.lair.step()
        self.plant.step()
        self.blast_floor()
        if self.body:
            self.animate_body()
        front.keep()

    def raise_(self):
        super().raise_()
        front.keep(moved=True) # The menu and other windows of the user stay in front

    def animate_body(self):
        walk = self.direction * self.hurry() if self.is_walking and self.is_steady() else 0
        if walk != self.shown_walk and self.body.is_ready:
            self.shown_walk = walk
            self.body.set_walking((walk > 0) - (walk < 0), abs(walk) * self.walk_speed * 1000 / self.BODY_STEP_MS)
        self.body.set_held(self.is_carried)
        self.sounds.hold("jets", self.jet_noise())
        self.sounds.hold("scan", 1 if self.scan_direction() else 0)
        if self.floor is None: return # The screens just changed
        left = self.floor[1] - self.feet - self.y_pos
        lean, push = self.throw.pose() if self.throw.is_active else (0, 0)
        self.body.set_thrown(lean, push)
        if self.throw.is_active:
            self.body.set_falling(9999 if push or left < 0 else left, hover=(lean > 0) - (lean < 0) if self.throw.is_lit else None)
        elif self.return_speed is not None:
            flies = self.flies_back()
            self.body.set_falling(left if flies and left >= 0 else 9999, hover=self.fly_direction if flies else None)
        elif self.hover_timer.isActive() and self.route:
            # Below the floor means coming up from a lower screen, with nothing under the boots
            self.body.set_falling(left if left >= 0 else 9999, hover=self.fly_direction)
        elif self.hover_timer.isActive():
            self.body.set_falling(max(0, left), hover=self.direction if self.is_walking else 0)
        elif self.is_falling and not self.stumble_timer.isActive():
            # The page draws a moment later, so it gets where Digit will be by then
            self.body.set_falling(max(0, left - 2 * self.fall_speed(left)))
        else: # A moving taskbar is only a small step, so Digit stumbles instead of falling
            self.body.set_falling(self.lair.leap_height()) # None if it doesn't jump
        self.body.set_scanning(self.scan_direction())
        self.body.follow_mouse(QCursor.pos())
        if self.label.isHidden():
            self.let_clicks_through(not self.body.over_character and not self.is_dragged)

    def is_steady(self):
        return not (self.hide_game.holds or self.teleport or self.return_speed is not None or self.is_falling or self.stumble_timer.isActive() or self.move_timer.isActive() or self.hover_timer.isActive())

    def has_effect(self, name):
        """Whether the character on screen has this effect in its own effects.json."""
        return bool(self.body and self.label.isHidden() and name in self.body.effects)

    def act_out(self, animation):
        """Stands still and plays an animation once. Returns False if the character doesn't have it."""
        if not (self.body and self.label.isHidden() and animation in self.body.animations): return False
        self.move_timer.start(round(self.body.animations[animation] * 1000))
        self.body.play(animation)
        return True

    def act_out_game(self, animation):
        """Shows what a game does to Digit, such as an empty battery in hangman."""
        if self.is_sleeping or not self.is_steady() or not self.act_out(animation): return
        if animation == "powerdown":
            QTimer.singleShot(round(self.body.animations[animation] * 1000) + 900, lambda: None if self.is_sleeping or not self.is_steady() else self.act_out("powerup"))

    # --- What Digit does by itself. mind.py makes the choices. ---

    def is_busy(self):
        """True while Digit shouldn't start something by itself."""
        return (self.is_called or self.focus.is_active or self.reading.is_active or self.mimic.is_active or self.hide_game.active or self.plays_chess() or self.is_sleeping or self.is_dragged or self.chat_bubble.isVisible() or not self.is_steady()
                or self.dancer.is_active or self.mischief.is_active or self.battle.is_active or self.weapons.is_active or self.photo.is_active or self.movies.is_active or self.plant.is_active or self.lair.is_active or self.typing.types_along or self.walk_goal is not None or self.talk_timer.isActive() or self.is_thinking())

    def plays_chess(self):
        """Or Desktop Quest: true while Digit stays beside a board."""
        return bool(self.chess and self.chess.active) or self.quest.active

    def live(self):
        """Decides what to do next, then thinks again after a while."""
        now = time.monotonic()
        minutes = min(2, (now - self.last_decision) / 60)
        self.mind.pass_time(now - self.last_decision)
        self.last_decision = now
        self.mind.been_at(self.spot_here())
        pause = random.uniform(1, 2.5)
        try:
            self.give_up_if_stuck(now)
            if self.focus.is_active: self.focus.sit()
            elif self.wrap and not self.is_busy(): self.stroll() # Something stopped it halfway round the edge, which is no place to rest
            elif not self.is_busy() and not self.plant.look_around(minutes):
                choice = self.typing.choose() or self.mind.choose(self.options(), self.happiness, self.energy)
                if self.do_activity(choice):
                    self.mind.did(choice)
                    if mind.RELIEF[choice] >= 15: # Something the user may comment on
                        self.chat_bubble.last_kind = ""
                        self.core.showed("move", self.mischief.last_trick if choice == "mischief" else choice)
                    pause = self.mind.how_long(choice)
        finally: # After an error too, or Digit would stand still forever
            self.decide_timer.start(round(pause * 1000))

    STUCK_SECONDS = 60

    def give_up_if_stuck(self, now):
        """Digit is busy while it goes somewhere, so a walk that gets nowhere would never end."""
        if self.walk_goal is None or abs(self.x_pos - self.last_progress[0]) > 1:
            self.last_progress = (self.x_pos, now)
        elif now - self.last_progress[1] > self.STUCK_SECONDS:
            print("Stuck on the way, so staying here.")
            self.forget_way()
            self.is_walking = False

    def options(self):
        """What this character could do now."""
        options = ["stand", "stroll"]
        if self.has_effect("moves"):
            options += [move for move in self.body.effects["moves"] if move in mind.RELIEF]
        if len(QApplication.screens()) > 1: options.append("visit")
        if time.time() - self.last_activity_time < 60: options.append("greet") # Someone is there
        self.mind.playfulness = self.mischief.playfulness()
        if self.mind.playfulness: options.append("mischief")
        if self.mind.playfulness and self.weapons.available(): options.append("weapons")
        if self.dancer.feels_the_beat(): options.append("groove")
        if self.mimic.is_tempting(): options.append("mimic")
        if self.lair.is_tempting(): options.append("lair")
        return options

    def do_activity(self, name):
        if self.lair.comes_forward(name): return True # First it walks there
        if name == "stand":
            self.is_walking = False
        elif name == "stroll":
            return self.stroll()
        elif name == "visit":
            here = self.place()
            others = [p for p in self.places() if p.screen is not here.screen]
            return bool(others) and self.travel(random.choice(others))
        elif name == "greet":
            return self.come_here()
        elif name == "mischief":
            return self.mischief.start() == ""
        elif name == "weapons":
            return self.weapons.start() == ""
        elif name == "groove":
            return self.dancer.start()
        elif name == "mimic":
            return self.mimic.start()
        elif name == "lair":
            return self.lair.start()
        elif name in typing_reactions.REACTIONS:
            return self.typing.react(name)
        else:
            return self.do_move(name)
        return True

    def do_move(self, name):
        """Does one of the character's own moves. Returns False if it can't."""
        self.dancer.stop()
        if name == "any":
            choices = [move for move in self.body.effects["moves"] if move != self.last_move] if self.has_effect("moves") else []
            if not choices: return False
            name = random.choice(choices)
        if name == "hover":
            done = self.start_hovering()
        elif name == "fly":
            done = self.fly_around()
        elif name == "teleport":
            done = self.start_teleport()
        else:
            done = self.is_steady() and self.act_out(name)
        if done: self.last_move = name
        return done

    def answer_mischief(self, name):
        """Starts a trick on the desktop or puts everything back, and returns what to say about it."""
        if name == "battle level": return self.battle.describe_level()
        if self.battle.is_active:
            if name != "stop": return "I'm a little busy right now!"
            self.battle.put_back()
            return "Okay, everyone back into your portals!"
        if name == "battle":
            return self.battle.start(asked=True) or random.choice(battle.REPLIES)
        if name == "stop":
            if self.weapons.script:
                self.weapons.stop()
                return "Okay, weapons down."
            if not self.mischief.is_active: return "Everything is already where it belongs."
            self.mischief.put_back()
            return "Okay, okay. Everything goes back."
        problem = self.mischief.start(name, asked=True)
        if problem: return problem
        if name != "any": self.core.asked_for(name)
        if self.mischief.waiting: return "On my way to your icons!"
        return random.choice(mischief.REPLIES[self.mischief.last_trick])

    def answer_move(self, name, reply):
        """Does what the user asked for, and returns what to say about it."""
        here = self.place()
        places = [here if p.screen is here.screen else p for p in self.places()]
        if name == "screens":
            return screens.describe(here, places, QApplication.primaryScreen())
        if name == "come":
            return reply if self.come_here() else "I'm already here!"
        kind, _, goal = name.partition(":")
        if kind == "arms": return self.answer_arms(goal)
        if kind == "movie": return self.movies.ask(goal)
        if kind == "plant": return self.plant.ask(goal)
        if kind == "body": return self.change_body(goal, reply)
        if kind == "look": return self.change_look(json.loads(goal), reply)
        if kind == "teleport" and not self.has_effect("portal"): return "I don't have a portal."
        if name == "teleport:mouse":
            mouse = QCursor.pos()
            found = [p for p in places if p.screen is QApplication.screenAt(mouse)]
            return reply if found and self.start_teleport(found[0], mouse.x()) else "I can't do that one right now."
        if goal:
            if len(places) == 1: return "I only see one screen."
            found = self.find_screens(goal)
            if not found: return "I don't see a screen on that side."
            if kind == "teleport":
                return reply if self.start_teleport(random.choice(found)) else "I can't do that one right now."
            if found[0].screen is here.screen: return "I'm already on it!"
            return reply if self.travel(random.choice(found)) else "I can't get there from here."
        if not self.do_move(kind): return "I can't do that one right now."
        if kind != "any": self.core.asked_for(kind)
        return reply

    def answer_arms(self, name):
        """The blade and the cannon in Digit's arms. See weapons.py."""
        if name == "away":
            if not any(self.weapons.out.values()): return "My hands are just hands right now."
            self.weapons.stop()
            return "And back to normal hands."
        return self.weapons.start(name, asked=True) or random.choice(weapons.ROUTINES[name])

    # --- Getting around, also between screens. See screens.py. ---

    def places(self):
        return screens.arrange(QApplication.screens())

    def place(self):
        """The screen Digit is on."""
        here = self.current_screen()
        places = self.places()
        return next((p for p in places if p.screen is here), places[0])

    def middle(self):
        """The middle of Digit's window in real pixels."""
        return self.place().to_real(self.x_pos + self.wide / 2, self.y_pos + self.tall / 2)

    def put_middle(self, place, x, y):
        """Moves Digit's window, which has to have its middle on that screen."""
        x, y = place.to_scaled(*place.clamp(x, y))
        self.x_pos = x - self.wide / 2
        self.y_pos = round(y - self.tall / 2)

    def find_screens(self, name):
        """The screens that the user can mean: "main", "laptop", "tv", "other", or a side seen from Digit."""
        here, places = self.place(), self.places()
        if name == "main": return [p for p in places if p.screen is QApplication.primaryScreen()]
        if name == "laptop": return screens.by_size(places)[:1]
        if name == "tv": return screens.by_size(places)[-1:]
        others = [p for p in places if p.screen is not here.screen]
        return others if name == "other" else [p for p in others if screens.side_of(here, p) == name]

    def real_floor(self, place):
        return place.to_real(0, self.standing_y(place.screen) + self.feet)[1]

    def forget_way(self):
        self.lair.path = []
        self.walk_goal = self.crossing = self.goal_screen = None
        self.greets = self.strolling = self.goes_round = False
        self.pace = 1.0
        self.pause_timer.stop()

    def handle_screens_changed(self, *_):
        """A screen was added, removed or moved in the display settings."""
        self.throw.end()
        self.lair.handle_screens_changed()
        self.quest.close()
        self.mischief.end_now()
        self.battle.end_now()
        self.plant.end_now()
        self.hide_game.stop()
        self.end_teleport()
        self.forget_way()
        self.route = []
        self.wrap = self.return_speed = None
        self.stop_hovering()
        self.remove_scorch_marks() # It may be on a screen that is gone
        self.floor = None

    def watch_screen(self, screen):
        screen.geometryChanged.connect(self.handle_screens_changed)

    def stay_on_screens(self):
        """Comes back if the middle of the window is on no screen, such as after one was unplugged."""
        middle = QPoint(round(self.x_pos) + self.wide // 2, self.y_pos + self.tall // 2)
        if self.wrap or QApplication.screenAt(middle): return
        place, closest = screens.nearest(*self.middle(), self.places())
        self.put_middle(place, *closest)

    def way_across(self, side):
        """The next screen on that side if Digit can walk onto it, or None."""
        here = self.place()
        for step in self.steps_from(here):
            if step.side == side and self.real_floor(here) - self.real_floor(step.place) <= self.MAX_STEP * here.scale:
                return step.place
        return None

    def steps_from(self, place):
        return screens.steps_from(place, [p for p in self.places() if p.screen is not place.screen])

    def walk(self):
        if self.strolling and not self.has_second_thoughts(): return
        if self.lair.take_step(): return # In its room it goes its own way
        self.x_pos += self.walk_speed * self.hurry() * self.leg_work() * self.direction
        screen = self.current_screen()
        middle = self.x_pos + self.wide / 2
        if (self.walk_goal is not None and not self.goes_round and self.goal_screen in (None, screen)
                and (middle - self.walk_goal) * self.direction >= 0):
            self.arrive()
            return
        area = screen.availableGeometry()
        if self.direction > 0:
            at_edge = self.x_pos + self.wide - self.side_space >= area.right() + 1
        else:
            at_edge = self.x_pos + self.side_space <= area.left()
        if not at_edge:
            self.crossing = None
            return
        if self.crossing is None:
            self.crossing = self.find_crossing()
            if self.crossing is None: return
        edge = screen.geometry()
        beyond = middle - edge.right() - 1 if self.direction > 0 else edge.left() - middle
        if self.crossing == "round":
            if beyond >= 0: self.slip_round(beyond)
        elif beyond >= -4: # A little early, so that rounding never puts the middle on no screen
            self.step_onto(self.crossing)

    def hurry(self):
        """The pace, which is quicker through a portal."""
        return max(self.pace, self.PORTAL_PACE) if self.portal_gate and not self.hover_timer.isActive() else self.pace

    def leg_work(self):
        """How much of its walking speed Digit really makes, from 0 to 1. On the ground it only
        moves as far as the legs on screen carry it, so it never slides during another movement."""
        if self.hover_timer.isActive() or not (self.body and self.label.isHidden()): return 1
        return max(0, self.body.walk_share * self.direction)

    def find_crossing(self):
        """What is beyond the edge: the next screen, or "round" to come in again on the other side.
        None if Digit turned back or took off instead."""
        side, back = (screens.RIGHT, screens.LEFT) if self.direction > 0 else (screens.LEFT, screens.RIGHT)
        here = self.place()
        steps = [step for step in self.steps_from(here) if step.side == side]
        if not steps:
            self.wrap = (here, screens.far_end(here, back, self.places()), self.direction)
            self.has_wrapped = False
            return "round"
        there = None if self.hover_timer.isActive() else self.way_across(side)
        if there: return there.screen
        # The next screen's floor is too high to step on
        goal = self.walk_goal if self.goal_screen is steps[0].place.screen else None
        if self.can_fly():
            place = steps[0].place
            room = self.side_room(place.screen)
            area = place.screen.availableGeometry()
            if self.fly_to(steps[:1], place, goal if goal is not None else random.uniform(area.left() + room, area.right() - room)):
                return None
        self.forget_way()
        self.direction = -self.direction
        return None

    def slip_round(self, beyond):
        """The middle of the window reached the outer edge, so from here on it is on the other side.
        beyond: how many scaled pixels it is past the edge, so that nothing jumps."""
        here, there, direction = self.wrap
        on_floor = not self.hover_timer.isActive() and not self.throw.is_active
        self.put_middle(there, there.left, self.middle()[1])
        edge = there.screen.geometry()
        self.x_pos = (edge.left() + beyond if direction > 0 else edge.right() + 1 - beyond) - self.wide / 2
        if on_floor: self.y_pos = self.standing_y(there.screen)
        self.hover_y = float(self.y_pos)
        self.has_wrapped = True
        if self.has_effect("portal"): self.sounds.play("portal_through")
        self.goes_round = False
        self.crossing = None

    def show_other_half(self):
        """Shows the part of Digit that is already, or still, on the other side."""
        if self.wrap:
            before, after, direction = self.wrap
            middle = self.x_pos + self.wide / 2
            here, there = (after, before) if self.has_wrapped else (before, after)
            ends = lambda place: (place.left, place.left + place.width / place.scale)
            # How far the middle is from the edge it came in at, or will go out of
            going_right = (direction > 0) != self.has_wrapped
            gap = ends(here)[1] - middle if going_right else middle - ends(here)[0]
            if self.is_dragged or gap > self.wide / 2:
                self.wrap = None
            else:
                x = (ends(there)[0] - gap if going_right else ends(there)[1] + gap) - self.wide / 2
                if self.hover_timer.isActive() or self.is_falling:
                    real_y = here.to_real(0, self.y_pos + self.feet)[1]
                    y = there.to_scaled(0, max(there.top, min(there.bottom, real_y)))[1] - self.feet
                else:
                    y = self.y_pos if here.screen is there.screen else self.standing_y(there.screen)
                self.twin.show_at(round(x), round(y), self.wide, self.tall)
        if not self.wrap and not self.twin.isHidden():
            self.twin.hide()

    def find_gate(self):
        """Where Digit is about to go round the edge, or does it now: the screen it leaves, the one
        it enters, 1 for right or -1, and the height of its feet at both. None if it doesn't."""
        if self.is_dragged: return None
        flight = next((i for i, point in enumerate(self.route[:2]) if isinstance(point, screens.Round)), None)
        if self.wrap:
            before, after, direction = self.wrap
            if self.has_wrapped:
                edge = after.screen.geometry()
                middle = self.x_pos + self.wide / 2
                out = middle - edge.left() if direction > 0 else edge.right() + 1 - middle
                return self.portal_gate if out < self.wide / 2 - self.side_space + 0.13 * self.feet else None # Stays while Digit comes out
        else:
            thrown = self.throw.next_gate()
            if thrown:
                before, after, direction, real_y = thrown
                real_y += (self.feet - self.tall / 2 + self.PORTAL_BELOW * self.feet) * before.scale
                return before, after, direction, before.to_scaled(0, real_y)[1], after.to_scaled(0, real_y)[1]
            before = self.place()
            if flight == 1:
                after, direction = self.route[1]
            elif self.is_walking and not self.route and not self.lair.path:
                direction = self.direction
            else:
                return None
            edge = before.screen.geometry()
            middle = self.x_pos + self.wide / 2
            left = edge.right() + 1 - middle if direction > 0 else middle - edge.left()
            if left > (1.6 if self.route else 0.55) * self.feet: return None
            if flight is None:
                goal = self.walk_goal if self.goal_screen in (None, before.screen) and not self.goes_round else None
                if goal is not None and (goal - middle) * direction > 0: return None # Stops before the edge
                side, back = (screens.RIGHT, screens.LEFT) if direction > 0 else (screens.LEFT, screens.RIGHT)
                if any(step.side == side for step in self.steps_from(before)): return None
                after = screens.far_end(before, back, self.places())
        if flight is None and not self.hover_timer.isActive() and not self.throw.is_active:
            return before, after, direction, self.standing_y(before.screen) + self.feet, self.standing_y(after.screen) + self.feet
        if flight == 1: # Where it will be at the edge
            real_y = self.route[0][1] + (self.feet - self.tall / 2) * before.scale
        else:
            real_y = before.to_real(0, self.y_pos + self.feet)[1]
        real_y += self.PORTAL_BELOW * self.feet * before.scale # Its flames go through too
        return before, after, direction, before.to_scaled(0, real_y)[1], after.to_scaled(0, real_y)[1]

    def show_portals(self):
        """Opens a portal at each end of the way round, if the character has them."""
        if self.teleport:
            self.step_teleport()
            return
        gate = self.find_gate() if self.has_effect("portal") else None
        if bool(gate) != bool(self.portal_gate): self.sounds.play("portal_open" if gate else "portal_close", gap=0.4)
        self.portal_gate = gate
        if gate: self.make_portals()
        if self.portals is None: return
        if not gate:
            for each in self.portals: each.step(False)
            return
        before, after, direction, floor_before, floor_after = gate
        options = self.body.effects["portal"]
        size = options["width"] / 2 * self.feet, options["height"] / 2 * self.feet
        for each, place, side, floor in ((self.portals[0], before, direction, floor_before), (self.portals[1], after, -direction, floor_after)):
            area = place.screen.geometry()
            if each.step(True, area.right() + 1 if side > 0 else area.left(), -side, floor, size):
                self.raise_() # Digit goes through in front of it
                self.twin.raise_()

    def make_portals(self):
        if self.portals is None:
            colors = self.body.effects["portal"].get("colors", portal.Portal.NORMAL)
            self.portals = portal.Portal(colors), portal.Portal(colors)

    def start_teleport(self, place=None, x=None, changes=""):
        """Opens a portal behind Digit, which walks in and comes out of another one: at x on that
        screen, or anywhere. changes: the body that it comes out in. Returns False if Digit can't do it now."""
        if not self.has_effect("portal") or not self.is_steady() or self.wrap or self.is_sleeping or self.is_dragged:
            return False
        if not changes and self.movies.holds_portal(place, x): return True # It opens in a moment
        here = self.place()
        middle = self.x_pos + self.wide / 2
        place = place or random.choice(self.places())
        area = place.screen.geometry()
        room = min(area.width() / 2, 0.55 * self.feet) # So the whole portal fits
        if x is None:
            for _ in range(20): # Somewhere else, if it stays on this screen
                x = random.uniform(area.left() + room, area.right() - room)
                if place.screen is not here.screen or abs(x - middle) > max(1.5 * self.feet, area.width() / 6): break
        self.forget_way()
        self.is_walking = False
        self.make_portals()
        self.sounds.play("portal_open", gap=0.4)
        self.teleport = Teleport(place, max(area.left() + room, min(area.right() - room, x)), changes=changes)
        return True

    def step_teleport(self):
        trip, now = self.teleport, time.monotonic()
        if not self.has_effect("portal"):
            self.end_teleport()
            return
        # A slow step, such as the move to another screen, doesn't use up a whole phase
        trip.left -= min(0.1, now - trip.last_step)
        trip.last_step = now
        if trip.left <= 0 and not (trip.changes and self.wanted_character == trip.changes and self.character_timer.isActive()): # The new body is still loading
            trip.phase += 1
            if trip.phase == len(self.TELEPORT_PHASES):
                self.end_teleport()
                return
            phase, seconds = self.TELEPORT_PHASES[trip.phase]
            trip.left = seconds
            if phase in ("turn", "in", "gone", "out"): self.body.go_through(phase, seconds)
            if phase == "gone": self.portals[0].pulse()
            if phase == "gone" and trip.changes == self.config.get("character") != self.shown_character: self.load_character(trip.changes)
            if phase in ("gone", "out"): self.sounds.play("portal_through", 0.8)
            if phase == "out": self.portals[0 if trip.changes else 1].pulse()
            if phase == "arrive":
                self.x_pos = trip.x - self.wide / 2
                self.lair.land_in(trip.place.screen)
                self.y_pos = self.standing_y(trip.place.screen)
                self.floor = None # It didn't fall there
                self.move(round(self.x_pos), self.y_pos)
                self.mind.been_at(self.spot_here())
        phase = self.TELEPORT_PHASES[trip.phase][0]
        options = self.body.effects["portal"]
        tall = self.feet * self.lair.size()
        size = options.get("front", options["width"]) / 2 * tall, options["height"] / 2 * tall
        # A change happens in one portal, which stays open. The new body may have another size
        ways = (("open", "turn", "in", "gone", "arrive", "out"), ()) if trip.changes else (("open", "turn", "in"), ("arrive", "out"))
        for each, phases in zip(self.portals, ways):
            if each.step(phase in phases, self.x_pos + self.wide / 2, 0, self.y_pos + self.feet, size):
                self.raise_() # Digit stands in front of it

    def end_teleport(self):
        """Digit is through, or someone interrupted it."""
        if self.teleport:
            changes, self.teleport = self.teleport.changes, None
            self.sounds.play("portal_close", gap=0.4)
            if self.body: self.body.go_through(None)
            if changes and changes not in (self.shown_character, self.wanted_character) and self.config.get("character") == changes: # Interrupted before it was in
                QTimer.singleShot(0, self.apply_look)

    def remove_portals(self):
        self.end_teleport()
        for each in self.portals or (): each.close()
        self.portals = self.portal_gate = None

    # --- Strolling: where to, how fast, and changes of mind ---

    SPOTS = 6 # Parts of each screen that Digit tells apart

    def spot_at(self, screen, x):
        """The name of the part of a screen at x, for mind.py."""
        area = screen.geometry()
        return f"{screen.name()}|{max(0, min(self.SPOTS - 1, int((x - area.left()) * self.SPOTS / area.width())))}"

    def spot_here(self):
        return self.spot_at(self.current_screen(), self.x_pos + self.wide / 2)

    def stroll(self):
        """Goes somewhere for a reason of its own."""
        if self.lair.stroll(): return True
        everywhere = {f"{p.screen.name()}|{i}": (p, i) for p in self.places() for i in range(self.SPOTS)}
        mouse = None
        if time.time() - self.last_activity_time < 60 and QApplication.screenAt(QCursor.pos()):
            mouse = self.spot_at(QApplication.screenAt(QCursor.pos()), QCursor.pos().x())
        spot, why = self.mind.pick_spot(list(everywhere), self.spot_here(), mouse)
        place, part = everywhere[spot]
        area, room = place.screen.geometry(), self.side_room(place.screen)
        x = area.left() + (part + random.random()) * area.width() / self.SPOTS
        x = max(area.left() + room, min(area.right() - room, x))
        if place.screen is self.current_screen():
            went = self.walk_to(x)
        else:
            went = self.travel(place, x)
        if went and self.walk_goal is not None:
            self.strolling = True
            self.pace = self.mind.pace(self.energy, why)
        return went

    def walk_to(self, x):
        """Walks to x on this screen, the short way, which may be around the edge."""
        if self.lair.is_home() and not self.lair.must_be_in_front(): return self.lair.walk_to(x)
        distance = x - self.x_pos - self.wide / 2
        if abs(distance) < 0.15 * self.wide: return False
        place = self.place()
        self.forget_way()
        self.walk_goal, self.goal_screen = x, place.screen
        self.direction = 1 if distance > 0 else -1
        if not any(step.side in (screens.LEFT, screens.RIGHT) for step in self.steps_from(place)):
            if abs(distance) > place.width / place.scale / 2:
                self.goes_round = True
                self.direction = -self.direction
        self.is_walking = True
        return True

    def has_second_thoughts(self):
        """Lets Digit change its mind on the way. Returns False if it doesn't walk on right now."""
        thought = self.mind.second_thought(self.timer.interval() / 1000, self.energy)
        if self.crossing is not None or self.wrap: thought = None # Not halfway out of the screen
        if thought == "pace":
            self.pace = self.mind.pace(self.energy)
        elif thought == "pause":
            self.is_walking = False
            self.pause_timer.start(round(self.mind.pause_seconds() * 1000))
        elif thought in ("stop", "elsewhere"):
            self.forget_way()
            self.is_walking = False
            self.decide_timer.start(round(random.uniform(0.4, 4) * 1000))
            if thought == "elsewhere": self.stroll()
        return thought in (None, "pace")

    def walk_on(self):
        """After a pause on the way."""
        if self.walk_goal is None: return
        if self.is_sleeping or self.is_dragged or self.chat_bubble.isVisible():
            self.forget_way()
        else:
            self.is_walking = True

    def carry_on(self):
        """After a chat, a nap or being carried around: Digit soon finds something to do."""
        self.forget_way() # It would stay busy with a walk that has ended
        self.is_walking = False
        self.decide_timer.start(round(random.uniform(0.5, 4) * 1000))

    def step_onto(self, screen):
        """The middle of the window reached the edge, so from here on it belongs to the next screen."""
        here = self.place()
        there = next((p for p in self.places() if p.screen is screen), None)
        self.crossing = None
        if there is None: return
        feet = here.to_real(0, self.y_pos + self.feet)[1] # Stays level, then steps up or falls
        y = there.to_scaled(0, feet)[1] - self.feet + self.tall / 2
        self.put_middle(there, there.left if self.direction > 0 else there.right, there.to_real(0, y)[1])

    def arrive(self):
        greets = self.greets
        self.forget_way()
        self.mind.been_at(self.spot_here())
        self.is_walking = False
        if greets and self.body: self.body.play("wave")

    def side_room(self, screen):
        """How far the middle of the window stays from the sides of a screen, in scaled pixels."""
        return self.wide / 2 - self.side_space + 10

    def travel(self, place, x=None):
        """Goes to another screen, to x or anywhere on it. Walks or flies, whatever is possible."""
        places = self.places()
        here, place = (next((p for p in places if p.screen is s), None) for s in (self.current_screen(), place.screen))
        route = screens.find_route(here, place, places) if here and place else None
        if not route or not self.is_steady(): return False
        area, room = place.screen.availableGeometry(), self.side_room(place.screen)
        if x is None: x = random.uniform(area.left() + room, area.right() - room)
        side = route[0].side
        next_door = self.way_across(side) if side in (screens.LEFT, screens.RIGHT) else None
        can_walk = len(route) == 1 and next_door is not None and next_door.screen is place.screen
        if self.can_fly() and not (can_walk and random.random() < 0.5):
            return self.fly_to(route, place, x)
        if not can_walk: return False
        self.forget_way()
        self.walk_goal, self.goal_screen = x, place.screen
        self.direction = 1 if side == screens.RIGHT else -1
        self.is_walking = True
        return True

    def come_here(self):
        """Goes to the mouse and waves. Returns False if Digit is already there."""
        mouse = QCursor.pos()
        screen = QApplication.screenAt(mouse)
        if screen is None or not self.is_steady(): return False
        area, room = screen.availableGeometry(), self.side_room(screen)
        x = max(area.left() + room, min(area.right() - room, mouse.x()))
        if screen is not self.current_screen():
            came = self.travel(next(p for p in self.places() if p.screen is screen), x)
        else:
            came = abs(x - self.x_pos - self.wide / 2) > self.wide / 2 and self.walk_to(x)
        self.greets = came
        return came

    def nearest_screen(self):
        """The screen with the middle of the window, or the closest one if that is on none, in scaled pixels."""
        x, y = round(self.x_pos) + self.wide // 2, self.y_pos + self.tall // 2
        def distance(screen):
            area = screen.geometry()
            return math.hypot(max(area.left() - x, 0, x - area.right()), max(area.top() - y, 0, y - area.bottom()))
        return min(QApplication.screens(), key=distance), QApplication.screenAt(QPoint(x, y)) is not None

    def is_out_of_place(self):
        """Whether someone put Digit below the taskbar's upper edge, or off the screens."""
        screen, is_on = self.nearest_screen()
        return not is_on or self.y_pos > self.standing_y(screen) + self.OUT_OF_PLACE

    def flies_back(self):
        return self.has_effect("hover") and self.has_effect("jets")

    def come_back(self):
        """One step back up from below the taskbar, or back onto the screens. A character with jets flies
        a little higher and lands. Others pull themselves up."""
        screen, _ = self.nearest_screen()
        area, flies = screen.geometry(), self.flies_back()
        ground = self.standing_y(screen) # Again with every step, because the taskbar can move meanwhile
        self.floor = (screen, ground + self.feet)
        goal_y = min(self.y_pos, ground - (round(self.RETURN_HEIGHT * self.feet) if flies else 0))
        goal_y = max(goal_y, area.top() - self.tall // 2 + screens.INSIDE)
        middle, room = self.x_pos + self.wide / 2, self.side_room(screen)
        goal_x = middle if area.left() <= middle <= area.right() else max(area.left() + room, min(area.right() - room, middle))
        dx, dy = goal_x - middle, goal_y - self.y_pos
        distance = math.hypot(dx, dy)
        self.fly_direction = (1 if dx > 0 else -1) if abs(dx) > 0.4 * abs(dy) else 0
        if self.fly_direction: self.direction = self.fly_direction
        self.return_speed = min(self.fly_limit, self.return_speed + self.fly_limit / 12)
        speed = min(self.return_speed, 1 + 0.12 * distance)
        if not flies: speed = max(1, speed * abs(math.sin(time.monotonic() % 60 * 5))) # One pull after another
        if distance > speed:
            self.x_pos += dx * speed / distance
            self.y_pos += round(dy * speed / distance)
            return
        self.x_pos, self.y_pos = goal_x - self.wide / 2, goal_y
        self.return_speed = None
        if flies: # Comes down on its jets
            self.fall_height = max(self.fall_height, self.MIN_BIG_FALL)
            self.is_falling = True

    def can_fly(self):
        return (self.has_effect("hover") and self.has_effect("jets") and self.is_steady()
                and not self.is_sleeping and not self.is_dragged)

    def fly_to(self, route, place, x):
        """Flies through the steps of a route, then comes down at x."""
        here = self.place()
        start = self.middle()
        # First up, to clear the floor
        lift = (start[0], max(here.top + 1, start[1] - 0.5 * self.feet * here.scale))
        points = [lift] + screens.fly_through(*lift, route, 0.4 * self.tall * place.scale)
        low = self.standing_y(place.screen) + self.tall / 2 - random.uniform(0.3, 0.8) * self.feet
        points.append(place.to_real(x, max(place.screen.geometry().top() + self.tall / 2, low)))
        return self.take_off(points)

    def fly_around(self):
        """Flies to a few places, now and then on the other screens or out of one side and in on the other."""
        if not self.can_fly(): return False
        if self.movies.pick_flight(): return True
        place = self.place()
        points, at = [], self.middle()
        for _ in range(random.randint(2, 4)):
            ways = self.steps_from(place)
            chance = random.random()
            if chance > 0.7:
                side, back, direction = random.choice([(screens.RIGHT, screens.LEFT, 1), (screens.LEFT, screens.RIGHT, -1)])
                if not any(step.side == side for step in ways):
                    # Leaves at a height that the screen on the other side has too, so that nothing jumps
                    there = screens.far_end(place, back, self.places())
                    half = self.tall / 2 * max(place.scale, there.scale)
                    top, bottom = max(place.top, there.top) + half, min(place.bottom, there.bottom) - half
                    if top <= bottom:
                        exit_x = place.right - screens.INSIDE if direction > 0 else place.left + screens.INSIDE
                        points += [(exit_x, max(top, min(bottom, at[1]))), screens.Round(there, direction)]
                        place = there
            elif ways and chance < 0.4:
                step = random.choice(ways)
                points += screens.fly_through(*at, [step], 0.4 * self.tall * place.scale)
                place, at = step.place, points[-1]
            area, room = place.screen.availableGeometry(), self.side_room(place.screen)
            top = area.top() + self.tall / 2
            bottom = max(top, self.standing_y(place.screen) + self.tall / 2 - 0.3 * self.feet)
            at = place.to_real(random.uniform(area.left() + room, area.right() - room), random.uniform(top, bottom))
            points.append(at)
        return self.take_off(points)

    def take_off(self, points):
        if not self.start_hovering(): return False
        self.route = points
        self.is_walking = False # Until Digit decides something new
        self.fly_speed = 0
        self.hover_timer.start(self.FLIGHT_LIMIT_MS)
        return True

    def follow_route(self):
        """One step along the route, in real pixels."""
        place = self.place()
        x, y = self.middle()
        if len(self.route) > 1 and isinstance(self.route[1], screens.Round) and self.wrap is None:
            there, direction = self.route[1]
            if (place.right - x if direction > 0 else x - place.left) < self.wide / 2 * place.scale:
                self.wrap, self.has_wrapped = (place, there, direction), False
        if isinstance(self.route[0], screens.Round):
            there, direction = self.route.pop(0)
            self.wrap = (place, there, direction)
            self.slip_round(-screens.INSIDE / place.scale)
            return
        goal_x, goal_y = self.route[0]
        distance = math.hypot(goal_x - x, goal_y - y)
        limit, gain = self.movies.flight()
        self.fly_speed = min(limit, self.fly_speed + gain)
        speed = self.fly_speed
        if len(self.route) == 1: speed = min(speed, 1 + 0.06 * distance / place.scale) # Slows down at the end
        step = speed * place.scale
        # The middle stays away from the edges, so a slow Digit has to get to the next screen in one step
        if distance <= step or distance <= 2 * screens.INSIDE + 1 and not place.contains(goal_x, goal_y):
            self.route.pop(0)
            x, y = goal_x, goal_y
        else:
            x, y = x + (goal_x - x) * step / distance, y + (goal_y - y) * step / distance
        there = next((p for p in self.places() if p.contains(x, y)), place if self.wrap else None)
        if there is None: # The screens changed on the way
            self.route = []
            self.stop_hovering()
            return
        # Leans into the direction it flies in, but not when it goes straight up or down
        sideways = abs(goal_x - x) > 0.4 * abs(goal_y - y) and distance > step
        self.fly_direction = (1 if goal_x > x else -1) if sideways else 0
        if self.fly_direction: self.direction = self.fly_direction
        self.put_middle(there, x, y)
        self.hover_y = y - self.tall / 2 * there.scale # Exact, because y_pos is rounded
        if not self.route:
            self.hover_y = float(self.y_pos)
            self.hover_height = self.standing_y(there.screen) - self.y_pos
            self.hover_timer.start(round(random.uniform(0.6, 3) * 1000)) # Looks around before it lands

    def start_hovering(self):
        if not (self.has_effect("hover") and self.has_effect("jets")) or self.is_sleeping or self.is_dragged or not self.is_steady():
            return False
        self.forget_way()
        self.route = []
        self.hover_height = None
        self.hover_y = float(self.y_pos)
        self.hover_timer.start(round(random.uniform(*self.body.effects["hover"].get("seconds", (5, 9))) * 1000))
        return True

    def stop_hovering(self):
        """Lets Digit come down on its jets."""
        self.hover_timer.stop()
        self.route = []
        if self.has_effect("hover") and self.floor and self.y_pos < self.floor[1] - self.feet and not self.is_dragged:
            self.fall_height = max(self.fall_height, self.MIN_BIG_FALL)

    def hover(self):
        """Rises to its height and bobs there."""
        screen = self.current_screen()
        ground = self.standing_y(screen)
        self.floor = (screen, ground + self.feet)
        height = self.body.effects["hover"]["height"] * self.feet
        if self.chat_bubble.isVisible(): height *= 0.6 # Stays under the chat
        if self.hover_height is not None: height = self.hover_height # Where a flight ended
        wanted = ground - height + 0.02 * self.feet * math.sin(time.time() * 3)
        self.hover_y += max(-4, min(4, (wanted - self.hover_y) * 0.09))
        self.y_pos = min(ground, round(self.hover_y))

    def jet_noise(self):
        """How loud the jets are, 0 to 1."""
        if self.is_dragged or not self.has_effect("jets"): return 0
        if self.hover_timer.isActive(): return 1 if self.route else 0.6
        if self.return_speed is not None and self.flies_back(): return 1
        if self.throw.is_active: return (0.6 + 0.4 * self.throw.pose()[1]) if self.throw.is_lit else 0
        return 0.8 if self.is_falling and self.fall_height >= self.MIN_BIG_FALL else 0

    def scan_direction(self):
        """Digit scans towards the middle of the screen while a model looks at it, or an icon it plays with."""
        if self.mischief.scans and self.has_effect("scan"): return self.mischief.scans
        if self.chess and self.chess.scans and self.has_effect("scan"): return self.chess.scans
        looks = self.vision_thread is not None and self.vision_thread.isRunning()
        if not (looks and self.current_sprite_name == "thinking" and self.has_effect("scan")): return 0
        return 1 if self.geometry().center().x() < self.current_screen().geometry().center().x() else -1

    def standing_y(self, screen):
        """The window's y position when Digit stands on the floor, which seems higher when it is far back in its lair."""
        return self.lair.floor_at(screen, self.front_floor(screen)) - self.feet

    def front_floor(self, screen):
        """The top of the taskbar, or the screen's bottom edge if the taskbar is hidden."""
        if taskbar.IS_WINDOWS:
            here = screens.arrange([screen])[0]
            bar_height = taskbar.visible_height(here.left, here.top, here.width, here.height) / here.scale
            return screen.geometry().bottom() + 1 - round(bar_height)
        return screen.availableGeometry().bottom() + 1

    def current_screen(self):
        if self.hide_game.place: return self.hide_game.place.screen # It may peek out from behind the edge
        if self.wrap: # The middle may be a little past the outer edge
            return self.wrap[1 if self.has_wrapped else 0].screen
        center = QPoint(round(self.x_pos) + self.wide // 2, self.y_pos + self.tall // 2)
        return QApplication.screenAt(center) or self.screen() or QApplication.primaryScreen()

    def stay_on_floor(self):
        """Falls to the floor from above, and rides up when the taskbar appears."""
        screen = self.current_screen()
        target = self.standing_y(screen)
        old_floor, self.floor = self.floor, (screen, target + self.feet)
        if old_floor and old_floor[0] == screen and old_floor != self.floor and self.y_pos + self.feet == old_floor[1]:
            self.lose_balance() # The taskbar moved under Digit
        if self.y_pos > target:
            self.y_pos = target
            self.raise_() # In front of the taskbar that just appeared
        else:
            if self.y_pos < target: self.fall_height = max(self.fall_height, target - self.y_pos)
            self.y_pos = min(target, self.y_pos + self.fall_speed(target - self.y_pos))
        self.is_falling = self.y_pos < target
        if self.fall_height and not self.is_falling:
            fell, self.fall_height = self.fall_height, 0
            if fell >= self.MIN_BIG_FALL: self.land(fell)
            if self.greets: # It flew over to say hi
                self.greets = self.is_walking = False
                QTimer.singleShot(1000, lambda: self.body and not self.is_sleeping and self.body.play("wave"))

    def fall_speed(self, distance):
        """Pixels to fall in this step."""
        if self.body and "jets" in self.body.effects and self.fall_height >= self.MIN_BIG_FALL:
            if self.movies.dives: return round(2.4 * self.JET_SPEED[1])
            slowest, fastest = self.JET_SPEED
            return max(slowest, min(fastest, round(distance * 0.09)))
        return self.FALL_SPEED

    def land(self, height=0):
        """Lands in the character's own way. Without a land.vrma or effects.json it just stands."""
        if not self.body or not self.label.isHidden(): return
        if not self.movies.lands(height): self.act_out("powerdown" if self.is_sleeping else "land")
        burn = self.body.effects.get("scorch")
        if burn: self.burn_floor()

    MOST_MARKS = 4

    def burn_floor(self, grow_seconds=0):
        """Leaves a burn mark below Digit, or heats the one that is there."""
        burn = self.body.effects["scorch"]
        x, half_width = self.x_pos + self.wide / 2, (burn["feet"] + 0.1) * self.feet
        screen = self.floor[0]
        for mark in self.scorch_marks:
            if mark.screen_bottom == screen.geometry().bottom() + 1 and abs(mark.x_middle - x) < half_width:
                mark.keep_hot()
                return
        if len(self.scorch_marks) >= self.MOST_MARKS: self.scorch_marks[0].close()
        mark = scorch.ScorchMark(
            x, half_width, lambda: self.front_floor(screen), screen.geometry().bottom() + 1,
            burn.get("seconds", 7), burn.get("glow", "#ff8a2b"), grow_seconds,
            min(1, self.feet / self.FULL_SPEED_FROM))
        mark.closed.connect(lambda: mark in self.scorch_marks and self.scorch_marks.remove(mark))
        self.scorch_marks.append(mark)
        self.sounds.play("sizzle", gap=1)
        mark.show()
        self.raise_() # Digit stands in front of it

    def remove_scorch_marks(self):
        for mark in list(self.scorch_marks): mark.close()

    def blast_floor(self):
        """The taskbar or floor glows, splashes and gets singed when the jets come near."""
        options = self.body.effects.get("blast") if self.has_effect("blast") and self.has_effect("jets") else None
        lit = self.hover_timer.isActive() or self.return_speed is not None or self.throw.is_lit or self.is_falling and self.fall_height >= self.MIN_BIG_FALL
        if self.route: # hover() and stay_on_floor() rest during a flight
            screen = self.current_screen()
            self.floor = (screen, self.standing_y(screen) + self.feet)
        if self.floor is None: return # The screens just changed
        strength = 0
        if options and lit and self.floor and not self.is_dragged:
            gap = self.floor[1] - self.y_pos - self.feet
            if gap >= 0: strength = max(0, 1 - gap / (options["reach"] * self.feet))
        if strength and self.blast is None:
            self.blast = blast.Blast(self.body.effects["jets"].get("colors", blast.Blast.NORMAL))
        if self.blast:
            screen, edge = self.floor
            self.blast.blow(strength, self.x_pos + self.wide / 2, edge, screen.geometry().bottom() + 1,
                            options["width"] * self.feet if options else self.blast.reach)
        if strength < blast.Blast.SPLASH_FROM or not self.hover_timer.isActive() or not self.has_effect("scorch"):
            self.linger = None
            return
        x, now = self.x_pos + self.wide / 2, time.monotonic()
        if self.linger is None or abs(x - self.linger[0]) > 0.1 * self.feet:
            self.linger = (x, now)
        elif now - self.linger[1] > options.get("singe", 1):
            self.burn_floor(grow_seconds=1.5)

    def remove_blast(self):
        if self.blast: self.blast.close()
        self.blast = self.linger = None

    def lose_balance(self):
        """Wobbles on one leg with a surprised face. The sprites have no such movement."""
        if self.body and self.label.isHidden() and not self.is_sleeping and not self.teleport and not self.stumble_timer.isActive():
            self.stumble_timer.start(self.STUMBLE_MS)
            self.body.play("balance")
            self.set_sprite(self.current_sprite_name)

    def life_tick(self):
        """Decides what to do based on internal state."""
        self.update_energy()
        if time.monotonic() - self.last_save > self.SAVE_SECONDS: # The computer may be switched off without closing Digit
            self.last_save = time.monotonic()
            self.save_state()
        
        if self.chat_bubble.isVisible() or self.hide_game.active: return # Don't interrupt a chat or hide-and-seek
        if self.plays_chess(): # Nor a chess player who thinks for long
            self.last_activity_time = time.time()
            return
        
        # --- IDLE DETECTION ---
        if pyautogui:
            current_pos = pyautogui.position()
            if current_pos != self.last_mouse_pos:
                self.last_activity_time = time.time()
                self.last_mouse_pos = current_pos
                # Auto-wake on movement
                if self.is_sleeping:
                    self.wake_up()
            
            # Go to sleep if idle > timeout (if enabled)
            timeout_min = self.config.get("idle_timeout", 5)
            if timeout_min > 0 and not self.is_sleeping and not self.wrap and not self.dancer.keeps_awake() and not self.focus.is_active and (time.time() - self.last_activity_time > (timeout_min * 60)):
                if not self.lair.go_to_bed(): # On its dock, if its lair shows
                    print("User idle detected. Sleeping.")
                    self.enter_sleep()
        # ----------------------
        
        is_playing = self.mimic.is_active or self.dancer.is_active or self.mischief.is_active or self.battle.is_active or self.weapons.is_active
        if not self.is_sleeping and not self.is_thinking() and not is_playing and not self.focus.is_active and not self.reading.is_active:
            if self.act_on_boredom(): return
            
        self.settle_mood()
        
        # Visual Update based on Mood (if not busy)
        if not self.is_sleeping and self.current_sprite_name in ["idle", "sad", "excited"]:
            self.set_sprite(self.resting_face())

    def update_energy(self):
        """Tires Digit out while awake and recharges it while asleep."""
        hours = self.LIFE_TICK_MS / 3600000
        if self.is_sleeping:
            self.energy = min(100, self.energy + self.ENERGY_RECHARGE_PER_HOUR * hours)
        else:
            self.energy = max(0, self.energy - self.ENERGY_DRAIN_PER_HOUR * hours)

    def is_conversing(self):
        """The user is in the middle of a chat, also when they talk and the chat window is closed. A remark about
        something else would come between a question and its answer."""
        return self.chat_bubble.isVisible() or time.monotonic() - self.chat_bubble.last_said < 120

    def act_on_boredom(self):
        """Builds boredom, then maybe acts on it. Returns True if Digit looked at the screen."""
        if self.boredom_rate == 0 or self.is_conversing(): return False # Digit does nothing by itself
        self.boredom += random.randint(1, self.boredom_rate)
        
        # ROLL THE DICE
        roll = random.randint(0, 100)
        
        # 1. Vision Check (Likelihood increases with boredom)
        # Base chance 5%, +1% for every 10 boredom points
        vision_chance = 5 + (self.boredom // 10)
        if roll < vision_chance:
            self.look_at_screen()
            self.boredom = 0 # Reset boredom
            return True

        # 2. Spontaneous Thought (Rare: 2% chance)
        if roll > 98:
            self.have_spontaneous_thought()
            self.boredom = 0
        return False

    def describe_look(self):
        """What Digit looks like now, for the models."""
        if self.label.isHidden() and self.shown_character:
            return persona.robot_look(self.robot_number(), **colors.describe(self.body.effects)) if bodies.is_body(self.shown_character) else persona.CUSTOM_LOOK
        return persona.SPRITE_LOOK

    def robot_number(self):
        """The two digits on the robot's chest."""
        return lore.two_digits(self.config.get("robot_number"))

    def color_words(self):
        """The colors of the body and the eyes in plain words, for lore.py."""
        return colors.describe(self.body.effects) if self.body and self.label.isHidden() else {}

    def effects_now(self):
        """The names of what the character on screen can do, for lore.py."""
        if not (self.body and self.label.isHidden()): return set()
        return set(self.body.effects) | ({"robot"} if bodies.is_body(self.shown_character) else set())

    def what_is_true(self, text, previous=""):
        """What Digit knows about itself that fits the user's message."""
        favorite = [self.jukebox.taste.describe()] if re.search(r"\b(?:music|songs?|bands?|dj)\b", text, re.IGNORECASE) else []
        grows = [self.plant.fact()] if self.plant.may_have_one and plant.ABOUT.search(text) else []
        return favorite + bodies.facts(text, self.shown_character) + self.lair.facts(text) + grows + self.curiosity.lines_for(text) + lore.facts(text, previous, self.effects_now(), wins=self.battle.wins, voice=self.config.get("voice", ""),
                          muted=self.config.get("muted", False), online=self.config.get("online_brain", False), number=self.robot_number(), **self.color_words())

    def what_to_say(self, text):
        """Ready answers to a plain question about Digit itself, or None."""
        return lore.ready_answers(text, self.effects_now(), wins=self.battle.wins, voice=self.config.get("voice", ""), number=self.robot_number(), **self.color_words())

    def place_on_screen(self, screen):
        """Where Digit is on that screen, (x, y) from 0 to 1, or None if it's on another one."""
        area = screen.geometry()
        middle = self.geometry().center()
        if not area.contains(middle): return None
        return (middle.x() - area.x()) / area.width(), (middle.y() - area.y()) / area.height()

    def set_learning(self, on):
        self.config["core_learning"] = self.core.learning = on
        self.save_config()

    def set_user_name(self, name):
        """From the chat and from Settings, so both always show the same one. "" makes Digit forget it."""
        name = persona.clean_name(name)
        before = self.config.get("user_name", "")
        if name == before: return
        self.config["user_name"] = name
        self.config["asked_name"] = True # Someone who removes their name doesn't want to be asked for it
        self.chat_bubble.core_chat.drop_name(everywhere=not name)
        self.save_config()

    def look_at_screen(self, question="", name="here"):
        """Looks at a screen for something to say, or to answer the user's question.
        Without a name, it's the one with the mouse, because that is the one in use."""
        if name == "here":
            screen = QApplication.screenAt(QCursor.pos()) or self.current_screen()
        elif name == "digit":
            screen = self.current_screen()
        else:
            found = self.find_screens(name)
            if not found:
                self.chat_bubble.show_reply("I only see one screen." if len(QApplication.screens()) == 1 else "I don't see a screen on that side.")
                return
            screen = found[0].screen
        area = screens.arrange([screen])[0]
        place = self.place_on_screen(screen)
        print("Checking screen...")
        self.set_sprite("thinking") # Visual feedback
        
        vision_model = self.config.get("vision_model", "llama3.2-vision")
        self.vision_thread = VisionBrain(vision_model, persona.introduction(self.config.get("pet_name", "Digit"), self.config.get("system_prompt")),
                                         self.describe_look() if place else "", place, question,
                                         tuple(round(edge) for edge in (area.left, area.top, area.right, area.bottom)),
                                         self.config.get("pet_name", "Digit"), self.config.get("user_name", ""), self.open_windows(area))
        self.vision_thread.observation_ready.connect(self.handle_look_answer if question else self.handle_vision_response)
        start_thread(self.vision_thread)

    def open_windows(self, area):
        """The titles of the windows on a screen that can be seen, or None if this system doesn't tell."""
        titles = desktop_icons.window_titles(area.left, area.top, area.right, area.bottom)
        if titles is None: return None
        mine = [w.windowTitle() or "Chat" for w in QApplication.topLevelWidgets() if w.isVisible() and not front.belongs_to_digit(w)]
        return titles + mine

    def handle_vision_response(self, decision, text):
        if self.dozed_off(): return
        text = persona.drop_filler(text, "", self.config.get("pet_name", "Digit")) # Without "I'm Digit"
        if decision == "SPEAK" and text and not self.is_conversing():
            print(f"Vision Reacting: {text}")
            self.chat_bubble.add_remark(text)
            self.say(text)
        else:
            print(f"Vision decided to be silent: {text}")
            self.set_sprite(self.resting_face())

    def handle_look_answer(self, decision, text):
        # Skips handle_response: text on the screen must never run tools
        self.chat_bubble.show_reply(text or "I looked, but I'm not sure what I'm seeing.")

    def have_spontaneous_thought(self):
        """Generates a random thought or memory."""
        if random.random() < 0.25: # Ready-made, because "yes" has to start the game it names
            text = random.choice(["I'm bored. Want to play hide-and-seek?", "Want to play a game? I promise to lose. Maybe.",
                                  "Want to play tic-tac-toe? I've been practicing.", "I know some good riddles. Want to play?"])
            self.chat_bubble.add_remark(text)
            self.say(text, "happy")
            return
        print("Having a spontaneous thought...")
        self.set_sprite("thinking")
        
        ideas = [
            "Share one short, funny thought.",
            "Ask me something about my day.",
            "Tell me what you've been up to on my desktop.",
        ]
        # Something the user told it, but nothing sad
        known = [f["text"] for f in self.core.facts if f["kind"] not in ("wish", "dislikes") and not core.is_over(f) and not emotions.find_impact(f["said"]) and not re.search(r"\b(?:died|dead|sick|cancer|hospital|divorced|broke up|funeral)\b", f["text"])]
        ideas += [f"Ask me one short, friendly question about this: {fact}" for fact in random.sample(known, min(4, len(known)))]
        # Also something about Digit itself, such as what it likes
        details = persona.split_prompt(self.config.get("system_prompt") or persona.DEFAULT_PROMPT)[1]
        ideas += [f"Say something short and funny about this: {detail}" for _, detail in details]
        prompt = f"(I've been quiet for a while. {random.choice(ideas)})"
        
        pet_name = self.config.get("pet_name", "Digit")
        sys_prompt = self.config.get("system_prompt")
        chat_model = self.config.get("chat_model", "llama3.2")
        
        self.thought_worker = AIBrain(prompt, [{'role': 'user', 'content': prompt}], self.chat_bubble.memory_manager, None, pet_name, sys_prompt, chat_model, mood=self.describe_mood(), remember=False,
                                      look=self.describe_look(), user_name=self.config.get("user_name", ""))
        self.thought_worker.response_ready.connect(self.handle_thought_response)
        start_thread(self.thought_worker)

    def handle_thought_response(self, text, emotion):
        if self.dozed_off(): return
        if self.is_conversing():
            self.set_sprite(self.resting_face())
            return
        text = re.sub(r"\{\{.*?\}\}", "", text).strip() # Nobody asked for an action
        self.chat_bubble.add_remark(text)
        self.say(text, emotion)

    def open_chat(self):
        # Above Digit, and always fully on the screen
        self.hide_game.stop()
        self.stop_hovering()
        self.forget_way()
        self.is_walking = False
        self.show_chat()
        self.chat_bubble.activateWindow()
        self.chat_bubble.input.setFocus()

    def show_chat(self):
        """Shows the chat beside Digit, for something it has to say."""
        if self.chat_bubble.isVisible(): return
        if not self.hide_game.holds: # That would give away where Digit hides
            area = self.current_screen().availableGeometry()
            bubble_x = max(area.left(), min(self.x(), area.right() - self.chat_bubble.width()))
            bubble_y = max(area.top(), self.y() - self.chat_bubble.height())
            self.chat_bubble.move(bubble_x, bubble_y)
        self.chat_bubble.show()

    def open_chat_soon(self):
        """After a game, so that the user can say "again"."""
        QTimer.singleShot(1800, lambda: None if self.is_dragged or self.is_sleeping or self.hide_game.active or self.chat_bubble.isVisible() else self.open_chat())

    def answer_call(self):
        """Someone started Digit again while it was already running."""
        if self.body: self.body.play("wave")
        self.open_chat()

    def mousePressEvent(self, event):
        if self.hide_game.clicked(): return
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_walking = False
            self.is_dragged = True
            self.end_teleport()
            self.wrap = None
            self.hover_timer.stop()
            self.route = []
            self.forget_way()
            self.is_falling = False # Caught in the air
            self.throw.grab()
            self.throw.follow(event.globalPosition().toPoint(), event.timestamp())
            self.return_speed = None
            self.fall_height = 0
            self.drag_start_offset = event.globalPosition().toPoint() - self.pos()
            self.click_start_pos = event.globalPosition().toPoint()

    def mouseDoubleClickEvent(self, event):
        # The first click opened the chat, a popup that gets the end of the second one. Digit would feel held until then
        if not self.chat_bubble.isVisible(): self.mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.is_dragged and event.buttons() & Qt.MouseButton.LeftButton:
            new_pos = event.globalPosition().toPoint() - self.drag_start_offset
            self.move(new_pos)
            self.throw.follow(event.globalPosition().toPoint(), event.timestamp())
            if (event.globalPosition().toPoint() - self.click_start_pos).manhattanLength() >= 5:
                self.is_carried = True
            self.x_pos = new_pos.x()
            self.y_pos = new_pos.y()

    def mouseReleaseEvent(self, event):
        if self.is_dragged and event.button() == Qt.MouseButton.LeftButton:
            release_pos = event.globalPosition().toPoint()
            dist = (release_pos - self.click_start_pos).manhattanLength()
            
            if dist < 5: 
                self.is_dragged = self.is_carried = False
                self.open_chat()
            else:
                self.throw.follow(release_pos, event.timestamp())
                self.let_go(self.throw.release(event.timestamp()))

    def let_go(self, is_thrown=False):
        """The end of being carried around."""
        self.is_dragged = self.is_carried = False
        if not is_thrown and self.is_out_of_place():
            self.return_speed = 0
            self.raise_() # In front of the taskbar
        if not self.is_sleeping: self.carry_on()
        self.mind.had_company()


def run():
    graphics_chip.choose("low-power") # Leaves the stronger graphics chip to the AI model
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False) # Closing Settings would quit Digit
    pet = DesktopPet()
    pet.show()
    startup.finish(pet, pet.answer_call)
    sys.exit(app.exec())
