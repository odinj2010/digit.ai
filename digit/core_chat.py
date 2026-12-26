"""Talking to Digit about what it knows: "what do you know about me", "remember that...", "forget that",
"no, that's wrong, it's..." and "stop saying buddy". No model is involved, so these always work.
It also notices how the user reacts to what Digit just said or did.
"""
import re
import threading
import time

import commands
import core
import persona

LIKED = re.compile(
    r"(?:(?:ha){2,}h?|(?:he){2,}h?|lo+l|lmf?ao|rofl|good one|nice(?: one)?|love (?:it|that|this)|i (?:really )?(?:love|like|liked|loved) (?:it|that|this|that one)|(?:that's|that was|you're|this is|so|very|pretty|really|that is) (?:so |really |pretty |very )*"
    r"(?:funny|hilarious|great|awesome|cool|cute|nice|good|amazing|brilliant|perfect|clever|sweet)|funny|hilarious|awesome|amazing|brilliant|perfect|cool|great|wow|well done|good (?:job|robot|bot|answer)|"
    r"(?:thanks|thank you)(?: (?:so much|a lot|that helps|that helped))?|exactly|that(?:'s| is)? (?:right|helpful)|that help(?:s|ed)|another(?: one)?|one more|do (?:it|that) again|again|more|\U0001F44D|\U0001F602|\U0001F923)(?:\b|$)", re.IGNORECASE)
DISLIKED = re.compile(
    r"(?:(?:that's|that was|it's|this is|that is|you're|so|very|really) (?:so |really |pretty |very |just )*(?:not (?:very |so |that |really )?(?:funny|good|nice|helpful|cool)|unfunny|boring|lame|annoying|terrible|awful|bad|cringe|stupid|dumb|rude|mean|useless)"
    r"|not (?:very |so |that |really )?(?:funny|helpful|cool|good)|boring|lame|cringe|ugh+|bo{2,}|meh|i (?:really )?(?:hate|don't like|do not like|didn't like|hated) (?:it|that|this|that one|your jokes?|when you)|"
    r"(?:please )?(?:stop|quit) (?:it|that|doing (?:that|this|it)|with the jokes)|don't do (?:that|this|it)(?: again)?|no more jokes?|enough|heard (?:that|it)(?: one)?(?: before)?|old joke|\U0001F44E|\U0001F644)(?:\b|$)", re.IGNORECASE)

ABOUT_ME = re.compile(
    r"(?:(?:so |and )?(?:what|which things|how much) (?:do|did|have) you (?:actually |really )?(?:know|remember|learn(?:ed|t)?|picked up)(?: (?:about|from) (?:me|us|our (?:chats|talks)))?(?: (?:so far|already|yet|lately|today))?"
    r"|what have you got on me|(?:tell|show) me (?:what|everything) you(?:'ve)? (?:know|learned|remember)(?: about me)?|do you know (?:anything|something|much) about me)", re.IGNORECASE)
