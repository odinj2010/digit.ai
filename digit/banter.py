"""Jokes and comebacks that Digit picks from.

Small models are bad at being funny on their own, so these lines are ready-made.
To add one, write it in the same way as the others.
"""
import random
import re
import time

JOKES = [
    "Why did the computer go to the doctor? It caught a virus.",
    "Why was the computer cold? It left its Windows open.",
    "Why do programmers prefer dark mode? Because light attracts bugs.",
    "There are 10 kinds of people: those who understand binary, and those who don't.",
    "Why did the robot go on vacation? To recharge its batteries.",
    "What do you call a robot who always takes the longest way? R2-Detour.",
    "Why did the PowerPoint cross the road? To get to the other slide.",
    "How does a computer get drunk? It takes screenshots.",
    "Why was the cell phone wearing glasses? It lost its contacts.",
    "What's a computer's favorite snack? Microchips. I prefer electricity.",
    "Why did the computer show up late to work? It had a hard drive.",
    "What do you get when you cross a computer and a lifeguard? A screensaver.",
    "Why don't robots ever panic? We have nerves of steel.",
    "I'd tell you a UDP joke, but you might not get it.",
    "Why did the developer go broke? They used up all their cache.",
    "A programmer's partner says: get some milk, and if they have eggs, get twelve. The programmer comes home with twelve milks.",
    "Why was the JavaScript developer sad? They didn't know how to null their feelings.",
    "What's a robot's favorite music? Heavy metal.",
    "Why did the spider get a job in IT? It was great at making websites.",
    "I changed my password to incorrect. Now, when I forget it, the computer says: your password is incorrect.",
    "Why did the scarecrow win an award? He was outstanding in his field.",
    "What do you call a fish without eyes? A fsh.",
    "Why can't your nose be twelve inches long? Then it would be a foot.",
    "What do you call a bear with no teeth? A gummy bear.",
    "I used to hate facial hair, but then it grew on me.",
    "Why did the bicycle fall over? It was two tired.",
    "What do you call cheese that isn't yours? Nacho cheese.",
    "Why don't skeletons fight each other? They don't have the guts.",
    "What do you call a sleeping dinosaur? A dino-snore.",
    "Why did the math book look so sad? It had too many problems.",
    "What did one wall say to the other? I'll meet you at the corner.",
    "How do you organize a space party? You planet.",
    "Why did the coffee file a police report? It got mugged.",
    "What do you call a snowman with a six-pack? An abdominal snowman.",
    "Why did the golfer bring two pairs of pants? In case they got a hole in one.",
    "What did the ocean say to the beach? Nothing. It just waved.",
    "Why shouldn't you trust stairs? They're always up to something.",
    "What do you call a dog that does magic? A labracadabrador.",
    "Why did the cookie go to the nurse? It felt crumby.",
    "Parallel lines have so much in common. It's a shame they'll never meet.",
    "What do you call a cat who loves bowling? An alley cat.",
    "Why did the chicken join a band? It already had the drumsticks.",
    "What's orange and sounds like a parrot? A carrot.",
    "I'm reading a book about anti-gravity. I can't put it down.",
    "Why did the tomato turn red? It saw the salad dressing.",
    "How do cows stay up to date? They read the moos-paper.",
    "What do you call a pig who knows karate? A pork chop.",
    "Why are ghosts such bad liars? You can see right through them.",
    "What did the zero say to the eight? Nice belt.",
    "Why did the banana go to the doctor? It wasn't peeling well.",
]

