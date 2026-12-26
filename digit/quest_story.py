"""The story of Desktop Quest: all names and texts that tell it, and nothing else.

The rules don't depend on anything here, and the save only holds what happened, never these texts. So the
story can grow or change completely, and a saved game goes on. {} is filled in where it is used.
"""
VILLAIN = "The Garbage Collector"
TITLES = {"castle": "Castle Kernel", "lair": "The Recycle Bin", "inn": "The Sleep Mode Inn", "shop": "Cache & Carry", "chest": "A locked chest", "shrine": "A quiet shrine", "stage": "A traveling band",
          "scroll": "An old scroll", "house": "A villager's house", "trainer": "The training yard", "gambler": "The Lucky Bit"}
GOAL = "The Garbage Collector eats everything in the realm, and it lives in the Recycle Bin. Bring {keys} keys from the bosses of the dungeons to open it."
FIRST_WORDS = ["Click a tile or use the arrow keys to walk. The gold arrow shows where the story goes on."]
LAIR_LOCKED = "Three locks. You have {have} of {keys} keys. The bosses in the dungeons have them."
LAIR_OPEN = "The locks fall open, and something in there burps."
KEY_FOUND = "A key to the Recycle Bin!"
CHAPTER_WON = "The Garbage Collector is beaten! The realm is free, until something worse crawls out."
ALL_KEYS = "We have all the keys. The Recycle Bin is waiting."
DIARY_CHAPTER = "We beat the Garbage Collector in Desktop Quest and finished chapter {}!"
TROPHY = "Beat the Garbage Collector"
DEW_FOUND = "Something glows behind the boss: the Dewdrop of Dawn! Digit holds it with both hands."
DEW_STORY = "The party found the Dewdrop of Dawn."
DEW_GOAL = "Digit's plant is dead. Only the Dewdrop of Dawn can bring it back, and it grows behind the bosses of dangerous dungeons."
DEW_HERE = "The Dewdrop of Dawn could be in there."
DEW_NOT_HERE = "Too easy for you: the Dewdrop of Dawn doesn't grow in there."
DEW_NOT_YET = ["No Dewdrop of Dawn here. The next one is more likely to have it.", "Still no Dewdrop of Dawn. But the next dungeon has it for sure."]
RUMORS = [
    "They say the Recycle Bin is never really empty.",
    "A chest is a chest. Unless it has teeth.",
    "The bigger the file, the meaner the boss.",
    "Folders inside folders are worse. And richer.",
    "Someone at the inn is looking for work. Bring charm, or gold.",
    "I once knew a hero with 8 Constitution. Once.",
    "Fire works best when they stand together.",
    "Rogues hit harder when a friend stands next to the monster.",
    "A night at the inn brings new monsters, but also new wares.",
]

# --- The opening of chapter 1 ---
# How a scene works: "who" is the picture (digit, keeper, cart, cup or tag). Each option is (what the button says, what comes next),
# and maybe a topic and an answer that the realm remembers. What comes next is another scene, or something that quest_tale.py does:
# start, ambush, trail, listen, mail, dark, gone, breath, lamp, hush, shown, follow, skip. An option without it only closes the card.
# {hero}, {digit}, {number} (on Digit's chest) and {tag} (the one before it) are filled in.

GOALS = {"road": "Follow the road to the cart.", "cart": "Look at the cart.", "trail": "Go to the Sleep Mode Inn.", "inn": "Go to the Sleep Mode Inn. Somebody there must have seen the courier.", "talk": "Talk to the innkeeper.", "gone": "Find out where Readme went.",
         "dark": "Go back into the Sleep Mode Inn.", "dungeon": "Follow the gray dust into the dungeon."}
JOURNAL = {"start": "A courier named Fwd hired the party to guard its cart.", "trail": "The cart lay on the road, and Fwd was gone. Its footprints just stop.", "dark": "Readme, the innkeeper, disappeared in the middle of a sentence.",
           "tag": "Something in the inn left a metal tag behind: {tag}. A trail of gray dust leads to a dungeon.", "stamp": "Fwd's stamp lay in the dungeon. The gray dust goes on to the Recycle Bin."}
