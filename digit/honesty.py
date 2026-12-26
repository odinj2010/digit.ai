"""Keeps the chat model from claiming things that aren't true about what Digit does.

A real request is understood before the model is asked, so when the model answers, nothing is
happening. Small models still write "Opening YouTube now!" or "I can't play music". Such
sentences are taken out here, and Digit says what to ask for instead.
"""
import re

import persona

# What the user seems to want, what Digit says instead, and the words of a claim or denial about it
HINTS = [
    (r"(?:writ\w*|wrote|mak\w*|made|creat\w*|cod(?:e|ed|ing)|build\w*|built|run\w*|fix\w*|sav\w*)\b.*\b(?:scripts?|programs?|python|code|\w*\.py|files?)|scripts?|python|coding|hello world", "I haven't written anything yet. Say \"write a program that\" and what it should do, and I'll really write it and try it out."),
    (r"volume|louder|quieter|softer|loudness|(?:un-?)?mute", "I didn't touch the volume. Say \"turn it up 20%\", \"a bit quieter\" or \"set the volume to 50\"."),
    (r"(?:chang\w*|switch\w*|skip\w*|swap\w*|next|previous|paus\w*|resum\w*|stop\w*)\b.*\b(?:songs?|music|tracks?|tunes?|playlist)", "I didn't change what's playing. Say \"next song\", \"pause the music\", or \"play\" and a song's name."),
    (r"wi-?fi|bluetooth|airplane mode|night light", "I didn't change that. Say \"open bluetooth settings\" or \"open wifi settings\", and I'll bring you there."),
    (r"(?:shut|turn|power|switch|restart|reboot|log)\b.*\b(?:computer|laptop|pc|windows)", "I haven't done that. Say \"shut down the computer\" or \"restart the computer\", and I'll ask once more. If you mean me, say \"shut yourself down\"."),
    (r"recycle ?bin|trash|bin", "I haven't touched it. Say \"empty my recycle bin\", and I'll tell you what's in it first."),
    (r"brightness|brighter|darker|dim", "I didn't change the brightness. Say \"set the brightness to 50\"."),
    (r"screenshots?|screen ?shots?", "I didn't take one. Say \"take a screenshot\"."),
    (r"lock|sleep", "I didn't do that to your computer. Say \"lock my computer\" or \"put the computer to sleep\"."),
    (r"delet\w*|eras\w*|uninstall\w*", "I didn't delete anything, and I don't delete files. I can empty your recycle bin, if you say \"empty my recycle bin\"."),
    (r"space|drives?|disk", "I haven't checked. Ask \"how full is my drive\", or say \"free up some space\"."),
    (r"youtube|video", "I didn't open anything yet. Say \"play\", the song's name and \"on YouTube\", and I will."),
    (r"danc\w*|boogie", "I haven't started dancing. Say \"dance\" while music plays, and I'm on it."),
    (r"play|songs?|music|track|listen|band|album|tune", "Nothing is playing because of me yet. Say \"play\" and the song's name, or \"pick a song\"."),
    (r"screen|monitor|see", "I'm not looking right now. Say \"look at my screen\", and I will."),
    (r"remind\w*|timer|alarm", "I didn't set anything yet. Say it like \"remind me to stretch in 10 minutes\"."),
    (r"weather|temperature|forecast|rain", "I haven't checked. Ask \"what's the weather\" and I'll look outside for you."),
    (r"look (?:\w+ )?up|search|google|online|internet|website|find", "I haven't looked anything up. Say \"look up\" and the topic, and I will."),
    (r"list|to-?do", "I didn't write that down. Say \"add milk to my list\", with your own milk."),
    (r"copy(?:ing)? you|mimic\w*|imitat\w+", "Say \"copy my mouse\", and I'll really move like you do."),
    (r"read|books?|documents?|pdfs?|novels?", "I haven't read anything just now. Drop a book or a document on me, and I will."),
    (r"photo|picture|pose|selfie", "No picture yet. Say \"take a photo\", and I'll pose."),
    (r"open|launch|start|close|quit|browser|app|program", "I didn't open or close anything. Say \"open\" and the app's name. I only know the apps in my settings."),
    (r"volume|louder|quieter|mute", "I didn't touch the volume. Say \"volume up\" or \"volume down\"."),
]
NOTHING = "I haven't done anything yet, and I'm not sure I can. Ask \"what can you do\", and I'll tell you what works."

