"""Digit's diary: what Digit and the user really did, such as chess results, battles and games.

Each feature writes its own moments down with note(). The chat model never writes here, because it
makes things up. The diary is a part of Core 01: it stays in the same folder on this computer, and
its switch, its "forget everything" and its page in Settings count here too. No model is involved
in the answers either.
"""
import json
import os
import random
import re
import threading
import time
from datetime import date, datetime
from pathlib import Path

import commands
import emotions

NEW_DAY_HOUR = 4 # Until then, "today" is still the evening before
MOST_MOMENTS = 2000
LONGEST = 200 # Letters in one moment

# Kind: (what the user may call it, what Digit calls it). The first ones matter most when Digit tells about a day.
KINDS = {
    "battle": (r"battles?|fights?|fought|fighting|virus(?:es)?|bugs?|monsters?|boss(?:es)?|invasion", "battle"),
    "chess": (r"chess", "chess"),
    "quest": (r"(?:desktop )?quests?|rpg|dungeons?|adventures?", "Desktop Quest"),
    "you": (r"", ""), # What the user told Digit to write down
    "focus": (r"focus(?:ed|ing)?", "focus"),
    "hide": (r"hide[ -]?(?:and|n|&|'n'?)[ -]?(?:go[ -])?seek|hiding", "hide-and-seek"),
    "tictactoe": (r"tic[ -]?tac[ -]?toe", "tic-tac-toe"),
    "rps": (r"rock,? ?paper,? ?(?:and |or )?scissors?", "rock paper scissors"),
    "hangman": (r"hang[ -]?man", "hangman"),
    "word": (r"word guessing", "hangman"),
    "riddles": (r"riddles?", "riddles"),
    "number": (r"(?:the )?number (?:game|guessing(?: game)?)|guess(?:ing)? (?:the |my |your )?numbers?", "guess the number"),
    "mind": (r"mind[ -]?reading|read my mind", "mind reading"),
    "music": (r"danc(?:e|ed|ing)|music", "dancing"),
    "song": (r"songs?", "songs"),
    "plant": (r"plants?", "the plant"),
    "tidy": (r"tidy(?:ing)?|tidied|clean(?:ed|ing)? up", "tidying"),
    "read": (r"books?|read(?:ing)?|documents?", "reading"),
    "joke": (r"jokes?", "jokes"),
    "pc": (r"recycle bin|trash", "the recycle bin"),
    "trick": (r"tricks?|(?:desktop )?icons|borg(?: cube)?|cube|tower|juggl(?:e|ed|ing)|graffiti", "desktop tricks"),
    "learned": (r"", ""),
}
GAMES = ("chess", "hide", "tictactoe", "rps", "hangman", "word", "riddles", "number", "mind")
ANY_GAME = r"(?:any |our |a )?games?"

WON = {"hide": "You won a round of hide-and-seek.", "tictactoe": "You beat me at tic-tac-toe.", "rps": "You beat me at rock paper scissors.",
       "hangman": "You guessed my word in hangman.", "word": "You beat me at hangman. I couldn't guess your word.",
       "riddles": "You solved one of my riddles.", "number": "You guessed my number.", "mind": "I couldn't guess your number."}
LOST = {"hide": "I won a round of hide-and-seek.", "tictactoe": "I beat you at tic-tac-toe.", "rps": "I beat you at rock paper scissors.",
        "hangman": "I beat you at hangman.", "word": "I guessed your word in hangman.",
        "riddles": "You gave up on one of my riddles.", "number": "You gave up on guessing my number.", "mind": "I guessed the number you were thinking of."}
TRICKS = {"carry": "I carried one of your icons around.", "tower": "I built a tower out of your icons.", "cube": "I turned your icons into a Borg cube.",
          "juggle": "I juggled your icons.", "orbit": "I was a sun, and your icons were my planets.", "graffiti": "I wrote on your wallpaper with light.",
          "crack": "I pretended to crack your screen.", "slice": "I sliced your icons in two.", "shoot": "I used your icons for target practice.",
          "carve": "I carved my name into your wallpaper."}

