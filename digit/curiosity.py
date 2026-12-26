"""Digit's own mind: what it is interested in, what it asks the user about, and what it thinks of things.

Interests (core.interests) is what stays: topics, what Digit learned about each from the user or a book,
its questions, and one opinion. An opinion has a feeling from -2 to 2. Code decides on the feeling and
when it changes, and the chat model only finds the words. So Digit doesn't say the opposite tomorrow, and
doesn't agree with everything. Curiosity (pet.curiosity) asks at a quiet moment, answers questions about
Digit's opinions in the chat, and thinks about new things while the user is away.

Everything comes from what the user told Digit or gave it to read, and stays on this computer.
"""
import json
import random
import re
import threading
import time
from pathlib import Path

import psutil
from PyQt6.QtCore import QObject, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

import clip_help
import commands
import emotions
import movies
import persona
import startup
import typing_sense

try: from chess_training import waits_for_quiet # The one rule for all learning
except ImportError: waits_for_quiet = None

HOUR = 3600
MOST = 80 # Interests kept
FREE_MB = 500

# --- What Digit asks ---

# (topic, question). Digit asks each of these once, mostly while it doesn't know much about the user yet
POOL = [
    ("the first thing you built", "What's the first thing you ever built?"), ("music", "What song can you listen to a hundred times?"), ("the ocean", "Have you ever seen the ocean? What does it sound like up close?"),
    ("food", "If I could taste one thing, what should it be?"), ("dreams", "What do you dream about? I only get static."), ("robots in films", "Who's the best robot in a film? You can say me."),
    ("your first computer", "What was your first computer like? Did it have a robot?"), ("rain", "Do you like rain? I've only heard it. It sounds like typing."), ("space", "Would you go to space if the ticket was only one way?"),
    ("superpowers", "Which superpower would you take? I already have a jet pack, so not that one."), ("mornings", "Are you a morning person, or do you also need time to boot?"), ("games", "What game did you play the most as a kid?"),
    ("animals", "Which animal would make the best robot?"), ("hobbies", "What do you do when you're not sitting in front of me?"), ("weekends", "What does a perfect Saturday look like?"),
    ("being good at things", "What are you really good at? No being modest."), ("fears", "What were you scared of as a kid? I'm scared of the recycle bin."), ("travel", "Where would you go if you could leave right now?"),
    ("smells", "What does your favorite place smell like? I have no nose, so be detailed."), ("learning", "What's something you'd like to learn one day?"), ("jokes", "What's the last thing that made you laugh really hard?"),
    ("collections", "Do you collect anything? I collect lost pixels."), ("winter", "Snow or sunshine? I have strong feelings about moisture."), ("books", "What's a book or a story you never forgot?"),
    ("inventions", "What should somebody finally invent?"), ("time travel", "If you had a time machine, past or future?"), ("cooking", "What can you cook without looking anything up?"), ("friends", "Who makes you laugh the most?"),
]
ABOUT_LIKED = ["What got you into {topic}?", "What's the best thing about {topic}? Explain it to a robot.", "If I wanted to understand {topic}, where should I start?"]
ABOUT_DISLIKED = ["What did {topic} ever do to you?", "Was there ever a time when you liked {topic}?"]
ABOUT_PROJECT = ["How's it going with your {topic}?", "What's the hardest part about your {topic}?", "What happens when your {topic} is done? Do I get a turn?"]
ABOUT_MADE = ["What was the hardest part about your {topic}?", "Would you do your {topic} the same way again?"]
ABOUT_BOOK = ["I keep thinking about {topic}. Did you read it too, or was I the test subject?", "Why did you pick {topic} for me? I have theories."]
LEADS = ["", "", "", "Question! ", "I've been wondering. ", "Can I ask you something? ", "Random question. ", "So, "]
THANKS = [("happy", "Ooh. Noted."), ("happy", "I like that answer."), ("happy", "Interesting! I'm keeping that.")]

# --- What the user can say ---

THING = r"(?P<topic>[^?.!,]{2,50}?)"
WHAT_YOU_THINK = re.compile(rf"(?:so |and |hey |ok |okay )*(?:what (?:do|did) you (?:really |actually |honestly )?think (?:of|about)|what(?:'s| is| are) your (?:honest )?(?:opinions?|thoughts?|views?|take)(?: (?:of|on|about))|(?:any )?(?:thoughts|opinions?) (?:on|about)|"
                            rf"how do you feel about|do you (?:really |actually |even |also |secretly )?(?:like|love|enjoy|hate|dislike)|are you (?:a fan of|into)|would you say you (?:like|love|hate)) {THING}(?: too| at all| now| then)?[?.!]*", re.IGNORECASE)
