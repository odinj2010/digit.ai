"""Digit writes small programs and tries them in its playground.

find() understands what the user says about it. Coder lets the chat model write a program, runs it in the sealed
room (code_room.py) and lets the model repair it, a few times. Playground (as pet.playground) connects that to the
chat, saves what works, and remembers it as an example for the next program.

Digit only says what really happened: whether it ran and what came out are measured, never the model's words.
A program never runs outside the room. See "The playground" in GEMINI.md.
"""
import html
import json
import os
import re
import threading
import time
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QObject, QStandardPaths, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QTextCursor

import commands
import library
import pc_tasks
import startup

FOLDER = "Digit's playground" # In the user's documents
NOTEBOOK = "playground.json" # In the folder of the user's data: programs that worked
MOST_KEPT = 200
TRIES = 4
FRESH_SECONDS = 1800 # How long "it" can mean the last program
SIMILAR, FROM_BOOKS = 0.45, 0.55 # How well an example has to fit, 0 to 1. A book is seldom about the same thing

RULES = """You write small, correct Python 3 programs. Rules:
- Reply with one complete program in a ```python block, and nothing else.
- Its first line is a comment with a short name, such as "# Dice roller".
- Use only Python's standard library. No windows, no graphics, no turtle, no internet, no files.
- Do not use input(), unless the user asks for a program that asks them something. Use example values instead.
- Print the result, so that something useful can be seen. The program ends by itself.
- Keep it short and simple. Do exactly what the user asks."""
IDEAS = ["Roll two dice 1000 times and print a bar chart of the sums made of # characters.", "Print a robot face made of text characters, and below it a greeting from Digit the robot.",
         "Print the first 20 prime numbers, five in each row.", "Print a rocket countdown from 10 to 1, then liftoff and a small rocket made of text characters.",
         "Print a neat multiplication table from 1 to 9.", "Print a pyramid of stars with 7 rows.", "Encode the message HELLO HUMAN as Morse code, print it, and decode it again.",
         "Print the first 15 Fibonacci numbers, each with a bar of # characters as long as the number of its digits."]

# --- What the user says ---