THINGS = (r"(?:youtube|browser|spotify|music|media|player|songs?|track|video|playlist|apps?|calculator|notepad|website|page|tab|window|folder|files?|search|google|online|internet|web|"
          r"screen|weather|forecast|timer|alarm|reminder|volume|list|photo|picture|it|that|this|them|one|\"[^\"]+\"|'[^']+')")
DOING = r"(?:open|launch|start|clos|play|search|look|pull|queu|load|check|turn|set|put|add|hop|switch|scan|record|send|download|order|book|install|find|brows|navigat|bring|fir)"
DO = r"(?:open|launch|start|close|play|search|look|pull|queue|load|check|turn|set|put|add|hop|switch|scan|record|send|download|order|book|install|find|browse|navigate|bring|fire|go|get|remind|show|jump|dance|do|handle)"
SOFT = r"(?:just |right |quickly |also |now |gladly |happily |go ahead and |go and |try to |be )*"
# "I'll look forward to it" and "I'll play along" promise nothing
NOT_DOING = re.compile(r"\b(?:looking|look) (?:forward|like|good|great|up to|after)|\bplay(?:ing)? (?:along|it cool|dumb|fair|with (?:you|words|my))|\bcheck(?:ing)? in\b|\bopen(?:ing)? up to\b|\b(?:when|once|until|unless|if) you (?:ask|say|want|like|let|tell me to)\b|^looking at\b|\b(?:chang|switch|mov)\w* (?:my|your|the|our) (?:mind|subject|topic|tune|mood)\b|\bput(?:ting)? up with|\bfind(?:ing)? (?:it|that|this) (?:funny|hard|cute|odd|weird|strange)|\bget(?:ting)? it\b|\bstart(?:ing)? to (?:think|like|feel|wonder|worry)", re.IGNORECASE)
OPENER = r"(?:(?:okay|ok|alright|sure|yes|yeah|yep|got it|you got it|done|great|well|oh|fine|no problem|of course|on it|right)(?: thing)?(?:,? \w+)?[\s,.!:-]+)*"
CLAIM = re.compile(
    rf"^{OPENER}(?:now |just )?{DOING}\w*ing\b.*\b(?:now|for you|{THINGS})\b"                    # "Okay, opening browser to YouTube now!"
    rf"|^{OPENER}(?:heading|going) (?:over )?to (?:the |your )?(?:youtube|browser|spotify|website|page|google|web|internet)\b" # "Going to YouTube now"
    rf"|^{OPENER}{DOING}\w*ing (?:up )?(?:now|away)\b"                                            # "Looking now!"
    rf"|\bI(?:'m| am) {SOFT}{DOING}\w*ing\b[^.!?]*\b{THINGS}(?!\w)"                                # "I'm opening it"
    rf"|\b(?:I'll|I will|let me|I'm going to|I'm gonna) {SOFT}{DO}\b[^.!?]*(?<!\w){THINGS}(?!\w)"   # "I'll hop onto that screen"
    rf"|\bI(?:'ve| have)? (?:just |already )?(?:opened|launched|started|closed|played|queued|searched|looked (?:it )?up|set|added|turned|sent|ordered|installed|downloaded|put)\b[^.!?]*(?<!\w){THINGS}(?!\w)"
    # "I'm switching to something edgier for you", "Changing the song now", "I turned up the volume"
    rf"|(?:^{OPENER}(?:now |just )?|\b(?:I|I'm|I am|I've|I have|I'll|I will|let me) {SOFT})(?:switch|chang|skip|swap|rais|lower|increas|decreas|reduc|boost|crank|mut|unmut|paus|resum|adjust|mov)\w*\b[^.!?]*\b(?:to (?:something|the next|another|a (?:new|different|better))|songs?|music|tracks?|tunes?|playlist|volume|sound|audio|brightness|wallpaper|windows?|tabs?|for you)\b"
    r"|\b(?:now you can|you can now|you should(?: be able to)? now|you should be able to|you should) (?:hear|see) (?:me|it|this|that|everything|the \w+)\b|\b(?:hear|see) (?:me|it) (?:better|louder|clearly|fine|again) now\b"
    r"|^(?:(?:it|that|this|everything|the (?:volume|sound|music|screen|brightness))(?:'s| is| should be) )?(?:now )?(?:a (?:bit|little|lot) )?(?:much )?(?:louder|quieter|softer|brighter|darker|muted|unmuted|paused|turned (?:up|down))(?: now| for you)?[.!]*$"
    r"|\b(?:the )?(?:volume|sound|brightness) (?:is|has been|was)(?: now| just)? (?:up|down|higher|lower|raised|lowered|increased|at \d+)"
    # "I'll make a little file for you", "Let's run this tiny script right here"
    rf"|\b(?:I'll|I will|let me|let's|I'm going to|I'm gonna|I(?:'m| am)?|I(?:'ve| have)?) {SOFT}(?:try to |already )*(?:write|writing|wrote|written|make|making|made(?! of)|create|creating|created|code|coding|coded|build|building|built|save|saving|saved|run|running|ran|fix|fixing|fixed|put|putting)\b[^.!?]*(?:\b(?:scripts?|programs?|python|code|files?|documents?)\b|\.py\b)"
    rf"|\b(?:I'll|I will|let me|I'm going to) {SOFT}(?:try to )?(?:fix|repair|redo) (?:it|that|this)\b"
    r"|^(?:on it|done|coming right up|right away)\b[.!]*$", re.IGNORECASE)
