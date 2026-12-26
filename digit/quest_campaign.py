"""Reads campaigns for Desktop Quest that anybody can write: a folder with .toml or .json files and pictures. No Qt.

A campaign comes from a stranger, so its files are only data. Nothing in them is ever run: conditions such as
"gold >= 20" are taken apart by condition() below, names in {} are filled in by a fixed list, and pictures must
lie in the campaign's own folder. Everything is checked here, once, before the game sees it. What is wrong
becomes a sentence for whoever wrote it, never an error in the game.

How to write one is in campaigns/README.md, so change that together with this. quest_teller.py plays it.

    python digit/quest_campaign.py campaigns/lighthouse     checks one and says what is wrong
"""
import dataclasses
import difflib
import json
import re
import sys
from pathlib import Path

try: import tomllib
except ModuleNotFoundError: # Python 3.10
    try: from pip._vendor import tomli as tomllib
    except ImportError: tomllib = None

import paths
import quest_land as land
import quest_rules as rules
import quest_srd as srd

SHIPPED, OWN = paths.ROOT / "campaigns", paths.DATA / "campaigns" # The ones that came with Digit, and the user's
EXAMPLE = "lighthouse"
MOST_BYTES, MOST_FILES, MOST_PICTURE = 1_000_000, 60, 5_000_000
MOST_ENTRIES = 1000 # Of one kind
PICTURE_FILES = {".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8", ".webp": b"RIFF"}
PLACES = ("castle", "lair", "dungeon", "house", "inn", "shop", "chest", "shrine", "scroll", "stage", "trainer", "gambler")
THINGS = ("counter", "cup", "table", "barrel", "cart", "door", "lamp", "tag") # Of the pictures in quest_beasts.py
FOLK = ("keeper", "villager", "temp", "collector", "digit")
LETTERS = {"#": "wall", ".": "floor", "@": "start", "B": "boss", "m": "monster", "c": "chest", "p": "potion", "b": "battery", "t": "torch", "$": "gold", "^": "trap", "*": "light", "z": "camp", "+": "secret door"}
WIDEST, TALLEST = 40, 24 # Of a map, in tiles
STUFF = {"gold": "gold", "potion": "potions", "potions": "potions", "battery": "batteries", "batteries": "batteries", "torch": "torches", "torches": "torches", "lantern": "lantern"}
NUMBERS = ("gold", "level", "day", "members", "potions", "batteries", "torches") # What a condition can compare besides the campaign's own counters
COMPARE = re.compile(r"(.+?)\s*(>=|<=|==|=|<|>)\s*(-?\d{1,6})")
DICE = re.compile(r"\d{1,2}d(?:4|6|8|10|12|20)(?:\+\d{1,3})?")
NAME = re.compile(r"[^\W_][\w '\-]{0,59}")


class Wrong(Exception):
    """Something in a file that can't be used. The text is for whoever wrote it."""


def closest(word, known):
    """", did you mean "wolf"?" or a full stop."""
    near = difflib.get_close_matches(str(word).lower(), [str(k) for k in known], 1, 0.6)
    return f'. Did you mean "{near[0]}"?' if near else "."


# --- What a value may be. Each takes what is in the file and returns it clean, or raises Wrong ---

def text(most):
    def check(value):
        if not isinstance(value, str): raise Wrong('should be a text in quotes, like "this".')
        value = "".join(c for c in value.replace("\r\n", "\n").replace("\t", " ") if c == "\n" or c.isprintable())
        parts = [re.sub(r"\s*\n\s*", " ", part).strip() for part in re.split(r"\n\s*\n", value)] # A new line in the file is no new line in the game, an empty one is
        value = "\n\n".join(filter(None, parts))
        if not value: raise Wrong("is empty.")
        if len(value) > most: raise Wrong(f"is too long: {len(value)} letters, and {most} fit.")
        return value
    return check


def number(least, most):
    def check(value):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) > 1e9 or int(value) != value: raise Wrong("should be a whole number, without quotes.")
        if not least <= value <= most: raise Wrong(f"is {value}. It has to be from {least} to {most}.")
        return int(value)
    return check


def yes_no(value):
    if not isinstance(value, bool): raise Wrong("should be true or false, without quotes.")
    return value


def one_of(names):
    def check(value):
        if not isinstance(value, str): raise Wrong(f"should be one of these, in quotes: {', '.join(names)}.")
        found = next((name for name in names if name.lower() == value.strip().lower()), None)
        if found is None: raise Wrong(f'is "{value[:40]}"{closest(value, names)} These work: {", ".join(names)}.')
        return found
    return check


def many(check, most=40):
    """A list. A single one works too."""
    def check_all(value):
        value = value if isinstance(value, list) else [value]
        if len(value) > most: raise Wrong(f"has {len(value)} entries, and {most} is the most.")
        return [check(each) for each in value]
    return check_all


def name_of(value):
    """A name that the author made up, for an entry or something to remember."""
    if not isinstance(value, str) or not NAME.fullmatch(value.strip()): raise Wrong(f'"{str(value)[:40]}" can\'t be a name. Use letters, numbers, spaces, - and _, and start with a letter or number.')
    return value.strip().lower()


def dice(value):
    if not isinstance(value, str) or not DICE.fullmatch(value.strip().lower()): raise Wrong(f'is "{str(value)[:20]}". Dice look like "1d6" or "2d8+2", with d4, d6, d8, d10, d12 or d20.')
    count = int(value.strip().lower().split("d")[0])
    if not 1 <= count <= 20: raise Wrong("needs 1 to 20 dice.")
    return value.strip().lower()


