"""The games Digit plays in the chat, and what the user can say to start one.

No model is involved: small ones forget the rules, cheat and mix up the score.
Hide-and-seek happens on the screens, so only its words are here. hide_and_seek.py plays it.
"""
import random
import re
import time
from dataclasses import dataclass

import commands
import paths

try: import chess_match
except ImportError: chess_match = None # The chess package is missing

# What Digit can really play, in the order it lists them. Everything that Digit says about its games comes from here.
TITLES = {**({"chess": "chess"} if chess_match else {}), "hide": "hide-and-seek", "hangman": "hangman", "riddles": "riddles",
          "tictactoe": "tic-tac-toe", "rps": "rock paper scissors", "number": "guess the number", "quest": "Desktop Quest"}


def list_games(last="or"):
    *first, end = TITLES.values()
    return f"{', '.join(first)} {last} {end}"


KNOWN = list_games()
MENU = f"I know {KNOWN}. Which one?"
FORGET_SECONDS = 900 # A game nobody plays anymore ends by itself

# What each game is called
NAMES = {
    "chess": r"chess",
    "quest": r"(?:the |a |an )?(?:desktop ?quest|(?:(?:desktop|tabletop|table top|role[ -]?playing|roleplaying|fantasy) )*(?:rpg|role[ -]?playing game|roleplaying game)|dungeons?(?: (?:&|and|n) dragons?| crawler| crawl)?|d ?(?:&|and|n) ?d)(?: game)?",
    "hangman": r"hang[ -]?m[ae]n(?: game)?",
    "word": r"(?:guess|guessing) my word",
    "hide": r"hide[ -]and[ -](?:go[ -])?seek|hide[ -]n[ -]seek|hide ?(?:&|n|'n'?) ?seek|hiding",
    "riddles": r"riddles?|(?:a )?riddle game",
    "tictactoe": r"tic[ -]?tac[ -]?toe|noughts and crosses|x'?s and o'?s",
    "rps": r"rock,? ?paper,? ?(?:and |or )?scissors?|roshambo",
    "mind": r"(?:guess|read) my (?:number|mind)",
    "number": r"(?:the )?(?:number guessing(?: game)?|guess(?:ing)? (?:the|a|your) number|guessing game|higher or lower|guess(?:ing)? numbers?|numbers?(?: game)?)",
}
# Other games people ask for. Digit says that it can't play them, because the chat model would say it can
OTHERS = (r"checkers|draughts|monopoly|uno|poker|blackjack|solitaire|go fish|cards|battleships?|connect (?:four|4)|(?:20|twenty) questions|i spy|simon says|"
          r"wordle|scrabble|sudoku|snake|pong|tetris|tag|truth or dare|charades|trivia|would you rather|dominoes|backgammon|minesweeper|pictionary|mad libs|never have i ever")
START = r"(?:(?:so|well|yes|yeah|yep|sure|okay|ok|alright|and|now|then|actually|maybe)[\s,]+)*"
LETS_PLAY = (rf"(?:let's|lets|let us|can we|could we|shall we|we (?:can|could|should)|wanna|want to|do you want to|do you wanna|would you like to|"
             rf"i want to|i wanna|i'd like to|i would like to|how about we|why don't we|will you|can you|you want to)\s+")
WITH_ME = r"(?:\s+(?:with (?:me|you)|together|again|instead|a bit|for a bit|first))*"
GAME = re.compile(rf"{START}(?:{LETS_PLAY})?(?:(?:play|start|try|do|have|(?:change|switch)(?: it)?(?: over)? to)\s+)?(?:(?:a|an|another|some|the|one more|a round of|a game of|another round of|another game of)\s+)*(?P<name>.+?){WITH_ME}", re.IGNORECASE)
ANY_GAME = re.compile(
    rf"{START}(?:(?:{LETS_PLAY})?(?:play|start|have)(?: (?:a|an|another|some|any)(?: fun)?)? games?{WITH_ME}|{LETS_PLAY}play(?: something)?{WITH_ME}"
    rf"|(?:a|another|some)? ?games?|(?:i'm|i am|im) (?:so |really |very )?bored(?:[\s,.]+(?:let's play|play)(?: a game| something)?(?: with me)?)?"
    rf"|(?:what|which) games?(?: (?:do|can|could) (?:you|we) (?:know|play|do)(?: together)?| are there| do you have)?"
    rf"|(?:do|can|could|would) you (?:know|have|like|play)(?: any| some| to play)? games?(?: with me)?"
    rf"|play with me)", re.IGNORECASE)
CHANGE = re.compile(rf"{START}(?:{LETS_PLAY}|i(?:'d like| want) to )?(?:(?:change|switch|swap)(?: up)? (?:(?:the|to(?: a| an| another)?|a|this|our)(?: (?:new|different|other|another))? )?games?|(?:(?:play|try|do)(?: (?:a|another))? )?(?:(?:something|a|another|some) )?(?:else|(?:different|other|new) (?:one|games?)|different)(?: games?)?|pick another(?: one| game))(?: now| then| please| instead)*", re.IGNORECASE)
PLAY_THAT = re.compile(rf"{START}{LETS_PLAY}play(?: (?:it|that|that one|this|that game|this game|one))?(?: (?:then|now|please|with (?:me|you)|together|again))*", re.IGNORECASE)
KNOWS = re.compile(rf"{START}(?:(?:do|can|could) (?:you|u|ya) (?:even )?(?:kn+o+w?|play|like)|(?:have|did) you (?:ever )?(?:played?|heard of|got)|you kn+o+w?|(?:what|how) about)(?: (?:how to play|the game|a game called|of))?(?: (?:a|the))? (?P<name>.+?){WITH_ME}", re.IGNORECASE)
SWAP = re.compile(rf"{START}(?:(?:swap|switch|change|trade)(?: (?:sides|roles|places|turns))|swap|switch|(?:other|the other) way (?:around|round)|(?:now )?(?:you guess(?: (?:it|now|this time|mine))?|(?:it's )?my turn(?: to (?:pick|choose|think|make one up))?(?: .*)?|your turn to (?:guess|pick|choose|think)(?: .*)?|(?:can )?(?:i|let me|i'll|you)(?: want to)? (?:pick|choose|think of|have) (?:a|the|one)(?: (?:secret )?(?:word|number))?))", re.IGNORECASE)
SIDES = {"hangman": "word", "word": "hangman", "number": "mind", "mind": "number", "hide": "seek", "seek": "hide"}
UNKNOWN_GAME = re.compile(rf"{START}{LETS_PLAY}play (?:a game of |some )?(?!with\b)(?!.*\b(?:music|songs?|video|movie|album|playlist|track)\b)([\w' -]{{2,30}}?){WITH_ME}", re.IGNORECASE)