# "I've emptied your recycle bin" or "Locking your computer now!"
PC_CLAIM = re.compile(
    rf"(?:^{OPENER}|\bI(?:'m| am|'ve| have|'ll| will| just)? {SOFT}(?:already )?|\blet me )(?:empt(?:y|ied|ying)|delet(?:e|ed|ing)|eras(?:e|ed|ing)|clear(?:ed|ing)?|lock(?:ed|ing)?|restart(?:ed|ing)?|shut(?:ting)?(?: down)?|dimm?(?:ed|ing)?|minimi[sz](?:e|ed|ing))\b"
    r"[^.!?]*\b(?:recycle bin|trash|bin|computer|laptop|pc|windows?|screen|files?|brightness|drive|disk)\b|\b(?:recycle bin|trash|bin) is (?:now )?(?:empty|clean|gone)\b|\bI(?:'ve| have|'m| am)? (?:just |already |now )?(?:empt(?:ied|ying)|delet(?:ed|ing)|eras(?:ed|ing)) (?:it|them|that|those|everything|all)\b", re.IGNORECASE)
# Digit can do all of these
DENIAL = re.compile(
    r"\bI (?:can't|cannot|can not|don't have the ability to|am not able to|am unable to)\b (?:actually |really |directly |just )*"
    r"(?:play (?:any )?(?:audio|music|songs?|it|that|this|sound|games?)|dance|see (?:the beat|your screen|the screen|what's on)|look at (?:your|the) screen|open (?:apps?|programs?|your browser|the browser)|"
    r"set (?:a )?(?:timers?|reminders?|alarms?)|empty (?:your|the) (?:recycle bin|trash|bin)|(?:lock|restart|shut down) (?:your|the) (?:computer|laptop|pc)|(?:change|adjust|control|set) (?:your|the) (?:volume|brightness)|take (?:a )?screenshots?|(?:write|run|create|make) (?:any |a |real |python )*(?:code|programs?|scripts?)|look (?:things|it|that|stuff|anything) up|search (?:the web|online)|take (?:a )?(?:photos?|pictures?)|fly|hover|teleport|hear (?:the )?music|check the weather)\b"
    r"|\bis a bad idea because I can't\b", re.IGNORECASE)