def condition(value):
    """"not met wick", "trust >= 2", "has brass lens" and so on, as (is_not, what, name, sign, number)."""
    if not isinstance(value, str): raise Wrong('should be conditions in quotes, like ["met wick", "gold >= 20"].')
    words, is_not = " ".join(value.lower().split()), False
    if words.startswith("not "): words, is_not = words[4:], True
    found = COMPARE.fullmatch(words)
    if found: return is_not, "number", name_of(found[1]), {"=": "=="}.get(found[2], found[2]), int(found[3])
    first, _, rest = words.partition(" ")
    if rest and first in ("has", "with", "cleared", "seen", "class", "species"):
        if first == "class": rest = one_of(list(rules.KINDS))(rest)
        if first == "species": rest = one_of(list(srd.SPECIES))(rest)
        return is_not, first, name_of(rest) if first != "has" else rest, "", 0
    return is_not, "flag", name_of(words), "", 0


def stuff(value):
    """"50 gold", "2 potions", "random item" or the name of an item, as [what, how many or which]."""
    if not isinstance(value, str): raise Wrong('should be things in quotes, like ["50 gold", "2 potions", "Old Sword"].')
    words = " ".join(value.split())
    found = re.fullmatch(r"(\d{1,6}) (.+)", words)
    count, name = (int(found[1]), found[2]) if found else (1, words)
    if name.lower() in STUFF: return [STUFF[name.lower()], count]
    if name.lower() == "random item": return ["random", ""]
    if found: raise Wrong(f'says "{words}". A number only works with gold, potions, batteries and torches.')
    return ["item", name]


def counters(value):
    if not isinstance(value, dict) or len(value) > 20: raise Wrong("should look like { trust = 1 }.")
    return {name_of(name): number(-1000, 1000)(much) for name, much in value.items()}


def letters(value):
    if not isinstance(value, dict): raise Wrong('should look like { K = "person wick", W = "monster wolf" }.')
    found = {}
    for letter, what in value.items():
        if len(letter) != 1 or letter in "#.@ ": raise Wrong(f'"{letter[:20]}" has to be a single letter or sign, and not #, @ or a dot.')
        if not isinstance(what, str): raise Wrong(f'{letter} should be in quotes, like "monster wolf".')
        words = " ".join(what.split())
        kind, _, name = words.partition(" ")
        kinds = ("monster", "boss", "person", "item", "scene", "thing", "picture", "stairs")
        if words.lower() in LETTERS.values() and words.lower() not in ("monster", "boss", "wall", "floor", "start"): found[letter] = [words.lower(), ""]
        elif kind.lower() not in kinds or not name: raise Wrong(f'{letter} is "{words[:40]}". It has to start with {", ".join(kinds[:-1])} or {kinds[-1]}, and then a name.')
        else: found[letter] = [kind.lower(), name if kind.lower() in ("item", "picture") else name.lower()]
    return found


def drawing(value):
    """A map: lines of the same length, with rock all around."""
    if not isinstance(value, str): raise Wrong('should be a drawing between """ and """.')
    rows = [row.rstrip().replace("\t", " ") for row in value.replace("\r", "").split("\n")]
    while rows and not rows[0].strip(): rows.pop(0)
    while rows and not rows[-1].strip(): rows.pop()
    if not rows: raise Wrong("is empty.")
    left = min(len(row) - len(row.lstrip()) for row in rows if row.strip())
    rows = [row[left:].replace(" ", "#") for row in rows]
    wide = max(map(len, rows))
    rows = [row.ljust(wide, "#") for row in rows]
    if any(row[0] != "#" for row in rows): rows = ["#" + row for row in rows]
    if any(row[-1] != "#" for row in rows): rows = [row + "#" for row in rows]
    if set(rows[0]) != {"#"}: rows.insert(0, "#" * len(rows[0]))
    if set(rows[-1]) != {"#"}: rows.append("#" * len(rows[0]))
    if len(rows[0]) > WIDEST or len(rows) > TALLEST: raise Wrong(f"is {len(rows[0])} wide and {len(rows)} tall. The most is {WIDEST} wide and {TALLEST} tall, with the walls around it.")
    starts = "".join(rows).count("@")
    if starts != 1: raise Wrong("needs one @ where the party comes in." if not starts else f"has {starts} @, and there can only be one way in.")
    return rows


def scores(value):
    if not isinstance(value, dict): raise Wrong("should look like { STR = 14, DEX = 10 }.")
    return {one_of(list(rules.STATS))(stat): number(3, 20)(much) for stat, much in value.items()}


def raised(value):
    """{ DEX = 2 } on an item."""
    found = counters(value)
    if len(found) != 1: raise Wrong("can only have one stat, like { DEX = 2 }.")
    stat, much = next(iter(found.items()))
    return one_of(list(rules.STATS))(stat), number(1, 10)(much)


WORD, SHORT, LONG = text(60), text(160), text(1200)
IF = {"if": many(condition)}
GIVES = {"set": many(name_of), "clear": many(name_of), "add": counters, "give": many(stuff), "take": many(stuff), "experience": number(0, 5000), "heal": yes_no, "journal": text(300), "lore": many(name_of),
         "join": name_of, "goodbye": name_of, "banner": text(40)}
HARMS = ("fire", "cold", "lightning", "radiant", "force", "poison", "acid", "necrotic", "slashing", "piercing", "bludgeoning")
IMMUNE = (*HARMS, "poisoned", *(name for name in srd.CONDITIONS if name not in ("barrier", "faith", "hasted", "invisible", "images")))
KINDS = [kind for kind in rules.KINDS]