ABOUT = re.compile(r"what (?:do|did) you (?:know|remember|learn) about (.+)", re.IGNORECASE)
REMEMBER = re.compile(r"(?:remember|don't forget|do not forget|make a note|note|keep in mind|you should know)(?: that|:|,) (.+)|(?:remember|don't forget) (?=(?:my|i|i'm|we|our)\b)(.+)", re.IGNORECASE)
FORGET_ALL = re.compile(r"(?:forget|delete|erase|wipe|clear) (?:everything|all|all of it|your (?:whole |entire )?(?:memory|memories|brain)|what you(?:'ve)? (?:know|learned|remember))(?: (?:that )?you(?:'ve)? (?:know|learned|remember))?(?: (?:about|of) me)?(?: (?:i|i've) (?:ever )?(?:said|told you))?", re.IGNORECASE)
FORGET_LAST = re.compile(r"(?:please )?(?:forget|don't remember|do not remember|delete) (?:that|this|what i (?:just )?said)(?: (?:again|part|one|please))?|don't keep that", re.IGNORECASE)
FORGET = re.compile(r"(?:forget|don't remember|do not remember|delete) (?:about |everything about |all about |what i said about |what you know about )(?:the )?(.+)|(?:forget|delete) (?:that|my) (.+)", re.IGNORECASE)
NOT_FORGET = re.compile(r"(?:it|that|this|him|her|them)$", re.IGNORECASE)
SWITCH_OFF = re.compile(r"(?:stop|quit|pause) (?:learning|remembering things)(?: (?:about|from) (?:me|us|our chats?))?|don't learn (?:from|about) (?:me|this|our chats?)|turn (?:off )?(?:your )?learning(?: off)?", re.IGNORECASE)
SWITCH_ON = re.compile(r"(?:start|resume|continue|keep) learning(?: (?:about|from) (?:me|us|our chats?))?(?: again)?|turn (?:on )?(?:your )?learning(?: on)|turn on (?:your )?learning|you can learn(?: again)?", re.IGNORECASE)
BRAIN = re.compile(r"(?:how(?:'s| is) your (?:brain|learning|training)(?: (?:doing|going|coming along))?|how smart are you(?: now)?|are you (?:still )?learning|what are you learning|(?:tell me|what) about your brain|what(?:'s| is) (?:core 01|your brain))", re.IGNORECASE)

# Corrections. A plain "no" often answers a question, so it needs more than that.
WRONG = r"(?:that's|that is|that was|you're|you are|you got (?:that|it)|it's|this is) (?:just |so |totally |completely |all |actually )*(?:wrong|incorrect|not (?:right|true|correct)|false|mistaken)(?: about (?:that|it))?|wrong(?: answer)?|not true|incorrect"
CORRECTED = re.compile(rf"(?:(?:no+|nope|nah|sorry|um|hey|actually|wait)[\s,.!]+)*(?:{WRONG})(?:[\s,.!;:-]+(?:(?:it|because|the (?:right |correct )?answer)(?:'s| is) )?(?P<right>.+))?", re.IGNORECASE)
CORRECTED_SOFTLY = re.compile(r"(?:no+|nope|nah|actually)[\s,.!]+(?:actually[\s,]+)?(?P<right>(?:it's|it is|it was|he's|he is|she's|she is|they're|they are|that's|there (?:are|is)|the (?:right |correct )?answer is|my [\w ]+ (?:is|are|was)|(?:i'm|i am) (?:an?|from|the|not an?|\d+)|i (?:live|work|have|like|love|hate|said|meant)|the [\w ]+ (?:is|was|are)) .+)", re.IGNORECASE)

WISH = re.compile(
    r"(?:please |hey |ok |okay |and |from now on,? |in (?:the )?future,? )*(?:(?:don't|do not|never|stop|quit) (?:ever )?(?:call(?:ing)? me|say(?:ing)?|us(?:e|ing) the word|mention(?:ing)?|talk(?:ing)? about|ask(?:ing)? me about|mak(?:e|ing) jokes about|jok(?:e|ing) about) .+"
    r"|(?:always|from now on) .+|(?:be|act|talk|speak|answer|reply) (?:more |less |a bit |a little )?(?:more |less )?(?:serious\w*|sarcastic\w*|funn\w+|cheek\w+|kind\w*|nice\w*|formal\w*|short\w*|brief\w*|sweet\w*|honest\w*|direct\w*|polite\w*|sassy|romantic\w*|silly|playful\w*|detailed|longer|slowly)(?: .*)?"
    r"|(?:keep|make) (?:your |the )?(?:answers|replies|sentences|it) (?:short\w*|long\w*|brief|simple\w*|funn\w+)(?: .*)?)", re.IGNORECASE)
BANNED = re.compile(r"(?:don't|do not|never|stop|quit) (?:ever )?(?:call(?:ing)? me|say(?:ing)?|us(?:e|ing) the word) (?:(?:a|an|the|the word) )?[\"']?(.+?)[\"']?(?: (?:anymore|any more|again|all the time|so much|so often|please|ever))*[.!]*$", re.IGNORECASE)

