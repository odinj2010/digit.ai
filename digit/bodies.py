"""Digit's bodies. A body is a shell for the same Digit: its memory, voice, personality, colors, number and
lair stay, and only its shape and the way it moves change.

A body is a folder in characters/ with a .vrm file and an effects.json that has "body". Nothing else lists
them, so a new folder is enough. "like" names another body, and what the new one doesn't bring itself, it
takes from there: effects, animations and sounds. null in the effects.json leaves an effect out. "build" is
how large the body is and how it moves, see BUILD. See "Bodies" in GEMINI.md.
"""
import functools
import json
import re
from dataclasses import dataclass
from pathlib import Path

from paths import CHARACTERS

FIRST = "digit" # The folder of the body that Digit came with. Colors and the lair are saved under it
BUILD = {"size": 1.0,     # Its height, compared to the size in Settings
         "width": 0.9,    # The window's width, compared to the body's height
         "half": 0.15,    # From its middle to its side while it walks, compared to its height
         "pace": 1.0,     # How fast it walks, compared to the first body
         "sinks": 0.3,    # How far its head goes down when it sits, compared to its height
         "stride": 1.15}  # Meters that one loop of its walk animation covers, for a body of 1.6 m
SHAPE = "small" # In "a small white and black robot"


@dataclass(frozen=True)
class Body:
    folder: str
    title: str # In Settings and in the chat
    character: str # The value of the "character" setting
    about: str = "" # One sentence, for Settings
    words: tuple = () # More names that the user may call it
    order: float = 0

    @property
    def picture(self): return CHARACTERS / self.folder / "preview.png"


def _where(character):
    """The folder of a .vrm file. A relative path starts from Digit's folder."""
    return (CHARACTERS.parent / character).parent


@functools.lru_cache(maxsize=64)
def _own_effects(folder):
    """What its effects.json says, or {} without one. Raises ValueError if it can't be read."""
    try: text = (folder / "effects.json").read_text(encoding="utf-8")
    except FileNotFoundError: return {}
    effects = json.loads(text)
    if not isinstance(effects, dict): raise ValueError("it isn't a list of effects in { }")
    if "body" in effects and not isinstance(effects["body"], dict): raise ValueError('"body" needs { }')
    return effects


def _folders(folder):
    """This folder, then the ones that it takes things from."""
    found = [folder]
    while True:
        base = _own_effects(found[-1]).get("body", {}).get("like")
        if not base: return found
        following = CHARACTERS / Path(str(base)).name
        if following in found or not (following / "effects.json").is_file():
            raise ValueError(f'"like" names {base}, which is no other body')
        found.append(following)


def read_effects(character):
    """The effects of a character, with those of the body that it is like. Raises OSError or ValueError."""
    folder = _where(character)
    effects = {}
    for each in reversed(_folders(folder)): effects.update(_own_effects(each))
    effects = {name: value for name, value in effects.items() if value is not None}
    if "body" in effects and "number" in effects:
        # The digits have the shape of one chest, so they don't fit another body
        if not (folder / Path(effects["number"].get("file", "number.glb")).name).is_file(): del effects["number"]
    return json.loads(json.dumps(effects)) # A copy, because the colors are put into it


def files(character, kind, ending):
    """{name: path} of the "animations" or "sounds" of a character, with those of the body that it is like."""
    found = {}
    try: folders = _folders(_where(character))
    except (OSError, ValueError): folders = [_where(character)]
    for folder in reversed(folders):
        found.update({path.stem: path for path in sorted((folder / kind).glob(f"*{ending}"))})
    return found


def is_body(character):
    """Whether this character is Digit itself in one of its bodies, and not somebody else."""
    try: return bool(character) and "body" in _own_effects(_where(character))
    except (OSError, ValueError): return False


def owner(character):
    """The name that things are saved under which stay when Digit changes its body."""
    return f"characters/{FIRST}/{FIRST}.vrm" if is_body(character) else character or ""


def build(effects):
    """BUILD with this character's own numbers in it. Unusable ones are left out."""
    own = effects.get("build")
    own = own if isinstance(own, dict) else {}
    return {name: float(own[name]) if isinstance(own.get(name), (int, float)) and own[name] > 0 else normal for name, normal in BUILD.items()}


