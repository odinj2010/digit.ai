"""Digit's plant. It finds a seedling once, like WALL-E, and that stays the only one it ever has.

- plant_life.py has the plant itself, and what Digit has learned about taking care of it.
- Plant is Digit's side: when it looks after the plant, the trips to its room, the watering can, the
  lamp in its chest, and what it says. The care is Digit's own job, but the user can help and teach it.

The plant is only as neglected as Digit neglects it. While Digit can't care for it (it is closed,
asleep, busy with focus time or a game, or wears another character), the plant rests and can't die.
If it does die, only the Dewdrop of Dawn from a dungeon in Desktop Quest brings it back.

It lives in Digit's room, which is pet.lair when that is open, and otherwise behind a portal.
draw_at_home() draws it there. Only for a character whose effects.json has "plant" under "movies".
"""
import math
import random
import re
import sys
import time

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

import typing_sense
from plant_life import Gardener, Life

HOUR, DAY = 3600, 86400
NAMES = ["Fernando", "Leaf Erikson", "Photo Cynthia", "Sir Leafington", "Sprocket", "Wall-Ivy", "Pixel", "Herb", "Chlorophil", "Baud", "Captain Chlorophyll", "Twiggy", "Robert Plant", "Bitroot"]
DEWDROP = "Dewdrop of Dawn" # The item from Desktop Quest that revives the plant

# --- Words ---

FOUND = ["A plant! A real one! It's so small. I'm calling it {name}, and I'm keeping it. Forever. There is only one of it.", "Look! It's alive! Something is growing on your desktop. Its name is {name}, and I'm going to take care of it."]
WATERS = ["Drink up, {name}.", "There you go, {name}. Not too much. I read that somewhere.", "One can of water for {name}. None for me. I'd short out.", "Slow down, {name}. Nobody is taking it away."]
SAVES = ["{name}! Oh no. I forgot you. Hold on, water is coming!", "Look at you, {name}. All droopy. That's my fault. Here, drink.", "I'm so sorry, {name}. I had one job."]
LIGHTS = ["Time for some light, {name}. This screen is basically a small sun.", "Here, {name}. Soak up those pixels."]
VISITS = ["*whispers* Grow, {name}. Grow.", "*whispers* You're doing great, {name}.", "*whispers* And that, {name}, is what a taskbar is.", "*whispers* Did I tell you about the time I beat a virus, {name}?"]
UNSURE = {"water": ["Hmm. Is {name} thirsty? I'll try {what} and see what happens.", "I'm new at this, {name}. Let's try {what}."],
          "light": ["{name}, do you want light? I'll try {what}.", "Let me see what my lamp does. {What}, {name}."],
          "food": ["What do plants eat? I'll try {what}.", "Dinner experiment, {name}: {what}."], "pot": ["Roots are coming out of the pot. Is that... normal? I'll try a bigger one."]}
SURE = {"water": ["{Sign}. That means {what}. I know that now.", "{What} for {name}. Exactly right."],
        "light": ["{Sign}, so it gets {what}. I'm its sun.", "Lamp on, {name}. {What}, fresh from my chest."],
        "food": ["{Sign}. {What}, coming up.", "Dinner, {name}. {What}, as always."], "pot": ["The roots peek out. New pot, {name}! You're moving up in the world."]}
NOTHING = ["{Sign}. No water today, {name}. I know that now.", "All good, {name}. I'm learning when to leave you alone."]
TIRED = ["My battery is too low for the lamp, {name}. I need some sleep first."]
THANKS = ["You helped {name}! It says thank you. So do I.", "Good help! {name} likes you."]
NOTED = ["Oh! {Sign}, and you gave it {what}. I'm remembering that.", "Wait, let me write that down. {Sign}: {what}. Got it, teacher."]
UNDERSTOOD = ["I figured something out about {name}! {lesson}", "Science! {lesson}"]
OOPS = {"water": ["{What}? That was wrong. I won't do that to {name} again.", "Note to self: {what} didn't work, {name}."],
        "light": ["{What} didn't suit {name}. Noted.", "Lamp lesson learned, {name}. Not like that."], "food": ["{What} didn't suit {name}. Noted."], "pot": ["{name} doesn't like its old pot. Noted."]}
FLOOD = ["That's a lot of water. There's a puddle in the pot now. Please let {name} dry first.", "Whoa! {name} can't swim. No more water for a while, okay?"]
ENOUGH = ["Too much, too much! {name} has had enough of that."]
WORRY = {"thirst": ["{name} is all dry and getting worse. It needs water, please!", "I'm worried about {name}. It's so dry. Can you help me water it?"],
         "water": ["I'm worried about {name}. It's standing in a puddle, and it's getting worse. No more water, please.", "{name} is drowning! It has to dry. Please don't water it now."],
         "dark": ["{name} is fading. It needs my light, and I'm so low on energy. I should sleep.", "It's too dark for {name}, and it's getting worse. I need energy for my lamp."],
         "food": ["{name} got far too much food, and it's getting worse. Nothing more for now, please."]}
FLOWERS = ["It's flowering! {name} is flowering! Look at it!"]
DIED = {"thirst": ["{name}? ... It's all dry. I forgot to water it. I'm so sorry, little one."], "water": ["{name}? ... It drowned. It got so much water. I'm so sorry, little one."],
        "dark": ["{name}? ... It had no light left. I was supposed to be its sun."], "food": ["{name}? ... It got too much food. I only wanted to help."]}
HOPE = f"But I read about something. The {DEWDROP}. It lies in a dungeon of our Desktop Quest, and it can bring {{name}} back. Shall we go and get it?"
REVIVES = [f"I have it. The {DEWDROP}. Please, {{name}}. Please."]
IS_BACK = ["{name}? {name}! It's green! It's alive! You brought it back!", "Look! A leaf! {name} is back! I'm never letting it down again."]
SHOWS = {"well": ["This is {name}! {age}. Isn't it beautiful?", "Ta-da! {name}, {leaves} leaves and counting. I counted them twice."],
         "thirsty": ["Here's {name}. It's a bit droopy. I'll water it right away."], "ill": ["This is {name}. It isn't doing well. I should have looked after it better."],
         "soggy": ["Here's {name}. It's standing in a puddle. It needs to dry."], "dead": ["This is {name}. ... I kept the pot. I'm not giving up on it."], "bloom": ["Look, look, look! {name} has a flower!"]}
CAUSES = {"thirst": "It got no water", "water": "It got too much water", "dark": "It got no light", "food": "It got too much food"}

# --- What the user can say ---