HIDE = re.compile(rf"{START}(?:(?:now )?(?:go|you|you go|can you|let's see you)\s+)?(?:and )?hide(?: (?:from me|yourself|again|somewhere))*(?:[\s,]+(?:and )?(?:i'll|i will|i) (?:seek|find you|look for you|count))?|{START}(?:i'll|i|let me) (?:seek|count)|{START}your turn to hide", re.IGNORECASE)
SEEK = re.compile(rf"{START}(?:(?:now |it's )?my turn to hide|(?:now )?(?:i'll|i will|i|let me|i want to|i wanna) hide(?:[\s,]+(?:and )?you (?:seek|count|find me|look for me|have to find me))?|(?:now )?you (?:seek|count|be the seeker|find me|look for me|come find me)|find my (?:mouse|cursor|pointer)|(?:come )?find me)", re.IGNORECASE)

YES = re.compile(r"(?:(?:oh |well )?(?:yes|yeah|yep|yup|ya|sure|ok|okay|alright|all right|fine|absolutely|definitely|of course|why not|sounds (?:good|fun|great)|i'd (?:love|like) (?:to|that)|let's (?:go|do it|play|do that)|do it|go|go ahead|bring it on|you're on|i'm in|deal|again|one more|another one|another|play again|rematch|sure thing|please|let's play)(?:[\s,!.]+|$))+", re.IGNORECASE)
NO = re.compile(r"(?:(?:no|nope|nah|not now|not really|no thanks|no thank you|maybe later|later|i'm good|not today)(?:[\s,!.]+|$))+", re.IGNORECASE)
STOP = re.compile(r"(?:(?:let's |i want to |i wanna |can we |we can |please )?(?:stop|quit|end|leave)(?: (?:playing|it|the game|this game|this|now))?|(?:i'm |i am )?(?:done|finished)(?: playing)?|no more(?: games?| riddles?)?|enough|game over|that's enough|i don't want to play(?: anymore)?|cancel)", re.IGNORECASE)
GIVE_UP = re.compile(r"(?:okay |ok |fine |alright )*(?:i give up|i don't know|i dont know|idk|no idea|i have no idea|dunno|you win|tell me|(?:just )?tell me the answer|what is it|what's the answer|what is the answer|show yourself|come out(?: (?:now|wherever you are|come out))*|where are you|skip|pass|i surrender|i can't find you|i cannot find you)", re.IGNORECASE)
HINT = re.compile(r"(?:(?:can i (?:have|get)|give me|i need|i want|got|tell me|may i have|how about)?\s*(?:a|another|one more|some|any)?\s*(?:hints?|clues?)|help(?: me)?|am i (?:close|warm|hot|cold|near|getting closer)|(?:warm|warmer|hot|cold)(?: or (?:warm|cold|hot|colder))?)", re.IGNORECASE)
SCORE = re.compile(r"(?:(?:what's|what is|tell me|show me) )?(?:the |our )?score|who(?:'s| is) winning", re.IGNORECASE)
RULES = re.compile(r"(?:how (?:do (?:i|we|you) play|does (?:it|this|that) work)(?: (?:it|this|that))?|what are the rules|(?:explain )?the rules|rules)", re.IGNORECASE)

