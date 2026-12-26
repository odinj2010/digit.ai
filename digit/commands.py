"""Recognizes plain commands, such as "open calculator", in what the user says.

Small models often skip the tool token, so these run directly and right away.
Anything that isn't clearly a command goes to the model as usual.
"""
import json
import re

import bodies
import colors
import movies
import plant

UNITS = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600}
# Speech recognition writes small numbers as words
NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
           "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}
AMOUNT = rf"(\d+|{'|'.join(NUMBERS)})"

POLITE_START = re.compile(r"^(?:(?:hey|hi|ok|okay|please|can you|could you|would you|will you)\b[\s,]*)+", re.IGNORECASE)
POLITE_END = re.compile(r"[\s,]*\b(?:please|for me|now|thanks|thank you)$", re.IGNORECASE)

FIXED = [
    (r"(?:play|pause|resume|stop) (?:the |my )?(?:music|song|video)", "{{MEDIA_PLAY_PAUSE}}", "You got it!"),
    (r"(?:play |put on |skip to )?(?:the )?next (?:song|track)|skip (?:this |the )?(?:song|track)", "{{MEDIA_NEXT}}", "Next one!"),
    (r"(?:play |go back to )?(?:the )?(?:previous|last) (?:song|track)", "{{MEDIA_PREV}}", "Going back one!"),
    (r"(?:turn )?(?:the )?volume up|turn up the volume|turn it up", "{{MEDIA_VOL_UP}}", "Louder!"),
    (r"(?:turn )?(?:the )?volume down|turn down the volume|turn it down", "{{MEDIA_VOL_DOWN}}", "Quieter!"),
    (r"go to sleep|power down", "{{GO_TO_SLEEP}}", "Good night!"),
    (r"mute(?: (?:yourself|your voice|your sounds?))?|(?:be|stay) (?:quiet|silent)|be on mute|no (?:more )?sounds?", "{{MUTE}}", "Muted. I'll use my inside voice. Say \"unmute\" when you miss me."),
    (r"unmute(?: (?:yourself|your voice|your sounds?))?|(?:you can|you may) (?:talk|speak|make noise)(?: again)?|sounds? (?:back )?on", "{{UNMUTE}}", "I'm back! Did you miss my voice?"),
]