PLANT = r"(?:(?:your|the|that|this|digit's|our|ur) (?:(?:little|small|own|poor|new|cute|beloved|old|dead) )*(?:plant|sprout|seedling|flower|plant friend|green friend)|(?:NAME)(?: the plant)?)"
IT = r"(?:PLANT|it|him|her)"
SAID = {
    "show": r"(?:show (?:me |us )?PLANT|(?:can|could|may) (?:i|we) (?:please )?(?:see|look at|meet) PLANT|let me (?:see|look at|meet) PLANT|i (?:want|wanna|would like|'d like) (?:to )?(?:see|meet) PLANT"
            r"|(?:go )?(?:and )?(?:get|grab|fetch|bring)(?: me)? PLANT(?: (?:out|here|over|over here|to me|from your (?:room|lair|place)))?|take out PLANT|take PLANT out)(?: again)?",
    "where": r"where(?:'s| is| did you (?:put|leave)| do you keep) PLANT(?: now| at)?|(?:is|do you keep) PLANT (?:in|at) (?:your|the) (?:room|lair|home|place)",
    "how": r"how(?:'s| is| are) PLANT(?: (?:doing|today|now|feeling|holding up|these days))*|(?:is|was) PLANT (?:okay|ok|alright|all right|fine|healthy|happy|thirsty|dry|sick|ill|dying|dead|alive|still alive|well|growing|bigger|doing (?:okay|ok|well|fine|good))(?: today| now| yet)?"
           r"|(?:what(?:'s| is) up with|what about|tell me (?:more )?about|status of|check on|check) PLANT|did PLANT (?:die|grow|flower|bloom)|(?:how|when) did PLANT die|what happened to PLANT|nice plant|cute plant",
    "age": r"how (?:old|big|tall) is PLANT|(?:how many leaves|does) (?:does )?PLANT (?:have|have a flower|have flowers)|when did you (?:find|get) PLANT|how long have you had PLANT",
    "care": r"(?:do|did|will|would) you (?:still |always |really |even )?(?:water|take care of|care for|look after|feed|forget|love|like|talk to)(?: about)? PLANT(?: (?:today|yesterday|every day|yet|enough|properly))?|when did you (?:last )?water PLANT(?: last)?|(?:does|is it time) PLANT need (?:water|anything|light)",
    "name?": r"(?:what(?:'s| is) (?:PLANT(?:'s)? (?:name|called)|the name of PLANT)|what (?:do|did) you (?:call|name) PLANT|what is PLANT called|(?:does|did) (?:PLANT have|you give PLANT) a name)",
    "water": r"(?:(?:go |please |now |go and |you (?:should|have to|need to|must|better) |you'd better |time to |it's time to |don't forget to |remember to |can you |did you forget to )*water PLANT(?: (?:please|now|again|more|today|a bit|a little))*|PLANT (?:needs|wants) (?:some |more )?(?:water|a drink)|PLANT(?:'s| is) (?:thirsty|dry|dying|wilting|drooping)|give PLANT (?:some |more |a )*(?:water|drink))",
    "feed": r"(?:go |please |now |go and |you (?:should|have to|need to|must) |time to |don't forget to )*(?:feed PLANT|give PLANT (?:some |more |a )*(?:food|fertilizer|plant food))(?: (?:please|now|again|too))*|PLANT (?:needs|wants) (?:some |more )?(?:food|fertilizer)|PLANT(?:'s| is) hungry",
    "pot": r"(?:give PLANT|PLANT needs|put PLANT in(?:to)?|get PLANT|move PLANT (?:in)?to) a (?:new|bigger|larger|big) pot|re-?pot PLANT",
    "help": r"(?:(?:can i|let me|i want to|i wanna|i'll|i will|i'm going to|i'd like to) (?:help (?:you )?)?(?:water|feed|give (?:some )?water to) PLANT|(?:can i|let me|i want to) help (?:you )?with PLANT)",
    "light": r"(?:put|take|bring|move|carry) PLANT (?:in|into|to|out in) the (?:sun|light|sunlight|window)|(?:give PLANT|PLANT needs) (?:some |more |a little |a bit of |your )*(?:sun|light|lamp|sunlight|sunshine)|(?:shine|make) (?:some )?(?:light )?(?:on|for) PLANT|(?:give|shine) (?:some |a little |your |more )*light (?:to|on|for) PLANT|(?:turn|switch) on (?:your|the) (?:grow |plant )?(?:lamp|light) for PLANT|(?:shine|use) your (?:grow |plant )?(?:lamp|light) (?:on|for) PLANT",
    "visit": r"(?:go )?(?:and )?(?:take care of|look after|care for|tend(?: to)?|visit|talk to|sing to|say (?:hi|hello) to|be nice to) PLANT",
    "home": r"(?:put|take|bring|carry) (?:away )?PLANT(?: (?:away|back|home|down|back (?:home|to your (?:room|lair))|to your (?:room|lair)|in your (?:room|lair)|off(?: your head)?))?|put away PLANT|no more plant|hide PLANT",
    "never": r"(?:throw|toss|chuck) (?:away |out )?PLANT(?: (?:away|out|in the (?:trash|bin|garbage|recycle bin)))?|(?:kill|destroy|burn|shoot|slice|delete|eat|lose|drop|get rid of|smash|cut) PLANT|(?:let|make) PLANT (?:die|dry out)|(?:stop|quit|don't|do not) (?:watering|water|feeding|feed|taking care of|take care of) PLANT",
    "learned": r"what (?:have|did|do) you (?:learn(?:ed)?|know|find out) about (?:PLANT|plants|plant care|gardening|watering(?: PLANT)?|taking care of (?:PLANT|plants))(?: so far)?|how do you (?:know (?:when|how(?: much)?|what) to (?:water|feed|give|do|light)(?: up)?(?: it| PLANT| for PLANT)?|(?:take care of|care for|look after|water) PLANT)|(?:who|did i) (?:taught|teach|show|showed) you (?:how |when )?to (?:water|take care of|look after|care for) PLANT|are you (?:a good gardener|good with plants)",
    "unlearn": r"forget (?:everything |all )?(?:(?:that )?you(?:'ve)? (?:know|learned|learnt)|what you(?:'ve)? (?:know|learned|learnt)) about (?:PLANT|plants|plant care|gardening|watering PLANT)",
    "revive": r"(?:(?:please |can you |can we |let's |we (?:have to|need to|must) |i want to )*(?:revive|resurrect|save|bring back|heal|fix|cure) PLANT(?: back)?(?: to life)?|bring PLANT back(?: to life)?|(?:how (?:can|do) (?:i|we|you)|(?:can|could) (?:i|we|you)|is there (?:a|any) way to) (?:revive|resurrect|save|bring back|heal) PLANT(?: back)?(?: to life)?|(?:can|will) PLANT (?:come back|be (?:revived|saved))(?: to life)?|use the (?:dewdrop|dew drop)(?: of dawn)?(?: on PLANT)?|(?:what(?:'s| is)|where(?:'s| is)|do (?:we|you|i) have) (?:the |a )?(?:dewdrop|dew drop)(?: of dawn)?)",
    "goodbye": r"say (?:goodbye|good bye|farewell) to PLANT(?: forever)?|let PLANT go|set PLANT free|release PLANT",
    "find": r"(?:(?:go )?(?:find|get|look for|grow|show me|plant|adopt) (?:me )?(?:(?:a|an|some|another|your|new|little|small|fresh) )+(?:plant|sprout|seedling|seed))(?: (?:for (?:you|yourself|me)|again))?|(?:do|did) you (?:still )?(?:have|own|keep|find) (?:(?:a|any) )?(?:plants?|seedling|sprout)|have you got a plant",
    "head": r"(?:what(?:'s| is)|is) (?:that )?(?:(?:thing|a plant|a flower) )?on your head|what are you (?:holding|carrying|wearing on your head)",
}
NAMING = re.compile(r"(?:(?:please )?(?:call|name|rename) PLANT|PLANT(?:'s)?(?: new)? name (?:is|should be)|PLANT (?:is|should be) (?:called|named)|change (?:the name of PLANT|PLANT'?s? name) to)(?: to)?(?: as)? (?P<new>[^.!?]{1,30})".replace("PLANT", "(?:(?:your|the|that|our|this) (?:(?:little|small|new|own) )*(?:plant|sprout|seedling|flower)|(?:NAME))"), re.IGNORECASE)
# For commands.MOVES, so that a trick of the user can have it as a step
MOVES = [(r"show (?:me )?your plant", "plant:show", ""), (r"water your plant", "plant:water", ""), (r"give your plant (?:some )?light", "plant:light", ""), (r"find a plant", "plant:find", "")]
YES = re.compile(r"(?:yes|yeah|yep|yup|sure|do it|ok|okay|go ahead|confirm)(?:[ ,].{0,20})?", re.IGNORECASE)


IS_WINDOWS = sys.platform == "win32"

# --- Pictures. The same plant in 3D is in assets/web-src/plant.js ---

EFFECT = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
GREEN, PALE, BROWN = QColor("#6fd05a"), QColor("#d5df7a"), QColor("#9a6b3a")
POTS = {1: 1.0, 2: 1.22, 3: 1.45} # How big each pot is


def blend(one, two, share):
    return QColor.fromRgbF(*(a + (b - a) * share for a, b in zip(one.getRgbF()[:3], two.getRgbF()[:3])))


def leaf_places(look):
    """(side, how high on the stem from 0 to 1, how long) for each leaf, in the plant's own unit."""
    count = look["leaves"]
    pairs = count // 2
    for i in range(count):
        pair, side = i // 2, (-1, 1)[i % 2]
        if look["dead"] and i % 3 == 1 and count > 2: continue # They fell off
        yield side, 1 - 0.68 * pair / max(1, pairs), 0.34 * (1 - 0.14 * (pair == 0 and pairs > 1)) * (1 + 0.05 * (pair % 2)), pair


