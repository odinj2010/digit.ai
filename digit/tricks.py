"""Tricks the user teaches Digit: "when I say movie time, turn the volume down and open Netflix".

No model is involved. A trick is a phrase and a list of steps, and every step is a plain sentence that
read_step() understands. Steps are kept as those sentences and read again each time, so a trick can never
do more than read_step() allows: no commands, no files, and only apps that are in Trusted Apps.
Only ChatBubble.send_message() gives text to Tricks.answer(), so only the user can teach or start one.
"""
import json
import os
import random
import re
import subprocess
import sys
import time
import webbrowser
from dataclasses import dataclass

from PyQt6.QtCore import QTimer

import app_control
import assistant
import banter
import commands
import curiosity
import mimic
import reading
import online_brain
import pc_tasks
import core_chat
import emotions
import focus
import games
import lair
import songs
import weapons

FILE = "tricks.json"
MOST_TRICKS, MOST_STEPS, LONGEST_PHRASE, LONGEST_STEP = 100, 12, 60, 300
LONGEST_WAIT = 600 # Seconds
PENDING_SECONDS = 300
TAP = 2 # Percent that one press of a volume key changes on Windows

SITES = {
    "netflix": "www.netflix.com", "youtube": "www.youtube.com", "youtube music": "music.youtube.com", "youtube tv": "tv.youtube.com",
    "hulu": "www.hulu.com", "disney plus": "www.disneyplus.com", "disney": "www.disneyplus.com", "prime video": "www.primevideo.com", "amazon prime": "www.primevideo.com",
    "amazon": "www.amazon.com", "hbo max": "www.hbomax.com", "hbo": "www.hbomax.com", "peacock": "www.peacocktv.com", "paramount plus": "www.paramountplus.com",
    "apple tv": "tv.apple.com", "crunchyroll": "www.crunchyroll.com", "twitch": "www.twitch.tv", "plex": "app.plex.tv", "tubi": "tubitv.com", "pluto tv": "pluto.tv",
    "spotify": "open.spotify.com", "soundcloud": "soundcloud.com", "pandora": "www.pandora.com",
    "google": "www.google.com", "gmail": "mail.google.com", "google maps": "maps.google.com", "google calendar": "calendar.google.com",
    "google drive": "drive.google.com", "google docs": "docs.google.com", "google photos": "photos.google.com", "outlook": "outlook.live.com",
    "facebook": "www.facebook.com", "instagram": "www.instagram.com", "twitter": "x.com", "reddit": "www.reddit.com", "tiktok": "www.tiktok.com",
    "whatsapp": "web.whatsapp.com", "discord": "discord.com/app", "pinterest": "www.pinterest.com", "linkedin": "www.linkedin.com", "wikipedia": "www.wikipedia.org",
    "github": "github.com", "ebay": "www.ebay.com", "etsy": "www.etsy.com", "espn": "www.espn.com", "steam": "store.steampowered.com",
    "claude": "claude.ai", "chatgpt": "chatgpt.com", "gemini": "gemini.google.com",
}
NAMES = {name.lower(): name for name in ("YouTube", "YouTube Music", "YouTube TV", "HBO", "HBO Max", "ESPN", "TikTok", "WhatsApp", "LinkedIn", "GitHub", "eBay", "ChatGPT", "SoundCloud")}
ADDRESS = re.compile(r"(https?://)?((?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,24})((?:[/?#][^\s\"'<>\\]*)?)", re.IGNORECASE)
# "Open setup.exe" means a file, not a website
FILE_NAME = re.compile(r".*\.(?:exe|bat|cmd|ps1|vbs|js|msi|scr|lnk|py|sh|txt|pdf|docx?|xlsx?|pptx?|csv|zip|rar|7z|jpe?g|png|gif|mp3|mp4|mkv|mov|avi|wav|html?|json)", re.IGNORECASE)

WORDS = {**games.TENS, **{word: i for i, word in enumerate(games.ONES)}, "hundred": 100, "a hundred": 100, "one hundred": 100,
         "half": 50, "max": 100, "maximum": 100, "full": 100, "the max": 100}
PERCENT = rf"(?P<n>\d{{1,3}}|{'|'.join(sorted(WORDS, key=len, reverse=True))})\s*(?:%|percent)?"
LOUDNESS = r"(?:(?:the|my|your computer's|the computer's) )?(?:volume|sound|music)(?: level)?"
SET_VOLUME = re.compile(rf"(?:(?:set|turn|put|change|make|dim|lower|raise|bring|crank)(?: up| down)? )?{LOUDNESS}(?: up| down)? (?:to|at) {PERCENT}", re.IGNORECASE)
HOW_MUCH = rf"(?: (?:by {PERCENT}|(?P<little>a (?:little |tiny )?bit|a little|slightly)|(?P<lot>a lot|way (?:down|up))|(?P<all>all the way|completely)))?"
QUIETER = re.compile(rf"(?:(?:dim|lower|reduce|decrease|drop|turn down|quiet(?:en)?|bring down) {LOUDNESS}(?: down)?|(?:turn|bring|put) {LOUDNESS} down|(?:turn|bring) it down|volume down|(?:make it )?quieter){HOW_MUCH}", re.IGNORECASE)
LOUDER = re.compile(rf"(?:(?:raise|increase|boost|turn up|crank up|bring up|pump up) {LOUDNESS}(?: up)?|(?:turn|bring|put|crank|pump) {LOUDNESS} up|(?:turn|crank|bring) it up|volume up|(?:make it )?louder){HOW_MUCH}", re.IGNORECASE)
SILENCE = re.compile(r"(?:mute|silence|kill|turn off) (?:the |my )?(?:volume|sound|computer|pc|laptop|audio|music)", re.IGNORECASE)
MUSIC = re.compile(r"(?P<go>play|start|put on|resume|unpause)(?: (?:some|my|the|a|any))? (?:music|tunes|songs?|video|movie|playlist)|(?P<halt>pause|stop)(?: (?:the|my|any|all))? (?:music|tunes|songs?|video|movie|playlist|media)", re.IGNORECASE)
OPEN = re.compile(r"(?:open|launch|start|go to|pull up|bring up|put on|load|visit)(?: up)? (?:the |my )?(.+?)(?: (?:web ?site|web ?page|page|site|app))?(?: (?:in|on) (?:the |my |a )?(?:new )?(?:browser|internet|web|tab))?", re.IGNORECASE)
CLOSE = re.compile(r"(?:close|quit|exit)(?: (?:the|my|down))? (.+?)(?: app)?", re.IGNORECASE)
SAY = re.compile(r"(?:say|yell|shout|announce|answer|reply|tell me|greet me with)[\s:,]+(.+)", re.IGNORECASE)
SEARCH = re.compile(r"(?:google|look up|(?:search|look)(?: (?:the web|the internet|google|online))? for|search) (.+?)(?: (?:on google|online|on the (?:web|internet)))?", re.IGNORECASE)
WAIT = re.compile(rf"(?:wait|pause|hold on)(?: for)? (?:(?:another )?{commands.AMOUNT} (second|sec|minute|min)s?|(?P<moment>a (?:moment|bit|sec|little)))", re.IGNORECASE)
TIDY = re.compile(r"(?:tidy|organi[sz]e|clean|sort)\b", re.IGNORECASE)

