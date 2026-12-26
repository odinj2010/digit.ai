"""Digit copies the user: the mouse with its body, their words with its voice, and in time their sayings.

Mimic (pet.mimic) sees only where the mouse pointer is, never what it clicks or what is below it.
Phrases (core.phrases) learns short greetings, cheers and sayings, only from what the user says to
Digit, and only what came up again and again. Digit then uses one now and then in a finished reply.
The chat history keeps that reply without it, so the model doesn't start to repeat it.
"""
import json
import math
import random
import re
import threading
import time
from collections import deque
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

import commands
import typing_sense

# --- Phrases ---

GREETINGS = (r"good (?:morning|afternoon|evening)|what'?s (?:up|good|crackin\w*|poppin\w*)|how'?s it going|long time no see|look who it is|greetings|salutations|"
             r"h[ei]+y+a?|hi+|hello+|yo+|ay+o*|'?sup|w[ah]*[sz]+u+p+|howdy|hola|aloha|g'day|oi|ahoy|henlo|hiya")
CHEERS = (r"(?:hell|heck|oh) yeah?s?|let'?s (?:go+|gooo+)|no way|holy (?:cow|moly|smokes|guacamole|crap)|nice one|too cool|so cool|right on|far out|good stuff|"
          r"awesome(?:ness| sauce)?|sweet+|ni+ce+|cool(?: beans)?|sick|dope|rad|epic|legit|gnarly|neat|wicked|groovy|boo+ya+h?|woo+t?|wo+h?o+|ya+y+|yes{2,}|lit|fire|lovely|brilliant|"
          r"fantastic|amazing|excellent|bingo|boom|damn|dang|whoa+|wow+|hah+a[ha]*|lo+l|lma+o")
CALLS = r"dude|bro|bruh|brah|man|buddy|buddy boy|pal|homie|mate|boss|chief|champ|my (?:man|friend|dude|guy|robot)|amigo|fam|partner|sir|kiddo|little (?:guy|buddy|dude|man)|big guy"
CHEER = re.compile(rf"(?:(?:oh|wow|ok|okay|yes|yeah|ha)[\s,]+)?(?P<it>{CHEERS})(?:[\s,]+(?:{CALLS}))?", re.IGNORECASE)
CALL = re.compile(rf"(?:.*,\s*|(?:{GREETINGS}|{CHEERS}|thanks|thank you|yes|yeah|no|ok|okay|yep|nope|sure|sorry|good job|come on)[\s,]+)(?P<it>{CALLS})", re.IGNORECASE)
RUDE = re.compile(r"\b(?:\w*f+u+c+k\w*|shit\w*|bitch\w*|cunt\w*|dick\w*|asshole\w*|bastard\w*|n[i1]gg\w*|fag\w*|retard\w*|whore\w*|slut\w*|kill|die|dead|hate|suicid\w*)\b", re.IGNORECASE)
# These are answers or orders, not sayings
PLAIN = re.compile(r"(?:(?:yes|yeah|yep|yup|no|nope|nah|ok|okay|sure|please|thanks|thank you|thx|ty|right|true|maybe|idk|i (?:don't|do not) know|not (?:really|yet|now|sure)|never ?mind|stop|wait|again|more|"
                   r"another(?: one)?|go|go on|continue|what|why|how|when|where|who|which|done|ready|good|great|fine|bye|goodbye|good ?night|later|i see|got it|me too|same|really|and|but|so|well|um+|uh+|hm+|it|that|this|"
                   r"you|me|too|now|here|there|too|the|a|i|is|are|to|of|very|much|a lot|do it|go ahead|sorry|just kidding|i'?m (?:fine|good|okay|ok|back|here|bored|tired))[\s,]*)+", re.IGNORECASE)
