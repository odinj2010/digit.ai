"""Core 01, Digit's own brain: what it has learned, and the small network that learns what the user enjoys.

It learns only from what the user says to Digit, and from how they react. Digit's own replies,
web pages, screenshots and typing in other programs never get in here. Everything stays in FOLDER
on this computer. core_review.py fills it while Digit sleeps, core_chat.py is how the user talks
about it, and core_settings.py shows it.
"""
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path

import numpy as np

import curiosity
import diary
import library
import mimic

NAME = "Core 01" # What Digit's own brain is called everywhere the user sees it
FOLDER = Path("core_memory")

MOST_FACTS = 500
CLOSE = 1.45 # How far apart a message and a fitting fact can be. Higher means less related
KINDS = {"person": "People", "pet": "Pets", "likes": "Likes", "dislikes": "Dislikes", "project": "Projects", "work": "Work", "place": "Places",
         "plan": "Plans", "wish": "How you want me to be", "other": "Other"}

# Never kept, also not in memory.py
SECRET = re.compile(r"\b(?:password|passcode|passwort|pin(?: code| number)?|ssn|social security|credit card|card number|cvv|iban|account number|routing number|"
                    r"api key|secret key|private key|seed phrase|recovery (?:code|phrase))\b|\b(?:\d[ -]?){9,}\b", re.IGNORECASE)
LONGEST_MESSAGE = 80 # Words. Longer ones are usually pasted, so they may not be about the user


def is_private(text):
    """True for messages that Digit must not keep."""
    return bool(SECRET.search(text)) or len(text.split()) > LONGEST_MESSAGE


# --- Sorting facts. Small models are good at wording them, but not at judging them. ---

FAMILY = (r"mom|mum|mother|dad|father|parents?|brothers?|sisters?|sons?|daughters?|kids?|child(?:ren)?|baby|wife|husband|partner|fianc[eé]e?|(?:girl|boy)?friends?|"
          r"grand\w+|nana|uncles?|aunts?|cousins?|niece|nephew|roommates?|neighbou?rs?|boss|coworkers?|colleagues?|teacher|doctor")
PETS = r"dogs?|pupp(?:y|ies)|cats?|kittens?|pets?|horses?|birds?|parrots?|hamsters?|rabbits?|fish|turtles?|snakes?"
SORTS = [
    ("dislikes", r"\b(?:hates?|dislikes?|can't stand|cannot stand|allergic|(?:doesn't|does not|don't|didn't) (?:really )?(?:like|love|enjoy|eat|drink|want))\b"),
    ("plan", r"\b(?:on (?:mon|tues|wednes|thurs|fri|satur|sun)day|tomorrow|tonight|next (?:week|month|year|\w+day)|this (?:week|weekend|month|summer|winter|spring|fall|year)|going to|wants? to|plans? to|will|"
             r"exam|interview|appointment|deadline|wedding|vacation|trip)\b"),
    ("project", r"\b(?:building|writing|making|coding|programming|designing|developing|working on|learning|restoring|composing|recording|studying|project)\b"),
    ("likes", r"\b(?:loves?|likes?|enjoys?|favou?rites?|fan of|into|obsessed|prefers?|plays?|collects?)\b"),
    ("pet", rf"\b(?:{PETS})\b"),
    ("person", rf"\b(?:{FAMILY})\b"),
    ("work", r"\b(?:works?|job|employed|company|career|school|college|university|class)\b"),
    ("place", r"\b(?:lives?|moved|from|born|house|apartment|city|town)\b"),
]
# True only for a moment, or not about the user's life at all
PASSING = re.compile(
    r"\b(?:right now|at the moment|currently (?:eating|drinking|sitting)|just (?:ate|had|got|woke|did|finished|made|saw|came|went)|(?:is|was) just|today|this (?:morning|afternoon|evening)|again|"
    r"needs? to|has to|have to|can't find|cannot find|"
    r"(?:is|are|feels?|am|was|gets?|getting) (?:so |very |really |a bit |a little |kind of |pretty |too |just |still )*(?:hungry|thirsty|tired|bored|sleepy|sad|happy|angry|mad|cold|hot|sick|busy|fine|good|okay|ok|great|back|here|ready|sure|sorry|"
    r"done|late|lost|confused|excited|awake|exhausted|stressed|nervous|annoyed|kidding|joking))\b"
    r"|\bthe user(?:'s| is| was)? (?:just )?(?:kidding|joking|asking|wondering|talking|telling|saying)\b|\b(?:wants? (?:you|the assistant|digit)|(?:thinks?|says?|said|told|asked) (?:that )?(?:you|digit|the robot|the assistant))\b", re.IGNORECASE)