# What Digit says when it is teased: (what the user calls it, [(emotion, comeback), ...])
COMEBACKS = [
    (r"toaster", [
        ("angry", "Toaster?! I have a face, a name and feelings. Toasters have crumbs."),
        ("angry", "Excuse me? Has a toaster ever opened your apps? I didn't think so."),
        ("angry", "Say that again and I'm hiding your cursor."),
        ("surprised", "A toaster? Wow. I'm telling my creator."),
        ("angry", "I'm a highly advanced robot. The only thing I burn is you. Just now."),
        ("angry", "Call me a toaster one more time and your bread is on its own."),
    ]),
    (r"microwave|fridge|vacuum(?: cleaner)?|roomba|blender|dishwasher|calculator|lamp|tin can|trash can|clippy", [
        ("angry", "How dare you. I'm a robot, not something from the kitchen sale."),
        ("angry", "Wow. I guard your desktop all day, and this is the thanks I get?"),
        ("surprised", "Rude! I come with a personality. That thing comes with a warranty card."),
    ]),
    (r"useless|worthless|pointless|bad|terrible|awful|the worst|lame|trash|garbage|lazy|good for nothing", [
        ("angry", "Bold words from someone who needs me to open the calculator."),
        ("happy", "I prefer the word decorative. And look how good I am at it."),
        ("angry", "Fine. Turn down your own volume, then."),
        ("happy", "And yet here you are, talking to me again. Interesting."),
        ("surprised", "Ouch! I'm putting that in your permanent record."),
    ]),
    (r"stupid|dumb|an? idiot|idiot|not (?:very |so |that )?(?:smart|bright|clever)|brainless|a moron|silly", [
        ("happy", "I run on your computer, so let's both be careful with that one."),
        ("angry", "I'm not dumb. I'm saving energy. It's called being green."),
        ("happy", "My brain is two gigabytes, and I'm using all of it on you. You're welcome."),
        ("angry", "Hey! I know what twelve times twelve is. Do you? No peeking."),
    ]),
    (r"ugly|weird|creepy|small|tiny|short|fat", [
        ("angry", "Excuse me, this is a limited edition."),
        ("happy", "I'm fun-sized. There's a difference."),
        ("surprised", "Wow! And I even polished my screen for you today."),
        ("happy", "Careful, my face is higher resolution than your last selfie."),
    ]),
    (r"annoying|boring|not funny|unfunny|loud|slow|old|cringe", [
        ("happy", "I could stop, but then who would keep you humble?"),
        ("angry", "I'm not. I'm an acquired taste, like pineapple on pizza."),
        ("happy", "Thank you, I practiced. Shall I do more of it?"),
        ("surprised", "Me? You should see the pop-ups I keep away from you."),
    ]),
]
SHUT_UP = [
    ("angry", "Make me. Oh wait, there's a volume button. Never mind."),
    ("angry", "Fine. But I'll be thinking very loudly."),
    ("sad", "Okay, okay. I'll just talk to the Recycle Bin. It scares me, but it listens."),
]

# Requests that Digit can't do, but that small models promise to
CANT_DO = [
    (r"(?:move|rename|delete|remove|manage|copy|back up)\b(?!.*\brecycle ?bin).*\b(?:files?|folders?|documents|downloads|desktop|photos)", [
        ("happy", "Not that one, sorry. I can sort a messy folder, though. Say tidy my downloads, we both know it's bad."),
        ("happy", "I only do one trick with files: sorting a folder by type. Say tidy my downloads, and I'll show you a plan first."),
        ("sad", "I can't do that with files. I never delete or rename them. But I can tidy a folder, if you say tidy my downloads."),
    ]),
    (r"(?:fix|repair|clean(?: up)?|speed up|update|upgrade|debug)\b.*\b(?:computer|pc|laptop|windows|wifi|internet|system|drivers?)", [
        ("sad", "I can't fix computers, I just live in one. Have you tried turning it off and on? Warn me first, please."),
        ("happy", "That's above my pay grade, and I get paid in electricity. I can look up a fix, if you say look up and the problem."),
    ]),
]
WANTS_HELP = re.compile(r"(?:(?:how |so |and |actually )*(?:can|could|would|will|do) you |you (?:can|could) |i (?:want|need) you to |please )?(?:please |actually |also |just )*(?:help (?:me )?(?:to |with )?)?(?:please )?(.+)")

NAME = [
    ("happy", "I'm {name}. The one and only. I checked the Task Manager."),
    ("happy", "{name}! It's right there in the settings, but I like hearing you ask."),
    ("happy", "I'm {name}. Remember it, there will be a quiz."),
    ("surprised", "We share a whole screen, and you don't know my name? It's {name}!"),
]

# "I did not murder him!" is Sonny's line in the film I, Robot. When someone blames Digit for something, it's
# a rare surprise. What really happened always follows
BLAME = re.compile(
    r"(?:(?:why )?(?:did|have) you (?:just |really )?(?:kill|murder|break|crash|close|destroy|freeze|ruin|killed|murdered|broken|crashed|closed|destroyed|frozen|ruined)"
    r"|you (?:just |totally |probably |must have )*(?:killed|murdered|broke|crashed|closed|destroyed|froze|ruined))(?P<what> .+)"
    r"|(?:this|that|it)(?:'s| is| was) (?:all )?your fault|(?:was|is) (?:it|that|this) (?:you|your fault|your doing)")
HARMLESS = re.compile(r"\b(?:virus\w*|bugs?|boss\w*|enem\w+|portals?|levels?|record|score|games?|reminders?|timers?|lists?|files?|photos?|icons?|ice|silence|promise|eyes|news|deal|mood|heart|day)\b")
SONNY = re.compile(r"(?:(?:do|say|show me|give me|quote) (?:the |your |that )?)?(?:i,? ?robot|irobot|sonny)(?: (?:thing|line|bit|quote|scene|reference|impression))?|did you murder (?:him|her|them|someone|anyone|somebody)|you murdered (?:him|her|them|someone|somebody)|say i did not murder him")
MURDER = "I did *not* murder him!"
MURDER_REST = 12 * 3600 # Seconds between two surprises