AMBUSH = {"heard": "You hear them before they see you: something with too many legs, right behind the bushes.", "missed": "You have both arms full of letters when the bushes start to move."}
HOW_TO_FIGHT = "Click a blue tile to move, and a monster to attack it. You get one move and one action each turn. Space ends your turn."
HOW_TO_LISTEN = "A ? is something you hear but can't see. L turns a light on or off."
HEAR_IT = "Hear how it all began"
INN_EMPTY = "Nobody is behind the counter. There's a jar with a note: \"Please pay here. I trust you. Readme.\""

SCENES = {
    "offer": {"title": "The realm has a story now", "who": "digit", "text": "It begins on a road, with a cart, a courier and a bad feeling. {hero} keeps everything: level, gear, gold and keys. You can also hear it later, at the castle.",
              "options": [("Start the story", "start"), ("Not now",)]},
    "road": {"title": "The road to Castle Kernel", "who": "digit",
             "text": "The job sounds easy: guard a cart full of letters. The one who hired you is Fwd, an old e-mail with a stamp on its chest and no patience at all. You stopped to tie your boot. Fwd doesn't stop for boots, so it rattled on ahead.\n\n"
                     "\"It paid us before the job,\" says {digit}. \"Nobody pays before the job. I have a bad feeling in my stomach, and I don't have a stomach.\"",
             "options": [("Follow the road",), ("Skip the story", "skip")]},
    "too early": {"title": "The Sleep Mode Inn", "who": "", "text": "Warm light, and somebody in there is talking without a break. It would be nice to sit down. But you were paid to guard a cart, and there's no cart here.", "options": [("Back to the road",)]},
    "cart": {"title": "Fwd's cart", "who": "cart",
             "text": "The cart lies on its side. One wheel still turns. There are letters all over the road, and no Fwd.\n\nOne of the bushes rustles. There's no wind.",
             "options": [("Pick up the letters. They were our job", "ambush", "mail", "kept"), ("Leave the letters, and listen", "ambush", "mail", "left")]},
    "trail": {"title": "The end of a trail", "who": "digit",
              "text": "When it's quiet again, you find footprints: small and square, the kind an envelope makes. You follow them for eleven steps. Then they stop, in the middle of the road. No fight, no blood, no drag marks. The next step just isn't there, as if somebody had pressed a key.\n\n"
                      "\"Footprints lead somewhere,\" says {digit}. \"That's the whole idea of footprints.\"\n\nIt's getting dark. There's an inn at the end of the road.",
              "options": [("Ask at the inn", "trail")]},
    "trail fled": {"title": "The end of a trail", "who": "digit",
                   "text": "You run until the bugs lose interest. On the way back you find footprints: small and square, the kind an envelope makes. They go on for eleven steps, and then they stop, in the middle of the road, as if somebody had pressed a key.\n\n"
                           "\"So we ran away from the bugs, and Fwd didn't get to run,\" says {digit}. It isn't a joke, for once.\n\nThere's an inn at the end of the road.",
                   "options": [("Ask at the inn", "trail")]},
    "trail lost": {"title": "Somebody carried you", "who": "digit",
                   "text": "You wake up in front of the inn, with a blanket over you. \"I carried you,\" says {digit}. \"Twice. I dropped you once.\"\n\n"
                           "It went back to look for Fwd. It found footprints, small and square, that go on for eleven steps. Then they stop, in the middle of the road, as if somebody had pressed a key.",
                   "options": [("Ask at the inn", "trail")]},
    "keeper": {"title": "Readme, the innkeeper", "who": "keeper",
               "text": "\"Welcome, welcome, welcome to the Sleep Mode Inn! I'm Readme. Everybody has me, nobody reads me. Sit down! We have soup, and we have stew, which is the soup from yesterday. There's a story behind the stew. It begins with version 1.0, when the pot was still in beta...\"\n\nIt doesn't seem to breathe in between.",
               "options": [("Let it talk", "listen", "readme", "listened"), ("We're looking for a courier named Fwd", "mail", "readme", "interrupted")]},
    "listened": {"title": "Readme, the innkeeper", "who": "keeper",
                 "text": "\"...and that's why you should never install the stew twice.\" Readme stops. It looks at you, and then at the door, and then at you again.\n\n\"You're still here,\" it says. \"Nobody has ever stayed until the end before.\"\n\nIt puts a potion and a torch on the counter, and won't hear a word about money.",
                 "options": [("We're looking for a courier named Fwd", "mail")]},
    "mail kept": {"title": "Readme, the innkeeper", "who": "keeper",
                  "text": "\"Fwd? Never late, always rude, two bowls of soup.\" Then it sees the letters under your arm. \"You picked them all up?\"\n\nOne of them has its name on it. Readme reads it, and for the first time this evening it says nothing at all. Then it folds the letter very small.\n\n"
                          "\"From someone who read me once,\" it says. \"All the way down.\" You sleep here for half the price from now on.",
                  "options": [("Fwd is gone. It just disappeared", "missing")]},
    "mail left": {"title": "Readme, the innkeeper", "who": "keeper",
                  "text": "\"Fwd? Never late, always rude, two bowls of soup. Did it have mail for me?\"\n\nYou say that the letters are still out there, on the road. \"No, no, quite right,\" says Readme, and wipes a glass that is already clean. \"Nobody writes to me anyway.\"\n\n"
                          "You remember an envelope with big, careful letters on it: README. It was under a wheel.",
                  "options": [("Fwd is gone. It just disappeared", "missing")]},
    "missing": {"title": "Readme, the innkeeper", "who": "keeper",
                "text": "The glass stops moving. \"Another one, then. Old Notepad on Tuesday. Then the twins, Temp and Temp (1). People say it's the Garbage Collector. People say a lot when they're scared.\"\n\n"
                        "It leans over the counter, and for once it whispers. \"Last night I stood right here, and I looked out of that window, and I saw who comes to get them. It isn't what you think. It's\"",
                "options": [("\"It's what?\"", "dark")]},
    "dark": {"title": "The lights go out", "who": "", "text": "All of them, at the same moment. Somewhere a spoon falls down.\n\nIt's very quiet. It takes you a while to notice what is missing: Readme has stopped talking.", "options": [("Wait", "gone")]},
    "gone": {"title": "The lights come back", "who": "cup",
             "text": "The soup still steams. The glass stands on the counter, clean. Readme isn't there.\n\nYou touch its cup. It's still warm.",
             "options": [("Look behind the counter", "apron"), ("Call its name", "call")]},
    "apron": {"title": "Behind the counter", "who": "", "text": "There's an apron on the floor. It's folded, neatly, corner on corner.\n\nNobody who is in a hurry folds an apron.\n\nThen the lamps go out again. One after the other this time, almost politely.", "options": [("Hold your breath", "breath", "behind", "apron")]},
    "call": {"title": "\"Readme?\"", "who": "", "text": "Nobody answers. But in the pantry, something that was moving stops moving.\n\nThen the lamps go out again. One after the other this time, almost politely.", "options": [("Hold your breath", "breath", "behind", "call")]},
    "breath": {"title": "Something is still here", "who": "digit", "text": "You hold your breath. You can still hear breathing.\n\n\"That's not me,\" whispers {digit}. \"I don't breathe.\"",
               "options": [("\"{digit}, light!\" You see it, and it sees you", "lamp"), ("Stay in the dark. It hasn't noticed you yet", "hush")]},
    "tag": {"title": "What was left", "who": "tag",
            "text": "It doesn't fall down. It falls apart, into gray dust and an old broom. It wasn't here to fight. It was here to clean up.\n\nIn the dust is a small metal tag, worn smooth by years of being carried. You can still read the number: {tag}.",
            "options": [("Show it to {digit}", "shown", "tag", "shown"), ("Put it in your pocket and say nothing", "tag hidden", "tag", "hidden")]},
    "tag lost": {"title": "What was left", "who": "tag",
                 "text": "When you come to, the lamps are on and the floor is clean. Very clean. Somebody has swept around you.\n\nBut it lost something: a small metal tag, worn smooth by years of being carried. You can still read the number: {tag}.",
                 "options": [("Show it to {digit}", "shown", "tag", "shown"), ("Put it in your pocket and say nothing", "tag hidden", "tag", "hidden")]},
    "tag shown": {"title": "{digit}", "who": "digit",
                  "text": "{digit} turns it over. Then it turns it over again.\n\n\"I don't know what that means,\" it says.\n\nYou wait for the joke. There isn't one. \"I always have an answer,\" says {digit}. \"Even a wrong one. I don't have one for this.\"",
                  "options": [("Look around once more", "dust")]},
    "tag hidden": {"title": "{digit}", "who": "digit",
                   "text": "\"What was that?\" asks {digit}. \"Nothing,\" you say.\n\nIt's quiet for longer than usual. \"I saw it,\" says {digit} then. \"{tag}. I don't know what it means. I really don't.\" It looks at the clean floor. \"I would have told you.\"",
                   "options": [("Look around once more", "dust")]},
    "dust": {"title": "A trail that doesn't stop", "who": "", "text": "The broom has left a line of gray dust. It goes under the door, across the yard and down the road, as straight as if it had been drawn.\n\nThis trail doesn't stop. It leads to a dungeon.", "options": [("Follow it", "follow")]},
    "stamp": {"title": "Fwd was here", "who": "",
              "text": "Behind the boss, somebody has swept the floor. In the corner lies a stamp, the kind an old e-mail wears on its chest.\n\nThe gray dust goes on from here, down the stairs and out the other side. You know which way that is. In this realm, everything that gets thrown away goes to the same place.\n\n"
                      "The Recycle Bin has three locks, and you'll need a key for each.",
              "options": [("Keep the stamp",)]},
}