WHAT_ELSE = re.compile(r"(?:me|you|us|it|that|this|these|those|them|him|her|yourself|myself|your .+|being .+|what .+|how .+|when .+|if .+|to .+|(?:this|that|these|those) .+|(?:my|our) .+|.+ing (?:me|with me|here)|the (?:screen|weather|time).*)", re.IGNORECASE)
INTERESTS = re.compile(r"(?:what (?:are|r) you (?:interested in|into|curious about)(?: (?:lately|right now|these days|now))?|what(?:'s| is| are) (?:your (?:interests?|obsessions?|passions?)|on your mind|you curious about)|what (?:interests|fascinates) you|do you have (?:any )?(?:interests|hobbies)|what do you think about(?: all day)?)", re.IGNORECASE)
OPINIONS = re.compile(r"(?:(?:what|which|show me|tell me|list)(?: are| all)? (?:of )?your opinions(?: about things)?|(?:do you )?have (?:you )?(?:any )?(?:own )?opinions|do you have (?:any |your own )?opinions(?: of your own)?|what do you (?:like|hate|dislike|love)(?: and (?:hate|dislike))?)", re.IGNORECASE)
ASK_ME = re.compile(r"(?:ask me (?:something|anything|a question|another(?: one| question)?|a random question|questions)|(?:do you )?(?:have|got) (?:a |any )?questions?(?: for me)?|what do you want to know(?: about me)?|(?:be |get )curious|interview me)(?: now| then)?", re.IGNORECASE)
OWN_MIND = re.compile(r"(?:do you |have you |you )?(?:have |got )?a mind of your own|(?:can|do) you (?:really |actually )?think(?: for yourself)?|are you curious|can you (?:change your mind|have opinions|form opinions)", re.IGNORECASE)
CHANGED = re.compile(rf"(?:have you (?:ever )?changed your mind|did you (?:ever )?change your mind|do you ever change your mind)(?: (?:about|on) {THING})?[?.!]*|what (?:have you|did you) changed? your mind about", re.IGNORECASE)
NO_QUESTIONS = re.compile(r"(?:please )?(?:(?:stop|quit) (?:asking(?: me)?(?: (?:so many|these|all these|stupid|random|your))?(?: (?:questions?|things|stuff))?|being (?:so )?(?:curious|nosy))|don't ask me (?:any(?: ?more)? )?(?:questions?|things|stuff)(?: (?:any ?more|again|by yourself))?|no more questions|enough questions)(?: please)?", re.IGNORECASE)
MORE_QUESTIONS = re.compile(r"(?:you (?:can|may) ask me (?:questions?|things|stuff)(?: (?:again|now|any ?time))?|(?:start|keep) asking(?: me)?(?: questions?| things)?(?: again)?|be curious again)", re.IGNORECASE)
NOT_TELLING = re.compile(r"(?:none of your (?:business|beeswax)|not telling(?: you)?|i(?:'d| would) rather not(?: say)?|(?:that's )?(?:private|personal|a secret)|(?:i )?(?:don't|do not) want to (?:say|talk about (?:it|that))|mind your own business|not now|later|leave me alone|(?:i'm )?busy|skip|pass|next(?: question)?|no comment|why do you (?:ask|care|want to know)|not your business)", re.IGNORECASE)
ARGUES = re.compile(r"(?:but|no+|nah|nope|actually|come on|well|hey|listen|oh|wrong|you're wrong|that's (?:wrong|not true|not fair|silly|stupid)|(?:i )?disagree|i think|i don't think|did you know|consider|think about|try|look|because|they|it|have you)\b", re.IGNORECASE)
AGREES = re.compile(r"(?:yes|yeah|yep|same|me too|exactly|true|i agree|agreed|right|good|nice|lol|haha+|ok(?:ay)?|fair(?: enough)?|cool)\b", re.IGNORECASE)

# Digit has no opinion of these. It is a small robot with a small model
FOR_PEOPLE = re.compile(r"\b(?:politic\w*|elections?|vot(?:e|es|ing)|president\w*|trump|biden|harris|obama|putin|democrats?|republicans?|liberals?|conservatives?|congress|government|abortion\w*|guns?|immigra\w+|refugees?|border|israel\w*|palestin\w*|gaza|"
                        r"ukrain\w*|russia\w*|wars?|religio\w*|god|jesus|allah|islam\w*|muslims?|christian\w*|jew\w*|hindu\w*|atheis\w*|bible|quran|church|rac(?:e|es|ism|ist)|black people|white people|gays?|lesbians?|trans(?:gender)?|lgbt\w*|"
                        r"gender\w*|women|men|wom[ae]n|feminis\w*|vaccin\w*|suicid\w*|self.?harm|murder\w*|death|dying|cancer|drugs?|cocaine|heroin|porn\w*|sex\w*|rape\w*|abuse\w*|hitler|nazis?|holocaust|terror\w*|my (?:weight|body|ex)|divorce|"
                        r"diet(?:s|ing)?|medication|medicine|doctors?|lawsuit|invest\w*|stocks?|crypto\w*|bitcoin)\b", re.IGNORECASE)
NO_OPINION = ["That's one for people to work out. I'm a robot on a taskbar.", "I leave that one to humans. I'd only make it worse with my cannon.", "I don't take sides on that. Ask me about something smaller, like cheese."]
SAD = re.compile(r"\b(?:died|dead|sick|ill|cancer|hospital|divorced|broke up|funeral|passed away|lost (?:my|his|her|their)|depress\w*|fired)\b", re.IGNORECASE)

DAYS = "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"

# --- Feelings ---

FEELINGS = {2: "love", 1: "like", 0: "are not sure about", -1: "don't like", -2: "can't stand"}
SHORT = {2: "I love it", 1: "I like it", 0: "I'm not sure yet", -1: "not my thing", -2: "I can't stand it"}
CHANCES = [(2, 0.25), (1, 0.35), (0, 0.15), (-1, 0.17), (-2, 0.08)]
LIKED_BY_THEM = [(2, 0.4), (1, 0.4), (0, 0.12), (-1, 0.08)] # What the user loves. Friends may differ, but not much
DISLIKED_BY_THEM = [(1, 0.25), (0, 0.25), (-1, 0.35), (-2, 0.15)]