# --- Days ---

WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
NUMBERS = {word: n for n, word in enumerate("zero one two three four five six seven eight nine ten".split())} | {"a": 1, "a couple of": 2, "a few": 3}
WHEN = (r"(?:(?:earlier )?today|this (?:morning|afternoon|evening)|tonight|yesterday(?: (?:morning|afternoon|evening|night))?|last night|(?:the )?day before yesterday|"
        rf"(?:\d{{1,3}}|{'|'.join(NUMBERS)}) (?:days?|weeks?) ago|(?:on |last |this )?(?:{'|'.join(WEEKDAYS)})(?: (?:morning|afternoon|evening|night))?|"
        rf"(?:this|last|the last|the past|these) (?:few days|week|weekend|month)|lately|recently|so far|(?:on )?(?:{'|'.join(MONTHS)}) \d{{1,2}}(?:st|nd|rd|th)?)")


def day_of(when):
    """The day a moment belongs to, as a number that counts up."""
    return datetime.fromtimestamp(when - NEW_DAY_HOUR * 3600).toordinal()


def days_meant(text, now):
    """(first day, last day) for words such as "yesterday" or "last week", or None if the text has none."""
    found = re.search(rf"\b{WHEN}\b", text, re.IGNORECASE)
    if not found: return None
    words, today = found[0].lower(), day_of(now)
    if "before yesterday" in words: return today - 2, today - 2
    if "yesterday" in words or words == "last night": return today - 1, today - 1
    ago = re.match(r"(.+) (day|week)s? ago", words)
    if ago:
        number = int(ago[1]) if ago[1].isdigit() else NUMBERS[ago[1]]
        return (today - number,) * 2 if ago[2] == "day" else (today - 7 * number - 3, today - 7 * number + 3)
    weekday = date.fromordinal(today).weekday()
    name = next((n for n, name in enumerate(WEEKDAYS) if name in words), None)
    if name is not None:
        back = (weekday - name) % 7 or (0 if "this" in words else 7)
        return today - back, today - back
    month = next((n for n, name in enumerate(MONTHS, 1) if name in words), None)
    if month:
        number = int(re.search(r"\d+", words)[0])
        year = date.fromordinal(today).year
        try:
            day = date(year, month, number).toordinal()
            if day > today: day = date(year - 1, month, number).toordinal()
        except ValueError: return None # Such as June 31
        return day, day
    if words == "last week": return today - weekday - 7, today - weekday - 1
    if words == "this week": return today - weekday, today
    if "weekend" in words:
        saturday = today - (weekday - 5) % 7
        return saturday, min(today, saturday + 1)
    if words == "last month":
        last = today - date.fromordinal(today).day
        return last - date.fromordinal(last).day + 1, last
    if words == "this month": return today - date.fromordinal(today).day + 1, today
    if "month" in words: return today - 30, today
    if words in ("lately", "recently", "so far") or "week" in words or "few days" in words: return today - 7, today
    return today, today


def day_name(day, now):
    """"yesterday", "on Tuesday" or "on December 3"."""
    ago = day_of(now) - day
    if ago <= 0: return "today"
    if ago == 1: return "yesterday"
    that = date.fromordinal(day)
    if ago < 7: return f"on {WEEKDAYS[that.weekday()].title()}"
    return f"on {MONTHS[that.month - 1].title()} {that.day}" + (f", {that.year}" if that.year != date.fromordinal(day_of(now)).year else "")


def clock(when):
    return time.strftime("%I:%M %p", time.localtime(when)).lstrip("0")


def after(start, text):
    """"yesterday" and "You beat me" as "yesterday you beat me"."""
    keeps = re.match(r"(?:I|[A-Z]{2,})\b", text)
    return f"{start} {text if keeps else text[:1].lower() + text[1:]}"