# Moves that only some characters have
SCREEN = r"(?:screen|monitor|display)"
GO_TO = r"(?:(?:go|walk|fly|move|jump|head|switch|hop) (?:back |over |up |down )?(?:on)?to )"
ARMS = r"(?:draw|pull out|take out|get out|use|ready|extend|transform (?:your (?:hand|arm) )?(?:in)?to a|turn your (?:hand|arm) into a|turn into a)"
MOVES = [
    (r"(?:hover|lift off|jets on|(?:use|fire|fire up|turn on|show me) your (?:boot )?jets)(?: around| a bit| for a bit)?", "hover", "Jets on!"),
    (rf"(?:fly|take off|blast off)(?: around)?(?: (?:a bit|for a bit|(?:on |across )?(?:my|the) {SCREEN}s?))?", "fly", "Jets on! Watch your head."),
    (r"(?:spin|turn|rotate) your head(?: around| all the way around)?|(?:do a )?head ?spin", "headspin", "Whee! My neck has no stops."),
    (r"(?:do|show me) (?:a|another|your best) (?:trick|move)|show off|show me (?:your moves|what you've got)", "any", "Watch this!"),
    (rf"(?:{ARMS} (?:your )?|show me your )(?:blade|sword|saber|knife|katana)(?: hand| arm)?(?: out)?|(?:blade|sword) (?:out|on|mode)|arm yourself", "arms:blade", ""),
    (rf"(?:{ARMS} (?:your )?|show me your )(?:cannon|blaster|arm cannon|buster|mega ?buster|gun)(?: arm| hand)?(?: out)?|(?:cannon|blaster) (?:out|on|mode)|(?:go |be )?mega ?man(?: mode)?|(?:fire|shoot)(?: (?:your|the) (?:cannon|blaster|gun))?(?: once)?|pew(?: pew)*", "arms:cannon", ""),
    (r"(?:put|fold) (?:away )?(?:your |the )?(?:blade|sword|cannon|blaster|gun|weapons?|arms?)(?: away| back| down)?|(?:hands|weapons|blade|sword|cannon|gun) (?:back|away|off|down)|stand down|at ease", "arms:away", ""),
    (r"(?:let's |lets |want to |wanna )?(?:have a |do a )?(?:sword ?fight|duel|fence)(?: (?:with )?(?:me|us|my (?:mouse|cursor|pointer)|the (?:mouse|cursor|pointer)))?|en garde|fight (?:me|my (?:mouse|cursor|pointer))", "arms:duel", ""),
    (r"(?:do (?:some )?)?target practice|(?:shoot|fire|aim)(?: at)? (?:my|the) (?:mouse|cursor|pointer)(?: pointer)?|shoot at me", "arms:practice", ""),
    (r"(?:(?:do |fire |shoot |use )?(?:a |your )?(?:charged?(?: up)?|big|mega|super)(?: up)? ?(?:shot|blast|beam)|charge(?: up)?(?: (?:your |the )?(?:cannon|blaster))?(?: and (?:fire|shoot))?|full power|maximum power)", "arms:charge", ""),
    (r"(?:(?:do |practice |show me )?(?:some |your )?(?:sword|blade|ninja|fighting) (?:moves|training|tricks|practice|skills)|train with your (?:sword|blade)|slash(?: (?:something|the air))?)", "arms:train", ""),
    (r"boo+|(?:look out|watch out)(?: behind you)?|behind you|what was that (?:noise|sound)", "arms:startled", ""),
    (r"(?:(?:shoot|fire|throw|make|do) (?:some |the |your )?)?confetti(?: cannon)?(?: please)?|party time|let's (?:party|celebrate)", "arms:confetti", ""),
    (r"sit(?: down)?|have a seat|take a (?:seat|break|rest)", "sit", "Ah, that's better."),
    (r"come (?:here|back|over|over here|to me|back here)", "come", "On my way!"),
    (rf"(?:how many|what|which) {SCREEN}s? (?:do i have|do you see|can you see|are there|are you on|is it)|where are you", "screens", ""),
]
SIDES = {"left": "left", "right": "right", "top": "up", "upper": "up", "bottom": "down", "lower": "down", "main": "main", "first": "main",
         "laptop": "laptop", "tv": "tv", "television": "tv", "other": "other", "second": "other", "next": "other"}
TELEPORT = re.compile(
    r"(?:(?:teleport|warp|beam)(?: yourself)?(?: (?:away|around|somewhere(?: else)?))?"
    r"|(?:open(?: up)?|make|create|use|take|do|show me|go through|walk through|jump through) (?:a|the|your|another) (?:portal|teleport(?:er)?)(?: behind you(?:rself)?)?"
    r"(?: and (?:go|walk|jump|step) (?:through|in)(?: it)?)?)"
    rf"(?: (?:back |over )?(?:(?:(?:on)?to (?:the |my |your )?(?P<side>{'|'.join(SIDES)})(?:[ -]hand)?(?: {SCREEN})?)|(?P<here>to me|here|over here|to (?:the|my) mouse)))?", re.IGNORECASE)
NAMED_SCREEN = re.compile(
    r"\b(?:the |my |your )(?:"
    rf"(?=({'|'.join(SIDES)})\b)(?:(?:laptop|tv|television)(?: {SCREEN})?|\w+(?:[ -]hand)? {SCREEN}))(?=$| right(?: now)?$)", re.IGNORECASE)
