"""Everyday computer tasks in the chat: "empty my recycle bin", "how full is my drive", "lock the computer".

The chat model has no part in this. find() recognizes a request, computer.py does it, and Digit says what
really happened. Safety rules, which every change here has to keep:
- What can't be undone or closes the user's work (RISKY) needs a clear yes in the very next message, after
  Digit said what it is about to do. It can't be a step of a trick, and nothing but answer() can start it.
- answer() only gets what the user typed or said, never what the model wrote.
"""
import os
import random
import re
import time

from PyQt6.QtCore import QThread, QTimer, pyqtSignal

import commands
import computer
import songs
import tidy

YES_LASTS = 120 # Seconds
COUNTDOWN = {"shut down": 10, "restart": 10, "sign out": 10, "sleep": 5} # Seconds in which "stop" still helps
RISKY = {"empty bin", "free up space", "shut down", "restart", "sign out"}
LOW_SPACE = 0.1
HAS_VOLUME = computer.IS_WINDOWS # Elsewhere, commands.py presses the keys for it

PC = r"(?:(?:the|my|this|your) )?(?:whole )?(?:computer|laptop|pc|desktop computer|machine|windows|system)"
BIN = r"(?:(?:the|my|this|your) )?(?:(?:windows|computer's|desktop) )?(?:recycl(?:e|ing) ?bin|trash(?: ?(?:can|bin))?|garbage(?: ?(?:can|bin))?|rubbish ?bin|waste ?(?:bin|basket)|bin)"
SCREEN = r"(?:(?:the|my|this) )?(?:laptop(?:'s)? )?(?:screen|display|monitor)(?:'s)?"
WINDOWS = r"(?:(?:all|everything|every window|all (?:of )?(?:the|my) windows|all windows|(?:the|my) windows|all (?:the |my )?(?:apps|programs)))"
DRIVE = r"(?:(?:hard |disk |ssd |storage )?(?:drives?|disks?)|ssd|storage|disk space|hard drives?)"

REQUESTS = [(re.compile(pattern, re.IGNORECASE), kind, value) for pattern, kind, value in [
    (rf"(?:empty|clear|clean|take|throw|dump|purge)(?: out)? {BIN}(?: out)?|(?:delete|remove|erase|clear) (?:everything|all(?: of it| the files| files)?|the (?:files|stuff|trash)|what's) (?:in|from|inside) {BIN}", "empty bin", None),
    (rf"(?:how (?:big|full|large) is|what(?:'s| is) (?:in|inside)|how (?:much|many)(?: \w+)?(?: (?:is|are|do i have))?(?: there)? (?:in|inside)|check|is there (?:anything|something) in|is|look (?:in|into|inside)) {BIN}(?: (?:full|empty))?", "look in bin", None),
    (rf"(?:open|show me|show) {BIN}", "open", "bin"),
    (rf"(?:free up|make|clear(?: up)?|i need)(?: (?:some|more|me some|a bit of))? (?:disk |drive |storage |hard drive )?(?:space|room|storage)(?: (?:on|in) (?:{PC}|(?:(?:the|my) )?(?:[a-z] )?{DRIVE}))?", "free up space", None),
    (rf"(?:how full (?:is|are)|check) (?:the |my |all (?:of )?my )?(?:[a-z][: ] ?)?{DRIVE}|how full is {PC}|(?:is|are) (?:the |my )?(?:[a-z][: ] ?)?{DRIVE} (?:almost |nearly )?full"
     rf"|how much (?:free |disk |storage |drive |more )*(?:space|room|storage)(?: (?:do i have|have i got|is|is there|are))?(?: (?:left|free))?(?: (?:on|in) (?:{PC}|(?:the |my )?(?:[a-z][: ] ?)?{DRIVE}))?(?: (?:left|free))?|(?:free |disk |drive )+space(?: left)?", "space", None),
    (rf"lock(?: up)? (?:{PC}|{SCREEN})|lock it(?: up)?", "lock", None),
    (rf"(?:put|send) {PC} (?:to|into) (?:sleep|bed|standby|sleep mode)|(?:sleep|suspend) {PC}|make {PC} (?:go to )?sleep", "sleep", None),
    (rf"(?:shut ?down|turn off|switch off|power off|power down|shut off) {PC}|(?:shut|turn|switch|power) {PC} (?:down|off)", "shut down", None),
    (rf"(?:restart|reboot) {PC}|turn {PC} off and (?:back )?on(?: again)?", "restart", None),
    (rf"(?:sign|log)(?: me)? ?(?:out|off)(?: (?:of|from) {PC})?", "sign out", None),
    (rf"(?:minimi[sz]e|hide) {WINDOWS}|(?:show|go to)(?: me)? (?:the|my) desktop(?: screen)?", "minimize", None),
    (rf"(?:(?:bring|put|get|give me) (?:back )?(?:all )?(?:of )?(?:the |my )?(?:windows|apps|programs) back|bring back (?:all )?(?:the |my )?(?:windows|apps|programs)|(?:restore|un-?minimi[sz]e) {WINDOWS})(?: again)?", "bring back", None),
    (r"(?:take|make|grab|capture|snap|get)(?: me)? (?:a |another )?(?:screen ?shot|screen ?grab|screen ?cap(?:ture)?|picture of (?:the|my) (?:whole )?(?:screens?|desktop))(?: of (?:the|my|this)(?: whole)? (?:screens?|desktop))?|screen ?shot(?: (?:this|that|it|(?:the|my) screen))?|capture (?:the|my) screen", "screenshot", None),
    (rf"(?:how much battery(?: (?:do i have|is|have i got))?(?: (?:left|there))*|(?:what(?:'s| is)|how(?:'s| is)|check|how full is|is) (?:the|my) battery(?: (?:level|life|percentage|status|at|doing|charged|charging|full|low))?|battery(?: (?:level|status|life|percentage))?|(?:is|are) (?:{PC}|you) (?:charging|plugged in)|how long will (?:the|my) battery last)", "battery", None),
    (rf"(?:am i|are we|is {PC}) (?:connected(?: to (?:the )?(?:wi-?fi|internet|a network))?|online|on (?:the )?(?:wi-?fi|internet))|(?:is|how(?:'s| is)|check) (?:the|my) (?:wi-?fi|internet|network)(?: (?:connection|working|on|up|down|status|connected))*|(?:what|which) (?:wi-?fi|network)(?: network)? (?:am i|are we|is this)(?: (?:on|connected to|using))?|(?:wi-?fi|internet|network) status|do (?:i|we) have (?:wi-?fi|internet)", "network", None),
    (r"un-?mute (?:the |my )?(?:(?:computer|laptop|pc)(?:'s)?(?: (?:sound|volume|audio))?|volume|sounds?|audio|speakers?)|(?:turn|switch) (?:back )?on (?:the |my )?(?:sound|audio|speakers?|volume)|(?:turn|switch) (?:the |my )?(?:sound|audio|speakers?|volume) (?:back )?on(?: again)?|volume (?:back )?on", "silent", False),
    (r"(?:mute|silence) (?:the |my |all )?(?:(?:computer|laptop|pc)(?:'s)?(?: (?:sound|volume|audio))?|volume|sounds?|audio|speakers?)|(?:(?:turn|switch|shut) off|kill|cut) (?:the |my |all )?(?:(?:computer|laptop|pc)(?:'s)? )?(?:sounds?|audio|speakers?|volume)|(?:turn|switch|shut) (?:the |my )?(?:sound|audio|speakers?|volume) (?:all the way |completely )?off|volume off", "silent", True),
    (rf"(?:what(?:'s| is)|how (?:loud|high) is|check) (?:the|my) (?:{PC}(?:'s)? )?volume(?: (?:at|level|set to|now))*|how loud (?:is it|is {PC})|volume(?: level)?", "ask volume", None),
    (rf"(?:what(?:'s| is)|how (?:bright|high) is|check) (?:(?:the|my) (?:screen )?brightness|{SCREEN} brightness)(?: (?:at|level|set to|now))*|how bright is {SCREEN}|(?:screen )?brightness(?: level)?", "ask brightness", None),
]]