# Words that begin a step. After one of these, "and ..." never belongs to the text of "say ..."
ACTION = re.compile(
    r"(?:open|close|quit|exit|launch|start|play|pause|resume|stop|turn|set|dim|lower|raise|mute|unmute|volume|skip|next song|go to|go and|visit|load|pull up|bring up|put|tell|say|yell|shout|announce|remind|google|look up|search|wait|"
    r"hover|fly|teleport|spin|draw|shoot|fire|stack|juggle|build|show|check|run|shut|lock|send|call|text|email|switch|dance|sing|make|do|take|delete|move|copy|type|press|click|restart|reboot|"
    r"tidy|clean|organi[sz]e|sort|sleep|go to sleep|power down|wave|jump|walk|sit|come|crack|carve|slice|fight|brighten|change|increase|decrease|reduce|record|write|read|print|download|install|buy|order|cook|empty|clear|minimi[sz]e|free up|sign|log)\b", re.IGNORECASE)
SEPARATOR = re.compile(r"\s*[,;]\s*(?:(?:and|then|after that|afterwards|also|finally|plus|lastly)\b,?\s*)*|\s+(?:and|then|plus|after that)\b,?\s+(?:(?:then|also|finally|after that|lastly)\b,?\s*)*|(?<=\w)[.!]+\s+(?:(?:and|then|after that|also|finally|lastly)\b,?\s*)*", re.IGNORECASE)
STEP_START = re.compile(r"^(?:(?:and|then|also|first|finally|lastly|please|just|i want you to|i'd like you to|i need you to|i would like you to|go ahead and|could you|can you|do this|do the following|that means|it means|"
                        r"you(?:'ll| will| can| should| must| need to| have to| are going to| gotta)?)(?:[\s,:]+|$))+", re.IGNORECASE)

QUOTED = r"[\"“”]([^\"“”]+)[\"“”]"
I_SAY = r"(?:when(?:ever)?|if|every time|each time|any ?time|once|as soon as) (?:i|you hear me) (?:say|type|tell you|write|yell|shout)(?: (?:the (?:words?|phrase)|to you))?"
TEACH = re.compile(
    r"(?:(?:so|and|now|from now on|remember(?: that| this)?|learn(?: this| that| a (?:new )?trick| something new)?|(?:let me |i'll |i will |i want to )?teach you (?:a |this |another |something )?(?:new )?(?:trick)?|"
    rf"(?:here's |here is )?(?:a |another )?new trick)[\s,:.!-]+)*{I_SAY}[\s,:]+(.+)", re.IGNORECASE | re.DOTALL)
TEACH_BACKWARDS = re.compile(rf"(.+?),? {I_SAY}[\s,:]+(.+)", re.IGNORECASE | re.DOTALL)
WANTS_TO_TEACH = re.compile(
    r"(?:(?:can|could|may) i |let me |i (?:want|wanna|would like|'d like) (?:to )?|i'd like to |let's |i'll )?(?:teach|show) you (?:a |another |some |my |a few )?(?:new |own )*tricks?(?: of mine)?|(?:learn|add|make|create) (?:a |another )?(?:new )?trick"
    r"|(?:a |another )?new trick", re.IGNORECASE)
HOW_TO_TEACH = re.compile(r"how (?:do|can|would|could) (?:i|you) (?:teach (?:you )?|learn )(?:a |new |some |my own |your )*tricks?|(?:do you|are you able to) learn (?:new )?tricks", re.IGNORECASE)
LIST = re.compile(
    r"(?:what|which) (?:kind of )?tricks (?:do you know|can you do|have i taught(?: you)?|did i teach(?: you)?|have you learned|do you have)|(?:list|show(?: me)?|tell me(?: about)?|what are) (?:all )?(?:of )?(?:my|your|the|our) (?:taught )?tricks"
    r"|what(?:'ve| have| did) i (?:taught|teach)(?: you)?|my tricks|(?:do you )?know any tricks", re.IGNORECASE)