GO_TO_SCREEN = re.compile(rf"{GO_TO}(?:the |my |your )?(?:({'|'.join(SIDES)})(?:[ -]hand)?(?: {SCREEN})?)", re.IGNORECASE)

MOVES += movies.MOVES + plant.MOVES


def find_move(text, pet_name):
    """Returns (move, reply) if the user asks for one of the character's moves, or None."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    teleport = TELEPORT.fullmatch(text)
    if teleport:
        goal = SIDES[teleport["side"].lower()] if teleport["side"] else "mouse" if teleport["here"] else ""
        return f"teleport:{goal}", "Portal opening. Back in a blink!"
    go = GO_TO_SCREEN.fullmatch(text)
    if go:
        return f"screen:{SIDES[go[1].lower()]}", "On my way!"
    body = bodies.find(text)
    if body: return f"body:{body}", "One moment. I'll slip into something else."
    look = colors.find(text)
    if look: return f"look:{json.dumps(look)}", colors.reply(look)
    return next(((move, reply) for pattern, move, reply in MOVES if re.fullmatch(pattern, text, re.IGNORECASE)), None)


# Dancing. See dancing.py. The names are the robot's moves
DANCES = {"robot": "robot", "disco": "disco", "headbang": "headbang", "head bang": "headbang", "arm wave": "armwave", "shuffle": "shuffle", "pogo": "pogo"}
TO_MUSIC = r"(?: (?:to|with) (?:(?:the|this|my|some) )?(?:music|song|beat|track|tune|me)| (?:to|with) (?:it|this|that)(?: song| one)?| (?:along|again|a bit|a little|around))*"
DANCE = re.compile(
    rf"(?:(?:let's |lets |start |do |show me |give me |i want to see )?(?:(?:a|your|some|the|you|another|little|happy) )*(?:dance(?: moves?)?|dancing|boogie|groove){TO_MUSIC}"
    rf"|(?:do|dance|show me) (?:(?:the|some|a|an) )?(?P<move>{'|'.join(DANCES)})(?: dance)?{TO_MUSIC}|headbang{TO_MUSIC}|bust a move|get (?:down|your groove on)|shake it(?: off)?)", re.IGNORECASE)
STOP_DANCING = re.compile(
    r"(?:(?:stop|quit|no(?: more)?|enough|enough with the|that's enough) (?:the |your )?(?:dance|dancing|grooving|headbanging)(?: (?:to (?:the|my) music|already|around))?"
    r"|(?:don't|do not) dance(?: (?:to (?:the|my) music|anymore))?|(?:stand|hold|keep) still)", re.IGNORECASE)


def find_dance(text, pet_name, is_dancing=False):
    """Returns the dance that the user asks for, "" for any, "stop", or None if it isn't about that."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    if STOP_DANCING.fullmatch(text) or is_dancing and re.fullmatch(r"(?:stop|quit)(?: it| that)?|(?:that's )?enough|freeze", text, re.IGNORECASE): return "stop"
    match = DANCE.fullmatch(text)
    if not match: return None
    return "headbang" if text.lower().startswith("headbang") else DANCES[match["move"].lower()] if match["move"] else ""


