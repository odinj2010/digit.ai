"""The user's to-do list, reminders and timers, and what they can say about them.

Everything is kept in planner.json, so it survives a restart. No model is involved, so these
always work. The clock is a parameter everywhere, so that times can be tested.
"""
import json
import os
import re
from datetime import datetime, timedelta

import commands

FILE = "planner.json"
PENDING_SECONDS = 300 # How long an answer to Digit's question counts

# --- Times in words ---

SMALL = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
         "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90}
NUMBERS = {**{word: i for i, word in enumerate(SMALL)}, **TENS, "a": 1, "an": 1, "a couple of": 2, "a few": 3}
NUMBERS.update({f"{ten}{gap}{SMALL[i]}": value + i for ten, value in TENS.items() for i in range(1, 10) for gap in ("-", " ")})
NUMBER = rf"(?:\d+(?:\.\d+)?|{'|'.join(sorted(NUMBERS, key=len, reverse=True))})"
UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
UNIT = r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?)"
HALF = r"half an hour|(?:a )?half hour|(?:an? |one )?(?:hour and a half|and a half hours?)|quarter of an hour"
LENGTH = rf"(?:{HALF}|{NUMBER} {UNIT} and a half|{NUMBER} and a half {UNIT}|{NUMBER} ?-?{UNIT}(?:(?: and|,)? {NUMBER} {UNIT})?)"
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
PARTS = {"morning": 9, "afternoon": 14, "evening": 18, "night": 20}
HOUR = rf"(?:\d{{1,2}}|{'|'.join(SMALL[1:13])})"
CLOCK = (rf"(?:(?P<noon>noon|midday|midnight)|(?P<past>half|quarter|{NUMBER}(?: minutes?)?) (?P<side>past|to|after|before) (?P<past_hour>{HOUR})(?: ?(?P<past_half>[ap]\.? ?m\b\.?))?"
         rf"|(?P<hour>{HOUR})(?:[:.](?P<minute>\d\d)| (?P<minute_word>{'|'.join([*(f'{t}[- ]five' for t in ('twenty', 'thirty', 'forty', 'fifty')), 'ten', 'fifteen', 'twenty', 'thirty', 'forty', 'fifty'])}))?"
         rf"(?: ?(?P<half>[ap]\.? ?m\b\.?))?(?: o'?clock)?(?: in the (?P<clock_part>morning|afternoon|evening)| at (?P<at_night>night))?)")
DATE = (rf"(?:(?:on )?(?P<month>{'|'.join(MONTHS)}|{'|'.join(m[:3] for m in MONTHS)})\.? (?P<date>\d{{1,2}})(?:st|nd|rd|th)?"
        rf"|(?:on )?(?:the )?(?P<date2>\d{{1,2}})(?:st|nd|rd|th)? (?:of )?(?P<month2>{'|'.join(MONTHS)}))")
DAY = (rf"(?:(?P<today>today|this)(?: (?P<today_part>morning|afternoon|evening))?|(?P<tonight>tonight)|(?P<overmorrow>the day after tomorrow)|(?P<tomorrow>tomorrow)(?: (?P<tomorrow_part>morning|afternoon|evening|night))?"
       rf"|(?:on |this |next |on next )?(?P<weekday>{'|'.join(DAYS)})(?: (?P<weekday_part>morning|afternoon|evening|night))?|{DATE})")
REPEAT = rf"(?:(?:every|each) (?P<every>single day|day|morning|afternoon|evening|night|weekday|workday|{'|'.join(DAYS)})s?|(?P<daily>daily))"
WHEN = re.compile(rf"(?:in (?P<length>{LENGTH})|(?P<length2>{LENGTH}) from now|{REPEAT}(?:,? at {CLOCK})?)", re.IGNORECASE)
WHEN_DAY = re.compile(rf"{DAY}(?:,? (?:at |around )?{CLOCK})?", re.IGNORECASE)
WHEN_CLOCK = re.compile(rf"(?:at |around )?{CLOCK}(?:,? {DAY})?", re.IGNORECASE)
WHEN_CLOCK_REPEAT = re.compile(rf"(?:at |around )?{CLOCK},? {REPEAT}", re.IGNORECASE)