ASK = re.compile(r"(?:what does|what's|what is|what (?:happens|do you do|will you do) (?:when|if) i say|do you (?:know|remember)|explain|describe) (.+?)(?: (?:do|mean|again))?", re.IGNORECASE)
RUN = re.compile(r"(?:(?:please )?(?:test|try(?: out)?|run|do|start|perform|practice|it's|its|it is|time for|let's do|let's have)(?: (?:the|my|a|trick))* )(.+)", re.IGNORECASE)
FORGET_ALL = re.compile(r"(?:forget|delete|remove|erase|unlearn|clear) (?:all|every|all of|everything about)(?: (?:the|my|your|of))* tricks?(?: i taught you)?", re.IGNORECASE)
FORGET = re.compile(r"(?:forget|delete|remove|erase|unlearn|drop) (?:about )?(?P<trick>(?:the |my )?trick )?(?:called |named )?(.+)", re.IGNORECASE)
RENAME = re.compile(r"rename (.+?) (?:to|as) (.+)", re.IGNORECASE)
CHANGE = re.compile(r"(?:change|update|replace) (.+?)(?: (?:to|with|so (?:that )?(?:it|you))|[,:])[\s,:]+(.+)", re.IGNORECASE)
ADD = re.compile(r"(?:also )?add (.+) to (.+)", re.IGNORECASE)
TAKE_OUT = re.compile(r"(?:remove|take|drop|delete|cut) (.+) (?:from|out of) (.+)", re.IGNORECASE)
STOP = re.compile(r"(?:stop|cancel|quit|abort|enough|never ?mind|hold on|wait)(?: (?:it|that|this|the trick|now|please))*", re.IGNORECASE)
YES = re.compile(r"(?:(?:yes|yeah|yep|yup|ya|sure(?: thing)?|ok|okay|alright|all right|correct|right|exactly|perfect|absolutely|definitely|go ahead|do it|save it|learn it|that's (?:right|it|correct|perfect)|you got it|sounds good|please|thanks|thank you)(?:[\s,.!]+|$))+", re.IGNORECASE)
NO = re.compile(r"(?:(?:no|nope|nah|cancel(?: it| that)?|stop(?: it)?|don't|do not|never ?mind|not now|forget (?:it|that)|wrong|thanks|thank you|that's (?:wrong|not right))(?:[\s,.!]+|$))+", re.IGNORECASE)
NO_BUT = re.compile(r"(?:no|nope|nah|wrong|not quite)[\s,.!]+(?:i (?:said|meant)[\s,]+)?(.+)", re.IGNORECASE)

# What the user can say already. A trick with the same phrase would take it away.
TAKEN = [LIST, FORGET_ALL, WANTS_TO_TEACH, HOW_TO_TEACH, STOP, YES, NO, games.YES, games.NO, games.STOP, games.GIVE_UP, games.HINT, games.SCORE, games.RULES, games.THROW,
         core_chat.ABOUT_ME, core_chat.FORGET_ALL, core_chat.FORGET_LAST, core_chat.FORGET, core_chat.SWITCH_OFF, core_chat.SWITCH_ON, core_chat.BRAIN, core_chat.MY_NAME, core_chat.FORGET_NAME,
         core_chat.CORRECTED, banter.JOKE, banter.MORE, reading.SHELF, reading.OFFER, reading.FORGET_ALL,
         mimic.PARROT, mimic.MOUSE, mimic.CAN_YOU, mimic.PHRASES, mimic.AFTER_ME,
         curiosity.INTERESTS, curiosity.OPINIONS, curiosity.ASK_ME, curiosity.NO_QUESTIONS, curiosity.MORE_QUESTIONS,
         *lair.PATTERNS]
if games.chess_match:
    TAKEN += [getattr(games.chess_match, name) for name in ("RESIGN", "UNDO", "HINT", "DRAW", "NEW", "CLOSE", "WINNING")]

STARTS = ["On it!", "You got it!", "I've been waiting for this one.", "Oh, I know this one!", "Watch this!"]
EXAMPLE = "When I say movie time, turn the volume down and open Netflix"


class Problem(Exception):
    """A step that Digit can't do. The message is shown to the user."""


@dataclass
class Step:
    text: str       # What is saved
    label: str      # What Digit says it will do: "open Netflix in your browser"
    kind: str
    value: object = None


def _plain(text):
    return re.sub(r"\s+", " ", text.replace("’", "'").replace("‘", "'")).strip()


def _unquoted(text):
    return text.strip(" \"“”'")


def to_user(text):
    """"Stack my icons" as Digit says it: "stack your icons"."""
    swap = {"my": "your", "your": "my", "me": "you", "yourself": "myself", "myself": "yourself", "mine": "yours"}
    text = re.sub(r"\b(?:my|your|me|yourself|myself|mine)\b", lambda m: swap[m[0].lower()], text, flags=re.IGNORECASE)
    return text[:1].lower() + text[1:]


def phrase_key(phrase, pet_name="Digit"):
    """A phrase in a form that is the same however it is typed or heard."""
    text = commands._strip_politeness(_plain(phrase), pet_name).lower()
    words = re.findall(r"[^\W_]+", text.replace("'", ""))
    return "".join(str(WORDS[w]) if w in games.TENS or w in games.ONES else w for w in words)


def find_site(name):
    """Returns (what to call it, https address) for a well-known site or an address, or None."""
    name = re.sub(r"\s+dot\s+", ".", _unquoted(name), flags=re.IGNORECASE)
    known = re.sub(r"\+", " plus", name.lower())
    known = SITES.get(re.sub(r"\s+", " ", known).strip())
    if known: return NAMES.get(name.lower()) or " ".join(word[:1].upper() + word[1:] for word in name.split()), f"https://{known}"
    address = ADDRESS.fullmatch(name)
    if not address or FILE_NAME.fullmatch(name) and not address[1]: return None
    return address[2].lower() + address[3], f"{(address[1] or 'https://').lower()}{address[2].lower()}{address[3]}"


def _percent(match):
    number = match["n"].lower()
    return min(100, int(number) if number.isdigit() else WORDS[number])


def _change(match):
    if match["n"]: return _percent(match)
    return 10 if match["little"] else 40 if match["lot"] else 100 if match["all"] else 20