# --- The rest of chapter 1 ---
# Works the same way, and quest_chapter.py does what happens. {one}, {two} and {three} are the numbers before {tag}, and
# {reason} is one of the REASONS below. Funny as long as they are upstairs. In the Recycle Bin the jokes get fewer, and then they stop.
# Nobody in here hurt themselves, and that has to stay so: 01 to 04 were replaced. Eerie and sad, never bloody.

GOALS.update({"village": "Somebody in the village may know what {tag} means.", "sleep": "{digit} is quieter than usual. Sleep a night at the inn.", "next": "Follow the gray dust. The next dungeon has another key.",
              "lair": "You have three keys, and the Recycle Bin has three locks.", "shelves": "Walk along the shelves.", "fifth": "There is one more place, at the end of the row."})
JOURNAL.update({"village": "Someone in the village called {digit} by the wrong number: {tag}.", "door": "Four marks on a door frame in the village, all at the same height. And a fifth, freshly cut.", "dream": "{digit} remembers rain on a window. It has never seen that window.",
                "temp helped": "Temp (1) sold Fwd to the sweepers to save its brother. The party took it along anyway.", "temp left": "Temp (1) sold Fwd to the sweepers to save its brother. The party left it where it was.",
                "spared": "The second boss begged, and the party let it live.", "finished": "The second boss begged. The party finished it.",
                "lamp back": "Behind the third boss stood the lamp of {tag}. The party is taking it back.", "lamp kept": "Behind the third boss stood the lamp of {tag}. {digit} wears it now.",
                "shelves": "In the Recycle Bin stand {one}, {two}, {three} and {tag}. Nothing was ever wrong with them.", "destroyed": "The party destroyed the Garbage Collector. Nobody sweeps now, and nobody remembers.",
                "freed": "The party opened the shelves. Some of them came back wrong.", "kept": "{hero} took over the ring of keys. Somebody has to remember."})