NOT_A_SAYING = re.compile(r"\d|https?:|[\\/@{}<>_=]|^(?:(?:can|could|would|will|do|does|did|are|is|was|were|have|has|should|may|what|why|how|when|where|who|which|i|i'?m|i'?ve|i'?ll|my|we|you|you'?re|he|she|they|"
                          r"tell|show|give|open|close|play|pause|stop|start|turn|set|look|find|search|read|write|make|remember|forget|remind|let me|help|explain|come|move|walk|fly|jump|dance|sing|say|repeat|copy|take|put|"
                          r"get|be|don'?t|do|please|thanks|the|a|an|it'?s|that'?s|this|there)\b)", re.IGNORECASE)
KINDS = {"greeting": 3, "cheer": 3, "call": 3, "saying": 3} # In how many messages it has to come up
DAYS = {"greeting": 1, "cheer": 1, "call": 1, "saying": 2} # And on how many days. A saying can be about today's subject only
MOST = 300 # Kept while Digit isn't sure
EVERY = 8 # About one reply in so many gets one of the user's phrases
MOST_WORDS = 5


def pieces(text):
    """A message in parts, as the user separated them."""
    return [part.strip(" '\"-*") for part in re.split(r"[.!?;:\n]+|\s+-+\s+", text.replace("’", "'")) if part.strip(" '\"-*")]


def calm(phrase):
    """One spelling for "Yooo" and "yo", or "NICEEE" and "nice"."""
    return re.sub(r"(\w)\1{2,}", r"\1", " ".join(phrase.lower().split()))


def phrases_in(text, pet_name="Digit"):
    """[(kind, phrase)] that the user may be known for."""
    if len(text.split()) > 40 or RUDE.search(text): return []
    found = []
    for i, part in enumerate(pieces(re.sub(rf"[\s,]*\b{re.escape(pet_name)}\b", "", text, flags=re.IGNORECASE))):
        start = part.split(",")[0].strip()
        greeting = re.match(rf"(?:{GREETINGS})(?=$|[\s,])", part, re.IGNORECASE) if i == 0 and len(part.split()) < 7 else None
        cheer = CHEER.fullmatch(part) or CHEER.fullmatch(start)
        if greeting: found.append(("greeting", calm(greeting[0])))
        elif cheer: found.append(("cheer", calm(cheer["it"])))
        elif 2 <= len(part.split()) <= MOST_WORDS and len(part) <= 40 and not PLAIN.fullmatch(part) and not NOT_A_SAYING.search(part) and not text.rstrip().endswith("?"):
            found.append(("saying", calm(part)))
        if call := CALL.fullmatch(part): found.append(("call", calm(call["it"])))
    return list(dict.fromkeys(found))