class Reader:
    """Turns sentences into steps, for the apps and the character that Digit has right now."""

    def __init__(self, pet_name, apps, can_move=lambda move: True, has_chess=True):
        self.pet_name, self.apps, self.can_move, self.has_chess = pet_name, apps, can_move, has_chess

    def read_step(self, text):
        """Returns a Step, or raises Problem."""
        text = _plain(text)
        said = STEP_START.sub("", commands._strip_politeness(text, self.pet_name)).strip(" ,.!?;:")
        if not said: raise Problem("I didn't get what I should do.")
        if len(said) > LONGEST_STEP or "{{" in said or "}}" in said: raise Problem("I can't do that in a trick.")
        step = lambda label, kind, value=None: Step(said, label, kind, value)

        if match := WAIT.fullmatch(said):
            if match["moment"]: seconds, label = 3, "wait a moment"
            else:
                number = int(match[1]) if match[1].isdigit() else commands.NUMBERS[match[1].lower()]
                unit = "minute" if match[2].lower().startswith("min") else "second"
                seconds, label = number * commands.UNITS[unit], f"wait {number} {unit}{'' if number == 1 else 's'}"
            if seconds > LONGEST_WAIT: raise Problem("I can only wait for up to 10 minutes in a trick. For longer, use a reminder.")
            return step(label, "wait", seconds)

        if SILENCE.fullmatch(said): return step("turn the volume all the way down", "volume to", 0)
        if match := SET_VOLUME.fullmatch(said): return step(f"set the volume to {_percent(match)}%", "volume to", _percent(match))
        for pattern, way, sign in ((QUIETER, "down", -1), (LOUDER, "up", 1)):
            if match := pattern.fullmatch(said):
                amount = _change(match)
                if amount >= 100: return step(f"turn the volume all the way {way}", "volume to", 0 if sign < 0 else 100)
                return step(f"turn the volume {way} by {amount}%", "volume by", sign * amount)

        task = pc_tasks.find(said, self.pet_name, self.apps)
        if task and task[0] in pc_tasks.RISKY: raise Problem(f"I need your yes each time before I {to_user(said)}, so it can't be part of a trick.")
        if task and task[0] in ("volume to", "volume by"):
            return step(f"set the volume to {task[1]}%" if task[0] == "volume to" else f"turn the volume {'up' if task[1] > 0 else 'down'} by {abs(task[1])}%", *task)
        if task: return step(pc_tasks.describe(*task), "pc", task)
        if pc_tasks.HAS_VOLUME and (music := pc_tasks.find_music(said, self.pet_name, short=False)): return step(pc_tasks.describe("music", music), "pc", ("music", music))
        command = commands.parse(said, self.pet_name, self.apps)
        if command: return self._command(step, said, command[0])
        if focus.is_start(said): return step("start a focus session" if said.lower() == "focus" else to_user(said), "focus")
        if match := MUSIC.fullmatch(said):
            return step("start the music" if match["go"] else "pause the music", "command", "{{MEDIA_PLAY_PAUSE}}")
        song = songs.understand(said, self.pet_name)
        if song and (song.kind in ("play", "pick", "mix") or song.kind.endswith(("favorite", "favorites"))) and song.kind != "favorite": return step(to_user(said), "song", song)
        if match := SEARCH.fullmatch(said): return step(f"google \"{match[1]}\"", "command", f"{{{{SEARCH: {match[1]}}}}}")
        if banter.JOKE.fullmatch(said.lower()): return step("tell you a joke", "joke")

        move = commands.find_move(said, self.pet_name)
        if move and move[0] != "screens":
            if not self.can_move(move[0]): raise Problem(f"I can't {to_user(said)} with the look I have now.")
            return step(to_user(said), "move", move)
        mischief = commands.find_mischief(said, self.pet_name)
        if mischief: return step(to_user(said), "mischief", mischief)
        game = games.find_request(said, self.pet_name)
        if game and game != "menu" and not game.startswith("unknown:") and (game != "chess" or self.has_chess):
            return step(to_user(said), "game", game)

        if match := SAY.fullmatch(said): return step(f"say \"{_unquoted(match[1])}\"", "say", _unquoted(match[1]))
        if match := CLOSE.fullmatch(said):
            if find_site(match[1]): raise Problem("I can open websites, but I can't close them.")
            raise Problem(f"I can only close your Trusted Apps, and \"{match[1]}\" isn't one. You can add it in Settings > Apps.")
        if match := OPEN.fullmatch(said):
            name = _unquoted(match[1])
            trusted = next((n for n in self.apps if n.strip().lower() == name.lower()), None)
            if trusted: return step(f"open {trusted}", "open app", trusted)
            if site := find_site(name): return step(f"open {site[0]} in your browser", "site", site[1])
            if FILE_NAME.fullmatch(name) or re.match(r"[a-z]:|\\|/|~", name, re.IGNORECASE): raise Problem("I don't open files or programs by their file name, only Trusted Apps and websites.")
            raise Problem(f"I don't know an app or website called \"{name}\". You can add an app in Settings > Apps, or give me a web address, like example.com.")
        if TIDY.match(said): raise Problem("Tidying needs your yes each time, so it can't be part of a trick.")
        raise Problem(f"I don't know how to {to_user(said)}.")

    def _command(self, step, said, token):
        """A step from what commands.parse() found."""
        name, _, value = token.strip("{}").partition(":")
        value = value.strip()
        if name == "OPEN_APP": return step(f"open {value}", "open app", value)
        if name == "CLOSE_APP": return step(f"close {value}", "close app", value)
        labels = {"MEDIA_PLAY_PAUSE": "pause the music" if re.match(r"pause|stop", said, re.IGNORECASE) else "start the music", "MEDIA_NEXT": "skip to the next song",
                  "MEDIA_PREV": "go back one song", "GO_TO_SLEEP": "go to sleep", "MUTE": "mute myself", "UNMUTE": "unmute myself",
                  "SEARCH": f"google \"{value}\"", "WEATHER": f"show the weather in {value}"}
        return step(labels.get(name) or to_user(said), "command", token)

    def read_steps(self, text):
        """Splits a sentence into steps. Returns (steps, problems), where problems are (what was asked, why not)."""
        quotes = []
        def hide(match):
            quotes.append(match[0])
            return f"\x01{len(quotes) - 1}\x01"
        show = lambda part: re.sub(r"\x01(\d+)\x01", lambda m: quotes[int(m[1])], part)
        text = re.sub(QUOTED, hide, _plain(text).replace("\x01", ""))
        text = STEP_START.sub("", text)
        parts, gaps, at = [], [], 0
        for gap in SEPARATOR.finditer(text):
            if gap.start() > at:
                parts.append(show(text[at:gap.start()]))
                gaps.append(gap[0])
            at = gap.end()
        if at < len(text): parts.append(show(text[at:]))
        if len(parts) > 4 * MOST_STEPS: return [], [(text[:40] + "...", "That's too much for one trick.")]

        # "Open Spotify and Discord": Discord belongs to "open" too
        verb = None
        for i, part in enumerate(parts):
            words = STEP_START.sub("", part)
            begins = re.match(r"(open|launch|start|close|quit)\b", words, re.IGNORECASE)
            if begins: verb = begins[1]
            elif ACTION.match(words): verb = None
            elif verb and isinstance(self._try(f"{verb} {words}"), Step): parts[i] = f"{verb} {words}"

        # The way to join the parts with the fewest problems, and then the most steps: "say one, two and three" is one step
        best = [(0, 0, [])]
        for end in range(1, len(parts) + 1):
            choices = []
            for start in range(max(0, end - 8), end):
                whole = parts[start] + "".join(gap + part for gap, part in zip(gaps[start:], parts[start + 1:end]))
                found = self._try(whole)
                if end - start > 1:
                    if not isinstance(found, Step): continue
                    if found.kind in ("say", "command", "focus", "song") and any(ACTION.match(STEP_START.sub("", part)) for part in parts[start + 1:end]): continue
                bad, count, chain = best[start]
                choices.append((bad + (not isinstance(found, Step)), count - 1, chain + [(whole, found)]))
            best.append(min(choices, key=lambda choice: choice[:2]))
        chain = best[-1][2]
        steps = [found for _, found in chain if isinstance(found, Step)]
        problems = [(whole, str(found)) for whole, found in chain if not isinstance(found, Step)]
        if len(steps) > MOST_STEPS:
            problems.append((steps[MOST_STEPS].text, f"A trick can have up to {MOST_STEPS} steps."))
            steps = steps[:MOST_STEPS]
        return steps, problems

    def _try(self, text):
        try: return self.read_step(text)
        except Problem as problem: return problem

    def phrase_problem(self, phrase):
        """Why this phrase can't start a trick, or ""."""
        words = commands._strip_politeness(_plain(phrase), self.pet_name)
        key = phrase_key(phrase, self.pet_name)
        if not re.search(r"[^\W\d_]", key) or len(key) < 3: return "That phrase is too short. I'd start it by accident."
        if len(phrase) > LONGEST_PHRASE: return "That phrase is too long to remember. A few words are best."
        name, apps = self.pet_name, self.apps
        taken = (commands.parse(words, name, apps) or commands.find_move(words, name) or commands.find_mischief(words, name, True) or commands.find_lookup(words, name) is not None or online_brain.find_question(words, name) is not None
                 or commands.asks_to_look(words, name) or pc_tasks.find(words, name, apps) or pc_tasks.find_music(words, name) or commands.find_tidy(words, name) is not None or assistant.understands(words, name) or songs.understand(words, name) or commands.asks_to_undo_tidy(words, name) or commands.describe_abilities(words, name)
                 or not (games.find_request(words, name) or "unknown:").startswith("unknown:") or any(pattern.fullmatch(words) for pattern in TAKEN))
        return f"\"{words}\" already means something to me, so a trick would get in its way. Pick another phrase." if taken else ""

    def split_teaching(self, text):
        """Finds the phrase and the steps in "movie time, dim the volume and open Netflix". Returns (phrase, steps, problems) or None."""
        text = text.strip()
        quoted = re.match(rf"{QUOTED}[\s,:.-]*(.*)", text, re.DOTALL)
        if quoted: return quoted[1].strip(), *self.read_steps(quoted[2])
        marks = [(m.start(), m.end()) for m in re.finditer(r"\s*[,:;]\s*|\s+then\s+|\s+(?=(?:you|please|i want you|i'd like you)\b)|\s+-+\s+|[.!]\s+", text, re.IGNORECASE)]
        gaps = [(m.start(), m.end()) for m in re.finditer(r"\s+", text)] # Speech recognition may leave out the comma
        first = None
        for places in (marks, gaps[:9]):
            for start, end in places:
                phrase = text[:start].strip(" ,.;:!?")
                if not phrase or not text[end:].strip(): continue
                steps, problems = self.read_steps(text[end:])
                if steps and not problems and (places is marks or not self.phrase_problem(phrase)): return phrase, steps, problems
                if places is marks and (first is None or steps and not first[1]): first = phrase, steps, problems
        return first