def number(text):
    text = text.lower().strip()
    return float(text) if text[0].isdigit() else NUMBERS[text]


def read_length(text):
    """Seconds in "half an hour", "1 hour and 20 minutes" or "two and a half hours"."""
    text = text.lower().strip()
    if "quarter" in text: return 900
    if re.fullmatch(r"half an hour|(?:a )?half hour", text): return 1800
    if re.fullmatch(r"(?:an? |one )?(?:hour and a half|and a half hours?)", text): return 5400
    half = "and a half" in text
    parts = re.findall(rf"({NUMBER}) ?-?({UNIT})", text.replace("and a half ", ""))
    return round(sum(number(amount) * UNITS[unit[0]] for amount, unit in parts) + (UNITS[parts[-1][1][0]] / 2 if half else 0))


def _clock(found, part, day_given, now):
    """(hour, minute, whether morning or afternoon is only a guess)."""
    if found.get("noon"): return (0 if found["noon"].lower() == "midnight" else 12), 0, False
    hour_text, minute, half = found.get("hour"), 0, found.get("half")
    if found.get("past_hour"):
        hour_text, half = found["past_hour"], found.get("past_half")
        minutes = {"half": 30, "quarter": 15}.get(found["past"].lower()) or number(re.sub(r" minutes?$", "", found["past"], flags=re.IGNORECASE))
        minute = int(minutes) if found["side"].lower() in ("past", "after") else -int(minutes)
    elif found.get("minute"): minute = int(found["minute"])
    elif found.get("minute_word"): minute = NUMBERS[found["minute_word"].lower()]
    hour = int(number(hour_text))
    if hour > 24 or minute > 59: return None
    part = (found.get("clock_part") or found.get("at_night") or part or "").lower()
    if half: hour = hour % 12 + (12 if half.lower().startswith("p") else 0)
    elif hour > 12 or hour == 0 or hour_text.startswith("0"): hour %= 24
    elif part in ("afternoon", "evening", "night"): hour = hour % 12 + (12 if hour != 12 or part == "afternoon" else 0)
    elif part == "morning": hour %= 12
    elif day_given: hour = hour if 7 <= hour <= 12 else hour + 12 # "Tomorrow at 5" is in the afternoon
    else: return hour, minute, True
    return hour, minute, False


def _at(day, hour, minute):
    return day.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=hour, minutes=minute)


def read_time(text, now):
    """Returns (when, repeat) for a time in words, such as "tomorrow at 9" or "every friday at 5 pm", or None.

    repeat is "" or "daily", "weekdays" or a weekday."""
    text = re.sub(r"\s+", " ", text.strip().strip(",").replace("’", "'"))
    match = next((m for pattern in (WHEN, WHEN_CLOCK_REPEAT, WHEN_DAY, WHEN_CLOCK) if (m := pattern.fullmatch(text))), None)
    if not match: return None
    found = {name: value for name, value in match.groupdict().items() if value}
    length = found.get("length") or found.get("length2")
    if length: return now + timedelta(seconds=read_length(length)), ""
    has_clock = "hour" in found or "noon" in found or "past_hour" in found

    every = "day" if "daily" in found else found.get("every", "").lower()
    if every:
        clock = _clock(found, every if every in PARTS else None, True, now) if has_clock else (PARTS.get(every, 9), 0, False)
        if clock is None: return None
        repeat = "weekdays" if every in ("weekday", "workday") else every if every in DAYS else "daily"
        when = _at(now, *clock[:2])
        while when <= now or not _fits(when, repeat): when += timedelta(days=1)
        return when, repeat

    part = found.get("today_part") or found.get("tomorrow_part") or found.get("weekday_part") or ("night" if "tonight" in found else None)
    month = found.get("month") or found.get("month2")
    if "this" == found.get("today", "").lower() and not part: return None
    named_day = "tomorrow" in found or "overmorrow" in found or "weekday" in found or month
    clock = _clock(found, part, named_day, now) if has_clock else (PARTS[part.lower()] if part else 9, 0, False)
    if clock is None: return None
    hour, minute, guess = clock
    if month:
        date = int(found.get("date") or found["date2"])
        number_of_month = [m[:3] for m in MONTHS].index(month.lower()[:3]) + 1
        try: when = _at(now.replace(day=1, month=number_of_month).replace(day=date), hour, minute)
        except ValueError: return None
        if when <= now:
            try: when = when.replace(year=when.year + 1)
            except ValueError: return None # February 29
        return when, ""
    if "overmorrow" in found: return _at(now + timedelta(days=2), hour, minute), ""
    if "tomorrow" in found: return _at(now + timedelta(days=1), hour, minute), ""
    if "weekday" in found:
        when = _at(now + timedelta(days=(DAYS.index(found["weekday"].lower()) - now.weekday()) % 7), hour, minute)
        return when if when > now else when + timedelta(days=7), ""
    if not has_clock and "today" in found and not part: return None # "Today" alone isn't a time
    if not guess:
        when = _at(now, hour, minute)
        if when <= now:
            if "today" in found or "tonight" in found and hour > 5: return None # Already over
            when += timedelta(days=1)
        elif "tonight" in found and hour < 5: when += timedelta(days=1)
        return when, ""
    # "At 5" is the next one that people are usually awake for
    choices = [_at(now + timedelta(days=days), hour % 12 + half, minute) for days in (0, 1) for half in (0, 12)]
    choices = [when for when in choices if when > now and (when - now < timedelta(hours=3) or 7 <= when.hour <= 23)]
    if "today" in found: choices = [when for when in choices if when.date() == now.date()]
    return (min(choices), "") if choices else None