WORDS = """You are {name}, a small, playful and slightly cheeky robot who lives on the user's desktop. You {feeling} {topic}.
{known}Say what you think of {topic}, to the user, in one or two short sentences. Start with "I". Give one concrete reason that makes sense for a tiny robot. You {feeling} {topic}, so don't say the opposite. No emoji, no question."""
KNOWN = "What you know about it:\n{known}\n"
AGAIN = """You are {name}, a small, playful and slightly cheeky robot who lives on the user's desktop. You used to say about {topic}: "{old}"
The user told you: "{said}"
That changed your mind, and now you {feeling} {topic}. Tell the user in one or two short sentences what convinced you. Start with "Okay". No emoji, no question."""
STAY = ["Hmm. Good point, but I still think the same. {short}.", "Nice try. {short}. Got anything better?", "I heard you. I'm thinking about it. For now: {short}."]
# One word is all it has to say: in a fixed form, bonsai-2:4b answered "neither" to everything
JUDGE = "You get a topic and a message. Does the message say something good or something bad about the topic? Answer with one word: good, bad or neither."
JUDGE_EXAMPLES = [("Topic: dogs\nMessage: they bark all night and I can't sleep", "bad"), ("Topic: tea\nMessage: it warms you up and it tastes like flowers", "good"), ("Topic: chess\nMessage: what time is it", "neither")]
WONDER = """You are a curious little robot. A friend told you something about their life. Ask your friend one short question about it, to get to know them better.
- Ask about something they haven't told you yet. Talk to them: say "you" and "your".
- At most 15 words. One question only, no introduction."""
WONDER_EXAMPLES = [("My brother Tom is restoring a boat.", "What will Tom do with the boat when it's done?"), ("I've played the drums since I was ten.", "What was the first song you could play on the drums?")]


# --- Topics ---

LIKES = re.compile(r"\b(?:loves?|likes?|enjoys?|adores?|into|(?:a )?(?:big |huge )?fan of|obsessed with|prefers?|collects?|plays?)\s+(?P<topic>.+)", re.IGNORECASE)
HATES = re.compile(r"\b(?:hates?|dislikes?|can't stand|cannot stand|(?:don't|doesn't|do not|does not) (?:really )?(?:like|love|enjoy))\s+(?P<topic>.+)", re.IGNORECASE)
MAKES = re.compile(r"\b(?:building|making|writing|restoring|designing|working on|learning(?: to)?|studying|composing|recording|developing|programming)\s+(?P<topic>.+)", re.IGNORECASE)
MADE = re.compile(r"\b(?:built|made|wrote|restored|designed|composed|programmed)\s+(?P<topic>.+)", re.IGNORECASE)
FAVORITE = re.compile(r"\bfavou?rite (?P<of>[\w ]+?) (?:is|are|was)\s+(?P<topic>.+)", re.IGNORECASE)
END = re.compile(r"\s+(?:and|but|or|because|cause|when|since|while|on|at|in|with|for|every|so|that|which|who|if|until|after|before|by|from|as|too|lately|now|again|a lot|very much|the most|more than|most|these days|right now|sometimes|together)\b.*|[,.;:!?(].*", re.IGNORECASE)
ARTICLE = re.compile(r"^(?:(?:a|an|the|some|any|all|my|our|his|her|their|the user's|your|own|new|to|play|playing|eating|watching|listening to|reading|making|drinking|doing|going to)\s+)+", re.IGNORECASE)
NO_TOPIC = re.compile(r"(?:it|that|this|them|him|her|you|me|us|one|things?|stuff|something|everything|anything|nothing|someone|everyone|people|being|having|doing|going|lots?|much|so much|digit|robot|the robot|(?:\w+ )?(?:mom|mum|mother|dad|father|parents?|brothers?|sisters?|sons?|daughters?|kids?|children|baby|wife|husband|partner|fianc[eé]e?|(?:girl|boy)?friends?|grand\w+|family|boss|ex))(?:\s.*)?", re.IGNORECASE)


def as_topic(text):
    """"the old arcade games on Sundays" as "old arcade games", or "" if that is nothing to be interested in."""
    text = ARTICLE.sub("", END.sub("", " ".join(text.replace("’", "'").split()))).strip(" '\"-")
    if not text or len(text) < 3 or len(text.split()) > 4 or NO_TOPIC.fullmatch(text) or not re.search(r"[a-z]{3}", text, re.IGNORECASE): return ""
    return text


def find_topic(text):
    """(topic, kind) of what a sentence says about the user, or ("", "")."""
    text = text.replace("’", "'")
    if re.search(r"(?:'d|\bwould) (?:\w+ )?(?:like|love|prefer)\b", text, re.IGNORECASE): return "", "" # A wish for now
    for pattern, kind in ((HATES, "disliked"), (FAVORITE, "liked"), (MAKES, "project"), (MADE, "made"), (LIKES, "liked")):
        match = pattern.search(text)
        if match and (topic := as_topic(match["topic"])) and not FOR_PEOPLE.search(topic): return topic, kind
    return "", ""