def join(parts):
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])}, and then {parts[-1]}" if len(parts) > 2 else f"{parts[0]}, and then {parts[1]}"


class Book:
    """The tricks, kept in tricks.json."""

    def __init__(self, save_json, path=FILE):
        self.save_json, self.path, self.tricks = save_json, path, []
        try:
            with open(path, encoding="utf-8") as f: data = json.load(f)
            for trick in data["tricks"]:
                steps = [s for s in trick["steps"] if isinstance(s, str)]
                if isinstance(trick["phrase"], str) and steps: self.tricks.append({"phrase": trick["phrase"], "steps": steps[:MOST_STEPS]})
        except FileNotFoundError: pass
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"Tricks Load Error: {e}")
            try: os.replace(path, f"{path}.broken") # Saving would replace it
            except OSError: pass

    def save(self):
        """Returns whether it worked."""
        try: self.save_json(self.path, {"tricks": self.tricks})
        except OSError as e:
            print(f"Tricks Save Error: {e}")
            return False
        return True

    def find(self, phrase, pet_name="Digit"):
        key = phrase_key(phrase, pet_name)
        return next((t for t in self.tricks if key and phrase_key(t["phrase"], pet_name) == key), None)

    def put(self, phrase, steps, pet_name="Digit", old=None):
        """Adds a trick, or replaces the one with that phrase (or old). Returns whether it was saved."""
        new = {"phrase": phrase, "steps": [s.text if isinstance(s, Step) else s for s in steps]}
        before = list(self.tricks)
        old = old or self.find(phrase, pet_name)
        if any(t is old for t in self.tricks): self.tricks = [new if t is old else t for t in self.tricks]
        else: self.tricks.append(new)
        if self.save(): return True
        self.tricks = before
        return False

    def remove(self, tricks):
        before = list(self.tricks)
        self.tricks = [t for t in self.tricks if not any(t is gone for gone in tricks)]
        if self.save(): return True
        self.tricks = before
        return False