def for_model(text):
    """The model is told about the user as "the user", and about Digit as "you"."""
    words = {"you": "the user", "your": "the user's", "yours": "the user's", "i": "you", "me": "you", "my": "your", "mine": "yours", "we": "you and the user", "our": "your"}
    text, quote, rest = text.partition('"') # What is in quotes stays as it was said
    text = re.sub(r"\b(?:you|your|yours|i|me|my|mine|we|our)\b", lambda match: words[match[0].lower()], text, flags=re.IGNORECASE)
    return re.sub(r"\byou was\b", "you were", text[:1].upper() + text[1:], flags=re.IGNORECASE) + quote + rest


# --- The diary itself ---

class Diary:
    """Thread-safe. A moment is {"when", "kind", "text", "result", "told", "by"}. result is the user's: "won", "lost" or "draw"."""

    def __init__(self, folder, is_on=lambda: True):
        self.path = Path(folder) / "diary.json"
        self.is_on = is_on # The learning switch
        self.lock = threading.RLock()
        self.moments = []
        self.told_at = 0 # When Digit last brought one up by itself
        self.load()

    def load(self):
        if not self.path.exists(): return
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.moments = sorted(({"when": float(m["when"]), "kind": str(m["kind"]), "text": str(m["text"]), "result": str(m.get("result", "")),
                                    "told": int(m.get("told", 0)), "by": str(m.get("by", ""))} for m in saved["moments"]), key=lambda m: m["when"])
            self.told_at = float(saved.get("told_at", 0))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Diary Load Error: {type(e).__name__}")
            try: os.replace(self.path, self.path.with_suffix(".broken")) # Kept, in case someone can repair it
            except OSError: pass

    def save(self):
        with self.lock:
            try:
                self.path.parent.mkdir(exist_ok=True)
                new = self.path.with_suffix(".new")
                new.write_text(json.dumps({"told_at": self.told_at, "moments": self.moments}, indent=1, ensure_ascii=False), encoding="utf-8")
                os.replace(new, self.path)
            except OSError as e:
                print(f"Diary Save Error: {e}")

    # --- Writing ---

    def note(self, kind, text, result="", by=""):
        """Writes down something that really happened, as Digit would say it to the user: "You beat me at chess."
        Never what is in files, in other programs or on the screen."""
        text = " ".join(text.split())[:LONGEST]
        if not text or not self.is_on(): return None
        moment = {"when": time.time(), "kind": kind, "text": text, "result": result, "told": 0, "by": by}
        with self.lock: self.moments = (self.moments + [moment])[-MOST_MOMENTS:]
        self.save()
        return moment

    def note_game(self, name, result, text=""):
        """For the games in games.py and hide_and_seek.py."""
        kind = name if name in KINDS else "you"
        text = text or {"won": WON, "lost": LOST}.get(result, {}).get(name) or f"We played {KINDS[kind][1] or name}, and nobody won."
        return self.note(name, text, result)

    def note_chess(self, result, moves, mate=False, gave_up=False):
        if moves < 2: return None # Nothing happened yet
        end = f" by checkmate in {moves} moves." if mate else f" in {moves} moves."
        return self.note("chess", f"You gave up a chess game after {moves} moves, so I won." if gave_up else "You beat me at chess" + end if result == "won" else
                         "I beat you at chess" + end if result == "lost" else f"We played {moves} moves of chess, and it was a draw.", result)

    def note_battle(self, about):
        """about is what battle.py says after a battle: won, level, boss, bumps and helped."""
        boss, helped = str(about.get("boss") or ""), int(about.get("helped") or 0)
        enemies = f"the bugs, the viruses and {boss}" if boss else "the bugs and the viruses"
        help_words = " with your help" if helped else ""
        if about.get("won", True): return self.note("battle", f"I beat {enemies}{help_words}.", "won")
        return self.note("battle", f"{boss[:1].upper() + boss[1:] or 'An army of bugs'} beat me{', even with your help' if helped else ''}.", "lost")

    def change(self, moment, text):
        with self.lock: moment.update(text=" ".join(text.split())[:LONGEST], by="you", result="") # The user's words count now, not the numbers
        self.save()

    def delete(self, moments):
        with self.lock: self.moments = [m for m in self.moments if not any(m is gone for gone in moments)]
        self.save()

    def clear(self):
        with self.lock:
            self.moments = []
            for path in (self.path, self.path.with_suffix(".broken")): path.unlink(missing_ok=True)

    # --- Finding ---

    def between(self, first, last):
        with self.lock: return [m for m in self.moments if first <= day_of(m["when"]) <= last]

    def last(self, kind):
        with self.lock: return next((m for m in reversed(self.moments) if m["kind"] == kind), None)

    def about(self, topic):
        """Every moment of a kind, such as "the chess games", or that has all of the topic's words."""
        kinds = kinds_in(topic) if re.fullmatch(rf"(?:all )?(?:the |our |your )?(?:last )?(?:{TOPIC}){GAME_WORDS}", topic.strip(), re.IGNORECASE) else []
        words = re.findall(r"[a-z0-9]{3,}", topic.lower())
        with self.lock:
            if kinds: return [m for m in self.moments if m["kind"] in kinds]
            return [m for m in self.moments if words and all(re.search(rf"\b{word}", m["text"], re.IGNORECASE) for word in words)]

    # --- Telling ---

    def summary(self, moments, most=4):
        """A few sentences about the moments, the most important ones first. The same kind of thing is counted."""
        kinds = {}
        for m in moments: kinds.setdefault((m["kind"], m["by"] == "you" and m["when"]), []).append(m)
        order = list(KINDS)
        groups = sorted(kinds.values(), key=lambda group: order.index(group[0]["kind"]) if group[0]["kind"] in order else 3)
        return " ".join(sum_up(group) for group in groups[:most]), len(groups) > most

    def as_list(self, moments, now):
        """For the chat window: every moment with its time, one day after the other."""
        lines, day = [], None
        for m in moments:
            if day_of(m["when"]) != day:
                day = day_of(m["when"])
                name = day_name(day, now).removeprefix("on ")
                lines.append(f"📖 {name[:1].upper() + name[1:]}")
            lines.append(f"{clock(m['when'])}  {m['text']}")
        return "\n".join(lines[-60:])

    TOLD_MOST = 2 # How often Digit brings up the same moment by itself
    QUIET, QUIET_GREETING = 1200, 4 * 3600 # Seconds between two of those
    GREETING = re.compile(r"(?:(?:hi|hello|hey|yo|howdy|hiya|good (?:morning|afternoon|evening)|i'm (?:back|home)|back again|what's up|sup|how are you|how's it going|there|buddy|again|today|doing|digit)[\s,.!?]*)+", re.IGNORECASE)

    def bring_up(self, message, pet_name="Digit", rng=random):
        """A sentence to add to a reply if a moment fits what the user just said, or "". Never without a message to answer."""
        now = time.time()
        message = re.sub(rf"\b{re.escape(pet_name)}\b", "", message.replace("’", "'"), flags=re.IGNORECASE).strip()
        if not message or len(message.split()) > 25 or emotions.find_impact(message): return ""
        if now - self.told_at < self.QUIET: return ""
        kinds = kinds_in(message)
        greets = bool(self.GREETING.fullmatch(message))
        if not kinds and (not greets or now - self.told_at < self.QUIET_GREETING): return ""
        with self.lock:
            fresh = [m for m in self.moments if m["told"] < self.TOLD_MOST and now - m["when"] > 1800]
            if kinds: fresh = [m for m in fresh if m["kind"] in kinds and now - m["when"] < 60 * 86400]
            else: fresh = [m for m in fresh if not m["told"] and m["kind"] in KINDS and m["kind"] != "learned" and day_of(now) - day_of(m["when"]) in (1, 2, 3)]
            if not fresh: return ""
            order = list(KINDS)
            moment = fresh[-1] if kinds else min(reversed(fresh), key=lambda m: order.index(m["kind"]))
            moment["told"] += 1
            self.told_at = now
        self.save()
        day = day_name(day_of(moment["when"]), now)
        opening = rng.choice(["That reminds me:", "Speaking of which:"] if kinds else ["By the way, I just read my diary:", "I was just thinking about my diary:"])
        return f"{opening} {after('earlier today' if day == 'today' else day, moment['text'])}"

    def fitting(self, message, most=2):
        """For the model, when the user talks about something the two did: the latest moments that fit."""
        now, message = time.time(), message.replace("’", "'")
        if not LOOKS_BACK.search(message): return []
        kinds, days = kinds_in(message), days_meant(message, now)
        if not kinds and not (days and re.search(r"\b(?:we|us|together)\b", message, re.IGNORECASE)): return []
        found = [m for m in (self.between(*days) if days else self.moments) if not kinds or m["kind"] in kinds]
        names = [day_name(day_of(m["when"]), now) for m in found[-most:]]
        return [f"{name[:1].upper() + name[1:]}: {for_model(m['text'])}" for name, m in zip(names, found[-most:])]