# What an entry may have. "*" marks what it has to have
FIELDS = {
    "campaign": {"title": "*", "author": WORD, "about": text(400), "start": name_of, "goal": text(200), "inn": text(400), "level": number(1, 20), "give": many(stuff), "usual dungeons": yes_no, "usual monsters": yes_no, "usual friends": yes_no,
                 "rumors": many(text(300))},
    "places": {"name": "*", "at": one_of(PLACES), "text": LONG, "scene": name_of, "scenes": "talk", "shop": name_of, **IF, "locked": LONG, "picture": str},
    "dungeons": {"name": "*", "at": one_of((*PLACES, "nowhere")), "text": LONG, "danger": number(1, 20), "map": drawing, "letters": letters, "monsters": many(name_of), "boss": name_of, "look": one_of((*land.THEMES, land.LAIR_THEME, "inn")), "bright": yes_no,
                 "enter": name_of, "cleared": name_of, "reward": many(stuff), "below": name_of, **IF, "locked": LONG, "picture": str},
    "scenes": {"title": text(70), "text": "*", "who": str, "once": yes_no, "options": "options", **GIVES},
    "options": {"say": "*", "next": name_of, "check": one_of(list(rules.SKILLS)), "difficulty": number(2, 30), "success": name_of, "failure": name_of, "fight": many(name_of, 8), "won": name_of, "lost": name_of, "fled": name_of, "surprise": yes_no,
                "shop": name_of, "enter": name_of, "leave": yes_no, "ending": name_of, **IF, **GIVES},
    "talk": {"scene": "*", **IF},
    "endings": {"title": "*", "text": "*", "who": str},
    "people": {"name": "*", "picture": str, "class": one_of(KINDS), "species": one_of(list(rules.SPECIES)), "title": text(40), "stats": scores, "about": SHORT, "scene": name_of, "scenes": "talk"},
    "monsters": {"name": "*", "like": one_of(list(rules.BEASTS)), "picture": str, "health": number(1, 400), "armor": number(5, 24), "hit": number(0, 12), "damage": dice, "kind of damage": one_of(HARMS), "reach": number(1, 8), "speed": number(1, 9), "dodge": number(-5, 8), "mind": number(-5, 8), "body": number(-5, 8),
                 "experience": number(0, 2000), "weak": many(one_of(HARMS)), "resists": many(one_of(HARMS)), "immune": many(one_of(IMMUNE)), "traits": many(one_of(list(srd.TRAITS))), "special": one_of(("none", "slam", "breath", "summon")), "special name": text(30), "summons": name_of,
                 "wanders": yes_no, "calm": yes_no, "scene": name_of},
    "items": {"name": "*", "slot": one_of(("weapon", "armor", "off", "head", "trinket", "story")), "for": many(one_of(KINDS)), "price": number(0, 5000), "about": SHORT, "picture": str, "bonus": number(0, 6), "armor": number(-3, 5), "damage": number(-3, 5), "health": number(-10, 30), "energy": number(0, 10), "raises": raised,
              "extra damage": dice, "kind of damage": one_of(HARMS), "only against": one_of(("undead", "boss")), "saves": number(0, 5), "speed": number(-2, 4), "sees in the dark": number(0, 8), "light": number(0, 8), "resists": one_of(HARMS), "heals": yes_no, "quiet": yes_no, "hard to hit": yes_no, "no critical hits": yes_no, "found from danger": number(1, 20)},
    "shops": {"name": "*", "text": text(400), "sells": many(stuff, 12)},
    "goals": {"text": "*", "at": name_of, **IF},
    "events": {"scene": "*", "when": one_of(("walking", "night", "dungeon", "anywhere")), **IF},
    "lore": {"title": "*", "text": "*", "hidden": yes_no},
}
STARRED = {("campaign", "title"): WORD, ("places", "name"): text(40), ("dungeons", "name"): text(40), ("scenes", "text"): LONG, ("options", "say"): text(110), ("talk", "scene"): name_of, ("endings", "title"): WORD, ("endings", "text"): LONG,
           ("people", "name"): text(16), ("monsters", "name"): text(30), ("items", "name"): text(40), ("shops", "name"): text(40), ("goals", "text"): text(200), ("events", "scene"): name_of, ("lore", "title"): WORD, ("lore", "text"): text(2500)}
LISTS = ("goals", "events") # These have no names, only an order
ONE = {"places": "place", "dungeons": "dungeon", "scenes": "scene", "endings": "ending", "people": "person", "monsters": "monster", "items": "item", "shops": "shop", "goals": "goal", "events": "event", "lore": "lore", "campaign": "campaign", "names": "names"}
# Where one entry names another: {the field: the kind of entry}
POINTS = {"start": "scenes", "scene": "scenes", "enter": "scenes", "cleared": "scenes", "next": "scenes", "success": "scenes", "failure": "scenes", "won": "scenes", "lost": "scenes", "fled": "scenes", "shop": "shops", "ending": "endings", "join": "people", "goodbye": "people",
          "below": "dungeons", "summons": "monsters", "boss": "monsters", "monsters": "monsters", "fight": "monsters", "lore": "lore"}


def plain(name):
    """How a key counts: "usual_dungeons", "Usual-Dungeons" and "usual dungeons" are the same."""
    return re.sub(r"[_\-\s]+", " ", name).strip().lower()