KIND = r"(?:(?:python|computer) )?(?:script|program|programme|code|snippet|app|application|game|tool|calculator|simulation|simulator)"
SMALL = r"(?:(?:a|an|some|the|your|another|one|me|us|new|small|little|tiny|short|simple|quick|basic|cool|fun|neat|random|own|very|really|piece of|bit of|working|real|python) )*"
MAKE = r"(?:write|create|make|code|build|program|generate|develop|put together|come up with)"
LEAD = r"(?:(?:(?:do you think )?(?:you )?(?:can|could|would|will) you|do you think you (?:can|could)|(?:i )?(?:want|need|would like) you to|i'd like you to|please|now|then|go ahead and|try to|and|okay|ok|just|actually|maybe|let's|show me (?:that|how|if) you can|try|also|so) )*"
WRITE = re.compile(rf"{LEAD}{MAKE} (?P<small>{SMALL})(?P<kind>{KIND})(?: in python| with python| using python)?(?P<task>[\s,:]+.+)?", re.IGNORECASE)
WRITE_IN = re.compile(rf"{LEAD}{MAKE} (?P<task>.+?) (?:in|with|using) python(?: code)?", re.IGNORECASE)
CODE_A = re.compile(rf"{LEAD}(?:code|program) (?:me |us |up )*(?P<task>(?:a|an|the|some) .+)", re.IGNORECASE)
USE_PYTHON = re.compile(rf"{LEAD}use python to (?P<task>.+)", re.IGNORECASE)
CAN = re.compile(r"(?:so |hey |and )*(?:do you think you (?:can|could)|can you|could you|are you able to|do you know how to|have you learned (?:how )?to) (?:really |actually |even |now |already )*(?:code|program|(?:write|create|make|do) (?:(?:a|some|small|little|simple|real|python) )*(?:code|programs?|scripts?|python|coding)|use python)(?: (?:in|with) python)?(?: (?:now|yet|already|too|a bit|something|for me|anything))*", re.IGNORECASE)
IT = r"(?:it|that|this|the (?:program|script|code|file|thing|game|app)|your (?:program|script|code))"
AGREE = re.compile(rf"(?:(?:yes|yeah|yep|sure|ok|okay|please|cool|great|alright|go ahead|do it|go for it|let's (?:do it|go|see(?: it)?)|sounds good|why not|absolutely|of course)[\s,.!]*)+|{LEAD}(?:do|write|make|create|code|build|try|run) {IT}(?: (?:now|then|for me|please|yourself))*|(?:let's|show me|i want to) see (?:it|you try|you do it)", re.IGNORECASE)
ON_DESKTOP = re.compile(r"[\s,]*(?:(?:and|then|also|please|so) )*(?:(?:put|save|place|drop|leave|store|copy|move) (?:it |that |the (?:file|script|program|code) |a copy )?)?(?:on|to|onto) (?:my |the )?desktop(?: (?:please|too|for me|as well))*$", re.IGNORECASE)
RUN = re.compile(rf"{LEAD}(?:run|test|try|start|execute|launch|play) {IT}(?: (?:again|once more|now|for me|please|out|yourself))*", re.IGNORECASE)
SHOW = re.compile(rf"{LEAD}(?:show|let me see|give|read|print)(?: me)? (?:{IT}|(?:the|your) (?:source )?code)(?: (?:again|please|for me))*|(?:what does|what's|how does) (?:the|your) (?:code|program|script) (?:look like|say)|(?:can|could|may) i see (?:{IT}|your code)", re.IGNORECASE)
CHANGE = re.compile(rf"{LEAD}(?:(?:change|fix|improve|edit|modify|update|rewrite|adjust|correct) {IT}(?:[\s,]+(?:so that|so|to|and|with|because))?|make {IT}|(?:now )?add)(?P<task> .+)|{LEAD}(?:fix|improve|correct) {IT}(?P<bare>)", re.IGNORECASE)
MADE = re.compile(rf"(?:but |so |and )*(?:did you|have you|you) (?:really |actually |even |just |ever )*(?:never |not |didn't |did not )?(?:make|made|write|written|wrote|create|created|save|saved|do|done|finish|finished|put) (?:{IT})(?: (?:yet|file|already|on (?:my|the) desktop|for me))*|(?:is it|is the (?:program|script|file)) (?:done|ready|finished|there)(?: yet)?", re.IGNORECASE)
WHERE = re.compile(rf"where (?:is|did you (?:put|save)|can i find) {IT}|where's {IT}|where (?:did you|do you) (?:put|save|keep) (?:{IT}|them|your (?:programs|scripts|code))", re.IGNORECASE)
OPEN = re.compile(rf"{LEAD}(?:open|show(?: me)?) (?:up )?(?:your|the|digit's|his|its) (?:code |coding |python )?playground(?: folder)?|(?:open|show me) (?:all )?your (?:programs|scripts)|open {IT}", re.IGNORECASE)
LIST = re.compile(r"(?:what|which) (?:programs|scripts|code|apps) (?:have you|did you) (?:written|write|made|make|coded|code)(?: (?:so far|yet|already))?|what have you (?:coded|programmed)(?: (?:so far|yet|already))?|how many (?:programs|scripts) (?:have you|did you) (?:written|write|made|make)", re.IGNORECASE)
DELETE = re.compile(rf"(?:delete|remove|erase|throw away) {IT}", re.IGNORECASE)
STOP = re.compile(r"(?:please )?(?:stop|cancel|never ?mind|forget it|quit)(?: (?:it|that|coding|programming|writing(?: it)?))?", re.IGNORECASE)
TALKS_OF_CODE = re.compile(r"\b(?:scripts?|programs?|python|code)\b|\bhello world\b", re.IGNORECASE)
OFFERS = re.compile(r"\b(?:let's|let us|i'll|i will|i can|i could|want me to|shall i|should i|how about|we could|let me|a little)\b[^.!?]*\b(?:scripts?|programs?|python|code|hello world|print\w*|\.py)\b", re.IGNORECASE)
NOT_CODE = re.compile(r"\b(?:workout|training|exercise|fitness|diet|tv|television|loyalty|dress|zip|bar|qr|discount|promo|cheat|movie|film|play|theat\w+|speech|card|board|drinking)\s+(?:script|program|code|game|app)|^\s*(?:called|named)?\s*chess\b", re.IGNORECASE)
NEEDS_MORE = re.compile(r"\b(?:website|web ?site|web page|internet|download|e-?mail|discord|bot that|hack|virus|malware|keylogger|ransomware|password (?:cracker|stealer)|delete (?:my|all|the) files|minecraft|roblox)\b", re.IGNORECASE)