def _fits(when, repeat):
    return repeat == "daily" or repeat == "weekdays" and when.weekday() < 5 or repeat in DAYS and when.weekday() == DAYS.index(repeat)


def next_time(when, repeat, now):
    """The first time after now that a repeating reminder comes."""
    while when <= now or not _fits(when, repeat): when += timedelta(days=1)
    return when


def split_time(text, now):
    """("call mom", when, repeat) from "call mom tomorrow at 5" or "tomorrow at 5 to call mom". when is None without a time."""
    words = text.strip().split()
    for i in range(1, len(words)): # The longest time at the end
        time = read_time(" ".join(words[i:]), now)
        # "Buy 2" isn't a time: a plain number needs "at"
        if time and not re.fullmatch(rf"{HOUR}(?: \w+)?", " ".join(words[i:]), re.IGNORECASE): return " ".join(words[:i]).rstrip(","), *time
    for i in range(len(words) - 1, 0, -1): # Or at the start
        time = read_time(" ".join(words[:i]), now)
        if time and words[i - 1].lower() not in ("a", "an"):
            rest = " ".join(words[i:])
            return re.sub(r"^(?:to|that|about)\s+", "", rest, flags=re.IGNORECASE), *time
    return text.strip(), None, ""


def clock_text(when):
    return f"{when.hour % 12 or 12}:{when.minute:02} {'AM' if when.hour < 12 else 'PM'}"


def time_text(when, now, repeat=""):
    """"at 5:00 PM", "tomorrow at 9:00 AM" or "every Friday at 5:00 PM"."""
    clock = clock_text(when)
    if repeat: return f"every {'day' if repeat == 'daily' else 'weekday' if repeat == 'weekdays' else repeat.capitalize()} at {clock}"
    days = (when.date() - now.date()).days
    if days == 0: return f"at {clock}"
    if days == 1: return f"tomorrow at {clock}"
    if 1 < days < 7: return f"on {when:%A} at {clock}"
    return f"on {when:%B} {when.day} at {clock}"


def length_text(seconds):
    """"25 minutes" or "1 hour and 30 minutes"."""
    seconds = round(seconds)
    if seconds >= 60 and seconds % 60: seconds = round(seconds / 60) * 60
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, seconds = divmod(rest, 60)
    parts = [f"{amount} {name}{'' if amount == 1 else 's'}" for amount, name in ((days, "day"), (hours, "hour"), (minutes, "minute"), (seconds, "second")) if amount]
    return " and ".join(parts[:2]) or "0 seconds"


