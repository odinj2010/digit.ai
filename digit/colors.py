"""The colors and the chest number that the user picks for Digit's body.

A character has these choices only if its effects.json has "colors" or "number", so other
.vrm files stay as they are. The energy color also reaches everything that comes out of the
character: jets, portals, the scan beam, the blade, the cannon and the cloak's outline.
"""
import colorsys
import copy
import random
import re
from pathlib import Path

from PyQt6.QtCore import QByteArray, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import QColorDialog, QComboBox, QFormLayout, QLabel, QPushButton, QSpinBox, QWidget

import bodies
from lore import DEFAULT_NUMBER, two_digits
from paths import CHARACTERS

PARTS = ("light", "dark", "energy")
CORE, EDGE = "#ffffff", "#2b7bff" # The shades beside the robot's normal energy color
DIMMEST = 0.6 # The energy color is light, so it can't be darker than this

SETS = { # White parts, black parts, face and energy. "" is the character's normal color
    "Original": ("", "", ""),
    "Stealth": ("#2b2f36", "#15171b", "#ff4438"),
    "Ember": ("#f0e6dc", "#3a2620", "#ff8a1f"),
    "Hero": ("#d62f35", "#f2b632", "#6fe3ff"),
    "Toxic": ("#3d4a3c", "#20251f", "#7dff3a"),
    "Royal": ("#5b3fa8", "#221a3d", "#ffcf4a"),
    "Bubblegum": ("#ffb9dc", "#7a3f74", "#f0189a"),
    "Ocean": ("#2f7fc4", "#12304d", "#5dffd6"),
    "Gold": ("#e8b037", "#8a5f1c", "#ffd861"),
}


# --- Working out the colors ---