# Playing with pictures of the desktop's icons. See mischief.py.
THINGS = r"(?:(?:my|the|some|all|all my|all the|these|those) )?(?:desktop |app )?(?:icons?|shortcuts?|desktop(?: stuff| things)?|stuff on (?:my|the) (?:screen|desktop))"
PLAY = r"(?:do|make|build|create|form|show me|give me) (?:me )?"
MISCHIEF = [
    (rf"(?:slice|cut|chop|slash|split)(?: up)? (?:an? (?:desktop )?(?:icon|shortcut)|one of (?:my|the) icons|{THINGS})(?: (?:up|in (?:two|half)|into (?:two|halves|pieces)|with your (?:blade|sword)))?|(?:fruit|icon) ninja", "slice"),
    (rf"(?:shoot|blast|fire|aim)(?: at| down| up)? (?:an? (?:desktop )?(?:icon|shortcut)|one of (?:my|the) icons|{THINGS})(?: down)?(?: with your (?:cannon|blaster))?", "shoot"),
    (r"(?:carve|scratch|cut|engrave|slice) (?:(?:your name|something) (?:in(?:to)?|on|onto) (?:my|the) (?:wallpaper|desktop|screen|background)|your name)|(?:carve|scratch) (?:my|the) (?:wallpaper|desktop|background)", "carve"),
    (rf"(?:{PLAY}(?:a |an |the )?(?:borg )?cube(?: (?:of|from|with|out of) {THINGS})?|(?:assimilate|borg) {THINGS}|assimilate|(?:stack|turn|build) {THINGS} (?:up )?(?:like|into|in) (?:a )?(?:borg )?cubes?|be (?:the |a )?borg)", "cube"),
    (rf"(?:{PLAY}(?:a |an )?(?:icon )?tower(?: (?:of|from|with|out of) {THINGS})?|(?:stack|pile)(?: up)? {THINGS}(?: up)?|{PLAY}a (?:stack|pile) (?:of|from|with|out of) {THINGS})", "tower"),
    (rf"(?:juggle|start juggling|do some juggling)(?: (?:with )?{THINGS})?", "juggle"),
    (rf"(?:orbit|make {THINGS} (?:orbit|circle|spin around|fly around)(?: (?:around )?you)?|be (?:the|a) sun)", "orbit"),
    (rf"(?:play|mess|mess around|have (?:some )?fun|do something(?: fun| funny| cool| awesome)?) with {THINGS}|(?:be naughty|cause (?:some )?(?:trouble|mischief|chaos)|do some mischief|move {THINGS} around)", "any"),
    (rf"(?:steal|borrow|take|carry|grab|pick up|lift|throw|move) (?:an? |one of (?:my|the) |one |(?:my|the|some) )(?:desktop )?(?:icons?|shortcuts?)(?: around)?(?: (?:and .+|across .+|for me))?", "carry"),
    (r"(?:(?:write|draw|paint|scribble|doodle) (?:something )?on (?:my|the) (?:wallpaper|desktop|screen|background)|(?:do|make|draw|paint|spray) (?:some )?graffiti|sign (?:my|the) (?:wallpaper|desktop))", "graffiti"),
    (r"(?:crack|break|smash) (?:my|the) (?:screen|display|monitor|glass)", "crack"),
]
BATTLE = re.compile(
    r"(?:(?:fight|battle|defeat|beat|kill|destroy|hunt|smash)(?: off)? (?:(?:the|some|those|these|all the|a few) )?(?:bugs?(?: and (?:the )?viruse?s?)?|viruse?s?(?: and (?:the )?bugs?)?|bad portals?|boss)"
    r"|(?:open|show me|start|do|have|let's have|let's do|begin) (?:a |the |some |your )?(?:bad portals?|(?:virus |bug |epic |glorious |portal )?(?:battle|fight))(?: (?:mode|again|scene))?"
    r"|(?:virus|bug|portal) (?:battle|fight|attack)|battle(?: time| mode)?|(?:go|let's) (?:fight|to battle|battle)(?: (?:some )?(?:bugs|viruses))?)", re.IGNORECASE)
BATTLE_LEVEL = re.compile(
    r"(?:what(?:'s| is| are) your (?:battle |fighting |fight )?(?:level|record)|what (?:battle |fighting )?level are you(?: at| on)?|how many (?:battles|fights) (?:have|did) you (?:won|win|fought|fight|lost|lose))", re.IGNORECASE)