# --- What the user can say ---

LIST = r"(?:(?:my|the|your|our) )?(?:(?:to[- ]?do|task|todo|shopping|grocery)s?(?: list)?|list|tasks)"
ADD = [rf"(?:add|put|write|write down|note) (?P<items>.+?) (?:to|on|onto|in|into|down on) {LIST}",
       rf"(?:add|put) (?:to|on) {LIST}[:,]? (?P<items>.+)",
       r"(?:(?:add|make|create) )?(?:an? |another )?(?:new )?(?:to[- ]?do|task)(?: item)?(?: ?[:,] ?| to | called | for me to )(?P<items>.+)"]
SHOW = (rf"(?:(?:what's|what is|whats|what do i have|is there anything|anything|what's left|what is left) (?:still )?(?:on|in) {LIST}(?: (?:for )?today)?|(?:show|read|tell|give|open|check|see|list)(?: me)?(?: out)? {LIST}"
        rf"|(?:my )?(?:to[- ]?do(?:s| list)|task list|tasks)|what (?:else )?(?:do i (?:still )?(?:have|need) to|must i|have i got to) do(?: today| next)?|what(?:'s| is) left to do|what are my (?:to[- ]?dos|tasks))")
PICK = r"(?:(?:number|item|task|to[- ]?do|no\.?|#) ?)"
DONE = [rf"(?:check|cross|tick|mark) (?:off )?(?P<item>.+?)(?: off| as (?:done|finished|complete[d]?)| done| complete)(?: (?:of|on|from) {LIST})?",
        rf"(?:check|cross|tick) off (?P<item>.+?)(?: (?:of|on|from|off) {LIST})?",
        rf"(?:check|cross|tick) (?P<item>.+?) off (?:of )?{LIST}",
        r"(?:i(?:'m| am) |i(?:'ve| have) )?(?:just )?(?:all )?(?:done|finished)(?: with)? (?P<item>.+)",
        r"i(?:'ve| have)? (?:just |already )?(?:did|done|finished|completed) (?P<item>.+)",
        r"(?P<item>.+?) (?:is|are) (?:all )?(?:done|finished|complete|completed)"]
REMOVE = [rf"(?:remove|delete|take|drop|erase|scratch) (?P<item>.+?) (?:from|off|off of|on) {LIST}",
          rf"(?:remove|delete|drop|erase|scratch) (?P<item>{PICK}(?:\d+|{'|'.join(SMALL[1:])}))"]
CLEAR = rf"(?:clear|empty|delete|erase|wipe) (?:out )?(?:everything (?:on|from) |all (?:of )?)?{LIST}|remove everything from {LIST}|(?:delete|remove|clear) all (?:my )?(?:to[- ]?dos|tasks)"

REMIND = r"remind me(?: again)?(?:,)? (?P<rest>.+)|(?:set|make|create|add) (?:a |another )?reminder(?:,)? (?P<rest2>.+)"
TIMER = [rf"(?:(?:set|start|make) )?(?:a |the |another )?(?P<length>{LENGTH}) timer(?: (?:for|called) (?:my |the )?(?P<what>.+))?",
         rf"(?:set|start|make) (?:a |the |another )?timer (?:for|to|of) (?P<length>{LENGTH})(?: (?:for|called) (?:my |the )?(?P<what>.+))?",
         rf"timer(?: for)? (?P<length>{LENGTH})(?: (?:for|called) (?:my |the )?(?P<what>.+))?"]
ALARM = r"(?:set|make|create) (?:an? |the )?alarm (?:for|at) (?P<when>.+)|wake me(?: up)? (?P<when2>(?:at|in|tomorrow) .+)"
SHOW_REMINDERS = (r"(?:(?:what|which|do i have any|are there any|show me|show|list|tell me|what are|read)(?: me)? )?(?:my |the |all my |all )?(?:reminders?|timers?|alarms?)(?: (?:do i have|are (?:there|set|on|running)|did i set))?(?: (?:today|tomorrow|left|set))?"
                  r"|how (?:much|long)(?: time)?(?: is| do i have)? left(?: on (?:the|my) timer)?|how long (?:is|until) (?:left on )?(?:the|my) timer")