def is_color(text):
    return isinstance(text, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", text) is not None


def _hsv(color):
    return colorsys.rgb_to_hsv(*(int(color[at:at + 2], 16) / 255 for at in (1, 3, 5)))


def _hex(hue, strength, light):
    return "#" + "".join(f"{round(255 * max(0.0, min(1.0, part))):02x}" for part in colorsys.hsv_to_rgb(hue % 1, max(0.0, min(1.0, strength)), light))


def glowing(color):
    """The same color, bright enough to be light."""
    hue, strength, light = _hsv(color)
    return color if light >= DIMMEST else _hex(hue, strength, DIMMEST)


def shades(energy, normal):
    """The core, middle and edge of a flame or a portal."""
    if energy == normal: return [CORE, energy, EDGE]
    hue, strength, light = _hsv(energy)
    return [CORE, energy, _hex(hue, strength * 1.3 + (0.1 if strength > 0.08 else 0), light * 0.78)]


def key(character):
    """What the choices for a character are saved under. All of Digit's bodies share theirs."""
    return Path(bodies.owner(character)).stem


def chosen(config, character):
    """The colors that the user picked for this character, such as {"energy": "#ff0000"}. Normal ones are left out."""
    every = config.get("colors")
    picked = every.get(key(character)) if isinstance(every, dict) else None
    return {part: picked[part].lower() for part in PARTS if is_color(picked.get(part))} if isinstance(picked, dict) else {}


def dress(effects, picked, number=DEFAULT_NUMBER):
    """The character's effects with these colors and this number in them."""
    if not ("colors" in effects or "number" in effects): return effects
    effects = copy.deepcopy(effects)
    if "number" in effects: effects["number"]["text"] = two_digits(number)
    if "colors" not in effects: return effects
    parts = effects["colors"]["parts"]
    for name, part in parts.items(): part["color"] = picked.get(name, part["normal"])
    energy = parts["energy"]
    energy["color"] = glowing(energy["color"])
    energy["normalShades"] = shades(energy["normal"], energy["normal"])
    energy["shades"] = shades(energy["color"], energy["normal"])
    for name in ("jets", "portal", "mischief"):
        if name in effects: effects[name]["colors"] = energy["shades"]
    for name in ("scan", "weapons"):
        if name in effects: effects[name]["color"] = energy["color"]
    if "cloak" in effects and energy["color"] != energy["normal"]:
        hue, strength, _ = _hsv(energy["color"])
        effects["cloak"]["color"] = _hex(hue, strength * 0.22, 1)
    return effects


def read_effects(character):
    """The effects.json of a character that may not be on the screen."""
    try:
        return bodies.read_effects(character) if character else {}
    except (OSError, ValueError):
        return {}


def looks_bad(energy):
    """Whether this color is so close to the red of the bad portals that they need another one."""
    hue, strength, _ = _hsv(energy)
    return strength > 0.35 and (hue * 360 >= 325 or hue * 360 < 28)


# --- Colors in words ---

def name(color):
    """A plain word for a color, that fits after "a"."""
    hue, strength, light = _hsv(color)
    hue *= 360
    if light < 0.24 or light < 0.32 and strength < 0.3: return "black"
    if strength < 0.12: return "white" if light > 0.8 else "gray"
    if 15 <= hue < 45 and light < 0.65: return "brown"
    if (hue < 15 or hue >= 340) and strength < 0.5 and light > 0.75: return "pink"
    if 36 <= hue < 50 and 0.5 < strength < 0.88 and light < 0.93: return "gold"
    for end, word in ((15, "red"), (42, "orange"), (70, "yellow"), (165, "green"), (178, "turquoise"), (255, "blue"), (290, "purple"), (340, "pink"), (361, "red")):
        if hue < end: return word


def describe(effects):
    """What the body and the eyes look like, for lore.py and persona.py, or {} if the character has no colors."""
    parts = effects.get("colors", {}).get("parts", {})
    if not all("color" in parts.get(part, {}) for part in PARTS): return {}
    light, dark, eyes = (name(parts[part]["color"]) for part in PARTS)
    return {"body": light if light == dark else f"{light} and {dark}", "eyes": eyes, "shape": bodies.shape(effects), "feet": bodies.feet(effects)}


# What the user may call a color. Qt knows about 140 more, such as "lime green" and "hot pink"
WORDS = {"red": "#e02b2b", "green": "#2fd64a", "blue": "#2f7bff", "yellow": "#ffdc2e", "orange": "#ff8a1f", "purple": "#9445f0", "pink": "#ff6fbf", "white": "#f4f5f7",
         "black": "#17191d", "gray": "#8a9099", "grey": "#8a9099", "brown": "#7a4b2a", "gold": "#e0ad3c", "golden": "#e0ad3c", "silver": "#c3c9d1", "turquoise": "#2fe0cf", "teal": "#13a89e",
         "cyan": "#3fe8ff", "neon green": "#4dff2b", "neon pink": "#ff3fc0", "neon blue": "#2fb4ff", "neon yellow": "#f2ff2b", "neon orange": "#ff7a14", "neon purple": "#b23cff", "bright red": "#ff2626",
         "bright green": "#3dff3d", "bright blue": "#2f8fff", "light red": "#ff7a7a", "light purple": "#c39bff", "dark purple": "#4b2387", "dark pink": "#c2338a", "dark yellow": "#b8960f", "mint": "#8dffcf",
         "rose": "#ff7a9c", "blood red": "#9c1414", "ice blue": "#bdefff", "baby blue": "#a8d8ff", "copper": "#b8693a", "bronze": "#a9743a", "army green": "#56613a", "burgundy": "#6e1a30", "charcoal": "#33373d"}
QT_WORDS = {word.lower(): word for word in QColor.colorNames() if word.lower() != "transparent"}
WORD = r"(?:#?[0-9a-f]{6}|[a-z]+(?: [a-z]+)?)"
CALLED = [ # What the user calls the parts
    ("energy", r"(?:eyes?|eye color|face|face and energy|energy|energy color|glow|glowing (?:parts|bits)|lights?|smile|mouth|jets?|boot jets|flames?|portals?|blade|sword|cannon|beam|lasers?)"),
    ("dark", r"(?:(?:black|dark) (?:parts?|bits?|sections?|areas?|pieces?|color)|(?:joints?|trim|details|accents?|neck|black|visor))"),
    ("light", r"(?:(?:white|light) (?:parts?|bits?|sections?|areas?|pieces?|color)|(?:body|body color|armou?r|shell|skin|suit|paint(?: job)?|plates|plating|outfit|white|color|colors|yourself))"),
]
ANY_PART = "|".join(words for _, words in CALLED)
PIECE = rf"(?:(?:your|the) )?(?:{ANY_PART}) (?:(?:to|in|into|as|be) )?(?:be )?(?:an? )?{WORD}"
START = r"(?:make|turn|change|paint|color|colour|set|give|switch|dye|i want|let's make|lets make)"
CHANGE = re.compile(rf"{START} (?:it so )?(?P<all>{PIECE}(?:(?:,| and|, and| with) {PIECE})*)", re.IGNORECASE)
GIVE = re.compile(rf"(?:give yourself|wear|i want(?: you to have)?)(?: some| an?)? (?P<color>{WORD}) (?P<part>{ANY_PART})", re.IGNORECASE)
WHOLE_BODY = re.compile(
    rf"(?:(?:turn|go|be|become)|(?:paint|turn|make|dye|color) (?:yourself|your (?:body|armou?r|shell))|(?:change|set|make|turn) (?:your|the) (?:body|colors?|body color|armou?r)(?: (?:to|into))?) (?P<light>{WORD}?)(?: and (?P<dark>{WORD}?))?(?: with (?P<energy>{WORD}?) (?:eyes|energy|glow|lights?|face))?", re.IGNORECASE)
NORMAL = re.compile(
    r"(?:(?:(?:go|change|switch|turn|put|set) (?:yourself |it )?)?back (?:to )?|reset |restore |(?:use|wear|show|give me|bring back|i want|change to|switch to) )"
    r"(?:(?:to|the|your|my|all) )*(?:(?:original|normal|old|default|usual|first|real) )?(?:colou?rs?|look|paint(?: job)?)(?: (?:back|again|to normal))*", re.IGNORECASE)
SET_WORDS = "|".join(SETS)
WEAR_SET = re.compile(rf"(?:(?:wear|use|put on|change to|switch to|try|show me|go|go to|change into|give me) )?(?:(?:the|your|a|in) )*(?P<set>{SET_WORDS}) (?:colou?rs?|colou?r set|set|look|mode|paint(?: job)?|outfit|theme)(?: on)?", re.IGNORECASE)
SPOKEN = {word: str(value) for value, words in enumerate(("zero oh o", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")) for word in words.split()}
TENS = {"twenty": 2, "thirty": 3, "forty": 4, "fourty": 4, "fifty": 5, "sixty": 6, "seventy": 7, "eighty": 8, "ninety": 9}
TEENS = {word: str(value) for value, word in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}
NUMBER_WORD = rf"(?:\d{{1,3}}|(?:{'|'.join([*SPOKEN, *TENS, *TEENS])})(?:[ -](?:{'|'.join(SPOKEN)}))?)"
CHEST = r"(?:(?:the|your) )?(?:chest )?(?:number|digits)(?: on (?:your|the) chest)?"
SET_NUMBER = re.compile(
    rf"(?:(?:change|set|make|switch|turn) {CHEST}(?: back)?(?: (?:to|into|be))? (?:number )?(?P<a>{NUMBER_WORD})"
    rf"|(?:put|write|wear|show|paint|use|print) (?:the )?(?:number )?(?P<b>{NUMBER_WORD})(?: (?:on|as) (?:your|the) (?:chest|body|(?:chest )?number))"
    rf"|(?:wear|be|you are now|you're now|your new number is|your number is now|be robot) (?:the )?(?:number )?(?P<c>{NUMBER_WORD}))", re.IGNORECASE)


def find_color(words):
    """The color with this name or number, or None."""
    words = re.sub(r"^(?:an?|the|some|to|in) ", "", words.strip().lower())
    if re.fullmatch(r"#?[0-9a-f]{6}", words): return "#" + words.lstrip("#")
    if words in WORDS: return WORDS[words]
    plain = words.replace(" ", "")
    if plain in QT_WORDS: return QColor(QT_WORDS[plain]).name()
    return None


def _part(words):
    return next(part for part, called in CALLED if re.fullmatch(called, words, re.IGNORECASE))


def _digits(words):
    words = words.lower().replace("-", " ").split()
    if words[0].isdigit(): return words[0].zfill(2) if len(words) == 1 and len(words[0]) <= 2 else ""
    if words[0] in TEENS: return TEENS[words[0]] if len(words) == 1 else ""
    if words[0] in TENS: return f"{TENS[words[0]]}{SPOKEN[words[1]] if len(words) > 1 else 0}"
    return "".join(SPOKEN[word] for word in words).zfill(2)


def find(text):
    """What the user wants to change: {"light": "#...", "number": "42"}, {"set": "Stealth"}, or None.
    text is without "please" and Digit's name. A color that nobody knows gives {"unknown": "its name"}."""
    text = re.sub(r"\s+", " ", text.replace("’", "'")).strip()
    text = re.sub(r"\bcolour", "color", text, flags=re.IGNORECASE)
    if match := SET_NUMBER.fullmatch(text):
        # "Be one" isn't about the number, but "be number one" is
        if match["c"] and not re.search(r"number|robot", text, re.IGNORECASE) and not re.match(r"wear", text, re.IGNORECASE): return None
        digits = _digits(match["a"] or match["b"] or match["c"])
        return {"number": digits} if digits else {"unknown number": match["a"] or match["b"] or match["c"]}
    if match := WEAR_SET.fullmatch(text): return {"set": match["set"].capitalize()}
    if NORMAL.fullmatch(text) and re.search(r"original|normal|old|default|usual|first|real|back|reset|restore", text, re.IGNORECASE): return {"set": "Original"}
    if (match := GIVE.fullmatch(text)) and find_color(match["color"]): return {_part(match["part"]): find_color(match["color"])}
    if match := WHOLE_BODY.fullmatch(text):
        found = {part: find_color(words) for part, words in match.groupdict().items() if words}
        if found and all(found.values()): return found
    if match := CHANGE.fullmatch(text):
        found = {}
        for piece in re.split(r",? and |, | with ", match["all"], flags=re.IGNORECASE):
            words = re.fullmatch(rf"(?:(?:your|the) )?(?P<part>{ANY_PART}) (?:(?:to|in|into|as|be) )?(?:be )?(?P<color>.+)", piece, re.IGNORECASE)
            if not words: return None
            color = find_color(words["color"])
            if not color: return {"unknown": words["color"]} if re.search(r"\b(?:color|paint)", text, re.IGNORECASE) else None
            found[_part(words["part"])] = color
        return found
    return None


def reply(change):
    """What Digit says when it puts this on."""
    if "unknown" in change: return f"I don't know the color \"{change['unknown']}\". Try a plain one like \"dark red\", or pick any color in Settings > Look."
    if "unknown number" in change: return "Only two digits fit on my chest. Pick one from 00 to 99."
    if "number" in change: return random.choice(REPLIES["number"]).format(number=change["number"])
    if "set" in change: return random.choice(REPLIES["Original" if change["set"] == "Original" else "set"]).format(set=change["set"])
    return random.choice(REPLIES[next(iter(change)) if len(change) == 1 else "light"])


REPLIES = {
    "light": ["Fresh paint! Don't touch, it's wet.", "New armor color. I look expensive.", "Ooh. This is my color."],
    "dark": ["New trim! It's all in the details.", "Joints repainted. I feel faster already."],
    "energy": ["New energy! My eyes, my jets and my blade all match now.", "Recalibrating my glow. How do my eyes look?"],
    "number": ["{number}. It suits me.", "New number, same me. {number} it is!", "{number} on my chest. I feel official."],
    "set": ["{set} it is. How do I look?", "Changed into {set}. I didn't even need a phone booth."],
    "Original": ["Back to factory paint. A classic."],
}


# --- Settings ---

class NumberBox(QSpinBox):
    """Two digits, also with a zero in front."""

    def __init__(self):
        super().__init__()
        self.setRange(0, 99)
        self.setWrapping(True)

    def textFromValue(self, value):
        return f"{value:02d}"


class ColorSettings(QWidget):
    """The colors and the number in Settings > Look. Digit wears each change at once, and the caller
    dresses it as before if the user doesn't save."""
    PICTURE = 230 # Pixels high
    CROP = (0.03, 0.13, 0.94, 0.82) # The part of a photo that Digit fills: left, top, width and height
    REFRESH_MS = 600

    def __init__(self, config, pet):
        super().__init__()
        self.pet = pet
        self.character = None
        self.choices = {} # For each character that was looked at
        self.config = config
        self.waiting = False
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)

        self.sets = QComboBox()
        self.sets.addItems([*SETS, "My own"])
        self.sets.activated.connect(self.use_set)
        form.addRow("Colors:", self.sets)
        self.buttons, self.titles = {}, {}
        for part in PARTS:
            button = self.buttons[part] = QPushButton()
            button.clicked.connect(lambda _, part=part: self.pick(part))
            self.titles[part] = QLabel()
            form.addRow(self.titles[part], button)
        self.number_title = QLabel("Number on the chest:")
        self.number = NumberBox()
        self.number.setValue(int(two_digits(config.get("robot_number"))))
        self.number.valueChanged.connect(self.try_on)
        form.addRow(self.number_title, self.number)
        self.picture = QLabel()
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addRow(self.picture)
        self.hint = QLabel("This character has its own colors, so there is nothing to pick here.")
        self.hint.setWordWrap(True)
        form.addRow(self.hint)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.take_picture)

    def show_character(self, character):
        """Offers what this character lets the user choose."""
        self.character = character or ""
        self.effects = read_effects(self.character)
        parts = self.effects.get("colors", {}).get("parts", {})
        self.normal = {part: parts[part]["normal"] for part in PARTS if part in parts}
        self.picks = self.choices.setdefault(key(self.character), chosen(self.config, self.character))
        for widget in (self.sets, *self.buttons.values(), *self.titles.values()): widget.setVisible(bool(self.normal))
        self.layout().labelForField(self.sets).setVisible(bool(self.normal))
        for widget in (self.number, self.number_title): widget.setVisible("number" in self.effects)
        self.hint.setVisible(not self.normal)
        self.hint.setText("This character has its own colors, so there is nothing to pick here." if self.character else "Colors and the number are for the 3D robot.")
        for part, title in self.titles.items(): title.setText(f"{parts.get(part, {}).get('title', part)}:")
        self.picture.setVisible(bool(self.normal))
        if not self.is_worn() and self.normal: # Not on the screen, so there is only the picture that came with it
            self.picture.setPixmap(QPixmap(str((CHARACTERS.parent / self.character).with_name("preview.png"))))
        self.refresh()
        self.try_on()

    def is_worn(self):
        """Whether this character is the one on the screen, which can show the changes."""
        return bool(self.pet and self.pet.body and self.pet.shown_character == self.character and self.pet.label.isHidden())

    def refresh(self):
        picked = self.picks
        for part, button in self.buttons.items():
            if part not in self.normal: continue
            color = picked.get(part, self.normal[part])
            swatch = QPixmap(48, 18)
            swatch.fill(QColor(color))
            button.setIcon(QIcon(swatch))
            button.setIconSize(swatch.size())
            button.setText(" Change...")
        same = next((name for name, colors in SETS.items() if {p: c for p, c in zip(PARTS, colors) if c} == picked), "My own")
        self.sets.setCurrentText(same)

    def use_set(self):
        if self.sets.currentText() in SETS:
            self.picks.clear()
            self.picks.update({part: color for part, color in zip(PARTS, SETS[self.sets.currentText()]) if color})
        self.refresh()
        self.try_on()

    def put(self, part, color):
        picked = self.picks
        if color == self.normal[part]: picked.pop(part, None)
        else: picked[part] = color
        self.refresh()
        self.try_on()

    def pick(self, part):
        before = self.picks.get(part, self.normal[part])
        dialog = QColorDialog(QColor(before), self)
        dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog) # Windows' own shows nothing until OK
        dialog.setWindowTitle(self.titles[part].text().rstrip(":"))
        dialog.currentColorChanged.connect(lambda color: self.put(part, color.name()))
        dialog.adjustSize()
        window, screen = self.window().frameGeometry(), self.window().screen().availableGeometry()
        if window.right() + dialog.width() + 24 < screen.right(): dialog.move(window.right() + 8, window.top()) # Beside the picture, not over it
        elif window.left() - dialog.width() - 24 > screen.left(): dialog.move(window.left() - dialog.width() - 24, window.top())
        if not dialog.exec(): self.put(part, before)
        dialog.deleteLater()

    def try_on(self):
        if self.is_worn() and self.normal: self.pet.dress(self.picks, self.number_text())
        QTimer.singleShot(80, self.take_picture)

    def number_text(self):
        return f"{self.number.value():02d}"

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start(self.REFRESH_MS)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.timer.stop()

    def take_picture(self):
        """Digit as it looks right now, large enough to see the colors."""
        if self.waiting or not self.isVisible() or not self.is_worn() or self.pet.photo.is_active: return
        self.waiting = True
        QTimer.singleShot(5000, self.stop_waiting) # An answer can get lost
        self.pet.body.shoot(None, round(2 * self.PICTURE / self.CROP[3]), self.show_picture)

    def stop_waiting(self):
        self.waiting = False

    def show_picture(self, address):
        try:
            self.waiting = False
            picture = QPixmap()
            if address and picture.loadFromData(QByteArray.fromBase64(address.split(",", 1)[1].encode())):
                left, top, wide, tall = self.CROP
                picture = picture.copy(round(left * picture.width()), round(top * picture.height()), round(wide * picture.width()), round(tall * picture.height()))
                picture.setDevicePixelRatio(2)
                self.picture.setPixmap(picture)
        except RuntimeError:
            pass # The window closed meanwhile

    def save(self, config):
        """Puts the choices for the character that will be worn into config."""
        every = dict(config["colors"]) if isinstance(config.get("colors"), dict) else {}
        for character, picked in self.choices.items(): every[character] = picked
        config["colors"] = {character: picked for character, picked in every.items() if picked}
        config["robot_number"] = self.number_text()