def _plain(text, pet_name):
    text = " ".join(text.replace("’", "'").split())
    return commands._strip_politeness(re.sub(r"^(?:well|so|then|no|yes|yeah|okay|ok|now|and|but)[\s,]+(?=\w+ )", "", text, flags=re.IGNORECASE), pet_name)


def find(text, pet_name="Digit", recent=False, last=False, offered=False, talked=False):
    """What the user wants: (kind, task, on the desktop), or None.
    recent: Digit wrote a program lately. last: Digit's last message was about it. offered: it was an offer of the chat model
    to write one. talked: the last few messages were about code."""
    said = _plain(text, pet_name)
    rest = ON_DESKTOP.sub("", said)
    desktop = rest != said
    rest = commands._strip_politeness(rest, pet_name).strip(" ,")
    if desktop and (not rest or re.fullmatch(r"(?:(?:can|could) you|now|please|and|then|just|ok|okay)", rest, re.IGNORECASE)): return ("copy", "", True) if recent else None
    match = lambda pattern: pattern.fullmatch(rest)
    if match(OPEN) and (recent or "playground" in rest.lower() or not re.search(r"\bopen (?:it|that|this|the)\b", rest, re.IGNORECASE)):
        return ("open", "", False) if "playground" in rest.lower() or re.search(r"programs|scripts", rest, re.IGNORECASE) or last else None
    if match(LIST): return "list", "", False
    asked = re.sub(rf"^(?:(?:hey|hi|ok|okay)[\s,]+)?{re.escape(pet_name)}\b[\s,]*", "", " ".join(text.replace("’", "'").split()).rstrip(" .!?"), flags=re.IGNORECASE)
    if CAN.fullmatch(ON_DESKTOP.sub("", asked)): return "idea", "", desktop # Before "can you" is gone
    if recent:
        if match(MADE): return "made", "", desktop
        if match(WHERE): return "where", "", False
        if match(SHOW): return ("show", "", False) if last or "code" in rest.lower() or "program" in rest.lower() or "script" in rest.lower() else None
        named = re.search(r"\b(?:program|script|code)\b", rest, re.IGNORECASE)
        if (last or named) and match(RUN): return "run", "", False
        if (last or named) and match(DELETE): return "delete", "", False
        if (last or named) and (found := match(CHANGE)) and not pc_tasks.find(rest, pet_name): return "change", (found["task"] or "").strip(), desktop
    for pattern in (WRITE_IN, USE_PYTHON, WRITE, CODE_A):
        if not (found := match(pattern)): continue
        parts = found.groupdict()
        task, kind = (parts["task"] or "").strip(" ,:"), (parts.get("kind") or "").lower()
        if NOT_CODE.search(rest): return None
        # "Make a game" may be about the games, and "make an app" is more than Digit can do, so those need Python or a task
        is_clear = pattern is not WRITE or re.search(r"script|program|code|snippet|python", rest, re.IGNORECASE) or bool(task) and re.match(r"(?:that|which|to|for|where|with|in|using|and)\b", task, re.IGNORECASE)
        if not is_clear: return None
        if pattern is WRITE and kind == "code" and re.match(r"\s*(?:name|word|for (?:the|my) (?:door|safe|lock|gate))", task, re.IGNORECASE): return None
        if pattern is WRITE and not task and not re.fullmatch(rf"(?:{KIND.replace('(?:(?:python|computer) )?', '')})", kind.split()[-1]): return None
        if re.fullmatch(r"(?:now|for me|please|yourself|again|yet|too)*", task, re.IGNORECASE): task = ""
        if not task and kind.split()[-1:] and kind.split()[-1] in ("calculator", "game", "simulation", "simulator", "tool"): task = kind
        if task and pattern is WRITE and kind.split()[-1] in ("calculator", "game", "simulation", "simulator", "tool"): task = f"{parts['small'].strip()} {kind} {task}".strip()
        return ("write", task, desktop) if task else ("talked" if talked and re.search(r"\b(?:the|it|that)\b", rest, re.IGNORECASE) else "idea", "", desktop)
    if (offered or talked and desktop) and match(AGREE): return "talked", "", desktop
    if talked and not recent and re.fullmatch(rf"{LEAD}(?:write|create|code) it", rest, re.IGNORECASE): return "talked", "", desktop
    return None