# (riddle, hint, answers that count). The first answer is the one Digit tells.
RIDDLES = [
    ("What has keys, but can't open a single door?", "You may be touching one right now.", "a keyboard|a piano"),
    ("What gets wetter the more it dries?", "It hangs in the bathroom.", "a towel"),
    ("What has hands, but can't clap?", "It has a face, too.", "a clock|a watch"),
    ("What has a neck, but no head?", "It holds your drink.", "a bottle"),
    ("What goes up, but never comes down?", "You get more of it every birthday.", "your age|age|years"),
    ("The more you take, the more you leave behind. What are they?", "I took about forty today, along your taskbar.", "footsteps|steps|footprints"),
    ("What has cities, but no houses, and rivers, but no water?", "It helps when you're lost.", "a map|an atlas|a globe"),
    ("What can you catch, but never throw?", "Bless you!", "a cold|a flu"),
    ("What has one eye, but can't see?", "It pulls a thread.", "a needle|a storm|a hurricane"),
    ("What is full of holes, but still holds water?", "It lives next to the dishes.", "a sponge"),
    ("What do you break before you can use it?", "It's best before breakfast.", "an egg"),
    ("What belongs to you, but other people use it more than you do?", "You told it to your first teacher.", "your name|name"),
    ("I speak without a mouth and hear without ears. What am I?", "Shout in the mountains and I answer.", "an echo"),
    ("What travels around the world, but stays in one corner?", "It rides on an envelope.", "a stamp|a postage stamp"),
    ("What has teeth, but can't bite?", "Your hair knows it.", "a comb|a saw|a zipper"),
    ("What can fill a whole room, but takes up no space?", "It arrives when you flip a switch.", "light|darkness"),
    ("What has many pages and a spine, but no bones?", "Libraries are full of them.", "a book"),
    ("What gets bigger the more you take away from it?", "Dig.", "a hole"),
    ("What breaks as soon as you say its name?", "Shh.", "silence|quiet"),
    ("What has legs, but doesn't walk?", "You eat on one kind of it.", "a table|a chair|a desk|a bed"),
    ("I follow you all day long, but vanish when it gets dark. What am I?", "I copy everything you do on the ground.", "your shadow|shadow"),
    ("What has a tail and a head, but no body?", "Flip it.", "a coin"),
    ("What starts with T, ends with T, and has T in it?", "Put the kettle on.", "a teapot"),
    ("What kind of room has no doors or windows?", "It grows in the forest.", "a mushroom"),
    ("What comes once in a minute, twice in a moment, but never in a thousand years?", "Look at the letters.", "the letter m|m"),
    ("What has thirteen hearts, but no brain?", "It comes in a deck.", "a deck of cards|cards|a suit"),
    ("I have a tail and people click me all day, but I'm no animal. What am I?", "It used to have a ball inside.", "a mouse|a computer mouse"),
    ("What is always coming, but never arrives?", "It's one day away.", "tomorrow|the future"),
    ("What runs all day, but never gets tired, and has a bed, but never sleeps?", "Fish like it.", "a river|a stream"),
    ("What building has the most stories?", "Shh, people are reading.", "a library"),
]

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = {word: 10 * i for i, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
GUESS_START = re.compile(r"^(?:(?:is it|it's|its|it is|i think(?: it's| it is)?|i guess|i say|my guess is|how about|what about|maybe|um+|uh+|hmm+|then|okay|ok|try|could it be|is the answer|the answer is|i'd say|let me try)\b[\s,.]*)+", re.IGNORECASE)

BEATS = {"rock": "scissors", "paper": "rock", "scissors": "paper"}
WINS = {"rock": "Rock crushes scissors", "paper": "Paper wraps rock", "scissors": "Scissors cut paper"}
THROW = re.compile(r"(?:(?:i (?:choose|pick|take|say|go with|play)|my|and|okay|ok|then|um+|uh+)[\s,]*)*(rock|stone|paper|scissors?|scissor)", re.IGNORECASE)

CELLS = {name: i for i, names in enumerate((
    "top left|upper left|left top|1|one", "top|top middle|top center|upper middle|middle top|2|two", "top right|upper right|right top|3|three",
    "left|middle left|center left|left middle|4|four", "middle|center|centre|the middle one|middle middle|5|five", "right|middle right|center right|right middle|6|six",
    "bottom left|lower left|left bottom|7|seven", "bottom|bottom middle|bottom center|lower middle|middle bottom|8|eight", "bottom right|lower right|right bottom|9|nine"))
    for name in names.split("|")}
LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
CELL_NAMES = ["the top left", "the top middle", "the top right", "the left", "the center", "the right", "the bottom left", "the bottom middle", "the bottom right"]

# Words for hangman, with what Digit says about them
SECRETS = {
    "an animal": "penguin elephant giraffe kangaroo octopus dolphin squirrel hedgehog butterfly crocodile raccoon hamster flamingo tortoise",
    "food": "pancake spaghetti burrito avocado popcorn cinnamon sandwich pretzel blueberry cupcake noodles waffle",
    "something in a house": "blanket mirror staircase refrigerator pillow umbrella toothbrush candle doorbell bookshelf",
    "something about computers": "keyboard password robot battery browser pixel screenshot download monitor firewall internet",
    "something in nature": "volcano rainbow waterfall thunder glacier island blizzard desert canyon sunflower",
    "something in space": "galaxy asteroid satellite astronaut telescope rocket eclipse",
    "something you do": "whisper juggle celebrate daydream explore yawn dance",
}
POWER = 6 # Wrong guesses in hangman
# What the guesser's battery does to the robot, from full to empty
DRAIN = [("sheepish", "I felt that in my left foot."), ("startled", "Something just beeped. That's normal, right?"), ("balance", "Whoa. Who tilted the desktop?"),
         ("knockback", "Ow. That was my favorite circuit."), ("sit", "I need to sit down. One bar left."), ("powerdown", "")]
LETTER_NAMES = {"bee": "b", "see": "c", "sea": "c", "dee": "d", "gee": "g", "jay": "j", "kay": "k", "el": "l", "em": "m", "en": "n", "pee": "p", "queue": "q",
                "ess": "s", "tee": "t", "tea": "t", "vee": "v", "ex": "x", "zee": "z", "zed": "z"}
LETTER = re.compile(r"(?:(?:is there|does it have|do you have|has it got|i (?:say|guess|pick|choose|think|want|'d say)|i'll (?:say|take|try|go with)|how about|what about|try|maybe|the|a|an|any|letter|and|ok|okay|then|um+|uh+|hmm+|is it|give me)[\s,]+)*(?P<letter>[a-z]|" + "|".join(LETTER_NAMES) + r")(?:'s)?(?: (?:as in|like in|for|like) \w+| in it)?", re.IGNORECASE)
PLACES = {word: i for i, words in enumerate(("first 1st one", "second 2nd two", "third 3rd three", "fourth 4th four", "fifth 5th five", "sixth 6th six", "seventh 7th seven", "eighth 8th eight",
          "ninth 9th nine", "tenth 10th ten", "eleventh 11th eleven", "twelfth 12th twelve", "thirteenth 13th thirteen", "fourteenth 14th fourteen", "fifteenth 15th fifteen"), 1) for word in words.split()}
COMMON = "etaoinsrhldcumfpgwybvkxjqz" # Letters, most frequent first

HIDE_LINES = [("happy", "Close your eyes and count to ten. I'm about to be very hard to find."),
              ("happy", "Okay, eyes shut, no peeking! I'll know."),
              ("happy", "You're on. Count to ten. I've been training for this.")]
SEEK_LINES = [("happy", "Okay, I'll seek! Put your mouse pointer somewhere and keep it there. I'm counting to ten."),
              ("happy", "My turn to seek! Hide your mouse pointer on any screen, then hold still. I'm closing my eyes.")]


@dataclass
class Answer:
    text: str
    emotion: str = "neutral"
    board: str = "" # Shown above the text, but not spoken
    action: str = "" # Something for hide_and_seek.py: "hide", "seek", "hint", "give up" or "stop"
    act: str = "" # An animation that shows what happened, for characters that have it


def slips(a, b):
    """How many letters are missing, extra, wrong or swapped between two words."""
    before, row = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        next_row = [i]
        for j, y in enumerate(b, 1):
            best = min(row[j] + 1, next_row[-1] + 1, row[j - 1] + (x != y))
            if before and i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y: best = min(best, before[j - 2] + 1)
            next_row.append(best)
        before, row = row, next_row
    return row[-1]


def spell(text, words):
    """The text with small typos fixed, as in "rok", if a word is almost one of these."""
    def fix(match):
        word = match[0].lower()
        if len(word) < 3 or word in words: return word
        close = [w for w in words if len(w) > 3 and slips(word, w) <= (1 if len(w) < 7 else 2)]
        return min(close, key=lambda w: slips(word, w)) if close else word
    return re.sub(r"[a-z]+", fix, text, flags=re.IGNORECASE)


def read_number(text):
    """50 for "50", "fifty" or "is it 50?", or None if the text is about more than a number."""
    text = GUESS_START.sub("", text.lower().strip()).strip(" ,.!?").replace("-", " ")
    if re.fullmatch(r"\d{1,6}", text): return int(text)
    text = re.sub(r"^(?:a|one) hundred$", "hundred", text)
    if text == "hundred": return 100
    words = text.split()
    if len(words) == 1 and words[0] in ONES: return ONES.index(words[0])
    if words and words[0] in TENS:
        if len(words) == 1: return TENS[words[0]]
        if len(words) == 2 and words[1] in ONES[1:10]: return TENS[words[0]] + ONES.index(words[1])
    return None


def _bare(text):
    return re.sub(r"^(?:a|an|the|your|my|some)\s+", "", re.sub(r"[^\w\s]", "", text.lower()).strip())


class Riddle:
    name = "riddles"
    words = ()
    rules = "I tell a riddle, you say the answer. You can also ask for a hint, or give up."

    def __init__(self, pick):
        riddle = pick([("happy", riddle) for riddle, _, _ in RIDDLES])[1]
        self.riddle, self.hint, answers = next(each for each in RIDDLES if each[0] == riddle)
        self.answer = answers.split("|")[0]
        self.right = {_bare(answer) for answer in answers.split("|")}
        self.misses = 0

    def open(self):
        return Answer(self.riddle, "happy")

    def knows(self, text):
        """Whether the right answer is in a short text, also as another form of the word."""
        words = _bare(GUESS_START.sub("", text.strip()))
        if words in self.right or words.removesuffix("s") in self.right: return True
        return len(words.split()) <= 8 and any(len(right) > 2 and re.search(rf"\b{re.escape(right)}s?\b", words) for right in self.right)

    def play(self, text, said):
        if self.knows(text):
            return Answer(random.choice(["Correct! Your brain is almost as fast as mine.", "Yes! You didn't look that up, did you?", "That's it! I'm impressed, and slightly annoyed."])
                          + " Another one?", "happy"), "won"
        if re.fullmatch(r"(?:repeat|say) (?:it|that|the riddle|the question)(?: again)?|what(?:'s| is| was)?(?: the| your)? (?:riddle|question)(?: again)?|repeat|what", said): return Answer(self.riddle), ""
        if HINT.fullmatch(said): return Answer(f"Okay, a hint. {self.hint}", "happy"), ""
        if GIVE_UP.fullmatch(said):
            return Answer(f"It's {self.answer}! Obviously. Another one?", "happy"), "lost"
        return None

    def guess(self, text, said):
        """Any short text can be a wrong answer."""
        text = text.strip()
        fixed = spell(text, {word for right in self.right for word in right.split()})
        if fixed != text.lower() and self.knows(fixed): return self.play(fixed, said)
        starts = GUESS_START.match(text)
        if "?" in text and not starts or len(GUESS_START.sub("", text).split()) > (4 if starts else 3): return None
        if re.match(r"(?:what|who|why|how|when|where|hi|hello|hey|yes|no|nope|thanks|thank|lol|haha|you|i|i'm|we|do|can|are|that|this|repeat|say)\b", text, re.IGNORECASE):
            return None
        self.misses += 1
        if self.misses == 2: return Answer(f"Nope. Here's a hint. {self.hint}", "neutral"), ""
        return Answer(random.choice(["Nope! Try again, or say hint.", "Good guess, but no. Say I give up if it hurts.", "Not quite. I believe in you, mostly."]), "neutral"), ""


class RockPaperScissors:
    name = "rps"
    words = (*BEATS, "stone")
    rules = "Say rock, paper or scissors, and I pick at the same time. Rock beats scissors, scissors beat paper, paper beats rock. First to three wins."
    GOAL = 3

    def __init__(self, pick):
        self.mine = self.yours = 0

    def open(self):
        return Answer("First to three wins. Rock, paper or scissors?", "happy")

    def play(self, text, said):
        throw = THROW.fullmatch(said)
        if not throw:
            return (Answer(self.score()), "") if SCORE.fullmatch(said) else None
        yours = {"r": "rock", "p": "paper"}.get(throw[1].lower()[0], "scissors")
        if throw[1].lower() == "stone": yours = "rock"
        mine = random.choice(list(BEATS))
        if mine == yours: return Answer(f"I picked {mine} too! Get out of my head. Again!", "surprised"), ""
        won = BEATS[yours] == mine
        self.yours += won
        self.mine += not won
        text = f"I picked {mine}. {WINS[yours if won else mine]}, so "
        if self.yours == self.GOAL:
            return Answer(f"{text}you win the game, {self.yours} to {self.mine}. My circuits demand a rematch. Again?", "sad"), "won"
        if self.mine == self.GOAL:
            return Answer(f"*cheers* {text}I win the game, {self.mine} to {self.yours}! Again?", "happy"), "lost"
        return Answer(f"{text}{'you win' if won else 'I win'} this one. {self.score()} Next!", "surprised" if won else "happy"), ""

    def score(self):
        if self.mine == self.yours: return f"It's {self.mine} all."
        return f"It's {max(self.mine, self.yours)} to {min(self.mine, self.yours)} for {'me' if self.mine > self.yours else 'you'}."

    def guess(self, text, said):
        return None


class GuessNumber:
    """The user guesses Digit's number."""
    name = "number"
    words = (*ONES, *TENS, "hundred")
    rules = "I think of a number from 1 to 100, and you guess it. I say higher or lower."

    def __init__(self, pick):
        self.number = random.randint(1, 100)
        self.tries = 0

    def open(self):
        return Answer("I'm thinking of a number from 1 to 100. Take a guess!", "happy")

    def play(self, text, said):
        number = read_number(text)
        if number is None:
            if GIVE_UP.fullmatch(said): return Answer(f"It was {self.number}! Again?", "happy"), "lost"
            if HINT.fullmatch(said):
                return Answer(f"It's {'even' if self.number % 2 == 0 else 'odd'}. That's all you get.", "happy"), ""
            return None
        if not 1 <= number <= 100: return Answer("From 1 to 100, please. I only have so much memory.", "neutral"), ""
        self.tries += 1
        if number == self.number:
            if self.tries == 1: return Answer(f"What?! {number}, on your first try? You read my memory! Again?", "surprised"), "won"
            comment = "Not bad for a human." if self.tries <= 7 else "I was starting to worry."
            return Answer(f"Yes, it's {number}! You needed {self.tries} tries. {comment} Again?", "happy"), "won"
        near = abs(number - self.number) <= 3
        way = "Higher" if number < self.number else "Lower"
        return Answer(f"{way}!{' But you are so close.' if near else ''}", "surprised" if near else "neutral"), ""

    def guess(self, text, said):
        return None


class ReadMind:
    """Digit guesses the user's number."""
    name = "mind"
    words = ("higher", "lower", "correct", "right", "bigger", "smaller")
    rules = "Think of a number from 1 to 100. I guess, and you say higher, lower or yes."
    HIGHER = re.compile(r"(?:no |nope |it's |its |go |much |a bit |a little |way |my number is )*(?:higher|bigger|more|up|larger|greater)|(?:no |that's |it's |way |much |a bit )*too (?:low|small)", re.IGNORECASE)
    LOWER = re.compile(r"(?:no |nope |it's |its |go |much |a bit |a little |way |my number is )*(?:lower|smaller|less|down)|(?:no |that's |it's |way |much |a bit )*too (?:high|big|large)", re.IGNORECASE)
    RIGHT = re.compile(r"(?:yes|yeah|yep|yup|correct|right|exactly|bingo|you got it|you got me|that's it|that's right|that's correct|that's my number|you guessed it|it is)(?: (?:yes|correct|right|it is|you got it|that's it|that's right))*", re.IGNORECASE)

    def __init__(self, pick):
        self.low, self.high, self.tries = 1, 100, 0
        self.asked = None

    def next(self, start=""):
        # Around the middle, so that it isn't always the same numbers
        spare = (self.high - self.low) // 8
        self.asked = (self.low + self.high) // 2 + random.randint(-spare, spare)
        self.tries += 1
        return Answer(f"{start}{random.choice(['Is it', 'My sensors say', 'I am getting', 'Could it be'])} {self.asked}?", "neutral")

    def open(self):
        return self.next("Think of a number from 1 to 100. Say higher, lower or yes. Scanning your brain. ")

    def play(self, text, said):
        said = re.sub(r"[,.!]", "", said)
        if self.RIGHT.fullmatch(said):
            return Answer(f"*cheers* Ha! {self.asked}, in {self.tries} {'try' if self.tries == 1 else 'tries'}. Your mind is an open folder. Again?", "happy"), "lost"
        if self.HIGHER.fullmatch(said): self.low = self.asked + 1
        elif self.LOWER.fullmatch(said): self.high = self.asked - 1
        elif said in ("no", "nope", "wrong"): return Answer(f"Is your number higher or lower than {self.asked}?"), ""
        else: return None
        if self.low > self.high:
            return Answer("Wait. No number is left. Someone changed theirs, and it wasn't me. Again, but honest this time?", "angry"), "lost"
        if self.low == self.high:
            self.asked, self.tries = self.low, self.tries + 1
            return Answer(f"Then it can only be {self.asked}! Right?", "happy"), ""
        return self.next(), ""

    def guess(self, text, said):
        return None


class TicTacToe:
    name = "tictactoe"
    words = ("left", "right", "bottom", "middle", "center", "upper", "lower", "corner", "top")
    rules = "Three in a row wins. You're X. Say a place, such as top left, center or bottom, or a number from 1 to 9."
    CARELESS = 0.25 # How often Digit doesn't think, so that the user can win

    def __init__(self, pick, digit_starts=False):
        self.cells = [""] * 9
        self.starts = digit_starts

    def board(self):
        # The numbers are what the user can say
        shown = [{"X": "❌", "O": "🔵"}.get(cell, f"{i + 1}\ufe0f\u20e3") for i, cell in enumerate(self.cells)]
        return "\n".join(" ".join(shown[row:row + 3]) for row in (0, 3, 6))

    def open(self):
        if self.starts:
            place = random.choice([0, 2, 4, 6, 8])
            self.cells[place] = "O"
            return Answer(f"You're X, and I start this time. I take {CELL_NAMES[place]}. Your turn!", "happy", self.board())
        return Answer("You're X. Say a place, such as center or top left, or its number. You start!", "happy", self.board())

    def winner(self, cells=None):
        cells = cells or self.cells
        return next((cells[a] for a, b, c in LINES if cells[a] and cells[a] == cells[b] == cells[c]), "")

    def think(self):
        free = [i for i, cell in enumerate(self.cells) if not cell]
        def wins(player):
            for i in free:
                if self.winner(self.cells[:i] + [player] + self.cells[i + 1:]): return i
        place = wins("O")
        if place is not None: return place
        if random.random() < self.CARELESS: return random.choice(free)
        place = wins("X")
        if place is not None: return place
        return max(free, key=lambda i: (self.outcome(self.cells[:i] + ["O"] + self.cells[i + 1:], "X"), random.random()))

    def outcome(self, cells, turn):
        """1 if Digit wins from here when both play well, 0 for a draw, -1 if it loses."""
        winner = self.winner(cells)
        if winner: return 1 if winner == "O" else -1
        free = [i for i, cell in enumerate(cells) if not cell]
        if not free: return 0
        results = [self.outcome(cells[:i] + [turn] + cells[i + 1:], "O" if turn == "X" else "X") for i in free]
        return max(results) if turn == "O" else min(results)

    def play(self, text, said):
        place = re.sub(r"^(?:(?:(?:i|i'll|i will|let me) (?:take|pick|choose|want|say|go)|put it|put x|in|on|at|the|number|x|place|go|okay|ok|and|then)[\s,]+)+", "", re.sub(r"[-,]", " ", said))
        place = re.sub(r"(?:\s+(?:one|corner|square|cell|side|row))$", "", re.sub(r"\s+", " ", place)) if place not in ("one",) else place
        cell = CELLS.get(place)
        if cell is None:
            if re.search(r"\b(?:show|see|where)\b.*\bboard\b|board", said): return Answer("Your turn!", "neutral", self.board()), ""
            return None
        if self.cells[cell]:
            free = " and ".join(str(i + 1) for i, value in enumerate(self.cells) if not value) if self.cells.count("") <= 2 else ""
            return Answer(f"That one is taken, sneaky human. {f'Only {free} left.' if free else 'Pick another.'}", "neutral", self.board()), ""
        self.cells[cell] = "X"
        if self.winner(): return Answer("Three in a row. You win! I'd like to blame my cooling. Again?", "sad", self.board()), "won"
        if "" not in self.cells: return Answer("It's a draw. We're equally brilliant. Again?", "relaxed", self.board()), "draw"
        mine = self.think()
        self.cells[mine] = "O"
        if self.winner(): return Answer(f"*cheers* I take {CELL_NAMES[mine]}. Three in a row, I win! Again?", "happy", self.board()), "lost"
        if "" not in self.cells: return Answer(f"I take {CELL_NAMES[mine]}, and it's a draw. Again?", "relaxed", self.board()), "draw"
        return Answer(f"I take {CELL_NAMES[mine]}. Your turn!", "neutral", self.board()), ""

    def guess(self, text, said):
        return None


def battery(misses):
    left = POWER - misses
    return "🔋" * left + "🪫" * misses + f" {round(100 * left / POWER)}%"


class Hangman:
    """The user guesses Digit's word. Nobody hangs: each wrong letter drains Digit's battery."""
    name = "hangman"
    words = ("hint", "letter", "word")
    rules = "Guess my word, one letter at a time, or say the whole word. Each wrong guess drains my battery, and at zero I shut down. You can ask for a hint, give up, or say guess my word to swap."

    def __init__(self, pick):
        kinds = {word: kind for kind, words in SECRETS.items() for word in words.split()}
        self.word = pick([("happy", word) for word in kinds])[1]
        self.kind = kinds[self.word]
        self.tried, self.wrong = [], []

    def shown(self, everything=False):
        return " ".join(letter.upper() if everything or letter in self.tried else "_" for letter in self.word)

    def board(self, everything=False):
        wrong = f"\nWrong: {', '.join(each.upper() for each in self.wrong if each != 'hint')}" if set(self.wrong) - {'hint'} else ""
        return f"{self.shown(everything)}\n{battery(len(self.wrong))}{wrong}"

    def open(self):
        return Answer(f"I have a word with {len(self.word)} letters. It's {self.kind}. Every wrong guess drains my battery, so please be gentle. Your first letter?", "happy", self.board())

    def won(self):
        saved = POWER - len(self.wrong)
        end = "And my battery is still full. Show-off." if saved == POWER else "You saved me with my last bit of power!" if saved == 1 else "I live another day!"
        self.tried += self.word
        return Answer(f"*cheers* Yes, it's {self.word}! {end} Again?", "happy", self.board()), "won"

    def miss(self, guess, words):
        self.wrong.append(guess)
        act, line = DRAIN[min(len(self.wrong), POWER) - 1]
        if len(self.wrong) >= POWER:
            return Answer(f"{words} That was my last bar. The word was {self.word}. Powering down. Tell my icons I love them. Again?", "sad", self.board(True), act=act), "lost"
        return Answer(f"{words} {line}", "surprised", self.board(), act=act), ""

    def play(self, text, said):
        letter = LETTER.fullmatch(said)
        if letter:
            letter = letter["letter"].lower()
            letter = LETTER_NAMES.get(letter, letter)
            if letter in self.tried or letter in self.wrong: return Answer(f"You already tried {letter.upper()}. I'll pretend I didn't hear it.", "neutral", self.board()), ""
            if letter not in self.word: return self.miss(letter, f"No {letter.upper()}.")
            self.tried.append(letter)
            if all(each in self.tried for each in self.word): return self.won()
            count = self.word.count(letter)
            return Answer(f"{random.choice(['Yes!', 'Good one!', 'Correct!'])} {'One' if count == 1 else ['Two', 'Three', 'Four'][count - 2]} {letter.upper()}{'' if count == 1 else 's'}. Next letter?", "happy", self.board()), ""
        guess = _bare(GUESS_START.sub("", said))
        if guess == self.word: return self.won()
        if GIVE_UP.fullmatch(said): return Answer(f"It was {self.word}! My battery thanks you for stopping. Again?", "happy", self.board(True)), "lost"
        if HINT.fullmatch(said):
            hidden = [each for each in dict.fromkeys(self.word) if each not in self.tried]
            if len(self.wrong) >= POWER - 1 or len(hidden) < 2: return Answer(f"I can't afford another hint. It's {self.kind}, remember?", "neutral", self.board()), ""
            letter = random.choice(hidden)
            self.tried.append(letter)
            self.wrong.append("hint")
            return Answer(f"Okay, there's {'an' if letter in 'aefhilmnorsx' else 'a'} {letter.upper()}. That cost me one bar.", "neutral", self.board()), ""
        if re.search(r"\bboard\b|\bword again\b|what do we have", said): return Answer("Your turn!", "neutral", self.board()), ""
        return None

    def guess(self, text, said):
        """One word that nothing else understood can be a guess at the whole word."""
        guess = _bare(GUESS_START.sub("", said))
        if not re.fullmatch(r"[a-z]{3,}", guess) or re.fullmatch(r"(?:hi|hello|hey|yes|yeah|no|nope|okay|thanks|why|what|how|who|when|where|wow|cool|nice|great|good|lol|haha|hmm+|damn|dang|oops|sorry|wait|really)", guess): return None
        if len(guess) >= 5 and slips(guess, self.word) == 1: return self.won() # A typo
        if len(guess) != len(self.word): return Answer(f"My word has {len(self.word)} letters, and {guess} has {len(guess)}. That one's free.", "neutral", self.board()), ""
        return self.miss(guess, f"It isn't {guess}.")


class GuessWord:
    """Digit guesses the user's word. The user only says where the letters are, so Digit never learns more than that."""
    name = "word"
    words = ("nope", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "last", "seven", "eight", "three")
    rules = "Think of a word and tell me how many letters it has. I guess letters. Say no, or where the letter is, such as 2, or 2 and 5. Each wrong guess drains my battery."
    known = None # Words that Digit can think of, most common first

    def __init__(self, pick):
        self.cells, self.wrong, self.asked = [], [], ""

    @classmethod
    def think_of_words(cls):
        """The words in the list that hearing.py's speech model comes with. Without it, Digit goes by common letters."""
        if cls.known is None:
            try: lines = (paths.MODELS / "speech/vocabulary.txt").read_text(encoding="utf-8").splitlines()
            except OSError: lines = []
            cls.known = [line[1:] for line in lines if re.fullmatch(r"\u0120[a-z]{3,15}", line)]
        return cls.known

    def board(self):
        wrong = f"\nWrong: {', '.join(each.upper() for each in self.wrong)}" if self.wrong else ""
        return f"{' '.join(cell.upper() or '_' for cell in self.cells)}\n{battery(len(self.wrong))}{wrong}"

    def open(self):
        return Answer("My turn to guess! Think of a word, but don't tell me. How many letters does it have?", "happy")

    def ask(self, start="", act=""):
        tried = {cell for cell in self.cells if cell} | set(self.wrong)
        votes = dict.fromkeys(COMMON, 0.0)
        for rank, word in enumerate(self.think_of_words()):
            if len(word) == len(self.cells) and all(letter == cell if cell else letter not in tried for letter, cell in zip(word, self.cells)):
                for letter in set(word): votes[letter] = votes.get(letter, 0) + 1 / (rank + 2000)
        self.asked = max((letter for letter in COMMON if letter not in tried), key=lambda letter: (votes[letter], -COMMON.index(letter)))
        question = random.choice(["Is there {}?", "How about {}?", "My sensors say {}.", "I feel {} coming."]).format(("an " if self.asked in "aefhilmnorsx" else "a ") + self.asked.upper())
        return Answer(f"{start}{question}{' Where? Say no, or its place, such as 2, or 2 and 5.' if len(tried) == 0 else ''}", "surprised" if act else "neutral", self.board(), act=act), ""

    def play(self, text, said):
        if GIVE_UP.fullmatch(said): return Answer("Okay, keep your secret. Another game?", "relaxed"), "draw"
        if not self.cells:
            length = read_number(re.sub(r"^(?:it's|it is|it has|it's got|there are|has|my word (?:has|is)|about)\s+|\s*(?:letters?(?: long)?|long|characters)$", "", re.sub(r"^(?:it's|it is|it has|it's got|there are|has|my word (?:has|is))\s+", "", said)))
            if length is None: return None
            if not 3 <= length <= 15: return Answer("Something from 3 to 15 letters, please. How many?"), ""
            self.cells = [""] * length
            return self.ask("Okay, thinking. ")
        free = [i for i, cell in enumerate(self.cells) if not cell]
        if re.fullmatch(r"(?:(?:no|nope|nah|none|wrong|sorry|there isn't(?: one| any)?|it doesn't(?: have (?:one|any|it))?|not there|not in it|zero|there's no [a-z]|no [a-z])[\s,.!]*)+", said):
            self.wrong.append(self.asked)
            act, line = DRAIN[len(self.wrong) - 1]
            if len(self.wrong) >= POWER: return Answer("And my battery is empty. You win! What was your word? Again?", "sad", self.board(), act=act), "won"
            return self.ask(f"{line} ", act)
        words = re.findall(r"\d+|[a-z]+", said)
        filler = {"yes", "yeah", "yep", "yup", "it's", "it", "is", "s", "at", "in", "on", "the", "and", "number", "place", "places", "position", "positions", "letter", "letters", "spot", "spots", "there", "are", "a", "an", "also", "end", "of", "word", "correct", "right", "to", "st", "nd", "rd", "th", self.asked}
        found = {int(word) if word.isdigit() else PLACES.get(word, 0) for word in words}
        if {"last", "end"} & set(words): found.add(len(self.cells))
        if any(not word.isdigit() and word not in PLACES and word not in filler and word != "last" for word in words): return None
        # "The first one" has a place and a word that only sounds like one
        if re.search(r"\b(?:first|second|third|\w+th|last) one\b", said) and "first" not in words: found.discard(1)
        found.discard(0)
        if not found:
            if len(free) > 1: return Answer(f"Yes! Where is the {self.asked.upper()}? Count from the left, such as 2, or 2 and 5.", "happy", self.board()), ""
            found = {free[0] + 1}
        if not found <= {i + 1 for i in free}: return Answer(f"Hmm, that place is taken or outside your word. Where is the {self.asked.upper()}?", "neutral", self.board()), ""
        for place in found: self.cells[place - 1] = self.asked
        if "" not in self.cells:
            return Answer(f"*cheers* It's {''.join(self.cells)}! I still have {POWER - len(self.wrong)} bar{'' if POWER - len(self.wrong) == 1 else 's'} left. Again?", "happy", self.board()), "lost"
        return self.ask(random.choice(["Yes! ", "Ha, I knew it. ", "Beep, a hit! "]))

    def guess(self, text, said):
        return None


CHAT_GAMES = {each.name: each for each in (Riddle, RockPaperScissors, GuessNumber, ReadMind, TicTacToe, Hangman, GuessWord)}


def find_game(name):
    """The game with this name, or None."""
    name = name.strip(" ,.!?")
    return next((game for game, words in NAMES.items() if re.fullmatch(words, name, re.IGNORECASE)), None)


def almost_game(name):
    """The game with a small typo in its name, such as "tik tac toe", or None."""
    letters = re.sub(r"[^a-z]", "", re.sub(r"\band\b|&", "", name.lower()))
    for game, title in TITLES.items():
        right = re.sub(r"[^a-z]", "", re.sub(r"\band\b", "", title.lower()))
        if len(letters) > 4 and slips(letters, right) <= (1 if len(right) < 8 else 3): return game
    return None


def named_games(text):
    """All games that a text names."""
    return [game for game, words in NAMES.items() if game != "number" and re.search(rf"\b(?:{words})\b", text, re.IGNORECASE)]


QUEST = re.compile(rf"{START}(?:(?:can|could|will|would) you |let's |i want (?:you )?to )?(?:(?:turn|make|change|transform) (?:my|the|this) (?:desktop|screen|computer|icons) (?:in)?to (?:a|an) (?:.{{0,30}} )?(?:rpg|dungeon|role[ -]?playing game|(?:board )?game)|(?:continue|resume|open|start|begin|go on with|go back to|launch) (?:(?:the|my|our|a) )?(?:desktop )?(?:quest|adventure|rpg)|(?:go on|start|let's go on|take me on) an? (?:quest|adventure))(?: (?:now|with me|again))*", re.IGNORECASE)


def find_request(text, pet_name):
    """Returns the game the user asks for, "menu" for any, "unknown:chess" for others, or None."""
    text = commands._strip_politeness(text.replace("’", "'"), pet_name).strip(" ,")
    if chess_match and chess_match.asks_to_play(text): return "chess"
    if QUEST.fullmatch(text): return "quest"
    if SEEK.fullmatch(text): return "seek"
    if HIDE.fullmatch(text): return "hide"
    if ANY_GAME.fullmatch(text) or CHANGE.fullmatch(text) or PLAY_THAT.fullmatch(text): return "menu"
    wants = GAME.fullmatch(text)
    game = find_game(wants["name"]) if wants else None
    if game: return game
    if re.fullmatch(rf"{START}(?:(?:tell|give|ask|got|do you (?:know|have)|know|i want|let's hear)(?: me| us)? )?(?:(?:a|an|another|some|any|your best|one more)(?: good| hard| easy| new)? )?riddles?|{START}riddle me(?: this)?", text, re.IGNORECASE): return "riddles"
    other = UNKNOWN_GAME.fullmatch(text)
    if other: return almost_game(other[1]) or f"unknown:{other[1]}"
    # "Do you know hangman?" gets an offer, because the chat model would claim any game
    asks = KNOWS.fullmatch(text)
    if asks:
        game = find_game(asks["name"]) or almost_game(asks["name"])
        if game: return f"knows:{game}"
        if re.fullmatch(OTHERS, asks["name"], re.IGNORECASE): return f"unknown:{asks['name']}"
    return None


def offered_game(reply):
    """What Digit offered to play in its last message, such as "Want to play a game?", or None."""
    reply = reply.replace("’", "'")
    if not re.search(r"\b(?:play|game|round)\b", reply, re.IGNORECASE): return None
    if not re.search(r"\b(?:want|wanna|let's|shall|how about|if you|should we|can we|could|ready|up for|challenge|would you)\b", reply, re.IGNORECASE): return None
    for name, words in NAMES.items():
        if name != "number" and re.search(rf"\b(?:{words})\b", reply, re.IGNORECASE): return name
    return "menu" if re.search(r"\bgames?\b|\bplay(?: with me| together| something)?\s*[?!.]", reply, re.IGNORECASE) else None


class Games:
    """Remembers the game that is going on, and answers what belongs to it."""

    def __init__(self, pick=random.choice):
        self.pick = pick # Picks one of [(emotion, line), ...], best without repeats
        self.game = None
        self.offer = None # What a "yes" would start now: a name, or "menu"
        self.last_word = 0
        self.digit_started = False # In the last tic-tac-toe
        self.just_won = False # The user, with the last message
        self.topic = None, 0 # The game that was talked about last, and when. "Let's play then" is about that
        self.last_game = None # For "swap sides"
        self.finished = None # (game, the user's result) if one just ended, for the diary

    def answer(self, text, pet_name="Digit", last_reply="", on_screens=""):
        """Returns an Answer, or None if the message isn't about a game.

        on_screens is "hide" while Digit hides, or "seek" while it looks for the user."""
        offer, self.offer = self.offer, None
        said = commands.clean_answer(text, pet_name)
        if on_screens:
            if STOP.fullmatch(said): return Answer("", action="stop")
            if on_screens == "hide":
                if GIVE_UP.fullmatch(said): return Answer("", action="give up")
                if HINT.fullmatch(said): return Answer("", action="hint")
            if find_request(text, pet_name) in ("hide", "seek"): return Answer("We're already playing! Say stop to end it.", "surprised")
        self.drop_old()
        if self.game:
            result = self.game.play(text, said)
            if result: return self.after(*result)
            if RULES.fullmatch(said): return self.after(Answer(self.game.rules, board=self.game.board() if self.game.name in ("hangman", "word") else ""), "")
            if STOP.fullmatch(said) or GIVE_UP.fullmatch(said):
                self.game = None
                return Answer("Okay, game over. That was fun!", "happy")
        if SWAP.fullmatch(said) and (self.game or offer) and (self.last_game or offer) in SIDES: return self.start(SIDES[self.last_game or offer])
        request = find_request(text, pet_name)
        plain = commands._strip_politeness(text.replace("’", "'"), pet_name).strip(" ,")
        named = named_games(text) or (named_games(last_reply) if not request or request == "menu" else [])
        if request == "menu" and PLAY_THAT.fullmatch(plain) and not CHANGE.fullmatch(plain) and offer != "menu":
            topic = named[0] if len(named) == 1 else self.topic[0] if time.monotonic() - self.topic[1] < 600 else None
            if topic: return self.start(topic)
        if len(named) == 1: self.topic = named[0], time.monotonic()
        if request == "menu" and CHANGE.fullmatch(plain): self.game = None
        if request: return self.start(request)
        # A bare name counts as the answer to "Which one?"
        offer = offer or (None if self.game else offered_game(last_reply))
        if offer:
            if YES.fullmatch(said): return self.start(offer)
            if NO.fullmatch(said): return Answer("Okay, maybe later. I'll be practicing.", "relaxed")
            if offer != "menu" and STOP.fullmatch(said): return Answer("Good game!", "happy")
            if offer == "menu" and almost_game(said): return self.start(almost_game(said))
            if offer == "menu" and re.fullmatch(r"(?:you (?:choose|pick|decide)|any(?:thing)?|surprise me|whatever(?: you want)?|i don't (?:know|care)|(?:the )?(?:first|second|third|fourth|fifth|sixth|seventh|last) one)", said):
                order = list(TITLES)
                which = -1 if "last" in said else next((i for i, word in enumerate(("first", "second", "third", "fourth", "fifth", "sixth", "seventh")[:len(order)]) if word in said), None)
                return self.start(order[which] if which is not None else random.choice(order))
        return None

    def guess(self, text, pet_name="Digit"):
        """Asked last, when nothing else understood the message: it may be a wrong answer to a riddle."""
        if not self.game: return None
        said = commands.clean_answer(text, pet_name)
        fixed = spell(said, self.game.words)
        result = self.game.play(fixed, fixed) if fixed != said else None
        if result: return self.after(*result)
        result = self.game.guess(text, commands.clean_answer(text, pet_name))
        return self.after(*result) if result else None

    def start(self, name):
        if name == "menu":
            self.offer = "menu"
            return Answer(MENU, "happy")
        if name.startswith("unknown:"):
            self.offer = "menu"
            return Answer(f"I can't play {name[8:]}, sorry. {MENU}", "neutral")
        if name == "chess": # chess_match.py plays it on its own board
            self.game = None
            if chess_match: return Answer("", "happy", action="chess")
            return Answer("My chess set is missing. Please install the chess package.", "sad")
        if name == "quest": # quest.py plays it on the desktop
            self.game = None
            return Answer("", "happy", action="quest")
        if name.startswith("knows:"):
            game = name[6:]
            self.offer, self.topic = game, (game, time.monotonic())
            title = TITLES.get(game) or TITLES.get(SIDES.get(game), "that")
            return Answer(f"I do! {'You guess my word, and every wrong letter drains my battery. ' if game == 'hangman' else ''}Want to play {title}?", "happy")
        self.last_game, self.topic = name, (name, time.monotonic())
        if name in ("hide", "seek"):
            self.game = None
            emotion, line = self.pick(HIDE_LINES if name == "hide" else SEEK_LINES)
            return Answer(line, emotion, action=name)
        if name == "tictactoe":
            self.game = TicTacToe(self.pick, self.digit_started)
            self.digit_started = not self.digit_started # Takes turns
        else:
            self.game = CHAT_GAMES[name](self.pick)
        self.last_word = time.monotonic()
        return self.game.open()

    def after(self, answer, result):
        self.last_word = time.monotonic()
        self.just_won = result == "won"
        if result:
            self.offer = self.game.name
            self.finished = self.game.name, result
            self.game = None
        return answer

    def drop_old(self):
        if self.game and time.monotonic() - self.last_word > FORGET_SECONDS: self.game = None