LOOKS_BACK = re.compile(r"\b(?:remember|last|yesterday|earlier|before|ago|when (?:we|you|i)|did|was|were|that|our|won|beat|lost|fought|played|again)\b", re.IGNORECASE)


def kinds_in(text):
    """The kinds of moments that a text mentions."""
    found = [kind for kind, (words, _) in KINDS.items() if words and re.search(rf"\b(?:{words})\b", text, re.IGNORECASE)]
    return found or (list(GAMES) if re.search(r"\bgames?\b", text, re.IGNORECASE) else [])


def sum_up(group):
    """One or two sentences for moments of the same kind."""
    texts = list(dict.fromkeys(m["text"] for m in group))
    kind, n = group[0]["kind"], len(group)
    if n == 1: return texts[0]
    won, lost = (sum(m["result"] == result for m in group) for result in ("won", "lost"))
    drawn = n - won - lost
    if kind == "riddles": return f"You solved {won} of my riddles" + (f" and gave up on {lost}." if lost else ".") if won else f"You gave up on {lost} of my riddles."
    if kind == "battle": return f"I fought {n} battles and won {'all of them' if won == n else 'none of them' if not won else won}."
    if kind in GAMES:
        score = [f"you won {won}" if won else "", f"I won {lost}" if lost else "", f"{drawn} {'was a draw' if drawn == 1 else 'were draws'}" if drawn else ""]
        score = [part for part in score if part]
        return f"We played {KINDS[kind][1]} {n} times: {', '.join(score[:-1]) + ' and ' if len(score) > 1 else ''}{score[-1]}."
    if kind == "joke": return f"You liked {n} of my jokes."
    if kind == "trick" and len(texts) > 2: return f"I did {n} tricks with your desktop."
    return " ".join(texts[-2:])