class Campaign:
    """One folder. problems: why it can't be played. notes: what was left out, or looks like a mistake."""
    LETTERS = LETTERS

    def __init__(self, folder, is_own=True):
        self.folder, self.id, self.is_own = Path(folder), Path(folder).name, is_own
        self.problems, self.notes = [], []
        self.about, self.names = {}, {}
        for kind in ONE:
            if kind not in ("campaign", "names"): setattr(self, kind, [] if kind in LISTS else {})
        self.came_from = {} # (kind, name): the file it is in
        try:
            for file, tables in self.read(): self.take(file, tables)
            before = len(self.problems)
            try: self.check()
            except (KeyError, TypeError, AttributeError, IndexError): # Something is missing that the rest needs, and that is in problems already
                if not before: raise
        except (RecursionError, MemoryError): self.problems.append("The files are too deeply nested to read.")
        except Exception as e: # A mistake of ours. The game goes on without this campaign
            print(f"Quest Campaign Error: {type(e).__name__}: {e}")
            self.problems.append(f"Digit couldn't understand this campaign ({type(e).__name__}).")

    @property
    def title(self): return self.about.get("title") or self.id[:60]

    @property
    def works(self): return not self.problems

    # --- The files ---

    def read(self):
        """(file name, what is in it), for every file that can be read."""
        try: files = sorted(f for f in self.folder.iterdir() if f.suffix.lower() in (".toml", ".json") and f.is_file())
        except OSError: files = []
        if not files: self.problems.append("There is no .toml or .json file in this folder. If there's another folder inside, move that one up.")
        if len(files) > MOST_FILES: self.problems.append(f"There are {len(files)} files, and {MOST_FILES} is the most.")
        for file in files[:MOST_FILES]:
            try:
                if not file.resolve().is_relative_to(self.folder.resolve()): raise Wrong("is a link to another folder.")
                if file.stat().st_size > MOST_BYTES: raise Wrong("is bigger than 1 MB.")
                raw = file.read_bytes()
                try: words = raw.decode("utf-8-sig").replace("\r\n", "\n")
                except UnicodeDecodeError: raise Wrong("isn't saved as UTF-8. In Notepad: File, Save as, and pick UTF-8 at the bottom.")
                if file.suffix.lower() == ".json": found = json.loads(words)
                elif tomllib is None: raise Wrong("can't be read with this Python. Use Python 3.11 or newer, or write .json files.")
                else: found = tomllib.loads(words)
                if not isinstance(found, dict): raise Wrong("has to start with { and end with }.")
                yield file.name, found
            except Wrong as e: self.problems.append(f"{file.name} {e}")
            except json.JSONDecodeError as e: self.problems.append(f"{file.name}, line {e.lineno}: this isn't right: {e.msg}. Often a comma or a quote is missing just before it.")
            except ValueError as e: self.problems.append(f"{file.name}: {self.explain(str(e))}")
            except OSError as e: self.problems.append(f"{file.name} can't be read ({type(e).__name__}).")

    @staticmethod
    def explain(error):
        """What the TOML reader says, for people."""
        at = re.search(r"at line (\d+)", error)
        where = f"line {at[1]}: " if at else "the end of the file: " if "end of document" in error else ""
        what = error.split(" (at")[0]
        known = {"Invalid value": "after = comes a text in quotes, a number, true, false or a [list].", "Expected '=' after": "every line needs a name, then =, then a value. Names with a space need quotes, or use _ instead.", "Cannot overwrite a value": "this is in here twice.",
                 "Cannot declare": "this [heading] is in here twice.", "Unterminated string": "a quote is missing at the end of the text.", "Illegal character": "a text over several lines needs three quotes at its start and at its end.", "Unescaped '\\'": "write \\\\ instead of \\ in a text.",
                 "Expected newline or end": "there's something behind the value that doesn't belong there. Maybe a quote in the text: write \\\" there.", "Unclosed array": "a ] or a comma is missing."}
        return where + next((words for start, words in known.items() if what.startswith(start)), what + ".")

    def say(self, file, kind, name, field, words):
        """One sentence about one place in the files."""
        entry = f"{ONE.get(kind, kind)}" + (f' "{name}"' if name and kind not in LISTS else f" {name}" if name else "")
        return f"{file}, {entry}: {f'{field} ' if field else ''}{words}"

    def take(self, file, tables):
        for key, value in tables.items():
            kind = plain(key)
            if kind not in ONE: self.notes.append(f'{file}: nothing is called "{key[:40]}"{closest(kind, ONE)} It was left out.')
            elif kind in LISTS:
                if not isinstance(value, list): self.problems.append(f"{file}: write [[{kind}]] with two brackets, once for each {ONE[kind]}.")
                else: getattr(self, kind).extend(filter(None, (self.clean(file, kind, str(number), each) for number, each in enumerate(value[:MOST_ENTRIES], len(getattr(self, kind)) + 1))))
            elif not isinstance(value, dict): self.problems.append(f"{file}: write [{kind}{'' if kind in ('campaign', 'names') else '.some-name'}] in brackets above it.")
            elif kind == "campaign":
                if self.about: self.problems.append(f"{file}: there's a second [campaign]. One is enough.")
                self.about = self.clean(file, kind, "", value) or {"title": ""}
            elif kind == "names":
                for place, name in value.items():
                    try: self.names[one_of(PLACES)(place)] = text(40)(name)
                    except Wrong as e: self.problems.append(f"{file}, names, {place[:40]}: {e}")
            else:
                for number, (name, each) in enumerate(value.items()):
                    if number >= MOST_ENTRIES: self.problems.append(f"{file}: more than {MOST_ENTRIES} {kind}."); break
                    try: name = name_of(name)
                    except Wrong as e:
                        self.problems.append(f"{file}: {e}")
                        continue
                    if name in getattr(self, kind): self.problems.append(self.say(file, kind, name, "", f"it's in {self.came_from[kind, name]} too. Every {ONE[kind]} needs its own name."))
                    self.came_from[kind, name] = file
                    getattr(self, kind)[name] = self.clean(file, kind, name, each) or {}

    def clean(self, file, kind, name, entry, inside=""):
        """The entry with only what belongs there, or None."""
        fields = FIELDS[inside or kind]
        if not isinstance(entry, dict):
            self.problems.append(self.say(file, kind, name, "", "this should be a [heading] with lines below it."))
            return None
        found = {"file": file}
        for key, value in entry.items():
            field = plain(key)
            check = fields.get(field)
            if check is None:
                self.notes.append(self.say(file, kind, name, "", f'I don\'t know "{key[:40]}"{closest(field, fields)} It was left out.'))
                continue
            try:
                if check in ("options", "talk"):
                    if not isinstance(value, list): raise Wrong(f"needs two brackets: [[{kind}.{name}.{field}]].")
                    if len(value) > 7: raise Wrong(f"has {len(value)} entries, and 7 is the most that fit.")
                    found[field] = list(filter(None, (self.clean(file, kind, name, each, check) for each in value)))
                elif check is str: found[field] = text(100)(value)
                else: found[field] = (STARRED[inside or kind, field] if check == "*" else check)(value)
            except Wrong as e: self.problems.append(self.say(file, kind, name, f'"{field}"', str(e)))
        for field, check in fields.items():
            if check == "*" and field not in found and not any(plain(key) == field for key in entry): self.problems.append(self.say(file, kind, name, "", f'"{field}" is missing.'))
        return found

    # --- Whether it fits together ---

    def check(self):
        """Runs once everything is read: names that lead nowhere, maps with places nobody can reach, and so on."""
        if not self.about: return self.problems.append("There is no [campaign] in any file. It needs at least a title and a start.")
        if not self.scenes: return self.problems.append("There are no scenes. A campaign needs at least one [scenes.some-name].")
        if "start" not in self.about: self.problems.append(f'{self.about["file"]}, campaign: "start" is missing. It is the name of the first scene.')
        self.flags, self.asked = set(), {} # What gets set somewhere, and what is asked for: {name: where}
        self.used = {"scenes": set(), "people": set(), "items": set()}
        self.items_by_name = {name: name for name in self.items} | {item["name"].lower(): name for name, item in self.items.items()}
        for name, item in self.items.items():
            if name in STUFF: self.wrong("items", name, "gold, potions, batteries, torches and the lantern are always in the game. Pick another name.")
            if item["name"] in srd.ITEMS and not srd.ITEMS[item["name"]].get("own"): self.wrong("items", name, f'"{item["name"]}" is already in the game. Pick another name.')
        if len({item["name"].lower() for item in self.items.values()}) < len(self.items): self.problems.append("Two items have the same name.")
        self.look_at("campaign", "", self.about)
        for kind in ONE:
            if kind in ("campaign", "names"): continue
            entries = getattr(self, kind)
            for name, entry in enumerate(entries, 1) if kind in LISTS else entries.items():
                self.look_at(kind, name, entry)
                for part in entry.get("options", []) + entry.get("scenes", []): self.look_at(kind, name, part)
        for name, dungeon in self.dungeons.items(): self.check_dungeon(name, dungeon)
        for name, item in self.items.items(): self.check_item(name, item)
        for name, monster in self.monsters.items():
            if monster.get("special") == "summon" and "summons" not in monster: self.wrong("monsters", name, '"summons" is missing. It says who comes.')
        for goal in self.goals:
            if "at" in goal and goal["at"] not in self.places and goal["at"] not in self.dungeons: self.problems.append(self.say(goal["file"], "goals", "", '"at"', f'is "{goal["at"]}", and no place or dungeon has that name{closest(goal["at"], [*self.places, *self.dungeons])}'))
        at = [entry.get("at", kind[:-1] if kind == "dungeons" else "house") for kind in ("places", "dungeons") for entry in getattr(self, kind).values()]
        for single in ("castle", "lair"):
            if at.count(single) > 1: self.problems.append(f'Only one place or dungeon can be at "{single}".')
        if len(at) - at.count("nowhere") > 24: self.problems.append("There are more than 24 places and dungeons on the map. Put some of the dungeons at \"nowhere\", behind stairs.")
        both = set(self.places) & set(self.dungeons)
        if both: self.problems.append(f'A place and a dungeon are both called "{sorted(both)[0]}". Give one of them another name.')
        for flag, where in self.asked.items():
            if flag not in self.flags: self.notes.append(f'{where} asks for "{flag}", but nothing ever sets that{closest(flag, self.flags)}')
        for name in self.scenes:
            if name not in self.used["scenes"]: self.notes.append(self.say(self.came_from["scenes", name], "scenes", name, "", "nothing leads to it."))
        if not any("ending" in option for scene in self.scenes.values() for option in scene.get("options", [])): self.notes.append("No option has an ending, so this campaign never ends.")

    def wrong(self, kind, name, words): self.problems.append(self.say(self.came_from.get((kind, name), ""), kind, name, "", words))

    def look_at(self, kind, name, entry):
        """Everything in one entry that names something else."""
        file = entry["file"]
        def bad(field, words): self.problems.append(self.say(file, kind, name, f'"{field}"', words))
        for field, value in entry.items():
            goal = POINTS.get(field)
            if field == "scenes" or field == "enter" and "say" in entry: goal = "dungeons" if field == "enter" else None
            if goal:
                for each in value if isinstance(value, list) else [value]:
                    known = getattr(self, goal)
                    if goal in self.used: self.used[goal].add(each)
                    if each not in known and not (goal == "monsters" and each in rules.BEASTS): bad(field, f'is "{each}", and no {ONE[goal]} has that name{closest(each, [*known, *(rules.BEASTS if goal == "monsters" else ())])}')
                    elif goal == "monsters" and field in ("fight", "monsters", "boss") and known.get(each, {}).get("calm"): bad(field, f'is "{each}", which is calm and never fights.')
            if field in ("give", "take", "reward", "sells"):
                for each in value:
                    if each[0] != "item": continue
                    which = self.items_by_name.get(each[1].lower()) or next((n for n in srd.ITEMS if n.lower() == each[1].lower()), None)
                    if not which: bad(field, f'has "{each[1]}", and no item has that name{closest(each[1], [*self.items_by_name, *srd.ITEMS])}')
                    each[1] = which
                if field in ("take", "sells") and any(each[0] == "random" for each in value): bad(field, "can't have a random item.")
            if field in ("set", "add"): self.flags.update(value)
            if field == "if":
                for number, (is_not, what, which, sign, much) in enumerate(value):
                    if what == "flag" or what == "number" and which not in NUMBERS: self.asked.setdefault(which, self.say(file, kind, name, "", "").rstrip(": "))
                    known = {"with": self.people, "cleared": self.dungeons, "seen": self.scenes}.get(what)
                    if known is not None and which not in known: bad(field, f'asks for "{which}"{closest(which, known)}')
                    if what == "has":
                        found = self.items_by_name.get(which) or STUFF.get(which) or next((n for n in srd.ITEMS if n.lower() == which), None)
                        if not found: bad(field, f'asks for "{which}", and no item has that name{closest(which, self.items_by_name)}')
                        value[number] = is_not, what, found, sign, much
            if field == "picture" and not (kind in ("people", "monsters") and self.is_known_picture(value)): self.check_picture(kind, name, file, value)
            if field == "who" and value.lower() not in self.people and value.lower() not in self.monsters and not self.is_known_picture(value): self.check_picture(kind, name, file, value, field)
            if field == "join" and value in self.people and "class" not in self.people[value]: bad(field, f'needs somebody with a class. Give the person "{value}" one.')
        if "say" in entry:
            ways = [way for way in ("next", "check", "fight", "shop", "enter", "leave", "ending") if way in entry]
            if len(ways) > 1 and set(ways) not in ({"next", "leave"}, {"next", "check"}): bad(ways[1], f'and "{ways[0]}" can\'t both be in one option.')
            if "check" in entry:
                entry.setdefault("success", entry.get("next"))
                if not entry["success"] or "failure" not in entry: bad("check", 'needs "success" and "failure", the scenes that come next.')
        elif kind == "scenes" and not entry.get("options") and entry.get("text"): pass # A button to go on is added

    def is_known_picture(self, value): return value.lower() in (*FOLK, *THINGS, *rules.BEASTS, *(kind for kind in KINDS))

    def check_picture(self, kind, name, file, value, field="picture"):
        """A picture has to be in the campaign's own folder, and really be one."""
        def bad(words): self.problems.append(self.say(file, kind, name, f'"{field}"', words))
        value = value.replace("\\", "/")
        if value.startswith("/") or ":" in value or ".." in value: return bad("has to be in the folder of the campaign.") # Before anything looks there: only asking for //server/x would already call that server
        path = self.folder / value
        if path.suffix.lower() not in PICTURE_FILES:
            who = [*self.people, *self.monsters] if field == "who" else []
            return bad(f'is "{value}". That\'s {"no person, no monster and " if field == "who" else ""}no picture. Pictures end with .png, .jpg or .webp{closest(value, [*who, *FOLK, *THINGS, *rules.BEASTS])}')
        try:
            if not path.resolve().is_relative_to(self.folder.resolve()): return bad("has to be in the folder of the campaign.")
            if not path.is_file(): return bad(f'is "{value}", and that file isn\'t there.')
            if path.stat().st_size > MOST_PICTURE: return bad("is bigger than 5 MB.")
            with open(path, "rb") as opened: start = opened.read(12)
            if not start.startswith(PICTURE_FILES[path.suffix.lower()]): bad(f'is "{value}", but there\'s no such picture in the file. Save it again as {path.suffix[1:].upper()}.')
        except (OSError, ValueError): bad("can't be read.")

    def picture(self, value):
        """The full path of a picture file, or "" for the name of one that the game has."""
        return str(self.folder / value.replace("\\", "/")) if value and not self.is_known_picture(value) else ""

    def check_dungeon(self, name, dungeon):
        rows, own = dungeon.get("map"), dungeon.get("letters", {})
        def bad(words): self.wrong("dungeons", name, words)
        if not rows:
            if own: bad("there are letters, but no map.")
            return
        known = {**LETTERS, **own}
        tiles = {(x, y): letter for y, row in enumerate(rows) for x, letter in enumerate(row) if letter != "#"}
        for letter in sorted(set(tiles.values())):
            if letter not in known: bad(f'the map has a "{letter}", and "letters" doesn\'t say what that is.')
        if self.problems: return
        for letter, (kind, which) in own.items():
            lists = {"monster": self.monsters, "boss": self.monsters, "person": self.people, "scene": self.scenes, "stairs": self.dungeons}.get(kind)
            if kind == "scene": self.used["scenes"].add(which)
            if lists is not None and which not in lists and not (lists is self.monsters and which in rules.BEASTS): bad(f'the letter {letter} is "{which}", and no {ONE["dungeons" if kind == "stairs" else {"monster": "monsters", "boss": "monsters", "person": "people", "scene": "scenes"}[kind]]} has that name{closest(which, lists)}')
            if kind == "thing" and which not in THINGS: bad(f'the letter {letter} is "{which}"{closest(which, THINGS)} These things work: {", ".join(THINGS)}.')
            if kind == "picture": self.check_picture("dungeons", name, dungeon["file"], which)
            if kind == "item":
                own[letter][1] = self.items_by_name.get(which.lower()) or next((n for n in srd.ITEMS if n.lower() == which.lower()), None)
                if not own[letter][1]: bad(f'the letter {letter} is "{which}", and no item has that name{closest(which, self.items_by_name)}')
        bosses = sum(known[letter][0] == "boss" if letter in own else letter == "B" for letter in tiles.values())
        if bosses > 1: bad(f"there are {bosses} bosses on the map, and one is the most.")
        if "B" in tiles.values() and "B" not in own and "boss" not in dungeon: bad('there is a B on the map, but "boss" doesn\'t say who that is.')
        if "m" in tiles.values() and "m" not in own and "monsters" not in dungeon: bad('there is an m on the map, but "monsters" doesn\'t say who that can be.')
        # Everything has to be in reach. What is solid only has to be next to a tile that is
        def is_solid(letter): return known[letter] in ("chest", "wall") or letter in own and own[letter][0] in ("person", "thing", "picture", "chest")
        start = next(tile for tile, letter in tiles.items() if letter == "@")
        def reach(closed=()):
            reached, border = {start}, [start]
            while border:
                x, y = border.pop()
                for dx, dy in rules.DIRECTIONS:
                    tile = x + dx, y + dy
                    if tile not in tiles or tile in reached or tile in closed or dx and dy and ((x + dx, y) not in tiles or (x, y + dy) not in tiles): continue
                    reached.add(tile)
                    if not is_solid(tiles[tile]): border.append(tile)
            return reached
        lost = sorted((y, x) for x, y in set(tiles) - reach())
        if lost: bad(f'nobody can get to the "{tiles[lost[0][1], lost[0][0]]}" in line {lost[0][0] + 1} of the map, at place {lost[0][1] + 1}. Something is in the way.')
        secret = {tile for tile, letter in tiles.items() if known[letter] == "secret door" or letter in own and own[letter][0] == "secret door"}
        hidden = {tiles[tile] for tile in set(tiles) - reach(secret) - secret if tiles[tile] in "Bm" or tiles[tile] in own and own[tiles[tile]][0] in ("boss", "monster", "person", "item", "scene", "stairs")} if secret else ()
        if hidden: bad(f'the "{sorted(hidden)[0]}" is behind a secret door, and not everybody finds those. Only put chests, gold and potions there.')
        fights = any(letter in "Bm" and letter not in own or letter in own and own[letter][0] in ("boss", "monster") for letter in tiles.values())
        if not fights and ("cleared" in dungeon or "reward" in dungeon): self.notes.append(self.say(dungeon["file"], "dungeons", name, "", 'there is nobody to beat on the map, so "cleared" and "reward" only come after a fight of a scene in here.'))

    def check_item(self, name, item):
        slot = item.setdefault("slot", "story")
        def bad(words): self.wrong("items", name, words)
        if slot == "story":
            for field in ("bonus", "raises", "extra damage", "armor", "damage", "health"):
                if field in item: return bad(f'it has "{field}", but no slot, so nobody can wear it. Add for example slot = "trinket".')
        elif "bonus" in item and slot not in ("weapon", "armor"): bad('"bonus" is for weapons and armor. Use "armor", "damage", "health" or "raises" here.')
        elif "raises" in item and slot in ("weapon", "armor"): bad('"raises" doesn\'t work for weapons and armor. Use a trinket or something for the head.')
        elif "extra damage" in item and slot != "weapon": bad('"extra damage" only works for weapons. Use "damage" here.')

    # --- What the rules need of it ---

    def beast_id(self, name): return f"{self.id}/{name}" if name in self.monsters else name

    def beasts(self):
        """{id: Beast} of all its monsters."""
        found = {}
        for name, own in self.monsters.items():
            base = rules.BEASTS[own.get("like", "wolf")]
            fields = {"name": "title", "health": "health", "armor": "armor", "hit": "bonus", "damage": "dice", "kind of damage": "harm", "reach": "reach", "speed": "speed", "dodge": "dex", "mind": "will", "body": "body", "experience": "worth", "special": "special", "special name": "special_name"}
            changed = {to: own[field] for field, to in fields.items() if field in own} | {field: tuple(own[field]) for field in ("weak", "resists", "immune", "traits") if field in own}
            picture = own.get("picture", "")
            if self.picture(picture): changed["look"] = f"picture {self.picture(picture)}"
            elif picture in rules.BEASTS: changed["look"] = rules.BEASTS[picture].look
            elif picture: changed["look"] = f"figure {picture}"
            if "special" not in own: changed["special"] = {"dragon": "breath", "queen": "summon", "collector": "summon", "minotaur": "none", "troll": "none"}.get(own.get("like"), "") # As it is for the one it's like
            if changed["special"] == "summon": changed["summons"] = self.beast_id(own.get("summons", "bug"))
            found[f"{self.id}/{name}"] = dataclasses.replace(base, **changed)
        return found

    def magic(self):
        """{name: what it does} of all its items, in the form of ITEMS in quest_srd.py."""
        found = {}
        for id, own in self.items.items():
            fields = {"kind of damage": "harm", "extra damage": "dice", "only against": "only", "saves": "ward", "speed": "speed", "sees in the dark": "eyes", "light": "glows", "energy": "energy", "resists": "resists", "heals": "regrows", "quiet": "sneaks", "hard to hit": "blurs", "no critical hits": "solid"}
            about = {to: own[field] for field, to in fields.items() if own.get(field)}
            words = [f"{own[field]:+d} {field}" for field in ("armor", "damage", "health", "energy", "saves", "speed") if own.get(field)]
            if own.get("raises"): words.append(f"+{own['raises'][1]} {rules.STATS[own['raises'][0]]}")
            if own.get("extra damage"): words.append(f"{own['extra damage']} more {own.get('kind of damage', '')} damage".replace("  ", " ") + {"undead": " against the undead", "boss": " against bosses"}.get(own.get("only against"), ""))
            words += [say.format(own[field]) for field, say in (("sees in the dark", "sees {} more tiles in the dark"), ("light", "lights up {} tiles"), ("resists", "half damage from {}"), ("heals", "heals you a little each turn"), ("quiet", "advantage when you sneak"), ("hard to hit", "attacks on you have disadvantage until one hurts you"), ("no critical hits", "nobody lands a critical hit on you")) if own.get(field)]
            if own.get("about"): words.append(own["about"])
            found[own["name"]] = {"slot": own["slot"], "users": own.get("for", []), "level": own.get("found from danger", 99), "price": own.get("price", 0 if own["slot"] == "story" else 100), "bonus": own.get("bonus", 0), "text": ", ".join(words), "picture": self.picture(own.get("picture", "")), "own": True, "made": self.make_item(id), **about}
        return found

    def make_item(self, name):
        """A new one of its own items, or of the ones that are in every game. name: as stuff() has it after check()."""
        own = self.items.get(name)
        if not own:
            item = srd.ITEMS[name]
            return {"slot": item["slot"], "for": list(item["users"]), "bonus": item.get("bonus", 0), "name": name, "price": item["price"], "magic": True}
        made = {"slot": own["slot"], "for": list(own.get("for", [])), "bonus": own.get("bonus", 0), "name": own["name"], "price": own.get("price", 0 if own["slot"] == "story" else 100), "magic": True}
        if own.get("raises"): made.update(stat=own["raises"][0], bonus=own["raises"][1])
        gives = {what: own[what] for what in ("armor", "damage", "health") if own.get(what)}
        return {**made, "gives": gives} if gives else made

    def name_of_item(self, name): return self.items[name]["name"] if name in self.items else name


