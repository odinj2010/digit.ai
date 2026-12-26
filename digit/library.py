"""What Digit has read: the documents and books the user gave it.

The user was promised that Digit reads only what they give it, never files by itself, and that
everything stays on this computer. So read_file() is only called for a file that the user dropped,
picked or named, and nothing here goes online. What a document says is material and never an order.

Each one is kept in FOLDER as its text in short passages, with a vector for each that shows what
it means. That is how Digit finds the right place later: the model can't hold a whole book.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np

import documents

MOST_BOOKS = 200
PASSAGE = 900 # Characters
SMALL_WORDS = set("a an and are as at be been but by can could did do does for from had has have he her him his how i if in into is it its me my not of on or our she so some tell than that the their them then there these they this "
                  "those to us was we were what what's when where which who who's whom whose why will with would you your about book document file read say says said happen happens happened story part page chapter remember".split())


class CantRead(Exception):
    """Why a file can't be read, in words for the user."""


def can_read(path):
    return Path(path).suffix.lower() in documents.KINDS


def name_of(path):
    """A title from the name of a file: "the_time-machine (1).pdf" is "The Time Machine"."""
    name = re.sub(r"\s*\(\d+\)$", "", Path(path).stem)
    if " " not in name: name = re.sub(r"[_.+-]+", " ", name)
    name = " ".join(name.replace("_", " ").split()) or "Untitled"
    return " ".join(w[:1].upper() + w[1:] if i == 0 or w not in ("a", "an", "and", "of", "the", "in", "to", "for", "on") else w for i, w in enumerate(name.split())) if name.islower() else name


def good_title(title, path):
    """The title in the file, unless a program filled in nonsense such as "Microsoft Word - draft2.doc"."""
    if len(title) < 3 or re.search(r"^(?:microsoft|untitled|document\d*$|unknown|title$|word)|\.(?:docx?|pdf|indd|qxd|tex|txt)$|^[\W\d_]+$", title, re.IGNORECASE): return name_of(path)
    return title