# --- What the user can say ---

TOPIC = "|".join(words for words, _ in KINDS.values() if words) + "|" + ANY_GAME
BOOK = r"(?:diary|journal|log ?book)"
SHOW = re.compile(
    rf"(?:(?:so|and|okay|ok),? )?(?:(?:can|could|will|would) (?:you|i) )?(?:please )?(?:(?:show|tell|read|give|open|let) (?:me |us )?(?:see |read |have a look at |about |from |in )?|what(?:'s| is| does) (?:in )?)"
    rf"(?:your|our|the|my) (?:(?:day|night|week|weekend|month)(?: together| with me)?|(?:{BOOK})(?: (?:say|entry|entries|page))?)(?: (?:for|from|about|of|say about))?(?: (?P<when>{WHEN}))?", re.IGNORECASE)
DID = re.compile(
    rf"(?:(?:so|and|okay|ok|do you (?:still )?(?:remember|know)|tell me|show me|remind me)[, ]+)*what (?:all |else |things |stuff )?(?:"
    rf"(?:(?:did|have|were) (?:you and (?:i|me)|i and you|we|you(?: two| guys)?) (?:do|done|doing|been (?:up to|doing)|up to|get up to|got up to|play|played)|we (?:did|have done|played|were up to|got up to)|you (?:did|were up to|got up to))(?: together| with me| here)?(?: (?P<when>{WHEN}|while i was (?:gone|away|out|asleep|sleeping)))?)", re.IGNORECASE)