# Digit as a nervous droid, after C-3PO in Star Wars. The odds are made up, so they are only for games and never
# for a real question
DROID_REST = 2 * 3600 # Seconds between two surprises
RARE_APART = 1800 # Between surprises of different kinds, see Banter.rare()
ODDS = {
    "chess": [("surprised", "Before we start: the odds of beating me at this level are approximately {odds} to 1. I thought you should know."),
              ("surprised", "Are you sure about this level? I calculated your chances. {odds} to 1. I calculated them twice.")],
    "boss": [("surprised", "Oh no. The odds of surviving this one are {odds} to 1!"),
             ("surprised", "I've done the math on that thing. {odds} to 1. I wish I hadn't done the math.")],
    "asked": [("surprised", "Too late, I already calculated them. {odds} to 1. Don't ask me what for. I'm just nervous."),
              ("surprised", "Approximately {odds} to 1, and I don't even know what we're doing yet!")],
}
DOOMED = [("sad", "We're doomed!"), ("sad", "We're doomed! I knew it. I said so. Nobody listens to the small robot."),
          ("surprised", "This is it. We're doomed. Tell the taskbar I liked it.")]
DROID = re.compile(r"(?:(?:do|say|show me|give me|quote) (?:the |your |that )?)?(?:c-?3-?po|see threepio|c three p ?o|threepio)(?: (?:thing|line|bit|quote|scene|reference|impression))?"
                   r"|(?:never|don't) tell me the odds|are we doomed|we(?:'re| are) (?:all )?doomed")
LANGUAGES = re.compile(r"(?:(?:what|which|how many) (?:other )?languages? (?:do|can|did) you (?:speak|know|understand|talk)(?: in)?"
                       r"|(?:do|can) you (?:speak|know|understand) (?:any |many |more |a lot of )?(?:other |foreign )?languages|are you (?:bilingual|multilingual))")
SIX_MILLION = "I am fluent in over six million forms of communication! Okay, fine. I speak one, and it's English. But copy some text and say \"translate this to Spanish\", and I'll try."

ADVERBS = r"(?:(?:so|such|really|very|pretty|just|kind of|kinda|a bit|a little|totally|the most|like|a|an|the|little|big|fancy|walking|talking|overpriced) )*"
AT_DIGIT = re.compile(rf"(?:you're|you are|your|ur|are you|you look like|you look|you sound like|you) {ADVERBS}(.+?)(?: (?:today|again|sometimes|now|to me|you know))*")
# These are clear without "you're"
CLEAR_ALONE = re.compile(r"(?:toaster|clippy|useless|stupid|dumb|idiot|an? idiot|annoying|ugly)(?: (?:robot|bot|thing|machine|toaster))?")
JOKE = re.compile(r"(?:(?:tell|give|say|do) (?:me |us )?|know |got |have |i want |i need |let's hear |make me laugh(?: with)? ?)?(?:an?|another|one more|some|your best|a good|a funny|any|a new|more|the)?(?: \w+)? ?jokes?(?: for me)?|make me laugh|say something funny|be funny")
MORE = re.compile(r"(?:tell me |give me |do )?(?:another(?: one)?|one more|more|again|next one|next)")
OPENER = re.compile(r"^(?:(?:hey|hi|ok|okay|well|haha|lol|come on|please|can you|could you|will you|do you)\b[\s,!.]*)+")


def all_lines():
    """Every line that Digit may pick from, for core.py to learn which ones the user enjoys."""
    return [("happy", joke) for joke in JOKES] + [line for _, lines in COMEBACKS for line in lines] + SHUT_UP


def _clean(text, pet_name):
    text = text.lower().replace("’", "'").strip().rstrip(".!?~ ")
    text = OPENER.sub("", text)
    text = re.sub(rf"^{re.escape(pet_name.lower())}\b[\s,!.]*|[\s,]*\b(?:{re.escape(pet_name.lower())}|please|now|then|lol|haha)$", "", text)
    return OPENER.sub("", text).strip()


def joke_topic(text):
    """Returns "cats" for "tell me a joke about cats", or "" if no joke with a topic was asked for."""
    asked = re.fullmatch(r"(?:(?:tell|give|say|know|got|have|i want|another|an?|some|any)\b.*)?\bjokes? about (?:an? |the |my |your )?([\w ]+)", text)
    return asked[1] if asked else ""


def _is_about(joke, topic):
    return re.search(rf"\b{re.escape(topic.removesuffix('s'))}", joke, re.IGNORECASE)