def paint(painter, unit, look, sway=0.0):
    """Draws the plant with the middle of its pot's bottom at (0, 0). unit: pixels, the smallest pot is 0.38 of it high."""
    painter.save()
    painter.scale(unit / 100, unit / 100)
    droop, pot = look["droop"], POTS[look["pot"]]
    earth = -36 * pot
    color = blend(blend(GREEN, PALE, look["pale"]), BROWN, look["brown"])
    dark = color.darker(145)
    tall = 100 * look["tall"]
    top = QPointF(3 * sway + 20 * droop, earth - 2 - tall * (1 - 0.3 * droop))
    bend = QPointF(-3 + 3 * droop, earth - 2 - tall * (0.62 + 0.25 * droop))
    root = QPointF(0, earth)
    painter.setPen(QPen(blend(QColor("#3f9a3a"), BROWN, look["brown"]), 5, cap=Qt.PenCapStyle.RoundCap))
    stem = QPainterPath(root)
    stem.quadTo(bend, top)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(stem)
    for side, up, long, pair in reversed(list(leaf_places(look))):
        at = stem.pointAtPercent(max(0.05, min(1, up)))
        painter.save()
        painter.translate(at)
        painter.rotate(side * (-14 + 5 * pair + 78 * droop) + sway * 2)
        painter.scale(side * long * 100, long * 100 * (1 - 0.35 * look["brown"]))
        leaf = QPainterPath(QPointF(0, 0))
        leaf.cubicTo(QPointF(0.25, -0.42), QPointF(0.8, -0.4), QPointF(1, 0.02))
        leaf.cubicTo(QPointF(0.7, 0.22), QPointF(0.25, 0.2), QPointF(0, 0))
        painter.setPen(QPen(dark, 0.045))
        painter.setBrush(color)
        painter.drawPath(leaf)
        painter.setPen(Qt.PenStyle.NoPen)
        if look["hungry"]: # Yellow spots
            painter.setBrush(QColor("#ffe23c"))
            for spot_x, spot_y in ((0.36, -0.1), (0.58, -0.2), (0.7, 0.0)): painter.drawEllipse(QPointF(spot_x, spot_y), 0.07, 0.07)
        if look["hot"]: # Brown tips
            painter.setClipPath(leaf)
            painter.setBrush(QColor("#b0672c"))
            painter.drawRect(QRectF(0.74, -0.5, 0.4, 1))
        painter.restore()
    if look["bloom"] > 0.05:
        painter.save()
        painter.translate(top)
        size, open_ = 6 + 11 * look["bloom"], look["bloom"]
        painter.setPen(QPen(QColor("#b03a6b"), 1.2))
        painter.setBrush(QColor("#ff7fb0"))
        if open_ < 0.45: painter.drawEllipse(QPointF(0, -size * 0.7), size * 0.6, size)
        else:
            for i in range(6):
                painter.save()
                painter.rotate(i * 60 + sway * 3)
                painter.drawEllipse(QPointF(0, -size * 0.85), size * 0.5, size * 0.75)
                painter.restore()
            painter.setBrush(QColor("#ffd23c"))
            painter.drawEllipse(QPointF(0, 0), size * 0.45, size * 0.45)
        painter.restore()
    if look["roots"]:
        painter.setPen(QPen(QColor("#d8c3a0"), 2.6, cap=Qt.PenCapStyle.RoundCap))
        for side, low in ((-1, -20), (1, -12), (-1, -8)):
            path = QPainterPath(QPointF(side * 15 * pot, low * pot))
            path.quadTo(QPointF(side * 25 * pot, (low - 4) * pot), QPointF(side * 26 * pot, min(-1, (low + 9) * pot)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
    painter.save()
    painter.scale(pot, pot)
    tin = QLinearGradient(-19, 0, 19, 0)
    for at, shade in ((0, "#8d98a5"), (0.3, "#dfe6ee"), (0.6, "#aab4c0"), (1, "#6d7783")): tin.setColorAt(at, QColor(shade))
    painter.setPen(QPen(QColor("#59626d"), 1.5))
    painter.setBrush(tin)
    painter.drawPolygon(QPointF(-19, -36), QPointF(-16, -1), QPointF(16, -1), QPointF(19, -36))
    painter.setBrush(QColor(("#c0563b", "#3f7fb8", "#8257b5")[look["pot"] - 1]))
    painter.drawPolygon(QPointF(-18.2, -27), QPointF(-16.9, -13), QPointF(16.9, -13), QPointF(18.2, -27))
    painter.setBrush(blend(QColor("#a5835c"), QColor("#432a1b"), look["wet"]))
    painter.drawEllipse(QPointF(0, -36), 19, 5)
    painter.setPen(Qt.PenStyle.NoPen)
    if look["crusty"]:
        painter.setBrush(QColor("#f2efe6"))
        for x, y in ((-12, -36), (-6, -38), (-3, -34), (5, -37), (9, -34.5), (13, -36.5)): painter.drawEllipse(QPointF(x, y), 2.4, 1.2)
    if look["puddle"]:
        painter.setBrush(QColor(110, 190, 255, 215))
        painter.drawEllipse(QPointF(0, -36), 17, 4.2)
        painter.setBrush(QColor(255, 255, 255, 150))
        painter.drawEllipse(QPointF(-6, -37), 5, 1)
    painter.restore()
    painter.setPen(QPen(blend(QColor("#3f9a3a"), BROWN, look["brown"]), 5, cap=Qt.PenCapStyle.RoundCap))
    painter.drawLine(root, QPointF(root.x() - 0.3, root.y() - 5)) # The stem comes out of the earth
    painter.restore()


def draw_needs(painter, unit, look, needs):
    """Little signs above the plant, so the user sees at a glance what it misses. Digit has to learn that from the plant."""
    if not needs: return
    painter.save()
    painter.scale(unit / 100, unit / 100)
    painter.translate(-13 * (len(needs) - 1), -36 * POTS[look["pot"]] - 100 * look["tall"] - 34)
    for need in needs:
        painter.setPen(QPen(QColor(20, 26, 34, 170), 1.5))
        painter.setBrush(QColor(255, 255, 255, 235))
        painter.drawEllipse(QPointF(0, 0), 11.5, 11.5)
        painter.setPen(Qt.PenStyle.NoPen)
        if need == "water":
            painter.setBrush(QColor("#2f8fe0"))
            drop = QPainterPath(QPointF(0, -8))
            drop.cubicTo(QPointF(2, -3), QPointF(6, 0), QPointF(5, 3.5))
            drop.cubicTo(QPointF(4, 8), QPointF(-4, 8), QPointF(-5, 3.5))
            drop.cubicTo(QPointF(-6, 0), QPointF(-2, -3), QPointF(0, -8))
            painter.drawPath(drop)
        elif need == "light":
            painter.setBrush(QColor("#f5a623"))
            painter.drawEllipse(QPointF(0, 0), 4, 4)
            painter.setPen(QPen(QColor("#f5a623"), 1.6, cap=Qt.PenCapStyle.RoundCap))
            for i in range(8):
                x, y = math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)
                painter.drawLine(QPointF(5.8 * x, 5.8 * y), QPointF(8 * x, 8 * y))
        elif need == "food":
            painter.setBrush(QColor("#7a4b2a"))
            for x, y in ((-3.5, 2.5), (3.5, 2.5), (0, -3.5)): painter.drawEllipse(QPointF(x, y), 2.7, 2.7)
        else:
            painter.setBrush(QColor("#c0563b"))
            painter.drawPolygon(QPointF(-6, -4), QPointF(6, -4), QPointF(4, 6), QPointF(-4, 6))
        painter.translate(26, 0)
    painter.restore()


class Pot(QWidget):
    """The plant on the floor while Digit cares for it, and what falls on it. A click gives it a splash of water,
    a right click shows what else helps."""
    is_part_of_digit = True # For front.py, because it can be clicked
    clicked = pyqtSignal()
    asked = pyqtSignal(object) # The user wants the menu, there

    def __init__(self, x, find_floor, unit, get_look, only_water=False):
        """only_water: the plant itself stands in Digit's room, which draws it."""
        super().__init__(None, EFFECT | (Qt.WindowType.WindowTransparentForInput if only_water else Qt.WindowType(0)))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.find_floor, self.unit, self.get_look, self.only_water = find_floor, unit, get_look, only_water
        self.grows = False
        self.goes_at = None # When it closes by itself
        self.born = time.monotonic()
        self.get_needs = lambda: []
        self.pour = None # (from which side it falls, or 0 for straight down, until when, since when, "water", "food" or "dew")
        self.hopped = -9e9
        self.wide, self.high = max(16, round(unit * 2)), max(20, round(unit * 2.4))
        self.resize(self.wide, self.high)
        self.x_left = round(x - self.wide / 2)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(50)
        self.step()

    def step(self):
        self.move(self.x_left, round(self.find_floor()) - self.high)
        self.update()

    def rain(self, side, seconds, what="water"):
        now = time.monotonic()
        goes_on = self.pour and self.pour[0] == side and self.pour[3] == what and now < self.pour[1] + 0.2
        self.pour = (side, now + seconds, self.pour[2] if goes_on else now, what)

    def hop(self): self.hopped = time.monotonic()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.clicked.emit()
        elif event.button() == Qt.MouseButton.RightButton: self.asked.emit(event.globalPosition().toPoint())

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)

    def paintEvent(self, event):
        now = time.monotonic()
        age = now - self.born
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.translate(self.wide / 2, self.high)
            look = self.get_look()
            if look and not self.only_water:
                painter.fillRect(QRectF(-0.32 * self.unit, -1.1 * self.unit, 0.64 * self.unit, 1.1 * self.unit), QColor(0, 0, 0, 1)) # So that a click between two leaves counts too
                painter.translate(0, -0.25 * self.unit * math.sin(math.pi * min(1, (now - self.hopped) / 0.45)))
                if self.grows: look = {**look, "tall": look["tall"] * max(0.05, min(1, age / 1.4))}
                paint(painter, self.unit, look, math.sin(age * 2.2) * (0.2 if look["dead"] else 1))
                draw_needs(painter, self.unit, look, self.get_needs())
            if self.pour: self.draw_water(painter, now)
        except Exception as e: # An error that leaves a paintEvent would close Digit
            print(f"Plant Drawing Error: {e}")
        finally:
            painter.end()

    FALLS = 0.45 # Seconds

    def draw_water(self, painter, now):
        side, until, since, what = self.pour
        if now > until + self.FALLS:
            self.pour = None
            return
        painter.setPen(Qt.PenStyle.NoPen)
        start, end = (-1.27 if side else -1.8) * self.unit, -0.42 * self.unit # The first is where the can's spout is
        for i in range(26):
            left = now - since - i * 0.031
            if left < 0: continue
            began = now - left % (26 * 0.031)
            share = (now - began) / self.FALLS
            if share > 1 or began > until: continue
            x = (side * (0.8 - 0.74 * share) + 0.05 * math.sin(i * 2.4)) * self.unit
            size = self.unit * 0.022
            if what == "food":
                if i % 2: continue
                painter.setBrush(QColor("#7a4b2a"))
                painter.drawEllipse(QRectF(x - 1.2 * size, start + (end - start) * share ** 1.7, 2.4 * size, 2.4 * size))
                continue
            if what == "dew":
                if i % 3: continue
                size *= 1.6
                painter.setBrush(QColor(255, 236, 150, 90))
                painter.drawEllipse(QRectF(x - 3 * size, start + (end - start) * share ** 1.7 - 1.5 * size, 6 * size, 6 * size))
            painter.setBrush(QColor(200, 255, 245, 235) if what == "dew" else QColor(110, 190, 255, 220))
            painter.drawEllipse(QRectF(x - size, start + (end - start) * share ** 1.7, 2 * size, 5 * size))


class Spot(QWidget):
    """Lies unseen under the plant in the open room, where the room itself lets all clicks through. Other
    programs cover it like the wallpaper. So the user can help the plant there too."""
    is_part_of_digit = True

    def __init__(self):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
        super().__init__(None, flags if IS_WINDOWS else flags | Qt.WindowType.WindowStaysOnBottomHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked = self.asked = lambda *_: None

    def settle(self, lair, area):
        """Moves to the plant, and right behind the window of the room."""
        if self.geometry() != area: self.setGeometry(area)
        if not self.isVisible():
            if IS_WINDOWS: # Not for a moment in front of the user's windows
                self.winId()
                lair.order.stubborn.add(int(self.winId())) # The room would go below it otherwise
                self.go_behind(lair)
            self.show()
        self.go_behind(lair)

    def go_behind(self, lair):
        if not IS_WINDOWS: return
        import lair_room # Here, because it needs files that need this one
        lair_room.user32.SetWindowPos(int(self.winId()), int(lair.room.winId()), 0, 0, 0, 0, lair_room.ONLY_ORDER)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.clicked()
        elif event.button() == Qt.MouseButton.RightButton: self.asked(event.globalPosition().toPoint())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1)) # Windows sends clicks only to what isn't fully see-through
        painter.end()