CANCEL = r"(?:cancel|delete|remove|stop|forget|clear|turn off) (?P<all>all )?(?:of )?(?:my |the |that |every |this |last )?(?P<kind>reminder|timer|alarm)(?P<many>s)?(?: (?:to|for|about|at) (?P<which>.+))?"
SNOOZE = rf"(?:snooze|remind me (?:again|later)|not now)(?: (?:for|in) (?P<length>{LENGTH}))?|(?:later|in) ?(?P<length2>{LENGTH})"

YES = re.compile(r"(?:yes|yeah|yep|yup|sure|do it|go ahead|please do|yes please|ok|okay|confirm|i did)(?:[\s,].*)?", re.IGNORECASE)
NO = re.compile(r"(?:no|nope|nah|not yet|never ?mind|cancel|forget it|stop|skip(?: it)?|don't)(?:[\s,].*)?", re.IGNORECASE)


def _match(patterns, text):
    return next((m for pattern in ([patterns] if isinstance(patterns, str) else patterns) if (m := re.fullmatch(pattern, text, re.IGNORECASE))), None)


def _words(text):
    return {re.sub(r"(?:ing|es|s|ed)$", "", w) for w in re.findall(r"[a-z0-9]+", text.lower())} - {"the", "a", "an", "my", "to", "of", "for", "with", "that", "it", "and", ""}


def split_items(text):
    """"milk, eggs and bread" as three to-dos. "Call mom and dad" stays one."""
    text = text.strip().strip("\"'").strip()
    if "," not in text: return [text] if text else []
    parts = [part.strip() for part in re.split(r",\s*(?:and\s+)?", text)]
    last = re.split(r"\s+and\s+", parts[-1])
    if len(parts[-1].split()) <= 5: parts[-1:] = last # "eggs and bread"
    return [part for part in parts if part] if all(len(part.split()) <= 6 for part in parts) else [text]


class Answer:
    """What Digit says and does. shown is only shown in the chat, not spoken."""

    def __init__(self, text, emotion="neutral", shown="", move="", celebrates=False, closes=False):
        self.text, self.emotion, self.shown, self.move = text, emotion, shown, move # move is an animation
        self.celebrates, self.closes = celebrates, closes # Confetti, and whether the chat goes away by itself