NAME_FACT = re.compile(r"^the user(?:'s (?:\w+ )?name\b| is (?:named|called)\b| goes by\b)", re.IGNORECASE) # The name has its own place: config "user_name"
ABOUT_DIGIT = re.compile(r"\b(?:you're|you are|(?:i|we) (?:\w+ )?(?:think|like|love|hate|want|need|hope|know|told|wish|bet) you)\b", re.IGNORECASE)
SOON = re.compile(r"\b(?:on \w+day|tomorrow|tonight|(?:this|next) (?:week|weekend|\w+day))\b", re.IGNORECASE)
SOON_DAYS = 14 # After this, "my exam is on Friday" is old news
LASTING = re.compile(r"\b(?:every|always|never|usually|often|allergic|named|called|favou?rite|birthday)\b", re.IGNORECASE)


def sort_of(fact):
    """Which of KINDS a fact is."""
    return next((kind for kind, words in SORTS if re.search(words, fact, re.IGNORECASE)), "other")


def is_passing(fact, said=""):
    """True if it won't matter next month. "My exam is on Friday and I'm nervous" does, "I'm nervous" doesn't."""
    if NAME_FACT.search(fact): return True
    if ABOUT_DIGIT.search(said.replace("’", "'")): return True
    if LASTING.search(fact): return False
    if not PASSING.search(fact) and not re.search(r"\b(?:right now|at the moment|today)\b", said, re.IGNORECASE): return False
    return not re.search(rf"\b(?:exam|interview|wedding|project|{FAMILY}|{PETS})\b.*\b(?:named|called|on \w+day|tomorrow|next)\b", fact, re.IGNORECASE)


def is_over(fact):
    return bool(SOON.search(fact["text"])) and time.time() - fact["when"] > SOON_DAYS * 86400


SMALL_WORDS = set("a an and are as at be been but by do does doesn't don't for from had has have he her him his i in is isn't it its me my not of on or our she so some "
                  "than that the their them then there they this they'd they'll they're it's to too was we were who whose will with you your user user's users name named called about also really very "
                  "just now when which while because out up down off over all any more most used use one".split())


def content_words(text):
    return [word.removesuffix("'s") for word in re.findall(r"[a-z0-9][\w'-]*", text.lower().replace("’", "'")) if word not in SMALL_WORDS]


def _same_word(one, other):
    """Also "loves" and "love", or "building" and "build"."""
    if one == other: return True
    short = min(len(one), len(other))
    return short >= 3 and one[:max(3, short - 1)] == other[:max(3, short - 1)] and abs(len(one) - len(other)) <= 3


def is_grounded(fact, said):
    """True if the user really said all of it. Small models sometimes add things."""
    known = content_words(said)
    return all(any(_same_word(word, other) for other in known) for word in content_words(fact))


# --- What can only be true once, so that a new fact replaces the old one ---

SLOTS = [("home", r"\b(?:lives?|living|moved|moving) (?:in|to|near|back to)\b"), ("job", r"\b(?:works? (?:as|at|for|in)|(?:new )?job (?:as|at)|is an? \w+(?:er|or|ist|ian|nurse|chef|student))\b"),
         ("birthday", r"\bbirthday\b"), ("age", r"\byears old\b"), ("favorite", r"\bfavou?rite (?P<of>[\w ]+?) (?:is|are)\b")]
CHANGE = re.compile(r"\b(?:quit|stopped|gave up|given up|no longer|not anymore|any ?more|finished|passed|failed|sold|lost|broke up|divorced|switched|changed|instead|now|new|used to|died|doesn't|moved)\b", re.IGNORECASE)
GOOD, BAD = re.compile(r"\b(?:loves?|likes?|enjoys?)\b", re.IGNORECASE), re.compile(r"\b(?:hates?|dislikes?|can't stand|(?:doesn't|does not) (?:like|love|enjoy))\b", re.IGNORECASE)


