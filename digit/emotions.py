"""Works out what Digit feels in a reply, and what it should say out loud.

Nothing here knows how Digit is drawn. Whatever shows the character, sprites
today, decides what each emotion looks like.
"""
import html
import re
import unicodedata

# The same names as the preset emotions of VRM characters
EMOTIONS = ("neutral", "happy", "sad", "angry", "surprised", "relaxed")

# Starts of words that show an emotion, as in *giggles* or *rolls eyes*
CLUES = {
    "sad": ("sad", "cry", "cries", "sob", "sniff", "frown", "pout", "whimper", "tear", "sigh"),
    "angry": ("angr", "angry", "growl", "grumble", "huff", "glare", "scowl", "roll", "stomp", "hiss"),
    "surprised": ("surprise", "gasp", "blink", "shock", "gulp", "jump", "stare", "wow"),
    "relaxed": ("relax", "yawn", "stretch", "calm", "sleep", "snooze", "nap", "lean", "hums", "humm", "purr", "shrug"),
    "happy": ("happ", "excite", "giggl", "laugh", "smil", "grin", "chuckl", "wink", "cheer", "danc", "clap", "bounc",
              "beam", "hugs", "hugg", "wave", "waving", "twirl", "spin", "blush", "wag", "nod", "smirk", "snicker", "tease", "love"),
}
# Other things people act out
GESTURES = ("tilt", "look", "walk", "run", "poke", "pat", "point", "whisper", "think", "peek", "sit", "hop", "flop", "clear")
EMOJI = {
    "sad": "😢😭😞😔🥺💔☹🙁😿",
    "angry": "😠😡🤬😤🙄",
    "surprised": "😮😲😱😳🤯😵",
    "relaxed": "😌😴🥱💤",
    "happy": "😀😃😄😁😆😅😂🤣😊🙂😉😍🥰😘😎🤩🥳😜😏🎉❤💖✨🤗",
}

SPAN = re.compile(r"(?<![*\w])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![*\w])")
TAG = re.compile(rf"\[({'|'.join(EMOTIONS)})\]\s*", re.IGNORECASE)


def _starts_with(words, stems):
    return any(word.startswith(stem) for word in words for stem in stems)


def _is_action(match):
    """True for *giggles*, False for emphasis such as "I'm *so* happy"."""
    words = re.findall(r"[a-z']+", match[1].lower())
    if not words or len(words) > 8 or re.search(r"[.!?]", match[1]):
        return False # Whole sentences are speech
    before = match.string[:match.start()].rstrip()
    after = match.string[match.end():].lstrip()
    alone = not before or before[-1] in ".!?…~,:*)" or unicodedata.category(before[-1]) == "So"
    known = _starts_with(words[:1], GESTURES + sum(CLUES.values(), ()))
    acted = re.fullmatch(r"[a-z]+(?:[^s']s|ing)", words[0]) and words[0] not in ("always", "this", "is", "was", "has", "does", "its", "yes")
    if alone:
        return bool(known or acted) and "'" not in words[0]
    if not after:
        return bool(known)
    # In the middle of a sentence it's usually emphasis, unless it's like *waves at you*
    return bool(known and acted) and words[0].endswith("s") and (len(words) > 1 or not _starts_with(words, GESTURES))


def find_emotion(text):
    """The emotion shown by a [tag], *action* or emoji in the text, or None."""
    tag = TAG.search(text)
    if tag:
        return tag[1].lower()
    for match in SPAN.finditer(text):
        if _is_action(match):
            words = re.findall(r"[a-z']+", match[1].lower())
            for word in words:
                for emotion, stems in CLUES.items():
                    if _starts_with([word], stems):
                        return emotion
    for char in text:
        for emotion, emoji in EMOJI.items():
            if char in emoji and char != "\ufe0f":
                return emotion
    return None


def remove_tags(text):
    return TAG.sub("", text).strip()