# --- Louder, quieter, brighter, darker. Read word by word, because people say it in a hundred ways ---

SOUND_WORDS = {"volume", "sound", "sounds", "audio", "music", "speaker", "speakers", "loudness", "song"}
LOUD_WORDS = {"louder", "quieter", "softer", "loud", "quiet", "soft", "quieten"}
SCREEN_WORDS = {"screen", "display", "monitor", "brightness"}
BRIGHT_WORDS = {"brighter", "darker", "dimmer", "lighter", "bright", "dark", "dim", "brighten", "darken"}
UP = {"up", "louder", "higher", "raise", "increase", "boost", "crank", "pump", "brighter", "lighter", "brighten"}
DOWN = {"down", "quieter", "softer", "lower", "decrease", "reduce", "quieten", "darker", "dimmer", "dim", "darken", "drop"}
PLAIN = {"loud": 1, "bright": 1, "quiet": -1, "soft": -1, "dark": -1} # "Too loud" means down, "not loud enough" up
VERBS = {"turn", "crank", "pump", "bring", "make", "raise", "increase", "boost", "lower", "decrease", "reduce", "quieten", "brighten", "darken", "dim", "drop"}
LITTLE = {"little", "bit", "notch", "touch", "tad", "smidge", "slightly", "hair", "tiny", "smidgen"}
LOTS = {"lot", "much", "way", "far", "lots", "significantly", "considerably", "loads", "ton"}
WHOLLY = {"max", "maximum", "completely", "fully", "full", "blast", "maxed"}
OTHER = {"the", "my", "a", "an", "of", "on", "for", "me", "us", "by", "some", "more", "less", "to", "at", "it", "this", "that", "is", "too", "not", "so", "enough", "back", "again", "even", "still", "all", "percent", "points", "point",
         "notches", "computer", "laptop", "pc", "windows", "system", "tv", "level", "and", "i", "want", "need", "like", "give", "get", "put", "set", "change", "adjust", "have", "go", "please", "just", "then", "now", "in", "half", "halfway", "double", "twice", "as", "cut",
         "minimum", "min", "lowest", "highest", "possible", "setting", "couple", "here", "playing", "be", "little", "than", "before", "zero", "another", "take"}
VOCABULARY = SOUND_WORDS | LOUD_WORDS | SCREEN_WORDS | BRIGHT_WORDS | UP | DOWN | VERBS | LITTLE | LOTS | WHOLLY | OTHER