TEASES = re.compile(r"\b(toaster|microwave|fridge|vacuum(?: cleaner)?|roomba|blender|clippy|tin can|calculator)\b", re.IGNORECASE)
YES = re.compile(r"(?:yes|yeah|yep|yup|sure|do it|go ahead|please do|yes please|ok|okay|confirm)(?: .*)?", re.IGNORECASE)


def banned_words(wishes):
    """What the user doesn't want to hear or be called."""
    return [match[1].strip() for wish in wishes if (match := BANNED.search(wish["said"].replace("’", "'"))) and len(match[1].split()) <= 4 and match[1].lower() not in ("that", "it", "this")]


def without_banned(reply, banned):
    """The reply without those words, or without the sentences that need them."""
    for word in banned:
        reply = re.sub(rf"[\s,]*\b{re.escape(word)}\b(?=\s*[.!?,]|$)", "", reply, flags=re.IGNORECASE)
        reply = re.sub(rf"(^|[.!?]\s+){re.escape(word)}\b,?\s*", r"\1", reply, flags=re.IGNORECASE)
        reply = " ".join(s for s in persona.sentences(reply) if not re.search(rf"\b{re.escape(word)}\b", s, re.IGNORECASE))
    return " ".join(part[:1].upper() + part[1:] for part in persona.sentences(reply))


def as_fact(text):
    """"My car is a Honda" as "The user's car is a Honda". Rough: the review words things better."""
    text = text.strip().rstrip(".!").replace("’", "'")
    verbs = {"am": "is", "have": "has", "do": "does", "don't": "doesn't", "was": "was", "can": "can", "can't": "can't", "will": "will", "go": "goes"}
    def they(match):
        verb = match[2].lower()
        if verb in verbs: return f"{match[1]}the user {verbs[verb]}"
        if match[2].endswith("ed") or verb in ("got", "went", "met", "bought", "made", "said", "told", "moved", "would", "could", "should", "might", "never", "always", "really", "also"): return f"{match[1]}the user {match[2]}"
        return f"{match[1]}the user {match[2]}{'es' if re.search(r'(?:s|sh|ch|x|z)$', verb) else 's'}"
    text = re.sub(r"\bi'm\b", "the user is", text, flags=re.IGNORECASE)
    text = re.sub(r"\bi've\b", "the user has", text, flags=re.IGNORECASE)
    text = re.sub(r"(^|\W)(?:i|we) ([\w']+)", they, text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:my|mine|our)\b", "the user's", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:me|i|us|we)\b", "the user", text, flags=re.IGNORECASE)
    return text[:1].upper() + text[1:]


MY_NAME = re.compile(r"(?:do you (?:know|remember) (?:my name|who i am)|(?:so |hey )?(?:what's|what is|what was|whats|tell me|say) my name(?: again)?|who am i)", re.IGNORECASE)
FORGET_NAME = re.compile(r"(?:forget|delete|don't remember) (?:what )?my name(?: is)?", re.IGNORECASE)
NO_NAME = re.compile(r"(?:no|nope|nah|why|secret|not telling|none of your business|i (?:won't|don't want to|'d rather not)|i'd rather not|guess|never ?mind|skip)\b.*", re.IGNORECASE)


