"""What Core 01 does while Digit sleeps: it goes over what the user said and keeps what matters.

The chat model only rewords each message as facts. core.py decides whether to keep them, and drops
any with something in it that the user didn't say. It runs only while nobody uses the computer and it
isn't on battery, and stops within a moment when that changes.
"""
import json
import re
import threading
import time

import psutil
from PyQt6.QtCore import QObject, QThread, QTimer, pyqtSignal

import core
import startup

try: from chess_training import waits_for_quiet # One rule for everything that learns
except ImportError: waits_for_quiet = None # The chess package is missing

FREE_MB = 500 # Below this, loading the chat model would slow Windows down

INSTRUCTIONS = """You take notes about the user for a desktop robot. You get one message from the user. Write each thing it says about the user's life as a fact.
- One short sentence for each fact, that starts with "The user" and uses only the words of the message. Keep names. Call the user "they", never "he" or "she".
- At most three facts. If the message says nothing about the user's life, facts is empty.
- Give your answer as JSON."""
EXAMPLES = [("My brother Tom is coming over, he lives in Boston. I'm making pizza", ["The user has a brother, Tom, who lives in Boston.", "The user is making pizza."]),
            ("that's a cool trick!", []),
            ("I love making pizza on Sundays", ["The user loves making pizza on Sundays."])]
FORMAT = {"type": "object", "properties": {"facts": {"type": "array", "items": {"type": "string"}, "maxItems": 3}}, "required": ["facts"]}

CHANGE_INSTRUCTIONS = """Two notes about the same person. The new note was written later. Can the old note still be completely true today, now that the new note is true?
Two different people, pets or likes can both be true. A change, such as a new home, a new favorite, or stopping something, makes the old note false."""
CHANGE_EXAMPLES = [("Old: The user lives in Rome.\nNew: The user moved to Paris.", "no"), ("Old: The user likes tea.\nNew: The user likes cake.", "yes")]
CHANGE_FORMAT = {"type": "object", "properties": {"both_true": {"type": "string", "enum": ["yes", "no"]}}, "required": ["both_true"]}


def _ask(model, instructions, examples, message, form):
    messages = [{"role": "system", "content": instructions}]
    for question, answer in examples: messages += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
    answer = startup.chat(model=model, messages=messages + [{"role": "user", "content": message}], think=False, format=form, options={"temperature": 0, "num_predict": 160})
    try: return json.loads(answer["message"]["content"])
    except ValueError: return {} # Cut off


def find_facts(model, said):
    """What a message says about the user, as sentences that start with "The user"."""
    answer = _ask(model, INSTRUCTIONS, [(q, json.dumps({"facts": facts})) for q, facts in EXAMPLES], said, FORMAT)
    facts = [" ".join(str(fact).split()) for fact in answer.get("facts", [])]
    return [fact for fact in dict.fromkeys(facts) if re.match(r"the user\b", fact, re.IGNORECASE) and core.is_grounded(fact, said) and not core.is_passing(fact, said)]


def is_outdated(model, old, new):
    answer = _ask(model, CHANGE_INSTRUCTIONS, [(q, json.dumps({"both_true": a})) for q, a in CHANGE_EXAMPLES], f"Old: {old}\nNew: {new}", CHANGE_FORMAT)
    return answer.get("both_true") == "no"


class Review(QThread):
    """Goes over new messages, one by one, until it is told to stop."""
    reviewed = pyqtSignal(int, int) # New facts, changed facts

    def __init__(self, memory, model, after=None):
        super().__init__()
        self.memory, self.model, self.after = memory, model, after
        self.wants_stop = False

    def run(self):
        new = changed = 0
        try:
            while not self.wants_stop:
                self.memory.has_new = False
                entries = self.memory.not_reviewed()
                if not entries: break
                for name, said, when in entries:
                    if self.wants_stop: break
                    results = []
                    if not core.is_private(said):
                        for fact in find_facts(self.model, said):
                            results.append(self.memory.core.learn_fact(fact, said, when, ask=lambda old, now: is_outdated(self.model, old, now)))
                    new += results.count("new")
                    changed += results.count("changed")
                    self.memory.mark_reviewed(name, bool(results))
            if self.wants_stop: self.memory.has_new = True
            self.memory.core.train()
        except Exception as e:
            self.memory.has_new = True
            self.failed = str(e)
            print(f"{core.NAME} Review Error: {e}")
        finally:
            if self.after: self.after()
        self.reviewed.emit(new, changed)

    failed = ""


class Learner(QObject):
    """Decides when the review runs."""
    CHECK_MS = 3000

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.memory = pet.chat_bubble.memory_manager
        self.review = None
        self.learned = [0, 0] # New and changed facts since Digit last told about them
        self.retry_at = 0
        self.why_not = "" # What it waits for, for Settings
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(self.CHECK_MS)

    @property
    def is_running(self):
        return self.review is not None and self.review.isRunning()

    def waits_for(self):
        """Why it can't go over the chats now, or "" if it can."""
        if not self.memory.core.learning: return "Learning is off."
        if waits_for_quiet: reason = waits_for_quiet(self.pet)
        else:
            battery = psutil.sensors_battery()
            busy = time.time() - self.pet.last_activity_time < 180 or self.pet.chat_bubble.isVisible() or self.pet.is_thinking()
            reason = "Waiting until you have been away for 3 minutes." if busy else "Waiting for the charger." if battery and not battery.power_plugged else ""
        if reason: return reason
        if not self.is_running:
            if self.pet.config.get("idle_timeout", 5) and not self.pet.is_sleeping: return "Waiting until Digit sleeps."
            if psutil.virtual_memory().available / 1e6 < FREE_MB: return "Waiting for more free memory."
        return ""

    def check(self):
        chess = getattr(self.pet, "chess_training", None)
        reason = self.waits_for()
        self.why_not = reason
        if self.is_running:
            if reason: self.review.wants_stop = True
            return
        if self.pet.reading.is_studying or self.pet.curiosity.is_dreaming: return
        if chess: chess.others_turn = False
        if reason or not self.memory.has_new or time.monotonic() < self.retry_at: return
        if chess:
            chess.others_turn = True
            if chess.is_running: return # It ends within a few seconds
        self.start()

    def start(self):
        import main # Not at the top, because main.py imports this file
        pet = self.pet
        self.review = Review(self.memory, pet.config.get("chat_model", "llama3.2"), lambda: pet.unload_vram() if pet.is_sleeping else None)
        self.review.reviewed.connect(self.finish)
        main.start_thread(self.review)
        print(f"{core.NAME}: going over what the user said.")

    def finish(self, new, changed):
        self.learned[0] += new
        self.learned[1] += changed
        if new: self.memory.core.diary.note("learned", f"I learned {new} new thing{'' if new == 1 else 's'} about you while I slept.")
        if self.review and self.review.failed: self.retry_at = time.monotonic() + 600
        print(f"{core.NAME}: {new} new facts, {changed} changed.")

    def stop(self):
        """Before Digit closes. What it already went over is saved."""
        self.timer.stop()
        if self.is_running:
            self.review.wants_stop = True
            self.review.wait(3000)

    def dream(self):
        """What Digit says after waking up if it learned something, or None. Only once each time."""
        (new, changed), self.learned = self.learned, [0, 0]
        if not new and not changed: return None
        things = f"{new} new thing{'' if new == 1 else 's'} about you" if new else f"{changed} thing{'' if changed == 1 else 's'} that changed for you"
        return f"I sorted my memories while I slept. I learned {things}."