def _with_digits(text):
    """"Twenty five percent" as "25 %"."""
    words = {word: number for word, number in _tricks().WORDS.items() if word not in ("one", "a", "half", "max", "maximum", "full", "the max")}
    text = re.sub(rf"\b(?:{'|'.join(sorted(words, key=len, reverse=True))})\b", lambda m: str(words[m[0]]), text)
    text = re.sub(r"\b([2-9]0)[ -]([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), text)
    return re.sub(r"\bone (?=percent|point|%)", "1 ", text)


def _find_level(text, context=()):
    """What to do with the volume or the brightness: (kind, value), or None. context is what the last message
    was about, as ("volume", 1) after "turn it up", so that "a bit more" counts too."""
    said = re.sub(r"(?<=\w)'s\b", "", _with_digits(text.lower().replace("it's", "it is").replace("that's", "that is"))).replace("%", " percent ")
    said = re.sub(r"\bfrom \d+(?: percent)? (?=to\b)", "", said)
    said = re.sub(r"\bfull blast\b", "max", said)
    words = re.findall(r"[\w']+", said)
    numbers = [int(word) for word in words if word.isdigit()]
    have = {word for word in words if not word.isdigit()}
    if not words or len(words) > 14 or len(numbers) > 1 or have - VOCABULARY or words[0] in ("is", "have", "than"): return None
    if "in here" in said or said.strip(" .!") in ("quiet down", "soft"): return None # The room, or Digit itself
    bright, loud = bool(have & (SCREEN_WORDS | BRIGHT_WORDS)), bool(have & (SOUND_WORDS | LOUD_WORDS))
    if bright and loud: return None
    named = bool(have & (SCREEN_WORDS | SOUND_WORDS)) # Not only "it"
    what = "brightness" if bright else "volume" if loud else context[0] if context else "volume"
    if what == "volume" and not HAS_VOLUME: return None
    at_all = named or bool(context)

    signs = {1 for _ in have & UP} | {-1 for _ in have & DOWN}
    adjectives = {PLAIN[word] for word in have & PLAIN.keys()}
    if adjectives and not signs and (have & {"too", "not", "less", "more", "enough", "so"} or have & {"make", "turn", "set"}):
        signs = adjectives
        if have & {"too", "less"} or "not" in have and "enough" not in have: signs = {-sign for sign in signs} # "Not so loud"
        if "not" in have and "enough" in have and adjectives == {-1}: signs = {-1}
    elif "less" in have and signs: signs = {-sign for sign in signs}
    if not signs and at_all and have & {"more", "less"}: signs = {context[1] if context and "more" in have else 1 if "more" in have else -1}
    if len(signs) > 1: return None
    sign = next(iter(signs), 0)

    clear = at_all or bool(have & (LOUD_WORDS | BRIGHT_WORDS)) or bool(sign and have & {"it", "this", "that"} and have & VERBS) or bool(sign and numbers and set(words) & {"percent", "up", "down"})
    if not clear: return None
    if (at_all or adjectives) and have & {"double", "twice"}: return f"{what} times", 2
    if (at_all or adjectives) and "half" in have and have & {"in", "as", "cut", "by"}: return f"{what} times", 0.5
    if adjectives and not sign: return None
    is_goal = bool(re.search(r"\b(?:to|at) (?:the )?(?:\d|max|full|half|min|lowest|highest|zero)", said))
    if at_all:
        if have & {"half", "halfway"}: return f"{what} to", 50
        if have & {"minimum", "min", "lowest"}: return f"{what} to", 0
        if have & (WHOLLY | {"highest"}) and sign >= 0 and not numbers: return f"{what} to", 100
        if numbers and (is_goal or not sign): return (f"{what} to", min(100, numbers[0])) if have & {"to", "at", "percent"} or named and len(words) < 5 else None
    elif numbers and is_goal: return (f"{what} to", min(100, numbers[0])) if sign else None
    if not sign: return None
    if "all" in have and "way" in have or have & WHOLLY: return f"{what} to", 100 if sign > 0 else 0
    amount = numbers[0] * (5 if have & {"notches", "notch"} else 1) if numbers else 10 if have & LITTLE else 40 if have & LOTS else 10 if what == "volume" else 20
    return (f"{what} by", sign * min(100, amount)) if amount else None


# --- Songs of any player. songs.py is about which song to play; this is about the one that plays ---

SONG = r"(?:songs?|tracks?|tunes?|music)"
NEW_ONE = rf"(?:(?:something|anything) (?:else|different|new|better|good)|(?:the |a |an |to )*(?:next|another|different|new|other|better)(?: (?:one|{SONG}))?)"
LEAD = r"(?:(?:i (?:want|need|wanna|would like|'d like)|i'd like|let's|lets|let me|you should|time to|can we|could we|we should|maybe|how about|what about) (?:you )?(?:to )?(?:have |hear )?)?"
MUSIC = [(re.compile(pattern, re.IGNORECASE), kind) for pattern, kind in [
    (rf"{LEAD}(?:change|switch|swap|skip|pass|flip|move)(?: up| out| over| past| on)?(?: from)? (?:to )?(?:(?:the|this|that|my|whatever|what's|what is|current|whole) )*(?:{SONG}|playing|playing now)(?: one)?(?: (?:to|for|with|and play) {NEW_ONE})?(?: (?:now|up))?", "next"),
    (rf"{LEAD}(?:play|put on|give me|go to|skip to|skip ahead to|skip forward to|switch to|change to|jump to|move on to|move to|on to|start|hear|listen to)?(?: me)? ?(?:the |a |an )?(?:next|another|different|new|other) {SONG}(?: (?:instead|on))?", "next"),
    (rf"(?:next|skip|change|switch) {SONG}|new {SONG}", "next"),
    (rf"i(?:'m| am) (?:tired|sick|bored) of (?:this|that|the) {SONG}|i don't (?:want|wanna)(?: to)? (?:hear|listen to) (?:this|that)(?: {SONG}| one)?(?: anymore)?|(?:not|no more of) this {SONG}|enough of this {SONG}", "next"),
    (rf"{LEAD}(?:play|put on|find|give me|hear)(?: me)? (?:something|anything) (?:else|different)(?: instead)?|{LEAD}(?:something else|something different)", "else"),
    (rf"{LEAD}(?:go )?(?:back )?(?:to )?(?:play |go back to |skip back to |put on )?(?:the |that )?(?:previous|last|earlier) {SONG}(?: again)?|{LEAD}(?:go|skip) back (?:a|one|1) {SONG}|(?:go|skip) back to the {SONG} before|play the {SONG} before(?: this(?: one)?)?", "previous"),
    (rf"(?:restart|start over|replay) (?:the|this|that) {SONG}|(?:start|play) (?:the|this|that|it)(?: {SONG})? (?:over|from the (?:start|beginning|top))(?: again)?", "restart"),
    (rf"{LEAD}(?:pause|stop|halt|hold|kill|turn off|switch off|shut off|cut)(?: playing)? (?:(?:the|my|this|that) )?(?:{SONG}|video|movie|playlist)(?: (?:for (?:a (?:second|sec|moment|minute|bit))|now|playing))?|turn (?:the |this |that )?(?:{SONG}) off|stop playing(?: {SONG})?|no more music", "pause"),
    (rf"{LEAD}(?:play|resume|start|continue|un-?pause)(?: playing)? (?:the|my|this|that) (?:{SONG}|video|movie|playlist)(?: again)?|resume(?: playing)?(?: music)?|un-?pause(?: it| music)?|continue playing|keep playing|turn the {SONG} (?:back )?on|(?:play|start) the {SONG} again", "play"),
]]
# Clear only while nothing else could be meant, such as a riddle
SHORT_MUSIC = {"next": re.compile(r"(?:skip|skip (?:it|this|that|ahead|forward)(?: one)?|next(?: one)?(?: please)?|change it up)", re.IGNORECASE), "pause": re.compile(r"pause(?: (?:it|this|that))?", re.IGNORECASE)}
PLAYERS = {"wmplayer": "Windows Media Player", "microsoft.media.player": "Media Player", "spotify": "Spotify", "vlc": "VLC", "floorp": "Floorp", "firefox": "Firefox", "chrome": "Chrome", "msedge": "Edge", "brave": "Brave", "opera": "Opera",
           "itunes": "iTunes", "applemusic": "Apple Music", "winamp": "Winamp", "foobar2000": "foobar2000", "musicbee": "MusicBee", "aimp": "AIMP", "mpc-hc64": "MPC", "tidal": "TIDAL", "deezer": "Deezer", "video.ui": "Movies & TV"}
STREAMS = {"spotify", "floorp", "firefox", "chrome", "msedge", "brave", "opera", "applemusic", "tidal", "deezer"} # What Digit opens in media player isn't in these


def find_music(text, pet_name="Digit", short=True):
    """What to do with the song that plays: "next", "else" (play something else), "previous", "restart", "pause" or "play". Or None."""
    text = _plain(text, pet_name)
    if short:
        for kind, pattern in SHORT_MUSIC.items():
            if pattern.fullmatch(text): return kind
    return next((kind for pattern, kind in MUSIC if pattern.fullmatch(text)), None)


OPEN = re.compile(r"(?:open|show|show me|go to|pull up|bring up|launch|start|take me to)(?: up)? (?P<what>.+)", re.IGNORECASE)
FOLDERS = [ # Music, pictures and videos need the word "folder", because "open music" may mean a player
    (r"downloads?(?: folder)?", "Downloads"), (r"(?:documents?|docs)(?: folder)?", "Documents"), (r"desktop folder", "Desktop"),
    (r"pictures?(?: folder)?|photos? folder", "Pictures"), (r"(?:music|songs?) folder", "Music"), (r"(?:videos?|movies?) folder", "Videos"), (r"screen ?shots?(?: folder)?", "Screenshots"),
]
PLACES = [(r"(?:recycl(?:e|ing) ?bin|trash(?: ?can)?)", "bin"), (r"(?:pc|computer)|my (?:pc|computer)|this pc|(?:windows |file )explorer|drives", "this pc")]
ADDRESSES = {"bin": "shell:RecycleBinFolder", "this pc": "shell:MyComputerFolder"}
PAGES = [
    (r"display|screen|monitor|resolution|brightness", "display"), (r"sounds?|audio|volume|speakers?", "sound"), (r"wi-?fi|wireless", "wi-fi"), (r"network|internet|ethernet", "network"),
    (r"blue ?tooth|devices", "bluetooth"), (r"battery", "battery"), (r"power|sleep", "power"), (r"storage|disk", "storage"), (r"default (?:apps?|browser|programs?)", "default apps"),
    (r"start-?up(?: (?:apps?|programs?))?", "startup apps"), (r"(?:installed )?(?:apps?|programs?)|uninstall(?: (?:apps?|programs?))?", "apps"), (r"notifications?", "notification"),
    (r"wallpaper|background", "wallpaper"), (r"colou?rs?|theme|dark mode", "color"), (r"taskbar", "taskbar"), (r"lock ?screen", "lock screen"), (r"personali[sz]ation", "personalization"),
    (r"mouse", "mouse"), (r"touch ?pad", "touchpad"), (r"keyboard|typing", "keyboard"), (r"printers?", "printer"), (r"date|time|clock|date and time|time and date", "time"), (r"language|region", "language"),
    (r"mic(?:rophone)?", "microphone"), (r"camera|webcam", "camera"), (r"privacy", "privacy"), (r"(?:windows )?updates?", "update"), (r"night ?light", "night light"), (r"about|system", "about"),
]
EASY_PAGES = {"bluetooth", "night light", "wi-fi"} # Clear without the word "settings"

SURE = re.compile(r"(?:(?:oh |well )?(?:yes|yeah|yep|yup|yes i am|absolutely|definitely|do it|go ahead|go for it|empty (?:it|them)(?: all)?|i(?:'m| am) sure|for sure|sure)(?: (?:please|sir|digit|do it|do that|go ahead|empty (?:it|them)|shut (?:it )?down|restart(?: it)?|i(?:'m| am) sure|to all|now))*[\s,.!]*)+", re.IGNORECASE)
NOT_SURE = re.compile(r"(?:(?:ok|okay|alright|all right|fine|right|please|maybe|i guess|i think so|uh huh|mhm+|k|cool|thanks|good)[\s,.!]*)+", re.IGNORECASE)
NO = re.compile(r"(?:(?:no|nope|nah|cancel(?: it| that)?|stop(?: it)?|don't(?: do (?:it|that))?|do not|never ?mind|not now|wait|leave it(?: alone)?|forget (?:it|about it)|abort|no thanks|no thank you)[\s,.!]*)+(?:(?:thanks|thank you|please)[\s,.!]*)?", re.IGNORECASE)
STOP = re.compile(r"(?:(?:no|stop|wait|cancel|abort|don't|do not|halt|never ?mind|hold on|not yet|not now|changed my mind|i changed my mind)(?: (?:it|that|please|digit|now|the (?:shut ?down|restart|countdown)|do (?:it|that)|shut (?:it )?down|restart))*[\s,.!]*)+", re.IGNORECASE)


def _tricks():
    import tricks # Here, because tricks.py needs this file
    return tricks


def _find_opening(text, apps):
    match = OPEN.fullmatch(text)
    if not match: return None
    what = re.sub(r"^(?:up |the |my |windows'? (?=.*settings))+", "", match["what"], flags=re.IGNORECASE).strip()
    if any(name.strip().lower() in (what.lower(), match["what"].lower()) for name in apps): return None # A Trusted App comes first
    for pattern, name in FOLDERS:
        if re.fullmatch(pattern, what, re.IGNORECASE): return "open folder", name
    for pattern, name in PLACES:
        if re.fullmatch(pattern, what, re.IGNORECASE): return "open", name
    tool = re.fullmatch(r"(task manager|control panel)", what, re.IGNORECASE)
    if tool: return "open tool", tool[1].lower()
    if re.fullmatch(r"(?:(?:windows|pc|computer|laptop|system) )?settings", what, re.IGNORECASE): return "open setting", ""
    page = re.fullmatch(r"(.+?) settings?(?: page)?|settings for (?:the |my )?(.+)", what, re.IGNORECASE)
    for pattern, name in PAGES:
        if re.fullmatch(pattern, (page[1] or page[2]) if page else what, re.IGNORECASE) and (page or name in EASY_PAGES): return "open setting", name
    return None


def _plain(text, pet_name):
    """The request without the words around it: "can you actually lock my computer for me" is "lock my computer"."""
    text = commands._strip_politeness(re.sub(r"\s+", " ", text.replace("’", "'")), pet_name)
    for _ in range(3): # "Okay now can you just ..."
        text = re.sub(r"^(?:(?:actually|just|maybe|really|please|kindly|go ahead and|go and|help me(?: to)?|i (?:want|need) you to|i'd like you to|i would like you to|now|then|and|so|also|but|quickly|(?:can|could|would|will) you|hey|ok|okay|alright|yo|no|well|sorry|i said|i meant|i mean|try to)[\s,]+)+(?=\w)", "", text, flags=re.IGNORECASE)
        text = commands._strip_politeness(text, pet_name)
    return re.sub(r"[\s,]+(?:right now|right|for me|again|real quick|quickly|would you|will you|could you|can you|if you can|a sec|man|dude|buddy)$", "", text, flags=re.IGNORECASE)


def find(text, pet_name="Digit", apps=(), context=()):
    """Returns (kind, value) if the user asks for one of these tasks, or None. context: see _find_level()."""
    text = _plain(text, pet_name)
    for pattern, kind, value in REQUESTS:
        if pattern.fullmatch(text): return kind, value
    return _find_level(text, context) or _find_opening(text, apps)


def describe(kind, value):
    """What a step of a trick does, for "when you say goodnight, I lock your computer"."""
    return {"look in bin": "check the recycle bin", "space": "check your drives", "lock": "lock your computer", "sleep": "put your computer to sleep", "minimize": "minimize all windows",
            "bring back": "bring your windows back", "screenshot": "take a screenshot", "battery": "check the battery", "network": "check the network",
            "silent": "mute the computer" if value else "unmute the computer", "ask volume": "check the volume", "ask brightness": "check the brightness",
            "music": {"next": "skip to the next song", "else": "play something else", "previous": "go back a song", "restart": "start the song over", "pause": "pause the music", "play": "start the music"}.get(value, "") if kind == "music" else "",
            "volume times": "change the volume", "brightness times": "change the brightness", "brightness to": f"set the brightness to {value}%", "brightness by": f"turn the brightness {'up' if (value or 0) > 0 else 'down'} by {abs(value or 0)}%" if kind == "brightness by" else "",
            "open": "open the recycle bin" if value == "bin" else "open This PC", "open folder": f"open your {value} folder", "open tool": f"open the {value}",
            "open setting": f"open the {value} settings" if value else "open Windows settings"}.get(kind, kind)


def size(count):
    """Bytes in words: "1.3 GB"."""
    for unit, one in (("TB", 1 << 40), ("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if count >= one: return f"{count / one:.{0 if count >= 10 * one else 1}f} {unit}".replace(".0 ", " ")
    return f"{count} bytes"


def _things(count): return "1 thing" if count == 1 else f"{count:,} things"


class Worker(QThread):
    """Does a task in the background, so Digit keeps moving."""
    finished_task = pyqtSignal(object)

    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        with computer.Com():
            try: result = self.work()
            except computer.Problem as e: result = str(e), "sad"
            except Exception as e:
                print(f"Computer Task Error: {e!r}")
                result = "That didn't work, and I'm not sure why. Sorry.", "sad"
        self.finished_task.emit(result)


class PcTasks:
    """Does the tasks for the chat and for tricks. pet is the DesktopPet."""

    def __init__(self, pet, start_thread, pc=computer):
        self.pet, self.start_thread, self.pc = pet, start_thread, pc
        self.pending = None # What Digit asked: dict(kind, question, since, about)
        self.worker = None
        self.level = () # ("volume" or "brightness", up or down, what Digit said), for "a bit more"
        self.emptied = False # Until the diary has it
        self.coming = "" # What happens at the end of the countdown
        self.countdown = QTimer(pet)
        self.countdown.setSingleShot(True)
        self.countdown.timeout.connect(self.time_is_up)

    @property
    def chat(self): return self.pet.chat_bubble

    @property
    def is_busy(self): return self.worker is not None and self.worker.isRunning()

    # --- In the chat ---

    def answer_first(self, text):
        """The answer to Digit's own question, or "stop" during the countdown. Comes before everything else, so that
        no other yes gets in between. Returns whether it was one."""
        pending, self.pending = self.pending, None
        said = commands.clean_answer(text, self.pet.config.get("pet_name", "Digit"))
        if len(said) > 60: return False # Nobody says yes or stop in that many words
        if self.coming and STOP.fullmatch(said):
            what, self.coming = self.coming, ""
            self.countdown.stop()
            return self.reply(text, "Okay, the computer stays awake." if what == "sleep" else "Phew. Okay, everything stays on.", "happy")
        history = self.chat.chat_history
        # Only the very next message counts. If Digit said anything since, a yes may be about that
        if not pending or not history or history[-1].get("content") != pending["question"]: return False
        if SURE.fullmatch(said):
            if time.monotonic() - pending["since"] > YES_LASTS: return self.reply(text, "That was a while ago, so I did nothing. Ask me again, and I'll do it.", "neutral")
            return self.carry_out(text, pending)
        if NO.fullmatch(said): return self.reply(text, {"empty bin": "Okay, your trash is safe with me. I didn't touch it."}.get(pending["kind"], "Okay, I did nothing."), "happy")
        if NOT_SURE.fullmatch(said) or re.match(r"(?:yes|yeah|yep|sure|ok|okay|no|nope)\b", said): # "Yes, but not today" would sound to the model as if it was done
            self.reply(text, "I haven't done anything yet. This one can't be taken back, so I need a clear yes or no." if pending["kind"] == "empty bin" else "I haven't done anything yet. I need a clear yes or no.", "neutral")
            self.pending = {**pending, "question": history_text(self.chat)}
            return True
        return False

    def answer(self, text):
        """Does what the user asks for. Returns whether it was one of these tasks."""
        level, self.level = self.level, ()
        history = self.chat.chat_history
        context = level[:2] if level and history and history[-1].get("content") == level[2] else ()
        task = find(text, self.pet.config.get("pet_name", "Digit"), self.pet.config["apps_map"], context)
        if not task: return False
        kind, value = task
        if kind.split()[0] in ("volume", "brightness"): self.level = (kind.split()[0], -1 if kind.endswith("by") and value < 0 or kind.endswith("times") and value < 1 else 1)
        if kind in ("shut down", "restart", "sign out"):
            words = {"shut down": "shut the computer down", "restart": "restart the computer", "sign out": "sign you out of Windows"}[kind]
            return self.ask(text, kind, f"That closes everything, me too. Save your work first. Should I really {words}? Yes or no?")
        self.start(text, lambda: self.work(kind, value), hides_chat=kind == "screenshot")
        return True

    def answer_music(self, text):
        """Next song, pause and so on, for whatever plays. Before the jukebox, which knows what to play instead. Returns whether it was that."""
        kind = find_music(text, self.pet.config.get("pet_name", "Digit"), short=not self.chat.games.game) if HAS_VOLUME else None
        if not kind: return False
        self.chat.games.offer = self.chat.core_chat.pending = None
        own = self.own_music(kind)
        if own is None: return self.start(text, lambda: self.music(kind))
        self.chat.tidier.forget()
        self.chat.chat_history.append({"role": "user", "content": text})
        if isinstance(own, tuple): self.chat.show_reply(*own)
        else: self.pet.jukebox.do(own)
        return True

    def own_music(self, kind):
        """If Digit plays its own quiet music: a request for the jukebox, or what to say. None if it doesn't play."""
        if not self.pet.jukebox.is_playing: return None
        if kind in ("next", "else"): return songs.Request("next")
        if kind == "pause": return songs.Request("stop")
        return ("It's playing already. Very quietly. Lean in.", "happy") if kind == "play" else ("With my own music I only go forward. Say \"next song\" or \"stop the music\".", "neutral")

    def reply(self, text, reply, emotion="happy"):
        self.chat.tidier.forget()
        self.chat.chat_history.append({"role": "user", "content": text})
        self.chat.show_reply(reply, emotion)
        return True

    def ask(self, text, kind, question, about=None, asked=False):
        """Asks before something risky. Nothing happens until answer_first() gets a yes."""
        if asked: self.chat.show_reply(question, "neutral")
        else: self.reply(text, question, "neutral")
        self.forget_other_questions()
        self.pending = {"kind": kind, "question": history_text(self.chat), "since": time.monotonic(), "about": about}
        return True

    def forget_other_questions(self):
        self.chat.tidier.forget()
        self.chat.games.offer = self.chat.core_chat.pending = None
        self.pet.tricks.forget()

    def start(self, text, work, hides_chat=False):
        """Works in the background, then replies in the chat."""
        chat = self.chat
        chat.tidier.forget()
        if self.is_busy: return self.reply(text, "One moment, I'm still busy with the last one.", "neutral")
        chat.chat_history.append({"role": "user", "content": text})
        self.pet.set_sprite("thinking")
        def done(result):
            if hides_chat: self.pet.show_chat()
            if self.emptied:
                self.emptied = False
                chat.core.diary.note("pc", "I emptied your recycle bin.")
            if isinstance(result, dict): self.ask(text, asked=True, **result)
            elif isinstance(result, songs.Request): self.pet.jukebox.do(result)
            else:
                chat.show_reply(*result)
                if len(self.level) == 2: self.level += (history_text(chat),)
                self.count_down()
        self.run(work, done, wait=400 if hides_chat else 0)
        if hides_chat: chat.hide() # The chat would be in the picture
        return True

    def run(self, work, done, wait=0):
        self.worker = Worker(work)
        self.worker.finished_task.connect(done)
        if wait: QTimer.singleShot(wait, lambda worker=self.worker: self.start_thread(worker))
        else: self.start_thread(self.worker)

    # --- After a yes ---

    def carry_out(self, text, pending):
        kind = pending["kind"]
        if kind == "empty bin": return self.start(text, lambda: self.empty_bin(*pending["about"]))
        self.coming = kind
        words = {"shut down": "Shutting down", "restart": "Restarting", "sign out": "Signing you out"}[kind]
        self.reply(text, f"{words} in {COUNTDOWN[kind]} seconds. Say \"stop\" if you change your mind.", "neutral")
        return self.count_down()

    def count_down(self):
        if self.coming and not self.countdown.isActive(): self.countdown.start(COUNTDOWN[self.coming] * 1000)
        return True

    def time_is_up(self):
        what, self.coming = self.coming, ""
        if not what: return
        self.pet.save_state()
        def work():
            if what == "sleep": self.pc.sleep()
            else: self.pc.power(what)
        def done(result):
            if not result: return
            self.pet.show_chat()
            self.chat.add_remark(result[0])
            self.pet.say(*result)
        self.run(work, done)

    def empty_bin(self, things, taken):
        """In the background, after the yes. Asks again if there is more in the bin than Digit said."""
        now, bytes_now = self.pc.look_in_bin()
        if not now: return "It's empty already. Somebody was faster than me.", "surprised"
        if now > things or bytes_now > taken: return self.question(now, bytes_now, "Wait, there's more in it now: ")
        self.pc.empty_bin()
        left, _ = self.pc.look_in_bin()
        if left >= now: return "I tried, but Windows didn't let me empty it. Everything is still in there.", "sad"
        self.emptied = True
        if left: return f"I emptied most of it. {_things(left)} wouldn't go, probably because {'it is' if left == 1 else 'they are'} in use.", "neutral"
        gone = f"{_things(now)} gone, {size(bytes_now)} free again"
        return random.choice([f"Done, it's empty! {gone}. I looked the Recycle Bin right in the eye.", f"Emptied! {gone}. It burped.", f"All gone! {gone}. I was very brave."]), "happy"

    def question(self, things, taken, start=""):
        return dict(kind="empty bin", about=(things, taken), question=f"{start}{_things(things)}, {size(taken)} in all. Once I empty the recycle bin, nobody can bring {'it' if things == 1 else 'them'} back. Should I? Yes or no?")

    # --- The tasks, in the background. Each returns (reply, emotion), or a question ---

    def work(self, kind, value):
        pc = self.pc
        if kind == "empty bin":
            things, taken = pc.look_in_bin()
            return self.question(things, taken, "In your recycle bin: ") if things else (random.choice(["It's already empty. Even the Recycle Bin has nothing on you.", "There's nothing in it. I checked twice. It stared back."]), "happy")
        if kind == "look in bin":
            things, taken = pc.look_in_bin()
            return (f"There {'is' if things == 1 else 'are'} {_things(things)} in your recycle bin, {size(taken)} in all. Say \"empty my recycle bin\" if you want {'it' if things == 1 else 'them'} gone.", "happy") if things else ("Your recycle bin is empty.", "happy")
        if kind == "space": return self.describe_space()
        if kind == "free up space":
            things, taken = pc.look_in_bin()
            if things: return self.question(things, taken, f"{self.describe_space()[0]} The quickest win is your recycle bin: ")
            pc.open_setting("storage")
            return f"{self.describe_space()[0]} Your recycle bin is empty, so I opened the storage settings. They show what takes the most space.", "neutral"
        if kind == "battery":
            state = pc.battery()
            if not state: return "I can't find a battery. This one lives on the wall socket.", "neutral"
            percent, plugged, left = state
            if plugged: return f"The battery is at {percent}%, and it's plugged in.{' Full belly.' if percent >= 95 else ''}", "happy"
            time_left = f" Windows guesses {f'about {round(left / 3600, 1):g} hours' if left >= 5400 else f'{round(left / 60)} minutes'} more." if left else ""
            return f"The battery is at {percent}%, and it isn't plugged in.{time_left}{' Feed it soon!' if percent <= 25 else ''}", "surprised" if percent <= 10 else "neutral"
        if kind == "network":
            names, online = pc.network()
            if not names: return "You're not connected to any network. It's just you and me.", "sad"
            where = " and ".join(names)
            return (f"You're connected to {where}, and the internet works.", "happy") if online else (f"You're connected to {where}, but the internet doesn't answer.", "sad")
        if kind == "ask volume":
            percent, silent = pc.volume()
            return f"The volume is at {percent}%{', but the sound is off' if silent else ''}.", "happy"
        if kind == "music": return self.music(value)
        if kind.startswith("volume "):
            before, was_silent = pc.volume()
            goal = max(0, min(100, value if kind == "volume to" else round(before * value) if kind == "volume times" else before + value))
            pc.set_volume(goal, silent=False if goal and goal >= before else None)
            now, is_silent = pc.volume()
            if abs(now - goal) > 2: return f"I tried, but the volume is at {now}%.", "sad"
            if now == before and not was_silent: return f"It's at {now}% already.{' That is all it has.' if now == 100 else ' Quieter than that is only outer space.' if now == 0 else ''}", "neutral"
            return f"{'Louder' if now > before else 'Quieter' if now < before else 'Sound is back'}! The volume is at {now}% now.{' But the sound is off. Say unmute the computer.' if is_silent and now else ''}", "happy"
        if kind == "silent":
            pc.set_volume(silent=value)
            return ("The computer is muted. You won't hear me either. Say \"unmute the computer\" to undo it.", "neutral") if value else (f"Sound is back, at {pc.volume()[0]}%.", "happy")
        if kind == "ask brightness": return f"The brightness is at {pc.brightness()}%.", "happy"
        if kind.startswith("brightness "):
            before = pc.brightness()
            goal = max(0, min(100, value if kind == "brightness to" else max(10, round(before * value)) if kind == "brightness times" else max(min(before, 10), before + value))) # Dimming never ends in the dark
            if goal == before: return f"The laptop's screen is at {before}% already.", "neutral"
            pc.set_brightness(goal)
            for _ in range(5): # The screen may take a moment
                now = pc.brightness()
                if now != before or goal == before: break
                time.sleep(0.3)
            if now == before != goal: return f"I tried, but the brightness is still at {now}%.", "sad"
            return f"{'Brighter' if now > before else 'Darker'}! The laptop's screen is at {now}% now.", "happy"
        if kind == "minimize":
            pc.minimize_all()
            return "Swoosh! Say \"bring my windows back\" when you miss them.", "happy"
        if kind == "bring back":
            pc.bring_back()
            return "And they're back!", "happy"
        if kind == "lock":
            pc.lock()
            return "Locked. I'll guard it.", "happy"
        if kind == "sleep":
            if pc.sleep_kind() == "": return "This computer can't sleep.", "sad"
            self.coming = "sleep"
            return "Good night, computer. Say \"stop\" if you're not done yet.", "relaxed"
        if kind == "screenshot":
            path = pc.take_screenshot(self.screenshots())
            return f"Got it! It's in your {os.path.basename(os.path.dirname(path))} folder. Say \"open my screenshots\" to see it.", "happy"
        if kind == "open folder":
            place = self.screenshots() if value == "Screenshots" else tidy.user_folders()[value]
            if not os.path.isdir(place): return f"I can't find your {value} folder.", "sad"
            pc.open_place(place)
            return f"Here are your {value}!" if value not in ("Music", "Desktop") else f"Here's your {value} folder!", "happy"
        if kind == "open":
            pc.open_place(ADDRESSES[value])
            return ("Here's your recycle bin. I'll wait over there." if value == "bin" else "Here's your computer. I live in there!"), "happy"
        if kind == "open tool":
            pc.open_tool(value)
            return f"Opening the {value}!{' Please be nice to my process.' if value == 'task manager' else ''}", "happy"
        if kind == "open setting":
            pc.open_setting(value)
            return f"Opening the {value} settings!" if value else "Opening Windows settings! Mine are in the menu when you right-click me.", "happy"
        raise computer.Problem("I don't know how to do that.")

    def music(self, kind):
        """Uses the keys of whatever plays. Returns (reply, emotion), or a request for the jukebox to choose something."""
        pc = self.pc
        playing = pc.players()
        known = [name for name in playing if name in PLAYERS] or playing # A game or a call isn't a player
        name = PLAYERS.get(known[0], known[0]) if known else ""
        if kind == "play":
            if known: return f"{name} is playing already. Say \"turn it up\" if you can't hear it.", "neutral"
            pc.press_media("play")
            if not self.heard(True): return "I pressed play, but nothing started. Say \"pick a song\", and I'll find one.", "neutral"
            return "And the music is back!", "happy"
        if not known:
            if kind == "else": return songs.Request("mix")
            return ("I don't hear any music, so there's nothing to pause.", "neutral") if kind == "pause" else ("I don't hear any music right now. Say \"pick a song\", or \"play\" and a song's name.", "neutral")
        if kind == "pause":
            pc.press_media("play", known[0])
            return ("Paused. Say \"resume\" when you want it back.", "happy") if self.heard(False) else (f"I pressed pause, but {name} is still going.", "sad")
        box = self.pet.jukebox
        # Digit opened this song alone, so the player has nothing to go to
        alone = len(box.last_list) == 1 and box.last and time.monotonic() - box.last_at < (box.last.seconds or 240) + 60 and known[0] not in STREAMS
        if alone and kind in ("next", "else"): return songs.Request("pick")
        if alone and kind == "previous": return "I only opened this one song, so there's nothing before it. Say \"play\" and the name of the one you want.", "neutral"
        pc.press_media("previous" if kind == "restart" else "next" if kind == "else" else kind, known[0])
        if kind == "restart": return f"From the top! I pressed the back button in {name}.", "happy"
        return f"I pressed \"{'next' if kind != 'previous' else 'back'}\" in {name}. If it's still the same song, there is nothing {'after' if kind != 'previous' else 'before'} it.", "happy"

    def heard(self, wanted):
        """Whether music starts (True) or ends (False) within a moment."""
        for _ in range(5):
            time.sleep(0.4)
            if bool(self.pc.players()) == wanted: return True
        return False

    def screenshots(self): return os.path.join(tidy.user_folders()["Pictures"], "Screenshots")

    def describe_space(self):
        found = self.pc.drives()
        if not found: return "I couldn't look at your drives.", "sad"
        parts = [f"{name} has {size(free)} free of {size(total)}" for name, free, total in found]
        full = [name for name, free, total in found if total and free / total < LOW_SPACE]
        text = ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1] + "."
        return text + (f" {' and '.join(full)} {'is' if len(full) == 1 else 'are'} nearly full." if full else ""), "neutral" if full else "happy"

    # --- As a step of a trick ---

    def do(self, kind, value, tell):
        """Does a step of a trick, and tells only answers and problems."""
        if kind in RISKY: return "That needs your yes each time, so I didn't do it."
        if self.is_busy: return "I was still busy with something else."
        if kind == "music" and (own := self.own_music(value)) is not None:
            if not isinstance(own, tuple): self.pet.jukebox.do(own, tell)
            return ""
        def done(result):
            if isinstance(result, songs.Request): return self.pet.jukebox.do(result, tell)
            if result[1] == "sad" or kind in ("look in bin", "space", "battery", "network", "ask volume", "ask brightness"): tell(*result)
            self.count_down()
        self.run(lambda: self.work(kind, value), done)
        return ""

    def shut_down(self):
        """Digit closes. A countdown ends with it."""
        self.countdown.stop()
        self.coming = ""
        if self.worker: self.worker.wait(5000)


def history_text(chat):
    """The last message as the chat keeps it."""
    return chat.chat_history[-1]["content"] if chat.chat_history else ""