WANTS = re.compile(
    r"^(?:(?:well|no|yes|yeah|ok|okay|but|so|and|hey|please|digit|now|then|sure|i mean|just)[\s,.!]+)*(?:please |just )*"
    r"(?:(?:can|could|will|would) you\b|i (?:want|need|would like|mean i want)\b|i'd like\b|open|play|start|launch|close|look|search|find|show|put|turn|set|remind|add|go to|take|check|dance|empty|delete|erase|clear|lock|unlock|dim|brighten|shut|restart|reboot|minimize|free up|stop|record|send|change|switch|skip|swap|raise|lower|increase|decrease|reduce|boost|crank|pump|make|bring|mute|un-?mute|silence|pause|un-?pause|resume|next|previous|maximi[sz]e|connect|disconnect|print|copy|paste|rename|move|save|scroll|update|enable|disable|activate|eject|hide|quit|order|book|download|install|give me|get me)\b", re.IGNORECASE)
# Only a command can do these, so whatever the model answers, it hasn't happened
ACTION = re.compile(rf"\b(?:open|launch|start|close|play|queue|download|install)\b[^.!?]*(?<!\w)(?:(?!that\b|this\b|them\b|one\b){THINGS})(?!\w)", re.IGNORECASE)
PC_ACTION = re.compile(r"\b(?:empty|delete|erase|clear|lock|restart|reboot|shut|turn off|switch off|minimi[sz]e|dim|uninstall)\b[^.!?]*\b(?:recycle bin|trash|bin|computer|laptop|pc|windows|files?|folders?|screen|apps?|programs?)\b", re.IGNORECASE)
# The same for everything else on the computer. "Change the subject" and "I want to print money" are only talk
OTHER_ACTION = re.compile(
    r"^(?:(?:well|no|yes|yeah|ok|okay|but|so|and|hey|please|digit|now|then|sure|just|alright)[\s,.!]+)*(?:(?:can|could|will|would) you (?:please |just |maybe |also )*|i (?:want|need) you to |i'd like you to )?(?:please |just |go ahead and )*"
    r"(?:(?:change|switch|skip|swap|raise|lower|increase|decrease|reduce|boost|crank|pump|turn|make|bring|mute|un-?mute|silence|pause|un-?pause|resume|stop|set|adjust|minimi[sz]e|maximi[sz]e|connect|disconnect|print|copy|paste|rename|move|save|scroll|update|enable|disable|activate|eject|hide|quit|close|open|send|put|take)\b[^.!?]*"
    r"\b(?:songs?|music|tracks?|tunes?|playlists?|volume|sounds?|audio|speakers?|headphones?|louder|quieter|softer|brighter|darker|brightness|(?:my|the|this) (?:screen|display|monitor|computer|laptop|pc|mouse|keyboard|cursor|printer|browser)|wi-?fi|bluetooth|airplane mode|night light|dark mode|light mode|wallpaper|(?:desktop )?background|resolution|"
    r"windows?|tabs?|apps?|programs?|files?|folders?|documents?|e-?mails?|usb|screenshots?|clipboard)\b"
    r"|(?:call|text|e-?mail|message) (?:my|the)\b|(?:next|previous) (?:song|track|tune)\b)", re.IGNORECASE)
# Small models make up bands, songs and playlists
SONG_FACTS = re.compile(r"\b(?:do|have) you (?:know|like|heard(?: of)?) (?:the |this |that |a |any )?(?:song|band|singer|album|track)s?\b|\bwhat (?:other |kind of |kinds of )?(?:songs?|music|tunes) (?:have you got|do you (?:have|know)|can you play)", re.IGNORECASE)
SONGS = "I don't know much about songs, so I won't make something up. Say \"play\" and the song's name, and I'll look for it. Or say \"pick a song\"."