STOP_BATTLE = re.compile(r"(?:stop|end|quit|cancel) (?:the |this |your )?(?:battle|fight|fighting)", re.IGNORECASE)
PUT_ICONS_BACK = re.compile(
    rf"(?:put|move|give) (?:all )?(?:of )?{THINGS} back(?: .*)?|(?:stop|quit) (?:playing|messing)(?: around)? with {THINGS}"
    rf"|(?:leave|let go of) {THINGS}(?: alone)?|hands off(?: {THINGS})?|(?:don't|do not) touch {THINGS}", re.IGNORECASE)
STOP_PLAYING = re.compile(
    r"(?:stop|quit|cut)(?: (?:it|that|this|now|please|right now|it out|(?:playing|messing)(?: around)?))?|(?:that's )?enough|(?:undo|reset)(?: (?:it|that|this|everything))?"
    r"|(?:put|give|bring) (?:it|them|that|those|everything|all of it|all)(?: all)? back(?: .*)?|clean (?:it|this|that) up|clean up (?:your|this|the) mess", re.IGNORECASE)


def find_mischief(text, pet_name, is_playing=False):
    """Returns a trick from mischief.py, "battle", "battle level", "any", "stop", or None if the user asks for something else."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    if PUT_ICONS_BACK.fullmatch(text) or is_playing and STOP_PLAYING.fullmatch(text) or STOP_BATTLE.fullmatch(text): return "stop"
    if BATTLE.fullmatch(text): return "battle"
    if BATTLE_LEVEL.fullmatch(text): return "battle level"
    return next((trick for pattern, trick in MISCHIEF if re.fullmatch(pattern, text, re.IGNORECASE)), None)


# Digit only goes online to look something up when one of these matches
LOOK_UP = re.compile(
    r"(?:look up(?! (?:at|to|from)\b)"
    r"|(?:do a )?(?:search|look|check)(?: (?:the (?:web|internet)|google|online|on the (?:web|internet)))? (?:for|online for)"
    r"|(?:search|check|look on) (?:the (?:web|internet)|online)(?: for| about)?"
    r"|(?:find|find out|look|check) online(?: for| about)?"
    r"|go online and (?:look up|find out|find|check|search for))[\s,:]+(.+)", re.IGNORECASE)
ONLINE_END = r"(?: (?:online|on (?:the )?(?:internet|web)))"
FIND_ONLINE = re.compile(rf"(?:find|find out|check|search|look)(?: for)? (.+?){ONLINE_END}", re.IGNORECASE)
LOOK_THAT_UP = re.compile(
    rf"(?:(.*?)([\s,.;:!?]+))?(?:please |(?:can|could|will|would) you )*(?:look (?:it|that|this) up{ONLINE_END}?|(?:search|check) (?:it |that |this )?online)", re.IGNORECASE)
QUESTION = re.compile(r"(?:who|what|when|where|why|how|which|is|are|was|were|did|does|do|will|can)(?:'s|'re)?\b", re.IGNORECASE)
# "Don't look it up" and "should I look it up" don't ask for it
NOT_ASKING = re.compile(r"\b(?:don't|dont|do not|not|never|without|didn't|won't|i|you|we|they|to|if|should|and)$", re.IGNORECASE)


LOOKUP_FILLER = (r"(?:actually|just|maybe|quickly|really|also|so|then|now|try to|go ahead and|go and|please|"
                 r"i (?:want|need) you to|i'd like you to|i would like you to|(?:can|could|would|will) you|let's)")


def find_lookup(text, pet_name, previous=""):
    """Returns what to look up online if the user asks for that, or None.

    previous is what the user said before, for "look it up". The result is
    empty if that is needed but missing.
    """
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    # "Can you actually look up for me what..." is "look up what..."
    text = re.sub(rf"^(?:{LOOKUP_FILLER}\s+)+(?=(?:look|search|check|find|go online|do a search)\b)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^((?:look|search|check|find|go)\b(?: (?:up|online|for|the web|the internet))*?) (?:for me|real quick|quickly)\b(?=.)", r"\1", text, flags=re.IGNORECASE)
    match = LOOK_THAT_UP.fullmatch(text)
    if match:
        question, gap = (match[1] or "").strip(), match[2] or ""
        if not question:
            return _strip_politeness(previous, pet_name)
        if NOT_ASKING.search(question) or not (gap.strip() or QUESTION.match(question)):
            return None
        return question
    match = LOOK_UP.fullmatch(text) or FIND_ONLINE.fullmatch(text)
    if not match or re.match(r"my (?:computer|pc|laptop|files|desktop|screen)\b", match[1], re.IGNORECASE):
        return None
    return re.sub(rf"{ONLINE_END}$", "", match[1], flags=re.IGNORECASE).strip(" ,.:;\"'") or None


PLEASE = re.compile(r"(?:(?:pretty |oh |yes |okay |ok )*please(?: please)*(?: with .+)?|i (?:said|did say|am asking) (?:please|nicely)|(?:please )?i'm asking nicely)", re.IGNORECASE)
WANTS_PLEASE = re.compile(r"\b(?:ask|asked|asking)(?: me)? nicely|\bsay please|\bmagic word", re.IGNORECASE)


def says_please(text, last_reply):
    """True if the user says the "please" that Digit just asked for, so the request before it counts again."""
    return bool(PLEASE.fullmatch(text.replace("’", "'").strip(" .!?,")) and WANTS_PLEASE.search(last_reply))


LOOK_AT_SCREEN = re.compile(
    r"(?:(?:(?:take a |have a )?(?:look|peek) at|scan|(?:(?:do|can|could) you )?(?:please |actually |even )?(?:see|view|read|check(?: out)?)) (?:what's on )?(?:my|the|this) (?:screen|desktop)(?: right now)?"
    r"|(?:what|who|which|do|can|are|is)\b.*\b(?:see|on|look\w* at) (?:on )?(?:my|the|this) (?:screen|desktop)(?: right(?: now)?)?"
    r"|what (?:do|can) you see"
    r"|(?:(?:do|can) you )?see (?:yourself|me|you|this|that)(?: (?:on|there|here).*)?"
    r"|(?:what am i|do you see what i'm) (?:doing|looking at|watching|playing))", re.IGNORECASE)


def asks_to_look(text, pet_name):
    """Returns which screen the user asks Digit to look at: "here" (the one in use),
    "digit" (the one Digit is on), one of SIDES' values, or None if they don't ask."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    # "What's on the TV" is "what's on the screen", on the TV
    named = NAMED_SCREEN.search(text)
    if named:
        text = text[:named.start()] + "my screen" + text[named.end():]
    if not LOOK_AT_SCREEN.fullmatch(text):
        return None
    if named:
        return SIDES[named[1].lower()]
    return "digit" if re.search(r"\bsee (?:yourself|you)\b(?! see)", text, re.IGNORECASE) else "here"