class Phrases:
    """What the user says again and again. Part of Core 01, so it can be seen, forgotten and switched off."""

    def __init__(self, folder, learning=lambda: True, is_private=lambda text: False):
        self.path, self.learning, self.is_private = Path(folder) / "phrases.json", learning, is_private
        self.lock = threading.RLock()
        self.heard = {} # "saying|easy peasy": {"times", "days", "last", "used"}
        self.quiet = EVERY # Replies since the last one
        self.load()

    def load(self):
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.heard = {key: {"times": int(p["times"]), "days": [int(d) for d in p["days"]], "last": float(p["last"]), "used": int(p.get("used", 0))} for key, p in saved.items() if key.partition("|")[0] in KINDS}
        except FileNotFoundError: pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e: print(f"Phrases Load Error: {e}")

    def save(self):
        try:
            self.path.parent.mkdir(exist_ok=True)
            new = self.path.with_suffix(".new")
            new.write_text(json.dumps(self.heard, ensure_ascii=False), encoding="utf-8")
            new.replace(self.path)
        except OSError as e: print(f"Phrases Save Error: {e}")

    def hear(self, text, pet_name="Digit", sayings=False, now=None):
        """The user said this to Digit. Sayings count only in messages that weren't a request, so they are heard apart."""
        if not self.learning() or self.is_private(text): return
        now = now or time.time()
        found, today = [(k, p) for k, p in phrases_in(text, pet_name) if (k == "saying") == sayings], int((now - time.timezone) // 86400)
        if not found: return
        with self.lock:
            for kind, phrase in found:
                heard = self.heard.setdefault(f"{kind}|{phrase}", {"times": 0, "days": [], "last": 0, "used": 0})
                heard["times"], heard["last"] = heard["times"] + 1, now
                if today not in heard["days"]: heard["days"] = [*heard["days"], today][-9:]
            while len(self.heard) > MOST: # What came up once, long ago
                del self.heard[min(self.heard, key=lambda key: (self.is_theirs(key), self.heard[key]["last"]))]
            self.save()

    def is_theirs(self, key):
        kind, heard = key.partition("|")[0], self.heard[key]
        return heard["times"] >= KINDS[kind] and len(heard["days"]) >= DAYS[kind]

    def known(self, kind=None):
        """[(kind, phrase)] that Digit picked up, the most used first."""
        with self.lock:
            keys = sorted((key for key in self.heard if self.is_theirs(key)), key=lambda key: -self.heard[key]["times"])
        return [(k, phrase) for k, _, phrase in (key.partition("|") for key in keys) if kind in (None, k)]

    def forget(self, phrase):
        """Returns whether Digit knew it."""
        with self.lock:
            gone = [key for key in self.heard if key.partition("|")[2] == calm(phrase)]
            known = any(self.is_theirs(key) for key in gone)
            for key in gone: del self.heard[key]
            if gone: self.save()
        return known

    def clear(self):
        with self.lock:
            self.heard = {}
            self.path.unlink(missing_ok=True)

    def spice(self, reply, asked, emotion="", banned=(), chance=random.random, choice=random.choice):
        """The reply, now and then with one of the user's own phrases in it."""
        self.quiet += 1
        if not self.learning() or emotion in ("sad", "angry") or len(reply.split()) > 45 or "\n" in reply: return reply
        def pick(kind):
            fitting = [p for _, p in self.known(kind) if p not in banned and not re.search(rf"\b{re.escape(p)}\b", reply, re.IGNORECASE)][:6]
            return choice(fitting) if fitting else None
        start = re.match(r"(?:hey|hi|hello|yo|greetings)(?: there)?(?=[\s,!.])", reply, re.IGNORECASE)
        said_hello = any(kind == "greeting" for kind, _ in phrases_in(asked))
        if said_hello and start and chance() < 0.5 and (phrase := pick("greeting")) and not phrase.startswith("good"): # Greets back in their words
            return self.used("greeting", phrase, phrase[:1].upper() + phrase[1:] + reply[start.end():])
        if self.quiet < EVERY // 2 or chance() > 2 / EVERY: return reply
        kinds = [kind for kind in KINDS if kind != "greeting"]
        random.shuffle(kinds)
        for kind in kinds:
            phrase = pick(kind)
            if not phrase or kind == "cheer" and emotion not in ("happy", "surprised", "excited"): continue
            if kind == "cheer": return self.used(kind, phrase, f"{phrase[:1].upper()}{phrase[1:]}! {reply}")
            if kind == "call":
                first = re.match(r"([^.!?\"*,]{8,70})([.!])(?=\s|$)", reply)
                if first: return self.used(kind, phrase, f"{first[1]}, {phrase}{first[2]}{reply[first.end():]}")
            if kind == "saying" and reply.rstrip()[-1:] in ".!": return self.used(kind, phrase, f"{reply} {phrase[:1].upper()}{phrase[1:]}, as you'd say.")
        return reply

    def used(self, kind, phrase, reply):
        self.quiet = 0
        with self.lock:
            heard = self.heard.get(f"{kind}|{phrase}")
            if heard:
                heard["used"] += 1
                self.save()
                if heard["used"] == 1 and kind != "saying": reply += f" Yes, I got \"{phrase}\" from you."
        return reply


# --- What the user can say ---

AFTER_ME = re.compile(r"(?:repeat|say)(?: this| it| that)? after me(?: please)?(?:[\s,:;.\-]+(?P<what>.+))?|(?:repeat|copy) this\s*[:;\-]+\s*(?P<this>.+)|(?:can|could) you (?:say|repeat) (?P<can>.+)", re.IGNORECASE | re.DOTALL)
PARROT = re.compile(r"(?:repeat|copy|echo|mimic|parrot|say)(?: back)? (?:everything|whatever|all|what)(?: that)? i(?:'m| am)? (?:say|saying|type|write|tell you)(?: back)?|(?:be|play|act like) (?:a |my )?(?:parrot|copycat|echo)|(?:mimic|copy|imitate) (?:my )?(?:words|voice)|repeat after me", re.IGNORECASE)
MOUSE = re.compile(r"(?:copy|mimic|mirror|imitate) (?:me|what i do|what i'm doing|(?:my|the) (?:moves|movements?|hand|(?:mouse|cursor|pointer)(?: (?:moves|movements?))?))(?: (?:with your body|again|now|too))?|(?:do what i(?: do|'m doing)|follow my (?:moves|movements?|mouse|cursor|hand))|(?:let's )?play (?:copycat|mirror)|dance with my mouse|be my (?:mirror|shadow)|monkey see,? monkey do", re.IGNORECASE)
CAN_YOU = re.compile(r"(?:can|do|could) you (?:copy|mimic|imitate|repeat) (?:me|people|things|what i (?:do|say)|my (?:moves|voice|mouse))", re.IGNORECASE)
STOP = re.compile(r"(?:okay |ok |please |now |alright )*(?:stop|quit|enough|cut it out|knock it off)(?: (?:it|that|copying|repeating|mimicking|mirroring|echoing|the (?:copying|parrot(?: thing)?)|being (?:a |my )?(?:parrot|copycat|mirror|shadow)|copying me|repeating (?:me|after me|everything)|mimicking me))*(?: (?:please|now|already|me))*|stop", re.IGNORECASE)
PHRASES = re.compile(r"(?:what|which) (?:phrases|sayings|words|slang|expressions)(?: of mine)? (?:have|did|do) you (?:pick(?:ed)? up|learn(?:ed|t)?|know|get|got|copied|copy)(?: (?:up )?from me)?|what (?:have|did) you (?:pick(?:ed)? up|copied|copy) from me|do i (?:have|say) (?:any )?(?:catch ?phrases|sayings)|what(?:'s| is| are) my (?:catch ?phrases?|sayings?)|(?:what do i (?:always|often) say|how do i talk)", re.IGNORECASE)
FORGET = re.compile(r"(?:forget|unlearn|don't use|stop using) (?:the (?:phrase|word|saying)|my (?:phrase|word|saying)) [\"“']?(?P<what>.+?)[\"”']?", re.IGNORECASE)

READY = [("happy", "Copycat mode! Move your mouse, I dare you."), ("happy", "Okay, you lead. Move that mouse!"), ("happy", "Monkey see, robot do. Go!")]
ENOUGH = ["Phew. You move a lot.", "Okay, that's my workout for today.", "I think I've got you figured out now."]


class Mimic(QObject):
    """Copies the user while asked to, and now and then the mouse by itself."""
    TICK_MS = 33
    LATER = 0.18 # Seconds behind the mouse, or it looks like a remote control
    ASKED_SECONDS = 40
    REACH = 0.2 # How much of the screen's height the mouse has to move for the whole reach
    ECHOES = 12 # Then Digit has had enough

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.phrases = pet.core.phrases
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.until = self.moved_at = 0.0
        self.asked = False
        self.echoes = 0 # How many more messages Digit repeats
        self.last_look = (QCursor.pos(), time.monotonic())
        self.rest = None # Where the mouse is when Digit stands straight. It follows the mouse slowly

    @property
    def is_active(self): return self.timer.isActive()

    def body(self):
        pet = self.pet
        return pet.body if pet.body and pet.body.is_ready and pet.label.isHidden() else None

    # --- The mouse ---

    def is_tempting(self):
        """Whether the user moves the mouse a lot right now, so Digit may copy it by itself."""
        (before, when), now = self.last_look, time.monotonic()
        self.last_look = (QCursor.pos(), now)
        moved = self.last_look[0] - before
        return bool(self.body()) and now - when < 60 and abs(moved.x()) + abs(moved.y()) > 150 and not typing_sense.is_full_screen()

    def start(self, asked=False):
        """Returns False if Digit can't right now."""
        pet = self.pet
        if not self.body() or pet.is_sleeping or pet.is_dragged or not pet.is_steady(): return False
        if asked:
            pet.dancer.stop()
            pet.forget_way()
        pet.is_walking = False
        self.asked, now = asked, time.monotonic()
        self.until = now + (self.ASKED_SECONDS if asked else random.uniform(7, 15))
        self.moved_at, self.last, self.rest = now, None, None
        self.trail = deque() # (when, x, y)
        self.angle, self.turned = None, 0.0
        self.timer.start(self.TICK_MS)
        return True

    def stop(self):
        if not self.timer.isActive(): return
        self.timer.stop()
        if self.pet.body: self.pet.body.mirror(None)

    def tick(self):
        pet, now, at = self.pet, time.monotonic(), QCursor.pos()
        if not self.body() or pet.is_sleeping or pet.is_dragged or pet.is_walking or not pet.is_steady() or now > self.until or (not self.asked and (pet.chat_bubble.isVisible() or pet.focus.is_active)):
            if self.asked and now > self.until and self.body() and pet.is_steady(): self.finish()
            return self.stop()
        screen = QGuiApplication.screenAt(at) or QGuiApplication.primaryScreen()
        if screen is None: return self.stop()
        reach = self.REACH * screen.geometry().height()
        if self.rest is None: self.rest = [at.x(), at.y()]
        if self.last != at:
            if self.last: self.count_circles(at.x() - self.last.x(), at.y() - self.last.y())
            if not self.is_active: return # Now it spins
            self.last, self.moved_at = at, now
        elif now - self.moved_at > (12 if self.asked else 4): return self.stop() # Nothing to copy
        for i, place in enumerate((at.x(), at.y())):
            away = place - self.rest[i]
            self.rest[i] += away * min(1, self.TICK_MS / 1000 / 1.6) # Holding still becomes the middle again
            if abs(away) > 1.6 * reach: self.rest[i] = place - math.copysign(1.6 * reach, away)
        self.trail.append((now, (at.x() - self.rest[0]) / reach, (self.rest[1] - at.y()) / reach))
        while len(self.trail) > 1 and self.trail[1][0] <= now - self.LATER: self.trail.popleft()
        _, x, y = self.trail[0]
        pet.body.mirror((round(math.tanh(1.2 * x), 3), round(math.tanh(1.2 * y), 3)))

    def count_circles(self, x, y):
        """Three quick circles make Digit spin its head."""
        if math.hypot(x, y) < 6: return
        angle = math.atan2(y, x)
        if self.angle is not None:
            step = math.remainder(angle - self.angle, math.tau)
            self.turned = self.turned * 0.985 + (step if abs(step) < 2 else 0)
        self.angle = angle
        if abs(self.turned) > 2.5 * math.tau:
            self.turned = 0
            if self.pet.has_effect("moves") and "headspin" in self.pet.body.effects["moves"]:
                self.stop()
                self.pet.do_move("headspin")

    def finish(self):
        if not self.pet.chat_bubble.isVisible() and not self.pet.talk_timer.isActive(): self.pet.say(random.choice(ENOUGH), "happy")

    # --- The chat ---

    def hear(self, text, sayings=False):
        self.phrases.hear(text, self.pet.config.get("pet_name", "Digit"), sayings)

    def answer(self, text):
        """(reply, emotion), or None if the message is about something else."""
        name = self.pet.config.get("pet_name", "Digit")
        said = commands._strip_politeness(text.replace("’", "'"), name)
        if self.echoes:
            if STOP.fullmatch(said):
                self.echoes = 0
                return random.choice(["Fine. My own words again.", "Okay, okay. I have my own thoughts too, you know."]), "happy"
            self.echoes -= 1
            if not self.echoes: return f"{echo(text)} And that's enough. I'm out of parrot.", "happy"
            return echo(text), "neutral"
        if self.is_active and STOP.fullmatch(said):
            self.stop()
            return random.choice(["Okay, I'm me again.", "Fine. You were hard to follow anyway."]), "happy"
        if PHRASES.fullmatch(said): return self.tell_phrases(), "happy"
        if match := FORGET.fullmatch(said):
            return (f"\"{match['what']}\" is gone from my vocabulary." if self.phrases.forget(match["what"]) else f"I never picked up \"{match['what']}\"."), "neutral"
        if CAN_YOU.fullmatch(said): return "Sure! Say \"copy my mouse\", and I move like you do. Or say \"repeat after me\" and anything you like.", "happy"
        if PARROT.fullmatch(said):
            self.echoes = self.ECHOES
            return "Okay, I'll repeat everything you say. Say \"stop\" when it gets annoying.", "happy"
        match = AFTER_ME.fullmatch(said)
        what = match and (match["what"] or match["this"] or match["can"])
        if what and not (match["can"] and (len(what.split()) > 8 or re.search(r"\b(?:that|it|this|something|anything|more|again|(?:my|your) name)\b", what, re.IGNORECASE))): return echo(what), "neutral"
        if MOUSE.fullmatch(said):
            if not self.pet.body or not self.pet.label.isHidden(): return "I need my 3D body for that. You can pick one in Settings, under Look.", "neutral"
            emotion, reply = random.choice(READY)
            QTimer.singleShot(1200, lambda: (self.pet.chat_bubble.hide(), self.start(asked=True)))
            return reply, emotion
        return None

    def tell_phrases(self):
        known = [f"\"{phrase}\"" for _, phrase in self.phrases.known()][:6]
        if not self.phrases.learning(): return "None. My learning is switched off, so I don't pick anything up."
        if not known: return "None yet. I pick one up when you say it to me again and again."
        return f"From you, I picked up {known[0] if len(known) == 1 else ', '.join(known[:-1]) + ' and ' + known[-1]}. I use them when you're not expecting it."

    def in_your_words(self, reply, asked, emotion, banned):
        return self.phrases.spice(reply, asked, emotion or "", [word.lower() for word in banned])


def echo(text):
    """The user's words for Digit to say. "I'm the best" stays as it is: that's the joke."""
    text = " ".join(re.sub(r"[{}*]", "", text).split()).strip("\"“” ")[:300]
    return (text[:1].upper() + text[1:]) + ("" if text[-1:] in ".!?" else ".") if text else "Hm?"


class PhrasesPage(QWidget):
    """Settings > Core 01 > Phrases: what Digit picked up from the user, to see and to forget."""

    def __init__(self, phrases):
        super().__init__()
        self.phrases, self.shown = phrases, None
        inside = QVBoxLayout(self)
        label = QLabel("Greetings, cheers and sayings that you use a lot when you talk to Digit. It uses one now and then.")
        label.setWordWrap(True)
        inside.addWidget(label)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        inside.addWidget(self.list)
        buttons = QHBoxLayout()
        self.btn_forget = QPushButton("Forget selected")
        self.btn_forget.clicked.connect(self.forget)
        buttons.addWidget(self.btn_forget)
        buttons.addStretch()
        inside.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def refresh(self):
        known = self.phrases.known()
        if known == self.shown: return
        self.shown = known
        self.list.clear()
        for kind, phrase in known:
            item = QListWidgetItem(f"{phrase}   ({kind if kind != 'call' else 'what you call Digit'})")
            item.setData(Qt.ItemDataRole.UserRole, phrase)
            self.list.addItem(item)

    def forget(self):
        for item in self.list.selectedItems(): self.phrases.forget(item.data(Qt.ItemDataRole.UserRole))
        self.refresh()