def speakable(text):
    """The words to say out loud: no [tags], *actions*, formatting or emoji."""
    text = TAG.sub("", text)
    text = SPAN.sub(lambda m: "" if _is_action(m) else m[1], text)
    text = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", text)      # Links
    text = re.sub(r"^\s*(?:[-*•]|#+)\s+", "", text, flags=re.M)  # Bullets and headings
    text = re.sub(r"\*\*|__|~~|`|(?<!\d)\*(?=\S)|(?<=\S)\*(?!\d)", "", text)
    text = "".join(c for c in text if c == "°" or unicodedata.category(c) not in ("So", "Sk", "Cf") and c != "\ufe0f")
    text = re.sub(r"[ \t]+([,.!?])", r"\1", re.sub(r"[ \t]{2,}", " ", text))
    text = text.strip()
    return text if any(c.isalnum() for c in text) else ""


def as_html(text):
    """The text for the chat bubble, with *actions* and emphasis in italics."""
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(\S(?:[^*\n]*\S)?)\*\*", r"<b>\1</b>", text)
    return SPAN.sub(r"<i>\1</i>", text).replace("\n", "<br>")


# What makes Digit sad: being hurt, or bad news about the user. Teasing is banter, so it isn't here.
SOMEONE = r"(?:my|our) (?:\w+ ){0,2}?(?:mom|mum|mother|dad|father|parents?|brother|sister|son|daughter|baby|wife|husband|partner|" \
          r"(?:girl|boy)?friend|grand\w+|grandma|grandpa|nana|uncle|aunt|cousin|dog|puppy|cat|kitten|pet|horse|bird|hamster|rabbit)"
HURTFUL = re.compile(
    r"\b(?:i (?:really |just |so |fucking )*(?:hate|despise|can'?t stand) (?:you|{name})|i (?:really )?(?:don'?t|do not) (?:like|love|want|need) (?:you|{name})(?: any ?more)?(?=[.!]*$|,)"
    r"|no ?body (?:likes|loves|wants|needs) (?:you|{name})|i(?:'m| am) (?:going to|gonna) (?:delete|uninstall|replace|get rid of) (?:you|{name})"
    r"|i(?:'m| am) (?:so |very |really )?(?:disappointed in|ashamed of|sick of|tired of) (?:you|{name})|i wish you (?:were gone|didn'?t exist))")
SAD_NEWS = re.compile(
    rf"\b{SOMEONE} (?:just |has |have |had |recently |sadly )*(?:died|passed(?: away)?|is dead|is dying|left me|broke up with me)\b"
    rf"|\b(?:i(?:'ve| have)? (?:just )?lost|we (?:just )?lost) {SOMEONE}\b"
    r"|\bi (?:just )?(?:lost my job|got fired|got dumped)\b"
    r"|\bi(?:'m| am| feel| am feeling|'m feeling) (?:so |very |really |a bit |a little |pretty |kinda |just )*(?:sad|lonely|heartbroken|depressed|miserable)\b")
COMFORTING = re.compile(
    r"\b(?:i(?:'m| am) (?:so |very |really )*sorry|sorry,? (?:{name}|buddy|little \w+)|i (?:really |do )*(?:love|like) you|i didn'?t mean (?:it|that)|(?:just|only) (?:kidding|joking)"
    r"|don'?t be (?:sad|upset)|cheer up|(?:you(?:'re| are) )(?:the best|a good (?:robot|boy|girl|friend)|my (?:best )?friend))\b|^(?:i )?(?:apologi[sz]e|sorry|it'?s (?:okay|ok|all right|alright))[.! ]*$")


def find_impact(text, name="Digit"):
    """Whether the user's words make Digit "sad" or leave it "comforted". Usually None."""
    text = " ".join(text.lower().replace("\u2019", "'").split())
    def says(pattern):
        return re.search(pattern.pattern.replace("{name}", re.escape(name.lower())), text)
    if says(HURTFUL) or says(SAD_NEWS):
        return "sad"
    return "comforted" if says(COMFORTING) else None


SORRY = re.compile(r"\b(?:sorry|condolences|heartbr\w+|miss (?:him|her|them)|hurts?|tough|awful|terrible|hugs?|sad(?:ly)?|cry\w*)\b", re.IGNORECASE)


def is_really_sad(reply, said, name="Digit"):
    """Whether "sad" from the model fits. Some models call plain facts sad. said: the user's last messages."""
    return bool(SORRY.search(reply)) or any(find_impact(text, name) == "sad" for text in said)