# --- Writing and trying ---

def code_of(answer):
    """The program in the model's answer."""
    block = re.search(r"```[ \t]*(?:python|py)?[^\n]*\n(.*?)(?:```|\Z)", answer, re.DOTALL | re.IGNORECASE)
    return (block[1] if block else answer).strip("\n").rstrip()


def name_of(code, task=""):
    """A short name for the program, such as "Dice roller"."""
    first = re.match(r"\s*#+\s*(?:name|title|program|file(?:name)?)?\s*[:=]?\s*(.+)", code, re.IGNORECASE)
    name = re.sub(r"\.py\b", "", first[1] if first else "")
    name = " ".join(re.findall(r"[A-Za-z0-9]+", name))
    if not 2 < len(name) <= 48: name = " ".join([w for w in re.findall(r"[A-Za-z0-9]+", task) if w.lower() not in library.SMALL_WORDS][:4])
    return name[:48].strip() or "Program"


def file_name(name):
    name = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "program"
    return f"my_{name}" if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name) else name


def save(folder, name, code):
    """Writes a new file, and never over another one. Returns its path."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(1, 1000):
        path = folder / f"{file_name(name)}{f'_{number}' if number > 1 else ''}.py"
        try:
            with open(path, "x", encoding="utf-8", newline="\n") as f: f.write(code.rstrip() + "\n")
            return path
        except FileExistsError: continue
    raise OSError("too many files with that name")


def what_went_wrong(error):
    """The last line of a traceback, as "NameError: name 'x' is not defined", and the line of the program."""
    lines = [line for line in error.strip().split("\n") if line.strip()]
    where = re.findall(r'File "program\.py", line (\d+)', error)
    return (lines[-1].strip() if lines else "an unknown error")[:200], int(where[-1]) if where else 0


class Notebook:
    """The programs that worked, newest last. Examples for the next one come from here and from the books."""

    def __init__(self, save_json, embed, shelf=None, path=NOTEBOOK):
        self.save_json, self.embed, self.shelf, self.path = save_json, embed, shelf, path
        self.vectors = {}
        try: self.programs = [p for p in json.loads(Path(path).read_text(encoding="utf-8")) if isinstance(p, dict) and p.get("code")]
        except (OSError, ValueError): self.programs = []

    def add(self, name, task, code, path, out):
        self.programs = [p for p in self.programs if p["code"] != code][-MOST_KEPT + 1:] + [dict(name=name, task=task, code=code, path=str(path), out=out[:2000], when=time.time())]
        try: self.save_json(self.path, self.programs)
        except OSError as e: print(f"Notebook Save Error: {e}")

    def _vector(self, text):
        if text not in self.vectors:
            vector = np.asarray(self.embed([text])[0], np.float32)
            self.vectors[text] = vector / (np.linalg.norm(vector) + 1e-9)
        return self.vectors[text]

    def examples(self, task):
        """The most similar program of its own, and the best example from a book: [(where from, what it does, code)]. In a thread."""
        found = []
        try:
            mine, wanted = [(p["task"] or p["name"], p["code"]) for p in self.programs if len(p["code"]) < 2500], self._vector(task[:300])
            books = [(f"{e['about']} {e['code'][:150]}", e["code"], book.title) for book in (self.shelf.books if self.shelf else []) for e in self.shelf.examples(book)][:600]
            if mine:
                fit, about, code = max((float(self._vector(about[:300]) @ wanted), about, code) for about, code in mine)
                if fit > SIMILAR: found.append(("you wrote before and that worked", about, code))
            if books:
                fit, about, code, title = max((float(self._vector(about[:300]) @ wanted), about, code, title) for about, code, title in books)
                if fit > FROM_BOOKS: found.append((f"from the book \"{title}\"", about[:120], code))
        except Exception as e: print(f"Playground: no examples ({type(e).__name__}: {e})") # It can write without them
        return found


class Coder(QThread):
    """Writes a program, tries it and repairs it."""
    wants_run = pyqtSignal(str) # The room is in the window's thread
    finished_work = pyqtSignal(dict)

    def __init__(self, task, model, notebook, before="", talk=(), only_run=""):
        """before: the program to change. talk: the last messages, if the task is in them. only_run: runs this instead."""
        super().__init__()
        self.task, self.model, self.notebook = task, model, notebook
        self.before, self.talk, self.only_run = before, talk, only_run
        self.wants_stop = False
        self.answered, self.result = threading.Event(), None
        self.used = []

    def got(self, result):
        self.result = result
        self.answered.set()

    def try_out(self, code):
        self.answered.clear()
        self.wants_run.emit(code)
        while not self.answered.wait(0.2):
            if self.wants_stop: return {"kind": "stopped", "out": "", "error": ""}
        return self.result

    def run(self):
        try: found = {"code": self.only_run, "tries": 1, **self.try_out(self.only_run)} if self.only_run else self.work()
        except Exception as e:
            print(f"Playground Error: {type(e).__name__}: {e}")
            found = {"kind": "no model", "code": "", "out": "", "error": str(e), "tries": 0}
        self.finished_work.emit({"used": self.used, "mistakes": [], **found})

    def write(self, messages, temperature):
        response = startup.chat(model=self.model, messages=messages, think=False, options={"temperature": temperature, "top_p": 0.9, "num_predict": 1000})
        return code_of(response["message"]["content"])

    def request(self):
        if self.before: return f"Here is my program:\n```python\n{self.before}\n```\nChange it like this: {self.task or 'find what is wrong with it and fix it'}. Reply with the whole new program."
        if self.talk: return "This is what we talked about:\n" + "\n".join(self.talk) + "\n\nNow write that program."
        return f"Write a Python program: {self.task}"

    def work(self):
        examples = "" if self.before else "".join(f"\n\nHere is an example {source} ({about}):\n```python\n{code}\n```" for source, about, code in self.notebook.examples(self.task or " ".join(self.talk)))
        if examples:
            self.used = re.findall(r"Here is an example (you wrote before|from the book \"[^\"]+\")", examples)
            examples += "\n\nUse the examples only if they help."
        start = [{"role": "system", "content": RULES + examples}, {"role": "user", "content": self.request()}]
        messages, mistakes, seen, best = start, [], set(), None
        for attempt in range(TRIES):
            code = self.write(messages, 0.2 + 0.2 * attempt)
            if self.wants_stop: return {"kind": "stopped", "code": "", "out": "", "error": "", "tries": attempt + 1}
            result = self.try_out(code) if code else {"kind": "error", "out": "", "error": "There was no program"}
            best = {"code": code, "tries": attempt + 1, "mistakes": mistakes, **result}
            if result["kind"] in ("stopped", "no room", "typing"): return best
            if result["kind"] == "ok" and result["out"].strip(): return best
            problem, line = what_went_wrong(result["error"]) if result["kind"] == "error" else ("It never ended", 0) if result["kind"] == "too long" else ("It printed nothing", 0)
            mistakes = mistakes + [problem]
            hint = f"I ran it, and this went wrong: {problem}" + (f" (line {line}: {code.splitlines()[line - 1].strip()})" if 0 < line <= len(code.splitlines()) else "")
            # The same program again means that the model is stuck, so it starts over
            messages = start if code in seen or not code else [*start, {"role": "assistant", "content": f"```python\n{code}\n```"}, {"role": "user", "content": f"{hint}. Fix it, and reply with the whole program."}]
            seen.add(code)
        return {**best, "kind": "failed", "mistakes": mistakes}


# --- In the chat ---

BUSY = {"write": "Ooh, coding! Give me a moment to write it and try it out.", "change": "Okay, I'll change it and try it out.", "run": "Running it in my playground...",
        "idea": "Let me show you. I'll write something small and try it out.", "talked": "On it. This time for real. I'll write it and try it out."}


class Playground(QObject):
    """As pet.playground."""

    def __init__(self, pet, save_json, start_thread):
        super().__init__(pet)
        self.pet, self.start_thread = pet, start_thread
        shelf = pet.chat_bubble.core.library
        self.notebook = Notebook(save_json, shelf.embed, shelf)
        self.room = self.coder = None
        self.last, self.last_at, self.said_last = None, 0.0, "" # The last program: dict(name, task, code, path, out)
        self.ideas = []
        self.desktop = False

    @property
    def chat(self): return self.pet.chat_bubble

    @property
    def is_busy(self): return self.coder is not None and self.coder.isRunning()

    @property
    def folder(self): return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)) / FOLDER

    @property
    def desktop_folder(self): return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation))

    def answer(self, text):
        """Handles a message about writing programs. Returns whether it was one."""
        name, history = self.pet.config.get("pet_name", "Digit"), self.chat.chat_history
        if self.is_busy and STOP.fullmatch(_plain(text, name)):
            self.coder.wants_stop = True
            return self.reply(text, "Okay, I stopped. Nothing was saved.", "neutral")
        said = next((m for m in reversed(history) if m["role"] == "assistant" and not m.get("remark")), {})
        words = said.get("content", "")
        lately = " ".join(m["content"] for m in history[-6:])
        found = find(text, name, recent=bool(self.last) and time.monotonic() - self.last_at < FRESH_SECONDS, last=bool(self.said_last) and words == self.said_last,
                     offered=bool(said.get("model")) and bool(OFFERS.search(words)), talked=bool(TALKS_OF_CODE.search(lately)))
        if not found: return False
        kind, task, desktop = found
        last = self.last
        if self.is_busy: return self.reply(text, "One moment, I'm still working on the last program.", "neutral")
        if kind == "open":
            self.folder.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder)))
            return self.reply(text, "Here's my playground. Everything in there is my own work!")
        if kind == "list":
            count = len(self.notebook.programs)
            if not count: return self.reply(text, "None that worked yet. Say \"write a program that rolls dice\", and I'll try.", "neutral")
            names = ", ".join(p["name"] for p in self.notebook.programs[-5:])
            return self.reply(text, f"{count} program{'s' if count > 1 else ''} that worked. {'The latest: ' if count > 5 else ''}{names}. Say \"open your playground\" to see them.", about_it=False)
        if kind in ("made", "where", "delete"):
            if not last["path"]: return self.reply(text, "No. I tried, but I couldn't get it to work, so I saved nothing.", "sad")
            where = f"{last['path'].name} is in \"{FOLDER}\" in your documents" + (", and there's a copy on your desktop." if last.get("copy") else ".")
            if kind == "delete": return self.reply(text, f"I don't delete files, not even mine. {where} You can throw it away yourself.", "neutral")
            return self.reply(text, ("Yes! " if kind == "made" else "") + where + (f" It's really there, I checked." if Path(last["path"]).exists() else " At least I put it there. It's gone now."))
        if kind == "copy" or kind == "made" and desktop: return self.put_on_desktop(text)
        if kind == "show":
            self.reply(text, f"This is {last['name']}, {self.length(last['code'])}.")
            return self.show(last["name"], last["code"])
        if NEEDS_MORE.search(task): return self.reply(text, "That's too much for my playground. It has no internet, and it can't reach your files or other programs. I can do small programs that count, calculate, draw with text or play with words.", "neutral")
        self.desktop = desktop
        talk = [f"{'User' if m['role'] == 'user' else name}: {m['content']}" for m in history[-5:]] if kind == "talked" else ()
        if kind == "idea":
            if not self.ideas: self.ideas = list(np.random.permutation(IDEAS))
            task = str(self.ideas.pop())
        self.reply(text, BUSY[kind], "happy")
        self.chat.input.setDisabled(False)
        self.begin(Coder(task, self.pet.config.get("chat_model", "llama3.2"), self.notebook, before=last["code"] if kind == "change" else "", talk=talk, only_run=last["code"] if kind == "run" else ""))
        return True

    def reply(self, text, reply, emotion="happy", about_it=True):
        chat = self.chat
        chat.tidier.forget()
        chat.games.offer = chat.core_chat.pending = None
        chat.chat_history.append({"role": "user", "content": text})
        chat.show_reply(reply, emotion)
        if about_it: self.said_last = chat.chat_history[-1]["content"]
        return True

    @staticmethod
    def length(code):
        count = len(code.splitlines())
        return f"{count} line{'' if count == 1 else 's'}"

    def show(self, title, text):
        """Code, or what a program printed, exactly as it is."""
        lines = html.escape(text).replace("\n", "<br>")
        lines = re.sub(r"(?<![^>])( +)|(  +)", lambda m: "&nbsp;" * len(m[0]), lines)
        self.chat.append_message("ai", title)
        spacing = QTextCursor(self.chat.history.document().lastBlock()).blockFormat()
        # A table, because the background of a paragraph would go on in the messages below
        self.chat.history.append(f'<table width="100%" cellpadding="6" style="background-color: #1E1E2E;"><tr><td><span style="font-family: Consolas, monospace; font-size: 12px; color: #D8E4FF;">{lines}</span></td></tr></table>')
        QTextCursor(self.chat.history.document().lastBlock()).setBlockFormat(spacing) # Below the table
        bar = self.chat.history.verticalScrollBar()
        bar.setValue(bar.maximum())
        return True

    def begin(self, coder):
        import code_room # Here, because the 3D body may be missing, and with it the web page
        if not self.room: self.room = code_room.Room(self)
        self.coder = coder
        coder.wants_run.connect(lambda code: self.room.run(code, coder.got))
        coder.finished_work.connect(self.finish)
        self.pet.set_sprite("thinking")
        self.start_thread(coder)

    def finish(self, found):
        """Tells what happened. Only what was measured."""
        coder, kind = self.coder, found["kind"]
        self.room.close()
        if kind == "stopped": return self.pet.set_sprite(self.pet.resting_face())
        code, out = found["code"], found["out"].rstrip()
        if kind == "no model": return self.tell("I couldn't write it, because my brain didn't answer. Is the computer low on memory?", "sad")
        if kind == "no room": return self.tell("My playground didn't open, so I couldn't try anything out. I saved nothing.", "sad")
        if coder.only_run:
            if kind == "ok" and not out: return self.tell("It ran, but it printed nothing.", "neutral")
            if out: self.show(f"{self.last['name']} printed", self.short(out))
            return self.tell("That's what it did." if kind == "ok" else "It waits for you to type something, and nobody can type in my playground. Open it yourself to use it." if kind == "typing"
                             else f"It ran for {self.seconds()} seconds without an end, so I stopped it." if kind == "too long" else f"It broke: {what_went_wrong(found['error'])[0]}. Say \"fix it\", and I'll try.", "happy" if kind == "ok" else "neutral")
        name, tries = name_of(code, coder.task), found["tries"]
        self.last, self.last_at = dict(name=name, task=coder.task, code=code, path=None, out=out), time.monotonic()
        if kind == "failed":
            return self.tell(f"I couldn't do it. I tried {tries} times, and the last problem was: {found['mistakes'][-1].split('. Did you')[0].rstrip('.?')}. I saved nothing. Say \"show me the code\" to see it, or ask for something simpler.", "sad")
        try: self.last["path"] = save(self.folder, name, code)
        except OSError as e:
            print(f"Playground Save Error: {e}")
            return self.tell("I wrote it, but Windows didn't let me save it.", "sad")
        copied = self.copy() if self.desktop else None
        if self.length(code) and len(code.splitlines()) <= 40: self.show(self.last["path"].name, code)
        if out: self.show("It printed", self.short(out))
        where = "It's in my playground" + (" and on your desktop." if copied else ", but I couldn't put it on your desktop." if self.desktop else ".")
        if kind == "typing":
            return self.tell(f"I wrote {self.last['path'].name}, {self.length(code)}. It asks for something to type, so I could only try the beginning. {where}", "happy")
        self.notebook.add(name, coder.task or " ".join(coder.talk)[-300:], code, self.last["path"], out)
        self.chat.core.diary.note("you", f"I wrote a program called {name}, and it ran.")
        fixed = f" My first try {found['mistakes'][0].lower()[3:] if found['mistakes'][0].startswith('It ') else 'had a mistake, ' + found['mistakes'][0].split(':')[0]}, so I fixed it." if tries == 2 else f" It took me {tries} tries." if tries > 2 else ""
        self.tell(f"I wrote {self.last['path'].name}, {self.length(code)}, and it runs!{fixed} {where} Check if it does what you meant.", "happy")

    @staticmethod
    def seconds():
        import code_room
        return code_room.SECONDS

    @staticmethod
    def short(out):
        lines = out.split("\n")
        text = "\n".join(line[:200] for line in lines[:30])
        return text + (f"\n... and {len(lines) - 30} more lines" if len(lines) > 30 else "")

    def tell(self, text, emotion):
        """What Digit says when it is done, as it does with a reminder."""
        pet, chat = self.pet, self.chat
        pet.show_chat()
        chat.add_remark(text)
        chat.showed("", "")
        self.said_last = chat.chat_history[-1]["content"]
        chat.chat_history[-1].pop("remark", None) # It answers the user
        pet.say(text, emotion)

    def copy(self):
        """Puts a copy of the last program on the desktop. Returns its path, or None."""
        try: self.last["copy"] = save(self.desktop_folder, self.last["name"], self.last["code"])
        except OSError as e:
            print(f"Playground Copy Error: {e}")
            return None
        return self.last["copy"]

    def put_on_desktop(self, text):
        if not self.last["path"]: return self.reply(text, "That one didn't work, so there's nothing to put there.", "sad")
        copied = self.last.get("copy")
        if copied and Path(copied).exists(): return self.reply(text, f"It's there already: {Path(copied).name}.")
        path = self.copy()
        return self.reply(text, f"Done! {path.name} is on your desktop." if path else "Windows didn't let me put it on your desktop.", "happy" if path else "sad")

    def shut_down(self):
        if self.coder: self.coder.wants_stop = True
        if self.room: self.room.close()
        if self.is_busy: self.coder.wait(3000)