def _slot(fact):
    for name, words in SLOTS:
        match = re.search(words, fact, re.IGNORECASE)
        if match:
            who = re.search(rf"\b(?:{FAMILY}|{PETS})\b", fact, re.IGNORECASE)
            return name, (match["of"].lower() if name == "favorite" else ""), who[0].lower().rstrip("s") if who else "user"
    return None


def compare(old, new, distance):
    """What a new fact means for an old one: "same", "replaces", "maybe" (ask the model) or "" (both are true)."""
    if distance < 0.12 or set(content_words(new)) == set(content_words(old)): return "same"
    if distance < 0.75 and bool(BAD.search(old)) != bool(BAD.search(new)) and (GOOD.search(old) or BAD.search(old)) and (GOOD.search(new) or BAD.search(new)):
        return "replaces"
    slot = _slot(new)
    if slot and slot == _slot(old): return "replaces"
    return "maybe" if distance < 1.2 and CHANGE.search(new) else ""


# --- The network that learns what the user enjoys ---

class Taste:
    """Five tiny neural networks that learn, from the user's reactions, what they will enjoy.

    Each has 384 numbers for the meaning of a text as input, a hidden layer, and one answer from 0 to 1.
    They start from different random weights, so where they disagree, Digit doesn't know yet and tries things out."""
    NETWORKS, HIDDEN, STEPS = 5, 8, 150
    MOST = 600 # Reactions kept
    NEEDS = 4 # Reactions before it has a say

    def __init__(self):
        self.reactions = [] # [kind, text, 1 for liked or 0, when, how much it counts]
        self.weights = [] # [(into hidden, out of hidden, offset), ...]
        self.accuracy = None # How often it is right about reactions it hasn't learned from

    def judge(self, vectors):
        """Each network's answer for each vector."""
        x = np.asarray(vectors, np.float32) * 3
        return np.array([1 / (1 + np.exp(-(np.tanh(x @ a) @ b + c))) for a, b, c in self.weights])

    def ready(self):
        liked = sum(r[2] for r in self.reactions)
        return len(self.reactions) >= self.NEEDS and 0 < liked < len(self.reactions)

    def train(self, vectors):
        """Learns from all reactions, given what their texts mean."""
        if not self.ready():
            self.weights = []
            return
        x, y = np.asarray(vectors, np.float32) * 3, np.array([r[2] for r in self.reactions], np.float32)
        age = (time.time() - np.array([r[3] for r in self.reactions])) / 86400
        weight = 0.5 ** (age / 120) * np.array([r[4] for r in self.reactions]) # Tastes change
        self.accuracy = self._check(x, y, weight) if min(y.sum(), len(y) - y.sum()) >= 4 else None
        self.weights = [self._fit(x, y, weight, seed) for seed in range(self.NETWORKS)]

    def _fit(self, x, y, weight, seed, hidden=HIDDEN):
        rng = np.random.default_rng(seed)
        parts = [rng.normal(0, 0.3, (x.shape[1], hidden)).astype(np.float32), rng.normal(0, 0.3, hidden).astype(np.float32), np.float32(0)]
        weight = weight * np.where(y > 0.5, 1 / max(1e-6, weight[y > 0.5].sum()), 1 / max(1e-6, weight[y <= 0.5].sum())) # Liked and not liked count the same
        weight = weight / weight.sum()
        first, second = [0, 0, 0], [0, 0, 0] # Adam's memory of earlier steps
        for step in range(1, self.STEPS + 1):
            inside = np.tanh(x @ parts[0])
            error = (1 / (1 + np.exp(-(inside @ parts[1] + parts[2]))) - y) * weight
            slopes = [x.T @ (np.outer(error, parts[1]) * (1 - inside ** 2)) + 0.002 * parts[0], inside.T @ error + 0.02 * parts[1], error.sum()]
            for i, slope in enumerate(slopes):
                first[i] = 0.9 * first[i] + 0.1 * slope
                second[i] = 0.999 * second[i] + 0.001 * slope ** 2
                parts[i] = parts[i] - 0.05 * (first[i] / (1 - 0.9 ** step)) / (np.sqrt(second[i] / (1 - 0.999 ** step)) + 1e-8)
        return tuple(np.asarray(part, np.float32) for part in parts)

    def _check(self, x, y, weight, parts=5):
        """Trains without a fifth of the reactions and asks about those, five times. The share it gets right."""
        group = np.random.default_rng(1).permutation(len(y)) % parts
        right = []
        for i in range(parts):
            learn = group != i
            if learn.all() or y[learn].min() == y[learn].max(): continue
            a, b, c = self._fit(x[learn], y[learn], weight[learn], i)
            guess = np.tanh(x[~learn] @ a) @ b + c > 0
            right += list(guess == (y[~learn] > 0.5))
        return round(float(np.mean(right)), 2) if right else None