def shape(effects):
    return str(effects.get("body", {}).get("shape", SHAPE))


def feet(effects):
    """What it stands on: "boots" or "treads". The jets are in the boots or under the treads."""
    return "treads" if effects.get("treads") else "boots"


def every():
    """All bodies, the first one first."""
    found = []
    for path in sorted(CHARACTERS.glob("*/effects.json")):
        try:
            about = _own_effects(path.parent).get("body")
            if about is None: continue
            models = sorted(path.parent.glob("*.vrm"))
            if not models: raise ValueError("it has no .vrm file")
            _folders(path.parent)
            found.append(Body(path.parent.name, str(about.get("title") or path.parent.name.capitalize()), models[0].relative_to(CHARACTERS.parent).as_posix(),
                              str(about.get("about", "")), tuple(str(word).lower() for word in about.get("words", ())), float(about.get("order", 1))))
        except (OSError, ValueError, TypeError) as e:
            print(f"Body skipped ({path.parent.name}): {e}")
    return sorted(found, key=lambda body: (body.folder != FIRST, body.order, body.title))


def worn(character):
    """The body that this character is, or None."""
    return next((body for body in every() if body.character == character), None)


# --- In the chat ---

BODY = r"(?:body|bodies|shell|chassis|frame|form)"
ANOTHER = re.compile(
    rf"(?:change|switch|swap|try|use|put on|get|wear)(?: (?:in)?to)? (?:(?:your|a|an|into|to|the|another|different|new|other|next) )*{BODY}(?: please)?"
    rf"|(?:show|give) me (?:(?:your|a|an|the|another|different|new|other|next) )+{BODY}", re.IGNORECASE)
WHICH = re.compile(
    rf"(?:what|which)(?: other| different)? {BODY} (?:do|can|have) you (?:have|got|wear|use|change into|switch to)|(?:show me|list|what are) (?:all )?(?:your|the) (?:other )?bodies"
    rf"|(?:do you have|have you got|can you (?:change|switch|swap|use|wear)) (?:(?:your|a|an|any|other|another|different|more|into|to) )*{BODY}|how many bodies do you have", re.IGNORECASE)


def find(text):
    """What the user wants: "which", "next", the folder of a body, or None. text is without "please" and Digit's name."""
    text = re.sub(r"\s+", " ", text.replace("’", "'")).strip(" .!?")
    if WHICH.fullmatch(text): return "which"
    if ANOTHER.fullmatch(text): return "next"
    for body in every():
        names = {body.title.lower(), body.folder.lower(), *body.words}
        name = rf"(?:{'|'.join(re.escape(each) for each in sorted(names, key=len, reverse=True))})"
        # A name alone can mean something else, as in "be original", so "body" has to be there or the change
        if re.fullmatch(rf"(?:(?:change|switch|swap|turn|transform|go|get)(?: yourself| back)*|(?:change|switch|swap|turn|set) your {BODY}) (?:in)?to (?:(?:the|your|a|an) )*{name}(?: (?:{BODY}|one|robot|mode))?"
                        rf"|(?:(?:use|wear|put on|try|show me|i want|be|give me|bring back|go) )?(?:(?:the|your|a|an) )*{name} {BODY}", text, re.IGNORECASE):
            return body.folder
    return None


def list_them(current):
    """What Digit says about its bodies."""
    others = [body.title for body in every() if body.character != current]
    if not others: return "Just this one so far. It's a good one, though."
    names = others[0] if len(others) == 1 else f"{', '.join(others[:-1])} and {others[-1]}"
    here = worn(current)
    return (f"This is my {here.title} body. I also have {names}." if here else f"I have {names}.") + f" Say \"change into {others[0]}\"."


def facts(text, current):
    """What the model has to know when the user asks about Digit's bodies."""
    if not re.search(rf"\b{BODY}\b|\byou look\b", text, re.IGNORECASE) or not is_body(current): return []
    here, others = worn(current), [body.title for body in every() if body.character != current]
    if not here or not others: return []
    return [f"You are always the same Digit, but you can change your body. You wear the one called {here.title} now. You also have: {', '.join(others)}. The user says \"change into {others[0]}\"."]