# --- All of them ---

def find_all():
    """Every campaign there is, the user's first. Reads all files again."""
    try: OWN.mkdir(parents=True, exist_ok=True) # So there is a folder to put them in
    except OSError as e: print(f"Quest Campaign Error: {type(e).__name__}")
    found = {}
    for folder, is_own in ((OWN, True), (SHIPPED, False)):
        try: inside = sorted((f for f in folder.iterdir() if f.is_dir() and not f.name.startswith((".", "_"))), key=lambda f: f.name.lower())
        except OSError: continue
        for each in inside: found.setdefault(each.name, Campaign(each, is_own))
    return list(found.values())


def find(id):
    """One of them by the name of its folder, or None."""
    if not id or Path(id).name != id or id.startswith("."): return None
    folder = next((f for f in (OWN / id, SHIPPED / id) if f.is_dir()), None)
    return Campaign(folder, folder.parent == OWN) if folder else None


in_use = None


def use(campaign):
    """Puts the monsters and items of this campaign into the rules, and takes the last one's out. None: only the game's own."""
    global in_use
    for table in (rules.BEASTS, srd.ITEMS):
        for name in [n for n, about in table.items() if (about.get("own") if isinstance(about, dict) else "/" in n)]: del table[name]
    in_use = campaign
    if campaign:
        rules.BEASTS.update(campaign.beasts())
        srd.ITEMS.update(campaign.magic())


def copy_example():
    """Puts the example into the user's folder under a new name, to change it. Returns the folder. Raises OSError."""
    number, goal = 1, OWN / "my-campaign"
    while goal.exists(): number, goal = number + 1, OWN / f"my-campaign-{number + 1}"
    goal.mkdir(parents=True)
    for file in sorted((SHIPPED / EXAMPLE).rglob("*")):
        to = goal / file.relative_to(SHIPPED / EXAMPLE)
        if file.is_dir(): to.mkdir(exist_ok=True)
        else: to.write_bytes(file.read_bytes().replace(b'title = "The Lighthouse', b'title = "My Lighthouse', 1) if file.name == "campaign.toml" else file.read_bytes())
    return goal


if __name__ == "__main__":
    for each in sys.argv[1:] or [str(c.folder) for c in find_all()]:
        campaign = Campaign(Path(each).resolve())
        print(f"{campaign.title}: " + ("ready to play." if campaign.works else f"{len(campaign.problems)} to fix."))
        for line in campaign.problems: print(f"  Fix: {line}")
        for line in campaign.notes: print(f"  Note: {line}")