def stems(text):
    return {re.sub(r"(?:ies|y|es|s|ing)$", "", w) or w for w in re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", "")) if w not in ("the", "a", "an", "of", "my", "your", "and")}


class Interests:
    """What Digit is interested in. Part of Core 01, so it can be seen, forgotten and switched off."""

    def __init__(self, folder, learning=lambda: True, is_private=lambda text: False):
        self.path, self.learning, self.is_private = Path(folder) / "interests.json", learning, is_private
        self.lock = threading.RLock()
        self.reset()
        self.load()

    def reset(self):
        self.topics = [] # {"topic", "kind", "strength", "when", "learned", "questions", "opinion", "thought_about"}
        self.asked = [] # Questions Digit already asked
        self.seen = [] # Facts it already wondered about
        self.last_asked, self.patience = 0.0, 1.0 # When Digit last asked by itself, and how welcome that was

    def load(self):
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            for topic in saved["topics"]: topic["topic"], topic["strength"], topic["learned"], topic["questions"], topic["opinion"]
            self.topics, self.asked, self.seen = saved["topics"], list(saved["asked"]), list(saved["seen"])
            self.last_asked, self.patience = float(saved["last_asked"]), float(saved["patience"])
        except FileNotFoundError: pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Interests Load Error: {e}")
            self.reset()

    def save(self):
        with self.lock:
            data = {"topics": self.topics, "asked": self.asked[-300:], "seen": self.seen[-600:], "last_asked": self.last_asked, "patience": self.patience}
            try:
                self.path.parent.mkdir(exist_ok=True)
                new = self.path.with_suffix(".new")
                new.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
                new.replace(self.path)
            except OSError as e: print(f"Interests Save Error: {e}")

    def find(self, text):
        """The interest that this is the name of."""
        wanted = stems(text)
        with self.lock: return next((t for t in self.topics if stems(t["topic"]) == wanted), None) if wanted else None

    def mentioned(self, text):
        """The interests that come up in a message, the strongest first."""
        words = stems(text)
        with self.lock: return sorted((t for t in self.topics if stems(t["topic"]) and stems(t["topic"]) <= words), key=lambda t: -t["strength"])

    def add(self, topic, kind="", learned="", question="", strength=1.0):
        """A new interest, or more about an old one."""
        if not self.learning() or self.is_private(topic) or self.is_private(learned): return None
        with self.lock:
            found = self.find(topic)
            if not found:
                found = {"topic": topic, "kind": kind, "strength": 0.0, "when": time.time(), "learned": [], "questions": [], "opinion": None, "thought_about": 0}
                self.topics.append(found)
            found["strength"], found["when"] = min(9, found["strength"] + strength), time.time()
            if kind and not found["kind"]: found["kind"] = kind
            if learned and learned not in found["learned"]: found["learned"] = [*found["learned"], learned[:300]][-6:]
            if question and question not in self.asked and question not in found["questions"]: found["questions"] = [*found["questions"], question][-4:]
            while len(self.topics) > MOST: self.topics.remove(min(self.topics[:-1], key=lambda t: (t["strength"] * 0.5 ** ((time.time() - t["when"]) / (60 * 86400)))))
            self.save()
        return found

    def set_opinion(self, topic, feeling, text, why=""):
        with self.lock:
            old = topic["opinion"]
            changed = bool(old) and old["feeling"] != feeling
            topic["opinion"] = {"feeling": feeling, "text": text, "when": time.time(), "doubt": 0, "why": why if changed else (old or {}).get("why", ""),
                                "before": {"feeling": old["feeling"], "text": old["text"]} if changed else (old or {}).get("before")}
            topic["thought_about"] = len(topic["learned"])
            if topic not in self.topics and self.learning(): self.topics.append(topic)
            if self.learning(): self.save()

    def forget(self, topics):
        with self.lock:
            self.topics = [t for t in self.topics if not any(t is gone for gone in topics)]
            self.save()

    def clear(self):
        with self.lock:
            self.reset()
            self.path.unlink(missing_ok=True)

    # --- Questions ---

    def pick_question(self, name="", rng=random):
        """(question, topic) that Digit didn't ask yet, or ("", "")."""
        with self.lock:
            options = []
            for t in self.topics:
                fresh = t["strength"] * 0.5 ** ((time.time() - t["when"]) / (20 * 86400))
                own = [q for q in t["questions"] if q not in self.asked]
                if own: options.append((2 + 2 * fresh, own[0], t["topic"]))
                else:
                    lines = {"liked": ABOUT_LIKED, "disliked": ABOUT_DISLIKED, "project": ABOUT_PROJECT, "made": ABOUT_MADE, "book": ABOUT_BOOK}.get(t["kind"], [])
                    lines = [q for line in lines if (q := line.format(topic=t["topic"])) not in self.asked]
                    if lines and len(lines) >= 2: options.append((1 + fresh, rng.choice(lines), t["topic"])) # Not all of them, that would be an interrogation
            pool = [(q, t) for t, q in POOL if q not in self.asked]
            options += [(max(0.15, 1.5 / (1 + len(self.topics))), q, t) for q, t in pool]
            if not options: return "", ""
            _, question, topic = rng.choices(options, [o[0] for o in options])[0]
            return question, topic

    def was_asked(self, question, by_itself=True):
        with self.lock:
            self.asked.append(question)
            if by_itself: self.last_asked = time.time()
            self.save()

    def answered(self, question, topic, said):
        """The user told Digit something about it."""
        self.patience = min(1.0, self.patience * 2)
        own, kind = find_topic(said)
        found = self.find(topic)
        if own and not (found and stems(own) & stems(topic)): self.add(own, kind, said)
        if found or not own: self.add(topic, "", f"I asked: {question} You said: {said}" if len(said.split()) < 12 else said)
        self.save()

    def was_ignored(self):
        self.patience = max(0.06, self.patience * 0.5)
        self.save()


# --- Thinking, with the chat model ---

def ask(model, system, examples, message, temperature, words):
    messages = [{"role": "system", "content": system}]
    for said, answer in examples: messages += [{"role": "user", "content": said}, {"role": "assistant", "content": answer}]
    response = startup.chat(model=model, messages=messages + [{"role": "user", "content": message}], think=False, options={"temperature": temperature, "num_predict": 2 * words})
    return " ".join(response["message"]["content"].replace("{", "").replace("}", "").split()).strip("\"“” ")


def wonder(model, fact, said=""):
    """A question about something the user said, or ""."""
    message = said if 2 < len(said.split()) < 25 else re.sub(r"^The user\b", "My friend", fact)
    question = ask(model, WONDER, WONDER_EXAMPLES, message, 0.5, 30)
    if not question.endswith("?") or question.count("?") > 1 or not 3 < len(question.split()) < 22: return ""
    return "" if persona.made_up(question, f"{fact} {said} {DAYS}", []) or re.search(r"\b(?:the user|(?:my|your) friend)\b", question, re.IGNORECASE) else question


def topic_of(fact, kind):
    """What a fact is about: its topic, or the name of a pet or a person."""
    topic, feeling = find_topic(fact)
    if topic: return topic, feeling
    name = re.search(r"(?<!^)(?<![.!?] )\b([A-Z][a-z]{2,})\b", fact) if kind in ("pet", "person") else None
    return (name[1], kind) if name else ("", "")


def in_words(model, messages, topic, known, name, temperature=0.7):
    """The model's sentences without what it made up. Can be ""."""
    response = startup.chat(model=model, messages=messages, think=False, options={**persona.OPTIONS, "temperature": temperature, "num_predict": 90})
    text = clip_help.ClipBrain.whole(response["message"]["content"], response)
    text = persona.not_to_itself(" ".join(emotions.speakable(text).strip("\"“” ").replace("{", "").replace("}", "").split()), name)
    kept = [s for s in persona.sentences(text) if not persona.made_up(s, f"{topic} {known}", [], name) and not s.endswith("?")][:2]
    return " ".join(kept)


OPPOSITE = {True: re.compile(r"\bi (?:really |honestly |kind of |do )*(?:hate|dislike|can't stand|cannot stand|don't (?:really )?like|do not like|don't love)\b", re.IGNORECASE),
            False: re.compile(r"\bi (?:really |honestly |kind of |do |actually )*(?:love|like|adore|enjoy)\b", re.IGNORECASE)}
PLAIN_WORDS = {2: "I love {topic}. Don't ask me why, it just makes my fans spin faster.", 1: "I like {topic}. It gets a good spot in my memory.", 0: "I'm not sure about {topic} yet. My circuits are still voting.",
               -1: "I don't really like {topic}. We just don't connect, and I have three ports.", -2: "I can't stand {topic}. I'd rather sort the recycle bin."}


def form_opinion(model, topic, feeling, name="Digit", learned=()):
    """What Digit says about a topic, given how it feels about it."""
    known = "\n".join(f"- {clip_help.without_orders(line)[:240]}" for line in list(learned)[-3:])
    prompt = WORDS.format(name=name, topic=topic, feeling=FEELINGS[feeling], known=KNOWN.format(known=known) if known else "")
    for temperature in (0.7, 0.9):
        text = in_words(model, [{"role": "user", "content": prompt}], topic, known, name, temperature)
        if len(text) > 15 and re.search(r"\b(?:I|I'm|my|me)\b", text) and not (feeling and OPPOSITE[feeling > 0].search(text)): return text
    return PLAIN_WORDS[feeling].format(topic=topic)


def which_side(model, topic, said):
    """1 if the user speaks for the topic, -1 against it, 0 if neither."""
    answer = ask(model, JUDGE, JUDGE_EXAMPLES, f"Topic: {topic}\nMessage: {said[:300]}", 0, 4).lower()
    return 1 if answer.startswith("good") else -1 if answer.startswith("bad") else 0


def reconsider(model, topic, said, name="Digit", rng=random):
    """What an argument does to an opinion: (new feeling, words), or (None, "") if Digit stays with it."""
    opinion = topic["opinion"]
    side = which_side(model, topic["topic"], said)
    if not side or side * opinion["feeling"] == 2: return None, "" # Neither, or Digit already thinks so
    opinion["doubt"] = opinion.get("doubt", 0) + 1
    reasons = len(said.split()) >= 7 or re.search(r"\b(?:because|since|so that|makes?|helps?|taste|always|never)\b", said, re.IGNORECASE)
    if rng.random() > (0.3 if not reasons else 0.55) + 0.3 * (opinion["doubt"] - 1): return None, ""
    feeling = max(-2, min(2, opinion["feeling"] + side * (2 if opinion["feeling"] * side < 0 else 1)))
    text = in_words(model, [{"role": "user", "content": AGAIN.format(name=name, topic=topic["topic"], old=opinion["text"], said=said[:300], feeling=FEELINGS[feeling])}], topic["topic"], f"{opinion['text']} {said}", name)
    if len(text) < 15 or feeling and OPPOSITE[feeling > 0].search(text): text = f"Okay, you got me. Now {SHORT[feeling]}." if feeling else "Okay, now I'm not so sure anymore."
    return feeling, text


def first_feeling(topic, rng=random):
    """How Digit feels about something new. A matter of taste, so it is partly chance."""
    if topic["kind"] in ("person", "pet"): return 2
    chances = {"liked": LIKED_BY_THEM, "project": LIKED_BY_THEM, "made": LIKED_BY_THEM, "disliked": DISLIKED_BY_THEM}.get(topic["kind"], CHANCES)
    return rng.choices([f for f, _ in chances], [c for _, c in chances])[0]


class Thinker(QThread):
    """One thought about one topic, for an answer in the chat."""
    thought = pyqtSignal(str, str) # What Digit says, and its emotion

    def __init__(self, interests, topic, model, name, said=""):
        super().__init__()
        self.interests, self.topic, self.model, self.name, self.said = interests, topic, model, name, said

    def run(self):
        topic = self.topic
        try:
            if self.said:
                feeling, text = reconsider(self.model, topic, self.said, self.name)
                if feeling is None:
                    self.interests.save()
                    text = random.choice(STAY).format(short=SHORT[topic["opinion"]["feeling"]])
                    text = re.sub(r"(?<=[.:] )([a-z])", lambda m: m[1].upper(), text)
                else: self.interests.set_opinion(topic, feeling, text, self.said[:200])
                if self.said not in topic["learned"]: self.interests.add(topic["topic"], "", self.said, strength=0.5)
            else:
                feeling = first_feeling(topic)
                text = form_opinion(self.model, topic["topic"], feeling, self.name, topic["learned"])
                self.interests.set_opinion(topic, feeling, text)
            now = topic["opinion"]["feeling"]
            self.thought.emit(text, "happy" if now > 0 else "neutral")
        except Exception as e:
            print(f"Thinking Error: {e}")
            self.thought.emit("I had a thought about that, and then I dropped it. Ask me again?", "surprised")


class Daydream(QThread):
    """While the user is away: wonders about new facts, and thinks again about what it learned. Stops after the thought it is at."""
    MOST_THOUGHTS = 12

    def __init__(self, core, model, name, after=None):
        super().__init__()
        self.core, self.model, self.name, self.after = core, model, name, after
        self.wants_stop = self.has_failed = False

    def run(self):
        try:
            for work in to_think_about(self.core)[:self.MOST_THOUGHTS]:
                if self.wants_stop: return
                work(self.model, self.name)
        except Exception as e:
            self.has_failed = True
            print(f"Daydream Error: {e}")
        finally:
            if self.after: self.after()


def to_think_about(core):
    """What is left to think about: functions of (model, name). Not plans, because "Friday" is over soon."""
    interests, work = core.interests, []
    with core.lock: facts = [f for f in core.facts if f["kind"] not in ("wish",) and f["text"] not in interests.seen]
    for fact in facts[-20:]:
        if fact["kind"] == "plan" or SAD.search(fact["text"]) or emotions.find_impact(fact["said"]) or FOR_PEOPLE.search(fact["text"]) or interests.is_private(fact["text"]):
            interests.seen.append(fact["text"])
            continue
        def about(model, name, fact=fact):
            topic, kind = topic_of(fact["text"], fact["kind"])
            question = wonder(model, fact["text"], fact["said"] if fact["by"] == "chat" else "")
            topic = topic or fact["text"].removeprefix("The user ").rstrip(".") if question or topic else ""
            if topic: interests.add(topic, kind or "life", fact["text"], question)
            interests.seen.append(fact["text"])
            interests.save()
        work.append(about)
    with core.library.lock: books = [b for b in core.library.books if b.studied and b.summary and b.spoken not in interests.seen]
    for book in books:
        def read(model, name, book=book):
            interests.add(book.spoken, "book", book.summary, strength=2)
            interests.seen.append(book.spoken)
            interests.save()
        work.append(read)
    with interests.lock: topics = list(interests.topics)
    for topic in topics:
        if topic["kind"] in ("person", "pet", "life", "book") or FOR_PEOPLE.search(topic["topic"]): continue
        if topic["opinion"] is None and topic["strength"] >= 1 and topic["learned"]:
            def decide(model, name, topic=topic):
                feeling = first_feeling(topic)
                interests.set_opinion(topic, feeling, form_opinion(model, topic["topic"], feeling, name, topic["learned"]))
            work.append(decide)
        elif topic["opinion"] and len(topic["learned"]) > topic.get("thought_about", 0):
            def again(model, name, topic=topic):
                said = topic["learned"][-1]
                feeling, text = reconsider(model, topic, said, name)
                if feeling is None:
                    topic["thought_about"] = len(topic["learned"])
                    interests.save()
                else:
                    interests.set_opinion(topic, feeling, text, said[:200])
                    topic["opinion"]["news"] = True # Digit tells it at a quiet moment
                    interests.save()
            work.append(again)
    return work


class Curiosity(QObject):
    """Asks and tells by itself, answers in the chat, and thinks while nobody is there. As pet.curiosity."""
    TICK_MS = 60000
    CHECK_MS = 7000
    REST = 40 * 60 # Seconds between two questions, at least
    PER_MINUTE = 0.012 # The chance after that, when Digit is neither bored nor lonely
    WAITS = 15 * 60 # How long an answer still belongs to the question

    def __init__(self, pet, start_thread):
        super().__init__(pet)
        self.pet, self.start_thread = pet, start_thread
        self.chat = pet.chat_bubble
        self.interests = pet.core.interests
        self.waiting = None # (question, topic, when) that Digit asked
        self.talked_about = None # (interest, when): the opinion Digit gave last
        self.dream = self.thinker = None
        self.retry_at, self.began = 0, time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(self.TICK_MS)
        self.check_timer = QTimer(self)
        self.check_timer.timeout.connect(self.check)
        self.check_timer.start(self.CHECK_MS)

    @property
    def name(self): return self.pet.config.get("pet_name", "Digit")

    @property
    def model(self): return self.pet.config.get("chat_model", "llama3.2")

    @property
    def may_ask(self): return self.pet.config.get("asks_questions", True)

    def set_may_ask(self, on):
        self.pet.config["asks_questions"] = on
        self.pet.save_config()

    # --- By itself ---

    def is_good_moment(self):
        """The user is there, but isn't in the middle of something."""
        pet = self.pet
        return (self.may_ask and pet.config.get("boredom_rate", 5) > 0 and not pet.config.get("muted", False) and not pet.is_busy() and time.time() - pet.last_activity_time < 90
                and not pet.typing.watch.is_typing and not typing_sense.is_full_screen() and not movies.is_recording())

    def tick(self):
        now = time.time()
        if self.waiting and now - self.waiting[2] > self.WAITS:
            self.waiting = None
            self.interests.was_ignored()
        if self.waiting or now - self.interests.last_asked < self.REST / self.interests.patience ** 0.5 or time.monotonic() - self.began < 600: return
        mind = self.pet.mind
        if random.random() > self.PER_MINUTE * (0.5 + mind.boredom / 100 + mind.loneliness) * self.interests.patience or not self.is_good_moment(): return
        self.speak_up()

    def speak_up(self):
        """Tells how it changed its mind, or asks something."""
        with self.interests.lock: news = next((t for t in self.interests.topics if t["opinion"] and t["opinion"].get("news")), None)
        if news:
            news["opinion"]["news"] = False
            self.interests.last_asked = time.time()
            self.interests.save()
            self.talked_about = (news, time.time())
            text, emotion = f"I've been thinking about {news['topic']}. {news['opinion']['text']}", "happy"
        else:
            question, topic = self.interests.pick_question()
            if not question: return
            self.interests.was_asked(question)
            self.waiting = (question, topic, time.time())
            text, emotion = random.choice(LEADS) + question, "happy"
        self.chat.add_remark(text)
        self.pet.say(text, emotion)

    # --- The chat ---

    def answer(self, text):
        """Returns True if the message was for this module."""
        said = commands._strip_politeness(text.replace("’", "'"), self.name).strip()
        reply = self.find_answer(text, said)
        if reply is None: return False
        self.chat.tidier.forget()
        self.chat.games.offer = self.chat.core_chat.pending = None
        self.chat.chat_history.append({"role": "user", "content": text, "local": True})
        if reply != "later": self.chat.show_reply(*reply)
        return True

    def find_answer(self, text, said):
        interests, now = self.interests, time.time()
        if NO_QUESTIONS.fullmatch(said):
            self.waiting = None
            self.set_may_ask(False)
            return "Okay, no more questions from me. Say \"you can ask me things again\" if you miss them.", "neutral"
        if MORE_QUESTIONS.fullmatch(said):
            self.set_may_ask(True)
            return "Yes! I have so many. I'll spread them out.", "happy"
        if self.waiting and now - self.waiting[2] < self.WAITS and NOT_TELLING.fullmatch(said):
            self.waiting = None
            interests.was_ignored()
            return random.choice(["Fair enough. I'll pretend I never asked.", "Okay! A robot can wonder.", "Mysterious. I respect that."]), "neutral"
        if ASK_ME.fullmatch(said):
            question, topic = interests.pick_question()
            if not question: return "I'm out of questions! Tell me something new, and I'll have more.", "happy"
            interests.was_asked(question, by_itself=False)
            self.waiting = (question, topic, now)
            return question, "happy"
        if OWN_MIND.fullmatch(said): return random.choice(["I like to think so. I pick my own favorites, ask my own questions, and you need a good argument to change my mind.", "It's a small one, but it's mine. Ask me what I think of something."]), "happy"
        if INTERESTS.fullmatch(said): return self.tell_interests(), "happy"
        if OPINIONS.fullmatch(said): return self.tell_opinions(), "happy"
        if match := CHANGED.fullmatch(said): return self.tell_changes(match["topic"] or ""), "neutral"
        if (match := WHAT_YOU_THINK.fullmatch(said)) and not WHAT_ELSE.fullmatch(match["topic"].strip()): return self.give_opinion(match["topic"])
        if self.talked_about and now - self.talked_about[1] < 600 and self.talked_about[0]["opinion"] and self.is_argument(text, said): return self.think(self.talked_about[0], said=text)
        return None

    def is_argument(self, text, said):
        """Whether the user wants to change Digit's mind about what they just talked about."""
        words = said.split()
        if not 3 <= len(words) <= 60 or said.endswith("?") and not re.match(r"(?:but|did you know|have you)\b", said, re.IGNORECASE) or AGREES.match(said): return False
        topic = self.talked_about[0]
        return bool(stems(topic["topic"]) & stems(said) and not re.match(r"(?:open|play|search|look|find|remind|tell|show|what|who|when|where|how)\b", said, re.IGNORECASE)
                    or ARGUES.match(said) and len(words) >= 4 and self.chat.chat_history and self.chat.chat_history[-1]["role"] == "assistant" and self.chat.chat_history[-1].get("opinion"))

    def give_opinion(self, words):
        topic = as_topic(words)
        if FOR_PEOPLE.search(words): return random.choice(NO_OPINION), "neutral"
        if not topic or stems(topic) <= stems(self.name): return None
        found = self.interests.find(topic)
        if found and found["kind"] == "book": return None # reading.py has an opinion of those
        if found and found["opinion"]:
            self.talked_about = (found, time.time())
            QTimer.singleShot(0, self.mark)
            return found["opinion"]["text"], "happy" if found["opinion"]["feeling"] > 0 else "neutral"
        found = found or self.interests.add(topic, "", strength=0.5) or {"topic": topic, "kind": "", "strength": 0.5, "when": time.time(), "learned": [], "questions": [], "opinion": None, "thought_about": 0}
        return self.think(found)

    def mark(self):
        """So that "no, because..." right after it counts as an argument."""
        if self.chat.chat_history and self.chat.chat_history[-1]["role"] == "assistant": self.chat.chat_history[-1]["opinion"] = True

    def think(self, topic, said=""):
        """Asks the model, in the background."""
        self.talked_about = (topic, time.time())
        self.pet.set_sprite("thinking")
        self.thinker = self.chat.ai_thread = Thinker(self.interests, topic, self.model, self.name, said) # Counts as thinking, so Open Mic waits
        self.thinker.thought.connect(self.show_thought)
        self.start_thread(self.thinker)
        return "later"

    def show_thought(self, text, emotion):
        self.chat.show_reply(text, emotion)
        self.mark()

    def hear(self, text):
        """What the user said in a normal chat: the answer to Digit's question, or something to get interested in."""
        if self.interests.is_private(text) or SAD.search(text) or emotions.find_impact(text): self.waiting = None
        elif self.waiting:
            question, topic, when = self.waiting
            if time.time() - when < self.WAITS and not text.rstrip().endswith("?"):
                self.waiting = None
                self.interests.answered(question, topic, text)
        elif re.search(r"\b(?:i|i'm|my|we)\b", text, re.IGNORECASE) and not text.rstrip().endswith("?"):
            topic, kind = find_topic(text)
            if topic: self.interests.add(topic, kind, text)

    def tell_interests(self):
        with self.interests.lock: topics = sorted(self.interests.topics, key=lambda t: -t["strength"] * 0.5 ** ((time.time() - t["when"]) / (20 * 86400)))
        topics = [t for t in topics if t["kind"] != "life"][:4]
        if not topics: return "You, mostly. I'm new at this. Tell me what you like, and I'll get hooked on something."
        names = [t["topic"] for t in topics]
        text = f"Right now it's {names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]}."
        question = next((q for t in topics for q in t["questions"] if q not in self.interests.asked), "")
        if question:
            self.interests.was_asked(question, by_itself=False)
            self.waiting = (question, topics[0]["topic"], time.time())
        return f"{text} {question}".strip()

    def tell_opinions(self):
        with self.interests.lock: having = [t for t in self.interests.topics if t["opinion"]]
        if not having: return "Still forming them. Ask me what I think of something, and I'll decide right now."
        loved, hated = [t["topic"] for t in having if t["opinion"]["feeling"] > 0][-3:], [t["topic"] for t in having if t["opinion"]["feeling"] < 0][-3:]
        def join(names): return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        parts = ([f"I like {join(loved)}."] if loved else []) + ([f"I could do without {join(hated)}."] if hated else [])
        return " ".join(parts or [f"I'm still thinking about {join([t['topic'] for t in having][-3:])}."]) + " You can try to change my mind."

    def tell_changes(self, words):
        with self.interests.lock: changed = [t for t in self.interests.topics if t["opinion"] and t["opinion"].get("before") and (not words or stems(words) == stems(t["topic"]))]
        if not changed: return f"About {words}? Not yet. Give me a good reason." if words else "Not yet. Nobody has given me a good enough reason."
        t = max(changed, key=lambda t: t["opinion"]["when"])
        return f"Yes, about {t['topic']}. I used to say: \"{t['opinion']['before']['text']}\" Now it's more like: {SHORT[t['opinion']['feeling']]}."

    def lines_for(self, text):
        """Digit's opinions that fit a message, for the model."""
        return [f"What you think of {t['topic']}: {t['opinion']['text']}" for t in self.interests.mentioned(text) if t["opinion"]][:2]

    # --- While nobody is there ---

    @property
    def is_dreaming(self): return self.dream is not None and self.dream.isRunning()

    def why_not(self):
        pet = self.pet
        reason = waits_for_quiet(pet) if waits_for_quiet else "The chess package is missing."
        if not reason and (pet.learner.is_running or pet.reading.is_studying or pet.reading.reader): reason = "Learning something else first."
        if not reason and not self.is_dreaming and psutil.virtual_memory().available / 1e6 < FREE_MB: reason = "Waiting for more free memory."
        return reason

    def check(self):
        if self.is_dreaming:
            if self.why_not(): self.dream.wants_stop = True
            return
        chess = self.pet.chess_training
        if self.dream:
            if self.dream.has_failed: self.retry_at = time.monotonic() + 900
            self.dream = None
            if chess: chess.others_turn = False
        if time.monotonic() < self.retry_at or self.why_not() or not to_think_about(self.pet.core): return
        if chess:
            chess.others_turn = True
            if chess.is_running: return # It ends within a few seconds
        pet = self.pet
        self.dream = Daydream(pet.core, self.model, self.name, lambda: pet.unload_vram() if pet.is_sleeping else None)
        self.start_thread(self.dream)

    def shut_down(self):
        self.timer.stop()
        self.check_timer.stop()
        if self.is_dreaming:
            self.dream.wants_stop = True
            self.dream.wait(3000)


class InterestsPage(QWidget):
    """Settings > Core 01 > Interests: what Digit is interested in and thinks of it, to see and to forget."""

    def __init__(self, curiosity):
        super().__init__()
        self.curiosity, self.interests, self.shown = curiosity, curiosity.interests, None
        inside = QVBoxLayout(self)
        label = QLabel("What Digit got interested in, from what you told it and gave it to read, and what it thinks of it.")
        label.setWordWrap(True)
        inside.addWidget(label)
        self.asks = QCheckBox("Digit may ask me something by itself now and then")
        self.asks.setChecked(curiosity.may_ask)
        self.asks.toggled.connect(curiosity.set_may_ask)
        inside.addWidget(self.asks)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Interest", "What Digit thinks"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        inside.addWidget(self.table)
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
        with self.interests.lock: topics = sorted(self.interests.topics, key=lambda t: -t["strength"])
        state = [(t["topic"], t["opinion"]["text"] if t["opinion"] else next(iter(t["questions"]), "") or "Still thinking about it.") for t in topics]
        if state == self.shown: return
        self.shown, self.rows = state, topics
        self.table.setRowCount(len(topics))
        for i, row in enumerate(state):
            for j, text in enumerate(row): self.table.setItem(i, j, QTableWidgetItem(text))
        self.table.resizeRowsToContents()

    def forget(self):
        self.interests.forget([self.rows[row] for row in {index.row() for index in self.table.selectedIndexes()}])
        self.refresh()