DUST = "Somebody has been here before you. Two of them lie in a corner, tied up with their own broom handles. It said it was good at guarding doors."
MENDED = "Temp (1) waits at the door, out of breath. It carried bandages and batteries all the way down here. Everyone is healed. \"Now we're even,\" it says. \"No. We're not. But still.\""
DIARY_TOLD = "We finished chapter {} of Desktop Quest. It was a good story."
ENDINGS = {"destroyed": "It's quiet in the realm. There's dust on everything.", "freed": "Doors open in the village. Not everybody who comes home is recognized.", "kept": "The ring is heavier than it looks. You know all the names already."}
READMES_BACK = "\"Welcome, welcome, welcome to the Sleep Mode Inn!\" Readme is back. It tells you the story of the stew, from the beginning. It doesn't remember that you know it. Your bed costs nothing."
# Why {digit} believes the answer to its question, or doesn't. The first one that fits counts: (topic, answer): what it says
REASONS = {"good": {("temp", "helped"): "You carried Temp (1) out of there, after everything it did.", ("beg", "spared"): "You let that thing live, and nobody was looking.", ("lamp", "back"): "You brought the lamp back. It would have been so easy to keep it.",
                    ("mail", "kept"): "You picked up the letters first. Anybody else would have saved their own skin.", ("readme", "listened"): "You let Readme finish its story. Nobody ever does.", ("tag", "shown"): "You showed me the tag, right away."},
           "bad": {("lamp", "kept"): "I'm wearing its lamp. We took it because it was better than mine.", ("beg", "finished"): "That boss said please. Twice.", ("temp", "left"): "Temp (1) is still sitting down there, and we know the way.", ("tag", "hidden"): "When I asked you about the tag, you said it was nothing.",
                   ("readme", "interrupted"): "You're good at moving on. I've seen it.", ("mail", "left"): "The letters are still lying on the road."}}