class Tricks:
    """Teaching, changing and doing tricks. pet is the DesktopPet."""

    NEEDS_BODY = ("move", "mischief", "game")

    def __init__(self, pet, is_speaking, save_json):
        self.pet, self.is_speaking = pet, is_speaking
        self.book = Book(save_json)
        self.pending = None # What Digit asked: dict(kind=..., question=..., since=..., ...)
        self.steps, self.problems = [], [] # Of the trick that is running
        self.ready_at = self.patience = 0
        self.timer = QTimer(pet)
        self.timer.timeout.connect(self.tick)

    # --- Talking about tricks ---

    @property
    def pet_name(self): return self.pet.config.get("pet_name", "Digit")

    def reader(self):
        return Reader(self.pet_name, self.pet.config["apps_map"], self.can_move, bool(self.pet.chess))

    def can_move(self, move):
        """Whether the character has this move. Sprites and other characters may not."""
        kind = move.partition(":")[0]
        if kind == "teleport": return self.pet.has_effect("portal")
        if kind == "any": return self.pet.has_effect("moves")
        if kind == "look": return self.pet.has_effect("colors")
        if kind in ("hover", "fly", "headspin"): return self.pet.has_effect("moves") and kind in self.pet.body.effects["moves"]
        return True

    def ask(self, question, **pending):
        self.pending = dict(question=emotions.speakable(question) or question, since=time.monotonic(), **pending)
        return question, "happy"

    def forget(self):
        """The next "yes" is about something else."""
        self.pending = None

    def answer(self, text):
        """Returns (reply, emotion), or None if the message isn't about a trick. Give it only what the user said."""
        reply = self._answer(text)
        if reply:
            # A "yes" after this isn't about anything older
            chat = self.pet.chat_bubble
            chat.tidier.forget()
            chat.games.offer = chat.core_chat.pending = None
        return reply

    def _answer(self, text):
        pending, self.pending = self.pending, None
        history = self.pet.chat_bubble.chat_history
        if pending and (time.monotonic() - pending["since"] > PENDING_SECONDS or not history or history[-1]["content"] != pending["question"]): pending = None
        said = commands._strip_politeness(_plain(text), self.pet_name)
        if self.steps and STOP.fullmatch(said):
            self.stop()
            return "Okay, I stopped.", "neutral"
        teaching = TEACH.fullmatch(said) or TEACH_BACKWARDS.fullmatch(said)
        if pending and not teaching:
            reply = self._answer_pending(pending, text, said)
            if reply: return reply
        trick = self.book.find(text, self.pet_name)
        if trick: return self.start(trick)
        if teaching: return self._teach(said)
        return self._manage(said)

    def _answer_pending(self, pending, text, said):
        """The answer to Digit's own question."""
        plain = commands.clean_answer(text, self.pet_name)
        kind = pending["kind"]
        if kind == "phrase":
            if NO.fullmatch(plain): return "Okay, maybe later.", "neutral"
            phrase = said.strip(" ,.;:!?\"“”")
            problem = self.reader().phrase_problem(phrase)
            if problem: return self.ask(problem, kind="phrase")
            return self.ask(f"And what should I do when you say \"{phrase}\"?", kind="steps", phrase=phrase)
        if kind == "steps":
            if NO.fullmatch(plain): return "Okay, maybe later.", "neutral"
            steps, problems = self.reader().read_steps(said)
            if not steps and not any(ACTION.match(STEP_START.sub("", part)) for part, _ in problems): return None # Something else
            return self._confirm(pending["phrase"], steps, problems)
        if YES.fullmatch(plain):
            if kind == "learn":
                if not self.book.put(pending["phrase"], pending["steps"], self.pet_name, pending.get("old")): return "I couldn't write that down. Is the disk full?", "sad"
                return f"Learned it! Say \"{pending['phrase']}\" whenever you're ready.", "happy"
            if not self.book.remove(pending["tricks"]): return "I couldn't change my notes. Is the disk full?", "sad"
            return "Forgotten. What were we talking about?", "happy"
        if NO.fullmatch(plain): return ("Okay, I won't learn that.", "neutral") if kind == "learn" else ("Okay, I'll keep it.", "happy")
        # "No, open Hulu": the right steps
        other = NO_BUT.fullmatch(said)
        if kind == "learn" and other:
            steps, problems = self.reader().read_steps(other[1])
            if steps or problems and ACTION.match(STEP_START.sub("", other[1])): return self._confirm(pending["phrase"], steps, problems, pending.get("old"))
        return None

    def _teach(self, said):
        reader = self.reader()
        match = TEACH.fullmatch(said)
        if match:
            found = reader.split_teaching(match[1])
            if not found: return None
            phrase, steps, problems = found
        else:
            match = TEACH_BACKWARDS.fullmatch(said)
            phrase = match[2].strip(" ,.;:!?\"“”")
            steps, problems = reader.read_steps(match[1])
            if not steps: return None
        # "When I say I love you, I mean it" teaches nothing
        if not steps and not any(ACTION.match(STEP_START.sub("", part)) for part, _ in problems): return None
        return self._confirm(phrase, steps, problems)

    def _confirm(self, phrase, steps, problems, old=None):
        """Repeats what Digit understood. Nothing is learned before the user's yes."""
        phrase = commands._strip_politeness(phrase, self.pet_name).strip(" ,.;:!?\"“”")
        old = old or self.book.find(phrase, self.pet_name)
        reasons = " ".join(dict.fromkeys(why for _, why in problems))
        if not steps: return f"{reasons} So I can't learn that one yet.", "sad"
        if not (old and phrase_key(old["phrase"], self.pet_name) == phrase_key(phrase, self.pet_name)):
            problem = self.reader().phrase_problem(phrase)
            if problem: return problem, "neutral"
        if not old and len(self.book.tricks) >= MOST_TRICKS: return f"I already know {MOST_TRICKS} tricks. Tell me to forget one first.", "sad"
        does = join([step.label for step in steps])
        if problems: question = f"{reasons} The rest works. When you say \"{phrase}\", I {does}. Should I learn it like that?"
        else: question = f"So when you say \"{phrase}\", I {does}. Did I get that right?"
        if old: question = question.replace("Did I get that right?", "That replaces what I do now. Is that right?")
        return self.ask(question, kind="learn", phrase=phrase, steps=steps, old=old)

    def _manage(self, said):
        """Questions about tricks and changes to them."""
        find = lambda name: self.book.find(name, self.pet_name) or self.book.find(re.sub(r"^(?:the |my )?(?:trick )?|(?: trick)?$", "", name, flags=re.IGNORECASE), self.pet_name)
        if WANTS_TO_TEACH.fullmatch(said): return self.ask("Ooh, yes! What will you say to start it?", kind="phrase")
        if HOW_TO_TEACH.fullmatch(said): return f"Just tell me, like this: \"{EXAMPLE}.\" I can open apps and websites, change the volume and music, set reminders, say things and do my own moves.", "happy"
        if LIST.fullmatch(said):
            if not self.book.tricks: return f"You haven't taught me any yet. Try: \"{EXAMPLE}.\"", "happy"
            names = [f"\"{t['phrase']}\"" for t in self.book.tricks]
            some = names[:8] + ([f"{len(names) - 8} more"] if len(names) > 8 else [])
            listed = some[0] if len(some) == 1 else f"{', '.join(some[:-1])} and {some[-1]}"
            return f"You taught me {listed}. They're all in Settings > Tricks.", "happy"
        if FORGET_ALL.fullmatch(said):
            if not self.book.tricks: return "You haven't taught me any tricks yet.", "neutral"
            count = len(self.book.tricks)
            return self.ask(f"Really forget {'your trick' if count == 1 else f'all {count} tricks'}? I can't get them back.", kind="forget", tricks=list(self.book.tricks))
        match = RENAME.fullmatch(said)
        if match and (trick := find(match[1])):
            steps, problems = self._read(trick)
            other = self.book.find(match[2], self.pet_name)
            if other and other is not trick: return f"You already have a trick called \"{other['phrase']}\".", "neutral"
            return self._confirm(match[2], steps, problems, trick)
        match = ADD.fullmatch(said)
        if match and (trick := find(match[2])):
            more, problems = self.reader().read_steps(match[1])
            if not more: return " ".join(why for _, why in problems), "sad"
            steps, old_problems = self._read(trick)
            if len(steps) + len(more) > MOST_STEPS: return f"A trick can have up to {MOST_STEPS} steps.", "neutral"
            return self._confirm(trick["phrase"], steps + more, old_problems + problems, trick)
        match = TAKE_OUT.fullmatch(said)
        if match and (trick := find(match[2])):
            steps, problems = self._read(trick)
            wanted, _ = self.reader().read_steps(match[1])
            gone = {step.label for step in wanted} or {step.label for step in steps if match[1].lower() in step.text.lower()}
            left = [step for step in steps if step.label not in gone]
            if len(left) == len(steps): return f"That isn't in \"{trick['phrase']}\". It goes like this: I {join([s.label for s in steps]) if steps else 'do nothing'}.", "neutral"
            if not left: return f"Then nothing is left of it. Say \"forget {trick['phrase']}\" if you don't want it anymore.", "neutral"
            return self._confirm(trick["phrase"], left, problems, trick)
        match = CHANGE.fullmatch(said)
        if match and (trick := find(match[1])): return self._confirm(trick["phrase"], *self.reader().read_steps(match[2]), trick)
        match = FORGET.fullmatch(said)
        if match:
            if trick := find(match[2]): return self.ask(f"Should I forget \"{trick['phrase']}\"?", kind="forget", tricks=[trick])
            if match["trick"]: return f"I don't know a trick called \"{match[2]}\".", "neutral"
        match = ASK.fullmatch(said)
        if match and (trick := find(match[1])):
            steps, problems = self._read(trick)
            does = f"When you say \"{trick['phrase']}\", I {join([step.label for step in steps])}." if steps else ""
            return f"{does} {' '.join(why for _, why in problems)}".strip(), "happy"
        match = RUN.fullmatch(said)
        if match and (trick := find(match[1])): return self.start(trick)
        # "Open Netflix" works without a trick too
        match = OPEN.fullmatch(said)
        if match and not commands.parse(said, self.pet_name, self.pet.config["apps_map"]) and (site := find_site(match[1])):
            return (f"Opening {site[0]}!", "happy") if webbrowser.open(site[1]) else (f"I couldn't open {site[0]}.", "sad")
        return None

    def _read(self, trick):
        """The steps of a saved trick, and those that don't work anymore."""
        reader, steps, problems = self.reader(), [], []
        for text in trick["steps"]:
            try: steps.append(reader.read_step(text))
            except Problem as problem: problems.append((text, str(problem)))
        return steps, problems

    # --- Doing them ---

    def start(self, trick):
        """Starts a trick, and returns what to say first."""
        self.stop()
        self.steps, problems = self._read(trick)
        self.problems = [why for _, why in problems]
        self.pet.core.count("trick")
        if not self.steps:
            self.problems = []
            return " ".join(why for _, why in problems) or "There's nothing in that trick.", "sad"
        first = self.steps.pop(0) if self.steps[0].kind == "say" else None
        self._be_ready_in(0.7, speech=bool(first))
        self.timer.start(150)
        return (first.value, None) if first else (random.choice(STARTS), "happy")

    def stop(self):
        self.timer.stop()
        self.steps, self.problems = [], []

    def _be_ready_in(self, seconds, speech=False):
        self.ready_at, self.after_speech = time.monotonic() + seconds, speech
        self.patience = self.ready_at + 20

    def tick(self):
        """Does the next step once the one before is over."""
        now = time.monotonic()
        if now < self.ready_at: return
        step, pet = self.steps[0] if self.steps else None, self.pet
        if now < self.patience:
            if (self.after_speech or not step or step.kind in ("say", "joke", "game")) and self.is_speaking(): return
            if step and step.kind in self.NEEDS_BODY and (not pet.is_steady() or pet.walk_goal is not None or pet.route or pet.mischief.is_active or pet.weapons.is_active): return
        if not step:
            problems = list(dict.fromkeys(self.problems))
            self.stop()
            if problems: self._tell("One part didn't work. " + " ".join(problems) if len(problems) == 1 else "Some parts didn't work. " + " ".join(problems), "sad")
            return
        self.steps.pop(0)
        self._be_ready_in(0.6, speech=step.kind in ("say", "joke", "focus"))
        try: problem = self._do(step)
        except Exception as e: # One broken step shouldn't end the trick
            print(f"Trick Error in \"{step.text}\": {e}")
            problem = f"I couldn't {step.label}."
        if problem: self.problems.append(problem)

    def _tell(self, text, emotion=None):
        self.pet.chat_bubble.add_remark(text)
        self.pet.say(text, emotion)

    def _do(self, step):
        """Does one step. Returns what went wrong, or ""."""
        pet, kind, value = self.pet, step.kind, step.value
        if kind == "wait": self._be_ready_in(value)
        elif kind == "say": self._tell(value)
        elif kind == "joke":
            emotion, line = pet.banter.answer("tell me a joke", self.pet_name)
            self._tell(line, emotion)
        elif kind == "open app" or kind == "close app":
            try:
                if kind == "open app":
                    pet.core.count(f"app:{value}")
                    app_control.open_app(pet.config["apps_map"], value)
                else: app_control.close_app(pet.config["apps_map"], value)
            except app_control.AppError as e:
                if kind == "open app" or "running" not in str(e): return str(e) # Closed already is fine
            self._be_ready_in(1)
        elif kind == "site":
            if not webbrowser.open(value): return f"I couldn't {step.label}."
            self._be_ready_in(1)
        elif kind.startswith("volume"): return self._change_volume(kind, value)
        elif kind == "command": pet.execute_command(value)
        elif kind == "pc": # Never one of pc_tasks.RISKY
            self._be_ready_in(2)
            return pet.pc.do(*value, tell=self._tell)
        elif kind == "move":
            move, reply = value
            said = pet.answer_move(move, reply)
            fine = said == reply or move.startswith("arms:") and (move == "arms:away" or said in weapons.ROUTINES.get(move[5:], ())) or said in ("I'm already here!", "I'm already on it!")
            self._be_ready_in(1.5)
            return "" if fine else said
        elif kind == "focus":
            answer = pet.focus.answer(step.text)
            if not answer: return f"I couldn't {step.label}."
            self._tell(answer.text)
        elif kind == "song":
            pet.jukebox.do(value, tell=self._tell)
            self._be_ready_in(2)
        elif kind == "mischief":
            said = pet.answer_mischief(value)
            self._be_ready_in(1.5)
            return "" if value == "stop" or pet.mischief.is_active or pet.battle.is_active else said
        elif kind == "game":
            if value != "chess": pet.open_chat()
            pet.chat_bubble.handle_game_answer(pet.chat_bubble.games.start(value))
        return ""

    def _change_volume(self, kind, percent):
        if sys.platform == "linux":
            amount = f"{percent / 100}" if kind == "volume to" else f"{abs(percent) / 100}{'+' if percent > 0 else '-'}"
            try: subprocess.run(["playerctl", "volume", amount], check=True, timeout=3)
            except (OSError, subprocess.SubprocessError): return "I couldn't change the volume."
            return ""
        keys = self.pet.keyboard_controller
        if not keys: return "I couldn't change the volume."
        from pynput.keyboard import Key
        if kind == "volume to": # The keys only go up and down, so start from 0
            for _ in range(100 // TAP): keys.tap(Key.media_volume_down)
        for _ in range(round(abs(percent) / TAP)): keys.tap(Key.media_volume_up if percent > 0 else Key.media_volume_down)
        return ""