HOW = re.compile(rf"(?:hey |hi |so |and )?(?:how (?:was|were|is|did|has) your (?P<when>day|night|week|weekend|evening|morning)(?: (?:go|been|going|so far|today))*|did you have (?:a )?(?:good|nice|fun|great) (?P<when2>day|night|week|weekend|evening|morning))", re.IGNORECASE)
REMEMBER_DAY = re.compile(rf"(?:do you (?:still )?)?remember (?P<when>{WHEN})", re.IGNORECASE)
HAVE = re.compile(rf"(?:do you (?:keep|have|write)(?: in)? (?:a|your) {BOOK}|what(?:'s| is) your {BOOK}(?: for| about))", re.IGNORECASE)
WRITE = re.compile(rf"(?:please )?(?:write|note|put|add) (?:(?:this|that|it) )?(?:down )?(?:in|into|to) (?:your|our|the) {BOOK}(?: that|:|,)? (?P<what>.+)|(?:dear {BOOK}[,:]?) (?P<what2>.+)|(?:write|note|put|add) (?P<what3>.+?) (?:down )?(?:in|into|to) (?:your|our|the) {BOOK}", re.IGNORECASE)
CLEAR = re.compile(rf"(?:clear|empty|erase|delete|wipe|burn|forget|throw away) (?:everything (?:in|from) |all of )?(?:your|our|the) (?:whole |entire )?{BOOK}", re.IGNORECASE)
DELETE_LAST = re.compile(rf"(?:delete|remove|erase|forget|take|cross|strike) (?:(?:that|this|it|the (?:last|latest|newest) (?:one|entry|thing|page))) ?(?:out )?(?:of|from|in) (?:your|our|the) {BOOK}|(?:delete|remove|erase|forget|cross out) the (?:last|latest|newest) (?:{BOOK} )?(?:entry|page)", re.IGNORECASE)
DELETE_DAY = re.compile(rf"(?:delete|remove|erase|forget) (?:about )?(?:everything |all |what )?(?:(?:that )?we did |you did |that happened )?(?:from )?(?P<when>{WHEN})(?: (?:from|in) (?:your|our|the) {BOOK})?", re.IGNORECASE)

GAME_WORDS = r"(?: ?(?:game|match|round|battle|fight|one)s?)?"
WHOSE = r"(?:our |your |my |the |that |a |any )?(?:very )?(?:last |latest |first |most recent |previous )?"
RECALL = re.compile(
    rf"(?:(?:so|and|okay|ok),? )?(?:"
    rf"when did (?:we|you|i) (?:last |first )?(?:play|fight|have|do|win|beat|lose|get|hear|dance|tidy)\b.*?\b(?:{TOPIC})\b.*"
    rf"|when (?:was|were) (?:our|your|my|the last|the first|that) .*?\b(?:{TOPIC}){GAME_WORDS}"
    rf"|who won (?:(?:at|in) )?{WHOSE}(?:{TOPIC}){GAME_WORDS}(?: {WHEN})?"
    rf"|did (?:i|you|we) (?:win|lose|beat (?:me|you)|play|fight)(?: (?:at|in|against))? ?{WHOSE}(?:{TOPIC}){GAME_WORDS}(?: {WHEN})?"
    rf"|how (?:did|was) {WHOSE}(?:{TOPIC}){GAME_WORDS}(?: {WHEN})?(?: (?:go|end|turn out))?(?: {WHEN})?"
    rf"|(?:do you (?:still )?)?remember (?:when (?:we|you|i) .*?\b|{WHOSE})(?:{TOPIC}){GAME_WORDS}(?: .{{0,30}})?"
    rf"|tell me (?:more )?about (?:our|your|the last|the first|yesterday's|that) (?:last |first )?(?:{TOPIC}){GAME_WORDS}(?: {WHEN})?"
    rf"|what was our (?:last|first) (?:{TOPIC}){GAME_WORDS}(?: like)?)", re.IGNORECASE)