class Beam(QWidget):
    """The light from the lamp in Digit's chest to the plant."""

    def __init__(self, start, end, unit, color):
        """start: the lamp, end: the middle of the pot's bottom, in pixels of the desktop."""
        super().__init__(None, EFFECT | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.unit, self.color, self.born, self.ends = unit, color, time.monotonic(), None
        area = QRectF(start, end).normalized().adjusted(-1.1 * unit, -1.1 * unit, 1.1 * unit, 0.15 * unit).toAlignedRect()
        self.setGeometry(area)
        self.start, self.end = start - QPointF(area.topLeft()), end - QPointF(area.topLeft())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(40)

    def step(self):
        if self.ends and time.monotonic() > self.ends:
            self.timer.stop()
            self.close()
            self.deleteLater()
        else: self.update()

    def fade(self): self.ends = self.ends or time.monotonic() + 0.4

    def paintEvent(self, event):
        now = time.monotonic()
        power = min(1, (now - self.born) / 0.5) * (max(0, (self.ends - now) / 0.4) if self.ends else 1) * (0.93 + 0.07 * math.sin(now * 5))
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            unit, start, middle = self.unit, self.start, self.end - QPointF(0, 0.62 * self.unit)

            def shade(strength):
                color = QColor(self.color)
                color.setAlphaF(max(0, min(1, strength * power)))
                return color
            away = middle - start
            far = max(1.0, math.hypot(away.x(), away.y()))
            across = QPointF(-away.y(), away.x()) / far
            for wide, strength in ((0.62, 0.16), (0.42, 0.2), (0.22, 0.22)):
                light = QLinearGradient(start, middle)
                light.setColorAt(0, shade(strength * 1.7))
                light.setColorAt(1, shade(strength * 0.6))
                painter.setBrush(light)
                painter.drawPolygon(start - across * 0.07 * unit, start + across * 0.07 * unit, middle + across * wide * unit, middle - across * wide * unit)
            glow = QRadialGradient(middle, 0.95 * unit)
            for at, strength in ((0, 0.42), (0.45, 0.24), (1, 0)): glow.setColorAt(at, shade(strength))
            painter.setBrush(glow)
            painter.drawEllipse(middle, 0.95 * unit, 0.95 * unit)
        except Exception as e:
            print(f"Plant Light Error: {e}")
        finally:
            painter.end()


# --- Digit and its plant ---


class Plant(QObject):
    changed = pyqtSignal() # It looks different, or stands somewhere else. For the room
    UNIT = 0.23 # Size on the floor, compared to Digit's height. In its hands it is the same
    BESIDE = 0.55 # How far Digit stands from it
    QUIET = 40 * 60 # Seconds between two things that it says to the plant unasked
    GRIEF = 20 * 60
    WORRIES = 1.5 # Hours between two warnings that the plant gets worse
    GIFT_ENDS = 4 # Seconds after the user's last splash
    LAMP_COSTS = 3 # Energy for one turn of the lamp
    CHEST = 0.5 # How high the lamp is, compared to pet.feet
    WISH_LASTS = 90 # Seconds. After that, the user has forgotten what they asked for
    HANDS_WAIT = 4 # Seconds after an interruption, until Digit goes on

    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.life = None
        self.gardener = Gardener() # What Digit knows about plants
        self.past = [] # Each time it died: name, days, cause and when
        self.dewdrop = False # Whether Digit has the item that revives it
        self.knows = True # Whether Digit has seen that the plant died
        self.grieves_until = 0.0
        self.cheered = False # Whether Digit has seen the flower
        self.where = "home" # Or "hands", "head" or "floor"
        self.wears_until = 0.0 # On the day it finds one, it wears it on its head
        self.shown = self.shown_look = self.home_look = None
        self.script, self.name = None, ""
        self.pot = None
        self.pot_screen = None
        self.last_time = time.monotonic()
        self.last_step = 0.0
        self.last_words = self.last_answer = -9e9
        self.stopped = 0.0
        self.wish = None # What the user asked for while Digit was in the middle of something else
        self.asks = None # A question to the user: "quest" or "unlearn", and until when
        self.gift = None # What the user gives the plant right now
        self.told_worry = -9e9
        self.touch = self.beam = None # Windows, see Spot and Beam
        self.lair = None

    # --- What the rest of Digit uses ---

    @property
    def is_active(self):
        return self.script is not None

    @property
    def may_have_one(self):
        """Only Digit's own body has a plant, and only if the user wants that."""
        return bool(self.pet.has_effect("movies") and self.pet.body.effects["movies"].get("plant") and self.pet.config.get("own_plant", True))

    @property
    def is_alive(self):
        return bool(self.life and self.life.is_alive)

    @property
    def is_dead(self):
        """Digit knows that it died."""
        return bool(self.life and self.life.died and self.knows)

    # For Desktop Quest, which has the only thing that brings the plant back

    def can_take_dewdrop(self): return self.may_have_one and not self.dewdrop
    def misses_one(self): return self.may_have_one and bool(self.life and self.life.died)

    def take_dewdrop(self):
        """Digit gets the item. It keeps one, and uses it when the plant is dead."""
        if not self.can_take_dewdrop(): return False
        self.dewdrop = True
        self.pet.save_state()
        return True

    # For the room

    def draw_at_home(self, painter, x, floor_y):
        """Draws the plant with its pot on that floor, or nothing if it isn't there."""
        if self.life and self.where == "home" and self.may_have_one:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.translate(x, floor_y)
            look = self.life.look()
            paint(painter, self.UNIT * self.pet.feet, look)
            draw_needs(painter, self.UNIT * self.pet.feet, look, self.life.needs())
            painter.restore()

    def save(self):
        return {"life": self.life and self.life.save(), "past": self.past[-20:], "knows": self.knows, "cheered": self.cheered,
                "gardener": self.gardener.save(), "dewdrop": self.dewdrop, "seen": time.time()}

    def load(self, saved, found_today=0):
        """found_today: from before Digit kept its plants. Until when it would have worn the one it found."""
        try:
            if saved.get("life"): self.life = Life.load(saved["life"])
            elif found_today: self.life = Life(random.choice(NAMES), born=min(time.time(), float(found_today) - DAY / 2))
            self.past = [dict(p) for p in saved.get("past", []) if p.get("name")]
            if not self.life and self.past and self.past[-1].get("cause") != "left": # From when a dead plant was gone for good
                old = self.past[-1]
                self.life = Life(str(old["name"]), born=float(old["died"]) - float(old["days"]) * DAY)
                self.life.died, self.life.cause, self.life.health, self.life.water = float(old["died"]), str(old["cause"]), 0.0, 0.0
            self.knows, self.cheered = bool(saved.get("knows", True)), bool(saved.get("cheered", False))
            self.dewdrop = bool(saved.get("dewdrop", False))
            self.gardener.load(saved.get("gardener"))
            away = (time.time() - float(saved.get("seen", time.time()))) / HOUR
            if self.life and away > 0: self.life.pass_time(min(away, 24 * 90), cared_for=False)
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            print(f"Plant Load Error: {e}")

    def settings_changed(self):
        if not self.may_have_one: self.end_now()
        self.changed.emit()

    def end_now(self):
        """The body goes away, or the screens changed. The plant is back in the room at once."""
        self.stop()
        self.close_pot()
        self.close_touch()
        self.wish = None
        self.put("home")
        self.shown = self.shown_look = None # Another body doesn't hold anything yet

    # --- Time ---

    def step(self):
        """Goes on with what happens now. Called on every step of Digit."""
        pet, now = self.pet, time.monotonic()
        if self.script:
            if pet.is_dragged or pet.is_sleeping or not self.may_have_one: self.stop()
            else:
                try: next(self.script)
                except StopIteration: self.stop()
                except Exception:
                    self.stop()
                    raise
        elif self.where in ("hands", "floor") and now - self.stopped > self.HANDS_WAIT and self.is_free(): self.begin("home", self.tidy_up())
        elif self.wish and self.is_free(): self.begin_wish()
        if self.gift and now - self.gift["at"] > self.GIFT_ENDS: self.end_gift()
        if self.pot and self.pot.goes_at and now > self.pot.goes_at: self.close_pot()
        if now - self.last_step < 1: return
        self.last_step = now
        self.show_on_body()
        self.follow_room()
        self.live(now)

    def is_free(self):
        """Whether a trip can begin now. The user may be chatting meanwhile."""
        pet = self.pet
        return (self.may_have_one and pet.is_steady() and not (self.script or pet.is_dragged or pet.is_sleeping or pet.focus.is_active or pet.hide_game.active or pet.battle.is_active
                or pet.mischief.is_active or pet.weapons.is_active or pet.photo.is_active or pet.movies.is_active or pet.reading.is_active or pet.plays_chess() or pet.dancer.is_active))

    def live(self, now):
        """Lets the plant live, once in a while."""
        seconds = now - self.last_time
        if seconds < 30: return
        self.last_time = now
        self.watch_lair()
        if not self.life or not self.may_have_one: return
        hours = seconds / HOUR
        # After hours of standby, nobody knows what Digit could have done
        cared_for = seconds < 120 and not (self.pet.is_sleeping or self.pet.focus.is_active or self.pet.plays_chess() or typing_sense.is_full_screen())
        watched = time.time() - self.pet.last_activity_time < 600
        if cared_for and self.is_alive: self.gardener.pass_time(hours, self.life, (self.pet.energy + self.pet.happiness) / 200)
        was_alive = self.is_alive
        self.life.pass_time(hours, cared_for, watched)
        if cared_for and self.is_alive:
            if watched: self.warn()
            self.tell_news()
        if was_alive and not self.is_alive:
            self.knows = False
            self.pet.save_state()
        look = self.life.look(), self.life.needs()
        if look != self.home_look:
            self.home_look = look
            self.changed.emit()
        if time.time() < self.grieves_until:
            if self.pet.happiness >= self.pet.CONTENT: self.grieves_until = 0 # Someone comforted it
            else: self.pet.happiness = min(self.pet.happiness, self.pet.HURT + 10)

    def watch_lair(self):
        """The room is optional, and can come later than the plant."""
        lair = getattr(self.pet, "lair", None)
        if lair is self.lair: return
        self.lair = lair
        if hasattr(lair, "changed"): lair.changed.connect(self.room_changed)

    def room_changed(self):
        if self.script and self.pot and self.pot.only_water: self.stop()
        self.follow_room()

    def follow_room(self):
        """Keeps the place that takes clicks under the plant while it stands in the open room."""
        spot = self.spot() if self.life and self.where == "home" and self.may_have_one else None
        if not spot: return self.close_touch()
        if not self.touch:
            self.touch = Spot()
            self.touch.clicked, self.touch.asked = self.user_waters, self.show_menu
        unit = self.UNIT * self.pet.feet
        try: self.touch.settle(self.pet.lair, QRectF(spot[0] - 0.4 * unit, spot[1] - 1.3 * unit, 0.8 * unit, 1.32 * unit).toAlignedRect())
        except Exception as e: print(f"Plant: no clicks in the room ({e}).")

    def close_touch(self):
        if self.touch:
            self.touch.close()
            self.touch.deleteLater()
        self.touch = None

    def spot(self):
        """(x, floor, screen) in the room, or None if it isn't open."""
        lair = getattr(self.pet, "lair", None)
        try: return lair.plant_spot() if lair else None
        except Exception as e:
            print(f"Plant: no spot in the room ({e}).")
            return None

    # --- What Digit does by itself ---

    def look_around(self, minutes):
        """Called each time Digit thinks about what to do next, when it isn't busy. Returns True if something starts."""
        pet = self.pet
        if not self.may_have_one: return False
        now = time.time()
        if self.where == "head" and now > self.wears_until: return self.begin("home", self.tidy_up())
        if self.life is None: return now - pet.last_activity_time < 60 and random.random() < minutes and pet.movies.may_surprise("plant", aloud=True) and self.begin("find", self.find())
        if typing_sense.is_full_screen(): return False
        if not self.knows: return random.random() < 0.05 * minutes and self.begin("mourn", self.mourn())
        if self.is_dead: return self.dewdrop and now - pet.last_activity_time < 120 and random.random() < minutes and self.begin("revive", self.revive())
        if self.life.bloom() > 0.6 and not self.cheered: return random.random() < 0.05 * minutes and self.begin("bloom", self.tend("bloom"))
        if self.life.bloom() == 0: self.cheered = False
        if self.gift or self.gardener.due > 0: return False
        plan = self.gardener.look_at(self.life, pet.energy)
        for topic, sign, amount in plan:
            if not amount: self.gardener.did(topic, sign, 0)
        plan = [each for each in plan if each[2]]
        if now - pet.last_activity_time > 600: # Nobody is watching, so no show
            for each in plan: self.care(*each)
            return False
        if plan: return self.begin("care", self.tend("care", plan=plan))
        return random.random() < 0.15 and self.begin("visit", self.tend("visit"))

    def care(self, topic, sign, amount, asked=False):
        """What it does to the plant itself. sign: what made it do that."""
        if not self.is_alive or not amount: return
        self.life.give(topic, amount)
        self.gardener.did(topic, sign, amount, by_user=asked)
        if topic == "light": self.pet.energy = max(0, self.pet.energy - self.LAMP_COSTS * amount)
        self.changed.emit()

    def warn(self):
        """Tells the user when the plant gets worse, long before it could die. See Life.WARNS_FOR."""
        trouble = self.life.trouble()
        if not trouble or self.life.health > Life.ILL: return
        if time.monotonic() - self.told_worry < self.WORRIES * HOUR or self.script or self.gift or self.pet.is_dragged or not self.is_quiet(): return
        self.told_worry = time.monotonic()
        self.say(WORRY[trouble], "sad", asked=True)

    def tell_news(self):
        """What Digit has just learned."""
        news, self.gardener.news = self.gardener.news, []
        for what, topic, sign, amount, by_user in news:
            if what == "learned":
                sentence = self.gardener.sentence(topic, sign, amount, by_user)
                self.pet.core.diary.note("plant", f"I learned something about plants. {sentence}")
                self.say(UNDERSTOOD, "happy", lesson=sentence)
            elif not by_user and amount: self.say(OOPS[topic], "surprised", topic=topic, sign=sign, amount=amount)

    def is_quiet(self):
        """Whether Digit may say something that nobody asked for."""
        import movies # Here, because movies.py is loaded first
        return not (self.pet.config.get("muted") or self.pet.chat_bubble.isVisible() or typing_sense.is_full_screen() or movies.is_recording())

    def may_talk(self, asked):
        return asked or time.monotonic() - self.last_words > self.QUIET and self.is_quiet()

    def say(self, lines, emotion, asked=False, **about):
        """Says one of the lines, if this is a good moment. about: see fill()."""
        if not self.may_talk(asked): return
        self.last_words = time.monotonic()
        text = self.fill(random.choice(lines), **about)
        self.pet.movies.say(text, emotion, whisper=text.startswith("*whispers*"))

    def fill(self, line, topic="water", sign="", amount=0, lesson=""):
        """amount of topic is what was done, because of that sign."""
        life = self.life
        looks, what = Gardener.LOOKS.get(sign, ""), Gardener.TRIED[topic][min(amount, len(Gardener.TRIED[topic]) - 1)]
        return line.format(name=life.name if life else "it", age=self.age() if life else "", leaves=life.leaves() if life else 0, lesson=lesson,
                           Sign=looks[:1].upper() + looks[1:], what=what, What=what[:1].upper() + what[1:])

    def age(self):
        days = int(self.life.days())
        return "It's brand new" if days < 1 else f"It's {days} day{'s' if days > 1 else ''} old"

    # --- Scripts, as in movies.py: one step for each step of Digit ---

    def begin(self, name, script):
        self.stop()
        self.pet.dancer.stop()
        self.pet.forget_way()
        self.pet.is_walking = False
        self.name, self.script = name, script
        return True

    def stop(self):
        script, self.script = self.script, None
        if script: script.close()
        self.name = ""
        self.stopped = time.monotonic()

    def begin_wish(self):
        (kind, since), self.wish = self.wish, None
        if time.monotonic() - since > self.WISH_LASTS: return
        if kind == "find": return self.begin("find", self.find(wait=1.2))
        if not self.life: return
        if not self.knows: self.begin("mourn", self.mourn())
        elif kind == "show": self.begin("show", self.show())
        elif kind == "revive": self.is_dead and self.dewdrop and self.begin("revive", self.revive())
        elif self.is_alive: self.begin(kind, self.tend(kind, asked=True))

    @staticmethod
    def seconds(count):
        end = time.monotonic() + count
        while time.monotonic() < end: yield

    def steady(self, most=15):
        """Waits until Digit has landed, arrived or finished a movement."""
        end = time.monotonic() + most
        while (self.pet.teleport or not self.pet.is_steady()) and time.monotonic() < end: yield

    def put(self, where):
        if where == self.where: return
        self.where = where
        if where != "floor": self.close_pot()
        self.show_on_body()
        self.changed.emit()

    def show_on_body(self):
        pet = self.pet
        if not (pet.body and pet.body.is_ready): return
        held = self.where if self.where in ("hands", "head") and self.life and self.may_have_one else False
        look = self.life.look() if held else None
        if look != self.shown_look and look: pet.body.set_movie("plantLook", look)
        if held != self.shown: pet.body.set_movie("plant", held)
        self.shown, self.shown_look = held, look

    def close_pot(self):
        if self.pot:
            self.pot.close()
            self.pot.deleteLater()
        self.pot = None

    def through_portal(self, change):
        """Into its room behind a portal, and back out at the same place. change() happens in there."""
        pet = self.pet
        yield from self.steady()
        if not pet.start_teleport(pet.place(), pet.x_pos + pet.wide / 2): # It can't now, so it only turns away for a moment
            change()
            return
        stays = time.monotonic() + 30
        while pet.teleport and pet.TELEPORT_PHASES[pet.teleport.phase][0] != "gone" and time.monotonic() < stays: yield
        if pet.teleport:
            end = time.monotonic() + random.uniform(1.2, 2)
            while pet.teleport and time.monotonic() < end:
                pet.teleport.left = 0.3
                yield
        change()
        while pet.teleport: yield
        yield from self.seconds(0.2)

    def walk_beside(self, x, screen, most=20):
        """Goes to stand beside x on that screen. Returns the side on which x is then, or 0 if it didn't get there."""
        pet = self.pet
        yield from self.steady()
        area, room = screen.geometry(), pet.side_room(screen)
        here = pet.x_pos + pet.wide / 2
        spots = [(x - side * self.BESIDE * pet.feet, side) for side in (-1, 1)]
        spots = [(at, side) for at, side in spots if area.left() + room <= at <= area.right() - room]
        if not spots: return 0
        at, side = min(spots, key=lambda spot: abs(spot[0] - here))
        if screen is not pet.current_screen():
            place = next((p for p in pet.places() if p.screen is screen), None)
            if not place or not pet.travel(place, at): return 0
            yield
            yield from self.steady(most)
        if abs(pet.x_pos + pet.wide / 2 - at) > 0.08 * pet.feet and pet.walk_to(at):
            pet.goes_round = False
            pet.direction = 1 if at > pet.x_pos + pet.wide / 2 else -1
            end = time.monotonic() + most
            while pet.walk_goal is not None and time.monotonic() < end: yield
        pet.forget_way()
        pet.is_walking = False
        yield from self.steady()
        return side if pet.current_screen() is screen and abs(pet.x_pos + pet.wide / 2 - at) < 0.3 * pet.feet else 0

    def fetch(self):
        """Gets the plant out of its room and holds it."""
        if self.where in ("hands", "head"): self.put("hands")
        elif self.where == "floor": yield from self.pick_up()
        else:
            spot = self.spot()
            if spot and (yield from self.walk_beside(spot[0], spot[2])): self.put("hands")
            else: yield from self.through_portal(lambda: self.put("hands"))

    def take_home(self):
        """The other way round."""
        yield from self.steady()
        if self.where == "home": return
        if self.where == "floor": yield from self.pick_up()
        spot = self.spot()
        if spot and (yield from self.walk_beside(spot[0], spot[2])): self.put("home")
        else: yield from self.through_portal(lambda: self.put("home"))

    def tidy_up(self):
        yield from self.take_home()

    def pot_place(self):
        """(x, side) for the pot next to Digit, where it fits on the screen."""
        pet = self.pet
        area, x = pet.current_screen().geometry(), pet.x_pos + pet.wide / 2
        far, half = self.BESIDE * pet.feet, 0.5 * self.UNIT * pet.feet
        fits = [side for side in (-1, 1) if area.left() + half <= x + side * far <= area.right() - half]
        side = random.choice(fits) if fits else -1
        return x + side * far, side

    def set_down(self):
        """Puts the plant on the floor. Returns the side it is on."""
        pet = self.pet
        x, side = self.pot_place()
        self.make_pot(x, pet.current_screen())
        self.put("floor")
        yield from self.seconds(0.5)
        return side

    def make_pot(self, x, screen, only_water=False, floor=None):
        self.close_pot()
        pet = self.pet
        self.pot = Pot(x, floor or (lambda: pet.standing_y(screen) + pet.feet), self.UNIT * pet.feet, lambda: self.life and self.life.look(), only_water)
        self.pot_screen = screen
        self.pot.get_needs = lambda: self.life.needs() if self.life else []
        self.pot.clicked.connect(self.user_waters)
        self.pot.asked.connect(self.show_menu)
        self.pot.show()
        pet.raise_()

    def pick_up(self):
        pot = self.pot
        if pot and (yield from self.walk_beside(pot.x_left + pot.wide / 2, self.pot_screen)): pass
        self.put("hands")
        yield from self.seconds(0.4)

    # --- What the user gives it ---

    def user_waters(self): self.user_gives("water")

    def user_gives(self, topic):
        """The user clicked on the plant. Each click is one splash, or one pinch of food."""
        if not self.is_alive or topic == "pot" and not self.life.is_tight: return
        if self.gift and self.gift["topic"] != topic: self.end_gift()
        now = time.monotonic()
        if not self.gift:
            self.gift = {"topic": topic, "sign": self.life.signs()[topic], "amount": 0, "sound": 0}
            self.gardener.waiting.pop(topic, None) # Nobody can tell any more what Digit's own try did
        gift = self.gift
        gift["at"] = now
        gift["amount"] += 1
        self.life.give(topic, 1, by_user=True)
        spot = self.spot() if not self.pot else None
        if spot: # In the room. This window is only for what falls
            self.make_pot(spot[0], spot[2], only_water=True, floor=lambda: spot[1])
            self.pot.goes_at = now + 2.5
        if self.pot:
            if self.pot.goes_at: self.pot.goes_at = now + 2.5
            if topic == "pot": self.pot.hop()
            else: self.pot.rain(0, 0.9, topic)
        if topic == "water" and now - gift["sound"] > 1.6:
            gift["sound"] = now
            self.pet.sounds.play("water")
        self.changed.emit()

    def end_gift(self):
        """The user is done, and Digit watched."""
        gift, self.gift = self.gift, None
        if not self.is_alive: return
        about = {key: gift[key] for key in ("topic", "sign", "amount")}
        was_known = self.gardener.knows(gift["topic"], gift["sign"])
        news = len(self.gardener.news)
        self.gardener.did(**about, by_user=True)
        del self.gardener.news[news:] # It says that now
        if self.pet.is_sleeping: return
        if self.life.signs()[gift["topic"]] == Gardener.TOO_MUCH.get(gift["topic"]): return self.say(FLOOD if gift["topic"] == "water" else ENOUGH, "surprised", asked=True)
        self.say(NOTED if was_known is None else THANKS, "happy", asked=True, **about)
        self.pet.change_happiness(3)

    def show_menu(self, at):
        """After a right click on the plant."""
        if not self.life: return
        menu = QMenu()
        menu.addAction(f"🌱 {self.describe()}").setEnabled(False)
        menu.addSeparator()
        if self.is_alive:
            menu.addAction("💧 Give it a splash of water").triggered.connect(lambda: self.user_gives("water"))
            menu.addAction("🥄 Give it a pinch of food").triggered.connect(lambda: self.user_gives("food"))
            if self.life.is_tight: menu.addAction("🪴 Give it a bigger pot").triggered.connect(lambda: self.user_gives("pot"))
            menu.addAction("☀️ Ask Digit for some light").triggered.connect(lambda: self.reply(self.answer_about("light")))
        else: menu.addAction("✨ Can we bring it back?").triggered.connect(lambda: self.reply(self.answer_about("revive")))
        menu.addAction("🎓 What have you learned, Digit?").triggered.connect(lambda: self.reply(self.answer_about("learned")))
        menu.exec(at)
        menu.deleteLater()

    def reply(self, answer): self.pet.movies.say(*answer)

    # --- What Digit gives it. The plant is on that side of Digit ---

    def reach_out(self, side, amount, what, can):
        """Something falls from Digit's hand onto the plant."""
        pet = self.pet
        hand = "right" if side < 0 else "left"
        yield from self.steady()
        if not pet.act_out(f"water{hand}"): return
        if can: pet.body.set_movie("can", hand)
        try:
            yield from self.seconds(0.9)
            if self.pot: self.pot.rain(-side, 0.7 + 0.5 * amount, what)
            if can: pet.sounds.play("water")
            yield from self.seconds(0.9)
        finally:
            if can and pet.body: self.put_can_away()

    def put_can_away(self):
        """After the movement, if that still goes on."""
        body = self.pet.body
        QTimer.singleShot(1100 if self.script else 0, lambda: self.pet.body is body and body.set_movie("can", False))

    def shine(self, side, amount):
        """With the lamp in its chest."""
        pet = self.pet
        yield from self.steady()
        pet.lamp.turn(True, "plant")
        pet.sounds.play("charge")
        try:
            yield from self.seconds(0.5)
            if self.pot:
                size = self.size_in_room()
                floor = pet.y_pos + pet.feet
                self.beam = Beam(QPointF(pet.x_pos + pet.wide / 2, floor - self.CHEST * pet.feet * size), QPointF(self.pot.x_left + self.pot.wide / 2, self.pot.y() + self.pot.high), self.UNIT * pet.feet, pet.lamp.color())
                self.beam.show()
                pet.raise_()
            yield from self.seconds(2 + 2.5 * amount)
        finally:
            if self.beam: self.beam.fade()
            self.beam = None
            pet.lamp.turn(False, "plant")

    def size_in_room(self):
        """How big Digit looks right now. It is smaller far back in its room."""
        lair = getattr(self.pet, "lair", None)
        return lair.size() if hasattr(lair, "size") else 1

    def treat(self, topic, sign, amount, side, asked):
        """Gives it one thing, and remembers why."""
        pet, life = self.pet, self.life
        now = life.signs()[topic]
        if now != sign: # Someone was faster, or the way was long
            sign, amount = now, self.gardener.choose(topic, now, least=1 if asked else 0)
        if topic == "light":
            if pet.energy < 12: return self.say(TIRED, "sad", asked=asked)
            if pet.energy < 35: amount = min(amount, 1)
        if not amount: return self.gardener.did(topic, sign, 0)
        about = {"topic": topic, "sign": sign, "amount": amount}
        needy = topic == "water" and life.water < 0.06
        if needy: yield from self.gasp()
        self.say(SAVES if needy else SURE[topic] if self.gardener.knows(topic, sign) == amount else UNSURE[topic], "sad" if needy and not asked else "happy", asked=asked, **about)
        if topic == "light": yield from self.shine(side, amount)
        elif topic == "pot":
            if self.pot: self.pot.hop()
            pet.act_out("nod")
        else: yield from self.reach_out(side, amount, topic, can=topic == "water")
        self.care(topic, sign, amount, asked)
        if needy and life.health < 0.5: pet.core.diary.note("plant", f"I nearly lost {life.name}, and saved it with water.")
        while pet.move_timer.isActive(): yield

    def tend(self, kind, asked=False, plan=()):
        """Everything in the plan, one thing that the user asked for, or only some company. In its room if
        that is open, or in front of the user."""
        pet = self.pet
        spot, side = self.spot(), 0
        if spot and self.where == "home":
            side = yield from self.walk_beside(spot[0], spot[2])
            spot = self.spot()
            if side and spot: self.make_pot(spot[0], spot[2], only_water=True, floor=lambda: spot[1])
            else: side = 0
        if not side:
            yield from self.fetch()
            side = yield from self.set_down()
        try:
            if kind in Gardener.AMOUNTS:
                sign = self.life.signs()[kind]
                plan = [(kind, sign, self.gardener.choose(kind, sign, least=1))]
            for topic, sign, amount in plan:
                if self.is_alive: yield from self.treat(topic, sign, amount, side, asked)
            if kind == "bloom":
                self.cheered = True
                pet.act_out("cheer")
                pet.sounds.play("cheer")
                self.say(FLOWERS, "happy", asked=True)
                pet.core.diary.note("plant", f"{self.life.name} opened a flower.")
            elif kind == "visit":
                sign = self.life.signs()["water"]
                self.say(NOTHING if self.gardener.knows("water", sign) == 0 and not asked and random.random() < 0.6 else VISITS, "relaxed", asked=asked, sign=sign)
                pet.act_out("nod")
            yield from self.steady()
            yield from self.seconds(random.uniform(5, 9)) # The user can click it meanwhile
            while self.gift or self.pot and self.pot.pour: yield
        finally:
            if self.pot and self.pot.only_water: self.close_pot()
        if self.where != "home": yield from self.take_home()

    def gasp(self):
        self.pet.act_out("startled")
        yield from self.steady()

    def show(self):
        """Fetches the plant and holds it up for the user."""
        pet = self.pet
        yield from self.fetch()
        life = self.life
        state = self.state()
        if self.is_dead: state = "dead"
        self.say(SHOWS["bloom" if state == "well" and life.bloom() > 0.6 else state], "sad" if state in ("ill", "dead") else "happy", asked=True)
        for _ in range(2):
            pet.act_out("proud")
            yield from self.steady()
            yield from self.seconds(1.5)
        if life.is_alive and life.signs()["water"] == "droopy":
            side = yield from self.set_down()
            sign = life.signs()["water"]
            yield from self.treat("water", sign, self.gardener.choose("water", sign, least=1), side, asked=True)
            yield from self.seconds(3)
        yield from self.take_home()

    def mourn(self):
        """Digit finds its plant dead."""
        pet, life = self.pet, self.life
        yield from self.fetch()
        self.knows = True
        self.past.append({"name": life.name, "days": round(life.days(), 1), "cause": life.cause, "died": life.died})
        self.grieves_until = time.time() + self.GRIEF
        pet.happiness = min(pet.happiness, pet.HURT)
        pet.set_sprite(pet.resting_face())
        days = int(life.days())
        pet.core.diary.note("plant", f"{life.name} died{f' after {days} days' if days > 1 else ''}. {CAUSES[life.cause or 'thirst']}.")
        pet.save_state()
        self.say(DIED[life.cause or "thirst"], "sad", asked=not pet.config.get("muted"))
        yield from self.seconds(4)
        yield from self.set_down()
        pet.act_out("no")
        yield from self.steady()
        yield from self.seconds(4)
        if not pet.config.get("muted"):
            self.say([HOPE], "neutral", asked=True)
            self.asks = "quest", time.monotonic() + 300
        yield from self.seconds(5)
        yield from self.take_home()

    def revive(self):
        """The item from the quest brings it back, small and weak."""
        pet, life = self.pet, self.life
        yield from self.fetch()
        side = yield from self.set_down()
        self.say(REVIVES, "surprised", asked=True)
        yield from self.seconds(3.5)
        yield from self.reach_out(side, 2, "dew", can=False)
        yield from self.seconds(1.2)
        if not self.dewdrop or not life.died: return
        self.dewdrop = False
        life.revive()
        self.gardener.waiting.clear()
        self.gardener.due = 1.0
        self.grieves_until, self.cheered, self.told_worry = 0, False, -9e9
        pet.core.diary.note("plant", f"The {DEWDROP} brought {life.name} back to life! We got it from a dungeon, together.")
        pet.save_state()
        self.changed.emit()
        if self.pot: self.pot.hop()
        yield from self.steady()
        pet.change_happiness(25)
        pet.act_out("cheer")
        pet.sounds.play("cheer")
        self.say(IS_BACK, "happy", asked=True)
        yield from self.steady()
        yield from self.seconds(5)
        yield from self.take_home()

    def find(self, wait=0):
        """A seedling grows out of the floor, and Digit takes it with it. This happens once."""
        pet = self.pet
        life = Life(self.past[-1]["name"] if self.past else random.choice(NAMES)) # One that it let go of earlier comes back
        try:
            yield from self.seconds(wait)
            yield from self.steady()
            pet.forget_way()
            pet.is_walking = False
            screen = pet.current_screen()
            area, x, room = screen.geometry(), pet.x_pos + pet.wide / 2, pet.side_room(screen) + 0.5 * pet.feet
            side = 1 if area.center().x() > x else -1
            spot = max(area.left() + room, min(area.right() - room, x + side * random.uniform(1.6, 2.6) * pet.feet))
            self.life, self.knows, self.cheered = life, True, False
            self.make_pot(spot, screen)
            self.pot.grows = True
            self.where = "floor"
            self.changed.emit()
            yield from self.seconds(1.6)
            pet.act_out("startled")
            while pet.move_timer.isActive(): yield
            yield from self.walk_beside(spot, screen, most=12)
            self.put("hands")
            pet.act_out("proud")
            self.say(FOUND, "happy", asked=True)
            while pet.move_timer.isActive(): yield
            self.wears_until = time.time() + random.uniform(0.7, 1.5) * HOUR
            self.put("head")
        finally: # Also when someone picks Digit up on the way. It keeps the plant anyway
            if self.life is life:
                if self.where == "floor": self.put("head")
                self.wears_until = self.wears_until if self.wears_until > time.time() else time.time() + HOUR
                self.grieves_until = 0
                pet.core.diary.note("plant", f"I found a little plant on your desktop. I named it {life.name}, and I'm taking care of it.")
                pet.save_state()

    # --- What the user asks ---

    def state(self):
        life = self.life
        if not life.is_alive: return "ill"
        signs = life.signs()
        if signs["water"] == "swampy": return "soggy"
        if life.health < 0.6: return "ill"
        return "thirsty" if signs["water"] == "droopy" else "well"

    def understand(self, text):
        """What the user wants with the plant: a key of SAID, ("name", new), or None."""
        name = re.escape(self.life.name.lower()) if self.life else r"(?!)"
        old = "|".join(re.escape(p["name"].lower()) for p in self.past)
        name = f"{name}|{old}" if old else name
        naming = re.fullmatch(NAMING.pattern.replace("NAME", name), text, re.IGNORECASE)
        if naming: return "name", naming["new"].strip(" \"'")
        thing = PLANT.replace("NAME", name)
        for kind, pattern in SAID.items():
            pattern = pattern.replace("PLANT", thing)
            if re.fullmatch(pattern, text, re.IGNORECASE): return kind
            # "Let me see it" right after talking about the plant
            if self.talked_lately() and kind not in ("home", "never", "goodbye", "how", "learned", "unlearn") and re.fullmatch(pattern.replace(thing, "(?:it|him|her)"), text, re.IGNORECASE): return kind
        return None

    def talked_lately(self):
        return time.monotonic() - self.last_answer < 90

    def answer(self, text, pet_name="Digit"):
        """Returns (what to say, emotion) if the user talks about the plant, or None."""
        import commands # Here, because commands.py uses MOVES
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        text = re.sub(r"\s+", " ", text)
        asks, self.asks = self.asks, None
        if asks and time.monotonic() < asks[1] and re.fullmatch(r"(?:yes|yeah|yep|yup|sure|do it|ok|okay|go ahead|confirm|let's (?:go|do it)|no|nope|nah|not now|later|keep|stop|cancel|never ?mind)\b.{0,25}", text, re.IGNORECASE):
            return self.decide(asks[0], bool(re.match(r"(?:yes|yeah|yep|yup|sure|do it|ok|okay|go ahead|confirm|let's)\b", text, re.IGNORECASE)))
        # "Can you show me your plant?" and "Can I see your plant?" both begin with words that politeness removes
        kind = self.understand(text) or self.understand(re.sub(r"^(?:(?:can|could|would|will) you|please|so|and|now|hey|oh|wait|but)[ ,]+(?:please )?", "", text, flags=re.IGNORECASE))
        if not kind: return None
        if not self.pet.has_effect("movies") or not self.pet.body.effects["movies"].get("plant"): return "My plant stays with my robot body. You can pick it in Settings, under Look.", "neutral"
        if not self.pet.config.get("own_plant", True): return "You asked me to keep my plant away for now. It's resting. You can switch it back on in Settings, under Play.", "neutral"
        self.last_answer = time.monotonic()
        if self.life is None: return self.answer_without(kind)
        if isinstance(kind, tuple): return self.rename(kind[1])
        return self.answer_about(kind)

    def ask(self, kind="find"):
        """For the moves in commands.py. Returns what to say."""
        if not self.may_have_one: return "I can't do that one right now."
        self.last_answer = time.monotonic()
        text, self.pet.movies.emotion = self.answer_without(kind) if self.life is None else self.answer_about("show" if kind == "find" else kind)
        return text

    def decide(self, about, yes):
        """The user's answer to a question of Digit."""
        if about == "quest":
            if not yes: return f"Okay. {self.life.name if self.life else 'It'} waits in its pot. Say \"revive your plant\" when you're ready.", "neutral"
            if self.is_dead: QTimer.singleShot(1500, self.pet.play_quest)
            return "Then let's go! We're not leaving that dungeon without it.", "happy"
        if not yes: return "Good. I worked hard for that.", "relaxed"
        self.gardener.forget()
        self.pet.save_state()
        return "Everything I knew about plants is gone. Uh... which end goes into the pot?", "surprised"

    def answer_without(self, kind):
        """It hasn't found one yet."""
        if kind in ("learned", "unlearn"): return self.answer_about(kind)
        if self.name == "find" or self.wish and self.wish[0] == "find": return "Shh. I think I see something.", "surprised"
        if kind in ("find", "show", "where", "help"):
            self.want("find")
            return "Is that... hold on. Let me check something.", "surprised"
        return "I don't have a plant. Now I want one. Tell me to find a plant!", "neutral"

    def answer_dead(self, kind):
        """It died. Only one thing helps now."""
        name = self.life.name
        if self.name == "revive": return "I'm doing it right now! Look!", "surprised"
        if self.dewdrop:
            self.want("revive")
            return f"We have the {DEWDROP}! I'll bring {name} back. Watch.", "happy"
        if kind == "show":
            self.want("show")
            return f"{name} is... you know. But I kept the pot. I'll get it.", "sad"
        if kind == "name?": return f"Its name is {name}. It still is.", "sad"
        self.asks = "quest", time.monotonic() + 120
        way = f"Only the {DEWDROP} can bring it back, and that lies in a dungeon of our Desktop Quest. Shall we go and get it?"
        if kind == "revive": return way, "neutral"
        if kind in ("find", "never", "goodbye"): return f"There is only one {name}. {way}", "sad"
        return f"{name} died. {CAUSES.get(self.life.cause, CAUSES['thirst'])}. {way}", "sad"

    def what_it_knows(self):
        """What Digit has learned about plants, in words."""
        gardener = self.gardener
        known = gardener.knowledge()
        if not known: return "Not much yet. I look at it, I try things, and I remember how it went. If you water it, I watch how you do it."
        known.sort(key=lambda each: (each[1] not in Gardener.NEED.values(), each[2] == 0))
        wrong = gardener.mistakes()
        rest = len(known) - 3
        return " ".join([each[3] for each in known[:3]] + ([f"And I know {rest} more thing{'s' if rest > 1 else ''} like that."] if rest > 0 else []) + ([random.choice(wrong)] if wrong else [])
                        + [f"I look after it about every {round(gardener.every)} hours."])

    def describe(self):
        """How the plant is, from its real state."""
        life = self.life
        if self.is_dead: return f"{life.name} died. {CAUSES.get(life.cause, CAUSES['thirst'])}. Only the {DEWDROP} from a dungeon can bring it back."
        if not life.is_alive: return f"I... haven't looked after {life.name} for a while. Let me check."
        state = self.state()
        words = {"well": "It's doing great", "thirsty": "It's thirsty", "soggy": "It got too much water", "ill": "It isn't doing well"}[state]
        missing = [{"light": "some light", "food": "some food", "pot": "a bigger pot"}[need] for need in life.needs() if need != "water"]
        if state == "well" and missing: words = f"It's fine, but it could use {' and '.join(missing)}"
        extra = f"It has a flower, and {life.leaves()} leaves." if life.bloom() > 0.6 else f"It has {life.leaves()} leaves{' and a bud' if life.bloom() else ''}."
        return f"{life.name}? {self.age()}. {extra} {words}."

    def when_watered(self):
        hours = (time.time() - self.life.watered) / HOUR
        return "just now" if hours < 0.3 else "in the last hour or so" if hours < 1.5 else f"{round(hours)} hours ago" if hours < 36 else f"{round(hours / 24)} days ago"

    def want(self, kind):
        self.wish = (kind, time.monotonic())

    def answer_about(self, kind):
        life, state = self.life, self.state()
        if kind == "learned": return self.what_it_knows(), "happy"
        if kind == "unlearn":
            if not self.gardener.knowledge(): return "I don't know anything about plants yet. That was easy.", "happy"
            self.asks = "unlearn", time.monotonic() + 120
            return "Everything I learned about plants? I'd have to start all over. Say yes and I'll do it.", "sad"
        if self.is_dead: return self.answer_dead(kind)
        name = life.name
        if kind == "revive": return f"{name} is alive! It doesn't need reviving." + (f" But I keep the {DEWDROP}, just in case." if self.dewdrop else ""), "happy"
        if kind == "find": return f"I already have one! {self.describe()} Say \"show me your plant\" and I'll get it.", "happy"
        if kind == "head": return (f"That's {name}, my plant! I'm showing it the world.", "happy") if self.where != "home" else ("Nothing. Why? Is there something on my head?", "surprised")
        if kind == "show":
            if self.where in ("hands", "head") and not self.script: self.want("show"); return "It's right here!", "happy"
            if self.name == "show": return "I'm on it!", "happy"
            self.want("show")
            return (f"Wait here. I'll get {name} from my room." if self.where == "home" else f"{name} is right here!"), "happy"
        if kind == "where":
            return {"home": f"{name} is in my room, in its own spot. Want to see it? Say \"show me your plant\".", "head": "On my head. Best view on the desktop.", "hands": "In my hands!", "floor": "Right here, next to me."}[self.where], "happy"
        if kind == "name?": return f"Its name is {name}. You can give it another one: \"name your plant\" and the name.", "happy"
        if kind in ("how", "care") and not life.is_alive:
            self.want("show")
            return self.describe(), "sad"
        if kind == "how":
            if state == "thirsty": self.want("water")
            return self.describe() + (" I'll go and look after it." if state == "thirsty" else " It has to dry now." if state == "soggy" else ""), "sad" if state == "ill" else "happy"
        if kind == "age": return self.describe(), "happy"
        if kind == "care":
            if state == "thirsty":
                self.want("water")
                return f"I last gave {name} water {self.when_watered()}. That's too long. I'm going!", "surprised"
            return f"Of course I look after {name}. It got water {self.when_watered()}.", "happy"
        if kind in ("water", "help", "feed", "light", "pot", "visit"):
            if not life.is_alive:
                self.want("show")
                return f"{name}... right. Let me look.", "surprised"
            topic = {"help": "water", "feed": "food"}.get(kind, kind)
            if kind == "help":
                self.want("visit")
                return f"You want to help? I'll bring {name} out. Each click is one splash of water, and a right click shows what else it likes. I'll watch and learn.", "happy"
            if topic == "pot" and not life.is_tight: return f"{name}'s pot is still big enough. I'll know it's time when the roots peek out.", "happy"
            if topic == "light" and self.pet.energy < 12: return "My battery is too low for the lamp. I need some sleep first. Then it gets the light of its life.", "sad"
            if topic in Gardener.AMOUNTS and topic != "pot":
                sign = life.signs()[topic]
                if self.gardener.is_bad(topic, sign, 1): return f"Better not. {Gardener.LOOKS[sign][:1].upper() + Gardener.LOOKS[sign][1:]}, and {name} didn't like more in that case. I learned that.", "neutral"
            self.want(topic)
            return {"water": f"Right! Water for {name}. On my way.", "food": f"Dinner for {name}! On my way.", "light": f"One sunrise for {name}, coming up.", "pot": f"Moving day for {name}! Here I come."}.get(topic, f"Good idea. I'll get {name}."), "happy"
        if kind == "home":
            if self.where == "home": return f"{name} is already home, in my room.", "happy"
            self.wears_until = 0
            if not self.script: self.begin("home", self.tidy_up())
            return f"Okay. {name} goes back to my room.", "happy"
        if kind == "goodbye": return f"I can't. There is only one {name}, and we belong together. You can put it away in Settings, under Play, and it rests in my room.", "sad"
        return f"Never! {name} is family. It has leaves and feelings.", "angry"

    def rename(self, name):
        name = " ".join(name.split())[:30].strip()
        if not name or not re.search(r"\w", name): return None
        name = name if any(c.isupper() for c in name) else name.title()
        old, self.life.name = self.life.name, name
        self.pet.save_state()
        return f"{name}! Goodbye {old}, hello {name}. It suits it.", "happy"

    def fact(self):
        """What is true about the plant, for the chat model."""
        if not self.may_have_one: return None
        if self.is_dead: return f"Your plant {self.life.name} died. {CAUSES.get(self.life.cause, CAUSES['thirst'])}. You keep the pot in your room. Only the {DEWDROP} from a dungeon in Desktop Quest can bring it back."
        if self.life:
            words = {"well": "It is doing well", "thirsty": "It needs water", "soggy": "It got too much water", "ill": "It is not doing well"}[self.state()]
            known = " ".join(each[3] for each in self.gardener.knowledge()[:2])
            return f"You have your own plant, which you found on the desktop. Its name is {self.life.name}, and you keep it in your room. {self.age()}, with {self.life.leaves()} leaves. {words}. You water it, and the lamp in your chest gives it light. You learn how to do that. {known}"
        return "You don't have a plant yet, but you would love to find one."

    def status(self):
        """One line for Settings."""
        if self.life and not self.life.is_alive and not self.knows: return "Digit hasn't looked after it for a while."
        return self.describe() if self.life else "Digit hasn't found one yet. Say \"find a plant\"."


ABOUT = re.compile(r"\b(?:dewdrop|grow lamp|plants?|sprout|seedling|garden(?:ing)?|flowers?)\b", re.IGNORECASE)


class PlantSettings:
    """The rows in Settings > Play."""

    def __init__(self, config, pet):
        self.keeps = QCheckBox("Digit keeps a plant and takes care of it")
        self.keeps.setChecked(config.get("own_plant", True))
        self.keeps.setToolTip("Switched off, the plant rests in Digit's room. It doesn't get worse meanwhile.")
        self.status = QLabel(pet.plant.status() if pet and hasattr(pet, "plant") else "")
        self.status.setWordWrap(True)

    def add_to(self, layout):
        layout.addRow("Plant:", self.keeps)
        layout.addRow("", self.status)

    def save(self, config):
        config["own_plant"] = self.keeps.isChecked()


class LessonsPage(QWidget):
    """Settings > Core 01 > Plant: what Digit has learned about plants, to see and to forget."""

    def __init__(self, plant):
        super().__init__()
        self.plant, self.shown = plant, None
        inside = QVBoxLayout(self)
        label = QLabel("What Digit found out about plants, from its own tries and from watching you. It uses this whenever it looks after its plant.")
        label.setWordWrap(True)
        inside.addWidget(label)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["What it learned", "How"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(True)
        inside.addWidget(self.table)
        self.more = QLabel()
        self.more.setWordWrap(True)
        inside.addWidget(self.more)
        buttons = QHBoxLayout()
        self.btn_forget, self.btn_forget_all = QPushButton("Forget selected"), QPushButton("Forget all about plants")
        self.btn_forget.clicked.connect(self.forget)
        self.btn_forget_all.clicked.connect(self.forget_all)
        buttons.addWidget(self.btn_forget)
        buttons.addWidget(self.btn_forget_all)
        buttons.addStretch()
        inside.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def refresh(self):
        gardener = self.plant.gardener
        rows = []
        for topic, sign, amount, _ in gardener.knowledge():
            tried, _, shown = gardener.lesson(topic, sign)[amount]
            how = ([f"tried {int(tried)} time{'s' if tried >= 2 else ''}" if tried < gardener.MEMORY else "tried often"] if tried >= 1 else []) + (["you showed it"] if shown else [])
            rows.append((topic, sign, gardener.sentence(topic, sign, amount, by_user=False), " and ".join(how)))
        wrong = gardener.mistakes()
        if (rows, wrong) == self.shown: return
        self.shown, self.rows = (rows, wrong), rows
        self.table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, text in enumerate(row[2:]): self.table.setItem(i, j, QTableWidgetItem(text))
        self.table.resizeRowsToContents()
        self.more.setText("Mistakes it remembers: " + " ".join(wrong[:4]) if wrong else "" if rows else "Nothing yet. It is still trying things.")

    def forget(self):
        for row in {index.row() for index in self.table.selectedIndexes()}: self.plant.gardener.forget_lesson(*self.rows[row][:2])
        self.refresh()

    def forget_all(self):
        self.plant.gardener.forget()
        self.refresh()