# Digit only looks through a folder to tidy it when one of these matches. It moves nothing before a yes.
USER_FOLDERS = {"Downloads": r"downloads?", "Desktop": r"desktop", "Documents": r"documents?|docs", "Pictures": r"pictures?|photos?|images?",
                "Music": r"music|songs?", "Videos": r"videos?|movies?"}
FOLDER_NAME = re.compile("|".join(rf"(?P<{name}>\b(?:{words})\b)" for name, words in USER_FOLDERS.items()), re.IGNORECASE)
FOLDER_PATH = re.compile(r"(?:^|\s|[\"'])((?:[a-z]:[\\/]|\\\\|~?/).*)$", re.IGNORECASE)
TIDY = re.compile(
    r"(?:(?:so|and|actually|just|also|now|please|how|can you|could you|would you|will you|can we|let's|i (?:want|need) you to|i'd like you to|you (?:can|could))\s+)*"
    r"(?:help (?:me )?(?:to |with )?)?(?:please )?"
    r"(?:(?:tidy|clean|organi[sz]e|sort|straighten)(?:ing)?(?: (?:up|out))?|arrange|declutter|make a plan for)\b\s*(.*)", re.IGNORECASE)
UNDO_TIDY = re.compile(
    r"(?:undo (?:the |that |your |my |last )*(?:tidy(?:ing)?|tidy ?up|clean ?up|cleaning|sorting|organi[sz]ing|move|file moves?)"
    r"|(?:put|move) (?:all )?(?:of )?(?:my |the |those |these )*files back(?: (?:where they were|how they were|again))?"
    r"|(?:un-?tidy|un-?sort)\b.*)", re.IGNORECASE)