class Planner:
    """The list and the reminders. save is main.py's save_json(), and clock gives the time now."""

    KEPT_FOCUS_DAYS = 30

    def __init__(self, save, clock=datetime.now, path=FILE):
        self.save_file, self.clock, self.path = save, clock, path
        self.todos = [] # {"text", "added"}
        self.reminders = [] # {"when", "text", "repeat", "timer"}, soonest first
        self.focus_minutes = {} # Date: minutes of focus that day
        self.focus = None # A session that isn't over, for focus.py
        self.rundown_day = "" # When the last rundown came by itself
        self.done_today = [0, ""] # How many to-dos, on which date
        self.pending = None # (what Digit asked, details, when)
        self.shown_list = False # Whether "number 2" is about the list
        self.last_rung = None # For "snooze"
        self.changed = lambda: None # assistant.py sets its timer
        self.load()

    def load(self):
        if not os.path.exists(self.path): return
        try:
            with open(self.path, encoding="utf-8") as f: saved = json.load(f)
            self.todos = [{"text": str(t["text"]), "added": t.get("added", "")} for t in saved.get("todos", [])]
            self.reminders = sorted(({"when": float(r["when"]), "text": str(r["text"]), "repeat": r.get("repeat", ""), "timer": bool(r.get("timer"))} for r in saved.get("reminders", [])), key=lambda r: r["when"])
            self.focus_minutes = {str(day): int(minutes) for day, minutes in saved.get("focus_minutes", {}).items()}
            self.focus, self.rundown_day = saved.get("focus"), saved.get("rundown_day", "")
            self.done_today = list(saved.get("done_today", [0, ""]))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Planner Load Error: {e}")
            try: os.replace(self.path, f"{self.path}.broken") # Rather than write over a list that may be saved by hand
            except OSError: pass

    def save(self):
        """Returns whether it worked."""
        try:
            self.save_file(self.path, {"todos": self.todos, "reminders": self.reminders, "focus_minutes": self.focus_minutes, "focus": self.focus,
                                       "rundown_day": self.rundown_day, "done_today": self.done_today})
            return True
        except OSError as e:
            print(f"Planner Save Error: {e}")
            return False

    # --- Reminders ---

    def remind(self, when, text, repeat="", timer=False):
        self.reminders = sorted([*self.reminders, {"when": when.timestamp(), "text": text, "repeat": repeat, "timer": timer}], key=lambda r: r["when"])
        self.save()
        self.changed()

    def take_due(self):
        """Returns the reminders whose time has come, and plans the next time of repeating ones."""
        now = self.clock()
        due = [r for r in self.reminders if r["when"] <= now.timestamp()]
        if not due: return []
        for reminder in due:
            self.reminders.remove(reminder)
            if reminder["repeat"]:
                when = next_time(datetime.fromtimestamp(reminder["when"]), reminder["repeat"], now)
                self.reminders.append({**reminder, "when": when.timestamp()})
        self.reminders.sort(key=lambda r: r["when"])
        self.last_rung = due[-1]
        self.save()
        return due

    def due_today(self):
        now = self.clock()
        return [r for r in self.reminders if datetime.fromtimestamp(r["when"]).date() == now.date()]

    def describe_reminder(self, reminder):
        now, when = self.clock(), datetime.fromtimestamp(reminder["when"])
        what = reminder["text"] or ("Timer" if reminder["timer"] else "Reminder")
        if reminder["timer"]: return f"{what}: {length_text(max(1, reminder['when'] - now.timestamp()))} left"
        return f"{what}, {time_text(when, now, reminder['repeat'])}"

    # --- The list ---

    def list_text(self):
        return "\n".join(f"{i}. {todo['text']}" for i, todo in enumerate(self.todos, 1))

    def find_todo(self, text):
        """The to-do that the words mean: its number or enough of its words. None if none or several fit."""
        text = text.strip().strip("\"'")
        picked = re.fullmatch(rf"(?:the )?(?:{PICK}(\d+|{'|'.join(SMALL[1:])})|(first|last)(?: one| item| task)?)", text, re.IGNORECASE)
        if picked:
            if picked[2]: index = 0 if picked[2].lower() == "first" else len(self.todos) - 1
            else: index = int(number(picked[1])) - 1
            return self.todos[index] if 0 <= index < len(self.todos) else None
        same = [todo for todo in self.todos if todo["text"].lower() == text.lower()]
        if same: return same[0]
        said = _words(text)
        fits = [todo for todo in self.todos if said and (said <= _words(todo["text"]) or _words(todo["text"]) and _words(todo["text"]) <= said)]
        return fits[0] if len(fits) == 1 else None

    def finish(self, todo):
        self.todos.remove(todo)
        today = self.clock().date().isoformat()
        self.done_today = [self.done_today[0] + 1 if self.done_today[1] == today else 1, today]
        self.save()
        left = len(self.todos)
        if not left: return Answer(f"Done: {todo['text']}. And that was the last one! Your list is empty.", "happy", celebrates=True)
        return Answer(f"Done: {todo['text']}. {left} more to go." if left > 1 else f"Done: {todo['text']}. Only one left: {self.todos[0]['text']}.", "happy", move="cheer")

    def add(self, items):
        known = {todo["text"].lower() for todo in self.todos}
        new = [item for item in dict.fromkeys(item[:1].upper() + item[1:200] for item in items) if item.lower() not in known]
        if not new: return Answer("That's already on your list. I checked twice.", "happy", move="nod")
        added = self.clock().date().isoformat()
        self.todos += [{"text": item, "added": added} for item in new]
        if not self.save(): return Answer("I added it, but I couldn't save your list. Is the disk full?", "surprised")
        what = new[0] if len(new) == 1 else f"{len(new)} things"
        count = f" That makes {len(self.todos)}." if len(self.todos) > len(new) else ""
        return Answer(f"Added to your list: {what}.{count}", "happy", move="nod")

    def show(self):
        if not self.todos: return Answer("Your to-do list is empty. Say \"add\", the thing, and \"to my list\". Or enjoy the silence.", "happy")
        self.shown_list = True
        return Answer("Just one thing on your list." if len(self.todos) == 1 else f"You have {len(self.todos)} things on your list.", "neutral", shown=self.list_text())

    # --- Talking ---

    def answer(self, text, pet_name):
        """Answers a message about the list, reminders or timers, or returns None if it is about something else."""
        original, now = text, self.clock()
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        text = re.sub(r"^(?:i (?:want|need) you to|i'd like you to|go ahead and|also|and|then)\s+", "", text, flags=re.IGNORECASE)
        pending, self.pending = self.pending, None
        shown_list, self.shown_list = self.shown_list, False
        if pending and (now - pending[2]).total_seconds() < PENDING_SECONDS:
            answer = self._answer_pending(pending[0], pending[1], text, now)
            if answer: return answer

        if original.rstrip().endswith("?") and re.match(r"(?:did|do|does|have|should|are|is)\b(?! (?:i have any|there any))", text, re.IGNORECASE): return None

        match = _match(ADD, text)
        if match:
            items = split_items(match["items"])
            if items and not re.fullmatch(r"(?:this|that|it|what i copied|the copied text)", items[0], re.IGNORECASE): return self.add(items)
        if _match(SHOW, text): return self.show()
        if _match(CLEAR, text):
            if not self.todos: return Answer("It's already empty. Easiest job today.", "happy")
            self.pending = ("clear", None, now)
            return Answer(f"Really clear the whole list, all {len(self.todos)}?" if len(self.todos) > 1 else "Really clear your list?", "surprised")
        for patterns, act in ((REMOVE, "remove"), (DONE, "done")):
            for pattern in patterns:
                match = _match(pattern, text)
                if not match: continue
                todo = self.find_todo(match["item"])
                if todo and act == "done": return self.finish(todo)
                if todo:
                    self.todos.remove(todo)
                    self.save()
                    return Answer(f"Gone: {todo['text']}.", "neutral", move="nod")
                if act == "remove" and re.search(rf"{LIST}$", text, re.IGNORECASE) or shown_list and re.match(PICK, match["item"], re.IGNORECASE):
                    return Answer("I can't find that one on your list. Use its number?" if self.todos else "Your list is empty.", "neutral", shown=self.list_text())

        for pattern in TIMER:
            match = _match(pattern, text)
            if match:
                seconds = read_length(match["length"])
                if seconds < 1: return None
                what = match["what"] or ""
                self.remind(now + timedelta(seconds=seconds), what[:1].upper() + what[1:], timer=True)
                return Answer(f"{length_text(seconds).capitalize()}, starting now!", "happy", move="nod")
        match = _match(ALARM, text)
        if match:
            time = read_time(match["when"] or match["when2"], now)
            if not time: return Answer("For when? Try \"set an alarm for 7 AM\".")
            self.remind(time[0], "Wake up! This is your alarm.", time[1])
            return Answer(f"Alarm set {time_text(time[0], now, time[1])}. It only works while this computer is awake.", "happy", move="nod")

        match = _match(CANCEL, text)
        if match: return self._cancel(match, now)
        match = _match(SNOOZE, text)
        if match and self.last_rung and (now.timestamp() - self.last_rung["when"] < 1800 or re.match("snooze|remind", text, re.IGNORECASE)):
            seconds = read_length(match["length"] or match["length2"]) if match["length"] or match["length2"] else 600
            self.remind(now + timedelta(seconds=seconds), self.last_rung["text"], timer=self.last_rung["timer"])
            return Answer(f"Okay, again in {length_text(seconds)}.", "relaxed", move="nod")
        if _match(SHOW_REMINDERS, text):
            timers = [r for r in self.reminders if r["timer"]] if re.search(r"\btimer", text, re.IGNORECASE) else []
            shown = timers or self.reminders
            if not shown: return Answer("No reminders. Nothing is chasing you.", "relaxed")
            if len(shown) == 1: return Answer(f"{self.describe_reminder(shown[0])}.")
            return Answer(f"You have {len(shown)} {'timers' if timers else 'reminders'}.", shown="\n".join(f"⏰ {self.describe_reminder(r)}" for r in shown))

        match = _match(REMIND, text)
        if match: return self._remind_about(match["rest"] or match["rest2"], now)
        return None

    def _answer_pending(self, asked, details, text, now):
        if asked == "clear":
            if not YES.fullmatch(text): return Answer("Okay, it stays.", "relaxed") if NO.fullmatch(text) else None
            self.todos = []
            self.save()
            return Answer("All gone. A fresh start!", "happy", move="nod")
        if asked == "cancel all":
            if not YES.fullmatch(text): return Answer("Okay, they stay.", "relaxed") if NO.fullmatch(text) else None
            self.reminders = []
            self.save()
            self.changed()
            return Answer("All cancelled.", "neutral", move="nod")
        if asked == "when":
            if NO.fullmatch(text): return Answer("Okay, no reminder.", "relaxed")
            time = read_time(text, now) or read_time(f"in {text}", now)
            if time: return self._remind(details, *time, now)
        if asked == "finished":
            todo = next((todo for todo in self.todos if todo["text"] == details), None)
            if YES.fullmatch(text) and todo: return self.finish(todo)
            if NO.fullmatch(text): return Answer("No problem, it stays on your list. Say \"focus\" to go again.", "relaxed")
        return None

    def _remind_about(self, rest, now):
        if re.match(r"(?:who|what|where|when|why|how|which)\b", rest, re.IGNORECASE): return None # "Remind me what I said"
        task, when, repeat = split_time(rest, now)
        if when is None and read_time(rest, now):
            when, repeat = read_time(rest, now)
            task = "" # "Remind me at 5"
        task = re.sub(r"^(?:to|that|about|for)\s+(?=\S)", "", task, flags=re.IGNORECASE).strip()
        task = task[:1].upper() + task[1:]
        if when is None:
            self.pending = ("when", task, now)
            return Answer("Sure, when? Say something like \"in 20 minutes\" or \"tomorrow at 9\".")
        return self._remind(task, when, repeat, now)

    def _remind(self, task, when, repeat, now):
        if when <= now: return Answer("That time is already over, and my time machine is in the shop.", "surprised")
        self.remind(when, task or "You asked me to remind you.", repeat)
        soon = not repeat and (when - now).total_seconds() < 5400
        return Answer(f"Got it, I'll remind you {'in ' + length_text((when - now).total_seconds()) if soon else time_text(when, now, repeat)}.", "happy", move="nod")

    def _cancel(self, match, now):
        timers = match["kind"].lower() == "timer"
        fits = [r for r in self.reminders if r["timer"] == timers] or self.reminders
        if match["which"]:
            said = _words(match["which"])
            time = read_time(match["which"], now) or read_time(f"at {match['which']}", now)
            fits = [r for r in fits if said and said <= _words(r["text"]) or time and abs(r["when"] - time[0].timestamp()) < 60]
        if not fits: return Answer(f"I don't have a {match['kind'].lower()} like that.")
        if len(fits) > 1 and (match["all"] or match["many"]):
            if len(fits) == len(self.reminders):
                self.pending = ("cancel all", None, now)
                return Answer(f"Cancel all {len(fits)}?", "surprised", shown="\n".join(f"⏰ {self.describe_reminder(r)}" for r in fits))
            self.reminders = [r for r in self.reminders if r not in fits]
        elif len(fits) > 1:
            return Answer("Which one? Say \"cancel the reminder about\" and a word from it, or \"cancel all reminders\".", shown="\n".join(f"⏰ {self.describe_reminder(r)}" for r in fits))
        else: self.reminders.remove(fits[0])
        self.save()
        self.changed()
        return Answer("Cancelled." if len(fits) > 1 or not fits[0]["text"] else f"Cancelled: {fits[0]['text']}", "neutral", move="nod")