COUNT = re.compile(
    rf"(?:(?:so|and|okay|ok),? )?(?:how (?:many times|often) (?:did|have) (?:i|you|we) (?:already |ever )?(?:win|won|beat(?:en)? (?:me|you)|lose|lost|played?|fought|fight|had|have|solved?)\b.*?\b(?:{TOPIC})\b.*"
    rf"|how many (?:\w+ )?(?:{TOPIC}){GAME_WORDS} (?:did|have) (?:i|you|we) (?:already |ever )?(?:win|won|lose|lost|play(?:ed)?|fight|fought|had|solved?|liked?)(?: .{{0,30}})?"
    rf"|(?:what's|what is) (?:our|the) (?:{TOPIC}) (?:score|record)|who (?:wins|won) more (?:often )?(?:at |in )?(?:{TOPIC}))", re.IGNORECASE)
YES = re.compile(r"(?:yes|yeah|yep|yup|sure|do it|go ahead|please do|yes please|ok|okay|confirm)(?: .*)?", re.IGNORECASE)


class DiaryChat:
    """Answers with (text, emotion, list for the chat window or ""), or None if the message is about something else."""
    PENDING_SECONDS = 300

    def __init__(self, diary):
        self.diary = diary
        self.pending = None # (moments to delete, since when)

    def answer(self, text, pet_name="Digit"):
        now = time.time()
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        pending, self.pending = self.pending, None
        if pending and now - pending[1] < self.PENDING_SECONDS and re.match(r"(?:yes|yeah|yep|yup|sure|do it|go ahead|please do|ok|okay|confirm|no|nope|nah|keep|stop|cancel|never ?mind)\b", text, re.IGNORECASE):
            if not YES.fullmatch(text): return "Phew. I keep it.", "relaxed", ""
            if len(pending[0]) == len(self.diary.moments): self.diary.clear()
            else: self.diary.delete(pending[0])
            return "Gone. Those pages are empty again.", "relaxed", ""

        write = WRITE.fullmatch(text)
        if write: return self.write(write["what"] or write["what2"] or write["what3"])
        if CLEAR.fullmatch(text): return self.offer_to_delete(list(self.diary.moments), "everything")
        if DELETE_LAST.fullmatch(text):
            if not self.diary.moments: return "My diary is already empty.", "neutral", ""
            gone = self.diary.moments[-1]
            self.diary.delete([gone])
            return f"I crossed out the last thing: \"{gone['text']}\"", "relaxed", ""
        delete = DELETE_DAY.fullmatch(text)
        if delete: return self.offer_to_delete(self.diary.between(*days_meant(delete["when"], now)), "that")
        if HAVE.fullmatch(text):
            return "I do! I write down what we two do, like chess, battles and games. Say \"show me your day\" to read it.", "happy", ""

        how = HOW.fullmatch(text)
        if how: return self.tell(how["when"] or how["when2"], now, how=True)
        found = SHOW.fullmatch(text) or REMEMBER_DAY.fullmatch(text) or DID.fullmatch(text)
        if found:
            when = found["when"] or ""
            if not when and not SHOW.fullmatch(text) and not re.search(r"\b(?:we|been|and (?:i|me))\b", text, re.IGNORECASE): return None # "What did you do?" is about what just happened
            return self.tell(when or text, now)
        if len(text.split()) > 16: return None
        if kinds_in(text) == list(GAMES) and not re.search(r"\b(?:we|our|you|your)\b", text, re.IGNORECASE): return None # "How was the game?" can be about football
        if COUNT.fullmatch(text): return self.count(text, now)
        if RECALL.fullmatch(text): return self.recall(text, now)
        return None

    def write(self, what):
        import core
        if not self.diary.is_on(): return "My learning is off, so I don't write anything down. Say \"start learning\" to turn it on.", "sad", ""
        if core.is_private(what): return "That looks like something private, such as a password or a long number. I'd rather not keep it.", "surprised", ""
        what = what[:1].upper() + what[1:] + ("" if what[-1] in ".!?" else ".")
        self.diary.note("you", f"You told me to write this down: \"{what}\"")
        return "Written down, in my best handwriting.", "happy", ""

    def offer_to_delete(self, moments, what):
        if not moments: return "There's nothing about that in my diary.", "neutral", ""
        self.pending = (moments, time.time())
        return f"Delete {what} from my diary? That's {len(moments)} {'entry' if len(moments) == 1 else 'entries'}, and I can't bring them back. Yes or no?", "surprised", ""

    def nothing(self, start):
        if not self.diary.is_on(): return f"{start} My learning is off, so I don't write anything down.", "neutral", ""
        first = self.diary.moments[0] if self.diary.moments else None
        if not first: return f"{start} My diary is still empty. Let's play something, then I have a story to tell!", "happy", ""
        since = day_name(day_of(first["when"]), time.time())
        return f"{start} My diary starts {since}, and I only write down what we two do.", "neutral", ""

    def tell(self, when, now, how=False):
        days = days_meant(when, now)
        name = ""
        if not days:
            today = day_of(now)
            if re.search(r"\bweekend\b", when, re.IGNORECASE): days = days_meant("this weekend", now)
            elif re.search(r"\bweek\b", when, re.IGNORECASE): days = today - 6, today
            elif re.search(r"\bmonth\b", when, re.IGNORECASE): days = today - 30, today
            elif re.search(r"\bnight\b", when, re.IGNORECASE): days = today - 1, today - 1
            elif re.search(r"\b(?:day|while i was \w+|evening|morning)\b", when, re.IGNORECASE): days = today, today
            else: # The diary, or "what have we been up to": the latest day with something in it
                last = self.diary.moments[-1] if self.diary.moments else None
                days = (day_of(last["when"]),) * 2 if last else (today, today)
        if days[0] == days[1]: name = day_name(days[0], now)
        moments = self.diary.between(*days)
        if not moments:
            if how: return None # The model can answer that
            return self.nothing(f"I have nothing written down {'for ' + name.removeprefix('on ') if name else 'for that time'}.")
        text, more = self.diary.summary(moments)
        start = "It was good!" if how else ""
        if name and name != "today": start = f"{start} {name[:1].upper() + name[1:]}:".strip()
        elif not how: start = "Here is our day." if name else "Here is what we did."
        return f"{start} {text}{' The rest is in the list.' if more else ''}", "happy", self.diary.as_list(moments, now)

    def found(self, text, now):
        kinds, days = kinds_in(text), days_meant(text, now)
        moments = self.diary.between(*days) if days else list(self.diary.moments)
        return kinds, [m for m in moments if m["kind"] in kinds]

    def recall(self, text, now):
        kinds, moments = self.found(text, now)
        what = KINDS[kinds[0]][1] if len(kinds) == 1 else "that"
        if not moments: return self.nothing(f"I can't find {what} in my diary.")
        asks_first = re.search(r"\bfirst\b", text, re.IGNORECASE)
        wanted = "lost" if re.search(r"\bi (?:lose|lost)\b|\byou (?:win|won|beat)\b", text, re.IGNORECASE) else "won" if re.search(r"\bi (?:last |first )?(?:win|won|beat)\b|\byou (?:lose|lost)\b", text, re.IGNORECASE) else ""
        if wanted and re.match(r"when\b", text, re.IGNORECASE):
            if kinds == ["battle"]: wanted = "won" if re.search(r"\byou (?:last |first )?(?:win|won|beat)\b", text, re.IGNORECASE) else "lost"
            moments = [m for m in moments if m["result"] == wanted]
            if not moments: return self.nothing("That hasn't happened yet, as far as my diary goes.")
        moment = moments[0 if asks_first else -1]
        name = day_name(day_of(moment["when"]), now)
        when = after(f"{name[:1].upper() + name[1:]} at {clock(moment['when'])},", moment["text"])
        return when, "happy", ""

    def count(self, text, now):
        kinds, moments = self.found(text, now)
        if not moments: return self.nothing(f"I can't find {KINDS[kinds[0]][1] if len(kinds) == 1 else 'that'} in my diary.")
        answer, since = self.diary.summary(moments, most=9)[0], day_name(day_of(self.diary.moments[0]["when"]), now)
        if days_meant(text, now): return answer, "happy", ""
        return f"{answer} That's what I have written down since {since.removeprefix('on ')}.", "happy", ""