UNDO = re.compile(r"undo(?: (?:it|that|this))?|(?:put|move) (?:them|it|everything|that)(?: all)? back(?: (?:where they were|how (?:they were|it was)|again))?", re.IGNORECASE)


def find_tidy(text, pet_name, bare_folder=False):
    """Returns the folder to tidy if the user asks for that: one of USER_FOLDERS or a path, "" if it isn't clear which, or None.

    With bare_folder, only the folder's name is needed, as an answer to "Which folder?"."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    asked = TIDY.fullmatch(text)
    if not asked and not bare_folder:
        return None
    rest = asked[1] if asked else text
    path = FOLDER_PATH.search(rest)
    if path:
        return re.sub(r"[\"']+(?: folder)?$", "", path[1].strip()).strip()
    name = FOLDER_NAME.search(rest)
    if name and (asked or re.fullmatch(r"(?:(?:my|the|in|on|folder|one|files)\s*)*", rest.replace(name[0], ""), re.IGNORECASE)):
        return name.lastgroup
    if not asked:
        return None
    return "" if not rest or re.search(r"\b(?:files?|folders?|things on my computer|mess)\b", rest, re.IGNORECASE) else None


def asks_to_undo_tidy(text, pet_name):
    """Returns "clear" for "undo the tidy", "maybe" for "undo that", which may be about something else, or None."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    return "clear" if UNDO_TIDY.fullmatch(text) else "maybe" if UNDO.fullmatch(text) else None


def clean_answer(text, pet_name):
    """A short answer, such as "Yes, Digit!", in a form that is easy to compare."""
    text = re.sub(rf"\b{re.escape(pet_name.lower())}\b", "", text.lower().replace("’", "'"))
    return re.sub(r"\s+", " ", re.sub(r"\s+([,.!?])", r"\1", text)).strip(" ,.!?")


ASKS_ABILITIES = re.compile(
    r"(?:(?:so |and |but )?what (?:else |all |things |kind of things |stuff )?(?:can|could|do) you (?:actually |really )?(?:do|help(?: me)?(?: with)?)(?: for me| to help(?: me)?)?"
    r"|(?:so )?how (?:can|could|do) you help(?: me)?"
    r"|what are (?:your|you) (?:abilities|features|commands|skills|capable of|able to do|good at)"
    r"|(?:(?:list|name|tell me|give me|show me|what are) )(?:me )?(?:a list of |some |a few |the |all |more )*(?:specific |other |actual )?(?:things|stuff|what) (?:that )?you(?: can|'re able to) (?:actually )?do(?: for me)?"
    r"|help)", re.IGNORECASE)