class CoreChat:
    """Answers with (text, emotion), or None if the message is about something else."""

    PENDING_SECONDS = 300

    def __init__(self, memory, chat_history, set_learning, user_name, set_user_name):
        self.memory, self.core = memory, memory.core
        self.chat_history = chat_history # A function, because the list is replaced now and then
        self.set_learning, self.user_name, self.set_user_name = set_learning, user_name, set_user_name # Functions
        self.pending = None # (what Digit waits for, details, since when)

    def _said_last(self, role, skip=0):
        said = [m["content"] for m in self.chat_history() if m["role"] == role]
        return said[-1 - skip] if len(said) > skip else ""

    def react(self, text, pet_name):
        """Notices whether the user liked what Digit just said or did. Never answers."""
        self.core.heard()
        if not self.core.last_shown: return
        text = re.sub(rf"[\s,]*\b{re.escape(pet_name)}\b", "", text.replace("’", "'"), flags=re.IGNORECASE)
        text = re.sub(r"^(?:oh|ok|okay|wow|hey|well|no|yes|yeah|aw+|omg|haha)[\s,.!]+(?=\w)", "", text.strip(), flags=re.IGNORECASE)
        if len(text.split()) > 9: return
        if DISLIKED.match(text) or CORRECTED.fullmatch(text): self.core.reacted(False)
        elif LIKED.match(text): self.core.reacted(True)
        elif self.core.last_shown[0] == "remark" and len(text.split()) > 1: self.core.reacted(True, self.core.HINT) # Worth an answer

    def answer(self, text, pet_name, last_reply_kind=""):
        """For clear requests about what Digit knows, and corrections."""
        is_question = text.rstrip().endswith("?") # The next line drops it
        original = text
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        if self.pending:
            waits_for, details, since = self.pending
            self.pending = None
            if time.time() - since < self.PENDING_SECONDS:
                if waits_for == "name":
                    name = persona.read_name_answer(original, pet_name)
                    if name: return self.hear_name(name, original)
                    if NO_NAME.fullmatch(text) and not is_question: return "A secret! Fine. You can tell me any time.", "happy"
                if waits_for == "forget all": return self.forget_everything() if YES.fullmatch(text) else ("Phew. Then I keep it all.", "relaxed")
                if waits_for == "forget": return self.forget(*details) if YES.fullmatch(text) else ("Okay, I keep it.", "relaxed")
                if waits_for == "right" and not is_question and not re.match(r"(?:never ?mind|forget it|i don't know|no idea|nothing|whatever|no)\b", text, re.IGNORECASE):
                    return self.correct(details, text)

        name = persona.find_user_name(re.sub(r"^\s*(?:please )?(?:remember|note|don't forget)(?: that)? ", "", original, flags=re.IGNORECASE), pet_name)
        if name: return self.hear_name(name, original)
        if MY_NAME.fullmatch(text):
            if self.user_name(): return f"You're {self.user_name()}. I'd never forget that.", "happy"
            return self.ask_name("I don't know yet. What's your name?")
        if FORGET_NAME.fullmatch(text):
            self.set_user_name("")
            return "Forgotten. From now on, you're my mystery human.", "relaxed"
        if ABOUT_ME.fullmatch(text): return self.tell(None)
        if BRAIN.fullmatch(text): return self.describe_brain()
        if SWITCH_OFF.fullmatch(text): return self.switch(False)
        if SWITCH_ON.fullmatch(text): return self.switch(True)
        if FORGET_ALL.fullmatch(text):
            self.pending = ("forget all", None, time.time())
            return "Everything I ever learned about you? That can't be undone. Say yes and I'll do it.", "sad"
        if FORGET_LAST.fullmatch(text): return self.forget_last()
        forget = FORGET.fullmatch(text)
        if forget and not NOT_FORGET.match(forget[1] or forget[2]): return self.offer_to_forget(forget[1] or forget[2])
        about = ABOUT.fullmatch(text)
        if about and (re.match(r"my\b", about[1], re.IGNORECASE) or any(self.core.about(about[1]))): return self.tell(about[1]) # Not "about dinosaurs"
        remember = REMEMBER.fullmatch(text)
        if remember and not is_question: return self.remember(remember[1] or remember[2])

        if last_reply_kind == "reply" and not is_question: # Only what the model said can be wrong
            corrected = CORRECTED.fullmatch(text)
            softly = None if corrected or self._said_last("assistant").rstrip().endswith("?") else CORRECTED_SOFTLY.fullmatch(text)
            asked = self._said_last("user")
            if corrected and asked:
                if corrected["right"]: return self.correct(asked, corrected["right"])
                if not self.core.learning: return None
                self.pending = ("right", asked, time.time())
                return "Oops. What's right, then? I'll remember it.", "surprised"
            if softly and asked: return self.correct(asked, softly["right"])
        return None

    def answer_wish(self, text, pet_name):
        """For how the user wants Digit to be, such as "stop calling me buddy". Asked last, as other features know some of these words."""
        is_question = text.rstrip().endswith("?")
        text = commands._strip_politeness(text.replace("’", "'"), pet_name)
        if not self.core.learning or not WISH.fullmatch(text) or is_question and not re.match(r"(?:be|act|talk|speak|keep|make)\b", text, re.IGNORECASE) or len(text.split()) > 25 or core.is_private(text): return None
        self._learn(text[:1].upper() + text[1:], text, "wish")
        return "Got it. I'll stick to that.", "happy"

    def _learn(self, fact, said, by):
        """In the background, because comparing it with other facts loads the text model."""
        threading.Thread(target=self.core.learn_fact, args=(fact, said), kwargs={"by": by}, daemon=True).start()

    # --- The user's name ---

    def hear_name(self, name, text):
        """Keeps the name. Returns None if the message says more than that, which the model then answers."""
        is_all = len(text.split()) <= len(name.split()) + 6 and not re.search(r"\b(?:and|but|because)\b", text, re.IGNORECASE)
        if not self.core.learning:
            return (f"Hi {name}! My learning is off, so I can't keep that. You can set your name in Settings, under Personality.", "happy") if is_all else None
        known = self.user_name()
        self.set_user_name(name)
        if not is_all: return None
        if name == known: return f"I know, {name}. It's the first thing I'd save in a fire.", "happy"
        return (f"Got it, {name} it is." if known else f"Nice to meet you, {name}! I'll remember that."), "happy"

    def ask_name(self, question, emotion="surprised"):
        if self.core.learning: self.pending = ("name", None, time.time())
        return question, emotion

    def drop_name(self, everywhere):
        """Takes messages with an old name out of this chat, and out of the old messages too if the name must be forgotten."""
        def tells_name(text): return bool(persona.find_user_name(text) or persona.read_name_answer(text) and len(text.split()) == 1)
        history = self.chat_history()
        for i in reversed([i for i, m in enumerate(history) if m["role"] == "user" and tells_name(m["content"])]): del history[i]
        if everywhere: self.memory.forget(lambda text: bool(persona.find_user_name(text)))

    # --- What it does ---

    def correct(self, asked, right):
        about_user = re.search(r"\b(?:my|i|i'm|i am|our|we)\b", right, re.IGNORECASE)
        if not self.core.learning: return None
        if about_user: return self.remember(right)
        if not self.core.learn_fix(asked, right): return None
        return f"Thanks, I got that wrong. I'll remember: {right.rstrip('.!')}.", "surprised"

    def remember(self, what):
        if not self.core.learning: return "My learning is off, so I can't keep that. Say \"start learning\" to turn it on.", "sad"
        if core.is_private(what): return "That looks like something private, such as a password or a long number. I'd rather not keep it.", "surprised"
        self._learn(as_fact(what), what, "you")
        return "Got it. That goes straight into my brain.", "happy"

    def tell(self, topic):
        if topic:
            facts, fixes = self.core.about(topic)
            if not facts:
                with self.core.lock: facts = [f for f in self.core.facts if core.fits_topic(topic, f)]
            if not facts and not fixes: return f"I don't know anything about {self._mine(topic)} yet.", "neutral"
            lines = [core.to_user(f["text"]) for f in facts[:5]] + [f"You told me: {f['right']}" for f in fixes[:2]]
        else:
            with self.core.lock: facts = [f for f in self.core.facts if f["kind"] != "wish" and not core.is_over(f)]
            if not facts and self.user_name(): return f"I know your name: {self.user_name()}. The rest I learn from our chats while I sleep.", "happy"
            if not facts:
                waiting = "I go over our chats while I sleep, so ask me again after a nap." if self.core.learning else "My learning is off."
                return f"Not much yet. {waiting}", "neutral"
            facts = sorted(facts, key=lambda f: (f["times"], f["when"]), reverse=True)
            lines = [core.to_user(f["text"]) for f in facts[:5]] + self.core.habits()[:1]
            if self.user_name(): lines.insert(0, f"You're {self.user_name()}")
        lines = [line.rstrip(".") + "." for line in lines]
        rest = len(facts) - 5
        if rest > 0: lines.append(f"And {rest} more thing{'' if rest == 1 else 's'}, all in Settings, under {core.NAME}.")
        return " ".join(lines), "happy"

    @staticmethod
    def _mine(topic):
        return re.sub(r"\bmy\b", "your", topic, flags=re.IGNORECASE).rstrip("?.! ")

    def describe_brain(self):
        with self.core.lock: facts, fixes, reactions = len(self.core.facts), len(self.core.fixes), len(self.core.taste.reactions)
        def number(n, thing): return f"{n} {thing}{'' if n == 1 else 's'}"
        text = f"{core.NAME} is my own brain. So far it knows {number(facts, 'thing')} about you, {number(fixes, 'correction')} and {number(reactions, 'reaction')} to my jokes and answers."
        return text + (" It gets better while I sleep." if self.core.learning else " Learning is off right now."), "happy"

    def switch(self, on):
        self.set_learning(on)
        return ("Learning is on. I'm all ears. Well, one microphone.", "happy") if on else ("Okay, I stop learning. I keep what I already know, unless you tell me to forget it.", "neutral")

    def forget_last(self):
        said = self._said_last("user")
        if not said: return "There's nothing to forget yet.", "neutral"
        with self.core.lock:
            facts = [f for f in self.core.facts if f["said"] and (f["said"] == said or f["said"] in said)]
            fixes = [f for f in self.core.fixes if f["right"] in said]
        self._drop(facts, fixes, lambda text: text == said)
        return "Forgotten. What were we talking about?", "relaxed"

    def offer_to_forget(self, topic):
        topic = topic.rstrip("?.! ")
        facts, fixes = self.core.about(topic)
        words = core.content_words(topic)
        if not words: return None
        count = len(facts) + len(fixes) + len(self.core.diary.about(topic))
        if count > 3:
            self.pending = ("forget", (topic, facts, fixes), time.time())
            return f"That's {count} things about {self._mine(topic)}. Forget them all? Say yes and they're gone.", "surprised"
        return self.forget(topic, facts, fixes)

    def forget(self, topic, facts, fixes):
        words = core.content_words(topic)
        gone = self._drop(facts, fixes, lambda text: all(any(core._same_word(word, other) for other in core.content_words(text)) for word in words))
        moments = self.core.diary.about(topic)
        self.core.diary.delete(moments)
        gone += len(moments)
        if not gone: return f"I don't know anything about {self._mine(topic)}, so that was easy.", "neutral"
        return f"Done. I forgot what I knew about {self._mine(topic)}.", "relaxed"

    def _drop(self, facts, fixes, is_gone):
        """Also out of the old messages and this chat, or Digit would learn it again."""
        sources = {f["said"] for f in facts if f["said"]}
        self.core.forget(facts, fixes)
        gone = self.memory.forget(lambda text: text in sources or is_gone(text))
        history = self.chat_history()
        dropped = [i for i, m in enumerate(history) if m["role"] == "user" and (m["content"] in sources or is_gone(m["content"]))]
        for i in reversed(dropped):
            del history[i:i + 2 if i + 1 < len(history) and history[i + 1]["role"] == "assistant" else i + 1] # With the answer, which may repeat it
        return len(facts) + len(fixes) + gone + len(dropped)

    def forget_everything(self):
        self.core.forget_everything()
        self.memory.forget(lambda text: True)
        self.chat_history().clear()
        self.set_user_name("")
        return self.ask_name("All gone. Hi, I'm new here. Who are you?")

    def count_tease(self, text):
        """A running joke: Digit keeps count of what it gets called. Returns a line to add, or ""."""
        tease = TEASES.search(text)
        if not tease: return ""
        count = self.core.count(f"tease:{tease[1].lower()}")
        self.core.save()
        return f" That's {tease[1].lower()} number {count}. Yes, I keep count." if count == 3 or count and count % 5 == 0 else ""