def _hint(words):
    return next((hint for pattern, hint in HINTS if re.search(rf"\b(?:{pattern})\b", words, re.IGNORECASE)), None)


def is_false(sentence):
    """True if the sentence claims that something happens, or denies what Digit can do."""
    sentence = sentence.replace("’", "'").strip()
    return bool(DENIAL.search(sentence) or PC_CLAIM.search(sentence) or CLAIM.search(sentence) and not NOT_DOING.search(sentence))


# "Did you make it?" and "you never created that file"
MADE = r"(?:do|done|did|make|made|create|created|write|wrote|written|save|saved|finish|finished|run|ran|open|opened|send|sent|put|fix|fixed|start|started|set|add|added|move|moved|play|played|delete|deleted)"
THAT = r"(?:it|that|this|them|anything|(?:the|that|this|my|a) (?:\w+ ){0,3}(?:file|script|program|app|game|list|folder|note|reminder|timer|song|page|window|picture))"
CAUGHT = re.compile(rf"(?:(?:so|but|well|wait|hey|ok|okay|and|no)[\s,]+)*(?:did you (?:really |actually |even |already )?{MADE} {THAT}(?: (?:yet|already|or not|for me))?|have you (?:really |actually |already )?{MADE} {THAT}(?: yet)?"
                    rf"|you (?:never|didn't|did not|haven't)(?: really| actually| even)? {MADE} {THAT}(?: yet)?|(?:is it|are you) (?:done|finished|ready)(?: yet)?)", re.IGNORECASE)
PROMISE = re.compile(r"\b(?:I'll|I will|let me|let's|I'm going to|I'm gonna|I'm (?:making|creating|writing|working|on it)|right now|on it|coming right up)\b", re.IGNORECASE)
ADMIT = ["No, I didn't. I only said I would, and saying is all I did. Sorry! Ask \"what can you do\" to hear what really works.",
         "Honestly? No. I got carried away and promised something I didn't do. Sorry about that."]


def caught(text, chat_history, pet_name="Digit"):
    """What Digit says when the user asks whether it kept a promise of the chat model, or None. Those are never kept:
    what Digit really does is done by a command, and its replies aren't marked as the model's own words."""
    asked = re.sub(rf"^{re.escape(pet_name)}\b[\s,]*|[\s,]*\b{re.escape(pet_name)}$", "", text.replace("’", "'").strip().rstrip(".!? "), flags=re.IGNORECASE)
    if not CAUGHT.fullmatch(asked): return None
    last = next((m for m in reversed(chat_history) if m["role"] == "assistant" and not m.get("remark")), None)
    if not last or not last.get("model") or not PROMISE.search(last["content"].replace("’", "'")): return None
    return ADMIT[1] if asked.lower().startswith(("you", "but you", "no")) else ADMIT[0]


def honest(reply, asked):
    """The model's reply without false claims. asked is the user's message, which no command understood."""
    asked = asked.replace("’", "'")
    if SONG_FACTS.search(asked): return SONGS
    if not re.search(r"\b(?:jokes?|story|stories|poem|song about|make up)\b", asked, re.IGNORECASE) and (OTHER_ACTION.search(asked.strip()) or WANTS.search(asked.strip()) and (ACTION.search(asked) or PC_ACTION.search(asked))) and not re.search(r"\b(?:how|explain|why)\b", asked, re.IGNORECASE): return _hint(asked) or NOTHING
    parts = persona.sentences(reply)
    false = [part for part in parts if is_false(part)]
    if not false: return reply
    kept = " ".join(part for part in parts if part not in false)
    if WANTS.search(asked.strip()): return _hint(asked) or _hint(" ".join(false)) or NOTHING
    # The user only chatted, so a hint would be out of place, unless nothing else is left
    return kept if len(kept.split()) > 1 else _hint(" ".join(false)) or NOTHING