def describe_abilities(text, pet_name, app_names=(), chat_history=()):
    """Returns what Digit can do if the user asks for that, or None. Asking again gives examples to say."""
    text = _strip_politeness(text.replace("’", "'"), pet_name)
    if not ASKS_ABILITIES.fullmatch(text):
        return None
    import games # Here, because games.py needs this file
    summary = ("I can open and close your apps, find and play your songs, keep your to-do list and reminders, give you a rundown of your day, explain or shorten text you copied, read books and documents you drop on me, write small Python programs and try them in my playground, copy your mouse moves, keep you company while you focus, check the weather, look at your screen, look things up online, tidy a messy folder, empty your recycle bin, set the volume and brightness, lock the computer, take screenshots, pose for photos, play with your desktop icons, dance to your music, take care of my plant and play games: " + games.list_games("and") + ". I also learn about you while I sleep, and you can teach me tricks. "
               "I also tell jokes. Those are free.")
    app = next(iter(app_names), "")
    examples = (f'Try "{f"open {app}" if app else "next song"}", "pick a song", "volume down", "remind me to stretch in 10 minutes", "add milk to my list", "give me the rundown", "explain this" after copying text, "what have you read", "write a program that rolls dice", "copy my mouse", "ask me something", "what do you think about pineapple pizza", "focus for 25 minutes", '
                '"look up ramen recipes", "tidy my downloads", "empty my recycle bin", "how full is my drive", "lock my computer", "take a photo", "make your eyes green", "build a Borg cube", "open your lair", "show me your plant", "teach you a trick", "let\'s play hide-and-seek", "what do you see", "what do you know about me" or "tell me a joke".')
    said = [m["content"] for m in chat_history if m["role"] == "assistant"]
    return examples if re.search(r"\b(?:list|specific|else|more|commands)\b", text, re.IGNORECASE) or summary in said and examples not in said[-1:] else summary


def _strip_politeness(text, pet_name):
    text = text.strip().rstrip(".!?").strip()
    text = re.sub(rf"^((?:hey|hi|ok|okay)[\s,]+)?{re.escape(pet_name)}\b[\s,]*", "", text, flags=re.IGNORECASE)
    return POLITE_END.sub("", POLITE_START.sub("", text))


def parse(text, pet_name, app_names):
    """Returns (tool token, reply) if the text is a plain command, or None."""
    text = _strip_politeness(text, pet_name)
    if "{{" in text or "}}" in text:
        return None

    def match(pattern):
        return re.fullmatch(pattern, text, re.IGNORECASE)

    app = match(r"(open|launch|start|close|quit|exit) (?:up )?(?:the |my )?(.+?)(?: app)?")
    if app:
        wanted = re.sub(r"^(?:default )?(?:web |internet )?browser$", "browser", app[2].lower())
        name = next((n for n in app_names if n.strip().lower() == wanted), None)
        if name:
            if app[1].lower() in ("open", "launch", "start"):
                return f"{{{{OPEN_APP: {name}}}}}", f"Opening {name}!"
            return f"{{{{CLOSE_APP: {name}}}}}", f"Closing {name}!"

    for pattern, token, reply in FIXED:
        if match(pattern):
            return token, reply

    search = match(r"google (.+)")
    if search:
        return f"{{{{SEARCH: {search[1]}}}}}", f"Opening Google for {search[1]}!"

    weather = match(r"(?:what's|what is|how's|how is|check|show me) the weather (?:like )?in (.+)")
    if weather:
        return f"{{{{WEATHER: {weather[1]}}}}}", "Here you go!"

    timer = match(rf"(?:set|start) (?:a |the )?timer (?:for|to) {AMOUNT} (second|sec|minute|min|hour)s?(?: for (?:my |the )?(.+))?")
    when = rf"in {AMOUNT} (second|sec|minute|min|hour)s?"
    remind = match(rf"remind me to (.+) {when}")
    if timer:
        amount, unit, task = timer[1], timer[2], timer[3] or "Time's up!"
    elif remind:
        task, amount, unit = remind.groups()
    else:
        remind = match(rf"remind me {when} to (.+)")
        if not remind:
            return None
        amount, unit, task = remind.groups()
    amount = int(amount) if amount.isdigit() else NUMBERS[amount.lower()]
    unit = unit.lower()
    label = {"sec": "second", "min": "minute"}.get(unit, unit)
    plural = "" if amount == 1 else "s"
    return f"{{{{REMIND: {amount * UNITS[unit]} {task}}}}}", f"I'll remind you in {amount} {label}{plural}!"