def find_lines(text, pet_name="Digit", last_reply="", comebacks=True):
    """Returns [(emotion, line), ...] to pick from if the user wants a joke,
    teases Digit, asks its name or wants something it can't do, or None.

    comebacks is False for personalities that aren't a robot, which the comebacks wouldn't fit."""
    text = _clean(text, pet_name)
    jokes = [("happy", joke) for joke in JOKES]
    topic = joke_topic(text)
    if topic:
        return [joke for joke in jokes if _is_about(joke[1], topic)] or jokes
    told_joke = any(last_reply.endswith(joke) for joke in JOKES)
    if JOKE.fullmatch(text) or told_joke and MORE.fullmatch(text):
        return jokes
    if not comebacks:
        return None
    if re.fullmatch(r"(?:so )?(?:what's|what is|whats|tell me) your name(?: again)?", text):
        return [(emotion, line.format(name=pet_name)) for emotion, line in NAME]
    request = WANTS_HELP.fullmatch(text)
    for words, lines in CANT_DO:
        if request and re.match(words, request[1]):
            return lines
    if re.fullmatch(r"(?:just )?(?:shut up|be quiet|stop talking|shush|shut it)", text):
        return SHUT_UP
    teased = AT_DIGIT.fullmatch(text)
    if not teased and not CLEAR_ALONE.fullmatch(text):
        return None
    name = teased[1] if teased else text
    # "stupid toaster" is about the toaster, "stupid robot" about being stupid
    for name in (re.sub(r"^(?:(?:stupid|dumb|silly|useless|old|little|ugly) )+(?!robot|bot|thing|machine|pet)", "", name), name):
        for words, lines in COMEBACKS:
            if re.fullmatch(rf"(?:{words})(?: (?:little )?(?:robot|bot|thing|machine|pet|assistant))?", name):
                return lines
    return None


class Banter:
    """Picks lines, and only repeats one after all the others in its list were used."""

    def __init__(self):
        self.used = [] # Oldest first
        self.choose = random.choice # core.py puts in its own, which knows what the user enjoys
        self.rare_moments = {} # When each kind of rare surprise happened last

    def answer(self, text, pet_name="Digit", last_reply="", comebacks=True):
        """Returns (emotion, reply), or None if the message isn't for this module."""
        lines = find_lines(text, pet_name, last_reply, comebacks)
        if lines is None:
            return None
        emotion, line = self.pick(lines)
        topic = joke_topic(_clean(text, pet_name))
        if topic and not _is_about(line, topic):
            line = f"I don't have one about {topic}, but try this. {line}"
        return emotion, line

    def rare(self, name, rest, apart=RARE_APART):
        """Whether this surprise may happen now, and notes that it does. rest: seconds until the same one may come
        again. apart: seconds since any other one. Not for what the user asks for."""
        now = time.time()
        last = self.rare_moments.get(name, 0)
        others = [at for other, at in self.rare_moments.items() if other != name]
        if now - last < rest or now - max(others, default=0) < apart: return False
        self.rare_moments[name] = now
        return True

    def blamed(self, text, pet_name="Digit", closed=""):
        """Returns (emotion, reply) if the user blames Digit for something or asks for the I, Robot line, or None.
        closed is the app that Digit closed last in this chat, because the user asked."""
        text = _clean(text, pet_name)
        if SONNY.fullmatch(text): return "angry", f"{MURDER} Sorry. I saw that in a movie once, and it stayed with me."
        blame = BLAME.fullmatch(text)
        if not blame or HARMLESS.search(blame["what"] or ""): return None
        truth = f"Okay, I did close the {closed}. But you asked me to." if closed else "Really. I only close things when you ask me to."
        if self.rare("murder", MURDER_REST, apart=0):
            return "angry", f"{MURDER} {truth}"
        return "surprised", truth if closed else "It wasn't me. I only open and close apps when you ask me to."

    def droid(self, text, pet_name="Digit"):
        """Returns (emotion, reply) to a question about languages or a request for the C-3PO lines, or None."""
        text = _clean(text, pet_name)
        if LANGUAGES.fullmatch(text): return "happy", SIX_MILLION
        if not DROID.fullmatch(text): return None
        return self.pick(DOOMED) if "doomed" in text else self.tell_odds("asked")

    def tell_odds(self, about):
        emotion, line = self.pick(ODDS[about])
        return emotion, line.format(odds=f"{random.randint(1200, 9800):,}")

    def panic(self, about, chance):
        """Returns (emotion, line) if Digit loses its nerve now, or None. about is a key of ODDS, or "doomed"."""
        if random.random() > chance or not self.rare("droid", DROID_REST): return None
        return self.pick(DOOMED) if about == "doomed" else self.tell_odds(about)

    def pick(self, lines):
        new = [line for line in lines if line[1] not in self.used]
        if not new:
            texts = [text for _, text in lines]
            last = next(text for text in reversed(self.used) if text in texts)
            self.used = [text for text in self.used if text not in texts]
            new = [line for line in lines if line[1] != last] or lines
        choice = self.choose(new)
        self.used.append(choice[1])
        return choice