# --- All of it together ---

class Core:
    """Thread-safe, because replies, the review and the window all use it."""

    def __init__(self, embed, folder=FOLDER):
        self.embed_texts = embed # Turns texts into lists of 384 numbers that show what they mean
        self.folder = Path(folder)
        self.lock = threading.RLock()
        self.learning = True # The switch in Settings
        self.meanings = {} # Text: its vector, for facts, corrections and lines
        self.last_shown = None # (kind, text, when): what the user may react to
        self.scores = {} # Line: how much each network thinks the user will enjoy it
        self.lines = [] # Ready-made lines that Digit picks from
        self.diary = diary.Diary(self.folder, lambda: self.learning) # What the two did
        self.library = library.Library(self.folder / "library", embed, lambda: self.learning) # What it has read
        self.phrases = mimic.Phrases(self.folder, lambda: self.learning, is_private) # What it picked up from the user
        self.interests = curiosity.Interests(self.folder, lambda: self.learning, is_private) # What it is curious about, and its opinions
        self.reset()
        self.load()

    def reset(self):
        self.facts = [] # {"text", "said", "kind", "when", "times", "before", "by"}
        self.fixes = [] # {"asked", "right", "when"}: where the user corrected Digit
        self.counts = {} # "game:chess": how often
        self.hours = [0] * 24 # When the user talks to Digit
        self.liking = {} # Trick or move: [liked, not liked]
        self.taste = Taste()

    def load(self):
        path = self.folder / "core.json"
        if not path.exists(): return
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.facts = [f for f in saved["facts"] if f.get("text")]
            self.fixes, self.counts, self.hours, self.liking = saved["fixes"], saved["counts"], saved["hours"], saved["liking"]
            self.taste.reactions, self.taste.accuracy = saved["reactions"], saved.get("accuracy")
            self.scores = saved.get("scores", {})
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"{NAME} Load Error: {e}")
            os.replace(path, path.with_suffix(".broken")) # Kept, in case someone can repair it
            self.reset()
            return
        try:
            with np.load(self.folder / "taste.npz") as saved:
                self.taste.weights = [(saved[f"a{i}"], saved[f"b{i}"], saved[f"c{i}"]) for i in range(len(saved.files) // 3)]
        except (OSError, ValueError, KeyError): pass # Trained again at the next reaction

    def save(self):
        with self.lock:
            data = {"facts": self.facts, "fixes": self.fixes, "counts": self.counts, "hours": self.hours, "liking": self.liking,
                    "reactions": self.taste.reactions, "accuracy": self.taste.accuracy, "scores": self.scores}
            try:
                self.folder.mkdir(exist_ok=True)
                new = self.folder / "core.json.new"
                new.write_text(json.dumps(data, indent=1), encoding="utf-8")
                os.replace(new, self.folder / "core.json")
                if self.taste.weights:
                    np.savez(self.folder / "new.npz", **{f"{name}{i}": part for i, parts in enumerate(self.taste.weights) for name, part in zip("abc", parts)})
                    os.replace(self.folder / "new.npz", self.folder / "taste.npz")
                else: (self.folder / "taste.npz").unlink(missing_ok=True)
            except OSError as e:
                print(f"{NAME} Save Error: {e}")

    def meaning(self, texts):
        """The vectors for the texts. Slow the first time, so not for the window's own thread."""
        with self.lock:
            new = [text for text in dict.fromkeys(texts) if text not in self.meanings]
        for start in range(0, len(new), 4): # In small parts, so that a reply doesn't have to wait for all of them
            for text, vector in zip(new[start:start + 4], self.embed_texts(new[start:start + 4])):
                with self.lock: self.meanings[text] = np.asarray(vector, np.float32)
        with self.lock: return np.array([self.meanings[text] for text in texts])

    def _distances(self, text, others):
        if not others: return []
        return ((self.meaning(others) - np.asarray(self.embed_texts([text])[0], np.float32)) ** 2).sum(axis=1).tolist()

    # --- Facts about the user ---

    def learn_fact(self, text, said="", when=None, by="chat", ask=None):
        """Adds a fact, or updates the ones it repeats or replaces. ask(old, new) decides unclear cases.
        Returns "new", "same", "changed" or ""."""
        text = " ".join(text.split())[:200]
        if not text or is_private(text) or is_private(said): return ""
        when = when or time.time()
        kind = "wish" if by == "wish" else sort_of(text)
        with self.lock: others = [f for f in self.facts if (f["kind"] == "wish") == (kind == "wish")]
        near = sorted(zip(self._distances(text, [f["text"] for f in others]), range(len(others))))
        before, result = [], "new"
        for distance, i in near[:6]:
            old = others[i]
            verdict = compare(old["text"], text, distance)
            if verdict == "maybe": verdict = "replaces" if ask and ask(old["text"], text) else ""
            if verdict == "same":
                with self.lock: old["times"], old["when"] = old["times"] + 1, max(when, old["when"])
                self.save()
                return "same"
            if verdict == "replaces":
                if old["when"] > when: return "" # The review reads older messages too
                before.append(old)
        with self.lock:
            if before: result = "changed"
            self.facts = [f for f in self.facts if not any(f is old for old in before)]
            self.facts.append({"text": text, "said": said, "kind": kind, "when": when, "times": 1, "by": by, "before": before[0]["text"] if before else ""})
            if len(self.facts) > MOST_FACTS: # The oldest one that was only said once goes first
                self.facts.remove(min(self.facts[:-1], key=lambda f: (f["by"] != "chat", f["times"], f["when"])))
        self.save()
        return result

    def fitting_facts(self, message, most=3):
        """The facts that fit a message, best first. What Digit has to be like is in wishes()."""
        with self.lock: facts = [f for f in self.facts if f["kind"] != "wish" and not is_over(f)]
        near = []
        for distance, i in zip(self._distances(message, [f["text"] for f in facts]), range(len(facts))):
            if fits_topic(message, facts[i]): distance -= 0.4
            if distance < CLOSE: near.append((distance, i))
        return [facts[i] for _, i in sorted(near)[:most]]

    def wishes(self):
        with self.lock: return [f for f in self.facts if f["kind"] == "wish"][-4:]

    def change_fact(self, fact, text):
        """The user corrected it in Settings. What they said before no longer counts."""
        with self.lock:
            fact.update(text=" ".join(text.split())[:200], said="", by="you", when=time.time())
            if fact["kind"] != "wish": fact["kind"] = sort_of(fact["text"])
        self.save()

    def forget(self, facts=(), fixes=()):
        with self.lock:
            self.facts = [f for f in self.facts if not any(f is gone for gone in facts)]
            self.fixes = [f for f in self.fixes if not any(f is gone for gone in fixes)]
            for gone in facts: self.meanings.pop(gone["text"], None)
        self.save()

    def about(self, topic):
        """(facts, corrections) that mention the topic."""
        words = content_words(topic)
        if not words: return [], []
        def mentions(text):
            known = content_words(text)
            return all(any(_same_word(word, other) for other in known) for word in words)
        with self.lock:
            return [f for f in self.facts if mentions(f"{f['text']} {f['said']}")], [f for f in self.fixes if mentions(f"{f['asked']} {f['right']}")]

    def forget_everything(self):
        with self.lock:
            self.reset()
            self.meanings, self.scores, self.last_shown = {}, {}, None
            self.diary.clear()
            self.library.clear()
            self.phrases.clear()
            self.interests.clear()
            shutil.rmtree(self.folder, ignore_errors=True)

    # --- Mistakes ---

    def learn_fix(self, asked, right):
        """asked is what Digit got wrong, right is what the user said about it."""
        if not self.learning or is_private(right) or is_private(asked): return False
        with self.lock:
            self.fixes = [f for f in self.fixes if f["asked"].lower() != asked.lower()][-199:]
            self.fixes.append({"asked": asked, "right": right, "when": time.time()})
        self.save()
        return True

    def fitting_fix(self, message):
        with self.lock: fixes = list(self.fixes)
        near = sorted(zip(self._distances(message, [f["asked"] for f in fixes]), range(len(fixes))))
        return fixes[near[0][1]] if near and near[0][0] < 0.55 else None

    # --- What the user enjoys ---

    REACTION_SECONDS = 180

    HINT = 0.3 # How much answering or ignoring a remark counts, compared to saying "haha"

    def showed(self, kind, text):
        """Digit just said or did this, so the next thing the user says may be about it."""
        before = self.last_shown
        if before and before[0] == "remark" and time.time() - before[2] > self.REACTION_SECONDS: self.reacted(False, self.HINT, limit=None) # Ignored
        self.last_shown = (kind, text, time.time()) if kind and text else None

    def reacted(self, liked, strength=1, limit=REACTION_SECONDS):
        """The user liked what Digit just showed, or didn't. Returns what that was, or None."""
        shown, self.last_shown = self.last_shown, None
        if not self.learning or not shown or limit and time.time() - shown[2] > limit: return None
        kind, text, _ = shown
        with self.lock:
            if kind == "move": self.liking.setdefault(text, [0, 0])[0 if liked else 1] += 1
            else:
                self.taste.reactions = self.taste.reactions[-Taste.MOST + 1:] + [[kind, text, int(liked), time.time(), strength]]
        if kind == "joke" and liked: self.diary.note("joke", f"You liked this joke: \"{text}\"")
        if kind == "move": self.save()
        else: threading.Thread(target=self.train, daemon=True).start()
        return kind

    def asked_for(self, move):
        """Asking for a trick shows that the user enjoys it."""
        if not self.learning: return
        with self.lock: self.liking.setdefault(move, [0, 0])[0] += 1
        self.save()

    def train(self):
        """Teaches the networks all reactions, and works out how much the user would enjoy each ready-made line."""
        try:
            with self.lock: reactions = list(self.taste.reactions)
            texts = [r[1] for r in reactions]
            learner = Taste()
            learner.reactions = reactions
            learner.train(self.meaning(texts) if texts else [])
            scores = {}
            if learner.weights and self.lines: scores = dict(zip(self.lines, learner.judge(self.meaning(self.lines)).T.tolist()))
            with self.lock:
                if len(self.taste.reactions) < len(reactions): return # Forgotten meanwhile
                self.taste.weights, self.taste.accuracy, self.scores = learner.weights, learner.accuracy, scores
            self.save()
        except Exception as e: # Digit can do without it
            print(f"{NAME} Training Error: {e}")

    def choose_line(self, lines, rng):
        """Picks one of [(emotion, line), ...], more often one that the user will enjoy."""
        known = [self.scores.get(line[1]) for line in lines]
        if not all(known): return rng.choice(lines)
        network = rng.randrange(len(known[0])) # A random one: where they disagree, Digit tries things out
        return rng.choices(lines, [0.02 + score[network] ** 3 for score in known])[0]

    def would_enjoy(self, kind, text):
        """How much the user would enjoy it, from 0 to 1, or None if there are too few reactions to that kind."""
        with self.lock:
            liked = [r[2] for r in self.taste.reactions if r[0] == kind]
            if len(liked) < 16 or min(sum(liked), len(liked) - sum(liked)) < 5 or not self.taste.weights: return None
        return float(self.taste.judge(self.embed_texts([text])).mean())

    def fondness(self, move):
        """How much more often than usual Digit should do it: 1 if it doesn't know, from 0.2 to 2."""
        liked, not_liked = self.liking.get(move, (0, 0))
        return max(0.2, min(2.0, 2 * (liked + 3) / (liked + not_liked + 6)))

    # --- Habits ---

    def count(self, what):
        if not self.learning: return 0
        with self.lock: self.counts[what] = self.counts.get(what, 0) + 1
        return self.counts[what]

    def heard(self):
        """The user said something."""
        if self.learning: self.hours[time.localtime().tm_hour] += 1

    def habits(self):
        """What the numbers show, as sentences to the user."""
        with self.lock: counts, hours, liking = dict(self.counts), list(self.hours), dict(self.liking)
        found = []
        parts = {"in the morning": range(5, 12), "in the afternoon": range(12, 18), "in the evening": range(18, 23), "at night": (23, 0, 1, 2, 3, 4)}
        times = {name: sum(hours[h] for h in part) for name, part in parts.items()}
        best = max(times, key=times.get)
        if sum(hours) >= 30 and times[best] > 0.45 * sum(hours): found.append(f"You mostly talk to me {best}.")
        for prefix, words in (("game:", "Your favorite game with me is {}."), ("app:", "The app you ask for most is {}.")):
            of_kind = {name.removeprefix(prefix): n for name, n in counts.items() if name.startswith(prefix)}
            if of_kind and max(of_kind.values()) >= 4: found.append(words.format(max(of_kind, key=of_kind.get)))
        fans = [name for name, (liked, not_liked) in liking.items() if liked >= 3 and liked > 2 * not_liked]
        if fans: found.append(f"You like it when I do this: {', '.join(fans[:4])}.")
        return found


TOPICS = [ # (words in the message, words in a fact that fits it)
    (r"eat|food|hungry|snack|dinner|lunch|breakfast|cook\w*|recipe|restaurant|bake|meal", r"eats?|food|allergic|vegan|vegetarian|pizza|mushrooms?|cook\w*|bak\w+|spicy|cheese|meat|fruit|coffee|tea|chocolate|sushi|pasta|ramen|tacos?|burgers?|dessert|cake"),
    (r"music|song|songs|band|album|playlist|listen", r"music|songs?|bands?|albums?|guitar|piano|drums?|singer|rock|jazz|metal|synthwave|pop|rap|sings?|concerts?"),
    (r"game|games|gaming|play", r"games?|gaming|plays?|chess|console|xbox|playstation|nintendo|steam"),
    (r"movie|movies|film|watch|show|series", r"movies?|films?|shows?|series|anime|horror|comed\w+|cinema"),
    (r"work|job|boss|office", r"works?|job|boss|office|company"),
    (r"family", FAMILY),
    (r"weekend|plans?|tomorrow", r"weekend|\w+day|tomorrow|next|wants?|trip"),
]


def fits_topic(message, fact):
    return any(re.search(rf"\b(?:{asked})\b", message, re.IGNORECASE) and re.search(rf"\b(?:{words})\b", fact["text"], re.IGNORECASE) for asked, words in TOPICS)


def to_user(fact):
    """"The user's sister Mia lives here" as Digit says it to the user: "Your sister Mia lives here"."""
    text = re.sub(r"\bthe user's\b", "your", fact, flags=re.IGNORECASE)
    verbs = {"has": "have", "is": "are", "was": "were", "does": "do", "doesn't": "don't", "isn't": "aren't", "wasn't": "weren't", "goes": "go"}
    keeps = {"always", "used", "was", "this", "just"}
    def you(match):
        words = re.split(r"(\s+)", match[2])
        i = 0
        while i < len(words) and re.fullmatch(r"\s+|really|just|always|never|also|usually|often|still|sometimes", words[i]): i += 1
        if i < len(words):
            verb = words[i]
            if verb.lower() in verbs: words[i] = verbs[verb.lower()]
            elif verb.lower() not in keeps and re.fullmatch(r"\w+[^s\W]s", verb):
                words[i] = verb[:-3] + "y" if verb.endswith("ies") and len(verb) > 4 else verb[:-2] if re.search(r"(?:ch|sh|ss|x|zz)es$", verb) else verb[:-1]
        return "you" + match[1] + "".join(words)
    text = re.sub(r"\bthe user\b(\s+)((?:\S+\s*){1,3})", you, text, flags=re.IGNORECASE)
    text = re.sub(r"\band ((?:never|always|usually|often|also|sometimes) )(\w+[^s\W])s\b", r"and \1\2", text) if text.lower().startswith("you ") else text
    text = re.sub(r"\band (is|has|was)\b", lambda m: f"and {verbs[m[1]]}", text) if text.lower().startswith("you ") else text
    text = re.sub(r"\btheir\b", "your", text) if re.match(r"you\b", text, re.IGNORECASE) else text
    return text[:1].upper() + text[1:]