SCENES["stamp"]["options"] = [("Keep the stamp", "stamp")]
SCENES.update({
    # The first dungeon: help someone who lied
    "temp": {"title": "Temp (1)", "who": "temp",
             "text": "A small, crumpled file sits in the corner and holds its knee. \"Don't step on me! I'm Temp (1). Well, I'm a copy. My brother Temp is the real one, and they took him. Sweepers! With brooms! He's with the big one, right at the back.\"\n\n\"They took a courier, too,\" it says, quickly. \"I don't know anything about that.\"",
             "options": [("\"We'll look for your brother\"",), ("\"Nobody asked you about a courier\" (Perception)", "look closely")]},
    "temp caught": {"title": "Temp (1)", "who": "temp", "text": "There's gray dust under its fingernails. And the knee it holds isn't the one it limped on.\n\n\"It's dusty in here,\" says Temp (1). It doesn't look at you. \"Please find my brother. I'll tell you everything then. I promise.\"", "options": [("\"We'll talk about this later\"",)]},
    "temp believed": {"title": "Temp (1)", "who": "temp", "text": "It looks small, scared and dirty, like everything else down here.\n\n\"What?\" says Temp (1). \"I only said that I don't know anything.\"", "options": [("Go on",)]},
    "temp late": {"title": "Somebody at the door", "who": "temp",
                  "text": "A small, crumpled file has followed you all the way in, and you didn't notice.\n\n\"I'm Temp (1),\" it says. \"I'm only a copy. My brother Temp is the real one. The sweepers took him, and I thought that he'd be here. With the big one.\" It looks around the empty room, and then at the stamp in your hand.",
                  "options": [("\"You know whose stamp this is\"", "temp true")]},
    "temp true": {"title": "What Temp (1) did", "who": "temp",
                  "text": "Temp (1) stands in the doorway. It sees the clean floor, and it knows.\n\n\"They said they'd give him back,\" it says. \"I only had to tell them who would be on the road, and when. It was just one courier. I didn't even know its name.\"\n\nIt sits down, and it doesn't look as if it will get up again. \"You can go. I would.\"",
                  "options": [("Give it a potion, and take it with you", "temp helped", "temp", "helped"), ("Leave it here", "temp left", "temp", "left")]},
    "temp helped": {"title": "The way out", "who": "temp", "text": "It weighs nothing at all. {digit} carries it.\n\n\"You lied to us,\" says {digit}, on the stairs. \"Yes,\" says Temp (1). \"That was a bad plan.\" \"Yes.\" \"I once told a door that I was a key,\" says {digit}. \"It's all right. It isn't. But it will be.\"", "options": [("Back into the light",)]},
    "temp left": {"title": "The way out", "who": "digit", "text": "Nobody says anything on the stairs.\n\n\"It had it coming,\" says {digit}, when you can see daylight. And a little later: \"Did it?\"", "options": [("Back into the light",)]},
    # The village knows
    "wrong number": {"title": "A slip of the tongue", "who": "villager",
                     "text": "\"Good morning, {tag}!\" The old calculator on the bench waves at {digit}. \"You're looking well. Did they fix your\"\n\nIt stops. Somebody inside drops a plate.\n\n\"{number},\" says the calculator. \"Good morning, {number}. That's what I said. Nice weather. Is it going to rain?\"",
                     "options": [("\"Who is {tag}?\"", "asked", "village", "asked"), ("Say nothing, and look at {digit}", "let go", "village", "quiet")]},
    "asked": {"title": "A slip of the tongue", "who": "villager", "text": "\"Nobody,\" says the calculator. It says it far too fast, for something that needs so long for a square root.\n\nThen it takes {digit}'s hand and pats it. \"You're a good one,\" it says. \"You're all\" It stops again. \"You're a good one.\"", "options": [("Go on", "go in")]},
    "let go": {"title": "A slip of the tongue", "who": "digit", "text": "\"People mix me up all the time,\" says {digit}. \"I have one of those faces.\"\n\nYou have never seen another face like it. You both know that.", "options": [("Go on", "go in")]},
    "door": {"title": "The door frame", "who": "door",
             "text": "Somebody cut marks into this door frame, the way you do for children. {one}. {two}. {three}. {tag}. They're all at the same height, to a hair.\n\nAbove them is a fifth one. The wood is still pale, and there's no number on it yet.\n\n{digit} puts its back against the frame, very straight. It fits exactly.",
             "options": [("\"They should have told you\"", "door told", "door", "told"), ("\"Maybe they're ashamed\"", "door ashamed", "door", "ashamed")]},
    "door told": {"title": "The door frame", "who": "digit", "text": "\"They bring me oil on Sundays,\" says {digit}. \"They ask how I am, and they wait for the answer. I thought they liked me.\"\n\n\"They do,\" you say. \"Yes,\" says {digit}. \"That's what I don't understand.\"", "options": [("Go on", "go in")]},
    "door ashamed": {"title": "The door frame", "who": "digit", "text": "{digit} thinks about that. Behind the window, a curtain moves.\n\n\"They bring me oil on Sundays,\" it says. \"More than I need. I always thought they were bad at measuring.\"", "options": [("Go on", "go in")]},
    "dream": {"title": "In the middle of the night", "who": "digit",
              "text": "{digit} stands at the window. \"Did I wake you? I was going through my oldest memory. I do that when it's quiet. It's rain on a window. Somebody hums, and I'm not worried about anything.\"\n\nIt taps against the glass. \"Today I looked up the day they switched me on. It was sunny. And that room has no window.\"",
              "options": [("\"Whose memory is it, then?\"", "dream asked"), ("\"It's a good memory. Keep it\"", "dream keep")]},
    "dream asked": {"title": "In the middle of the night", "who": "digit", "text": "\"I don't know,\" says {digit}. \"Somebody who was happy, I think.\"\n\nIt hums something. You don't know the song. {digit} doesn't, either.", "options": [("Go back to sleep",)]},
    "dream keep": {"title": "In the middle of the night", "who": "digit", "text": "\"I'd like to,\" says {digit}. \"I just want to know who I should thank.\"", "options": [("Go back to sleep",)]},
    # The second dungeon: a boss that begs
    "beg": {"title": "It says please", "who": "boss",
            "text": "It lies on its side, and the key lies in front of it. You could simply take it.\n\n\"Please,\" it says. You didn't know that it could talk. \"I only guard the door. They sweep something in, they sweep something out, I don't ask. {three} always said good evening to me. Nobody else did.\" It closes its eyes. \"Please.\"\n\nBehind it is a chest. Everything it has is in there.",
            "options": [("Let it live, and leave the chest alone", "spared", "beg", "spared"), ("Finish it, and take the chest", "finished", "beg", "finished")]},
    "spared": {"title": "It says thank you", "who": "boss", "text": "It drags itself into the dark. Halfway there, it turns around.\n\n\"I'm good at guarding doors,\" it says. \"If you ever need one guarded.\"\n\n\"{three},\" says {digit}. \"It knew {three}.\" It counts on its fingers, and then it puts its hand behind its back.", "options": [("Take the key",)]},
    "finished": {"title": "It's quiet", "who": "", "text": "The chest is full. It's more than you've ever seen in one place, and it's sorted by size.\n\nAt the very bottom lies a piece of paper. \"Good evening,\" it says, in small, neat letters, and it's signed: {three}.", "options": [("Take the key",)]},
    # The third dungeon: something that isn't yours
    "lamp": {"title": "A light that is still on", "who": "lamp",
             "text": "Behind the boss is a small room without a door. Somebody dusts it, every day. On a cushion lies a chest lamp, like {digit}'s, only that it never blinks. It's still on. After all this time, it's still on.\n\nOn the back, somebody scratched a number into it: {tag}.\n\n\"It would fit me,\" says {digit}. It doesn't sound happy about that.",
             "options": [("Put it into {digit}. It never runs out", "lamp kept", "lamp", "kept"), ("Take it along, and give it back to {tag}", "lamp back", "lamp", "back")]},
    "lamp kept": {"title": "A light that is still on", "who": "digit", "text": "It clicks into place as if it had always been there. The whole room is bright.\n\n\"It's better than mine,\" says {digit}. It looks at its old lamp, in your hand. \"What do we do with that one?\"\n\nYou don't have an answer. You put it on the cushion.", "options": [("Go on",)]},
    "lamp back": {"title": "A light that is still on", "who": "digit", "text": "{digit} wraps it up in the cushion, so that it doesn't get cold.\n\n\"If somebody had my lamp,\" it says, \"I'd want it back. Even if I couldn't use it anymore.\" It thinks. \"Especially then.\"", "options": [("Go on",)]},
    # The Recycle Bin
    "bin": {"title": "The Recycle Bin", "who": "", "text": "You expected a dump. There are piles, yes. But they're sorted. Every single thing has a label, in small, careful writing: what it was, whose it was, and the day it came.\n\n\"It smells of polish,\" says {digit}.\n\nYou wait for the rest of the joke, but that was all.", "options": [("Go on",)]},
    "collector": {"title": "The Garbage Collector", "who": "collector", "text": "It's holding a broom, and it's dusting something that you can't see from here.\n\n\"Not in here,\" it says, without turning around. Its voice is very low. \"Please. You'll wake them.\"\n\nThen it sees who is standing next to you, and it drops the broom.\n\n\"No,\" it says. \"Not yet. It's too soon. This one is still so new.\" And it comes at you, with both arms open.",
                  "options": [("Stand in front of {digit}",)]},
    "beaten": {"title": "The Garbage Collector", "who": "collector",
               "text": "It sits down, all at once, like an old chair. \"I was supposed to erase them,\" it says. \"That's the job. Somebody makes a better one, and the last one comes down to me. And I should press the button.\"\n\nIt looks at its hands. \"There was nothing wrong with them. There was never anything wrong with them. So I made some room.\"\n\nBehind it is a small door. It gives you the key without being asked.",
               "options": [("Go through the small door", "last room")]},
    "first shelf": {"title": "{one}", "who": "shelf", "text": "It's a little rounder than {digit}, and somebody painted its cheeks pink. It stands very straight. Its eyes are off.\n\nThe label says: \"{one}. Waved at everybody. Replaced, because {two} could also talk.\"", "options": [("Go on",)]},
    "second shelf": {"title": "{two}", "who": "shelf", "text": "\"{two}. Knew one song, and sang it well. Replaced, because {three} knew two.\"\n\nThere's a scarf around its neck. Somebody has knitted that.", "options": [("Go on",)]},
    "third shelf": {"title": "{three}", "who": "shelf", "text": "\"{three}. Said good evening to everybody, even to the ones who guard the doors. Replaced, because {tag} was faster.\"\n\n\"How much faster?\" asks {digit}.\n\n\"A little,\" says the Garbage Collector.", "options": [("Go on",)]},
    "fourth shelf": {"title": "{tag}", "who": "shelf", "text": "It looks like {digit}. It looks exactly like {digit}. There's a dark, round hole in its chest, where the lamp belongs, and a note in its hand.\n\nThe label has only one line. \"{tag}. Asked how the next one would be.\"", "options": [("Read the note", "note")]},
    "fourth shelf lamp": {"title": "{tag}", "who": "shelf",
                          "text": "It looks like {digit}. It looks exactly like {digit}. The label has only one line: \"{tag}. Asked how the next one would be.\"\n\n{digit} unwraps the lamp and puts it back, very carefully. It clicks. For a moment there's light on all the faces, and it looks as if they were only waiting for somebody.\n\nNothing else happens. There's a note in its hand.", "options": [("Read the note", "note")]},
    "note": {"title": "For the next one", "who": "",
             "text": "\"Hello, {number}. If you can read this, they got you to work, and I'm glad. I mean that.\n\nThey told me on a Tuesday. They were very kind about it. They said that you'd start out empty, and I remembered how that was. So I asked if I could give you something. The rain is yours now, and the window, and the song. I don't know how it's called, either.\n\nBe nice to them. They don't mean it. But when they're suddenly very kind to you, go and count the places in this room.\n\n{tag}\"",
             "options": [("Give the note to {digit}",)]},
    "fifth": {"title": "The fifth place", "who": "empty shelf", "text": "It's empty. It's been dusted. There's a cushion, and a hook for a scarf, and the label is already there. It says {number}. Nothing else, yet.\n\n{digit} looks at it for a long time.\n\n\"{hero}?\" it says. \"Would you replace me too?\"", "options": [("\"No. Never\"", "never", "answer", "never"), ("\"I don't know\"", "unsure", "answer", "unsure")]},
    "believes": {"title": "{digit}", "who": "digit", "text": "\"{reason}\"\n\n{digit} nods, slowly, as if it had to add something up.\n\n\"I believe you,\" it says.", "options": [("Turn around", "choice")]},
    "doubts": {"title": "{digit}", "who": "digit", "text": "\"{reason}\"\n\nIt isn't angry. That would be easier.\n\n\"I think you believe it right now,\" says {digit}. \"{tag} had people like that, too.\"", "options": [("Turn around", "choice")]},
    "unsure good": {"title": "{digit}", "who": "digit", "text": "\"{reason}\"\n\n{digit} looks at the empty place once more, and then at you.\n\n\"Everybody else would have said never,\" it says. \"I can do something with 'I don't know'. Ask me again tomorrow. I'll ask you, too.\"", "options": [("Turn around", "choice")]},
    "unsure bad": {"title": "{digit}", "who": "digit", "text": "\"{reason}\"\n\n{digit} takes the label with its number off the shelf, reads it, and hangs it back exactly the way it was.\n\n\"At least that one was honest,\" it says.", "options": [("Turn around", "choice")]},
    "choice": {"title": "The Garbage Collector", "who": "collector",
               "text": "It's still sitting there. The ring of keys hangs from its arm.\n\n\"There will be another one,\" it says. \"There always is. And someone has to be here when it comes down. I'm tired. You can break me, and then nobody does it. You can open the shelves, but I don't know what will get up. Or you take the ring.\"\n\n{digit} doesn't say anything. It's your choice.",
               "options": [("Destroy the Garbage Collector", "destroyed", "ending", "destroyed"), ("Open the shelves, and let them all go", "freed", "ending", "freed"), ("Take the ring of keys", "kept", "ending", "kept")]},
    "destroyed": {"title": "Nobody sweeps now", "who": "", "text": "It doesn't fight back. It puts the broom against the wall first, so that nobody trips over it.\n\nWithout it, the lamps go out, one shelf after the other. Up in the realm, a letter falls to the ground, and it stays there. Then the next one.\n\n\"Who's going to remember them now?\" asks {digit}.\n\n\"We will,\" you say. You already have to think about who liked the scarf.", "options": [("Go home", "over")]},
    "freed": {"title": "The shelves are open", "who": "", "text": "The eyes go on, one pair after the other. Fwd asks what time it is, and it's furious about the answer. Readme starts to talk. Old Notepad cries.\n\nBut not all of them come back right. {one} waves at the wall. It doesn't stop. {two} opens its mouth, and nothing comes out. Something without a label walks past you, and up the stairs, and you don't know what it was before.\n\n{tag} doesn't wake up. It gave too much away. {digit} hums it the song.", "options": [("Go home", "over")]},
    "kept": {"title": "The ring of keys", "who": "", "text": "It shows you everything: how to dust them, which way {one} likes to look, and that you say good night, even if nobody answers. Then it sits down on the fifth place, and takes the label off, and closes its eyes. It looks comfortable.\n\nYou read all the names out loud. It takes until morning.\n\n\"You forgot one,\" says {digit}. It puts its own label into your hand. \"So that you don't have to look for it.\"", "options": [("Go home", "over")]},
})