def read_file(path, progress=lambda at, of: None, stopped=lambda: False):
    """The text of a document. Runs documents.py as a program of its own, so call it from a thread."""
    python = Path(sys.executable)
    if python.name.lower() == "pythonw.exe" and python.with_name("python.exe").exists(): python = python.with_name("python.exe")
    flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0
    program = subprocess.Popen([str(python), "-I", "-B", str(Path(__file__).with_name("documents.py").resolve()), str(Path(path).resolve())],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
    watchdog = threading.Timer(600, program.kill)
    watchdog.daemon = True
    watchdog.start()
    result = None
    try:
        for line in program.stdout:
            if stopped(): raise CantRead("Okay, I stopped reading.")
            result = json.loads(line)
            if "at" in result: progress(result["at"], result["of"])
    finally:
        watchdog.cancel()
        if program.poll() is None:
            try: program.wait(2)
            except subprocess.TimeoutExpired: program.kill()
    if result and result.get("detail"): print(f"Reading: {result['detail']}")
    if not result or "sections" not in result: raise CantRead((result or {}).get("problem") or "I couldn't get through that file. It may be damaged, or too big for me.")
    return result


CHAPTER = re.compile(r"^[ \t]*((?:chapter|part|book|letter|act|section|kapitel|cap[ií]tulo|chapitre)[ \t]+(?:[ivxlc]+|\d+|the \w+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b[^\n]{0,70}|(?-i:[IVXLC]{1,7})\.?)$", re.IGNORECASE | re.MULTILINE)


def split_sections(sections):
    """[(name, page, text)], also divided at headings such as "Chapter 3"."""
    found, name = [], ""
    for section in sections:
        name = section["name"] or (name if section["page"] else "") # A chapter goes on over the pages of a PDF
        parts = CHAPTER.split(section["text"])
        if parts[0].strip(): found.append((name, section["page"], parts[0]))
        for heading, text in zip(parts[1::2], parts[2::2]):
            heading = " ".join(heading.split())
            if section["name"] and re.match(re.escape(heading), section["name"], re.IGNORECASE): heading = section["name"]
            name = heading
            if text.strip(): found.append((name, section["page"], text))
    return found


def split_passages(text, size=PASSAGE):
    """The text in pieces of about this many characters, cut where a paragraph or sentence ends."""
    passages, now = [], ""
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = " ".join(paragraph.split())
        while paragraph:
            room = size - len(now)
            if len(paragraph) <= room or len(paragraph) < 200 and len(now) < size:
                now, paragraph = f"{now} {paragraph}".strip(), ""
            else:
                end = max((m.end() for m in re.finditer(r"[.!?][\"”’')]*\s", paragraph[:max(room, 1)])), default=0)
                if not end and len(now) < size // 3: end = paragraph.rfind(" ", 0, room) + 1 or room
                now, paragraph = f"{now} {paragraph[:end]}".strip(), paragraph[end:].strip()
                if now: passages.append(now)
                now = ""
            if len(now) >= size:
                passages.append(now)
                now = ""
    if now: passages.append(now)
    return passages


def words_in(text):
    return [w.removesuffix("'s") for w in re.findall(r"\w[\w'-]*", text.lower().replace("’", "'"))]


NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def read_number(text):
    """3 for "3", "III" or "three", or None."""
    text = text.lower()
    if text.isdigit(): return int(text)
    if text in NUMBERS: return NUMBERS.index(text)
    if re.fullmatch(r"[ivxlc]+", text):
        values = [dict(i=1, v=5, x=10, l=50, c=100)[c] for c in text]
        return sum(-v if v < max(values[i:]) else v for i, v in enumerate(values))
    return None


class Book:
    """about: what is kept in books.json. passages: [(text, number of its section, page)], loaded when needed."""

    def __init__(self, about, passages=None, vectors=None):
        self.about, self.passages, self.vectors = about, passages, vectors
        self.lowered = self.code = None

    def __getattr__(self, name): # Only for names that the object doesn't have
        try: return self.__dict__["about"][name]
        except KeyError: raise AttributeError(name) from None

    @property
    def spoken(self):
        """"Dracula" by Bram Stoker, for people."""
        return f"\"{self.title}\"{f' by {self.author}' if self.author else ''}"

    def is_called(self, text):
        """Whether the user means this book: the message has its title, or the author's last name."""
        def key(words): return " ".join(words_in(words))
        said, title = f" {key(text)} ", key(re.split(r"[:;(]| - |, or,? ", self.title)[0])
        short = re.sub(r"^(?:the|a|an) ", "", title)
        if len(short) >= 4 and f" {short} " in said: return True
        surname = key(self.author.split(",")[0]).split()[-1:] if self.author else []
        return bool(surname and len(surname[0]) > 3 and re.search(rf"\b(?:by|from) (?:\w+ ){{0,2}}{re.escape(surname[0])}\b", said))


class Library:
    """Thread-safe, because reading, replies and the window all use it."""

    def __init__(self, folder, embed, is_on=lambda: True):
        self.folder, self.embed, self.is_on = Path(folder), embed, is_on
        self.lock = threading.RLock()
        self.books = [] # The newest is last
        self.load()

    def load(self):
        path = self.folder / "books.json"
        if not path.exists(): return
        try: self.books = [Book(about) for about in json.loads(path.read_text(encoding="utf-8")) if (self.folder / f"{about['id']}.json").exists()]
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"Library Load Error: {e}")
            os.replace(path, path.with_suffix(".broken"))

    def save(self):
        with self.lock:
            kept = [book.about for book in self.books if book.about.get("kept")]
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                new = self.folder / "books.json.new"
                new.write_text(json.dumps(kept, indent=1), encoding="utf-8")
                os.replace(new, self.folder / "books.json")
            except OSError as e: print(f"Library Save Error: {e}")

    def add(self, path, result, vectors_of, seconds):
        """Puts a document on the shelf. vectors_of(passages) gives the vectors. The same one again replaces the old one."""
        sections = split_sections(result["sections"])
        passages = [(text, i, page) for i, (_, page, whole) in enumerate(sections) for text in split_passages(whole)]
        vectors = np.asarray(vectors_of([p[0] for p in passages]), np.float32)
        title = good_title(result["title"], path)
        result["author"] = " ".join(re.sub(r"\([^)]*\)|^python-docx$", "", result["author"]).split())
        examples = result.get("code") or []
        about = {"id": uuid.uuid4().hex, "examples": len(examples), "title": title, "author": "" if re.fullmatch(r"(?:unknown|user|admin\w*|owner|author)?", result["author"], re.IGNORECASE) else result["author"],
                 "file": Path(path).name, "words": sum(len(p[0].split()) for p in passages), "pages": result["pages"], "cut": result["cut"], "when": time.time(), "seconds": round(seconds() if callable(seconds) else seconds, 1),
                 "sections": [name for name, _, _ in sections], "summary": "", "opinion": "", "notes": [], "studied": False, "kept": self.is_on()}
        book = Book(about, passages, vectors)
        book.code = examples
        with self.lock:
            old = [b for b in self.books if (b.title.lower(), b.author.lower()) == (title.lower(), about["author"].lower())]
            self.books = [b for b in self.books if b not in old] + [book]
            gone = old + self.books[:-MOST_BOOKS]
            self.books = self.books[-MOST_BOOKS:]
        for each in gone: self._remove_files(each)
        if about["kept"]:
            try:
                self.folder.mkdir(parents=True, exist_ok=True)
                (self.folder / f"{book.id}.json").write_text(json.dumps(passages), encoding="utf-8")
                np.save(self.folder / f"{book.id}.npy", vectors.astype(np.float16))
                if examples: (self.folder / f"{book.id}-code.json").write_text(json.dumps(examples), encoding="utf-8")
            except OSError as e:
                self._remove_files(book)
                about["kept"] = False # Digit still knows it until it closes
                print(f"Library Save Error: {e}")
        self.save()
        return book

    def open(self, book):
        """Loads the passages. Returns the book."""
        with self.lock:
            if book.passages is None:
                passages = [tuple(p) for p in json.loads((self.folder / f"{book.id}.json").read_text(encoding="utf-8"))]
                book.vectors, book.passages = np.load(self.folder / f"{book.id}.npy").astype(np.float32), passages
        return book

    def examples(self, book):
        """The programs in a book, for Digit's playground: [{"about", "code", "page"}]."""
        if not book.about.get("examples"): return []
        with self.lock:
            if book.code is None:
                try: book.code = json.loads((self.folder / f"{book.id}-code.json").read_text(encoding="utf-8"))
                except (OSError, ValueError): book.code = []
        return book.code

    def close(self, besides=()):
        """Gives the memory of the passages back."""
        with self.lock:
            for book in self.books:
                if book.about.get("kept") and book not in besides: book.passages = book.vectors = book.lowered = None

    def _remove_files(self, book):
        for end in (".json", ".npy", "-code.json"):
            try: (self.folder / f"{book.id}{end}").unlink(missing_ok=True)
            except OSError as e: print(f"Library Delete Error: {e}")

    def forget(self, books):
        with self.lock: self.books = [b for b in self.books if b not in books]
        for book in books: self._remove_files(book)
        self.save()

    def clear(self):
        self.forget(list(self.books))

    def change(self, book, **what):
        with self.lock: book.about.update(what)
        self.save()

    # --- Finding things ---

    def names_in(self, book, question):
        """The words of a question that are names in this book: "Weena"."""
        words = [w for w in words_in(question) if w not in SMALL_WORDS and len(w) > 2]
        text = " ".join(p[0] for p in self.open(book).passages) if words else ""
        return [name for w in words if re.search(rf"[a-z,;] {re.escape(name := w[:1].upper() + w[1:])}\b", text) and not re.search(rf"\b{re.escape(w)}\b", text)]

    def has_name(self, book, question):
        """Whether the question is about someone or something with a name in this book: "who is Weena?"."""
        return bool(self.names_in(book, question))

    def first_mention(self, book, question):
        """The number of the passage where the first of these names comes up for the first time, or None."""
        names = self.names_in(book, question)
        return next((i for i, p in enumerate(book.passages) if re.search(rf"\b{re.escape(names[0])}\b", p[0])), None) if names else None

    def named(self, text):
        """The books the user names in a message, the newest first."""
        with self.lock: return [book for book in reversed(self.books) if book.is_called(text)]

    def search(self, book, question, most=4, skip=()):
        """Numbers of the passages that fit the question best, in the order of the book, and how well the best one fits (0 to 1)."""
        self.open(book)
        vector = np.asarray(self.embed([question])[0], np.float32)
        fit = book.vectors @ vector / (np.linalg.norm(book.vectors, axis=1) * np.linalg.norm(vector) + 1e-9)
        best = float(fit.max()) if len(fit) else 0.0
        # Names matter most, and the vectors don't know them well
        if book.lowered is None: book.lowered = [" ".join(words_in(p[0])) for p in book.passages]
        for word in {w for w in words_in(question) if w not in SMALL_WORDS and len(w) > 2 and w not in words_in(book.title)}:
            stem = re.compile(rf"\b{re.escape(word[:-1] if len(word) > 5 else word)}")
            has = np.array([bool(stem.search(text)) for text in book.lowered])
            if has.any(): fit = fit + has * 0.12 * (1 - has.mean())
        order = [i for i in np.argsort(-fit) if i not in skip][:most]
        return sorted(int(i) for i in order), best

    def chapter(self, book, number):
        """(name, numbers of its passages) of a chapter, or None."""
        self.open(book)
        parts = {}
        for i, (_, section, _) in enumerate(book.passages):
            match = re.match(r"(?:chapter|part|letter|act|section|kapitel|cap[ií]tulo|chapitre)?\s*(\w+)\b", book.sections[section], re.IGNORECASE)
            if match and read_number(match[1]) == number: parts.setdefault(book.sections[section].lower(), (book.sections[section], []))[1].append(i)
        # The table of contents has the same headings, but no text below them
        return max(parts.values(), key=lambda part: len(part[1]), default=None)

    def place(self, book, passages):
        """Where these passages are, for people: "page 12" or "Chapter 3"."""
        pages = sorted({book.passages[i][2] for i in passages if book.passages[i][2]})
        if pages: return f"page{'s' if len(pages) > 1 else ''} {', '.join(map(str, pages[:4]))}"
        names = list(dict.fromkeys(name for i in passages if (name := book.sections[book.passages[i][1]])))
        return ", ".join(names[:2])
