"""The rules of Desktop Quest: stats, classes, skills, dice, fights, dungeons, the realm and the save.

Nothing here draws, talks or touches a file. Every roll comes from one Dice, and is shown to the user with
all its parts, so nothing is faked: not for the user, not for Digit and not for the monsters. The classes, their
skills, the combos and the monsters that come out of files are our own. The spells, conditions, magic items and
the other monsters come from the free fifth edition rules, see quest_srd.py for what that asks of us.

Everything the user can do is a method of Game. It changes the game at once and returns a list of events,
dicts with a "kind", which quest_board.py then shows one after the other.
"""
import hashlib
import heapq
import math
import random
from dataclasses import asdict, dataclass, field

import quest_gear as gear
import quest_land as land
import quest_srd as srd
import quest_story as story
import quest_tale as tale

VERSION = 2 # Of the save. Raise it when an older save needs a change in Game.load()
STATS = {"STR": "Strength", "DEX": "Dexterity", "CON": "Constitution", "INT": "Intelligence", "WIS": "Wisdom", "CHA": "Charisma"}
SKILLS = {"Athletics": "STR", "Stealth": "DEX", "Tinkering": "DEX", "Lore": "INT", "Perception": "WIS", "Persuasion": "CHA"}
MOST_MEMBERS = 4
TOP_LEVEL = 20
KEYS_NEEDED = 3
CATCH_UP = 3 # How many tiles away from the hero the others may be, and how many they run at once when they are
POTION, BATTERY = "2d4+2", 5 # What a potion heals, and how much energy a battery gives
DIRECTIONS = [(0, -1), (1, 0), (0, 1), (-1, 0), (1, -1), (1, 1), (-1, 1), (-1, -1)]


@dataclass
class Skill:
    """Something a class can do in a fight, for energy. kind says how it works, see Fight.use()."""
    name: str
    level: int
    cost: int
    kind: str # attack, area, chain, heal, heal all, buff, revive
    text: str
    reach: int = 0 # 0 is as far as the weapon
    dice: str = "" # Damage or healing. For attacks it is added to the weapon's
    radius: int = 0
    times: int = 1
    status: str = "" # What the target gets, for `rounds` rounds
    rounds: int = 0
    look: str = "" # How quest_board.py shows it
    # For spells, see quest_srd.py
    harm: str = "" # What kind of damage. Empty goes by the look, see harm_of()
    save: str = "" # The stat a monster resists it with. An area without one is dodged with DEX
    shape: str = "" # Of an area: line or cone, away from the caster. Empty is a circle
    alone: bool = False # The damage doesn't come on top of the weapon's
    holds: bool = False # Needs concentration
    bonus: bool = False # Leaves the action free, once a turn
    lifts: bool = False # Heals the fallen too


@dataclass
class Kind:
    """A class."""
    title: str
    order: list # Stats, the most important first. The best roll goes to the first
    health: int # Its hit die
    armor: int
    most_dex: int # How much of Dexterity counts for armor
    dice: str
    reach: int
    speed: int
    trained: list
    weapon: str
    text: str
    skills: list
    look: str = "slash"
    eyes: int = 0 # How much further than its species it sees in the dark, in tiles
    eyes_from: int = 1 # The level from which it does
    makes_light: bool = False # Can cast Light
    harm: str = "slashing" # Of its weapon


KINDS = {
    "knight": Kind("Knight", ["STR", "CON", "CHA", "WIS", "DEX", "INT"], 10, 16, 0, "1d8", 1, 4, ["Athletics", "Persuasion"], "Sword", "Stands in front and takes the hits.", [
        Skill("Power Strike", 1, 2, "attack", "A heavy blow with 1d8 more damage.", dice="1d8", look="slash"),
        Skill("Shield Wall", 2, 2, "buff", "+4 armor for you until your next turn, and monsters go for you.", status="guard", rounds=1, look="shield"),
        Skill("Whirlwind", 4, 3, "area", "Hits every monster next to you.", dice="2d8", radius=1, look="whirl"),
        Skill("Second Wind", 6, 3, "heal", "Heals yourself.", dice="3d8", look="heal"),
        Skill("Earthshaker", 9, 5, "area", "The ground jumps. Two tiles in every direction.", dice="4d8", radius=2, look="whirl")]),
    "wizard": Kind("Wizard", ["INT", "DEX", "CON", "WIS", "CHA", "STR"], 6, 11, 5, "1d8", 5, 4, ["Lore", "Perception"], "Staff", "Fragile, but burns whole rooms.", [
        Skill("Fireball", 1, 3, "area", "Burns everything around one spot. A dodge halves it.", reach=6, dice="2d6", radius=1, look="fire"),
        Skill("Frost Ray", 2, 2, "attack", "The target can't move on its next turn.", dice="1d6", status="frozen", rounds=1, look="frost"),
        Skill("Chain Lightning", 4, 3, "chain", "Jumps to up to three monsters.", dice="2d8", times=3, look="lightning"),
        Skill("Meteor", 6, 5, "area", "A big one. Two tiles in every direction.", reach=7, dice="5d6", radius=2, look="fire"),
        Skill("Blizzard", 9, 5, "area", "Ice for a whole room, and for what comes next.", reach=7, dice="6d6", radius=2, look="frost")], "spark", makes_light=True, harm="force"),
    "ranger": Kind("Ranger", ["DEX", "WIS", "CON", "STR", "INT", "CHA"], 8, 12, 5, "1d8", 6, 5, ["Perception", "Stealth"], "Bow", "Shoots from far away and never stands still.", [
        Skill("Double Shot", 1, 2, "attack", "Two arrows at one target.", times=2, look="arrow"),
        Skill("Hunter's Mark", 2, 1, "attack", "Hits, and everyone deals 1d6 more to the target for 3 rounds.", status="marked", rounds=3, look="arrow"),
        Skill("Arrow Rain", 4, 3, "area", "Arrows on one spot and all around it.", reach=7, dice="3d6", radius=1, look="arrows"),
        Skill("Perfect Shot", 6, 4, "attack", "4d8 more damage, if it hits.", dice="4d8", look="arrow"),
        Skill("Storm Arrow", 9, 4, "chain", "Lightning on an arrow. Jumps to up to four monsters.", dice="3d8", times=4, look="lightning")], "arrow", eyes=2, harm="piercing"),
    "cleric": Kind("Cleric", ["WIS", "CON", "STR", "CHA", "INT", "DEX"], 8, 15, 2, "1d6", 1, 4, ["Persuasion", "Lore"], "Mace", "Keeps everyone alive.", [
        Skill("Heal", 1, 2, "heal", "Heals a friend up to 5 tiles away.", reach=5, dice="1d8", look="heal"),
        Skill("Smite", 2, 2, "attack", "Light burns the target for 2d6 more.", dice="2d6", look="light"),
        Skill("Blessing", 4, 3, "buff", "Everyone gets +2 to hit for 3 rounds.", status="blessed", rounds=3, radius=99, look="light"),
        Skill("Circle of Life", 6, 4, "heal all", "Heals the whole party.", dice="2d8", look="heal"),
        Skill("Sunburst", 9, 5, "area", "Blinding light for a whole room.", reach=6, dice="5d6", radius=2, look="light")], makes_light=True, harm="bludgeoning"),
    "rogue": Kind("Rogue", ["DEX", "CHA", "INT", "CON", "WIS", "STR"], 8, 13, 5, "1d6", 1, 5, ["Tinkering", "Stealth"], "Daggers", "Hits hardest when a friend stands next to the target.", [
        Skill("Backstab", 1, 2, "attack", "2d6 more damage.", dice="2d6", look="slash"),
        Skill("Smoke Bomb", 2, 2, "buff", "+5 armor until your next turn, and monsters look elsewhere.", status="hidden", rounds=1, look="smoke"),
        Skill("Poison Blade", 4, 2, "attack", "Hits, then 1d6 damage a round for 3 rounds.", status="poisoned", rounds=3, look="slash"),
        Skill("Thousand Cuts", 6, 4, "attack", "Three quick attacks.", times=3, look="slash"),
        Skill("Vanishing Strike", 9, 5, "attack", "One cut out of nowhere, with 7d6 more damage.", dice="7d6", look="slash")], eyes=2, harm="piercing"),
    "robot": Kind("Robot", ["DEX", "CON", "INT", "STR", "WIS", "CHA"], 8, 14, 2, "1d6", 5, 4, ["Tinkering", "Lore"], "Cannon Module", "Shoots, repairs, and has opinions.", [
        Skill("Overcharge", 1, 2, "attack", "A charged shot with 2d6 more damage.", dice="2d6", look="cannon"),
        Skill("Repair", 2, 2, "heal", "Fixes a friend up to 4 tiles away. Also works on humans.", reach=4, dice="1d8", look="heal"),
        Skill("Ricochet", 4, 3, "chain", "One shot that bounces to up to three monsters.", dice="2d6", times=3, look="cannon"),
        Skill("Reboot", 6, 4, "revive", "Brings a fallen friend back with half their health.", reach=5, look="heal"),
        Skill("Orbital Laser", 9, 5, "area", "Calls in a favor from a satellite.", reach=8, dice="6d6", radius=1, look="cannon")], "cannon", eyes=4, eyes_from=4, harm="lightning"),
}
# Digit without the robot's body plays the same class under another name
FAMILIAR = "Familiar"
# Who waits at the inn
RECRUITS = {"knight": "Brix", "wizard": "Pixel", "ranger": "Fern", "cleric": "Patch", "rogue": "Tab"}
SPECIES = {**srd.SPECIES, **srd.OURS}
OLD_FRIENDS = {"knight": "dwarf", "wizard": "gnome", "ranger": "elf", "cleric": "orc", "rogue": "halfling"} # What the people at the inn are
STATUSES = {"guard": "Shield up", "hidden": "In smoke", "frozen": "Frozen", "marked": "Marked", "blessed": "Blessed", "poisoned": "Poisoned",
            "burning": "Burning", "chilled": "Chilled", "shocked": "Shocked", "lit": "Lit up", **srd.CONDITIONS}
SPECIES_MOVES = {name: [Skill(**move) for move in about.get("moves", [])] for name, about in SPECIES.items()}
SPELLS = {kind: [Skill(**spell) for spell in spells] for kind, spells in srd.SPELLS.items()}
HARMS = {"fire": "fire", "frost": "cold", "lightning": "lightning", "cannon": "lightning", "light": "radiant", "acid": "acid"}

# --- Combos: a skill leaves a trace on a monster, and the next one that fits sets it off ---

# How a skill looks, and the trace that it leaves
TRACES = {"fire": "burning", "frost": "chilled", "lightning": "shocked", "cannon": "shocked", "light": "lit"}
TRACE_ROUNDS = 2 # Of the monster's own turns
TEAM_DICE = "1d6" # More damage if someone else left the trace
SAME_LOOK = {"whirl": "slash", "arrows": "arrow"}


@dataclass
class Combo:
    name: str
    trace: str
    look: str # Of the skill that sets it off
    dice: str
    text: str
    effect: str = "" # splash: also hits what stands next to it. stun: it misses a turn. heal: heals who did it


COMBOS = [
    Combo("Short Circuit", "shocked", "slash", "1d8", "Steel on a shocked monster. It misses a turn.", "stun"),
    Combo("Plasma Burst", "shocked", "fire", "2d6", "Fire meets electricity."),
    Combo("Lightning Rod", "shocked", "arrow", "1d8", "The arrow carries the charge to everything next to it.", "splash"),
    Combo("Superconductor", "shocked", "frost", "2d6", "Cold makes the current run wild."),
    Combo("Overdrive", "shocked", "light", "2d6", "Light on top of a charge."),
    Combo("Plasma Shot", "burning", "cannon", "2d6", "A charged shot through flames."),
    Combo("Forge Strike", "burning", "slash", "2d6", "Hit it while it's hot."),
    Combo("Flaming Arrows", "burning", "arrow", "2d6", "Arrows that go through fire."),
    Combo("Steam Burst", "burning", "frost", "2d6", "Ice on fire. Steam hits everything next to it.", "splash"),
    Combo("Firestorm", "burning", "lightning", "1d8", "The flames jump over.", "splash"),
    Combo("Shatter", "chilled", "slash", "2d8", "Frozen things break."),
    Combo("Ice Breaker", "chilled", "cannon", "1d8", "A shot into the ice. It misses a turn.", "stun"),
    Combo("Icicle", "chilled", "arrow", "2d6", "The arrow goes in like ice."),
    Combo("Meltdown", "chilled", "fire", "2d8", "From very cold to very hot."),
    Combo("Black Ice", "chilled", "lightning", "2d6", "The ice conducts."),
    Combo("Judgment", "lit", "slash", "1d8", "Steel full of light. Heals whoever swings it.", "heal"),
    Combo("Prism Shot", "lit", "cannon", "1d8", "The shot splits into every color.", "splash"),
    Combo("Sunbeam", "lit", "arrow", "2d6", "It's easy to aim at something that glows."),
    Combo("Solar Flare", "lit", "fire", "1d8", "Light and fire on everything next to it.", "splash"),
    Combo("Toxic Blast", "poisoned", "fire", "2d6", "Poison burns well, also next to it.", "splash"),
    Combo("Toxic Shock", "poisoned", "cannon", "2d6", "The charge spreads the poison faster."),
]


def harm_of(unit, skill=None):
    """What kind of damage it does. Some monsters shrug it off, or can't stand it."""
    return skill and (skill.harm or HARMS.get(skill.look)) or unit.rules.harm


def find_combo(target, skill):
    """What this skill would set off on this monster, or None. Plain attacks don't set off anything."""
    if not skill or not target.is_foe: return None
    look = SAME_LOOK.get(skill.look, skill.look)
    return next((c for c in COMBOS if c.look == look and c.trace in target.status), None)


@dataclass
class Beast:
    """What a monster is like at danger 1."""
    title: str
    look: str # The class in creatures.py that draws it
    health: int
    armor: int
    bonus: int # To hit
    dice: str
    reach: int
    speed: int
    dex: int
    worth: int # Experience
    from_danger: int = 1
    will: int = 0 # Added to saves with WIS
    body: int = 0 # With STR and CON
    harm: str = "piercing"
    weak: tuple = () # Double damage
    resists: tuple = () # Half
    immune: tuple = () # None. Also conditions
    traits: tuple = () # See TRAITS in quest_srd.py
    special: str = "" # Every third turn: slam, breath, summon or none. Empty goes by the monster, see play_boss(). For campaigns
    special_name: str = ""
    summons: str = ""


BEASTS = {
    "bug": Beast("Bug", "Bug", 8, 12, 3, "1d4", 1, 4, 2, 20),
    "moth": Beast("Paper Moth", "Moth", 6, 13, 4, "1d4", 1, 6, 3, 20, weak=("fire",)),
    "spike": Beast("Spikeball", "Virus", 9, 12, 3, "1d6", 4, 3, 1, 28),
    "worm": Beast("Row Worm", "Worm", 13, 11, 3, "1d8", 1, 3, 0, 30, weak=("cold",)),
    "ghost": Beast("Afterimage", "Ghost", 10, 13, 4, "1d6", 1, 4, 3, 32, 2, traits=("scares",)),
    "can": Beast("Noise Can", "Can", 12, 13, 4, "1d6", 5, 3, 0, 36, 2),
    "tank": Beast("Steel Beetle", "Tank", 17, 15, 4, "1d8", 1, 2, 0, 45, 3, body=2, weak=("lightning",), resists=("slashing",)),
    "horse": Beast("Wooden Horse", "Horse", 18, 12, 4, "1d10", 1, 3, -1, 48, 3, weak=("fire",), harm="bludgeoning"),
    "king": Beast("the Spike King", "Boss", 40, 14, 5, "1d10", 4, 3, 1, 140, will=1, body=2),
    "queen": Beast("the Bug Queen", "Queen", 38, 14, 5, "1d8", 2, 3, 2, 140, will=1, body=2),
    "glitch": Beast("the Glitch", "Blocks", 42, 15, 5, "1d10", 3, 5, 3, 150, will=2, body=1, harm="lightning"),
    "sweeper": Beast("Sweeper", "sweeper", 15, 12, 3, "1d6", 1, 4, 1, 45, will=1, harm="bludgeoning", weak=("fire",), immune=("poison", "poisoned")), # Only in the opening
    "collector": Beast(story.VILLAIN, "Collector", 75, 15, 6, "2d6", 2, 3, 0, 500, will=3, body=4, harm="bludgeoning"),
    **{name: Beast(look=name, **about) for name, about in srd.MONSTERS.items()},
}
BOSSES = ["king", "queen", "glitch"] # Of files. quest_srd.py has more
# What lives in a file
FILES = {
    "moth": "txt doc docx odt rtf pdf md epub pages log", "worm": "csv xls xlsx ods tsv db sqlite json xml",
    "ghost": "png jpg jpeg gif bmp webp heic tif tiff svg psd kra blend", "can": "mp3 wav flac ogg m4a mp4 mkv avi mov webm mid",
    "tank": "exe msi dll bat cmd ps1 appx iso bin", "horse": "torrent dmg img jar apk vrm glb",
    "bug": "py js ts html css c cpp h cs java rs go php lua sh ini cfg", "spike": "url lnk eml msg ics tmp bak",
}
CHESTS = set("zip rar 7z gz tar tgz bz2 xz cab".split())
BEAST_OF = {ending: name for name, endings in FILES.items() for ending in endings.split()}
DEW_CHANCES, SPARE_DEW_CHANCE = (0.2, 0.5, 1.0), 0.05 # For the Dewdrop of Dawn, with each dungeon that was cleared without it
LAIR = "\0lair" # The key of the last boss's place

MADE_UP = ["lost_socks.zip", "final_FINAL_v7.docx", "do_not_open.exe", "grandma_soup.txt", "untitled(12).png", "taxes_maybe.xlsx", "asdfgh.txt", "karaoke_night.mp3", "new_new_plan.md",
           "secret_lair.dwg", "very_important.tmp", "copy_of_copy.pdf", "dragon.bak", "password_is_password.txt", "holiday_1998.jpg", "todo_later.csv", "mystery.bin", "loud_noise.wav",
           "unread.eml", "homework_ate_my_dog.doc", "beans.jpeg", "spaghetti_code.py", "moon_cheese.json", "my_band_demo.mp3", "thing.dll", "old_stuff.7z", "sandwich.svg", "ominous.log"]
TRASH = ["crumpled_draft.txt", "blurry_thumb.jpg", "setup_old.exe", "empty(3).docx", "forgotten.csv", "half_a_song.mp3", "regret.eml", "banana_peel.png", "newfolder(9).ini", "leftovers.zip"]
CAVES = ["the Dusty Partition", "the Cache Catacombs", "the Legacy Mines", "the Sunken Archive", "the Temp Tunnels", "the Bottomless Buffer", "the Cookie Crypt"]
FANCY = ["The {} Depths", "The Vault of {}", "The {} Ruins", "The Crypt of {}", "The Caverns of {}", "The {} Labyrinth"]
CHARMS = ["of Ctrl+Z", "of Dark Mode", "of Low Latency", "of the Blue Screen", "of Infinite Loading", "of Airplane Mode", "of Caps Lock", "of the Last Backup", "of Hidden Files",
          "of 100% Battery", "of Free Wi-Fi", "of the Elder Kernel", "of the Unread Manual"]


# --- Dice ---

@dataclass
class Roll:
    """One throw of the twenty-sided die, with everything that was added."""
    who: str
    label: str
    die: int
    parts: list # [(name, value), ...]
    goal: int
    goal_name: str = ""
    other: int = 0 # The second die, if there was one. The better or worse of both is in die
    why: str = "" # What gave the second one

    @property
    def total(self): return self.die + sum(value for _, value in self.parts)

    @property
    def is_critical(self): return self.die == 20

    @property
    def is_fumble(self): return self.die == 1

    @property
    def works(self): return not self.is_fumble and (self.is_critical or self.total >= self.goal)

    def describe(self):
        added = "".join(f" {'+' if value >= 0 else '-'} {abs(value)} {name}" for name, value in self.parts if value)
        both = f" (not {self.other}, {'advantage' if self.die >= self.other else 'disadvantage'}: {self.why})" if self.other else ""
        return f"d20: {self.die}{both}{added} = {self.total} vs {self.goal}{f' {self.goal_name}' if self.goal_name else ''}"


class Dice:
    def __init__(self, seed=None):
        self.random = random.Random(seed)

    def one(self, sides): return self.random.randint(1, sides)

    def twenty(self, better=(), worse=()):
        """The twenty-sided die. better and worse: the reasons for advantage and disadvantage, which cancel each other. Returns what Roll wants: the die, the other one and why."""
        one = self.one(20)
        if bool(better) == bool(worse): return one, 0, ""
        two = self.one(20)
        return (max(one, two), min(one, two), better[0]) if better else (min(one, two), max(one, two), worse[0])

    def throw(self, dice, times=1):
        """Throws "2d6+1". times: 2 doubles the dice of a critical hit. Returns (total, words)."""
        shown, total = [], 0
        for part in dice.replace("-", "+-").split("+"):
            if "d" in part:
                count, sides = part.split("d")
                thrown = [self.one(int(sides)) for _ in range(int(count or 1) * times)]
                total += sum(thrown)
                shown.append(f"{len(thrown)}d{sides} ({', '.join(map(str, thrown))})")
            elif part:
                total += int(part)
                shown.append(part)
        return total, " + ".join(shown)


def average(dice):
    return sum(int(p.split("d")[0] or 1) * (int(p.split("d")[1]) + 1) / 2 if "d" in p else int(p) for p in dice.replace("-", "+-").split("+") if p)


def modifier(score): return (score - 10) // 2


def level_at(experience):
    level = 1
    while level < TOP_LEVEL and experience >= needed_for(level + 1): level += 1
    return level


def needed_for(level): return 80 * level * (level - 1)


def number_from(*words):
    """The same number for the same words, on every computer and in every run."""
    return int.from_bytes(hashlib.sha256("\0".join(map(str, words)).encode("utf-8", "replace")).digest()[:6], "big")


def roll_stats(dice):
    """Six scores: four six-sided dice each, without the lowest. [(score, the dice), ...], best first."""
    rolls = [sorted((dice.one(6) for _ in range(4)), reverse=True) for _ in STATS]
    return sorted(((sum(thrown[:3]), thrown) for thrown in rolls), reverse=True)


def deal_stats(kind, scores):
    """The best score goes to the stat the class needs most."""
    return dict(zip(KINDS[kind].order, sorted(scores, reverse=True)))


# --- Who is on the board ---

def steps_of(unit, speed):
    """How far it gets in one turn, with everything that is going on."""
    status = unit.status
    if any(name in status for name in ("frozen", "restrained", "held", "asleep")): return 0
    if "slowed" in status: speed = max(1, speed // 2)
    if "hasted" in status: speed *= 2
    return speed - speed // 2 if "prone" in status else speed


def cover_of(unit):
    """What conditions add to armor."""
    status = unit.status
    return (2 if "hasted" in status else 0) + (2 if "faith" in status else 0) + (5 if "barrier" in status else 0) - (2 if "slowed" in status else 0)


@dataclass
class Member:
    """A hero: the user's own, Digit, or someone from the inn."""
    id: str
    name: str
    kind: str
    stats: dict
    title: str = ""
    level: int = 1
    experience: int = 0
    health: int = 0
    energy: int = 0
    points: int = 0 # To spend on stats
    gear: dict = field(default_factory=lambda: gear.no_gear()) # {slot: item or None}, see SLOTS in quest_gear.py
    plays_itself: bool = False
    record: dict = field(default_factory=dict) # kills, damage, healed, hits, misses, criticals, fumbles, falls, biggest
    x: int = 0
    y: int = 0
    status: dict = field(default_factory=dict)
    light: dict = None # What it carries: {"kind", "left"}, see LIGHTS in quest_land.py
    charge: int = land.LAMP_CHARGE # Of the chest lamp. Only Digit has one, and it has nothing to do with the energy for skills
    species: str = "" # See SPECIES in quest_srd.py. Empty in saves from before there were any, until the user picks one
    used: list = field(default_factory=list) # Traits that work once a day
    dark_eyes: int = 0 # Steps that the Darkvision spell still lasts
    quiet: int = 0 # The same for Pass without Trace
    notes: dict = field(default_factory=dict) # Only in a fight: "saves" {status: [stat, difficulty]}, "images", "blur off"
    picture: str = "" # Of somebody from a campaign who looks different, see picture_of_who() in quest_teller.py

    is_foe = False

    def born(self, what, else_=()):
        """Something about its species."""
        return SPECIES.get(self.species, {}).get(what, else_)

    def once(self, trait):
        """Uses up a trait that works once a day, if there is one left."""
        if trait not in self.born("traits") or trait in self.used: return False
        self.used.append(trait)
        return True

    @property
    def worn(self): return [item for item in self.gear.values() if item]

    def gives(self, what):
        """What a shield, a helmet and such add to armor, damage or health."""
        return sum(item.get("gives", {}).get(what, 0) for item in self.worn)

    def perks(self, what):
        """What the magic items it wears have to say about something, see ITEMS in quest_srd.py."""
        items = [srd.ITEMS.get(item["name"], {}) for item in self.worn if item.get("magic")]
        return [item[what] for item in items if item.get(what)]

    @property
    def eyes(self):
        """How far it sees in the dark."""
        own = self.born("eyes", 0) + self.rules.eyes if self.level >= self.rules.eyes_from else self.born("eyes", 0)
        return max(min(8, own + sum(self.perks("eyes"))), *(item.get("eyes", 0) for item in self.worn), land.SPELL_EYES if self.dark_eyes else 0)

    @property
    def glow(self): return max(self.perks("glows"), default=0) # Tiles that something it wears lights up

    @property
    def rules(self): return KINDS[self.kind]

    @property
    def lamp(self): return "" if self.id != "digit" else "glow" if self.title else "lamp" # Digit in another body than the robot's only glows a little

    @property
    def class_name(self): return self.title or " ".join(filter(None, (self.born("title", ""), self.rules.title)))

    @property
    def training(self): return 2 + (self.level - 1) // 4

    def score(self, stat):
        fixed = [score for name, score in self.perks("fixed") if name == stat]
        return max([self.stats[stat] + sum(item["bonus"] for item in self.worn if item.get("stat") == stat), *fixed])

    def mod(self, stat): return modifier(self.score(stat))

    @property
    def most_health(self):
        each = max(1, self.rules.health // 2 + 1 + self.mod("CON"))
        return max(1, self.rules.health + self.mod("CON")) + each * (self.level - 1) + self.born("health", 0) * self.level + self.gives("health")

    @property
    def most_energy(self): return 4 + self.level + sum(self.perks("energy"))

    def bonus(self, slot): return self.gear[slot]["bonus"] if self.gear[slot] else 0

    @property
    def armor(self):
        return (self.rules.armor + min(self.rules.most_dex, self.mod("DEX")) + self.bonus("armor") + self.gives("armor") + sum(self.perks("ward")) + cover_of(self)
                + (4 if "guard" in self.status else 0) + (5 if "hidden" in self.status else 0))

    @property
    def speed(self): return steps_of(self, self.rules.speed + self.born("speed", 0) + sum(self.perks("speed")))

    @property
    def reach(self): return self.rules.reach

    @property
    def dice(self): return self.rules.dice

    @property
    def look(self): return self.rules.look

    @property
    def main(self): return self.rules.order[0]

    @property
    def dodge(self): return self.mod("DEX")

    @property
    def difficulty(self):
        """What a monster has to roll to dodge this hero's magic."""
        return 8 + self.training + self.mod(self.main)

    def save_parts(self, stat):
        """What it adds when it resists something. Everyone is trained in what their class needs most."""
        return [(stat, self.mod(stat)), ("trained", self.training if stat in self.rules.order[:2] else 0), ("ward", sum(self.perks("ward")))]

    def hit_parts(self):
        return [(self.main, self.mod(self.main)), ("training", self.training), ("weapon", self.bonus("weapon")), ("blessing", 2 if "blessed" in self.status else 0)]

    def damage_bonus(self): return self.mod(self.main) + self.bonus("weapon") + self.gives("damage")

    def skill_parts(self, skill):
        stat = SKILLS[skill]
        return [(stat, self.mod(stat)), ("trained", self.training if skill in self.trained else 0)]

    @property
    def trained(self):
        """Its class and its species decide this. A human has one more, in what it's best at."""
        skills, traits = self.rules.trained + (["Perception"] if "keen" in self.born("traits") else []), self.born("traits")
        return skills + [max((s for s in SKILLS if s not in skills), key=lambda s: self.stats[SKILLS[s]])] if "skillful" in traits else skills

    @property
    def skills(self): return [skill for skill in self.rules.skills if skill.level <= self.level]

    @property
    def spells(self):
        """Of its class and its species. The stronger one of the same name."""
        return list({s.name: s for s in SPELLS[self.kind] + SPECIES_MOVES.get(self.species, []) if s.level <= self.level}.values())

    @property
    def moves(self): return self.skills + self.spells

    @property
    def is_up(self): return self.health > 0

    def count(self, what, much=1): self.record[what] = self.record.get(what, 0) + much


@dataclass
class Foe:
    id: str
    name: str # The file's name, or ""
    beast: str
    danger: int
    health: int
    x: int = 0
    y: int = 0
    is_boss: bool = False
    status: dict = field(default_factory=dict)
    turns: int = 0
    left_by: dict = field(default_factory=dict) # Trace of a combo: the id of who left it
    notes: dict = field(default_factory=dict) # Only in a fight: "saves" {status: [stat, difficulty]}, and what its traits remember
    calm: bool = False # An animal of a campaign that doesn't fight

    is_foe = True
    plays_itself = True

    @property
    def rules(self): return BEASTS[self.beast]

    @property
    def label(self): return f"{self.name} ({self.rules.title})" if self.name else self.rules.title

    @property
    def grown(self): return self.danger - 1

    @property
    def most_health(self): return round(self.rules.health * (1 + 0.4 * self.grown))

    @property
    def armor(self): return self.rules.armor + self.grown // 3 + cover_of(self)

    @property
    def speed(self): return steps_of(self, self.rules.speed)

    @property
    def reach(self): return self.rules.reach

    @property
    def dice(self): return self.rules.dice

    @property
    def dodge(self): return self.rules.dex + self.grown // 3

    @property
    def look(self): return "spit" if self.reach > 1 else "bite"

    def save_parts(self, stat): return [(stat, (self.rules.dex if stat == "DEX" else self.rules.body if stat in ("STR", "CON") else self.rules.will) + self.grown // 3)]

    def has(self, trait): return trait in self.rules.traits

    def hit_parts(self): return [("bonus", self.rules.bonus + round(0.7 * self.grown))]

    def damage_bonus(self): return round(1 + 1.3 * self.grown)

    @property
    def worth(self): return round(self.rules.worth * (1 + 0.45 * self.grown))

    @property
    def is_up(self): return self.health > 0


def title_of(unit, shows_names=True):
    """What the log calls it. Without names, a monster is only its kind."""
    return (unit.label if shows_names else unit.rules.title) if unit.is_foe else unit.name


# --- The ground ---

def far(a, b): return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def spot(unit): return unit.x, unit.y


def line(a, b):
    """The tiles between two tiles, without both ends."""
    steps = far(a, b)
    return [(round(a[0] + (b[0] - a[0]) * i / steps), round(a[1] + (b[1] - a[1]) * i / steps)) for i in range(1, steps)]


class Ground:
    """What Realm and Dungeon have in common: a grid with free tiles."""
    cols = rows = 0
    land = None
    mud = frozenset() # Tiles where a spell makes every step count twice

    def is_floor(self, x, y): raise NotImplementedError

    def blocks_sight(self, x, y): return not self.is_floor(x, y)

    def sees(self, a, b): return not any(self.blocks_sight(*tile) for tile in line(a, b))

    def cost(self, x, y): return 1 # Steps to walk onto a tile

    def steps(self, x, y): return self.cost(x, y) + ((x, y) in self.mud)

    def look(self, party): """Finds out what the party sees now."""

    def shows(self, x, y): return True # Whether the party sees this tile now

    def is_dark(self, x, y): return False

    def ways(self, start, most=999, taken=()):
        """{tile: the path to it} for every tile within `most` steps."""
        if self.land or self.mud: return self.slow_ways(start, most, taken)
        found, border = {start: []}, [start]
        for _ in range(most):
            after = []
            for x, y in border:
                for dx, dy in DIRECTIONS:
                    tile = x + dx, y + dy
                    if tile in found or tile in taken or not self.is_floor(*tile): continue
                    if dx and dy and not (self.is_floor(x + dx, y) and self.is_floor(x, y + dy)): continue # Not around corners
                    found[tile] = found[x, y] + [tile]
                    after.append(tile)
            if not after: break
            border = after
        return found

    def slow_ways(self, start, most, taken):
        """The same where some tiles take more than one step."""
        found, best, border = {}, {start: 0}, [(0, 0, start, [])]
        number = 0
        while border:
            cost, _, tile, path = heapq.heappop(border)
            if tile in found: continue
            found[tile] = path
            x, y = tile
            for dx, dy in DIRECTIONS:
                after = x + dx, y + dy
                if after in found or after in taken or not self.is_floor(*after): continue
                if dx and dy and not (self.is_floor(x + dx, y) and self.is_floor(x, y + dy)): continue
                much = cost + self.steps(*after)
                if much > most or much >= best.get(after, 1e9): continue
                best[after], number = much, number + 1
                heapq.heappush(border, (much, number, after, path + [after]))
        return found

    def free_near(self, start, count, taken=()):
        """Free tiles around one, the closest first."""
        return [tile for tile in self.ways(start, 12) if tile not in taken][:count]

    def make_room(self, unit, taken):
        """Someone who gets up again, while somebody else stands on that tile."""
        if spot(unit) in taken: unit.x, unit.y = self.free_near(spot(unit), 1, taken)[0]


class Realm(Ground):
    """The desktop: every icon is a place, and monsters walk between them."""

    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.places = [] # Dicts: key, kind, name, title, x, y, icon (its number or None), path, danger
        self.foes = []
        self.taken = {}
        self.land = {} # {tile: what it is}, see quest_land.py. A tile without an entry is a meadow

    def is_floor(self, x, y): return 0 <= x < self.cols and 0 <= y < self.rows and (x, y) not in self.taken and self.land.get((x, y)) not in land.WALLS

    def blocks_sight(self, x, y): return self.land.get((x, y)) == land.MOUNTAIN # Everything else is low

    def cost(self, x, y): return 2 if self.land.get((x, y)) == land.FOREST else 1

    def at(self, x, y): return self.taken.get((x, y))

    def dry_land(self):
        """A tile from which every place can be reached."""
        return next((t for t, what in sorted(self.land.items()) if what in (land.ROAD, land.BRIDGE)), None) or next((x, y) for x in range(self.cols) for y in range(self.rows) if self.is_floor(x, y))

    def add(self, place):
        self.places.append(place)
        self.taken[place["x"], place["y"]] = place

    def gap(self, x, y):
        """The closest tile that is free for another place."""
        tiles = [(a, b) for a in range(self.cols) for b in range(self.rows) if (a, b) not in self.taken]
        return min(tiles, key=lambda tile: (math.hypot(tile[0] - x, tile[1] - y), tile)) if tiles else None


def kind_of_place(name, is_folder, special, luck):
    """What an icon is in the game. name is "" if the user plays without real names: then only luck decides."""
    if special == "computer": return "castle"
    if special == "bin": return "lair"
    if not name: return ["dungeon", "house", "dungeon", "chest", "house", "shrine", "scroll", "house"][luck % 8]
    if is_folder: return "dungeon"
    ending = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ending in CHESTS: return "chest"
    if ending in FILES["ghost"].split(): return "shrine"
    if ending in FILES["can"].split(): return "stage"
    if ending in FILES["moth"].split() + FILES["worm"].split(): return "scroll"
    return "house"


def make_realm(icons, cols, rows, seed, chapter=1, caves=(), land_seed=None, own=None):
    """icons: dicts with x, y (tiles), name, is_folder, special ("computer", "bin" or "") and path.
    caves: (name, path) of folders that fill up a desktop with few folders.
    own: (places, whether other folders are dungeons too, {kind: name}) of a campaign, see places_for() in quest_teller.py.
    land_seed: for the landscape. Without one, it comes from the icons, so the same desktop gives the same land."""
    realm, luck = Realm(cols, rows), random.Random(seed)
    for number, icon in enumerate(icons[:cols * rows // 3]): # Room to walk
        tile = realm.gap(min(cols - 1, max(0, icon["x"])), min(rows - 1, max(0, icon["y"])))
        name = icon.get("name", "")
        key = f"{number_from(seed, name or number):x}"
        kind = kind_of_place(name, icon.get("is_folder"), icon.get("special"), number_from(seed, name, number))
        if kind in ("castle", "lair") and any(p["kind"] == kind for p in realm.places): kind = "house"
        realm.add({"key": LAIR if kind == "lair" else key, "kind": kind, "name": name, "x": tile[0], "y": tile[1], "icon": icon.get("icon", number), "path": icon.get("path", "")})
    houses = [p for p in realm.places if p["kind"] == "house"]
    luck.shuffle(houses)
    for place, job in zip(houses, ["inn", "shop", "house", "trainer", "gambler", "house", "house", "shop", "gambler", "house", "inn"]): place["kind"] = job
    have = [p["kind"] for p in realm.places]
    missing = [kind for kind in ("castle", "lair", "inn", "shop") if kind not in have]
    names, caves = luck.sample(CAVES, len(CAVES)), list(caves)
    while have.count("dungeon") + len(missing) - sum(k != "dungeon" for k in missing) < 4: missing.append("dungeon")
    for number, kind in enumerate(missing):
        tile = realm.gap(luck.randrange(cols // 5, cols - 1), luck.randrange(1, rows - 1))
        if not tile: break
        name, path = caves.pop(0) if kind == "dungeon" and caves else ("", "")
        realm.add({"key": LAIR if kind == "lair" else f"{number_from(seed, 'extra', name or number):x}", "kind": kind, "name": name, "x": tile[0], "y": tile[1], "icon": None, "path": path})
    titles = story.TITLES
    if own: titles = settle(realm, luck, *own)
    dungeons = sorted((p for p in realm.places if p["kind"] == "dungeon"), key=lambda p: number_from(seed, "order", p["key"]))
    for number, place in enumerate(dungeons):
        if "own" in place: continue
        place["danger"] = (chapter - 1) * 4 + 1 + number % 4
        place["title"] = luck.choice(FANCY).format(place["name"]) if place["name"] else names[number % len(names)][0].upper() + names[number % len(names)][1:]
    for place in realm.places:
        place.setdefault("danger", chapter * 4 + 1 if place["kind"] == "lair" else 0)
        place.setdefault("title", titles.get(place["kind"], "A house"))
    realm.land_seed = land_seed if land_seed is not None else number_from("land", cols, rows, *sorted(f"{i.get('name', '')} {i['x']} {i['y']}" for i in icons))
    land.shape_land(realm, f"{realm.land_seed} {chapter}")
    return realm


def settle(realm, luck, places, usual, names):
    """The places of a campaign move into what the icons made, and get new ground where there isn't enough. Returns the names of all kinds of places."""
    for new in places:
        fitting = [p for p in realm.places if p["kind"] == new["at"] and "own" not in p]
        if new["at"] in ("inn", "shop") and any(p.get("own") for p in realm.places if p["kind"] == new["at"]) and len(fitting) < 2: fitting = []
        place = fitting[0] if fitting else None
        if not place:
            tile = realm.gap(luck.randrange(realm.cols // 5, realm.cols - 1), luck.randrange(1, realm.rows - 1))
            others = [p for p in realm.places if "own" not in p and p["kind"] not in ("castle", "lair", "inn", "shop")]
            if tile:
                place = {"kind": new["at"], "name": "", "x": tile[0], "y": tile[1], "icon": None, "path": ""}
                realm.add(place)
            elif others: place = others[0] # A crowded desktop
            else: continue
        place.update(key=new["key"], kind=new["at"], title=new["title"], own=new["id"], danger=0, path="")
    for place in realm.places:
        if "own" in place: continue
        if place["kind"] == "lair": place.update(kind="house", key="bin") # Nobody lives in the Recycle Bin in this story
        elif place["kind"] == "dungeon" and not usual: place.update(kind="house", path="")
    return {**story.TITLES, **names}


class Dungeon(Ground):
    """One floor of a folder. grid has "#" for rock and "." for floor."""

    def __init__(self, cols, rows, key="", title="", danger=1, depth=1):
        self.cols, self.rows, self.key, self.title, self.danger, self.depth = cols, rows, key, title, danger, depth
        self.grid, self.foes, self.things, self.seen = [], [], [], set()
        self.chests = set() # The tiles that chests and furniture stand on
        self.is_cleared = False
        self.lights = [] # [x, y, how far] of what glows by itself
        self.glow = None # The tiles these light up
        self.bright, self.sight = set(), set() # What is lit now, and what the party sees now
        self.is_day = False # A Daylight spell shines

    def is_floor(self, x, y): return 0 <= x < self.cols and 0 <= y < self.rows and self.grid[y][x] == "." and (x, y) not in self.chests

    def blocks_sight(self, x, y): return not (0 <= x < self.cols and 0 <= y < self.rows) or self.grid[y][x] == "#"

    def add(self, kind, tile, **more):
        self.things.append({"kind": kind, "x": tile[0], "y": tile[1], **more})
        if kind == "chest" or more.get("solid"): self.chests.add(tuple(tile))

    def remove(self, thing):
        self.things.remove(thing)
        self.chests.discard((thing["x"], thing["y"]))

    def reveal(self, thing):
        """Somebody found it."""
        thing["hidden"] = False
        if thing["kind"] == "secret":
            row = self.grid[thing["y"]]
            self.grid = [*self.grid[:thing["y"]], row[:thing["x"]] + "." + row[thing["x"] + 1:], *self.grid[thing["y"] + 1:]]
            self.remove(thing)

    def dig_secret(self, luck, ways):
        """A small room behind a wall, with a hidden door. Nobody needs it, but there's treasure in it."""
        def rock(x, y): return 0 < x < self.cols - 1 and 0 < y < self.rows - 1 and self.grid[y][x] == "#"
        spots = []
        for x, y in ways:
            for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                for side in (1, -1):
                    door = x + dx, y + dy
                    room = [(x + dx * a + dy * b * side, y + dy * a + dx * b * side) for a in (2, 3) for b in (0, 1)]
                    walls = {(a + i, b + j) for a, b in room for i, j in DIRECTIONS} | {(door[0] + dy, door[1] + dx), (door[0] - dy, door[1] - dx)}
                    if rock(*door) and all(rock(*t) for t in room) and all(t == door or t in room or not (0 <= t[0] < self.cols and 0 <= t[1] < self.rows) or self.grid[t[1]][t[0]] == "#" for t in walls): spots.append((door, room))
        if not spots: return
        door, room = luck.choice(sorted(spots))
        rows = [list(row) for row in self.grid]
        for x, y in room: rows[y][x] = "."
        self.grid = ["".join(row) for row in rows]
        self.add("secret", door, hidden=True)
        self.add("chest", room[3], name="", trap=False, mimic=False, tries=0, treasure=True)
        self.add(luck.choice(["potion", "battery", "gold"]), room[2])

    def thing_at(self, x, y): return next((t for t in self.things if (t["x"], t["y"]) == (x, y)), None)

    @property
    def theme(self): return land.theme_of(self.key, self.key == LAIR)

    def around(self, x, y, reach):
        """The tiles that can be seen from this one, in a circle."""
        return {(a, b) for a in range(max(0, x - reach), min(self.cols, x + reach + 1)) for b in range(max(0, y - reach), min(self.rows, y + reach + 1))
                if math.hypot(a - x, b - y) <= reach + 0.5 and self.sees((x, y), (a, b))}

    def is_open(self, x, y):
        """Part of a room, and not of a corridor, which is one tile wide."""
        return any(all(self.grid[b][a] == "." if 0 <= a < self.cols and 0 <= b < self.rows else False for a, b in ((x, y), (x + dx, y), (x, y + dy), (x + dx, y + dy))) for dx in (-1, 1) for dy in (-1, 1))

    def lit_by(self, member):
        """The tiles that someone's light reaches. The lamp fills the whole room, unless it is really big, and throws a shorter beam into corridors."""
        reach, here = land.light_of(member), spot(member)
        if not member.light or member.light["kind"] != "lamp" or not reach: return self.around(*here, reach) if reach else set()
        room, border = {here}, [here] if self.is_open(*here) else []
        while border:
            x, y = border.pop()
            for tile in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if tile not in room and far(tile, here) <= reach and self.is_open(*tile):
                    room.add(tile)
                    border.append(tile)
        def near_room(x, y): return any((x + dx, y + dy) in room for dx, dy in DIRECTIONS) # Its walls
        return {tile for tile in self.around(*here, reach) if math.hypot(tile[0] - here[0], tile[1] - here[1]) <= land.BEAM + 0.5 or tile in room or len(room) > 1 and self.blocks_sight(*tile) and near_room(*tile)}

    def look(self, party):
        """Everyone shares what they see: what is lit and not behind a wall, what is close enough for eyes that see in the dark, and always the tiles next to them."""
        up = [m for m in party if m.is_up] or party
        if self.glow is None: self.glow = set().union(*(self.around(*light) for light in self.lights))
        self.bright = self.glow.union(*(self.lit_by(m) for m in party if land.light_of(m)))
        self.sight = {tile for tile in self.bright if any(self.sees(spot(m), tile) for m in up)}
        for m in up: self.sight |= self.around(m.x, m.y, max(m.eyes, land.EVEN_BLIND)) | {(m.x, m.y)}
        self.is_day = any(m.light and m.light["kind"] == "daylight" for m in party)
        self.seen |= self.sight

    def shows(self, x, y): return (x, y) in self.sight

    def is_dark(self, x, y): return (x, y) not in self.bright

    def save(self):
        return {"cols": self.cols, "rows": self.rows, "key": self.key, "title": self.title, "danger": self.danger, "depth": self.depth, "grid": ["".join(row) for row in self.grid], "start": list(self.start),
                "foes": [asdict(foe) for foe in self.foes], "things": self.things, "seen": sorted(map(list, self.seen)), "is_cleared": self.is_cleared, "lights": self.lights}

    @classmethod
    def load(cls, saved):
        self = cls(saved["cols"], saved["rows"], saved["key"], saved["title"], saved["danger"], saved["depth"])
        self.grid, self.foes = saved["grid"], [Foe(**foe) for foe in saved["foes"]]
        for thing in saved["things"]: self.add(thing["kind"], (thing["x"], thing["y"]), **{key: value for key, value in thing.items() if key not in ("kind", "x", "y")})
        self.seen, self.is_cleared, self.start = {tuple(tile) for tile in saved["seen"]}, saved["is_cleared"], tuple(saved["start"])
        self.lights = [list(light) for light in saved.get("lights", [])]
        return self


def beast_for(name, danger, luck):
    beast = BEAST_OF.get(name.rsplit(".", 1)[-1].lower() if "." in name else "") or luck.choice(["spike", "bug", "moth", "worm"])
    return beast if BEASTS[beast].from_danger <= danger else {"ghost": "moth", "can": "spike", "tank": "bug", "horse": "worm"}[beast]


def make_foe(name, beast, danger, number, is_boss=False):
    foe = Foe(f"foe{number}", name, beast, danger, 0, is_boss=is_boss)
    foe.health = foe.most_health
    return foe


def dig(cols, rows, luck):
    """Rooms on a loose grid, joined by corridors. Returns (grid, rooms), each room as (x, y, wide, tall)."""
    across, down = max(3, min(5, cols // 5)), 3 if rows >= 14 else 2
    wide, tall = cols / across, rows / down
    grid, rooms = [["#"] * cols for _ in range(rows)], {}
    for a in range(across):
        for b in range(down):
            left, top, right, bottom = math.ceil(a * wide), math.ceil(b * tall), math.ceil((a + 1) * wide) - 1, math.ceil((b + 1) * tall) - 1 # One tile of rock between rooms
            w, h = luck.randint(max(2, right - left - 1), max(2, right - left)), luck.randint(max(2, bottom - top - 1), max(2, bottom - top))
            x, y = luck.randint(left, max(left, right - w)), luck.randint(top, max(top, bottom - h))
            rooms[a, b] = x, y, min(w, cols - x), min(h, rows - y)
            for i in range(rooms[a, b][2]):
                for j in range(rooms[a, b][3]): grid[y + j][x + i] = "."
    def middle(room): return room[0] + room[2] // 2, room[1] + room[3] // 2
    def join(one, two):
        (x, y), (goal_x, goal_y) = middle(rooms[one]), middle(rooms[two])
        for sideways in ((True, False) if luck.random() < 0.5 else (False, True)):
            while (x != goal_x) if sideways else (y != goal_y):
                if sideways: x += 1 if goal_x > x else -1
                else: y += 1 if goal_y > y else -1
                grid[y][x] = "."
    pairs = [((a, b), (a + dx, b + dy)) for a, b in rooms for dx, dy in ((1, 0), (0, 1)) if (a + dx, b + dy) in rooms]
    luck.shuffle(pairs)
    group = {room: room for room in rooms}
    for one, two in pairs:
        if group[one] != group[two]:
            join(one, two)
            old, new = group[two], group[one]
            group = {room: new if g == old else g for room, g in group.items()}
        elif luck.random() < 0.18: join(one, two)
    return ["".join(row) for row in grid], list(rooms.values())


def make_dungeon(files, cols, rows, seed, party=1, key="", title="", danger=1, depth=1, is_lair=False, own=((), "")):
    """files: (name, size, is_folder, path) of what is in the folder. Few or none are filled up with made-up ones.
    own: (monsters, boss) of a campaign, by the names they have in BEASTS."""
    luck = random.Random(seed)
    dungeon = Dungeon(cols, rows, key, title, danger, depth)
    dungeon.grid, rooms = dig(cols, rows, luck)
    folders = [f for f in files if f[2]]
    files = [f for f in files if not f[2]]
    biggest = max(files, key=lambda f: f[1], default=None)
    chests = [f for f in files if f[0].rsplit(".", 1)[-1].lower() in CHESTS and f is not biggest]
    names = [f[0] for f in files if f is not biggest and f not in chests]
    luck.shuffle(names)
    names += luck.sample(TRASH if is_lair else MADE_UP, min(len(TRASH if is_lair else MADE_UP), 28))
    names = [name for name in names if name.rsplit(".", 1)[-1] not in CHESTS]

    start = luck.choice([rooms[0], rooms[-1]])
    x, y = start[0] + start[2] // 2, start[1] + start[3] // 2
    dungeon.start = x, y
    dungeon.add("exit", (x, y))
    ways = dungeon.ways((x, y))
    others = sorted((r for r in rooms if r is not start), key=lambda r: len(ways.get((r[0] + r[2] // 2, r[1] + r[3] // 2), [])))
    taken = {(x, y)}

    def place_in(room):
        free = [(a, b) for a in range(room[0], room[0] + room[2]) for b in range(room[1], room[1] + room[3]) if (a, b) in ways and (a, b) not in taken]
        free = [t for t in free if far(t, (x, y)) > land.MONSTER_EYES or not dungeon.sees((x, y), t)] or free # Nobody waits right behind the entrance
        # Not in a doorway, where a chest would block the way
        inside = [t for t in free if sum(dungeon.is_floor(t[0] + dx, t[1] + dy) for dx, dy in DIRECTIONS) >= 5] or free
        tile = luck.choice(inside) if inside else None
        if tile: taken.add(tile)
        return tile

    number = 0
    def put(beast, name, room, is_boss=False):
        nonlocal number
        tile = place_in(room)
        if not tile: return
        foe = make_foe(name, beast, danger, number, is_boss)
        number += 1
        foe.x, foe.y = tile
        dungeon.foes.append(foe)
    def put_file(room):
        name = names.pop(0) if names else luck.choice(TRASH if is_lair else MADE_UP[:3])
        put(beast_for(name, danger, luck), name, room)
    theme = land.theme_of(key, is_lair)
    natives = [name for name in srd.NATIVES[theme] if BEASTS[name].from_danger <= danger]
    lords = [name for name in srd.LORDS.get(theme, []) if BEASTS[name].from_danger <= danger]
    def put_one(room):
        """Half of them crawled out of the files. The others live here."""
        if own[0]: put(luck.choice(own[0]), "", room)
        elif natives and luck.random() < 0.5: put(luck.choice(natives), "", room)
        else: put_file(room)
    boss_room, quiet = others[-1], luck.choice(others[1:-1]) if len(others) > 3 else None
    put(own[1] or ("collector" if is_lair else luck.choice(lords if lords and luck.random() < 0.5 else BOSSES)), "" if is_lair or own[1] else biggest[0] if biggest else luck.choice(MADE_UP), boss_room, True)
    each = 0.7 + 0.6 * party # Monsters in a room
    for room in others[:-1]:
        if room is quiet: continue
        for _ in range(max(1, int(each + luck.random()))):
            put_one(room)
    for _ in range(party - 1): put_one(boss_room)
    if quiet:
        tile = place_in(quiet)
        if tile: dungeon.add("camp", tile)
    for index in range(2 + (luck.random() < 0.4)):
        tile = place_in(luck.choice(others))
        if not tile: continue
        name = chests[index][0] if index < len(chests) else ""
        dungeon.add("chest", tile, name=name, trap=luck.random() < 0.4, mimic=luck.random() < 0.15, tries=0)
        if len(dungeon.ways((x, y))) + len(dungeon.chests) < len(ways): dungeon.remove(dungeon.things[-1]) # It would close off a part
    for _ in range(3):
        tile = place_in(luck.choice(others))
        if tile: dungeon.add(luck.choice(["potion", "potion", "battery", "gold", "torch", "torch"]), tile)
    corners = {tuple(t) for t in taken}
    for _ in range(1 + danger // 3 + (luck.random() < 0.5)): # On the floor, for whoever doesn't look
        free = [t for t in ways if t not in corners and far(t, (x, y)) > 2]
        if free:
            tile = luck.choice(sorted(free))
            corners.add(tile)
            dungeon.add("trap", tile, hidden=True, harm=luck.choice(["piercing", "piercing", "fire", "poison"]))
    if luck.random() < 0.6: dungeon.dig_secret(luck, ways)
    # Lights that were left burning. All other rooms are dark. The way out always has some daylight
    dungeon.lights.append([x, y, 2])
    share = 0.5 if is_lair else land.THEMES[theme]
    for room in others:
        if luck.random() < share: dungeon.lights.append([room[0] + room[2] // 2, room[1] + room[3] // 2, 3])
    dungeon.lights += [[t["x"], t["y"], 3] for t in dungeon.things if t["kind"] == "camp"]
    if not is_lair and depth < 5:
        luck.shuffle(folders)
        for folder in folders[:2]:
            tile = place_in(luck.choice(others[len(others) // 2:]))
            if tile: dungeon.add("stairs", tile, name=folder[0], path=folder[3])
    return dungeon


# --- Fights ---

class Fight:
    """Turns, moves and attacks. All of it can be saved in the middle of a fight."""

    def __init__(self, ground, members, foes, dice, totals, shows_names=True, others=()):
        self.others = [f for f in others if f not in foes] # Monsters that didn't notice. They still stand in the way
        self.ground, self.members, self.foes, self.dice, self.totals, self.shows_names = ground, members, foes, dice, totals, shows_names
        self.order, self.turn, self.round = [], 0, 1
        self.steps_left, self.has_acted = 0, False
        self.has_bonus, self.extra = False, 0 # Whether the bonus action of this turn is used, and attacks that are left besides the action
        self.reacted = [] # The ids of who already hit someone that walked away, since their own last turn
        self.held = {} # Who concentrates: {"name", "status", "on": the ids of who has it}
        self.zones = [] # Spells that lie on the ground, see lay()
        self.loot, self.worth, self.spawned = [], 0, 0
        self.result = ""

    # Who and where

    @property
    def units(self): return self.members + self.foes

    def unit(self, id): return next((u for u in self.units if u.id == id), None)

    @property
    def now(self): return self.unit(self.order[self.turn]) if self.order else None

    @property
    def is_users_turn(self): return bool(not self.result and self.now and not self.now.is_foe and not self.now.plays_itself)

    def taken(self, by=None): return {spot(u) for u in self.units + self.others if u.is_up and u is not by}

    def called(self, unit): return title_of(unit, self.shows_names) if self.is_seen(unit) else "Something in the dark"

    def is_seen(self, unit): return not unit.is_foe or self.ground.shows(*spot(unit))

    def listen(self, unit):
        """Where the noise comes from, if the one whose turn it is sees nobody."""
        foe = min((f for f in self.foes if f.is_up), key=lambda f: math.hypot(f.x - unit.x, f.y - unit.y))
        dx, dy = foe.x - unit.x, foe.y - unit.y
        way = ("above" if dy < 0 else "below") if abs(dy) > 2 * abs(dx) else ("to the left" if dx < 0 else "to the right") if abs(dx) > 2 * abs(dy) else f"{'above' if dy < 0 else 'below'} and {'to the left' if dx < 0 else 'to the right'}"
        return f"Nobody in sight, but something moves {way}, about {far(spot(unit), spot(foe))} tiles away. Click the ? to go there, or press L for light."

    def reachable(self, unit=None):
        """{tile: path} of where it can still go in this turn."""
        unit = unit or self.now
        steps = self.steps_left if unit is self.now else min(self.steps_left, unit.speed)
        if not unit.speed: steps = 0
        return self.ground.ways(spot(unit), steps, self.taken(unit)) if steps > 0 else {spot(unit): []}

    def in_reach(self, start, target, reach): return far(start, spot(target)) <= reach and self.ground.sees(start, spot(target))

    def reach_of(self, unit, skill=None): return skill.reach if skill and skill.reach else unit.reach

    # The course of a fight

    def begin(self, surprised=False):
        events = [{"kind": "fight", "foes": [f.id for f in self.foes], "boss": any(f.is_boss for f in self.foes)}]
        rolls = []
        for unit in self.units:
            if not unit.is_up: continue
            die = self.dice.one(20)
            rolls.append((die + unit.dodge, unit.dodge, self.dice.random.random(), unit.id, die))
        rolls.sort(reverse=True)
        self.order = [roll[3] for roll in rolls]
        events.append({"kind": "log", "text": "Who goes first: " + ", ".join(f"{self.called(self.unit(id))} {total}" for total, _, _, id, _ in rolls)})
        if surprised:
            events.append({"kind": "log", "text": "The monsters didn't hear you coming. They miss their first turn!"})
            for foe in self.foes: foe.status["surprised"] = 1
        self.turn = -1
        return events + self.next_turn()

    def next_turn(self):
        """Ends this turn, and starts the next one of someone who can do something."""
        events = self.shake_off(self.now) if self.turn >= 0 else []
        for _ in range(4 * len(self.order) + 4):
            if self.result: return events
            self.turn += 1
            if self.turn >= len(self.order):
                self.turn, self.round = 0, self.round + 1
            unit = self.now
            if not unit or not unit.is_up: continue
            unit.notes.pop("blur off", None)
            if unit.id in self.reacted: self.reacted.remove(unit.id)
            events += self.regrow(unit)
            for zone in [z for z in self.zones if z["by"] == unit.id]: # It lasts one round less
                zone["rounds"] -= 1
                if zone["rounds"] <= 0: events += self.let_go(unit)
            if unit.is_foe: events += self.suffer(unit)
            if self.result: return events
            if not unit.is_up: continue
            if "poisoned" in unit.status:
                hurt, words = self.dice.throw("1d6")
                events.append({"kind": "log", "text": f"Poison: {words} = {hurt} damage to {self.called(unit)}."})
                events += self.hurt(unit, hurt, None, harm="poison")
                if self.result: return events
            if unit.is_up and "burning" in unit.status:
                hurt, words = self.dice.throw("1d4")
                events.append({"kind": "log", "text": f"Fire: {words} = {hurt} damage to {self.called(unit)}."})
                events += self.hurt(unit, hurt, None, harm="fire")
                if self.result: return events
            asleep = next((name for name in unit.status if name in srd.SKIPS), "")
            skips = "surprised" in unit.status or asleep
            for name in list(unit.status):
                if name in ("frozen", "prone"): continue # Counts for the turn that begins now
                unit.status[name] -= 1
                if unit.status[name] <= 0: del unit.status[name]
            if not unit.is_up: continue
            if skips:
                if asleep: events.append({"kind": "log", "text": f"{self.called(unit)} is {srd.CONDITIONS[asleep].lower()} and does nothing."})
                events += self.shake_off(unit)
                continue
            self.steps_left, self.has_acted, self.has_bonus, self.extra = unit.speed, False, False, 1 if "hasted" in unit.status else 0
            if unit.speed and unit.status.pop("prone", 0): events.append({"kind": "log", "text": f"{self.called(unit)} gets up. That takes half the steps."})
            events += self.burn_down(unit)
            if "frozen" in unit.status:
                events.append({"kind": "log", "text": f"{self.called(unit)} is frozen and can't move."})
                unit.status["frozen"] -= 1
                if unit.status["frozen"] <= 0: del unit.status["frozen"]
                self.steps_left = 0
            if not unit.is_foe and self.round > 1: unit.energy = min(unit.most_energy, unit.energy + 1)
            events.append({"kind": "turn", "id": unit.id})
            if not unit.is_foe and not unit.plays_itself and not any(f.is_up and self.is_seen(f) for f in self.foes): events.append({"kind": "noise", "text": self.listen(unit)})
            return events
        self.result = "lost" # Nobody can do anything. Can't happen, but a fight must end
        return events + [{"kind": "end", "result": self.result}]

    def burn_down(self, unit):
        """A light lasts one round less."""
        events = [] if unit.is_foe else burn(unit)
        if events: self.ground.look(self.members)
        return events

    # What a unit can do

    def move(self, tile):
        path = self.reachable().get(tuple(tile))
        if not path: return []
        unit = self.now
        path, hurts = self.walk_through(unit, path) if unit.is_foe and self.zones else (path, [])
        self.steps_left -= sum(self.ground.steps(*step) for step in path)
        partings, events, walked = self.partings(unit, path), [], []
        for number, tile in enumerate(path): # What it sees on the way counts too
            for foe in partings.get(number, []): # They hit before it is gone
                if self.result or not unit.is_up: break
                if walked: events.append({"kind": "move", "id": unit.id, "path": walked})
                walked = []
                self.reacted.append(foe.id)
                events.append({"kind": "log", "text": f"{self.called(unit)} turns away from {self.called(foe)}, who gets a parting attack."})
                events += self.attack(unit, by=foe)
            if self.result or not unit.is_up or not unit.speed: break # It got no further
            unit.x, unit.y = tile
            walked.append(tile)
            if not unit.is_foe: self.ground.look(self.members)
        if walked: events.append({"kind": "move", "id": unit.id, "path": walked})
        if not unit.speed: self.steps_left = 0
        return events + (hurts if unit.is_up or not unit.is_foe else []) + ([] if unit.is_foe or not unit.is_up or self.result else self.notice(unit))

    def slips_away(self, unit):
        """Some never get a parting attack: rogues from level 2, goblins, and who can't be seen."""
        return "invisible" in unit.status or "hidden" in unit.status or (unit.has("sly") if unit.is_foe else unit.kind == "rogue" and unit.level > 1)

    def partings(self, unit, path):
        """Who may hit someone that walks this way, because it leaves their side: {step: [who, ...]}. Each can do that once a round, and only with a weapon for close fights."""
        if self.slips_away(unit): return {}
        found, done, before = {}, set(self.reacted), spot(unit)
        near = [u for u in self.units if u.is_foe != unit.is_foe and u.is_up and u.reach <= 2 and u.id not in done and not any(s in u.status for s in ("surprised", "afraid", *srd.SKIPS))]
        for number, tile in enumerate(path):
            for other in near:
                if other.id not in done and far(spot(other), before) <= 1 < far(spot(other), tile):
                    done.add(other.id)
                    found.setdefault(number, []).append(other)
            before = tile
        return found

    def notice(self, member):
        """Monsters that weren't in the fight see who comes, and join it."""
        events = []
        for foe in [f for f in self.others if f.is_up and far(spot(f), spot(member)) <= 4 and self.ground.sees(spot(f), spot(member))]:
            self.others.remove(foe)
            self.foes.append(foe)
            self.order.append(foe.id)
            events.append({"kind": "log", "text": f"{self.called(foe)} noticed {member.name} and joins the fight!"})
        return events

    def way_to(self, unit, goal):
        """The whole way to someone, for more than one turn."""
        blocked = {spot(u) for u in self.units if u.is_up and u not in (unit, goal)}
        return self.ground.ways(spot(unit), 99, blocked).get(spot(goal)) or self.ground.ways(spot(unit), 99).get(spot(goal)) or []

    def attack(self, target, skill=None, dice="", by=None):
        """One roll to hit, and the damage. Says it with every part. by: who does it, if it isn't their turn."""
        unit = by or self.now
        better, worse = self.edges(unit, target, skill)
        target.status.pop("glowing", None)
        die, other, why = self.twenty(unit, better, worse)
        told = []
        if not unit.is_foe and die + sum(value for _, value in unit.hit_parts()) < target.armor and unit.once("inspired"):
            told = [{"kind": "log", "text": f"{unit.name} rolled a {die} and tries again! That works once a day."}]
            die, other, why = self.twenty(unit, better, worse)
        roll = Roll(self.called(unit), skill.name if skill else "Attack", die, unit.hit_parts(), target.armor, "armor", other, why)
        events = told + [{"kind": "roll", "roll": roll, "id": unit.id, "target": target.id, "look": skill.look if skill else unit.look}]
        close = far(spot(unit), spot(target)) <= 1
        critical = roll.works and (roll.is_critical or close and any(name in srd.SKIPS for name in target.status)) and (target.is_foe or not target.perks("solid"))
        if not unit.is_foe:
            unit.count("criticals" if roll.is_critical else "fumbles" if roll.is_fumble else "attacks", 1)
            unit.count("hits" if roll.works else "misses")
        if not roll.works: return events + [{"kind": "miss", "id": target.id, "fumble": roll.is_fumble}]
        if "images" in target.status and max(self.dice.one(6) for _ in range(target.notes.get("images", 1))) >= 3:
            target.notes["images"] = target.notes.get("images", 1) - 1
            if target.notes["images"] < 1: del target.status["images"]
            return events + [{"kind": "log", "text": f"That was only a mirror image of {target.name}. {target.notes['images']} left."}, {"kind": "miss", "id": target.id, "fumble": False}]
        dice, notes = [dice or (skill.dice if skill and skill.alone else unit.dice)], []
        if skill and skill.dice and skill.kind == "attack" and not skill.alone: dice.append(skill.dice)
        if unit.is_foe:
            if unit.has("sly") and better and not worse:
                dice.append("1d4")
                notes.append("sly")
        else:
            if unit.kind == "rogue" and (better and not worse or any(m is not unit and m.is_up and far(spot(m), spot(target)) == 1 for m in self.members)):
                dice.append(f"{(unit.level + 1) // 2}d6")
                notes.append("sneak attack")
            if "marked" in target.status:
                dice.append("1d6")
                notes.append("marked")
            if skill and skill.name == "Divine Smite" and target.is_foe and target.has("undead"):
                dice.append("1d8")
                notes.append("undead")
        damage, words = self.dice.throw("+".join(dice), 2 if critical else 1)
        more = unit.damage_bonus()
        damage = max(1, damage + more)
        if more: words += f" {'+' if more > 0 else '-'} {abs(more)}"
        if critical: notes.insert(0, "critical, double dice")
        events.append({"kind": "log", "text": f"Damage: {words} = {damage}{' (' + ', '.join(notes) + ')' if notes else ''}."})
        events += self.hurt(target, damage, unit, critical, harm_of(unit, skill))
        events += self.after_hit(unit, target)
        if skill and skill.status and target.is_up: events += self.afflict(target, skill.status, skill.rounds)
        return events + self.set_off(target, skill, unit)

    def twenty(self, unit, better=(), worse=()):
        """The big die for someone. A halfling rolls a 1 again."""
        die, other, why = self.dice.twenty(better, worse)
        return self.dice.twenty(better, worse) if die == 1 and not unit.is_foe and "lucky" in unit.born("traits") else (die, other, why)

    def edges(self, unit, target, skill=None, at=None):
        """The reasons for advantage and for disadvantage of an attack. at: from another tile than its own."""
        at = at or spot(unit)
        close, better, worse = far(at, spot(target)) <= 1, [], []
        better += [why for name, why in srd.EASY_TO_HIT.items() if name in target.status]
        worse += [why for name, why in srd.HARD_TO_AIM.items() if name in unit.status]
        if "prone" in target.status: (better if close else worse).append("it's on the ground")
        if "invisible" in unit.status: better.append("nobody sees it coming")
        if "invisible" in target.status: worse.append("it can't see you")
        if self.reach_of(unit, skill) > 2 and any(u.is_foe != unit.is_foe and u.is_up and far(at, spot(u)) <= 1 and not any(name in srd.SKIPS for name in u.status) for u in self.units): worse.append("an enemy is too close to aim")
        if unit.is_foe:
            if unit.has("pack") and any(f is not unit and f.is_up and far(spot(f), spot(target)) <= 1 for f in self.foes): better.append("it hunts in a pack")
            if not self.is_seen(unit): better.append("it comes out of the dark")
            if unit.has("hates sun") and getattr(self.ground, "is_day", False) and not self.ground.is_dark(*at): worse.append("it hates daylight")
            if target.perks("blurs") and not target.notes.get("blur off"): worse.append("the cloak plays tricks")
        return better, worse

    def after_hit(self, unit, target):
        """What else a hit does: magic weapons, and the habits of monsters."""
        if not target.is_up or self.result: return []
        events = []
        if not unit.is_foe:
            weapon = unit.gear["weapon"]
            magic = srd.ITEMS.get(weapon["name"], {}) if weapon and weapon.get("magic") else {}
            only = magic.get("only")
            if magic.get("dice") and (not only or only == "boss" and target.is_boss or target.has(only)):
                damage, words = self.dice.throw(magic["dice"])
                events.append({"kind": "log", "text": f"{weapon['name']}: {words} = {damage} more."})
                events += self.hurt(target, damage, unit, harm=magic["harm"])
            return events
        goal = 11 + unit.danger // 2
        if unit.has("drains") and target.energy:
            target.energy -= 1
            events.append({"kind": "log", "text": f"{target.name} feels weak, and loses 1 energy."})
        if unit.has("venom"):
            damage, words = self.dice.throw(f"{1 + unit.danger // 4}d6")
            events.append({"kind": "log", "text": f"Poison: {words} = {damage}."})
            events += self.dodge(target, damage, goal, unit, "poison", "CON")
            if not target.is_up or self.result: return events
        if unit.has("charges") and unit.notes.pop("ran", 0) >= 3:
            damage, words = self.dice.throw("1d8")
            events.append({"kind": "log", "text": f"It came running: {words} = {damage} more."})
            events += self.hurt(target, damage, unit, harm="piercing")
            if target.is_up: events += self.try_to(target, "prone", 1, "STR", goal)
        elif unit.has("knocks") and "prone" not in target.status: events += self.try_to(target, "prone", 1, "STR", goal - 1)
        elif unit.has("grabs") and "restrained" not in target.status: events += self.try_to(target, "restrained", 3, "STR", goal)
        return events

    # Saves, conditions, and spells that last

    def resist(self, unit, stat, goal, what=""):
        """A save. what: the condition it would get. Returns (it worked, events)."""
        if stat in ("STR", "DEX") and any(name in srd.SKIPS for name in unit.status): return False, []
        better = [f"{unit.born('title').lower()}s are hard to fool"] if not unit.is_foe and (stat in unit.born("saves") or what == "afraid" and "brave" in unit.born("traits")) else []
        die, other, why = self.twenty(unit, better, ["it's restrained"] if stat == "DEX" and "restrained" in unit.status else ())
        roll = Roll(self.called(unit), "Dodge" if stat == "DEX" else "Save", die, unit.save_parts(stat), goal, "", other, why)
        works, events = roll.works, [{"kind": "log", "text": f"{roll.who} {'dodges' if stat == 'DEX' else 'resists with ' + stat}: {roll.describe()}. {'It works.' if roll.works else 'No.'}"}]
        if not works and what and getattr(unit, "is_boss", False) and unit.notes.get("grit", 0) < 1 + unit.danger // 5: # Or one spell would decide the fight
            unit.notes["grit"] = unit.notes.get("grit", 0) + 1
            return True, events + [{"kind": "log", "text": f"{self.called(unit)} is too stubborn and shrugs it off. That won't work forever."}]
        return works, events

    def afflict(self, target, status, rounds, stat="", goal=0, by=None):
        """Gives a condition. With a stat, the target tries to get rid of it at the end of each of its turns."""
        if target.is_foe and (status in target.rules.immune or status == "poisoned" and "poison" in target.rules.immune): return [{"kind": "log", "text": f"{self.called(target)} can't be {STATUSES[status].lower()}."}]
        target.status[status] = rounds
        if stat: target.notes.setdefault("saves", {})[status] = [stat, goal]
        if by and by.id in self.held and target.id not in self.held[by.id]["on"]: self.held[by.id]["on"].append(target.id)
        return [{"kind": "status", "id": target.id, "status": status}]

    def try_to(self, target, status, rounds, stat, goal, by=None):
        """A condition, unless the target resists."""
        if target.is_foe and status in target.rules.immune: return self.afflict(target, status, rounds)
        works, events = self.resist(target, stat, goal, status)
        return events + ([] if works else self.afflict(target, status, rounds, "" if status == "prone" else stat, goal, by))

    def shake_off(self, unit):
        """The end of a turn: another try against everything that holds it."""
        if not unit or not unit.is_up or self.result: return []
        events, saves = [], unit.notes.get("saves", {})
        for status, (stat, goal) in list(saves.items()):
            if status in unit.status:
                works, tried = self.resist(unit, stat, goal) if status not in srd.SKIPS or stat not in ("STR", "DEX") else (False, [])
                events += tried
                if not works: continue
                del unit.status[status]
                events.append({"kind": "log", "text": f"{self.called(unit)} is no longer {STATUSES[status].lower()}."})
            del saves[status]
        return events

    def let_go(self, unit, why=""):
        """The end of a spell that needs concentration."""
        spell = self.held.pop(unit.id, None)
        if not spell: return []
        for other in [self.unit(id) for id in spell["on"]]:
            if not other: continue
            other.status.pop(spell["status"], None)
            other.notes.get("saves", {}).pop(spell["status"], None)
        self.zones = [zone for zone in self.zones if zone["by"] != unit.id]
        self.lay()
        return [{"kind": "log", "text": f"{why or unit.name + ' lets go'}: {spell['name']} ends."}]

    def lay(self):
        """After a zone came or went: webs, roots and thorns slow everyone down."""
        self.ground.mud = frozenset(tile for zone in self.zones if not zone["follows"] for tile in self.tiles_of(zone))

    def tiles_of(self, zone):
        if not zone["follows"]: return {tuple(tile) for tile in zone["tiles"]}
        by = self.unit(zone["by"])
        return {tile for tile in self.area_around(spot(by), zone["radius"])} if by else set()

    def area_around(self, middle, radius):
        return {(x, y) for x in range(middle[0] - radius, middle[0] + radius + 1) for y in range(middle[1] - radius, middle[1] + radius + 1) if self.ground.is_floor(x, y) and self.ground.sees(middle, (x, y))}

    def suffer(self, foe):
        """A monster starts its turn in a zone."""
        events = []
        for zone in list(self.zones):
            if self.result or not foe.is_up or spot(foe) not in self.tiles_of(zone): continue
            by = self.unit(zone["by"])
            if zone["dice"] and zone["save"]:
                damage, words = self.dice.throw(zone["dice"])
                works, tried = self.resist(foe, zone["save"], zone["goal"])
                events += [{"kind": "log", "text": f"{zone['name']}: {words} = {damage}."}] + tried + self.hurt(foe, max(1, damage // 2 if works else damage), by, harm="radiant")
            elif zone["status"] and zone["status"] not in foe.status: events += self.try_to(foe, zone["status"], zone["rounds"], zone["save"], zone["goal"], by)
        return events

    def walk_through(self, foe, path):
        """How far a monster really gets through webs and thorns. Returns (the path, events)."""
        events, thorns = [], 0
        for number, tile in enumerate(path):
            before = path[number - 1] if number else spot(foe)
            for zone in self.zones:
                tiles = self.tiles_of(zone)
                if tile not in tiles: continue
                if zone["dice"] and not zone["save"]: thorns += 1
                elif zone["status"] and before not in tiles:
                    events += self.try_to(foe, zone["status"], zone["rounds"], zone["save"], zone["goal"], self.unit(zone["by"]))
                    if zone["status"] in foe.status: path = path[:number + 1]
            if number + 1 >= len(path): break
        if thorns:
            zone = next(z for z in self.zones if z["dice"] and not z["save"])
            damage, words = self.dice.throw("+".join([zone["dice"]] * thorns))
            events.append({"kind": "log", "text": f"{zone['name']}, {thorns} tile{'s' if thorns > 1 else ''}: {words} = {damage}."})
            events += self.hurt(foe, damage, self.unit(zone["by"]), harm="piercing")
        return path, events

    def regrow(self, unit):
        """Trolls, and whoever wears the ring."""
        if unit.is_foe:
            if not unit.has("regrows") or unit.notes.pop("burned", 0) or unit.health >= unit.most_health: return []
            much = max(3, unit.most_health // 12)
        else:
            if not unit.perks("regrows") or unit.health >= unit.most_health: return []
            much = 1 + unit.level // 3
        before, unit.health = unit.health, min(unit.most_health, unit.health + much)
        return [{"kind": "heal", "id": unit.id, "amount": unit.health - before, "health": unit.health}] + ([{"kind": "log", "text": f"The wounds of {self.called(unit)} close. Fire or acid would stop that."}] if unit.is_foe else [])

    def in_area(self, skill, start, tile, where):
        """Whether an area that is cast from start at a tile reaches where."""
        if not skill.shape: return far(where, tile) <= skill.radius and self.ground.sees(tile, where)
        dx, dy, x, y = tile[0] - start[0], tile[1] - start[1], where[0] - start[0], where[1] - start[1]
        long, away = math.hypot(dx, dy), math.hypot(x, y)
        if not long or not away or away > skill.reach + 0.5: return False
        along = (x * dx + y * dy) / long
        fits = along > 0 and abs(x * dy - y * dx) / long <= 0.6 if skill.shape == "line" else along / away >= 0.84
        return fits and self.ground.sees(start, where)

    def set_off(self, target, skill, by):
        """After a skill hit: a combo with the trace that is on the monster, or else a new trace."""
        if self.result or not skill or by.is_foe or not target.is_foe: return []
        combo = find_combo(target, skill)
        if not target.is_up: return []
        if not combo:
            trace = TRACES.get(skill.look)
            if trace:
                is_new = trace not in target.status
                target.status[trace], target.left_by[trace] = TRACE_ROUNDS, by.id
                return [{"kind": "status", "id": target.id, "status": trace}] if is_new else []
            if skill.status: target.left_by[skill.status] = by.id
            return []
        del target.status[combo.trace]
        friend = self.unit(target.left_by.pop(combo.trace, "")) or by
        damage, words = self.dice.throw(combo.dice + ("+" + TEAM_DICE if friend is not by else ""))
        by.count("combos")
        self.totals["combos"] = self.totals.get("combos", 0) + 1
        known = self.totals.setdefault("known_combos", {})
        known[combo.name] = known.get(combo.name, 0) + 1
        events = [{"kind": "combo", "id": by.id, "target": target.id, "name": combo.name, "is_new": known[combo.name] == 1, "friend": friend.name if friend is not by else "", "look": skill.look, "tile": spot(target), "radius": 1 if combo.effect == "splash" else 0},
                  {"kind": "log", "text": f"{combo.name}: {words} = {damage}{f' ({friend.name} and {by.name} together, {TEAM_DICE} more)' if friend is not by else ''}."}]
        near = [f for f in self.foes if f.is_up and f is not target and far(spot(f), spot(target)) <= 1] if combo.effect == "splash" else []
        events += self.hurt(target, damage, by)
        for foe in near:
            if not self.result: events += self.hurt(foe, max(1, damage // 2), by)
        if combo.effect == "stun" and target.is_up and not target.is_boss: # A boss doesn't fall for that
            target.status["surprised"] = 1
            events.append({"kind": "log", "text": f"{self.called(target)} misses a turn."})
        if combo.effect == "heal" and not self.result: events += self.heal(by, "1d8", by)
        return events

    def hurt(self, target, damage, by, critical=False, harm=""):
        told = []
        if harm and target.is_foe:
            rules = target.rules
            known = self.totals.setdefault("lore", {}).setdefault(target.beast, [])
            if harm not in known and harm in (*rules.immune, *rules.weak, *rules.resists): known.append(harm)
            if harm in rules.immune: return [{"kind": "log", "text": f"{self.called(target)} doesn't mind {harm} damage at all."}]
            if harm in rules.weak: damage, told = 2 * damage, [{"kind": "log", "text": f"{self.called(target)} can't stand {harm} damage. Double!"}]
            elif harm in rules.resists: damage, told = max(1, damage // 2), [{"kind": "log", "text": f"{self.called(target)} shrugs off half of the {harm} damage."}]
            if harm in ("fire", "acid") and target.has("regrows"): target.notes["burned"] = 1
        elif harm and not target.is_foe and (harm in target.perks("resists") or harm in target.born("resists")): damage, told = max(1, damage // 2), [{"kind": "log", "text": f"{target.name} only feels half of the {harm} damage."}]
        if not target.is_foe and by and "stone" in target.born("traits") and not target.notes.get("stone") and damage > 0.2 * target.most_health:
            target.notes["stone"] = 1
            less, words = self.dice.throw("1d12")
            less = max(1, less + target.mod("CON"))
            damage = max(0, damage - less)
            told.append({"kind": "log", "text": f"{target.name} is hard as stone: {words} + CON = {less} less damage."})
        if not target.is_foe and damage >= target.health and target.once("relentless"):
            damage = target.health - 1
            told.append({"kind": "log", "text": f"{target.name} refuses to fall, and stands with 1 health! That works once a day."})
        if damage >= target.health and target.is_foe and target.has("stubborn") and not critical and harm != "radiant" and not target.notes.get("got up"):
            target.notes["got up"] = 1
            works, tried = self.resist(target, "CON", 5 + damage)
            told += tried
            if works:
                damage = target.health - 1
                told.append({"kind": "log", "text": f"{self.called(target)} just won't stay down!"})
        damage = min(damage, target.health)
        target.health -= damage
        if by and not by.is_foe:
            by.count("damage", damage)
            by.record["biggest"] = max(by.record.get("biggest", 0), damage)
            self.totals["damage"] = self.totals.get("damage", 0) + damage
        events = told + [{"kind": "hit", "id": target.id, "damage": damage, "health": target.health, "critical": critical}]
        target.notes["blur off"] = 1
        if target.is_up:
            if target.status.pop("asleep", 0): events.append({"kind": "log", "text": f"{self.called(target)} wakes up."})
            if target.id in self.held and damage:
                works, tried = self.resist(target, "CON", max(10, damage // 2))
                events += tried + ([] if works else self.let_go(target, f"{target.name} loses focus"))
            return events
        events += self.let_go(target, f"{target.name} falls")
        target.status.clear()
        target.notes.clear()
        events.append({"kind": "fall", "id": target.id, "is_foe": target.is_foe, "boss": getattr(target, "is_boss", False)})
        if target.is_foe:
            self.worth += target.worth
            self.loot.append(target)
            self.totals["monsters"] = self.totals.get("monsters", 0) + 1
            kinds = self.totals.setdefault("kinds", {})
            kinds[target.beast] = kinds.get(target.beast, 0) + 1
            if by and not by.is_foe: by.count("kills")
            if target.beast == "horse": events += self.join("bug", 2, target)
            if target.has("bursts"): events += self.burst(target)
        else:
            target.count("falls")
        if self.result: return events # Something that burst has ended it
        if not any(f.is_up for f in self.foes): self.result = "won"
        elif not any(m.is_up for m in self.members): self.result = "lost"
        if self.result: events.append({"kind": "end", "result": self.result})
        elif not target.is_foe: self.ground.look(self.members)
        return events

    def burst(self, foe):
        """A magmin goes out with a bang, and doesn't care who stands there."""
        damage, words = self.dice.throw(f"{2 + foe.danger // 4}d4")
        events = [{"kind": "skill", "id": foe.id, "name": "Boom!", "look": "fire", "tile": spot(foe), "radius": 1}, {"kind": "log", "text": f"It explodes: {words} = {damage} fire damage."}]
        for unit in [u for u in self.units if u is not foe and u.is_up and far(spot(u), spot(foe)) <= 1]:
            if not self.result and unit.is_up: events += self.dodge(unit, damage, 11 + foe.danger // 2, None, "fire")
        return events

    def join(self, beast, count, by):
        """More monsters come."""
        events = []
        for tile in self.ground.free_near(spot(by), count, self.taken()):
            self.spawned += 1
            foe = make_foe("", beast, max(1, by.danger - 1), f"+{self.spawned}-{by.id}")
            foe.x, foe.y = tile
            foe.status["surprised"] = 1 # Not in the round it comes
            self.foes.append(foe)
            self.order.append(foe.id)
            events.append({"kind": "spawn", "id": foe.id})
        if events: events.append({"kind": "log", "text": f"{len(events)} more {BEASTS[beast].title.lower()}{'s' if len(events) > 1 else ''} crawl{'' if len(events) > 1 else 's'} out!"})
        return events

    def why_not(self, skill, target=None):
        """Why the unit whose turn it is can't use this now, or ""."""
        unit = self.now
        if skill and skill.kind == "utility": return f"{skill.name} is for outside of a fight. Press L there."
        if skill and skill.bonus:
            if self.has_bonus: return "You can only do one quick thing like that in a turn."
            if skill.kind == "again" and not self.has_acted: return "Act first. This gives you a second action."
        elif self.has_acted and (skill or not self.extra): return "You already acted in this turn. You can still move, or end the turn."
        if skill and unit.energy < skill.cost: return f"{skill.name} needs {skill.cost} energy, and {unit.name} has {unit.energy}."
        if target is None: return ""
        if not self.is_seen(target): return "It's too dark to see anything there."
        if not self.in_reach(spot(unit), target, self.reach_of(unit, skill)): return "That's out of reach."
        return ""

    def can_do_more(self):
        """Whether anything but walking is left in this turn."""
        return not self.has_acted or self.extra > 0 and bool(self.targets()) or any(s.bonus and not self.why_not(s) for s in self.now.moves)

    def targets(self, skill=None):
        """The units that an attack or skill can be used on from here."""
        unit = self.now
        reach = self.reach_of(unit, skill)
        kind = skill.kind if skill else "attack"
        if kind in ("attack", "chain", "area", "missiles", "hex", "zone") and not (kind in ("area", "zone") and not skill.reach):
            return [f for f in (self.members if unit.is_foe else self.foes) if f.is_up and self.is_seen(f) and self.in_reach(spot(unit), f, reach)]
        if kind == "boon": return [m for m in self.members if m.is_up and skill.status not in m.status and self.in_reach(spot(unit), m, reach)]
        if kind == "heal": return [m for m in self.members if (m.is_up or skill.lifts) and m.health < m.most_health and (m is unit or skill.reach and self.in_reach(spot(unit), m, reach))]
        if kind == "revive": return [m for m in self.members if not m.is_up and self.in_reach(spot(unit), m, reach)]
        return []

    def use(self, skill=None, target=None, tile=None):
        """An attack (without a skill), or a skill. Areas need a tile, or a target to aim at. Returns the events, or [] if it isn't possible."""
        unit = self.now
        if self.why_not(skill): return []
        kind = skill.kind if skill else "attack"
        if kind in ("attack", "chain", "heal", "revive", "missiles", "hex", "boon") and target not in self.targets(skill): return []
        if kind in ("area", "zone", "step"):
            tile = spot(unit) if not skill.reach else tuple(tile) if tile else spot(target) if target else None
            if tile is None or skill.reach and (far(spot(unit), tile) > skill.reach or self.ground.blocks_sight(*tile) or not self.ground.sees(spot(unit), tile)): return []
            if skill.shape and tile == spot(unit) or kind == "step" and (not self.ground.is_floor(*tile) or not self.ground.shows(*tile) or tile in self.taken()): return []
        if skill and skill.bonus: self.has_bonus = True
        elif self.has_acted: self.extra -= 1
        else: self.has_acted = True
        was_unseen = "invisible" in unit.status
        if skill:
            unit.energy -= skill.cost
            unit.count("skills")
        events = [{"kind": "skill", "id": unit.id, "name": skill.name, "look": skill.look, "tile": tile or (spot(target) if target else spot(unit)), "radius": skill.radius}] if skill else []
        if skill and skill.shape: events[0].update(tile=tile, radius=0, tiles=[[x, y] for x in range(self.ground.cols) for y in range(self.ground.rows) if not self.ground.blocks_sight(x, y) and self.in_area(skill, spot(unit), tile, (x, y))])
        if skill and skill.holds:
            events += self.let_go(unit)
            self.held[unit.id] = {"name": skill.name, "status": skill.status, "on": []}
        goal = 0 if unit.is_foe else unit.difficulty
        if kind == "attack":
            for _ in range(skill.times if skill else 1):
                if target.is_up and not self.result: events += self.attack(target, skill)
        elif kind == "chain":
            hit, here = [target], target
            while len(hit) < skill.times:
                near = [f for f in self.foes if f.is_up and f not in hit and self.is_seen(f) and far(spot(f), spot(here)) <= 4]
                if not near: break
                here = min(near, key=lambda f: far(spot(f), spot(here)))
                hit.append(here)
            for foe in hit:
                if not self.result: events += self.attack(foe, skill, skill.dice)
        elif kind == "missiles":
            damage, words = self.dice.throw("+".join([skill.dice] * (skill.times + (unit.level - 1) // 4)))
            events.append({"kind": "log", "text": f"{skill.name}: {words} = {damage}. It never misses."})
            events += self.hurt(target, damage, unit, harm=harm_of(unit, skill))
        elif kind == "hex":
            works, tried = self.resist(target, skill.save, goal, skill.status)
            events += tried
            if skill.dice and not works:
                damage, words = self.dice.throw(skill.dice)
                events.append({"kind": "log", "text": f"{skill.name}: {words} = {damage}."})
                events += self.hurt(target, damage, unit, harm=harm_of(unit, skill))
            elif skill.status and not works: events += self.afflict(target, skill.status, skill.rounds, skill.save, goal, unit)
        elif kind == "boon":
            events += self.afflict(target, skill.status, skill.rounds, by=unit)
            if skill.status == "hasted" and target is unit: self.extra = 1
        elif kind == "step":
            unit.x, unit.y = tile
            self.ground.look(self.members)
            events += [{"kind": "move", "id": unit.id, "path": [tile]}] + self.notice(unit)
        elif kind == "again": self.has_acted = False
        elif kind == "rush": self.steps_left += unit.speed
        elif kind == "zone":
            self.zones.append({"name": skill.name, "by": unit.id, "look": skill.look, "tiles": sorted(map(list, self.area_around(tile, skill.radius))), "follows": not skill.reach, "radius": skill.radius,
                               "save": skill.save, "goal": goal, "status": skill.status, "dice": skill.dice, "rounds": skill.rounds})
            self.lay()
            for foe in [f for f in self.foes if f.is_up and skill.status and list(spot(f)) in self.zones[-1]["tiles"]]: events += self.try_to(foe, skill.status, skill.rounds, skill.save, goal, unit)
        elif kind == "area" and not skill.dice:
            for foe in [f for f in self.foes if f.is_up and self.in_area(skill, spot(unit), tile, spot(f))]:
                before = skill.status in foe.status
                events += self.try_to(foe, skill.status, skill.rounds, skill.save, goal, unit)
                if not before and skill.status in foe.status and skill.status != "asleep": events += self.set_off(foe, skill, unit)
        elif kind == "area":
            damage, words = self.dice.throw(skill.dice)
            damage += unit.mod(unit.main)
            events.append({"kind": "log", "text": f"{skill.name}: {words} {'+' if unit.mod(unit.main) >= 0 else '-'} {abs(unit.mod(unit.main))} = {damage}. To dodge half, monsters need {unit.difficulty}."})
            for foe in [f for f in self.foes if f.is_up and self.in_area(skill, spot(unit), tile, spot(f))]:
                events += self.dodge(foe, damage, unit.difficulty, unit, harm_of(unit, skill), skill.save or "DEX") + self.set_off(foe, skill, unit)
        elif kind == "heal": events += self.heal(target, skill.dice, unit)
        elif kind == "heal all":
            for member in self.members:
                if member.is_up or skill.lifts: events += self.heal(member, skill.dice, unit)
        elif kind == "buff":
            for member in (self.members if skill.radius else [unit]):
                if not member.is_up: continue
                member.status[skill.status] = skill.rounds + (1 if member is unit and skill.rounds > 1 else 0)
                if skill.status == "images": member.notes["images"] = 3
                events.append({"kind": "status", "id": member.id, "status": skill.status})
        elif kind == "revive":
            target.health = target.most_health // 2
            self.ground.make_room(target, self.taken(target))
            self.ground.look(self.members)
            events.append({"kind": "rise", "id": target.id, "health": target.health})
        if was_unseen and kind not in ("step", "again", "rush"): # Whoever does something is seen
            unit.status.pop("invisible", None)
            for caster in [self.unit(id) for id, spell in self.held.items() if spell["status"] == "invisible" and unit.id in spell["on"]]: events += self.let_go(caster, f"{unit.name} can be seen again")
        if unit.id in self.held and not self.held[unit.id]["on"] and not any(zone["by"] == unit.id for zone in self.zones): del self.held[unit.id] # Nobody was caught
        return events

    def dodge(self, target, damage, difficulty, by, harm="", stat="DEX"):
        """Damage, or half of it for whoever is quick or tough enough."""
        if self.result: return []
        works, events = self.resist(target, stat, difficulty)
        return events + self.hurt(target, max(1, damage // 2 if works else damage), by, harm=harm)

    def heal(self, target, dice, by):
        healed, words = self.dice.throw(dice)
        more = max(0, by.mod("WIS")) + by.level if by else 0
        healed += more
        before, was_down = target.health, not target.is_up
        if was_down: self.ground.make_room(target, self.taken(target))
        target.health = min(target.most_health, target.health + healed)
        if was_down: self.ground.look(self.members)
        if by: by.count("healed", target.health - before)
        return ([{"kind": "rise", "id": target.id, "health": target.health}] if was_down else []) + [{"kind": "heal", "id": target.id, "amount": target.health - before, "health": target.health},
                {"kind": "log", "text": f"{words}{f' + {more}' if more else ''} = {healed}. {target.name} is at {target.health} of {target.most_health}."}]

    def drink(self, bag, what, target=None):
        """A potion or battery from the bag, for the unit or for a friend next to it."""
        unit = self.now
        target = target or unit
        if self.has_acted or bag.get(what, 0) < 1 or far(spot(unit), spot(target)) > 1: return []
        if what == "potions" and target.is_up and target.health >= target.most_health: return []
        self.has_acted = True
        if not target.is_up: self.ground.make_room(target, self.taken(target))
        events = give(self.dice, bag, what, target)
        self.ground.look(self.members)
        return events

    def flee(self):
        """The one whose turn it is leads everyone out. Costs the turn if it fails."""
        unit = self.now
        if self.has_acted: return []
        self.has_acted = True
        difficulty = 11 + max(f.danger for f in self.foes if f.is_up) // 2
        roll = Roll(unit.name, "Run away (Stealth)", self.dice.one(20), unit.skill_parts("Stealth"), difficulty)
        events = [{"kind": "roll", "roll": roll, "id": unit.id, "look": ""}]
        if not roll.works: return events + [{"kind": "log", "text": "They block the way!"}]
        self.result = "fled"
        return events + [{"kind": "end", "result": "fled"}]

    # Playing by itself: Digit, monsters, and the tests

    def play(self):
        """The next thing the unit does by itself. Call it until the turn is over."""
        unit = self.now
        if self.result or not unit: return []
        return self.play_foe(unit) if unit.is_foe else self.play_member(unit)

    def play_foe(self, foe):
        up = [m for m in self.members if m.is_up]
        ways = self.reachable(foe)
        def tempting(member):
            return (far(spot(foe), spot(member)) - (6 if "guard" in member.status else 0) + (6 if "hidden" in member.status else 0) + (30 if "invisible" in member.status else 0) + 2 * member.health / member.most_health)
        goals = sorted(up, key=tempting)
        if self.has_acted: return self.next_turn()
        foe.turns += 1
        if "afraid" in foe.status: # As far away as it gets
            self.has_acted = True
            tile = max(ways, key=lambda t: (min(far(t, spot(m)) for m in up), -len(ways[t])))
            return [{"kind": "log", "text": f"{self.called(foe)} runs away in fear."}] + self.move(tile)
        if foe.has("webs") and foe.turns % 3 == 1:
            goal = next((g for g in goals if "restrained" not in g.status and "invisible" not in g.status and self.in_reach(spot(foe), g, 5)), None)
            if goal:
                self.has_acted = True
                return [{"kind": "skill", "id": foe.id, "name": "Web", "look": "web", "tile": spot(goal), "radius": 0}] + self.try_to(goal, "restrained", 3, "DEX", 11 + foe.danger // 2)
        if foe.has("scares") and foe.turns % 3 == 1:
            goal = next((g for g in goals if "afraid" not in g.status and "invisible" not in g.status and self.in_reach(spot(foe), g, 4)), None)
            if goal:
                self.has_acted = True
                return [{"kind": "skill", "id": foe.id, "name": "Boo!", "look": "smoke", "tile": spot(goal), "radius": 0}] + self.try_to(goal, "afraid", 3, "WIS", 11 + foe.danger // 2)
        if (foe.is_boss or foe.rules.special) and foe.turns % 3 == 0:
            special = self.play_boss(foe, goals[0])
            if special:
                self.has_acted = True
                return special
        for goal in goals:
            tiles = [tile for tile in ways if self.in_reach(tile, goal, foe.reach)]
            if not tiles: continue
            tile = min(tiles, key=lambda t: (len(ways[t]), -far(t, spot(goal))) if foe.reach == 1 else (min(far(t, spot(m)) for m in up) < 2, len(self.partings(foe, ways[t])), len(ways[t])))
            foe.notes["ran"] = len(ways[tile])
            events = self.move(tile)
            self.has_acted = True
            if self.result or not foe.is_up or not self.in_reach(spot(foe), goal, foe.reach): return events # A web, or thorns
            for _ in range(2 if foe.has("twice") else 1):
                if goal.is_up and not self.result: events += self.attack(goal)
            return events
        # Too far for now, so it comes closer
        self.has_acted = True
        path = [tile for tile in self.way_to(foe, goals[0]) if tile in ways] # As far along the way as it gets
        if path: return self.move(path[-1])
        closer = min(ways, key=lambda t: far(t, spot(goals[0])))
        return self.move(closer) or self.next_turn()

    def play_boss(self, foe, goal):
        special, name = foe.rules.special, foe.rules.special_name
        if special == "none": return []
        if special == "breath": return self.breathe(foe, goal, name)
        if special == "summon":
            if len([f for f in self.foes if f.is_up]) >= 5: return []
            return [{"kind": "skill", "id": foe.id, "name": name or "More!", "look": "summon", "tile": spot(foe), "radius": 1}] + self.join(foe.rules.summons, 2, foe)
        if foe.beast in ("queen", "collector") and len([f for f in self.foes if f.is_up]) < 5:
            return [{"kind": "skill", "id": foe.id, "name": "More!" if foe.beast == "queen" else "Undelete", "look": "summon", "tile": spot(foe), "radius": 1}] + self.join("bug" if foe.beast == "queen" else "spike", 2, foe)
        if foe.beast in ("minotaur", "troll"): return [] # They just hit
        if foe.beast == "dragon": return self.breathe(foe, goal)
        if foe.beast == "ogre" and far(spot(foe), spot(goal)) > 2: return []
        if not self.in_reach(spot(foe), goal, 6): return []
        name = name or {"king": "Spike Storm", "glitch": "Static Burst", "ogre": "Ground Slam", "collector": "Trash Avalanche"}.get(foe.beast, "Heavy Blow")
        dice = f"{2 + foe.danger // 4}d6"
        damage, words = self.dice.throw(dice)
        events = [{"kind": "skill", "id": foe.id, "name": name, "look": "burst", "tile": spot(goal), "radius": 1},
                  {"kind": "log", "text": f"{self.called(foe)} uses {name}: {words} = {damage}."}]
        for member in self.members:
            if member.is_up and far(spot(member), spot(goal)) <= 1: events += self.dodge(member, damage, 11 + foe.danger // 2, foe)
        return events

    def breathe(self, foe, goal, name=""):
        """The dragon's fire, over everyone in front of it. In a campaign it can be something else than fire."""
        harm = foe.rules.harm if foe.rules.special and foe.rules.harm in ("cold", "lightning", "poison", "acid", "radiant", "necrotic", "force") else "fire"
        name = name or ("Fire Breath" if harm == "fire" else "Breath")
        breath = Skill(name, 1, 0, "area", "", reach=5, shape="cone", look={"cold": "frost", "lightning": "lightning", "radiant": "light", "poison": "acid", "acid": "acid", "necrotic": "smoke", "force": "spark"}.get(harm, "fire"))
        if not self.in_reach(spot(foe), goal, 5): return []
        damage, words = self.dice.throw(f"{2 + foe.danger // 3}d6")
        doing = "breathes fire" if name == "Fire Breath" else f"uses {name}"
        events = [{"kind": "skill", "id": foe.id, "name": breath.name, "look": breath.look, "tile": spot(goal), "radius": 0, "tiles": [[x, y] for x in range(self.ground.cols) for y in range(self.ground.rows) if not self.ground.blocks_sight(x, y) and self.in_area(breath, spot(foe), spot(goal), (x, y))]},
                  {"kind": "log", "text": f"{self.called(foe)} {doing}: {words} = {damage}."}]
        for member in self.members:
            if member.is_up and self.in_area(breath, spot(foe), spot(goal), spot(member)): events += self.dodge(member, damage, 12 + foe.danger // 2, foe, harm)
        return events

    def play_member(self, unit):
        """The best skill and tile it finds. Used for Digit, and to try out the rules."""
        quick = self.quick_choice(unit)
        if quick:
            events = self.use(*quick)
            if events: return events
        if self.has_acted:
            if self.extra > 0 and self.targets(): return self.use(None, min(self.targets(), key=lambda f: f.health))
            return self.next_turn()
        choice = self.best_choice(unit)
        if choice:
            tile, skill, target, spot_ = choice
            events = self.move(tile)
            if self.result or not unit.is_up or spot(unit) != tuple(tile): return events or self.next_turn() # A parting attack got in the way
            return events + self.use(skill, target, spot_)
        self.has_acted = True
        near = min((f for f in self.foes if f.is_up), key=lambda f: far(spot(f), spot(unit)))
        ways = self.reachable()
        path = [tile for tile in self.way_to(unit, near) if tile in ways]
        return self.move(path[-1]) if path else self.next_turn()

    def quick_choice(self, unit):
        """(skill, target) for the bonus action, or None."""
        if self.has_bonus: return None
        quick = {s.kind + s.status: s for s in unit.moves if s.bonus and s.cost <= unit.energy and s.kind != "step"}
        close = [f for f in self.foes if f.is_up and far(spot(f), spot(unit)) <= 2]
        hurt = [m for m in self.members if m.health < 0.35 * m.most_health]
        if "heal all" in quick and len(hurt) > 1: return quick["heal all"], None
        if "heal" in quick and hurt:
            friends = [m for m in self.targets(quick["heal"]) if m in hurt]
            if friends: return quick["heal"], min(friends, key=lambda m: m.health)
        if "again" in quick and self.has_acted and close and any(f.is_boss or f.health > 15 for f in close): return quick["again"], None
        if "buffbarrier" in quick and self.has_acted and len(close) > 1 and unit.energy > quick["buffbarrier"].cost + 1: return quick["buffbarrier"], None
        if "boonfaith" in quick and unit.id not in self.held and unit.energy > unit.most_energy // 2 and any(f.is_boss for f in self.foes if f.is_up):
            friends = self.targets(quick["boonfaith"])
            if friends: return quick["boonfaith"], min(friends, key=lambda m: m.armor)
        return None

    def best_choice(self, unit):
        """(tile to go to, skill or None, target, spot for an area), or None if nothing is in reach."""
        best, most = None, -99.0 # Something that helps a little beats doing nothing, or a fight between the last two never ends
        ways, foes = self.reachable(unit), [f for f in self.foes if f.is_up and self.is_seen(f)]
        if not foes: return None # It only hears them
        down = [m for m in self.members if not m.is_up]
        weak = [m for m in self.members if m.is_up and m.health < 0.5 * m.most_health]
        for skill in [None] + [s for s in unit.moves if s.cost <= unit.energy and not s.bonus and s.kind != "utility"]:
            kind, reach = skill.kind if skill else "attack", self.reach_of(unit, skill)
            thrift = 0.35 * skill.cost if skill else 0
            if kind == "heal all" and len(weak) < 2 or kind == "buff" and skill.status not in ("blessed", "images") or skill and skill.status == "invisible": continue
            if skill and skill.holds and unit.id in self.held: continue # One is enough
            def worth_of(foe): # Of the damage, and of a condition
                harm = harm_of(unit, skill)
                return 0 if harm in foe.rules.immune else 2 if harm in foe.rules.weak else 0.5 if harm in foe.rules.resists else 1
            def grip(foe):
                if skill.status in foe.rules.immune or skill.status in foe.status: return 0
                fails = max(0.05, min(0.95, (unit.difficulty - 1 - sum(v for _, v in foe.save_parts(skill.save or "DEX"))) / 20))
                return fails * min(foe.health, {"held": 16, "asleep": 9, "restrained": 8, "afraid": 9, "slowed": 6, "outlined": 6}.get(skill.status, 0)) * (0.6 if foe.is_boss else 1)
            for tile, path in ways.items():
                closest = min(far(tile, spot(f)) for f in foes)
                place = -2.5 * sum(map(len, self.partings(unit, path).values())) - 0.05 * len(path) - (0.8 if reach > 1 and closest < 2 else 0)
                options = []
                if kind in ("attack", "chain"):
                    for foe in foes:
                        if not self.in_reach(tile, foe, reach): continue
                        chance = max(0.05, min(0.95, (21 + sum(v for _, v in unit.hit_parts()) - foe.armor) / 20))
                        better, worse = self.edges(unit, foe, skill, tile)
                        if bool(better) != bool(worse): chance = 1 - (1 - chance) ** 2 if better else chance ** 2
                        damage = worth_of(foe) * (average(skill.dice if kind == "chain" or skill and skill.alone else unit.dice) + (average(skill.dice) if skill and skill.dice and kind == "attack" and not skill.alone else 0) + unit.damage_bonus()) * (skill.times if skill and kind == "attack" else 1)
                        others = min(skill.times - 1, len([f for f in foes if f is not foe and far(spot(f), spot(foe)) <= 4])) if kind == "chain" else 0
                        worth = chance * (min(damage, foe.health) * (1.6 if damage >= foe.health else 1) + 0.8 * others * damage) + (1.5 if skill and skill.status else 0)
                        combo = find_combo(foe, skill)
                        if combo: worth += chance * (average(combo.dice) + 3) # Combos are fun, so they are worth a little more
                        options.append((worth, foe, None))
                elif kind == "missiles":
                    damage = average(skill.dice) * (skill.times + (unit.level - 1) // 4)
                    options += [(min(damage, f.health) * (1.6 if damage >= f.health else 1), f, None) for f in foes if self.in_reach(tile, f, reach)]
                elif kind == "hex":
                    options += [(grip(f) if not skill.dice else 0.5 * min(average(skill.dice), f.health), f, None) for f in foes if self.in_reach(tile, f, reach) and (f.is_boss or f.health > 20)]
                elif kind in ("area", "zone") and (kind == "zone" or not skill.dice):
                    if skill.dice and kind == "zone" and not skill.reach:
                        near = sum(far(tile, spot(f)) <= skill.radius + 2 for f in foes)
                        if near > 1 or near and any(f.is_boss for f in foes): options.append((9 * near, None, tile))
                    elif not skill.dice:
                        for middle in [spot(f) for f in foes if self.in_reach(tile, f, reach)]:
                            worth = sum(grip(f) for f in foes if (far(spot(f), middle) <= skill.radius if kind == "zone" else self.in_area(skill, tile, middle, spot(f))))
                            if worth > 5: options.append((worth, None, middle))
                elif kind == "boon":
                    if any(f.is_boss for f in foes) or len(foes) > 2:
                        options += [(10, m, None) for m in self.members if m.is_up and skill.status not in m.status and m.rules.reach == 1 and self.in_reach(tile, m, reach)]
                elif kind == "area":
                    for middle in ([tile] if not skill.reach else [spot(f) for f in foes if self.in_reach(tile, f, reach)]):
                        hit = [f for f in foes if self.in_area(skill, tile, middle, spot(f))]
                        combos = [find_combo(f, skill) for f in hit]
                        if len(hit) > 1 or any(combos) or hit and skill.cost <= 3 and unit.energy >= unit.most_energy:
                            options.append((sum(min(0.75 * worth_of(f) * (average(skill.dice) + unit.mod(unit.main)), f.health) + (average(c.dice) + 3 if c else 0) for f, c in zip(hit, combos)), None, middle))
                elif kind == "heal":
                    options += [(9 + 6 * (1 - m.health / m.most_health), m, None) for m in weak + (down if skill.lifts else []) if m is unit or skill.reach and self.in_reach(tile, m, reach)]
                elif kind == "heal all": options.append((8 + 5 * len(weak), None, None))
                elif kind == "revive": options += [(25, m, None) for m in down if self.in_reach(tile, m, reach)]
                elif kind == "buff" and unit.status.get(skill.status, 0) < 1 and len(foes) > 1: options.append((5, None, None))
                for worth, target, middle in options:
                    if worth > 0 and worth + place - thrift > most: best, most = (tile, skill, target, middle), worth + place - thrift
        return best

    def save(self):
        return {"foes": [f.id for f in self.foes], "extra": [asdict(f) for f in self.foes if "+" in f.id], "order": self.order, "turn": self.turn, "round": self.round,
                "steps_left": self.steps_left, "has_acted": self.has_acted, "worth": self.worth, "spawned": self.spawned,
                "has_bonus": self.has_bonus, "extra_attacks": self.extra, "reacted": self.reacted, "held": self.held, "zones": self.zones, "loot": [asdict(f) for f in self.loot]}


def burn(member):
    """One step or round more: what someone carries or cast on themselves gets a little shorter. Returns events when something is about to end."""
    events = []
    for what, name in (("dark_eyes", "Darkvision"), ("quiet", "Pass without Trace")):
        left = getattr(member, what)
        if left: setattr(member, what, left - 1)
        if left == 1: events += [{"kind": "dim", "text": f"{name} ends."}, {"kind": "look"}]
    return events + burn_light(member)


def burn_light(member):
    if member.light and member.light["kind"] in ("lamp", "glow") and member.is_up:
        member.charge = max(0, member.charge - 1)
        name = f"{member.name}'s {'chest lamp' if member.light['kind'] == 'lamp' else 'glow'}"
        if member.charge in (60, 20): return [{"kind": "dim", "text": f"{name} is running low: {member.charge} steps left. A battery charges it."}]
        if member.charge: return []
        member.light = None
        return [{"kind": "dim", "text": f"{name} is empty and goes out. Use a battery, or press L for a torch."}, {"kind": "look"}]
    if not member.light or not land.LIGHTS[member.light["kind"]][2]: return []
    member.light["left"] -= 1
    left, name = member.light["left"], land.LIGHTS[member.light["kind"]][0]
    if left <= 0: member.light = None
    if left == 20: return [{"kind": "dim", "text": f"{name[0].upper()}{name[1:]} is getting weak. It lasts about 20 more steps."}]
    return [{"kind": "dim", "text": f"{name[0].upper()}{name[1:]} went out!"}, {"kind": "look"}] if left <= 0 else []


def give(dice, bag, what, target):
    """Uses up a potion or battery."""
    bag[what] -= 1
    if what == "batteries":
        target.energy = min(target.most_energy, target.energy + BATTERY)
        if target.lamp: target.charge = min(land.LAMP_CHARGE, target.charge + land.BATTERY_CHARGE)
        return [{"kind": "heal", "id": target.id, "amount": 0, "health": target.health}, {"kind": "log", "text": f"{target.name} has {target.energy} of {target.most_energy} energy{f', and light for {target.charge} steps' if target.lamp else ''}."}]
    was_down = not target.is_up
    healed, words = dice.throw(POTION)
    healed += target.level * 2
    before, target.health = target.health, min(target.most_health, target.health + healed)
    return ([{"kind": "rise", "id": target.id, "health": target.health}] if was_down else []) + [{"kind": "heal", "id": target.id, "amount": target.health - before, "health": target.health},
            {"kind": "log", "text": f"Potion for {target.name}: {words} + {2 * target.level} = {healed}. Now {target.health} of {target.most_health}."}]


# --- Things to own ---

def make_item(luck, level, kinds, slot=None):
    """Something for one of these classes. kinds: the classes in the party."""
    slot = slot or luck.choice(["weapon", "weapon", "weapon", "armor", "armor", "off", "head", "trinket", "trinket"])
    bonus = max(1, min(6, round(luck.gauss(0.6 + level / 3.5, 0.5))))
    magic = [name for name, item in srd.ITEMS.items() if item["slot"] == slot and item["level"] <= level and (not item["users"] or set(item["users"]) & set(kinds))]
    if magic and luck.random() < (0.6 if slot == "trinket" else 0.3 if slot != "head" else 0.25):
        name = luck.choice(magic)
        item = srd.ITEMS[name]
        if "made" in item: return {**item["made"]} # Of a campaign
        own = item.get("bonus", 0)
        return {"slot": slot, "for": list(item["users"]), "bonus": max(own, bonus - 1) if own else 0, "name": name, "price": item["price"] + (20 * bonus * bonus if own else 0), "magic": True}
    charm = luck.choice(CHARMS)
    if slot == "weapon":
        kind = luck.choice(kinds)
        return {"slot": slot, "for": [kind], "bonus": bonus, "name": f"{KINDS[kind].weapon} {charm}", "price": 35 * bonus * bonus + 15}
    if slot == "armor":
        return {"slot": slot, "for": [], "bonus": bonus, "name": f"{luck.choice(['Cloak', 'Vest', 'Plates', 'Case', 'Hoodie'])} {charm}", "price": 35 * bonus * bonus + 20}
    if slot == "off":
        kind = luck.choice(kinds)
        name, what = gear.OFF_HAND[kind]
        much = 1 + bonus // 3
        return {"slot": slot, "for": [each for each, (other, _) in gear.OFF_HAND.items() if other == name], "bonus": much, "gives": {what: much}, "name": f"{name} {charm}", "price": 50 * much * much + 15}
    if slot == "head":
        return {"slot": slot, "for": [], "bonus": bonus, "gives": {"health": 1 + 2 * bonus}, "name": f"{luck.choice(['Helmet', 'Hood', 'Cap', 'Visor'])} {charm}", "price": 25 * bonus * bonus + 20}
    bonus = 2 if bonus < 4 else 4 # An even number, so that it always counts
    stat = luck.choice(list(STATS))
    return {"slot": slot, "for": [], "bonus": bonus, "stat": stat, "name": f"{luck.choice(['Ring', 'Amulet', 'USB Stick', 'Lucky Coin', 'Badge'])} {charm}", "price": 45 * bonus}


def describe_item(item):
    if item.get("magic"):
        own = {"weapon": f"+{item['bonus']} to hit and damage", "armor": f"+{item['bonus']} armor"}.get(item["slot"], "") if item["bonus"] else ""
        users = " or ".join(KINDS[kind].title for kind in item["for"])
        return f"{item['name']} ({', '.join(part for part in (own, srd.ITEMS.get(item['name'], {}).get('text', ''), users and 'for a ' + users) if part)})".replace(" ()", "")
    if item.get("eyes"): return f"{item['name']} (sees {item['eyes']} tiles in the dark)"
    what = ", ".join(f"+{much} {name}" for name, much in item["gives"].items()) if item.get("gives") else {"weapon": f"+{item['bonus']} to hit and damage", "armor": f"+{item['bonus']} armor", "trinket": f"+{item['bonus']} {STATS.get(item.get('stat'), '')}"}[item["slot"]]
    return f"{item['name']} ({what}{', for a ' + ' or '.join(KINDS[kind].title for kind in item['for']) if item['for'] else ''})"


# --- The whole game ---

class Game(tale.Tale, gear.Pack):
    """A party, its realm and everything it did. See the top of this file."""

    def __init__(self, seed=None):
        self.dice = Dice(seed)
        self.seed = self.dice.random.randrange(1 << 30)
        self.party, self.bag = [], {"gold": 30, "potions": 2, "batteries": 1, "torches": 3, "lantern": 0}
        self.keys, self.chapter, self.day = [], 1, 1
        self.done = {} # Place: the day it was used, or the times a dungeon was cleared
        self.totals = {} # Since the first hero. They stay when a new one starts
        self.realm = self.dungeon = self.fight = None
        self.realm_size = None
        self.land_seed = None # Of the realm's landscape. It stays when an icon comes or goes
        self.away = 0, 0 # Where the party stands in the realm while it is in a dungeon
        self.walkers = [] # The monsters in the realm
        self.uses_names = True
        self.shows_names = True # quest.py turns it off while a picture is taken
        self.card = None
        self.card_before = None # The one that waits until the hero has a species
        self.item = self.offered = self.place = self.chest = self.chest_key = None # What the open card is about
        self.lamp_on = True # Whether Digit switches its light on by itself in a dungeon
        self.unfinished = {} # Place: the dungeon as the party left it
        self.story = [] # {"chapter", "day", "text"}, for the journal
        self.saved_fight = None
        self.new_tale()
        self.new_pack()
        self.quick = "potions" # What the quick button on the board uses, see quest_bag.py
        self.wish = "" # "dead" while Digit's plant needs the Dewdrop of Dawn, "spare" if Digit could keep one. From plant.py, never saved
        self.has_dew = False # It was found, and Digit hasn't got it yet

    # --- Starting and saving ---

    @property
    def hero(self): return self.party[0]

    @property
    def digit(self): return next((m for m in self.party if m.id == "digit"), None)

    @property
    def ground(self): return self.dungeon or self.realm

    @property
    def foes(self): return self.dungeon.foes if self.dungeon else self.walkers

    def count(self, what, much=1): self.totals[what] = self.totals.get(what, 0) + much

    def start(self, name, kind, scores, digit_name="Digit", digit_kind="robot", digit_title="", species="human"):
        self.party = [self.new_member("hero", name, kind, scores, species=species), self.new_member("digit", digit_name, digit_kind, [s for s, _ in roll_stats(self.dice)], digit_title, species="robot")]
        self.digit.plays_itself = True # Digit has a mind of its own. The user can take over
        self.count("heroes")
        self.tell_story(f"{name} the {self.hero.class_name} and {digit_name} set out.")

    def tell_story(self, text):
        self.story = (self.story + [{"chapter": self.chapter, "day": self.day, "text": text}])[-200:]

    def write_story(self, events):
        """Remembers what matters, for the journal."""
        for event in events:
            kind = event["kind"]
            if kind == "joined": self.tell_story(f"{self.party[-1].name} the {self.party[-1].class_name} joined the party.")
            elif kind == "combo" and event["is_new"]: self.tell_story(f"First {event['name']}!" + (f" {event['friend']} and {self.fight.unit(event['id']).name} did it together." if event["friend"] and self.fight else ""))
            elif kind == "lost": self.tell_story("The party was beaten, and woke up at the inn.")
            elif kind == "level" and event["id"] == "hero" and (event["skill"] or event["level"] % 5 == 0): self.tell_story(f"{self.hero.name} reached level {event['level']}" + (f" and learned {event['skill']}." if event["skill"] else "."))
        return events

    def new_member(self, id, name, kind, scores, title="", level=1, species="human"):
        member = Member(id, name, kind, deal_stats(kind, scores), title, species=species)
        for _ in range(level - 1): self.raise_level(member, id != "hero")
        member.level, member.experience = level, needed_for(level)
        member.health, member.energy = member.most_health, member.most_energy
        return member

    def enter_realm(self, realm):
        """Puts the party into a freshly read desktop."""
        before, self.realm, self.land_seed = self.realm_size, realm, realm.land_seed
        self.realm_size = [realm.cols, realm.rows]
        if self.dungeon: # The board can have another size now, but the dungeon keeps its own
            x, y = self.away
            self.away = min(realm.ways(realm.dry_land()), key=lambda t: (math.hypot(t[0] - x, t[1] - y), t))
            self.look()
            return
        everyone = self.party + [f for f in self.walkers if f.is_up]
        if before == self.realm_size:
            for unit in everyone: # An icon or a lake can be there now
                if not realm.is_floor(*spot(unit)):
                    others = {spot(u) for u in everyone if u is not unit}
                    unit.x, unit.y = min((t for t in realm.ways(realm.dry_land()) if t not in others), key=lambda t: (math.hypot(t[0] - unit.x, t[1] - unit.y), t))
        here = [spot(unit) for unit in everyone]
        if before == self.realm_size and len(set(here)) == len(here) and all(realm.is_floor(*tile) for tile in here): return # Everyone still stands where they stood
        self.saved_fight = None # The desktop has changed too much for it
        x, y = spot(self.hero)
        if before is None: # The first time: at the castle
            castle = next((p for p in realm.places if p["kind"] == "castle"), realm.places[0])
            x, y = castle["x"], castle["y"]
        self.gather(x, y)
        if before is None: self.fill_realm()
        for foe in self.walkers:
            if not realm.is_floor(*spot(foe)) or spot(foe) in [spot(m) for m in self.party]: foe.x, foe.y = self.away_from_party() or spot(foe)

    def away_from_party(self):
        tiles = [t for t in self.realm.ways(spot(self.hero)) if far(t, spot(self.hero)) >= 5 and t not in {spot(f) for f in self.walkers}]
        return self.dice.random.choice(tiles) if tiles else None

    def gather(self, x, y):
        """Everybody stands around this tile."""
        ground, taken = self.ground, {spot(f) for f in self.foes if f.is_up} if self.foes else set()
        start = (x, y)
        if not ground.is_floor(x, y):
            free = [(a, b) for a in range(ground.cols) for b in range(ground.rows) if ground.is_floor(a, b) and (a, b) not in taken]
            start = min(free, key=lambda t: (math.hypot(t[0] - x, t[1] - y), -t[1]))
        for member, tile in zip(self.party, ground.free_near(start, len(self.party), taken)): member.x, member.y = tile

    def fill_realm(self):
        """New monsters for a new day."""
        self.walkers = []
        danger = max(1, (self.chapter - 1) * 4 + min(4, (self.hero.level + 1) // 2))
        if self.is_own: danger = self.own_danger()
        beasts = [name for name, beast in BEASTS.items() if beast.from_danger <= danger and (name in srd.WANDERERS or name in FILES)]
        for foe in self.own_walkers(f"o{self.day}") if self.is_own and self.campaign else []:
            if tile := self.away_from_party():
                foe.x, foe.y = tile
                self.walkers.append(foe)
        for number in range(3 + self.realm.cols * self.realm.rows // 90 if not self.is_own or not self.campaign or self.campaign.about.get("usual monsters", True) else 0):
            tile = self.away_from_party()
            if not tile: break
            foe = make_foe("", self.dice.random.choice(beasts), danger, f"w{self.day}-{number}")
            foe.x, foe.y = tile
            self.walkers.append(foe)
        # What the end of the story left behind
        for number, beast in enumerate({"destroyed": ["bug", "moth", "spike"], "freed": ["zombie", "zombie"]}.get(self.ending, [])):
            if tile := self.away_from_party():
                foe = make_foe("", beast, danger, f"e{self.day}-{number}")
                foe.x, foe.y = tile
                self.walkers.append(foe)

    def save(self):
        return {"version": VERSION, "seed": self.seed, "party": [asdict(m) for m in self.party], "bag": self.bag, "keys": self.keys, "chapter": self.chapter, "day": self.day, "done": self.done,
                "totals": self.totals, "uses_names": self.uses_names, "away": list(self.away), "walkers": [asdict(f) for f in self.walkers],
                "tale": self.tale, "pack": self.pack, "quick": self.quick, "has_dew": self.has_dew, "card_before": self.card_before, "lamp_on": self.lamp_on, "realm_size": self.realm_size, "land_seed": self.land_seed, "story": self.story, "unfinished": self.unfinished,
                "card": self.card, "item": self.item, "offered": self.offered, "place": self.place, "chest": self.chest, "chest_key": self.chest_key,
                "dungeon": self.dungeon.save() if self.dungeon else None, "fight": self.fight.save() if self.fight and not self.fight.result else None}

    @classmethod
    def load(cls, saved):
        """Raises an error if the save doesn't fit."""
        self = cls()
        if saved["version"] > VERSION: raise ValueError("This save is from a newer Digit.")
        for name in ("seed", "bag", "keys", "chapter", "day", "done", "totals", "uses_names"): setattr(self, name, saved[name])
        self.party, self.walkers, self.away = [Member(**m) for m in saved["party"]], [Foe(**f) for f in saved["walkers"]], tuple(saved["away"])
        for member in self.party: # From before there were species. The user picks the hero's, see ask_species()
            member.gear = gear.tidy(member.gear)
            if not member.species and member.id != "hero": member.species = "robot" if member.id == "digit" else OLD_FRIENDS[member.kind]
        if self.tale["at"] == "done" and "sweeper" in self.tale["picked"] and "part" not in self.tale: self.tale.update(at="chapter", part=1) # From when the story ended after the first dungeon
        for what, count in (("torches", 3), ("lantern", 0)): self.bag.setdefault(what, count) # Saves from before it was dark
        for name in ("tale", "pack", "quick", "has_dew", "card_before", "lamp_on", "realm_size", "land_seed", "story", "unfinished", "card", "item", "offered", "place", "chest", "chest_key"): setattr(self, name, saved.get(name, getattr(self, name)))
        if self.chest_key: self.chest_key = tuple(self.chest_key)
        for card in filter(None, (self.card, self.card_before)): card["options"] = [(label, tuple(action)) for label, action in card["options"]]
        if saved["dungeon"]:
            self.dungeon = Dungeon.load(saved["dungeon"])
            if self.chest and self.card: self.chest = next((t for t in self.dungeon.things if t["kind"] == "chest" and (t["x"], t["y"]) == (self.chest["x"], self.chest["y"])), self.chest) # The same one, not a copy
            if "lamp_on" not in saved and self.digit and self.digit.is_up: self.digit.light = {"kind": self.digit.lamp, "left": 0} # From before Digit had a lamp
        self.saved_fight = saved["fight"]
        return self

    def look(self): self.ground.look(self.party)

    def ask_species(self):
        """Once, for a hero from before there were species."""
        if self.hero.species or self.card and self.card["what"] == "species": return
        self.card_before = self.card
        self.show(f"What is {self.hero.name}?", "This realm has different people now. Pick once. Nothing else about your hero changes.",
                  [(f"{about['title']}: {about['text']}", ("species", name)) for name, about in srd.SPECIES.items()], "species")

    def do_species(self, name):
        hero, before = self.hero, self.hero.most_health
        hero.species = name
        if hero.is_up: hero.health += hero.most_health - before
        self.card, self.card_before = self.card_before, None
        self.look()
        return [{"kind": "log", "text": f"{hero.name} is {'an' if name[0] in 'aeiou' else 'a'} {SPECIES[name]['title'].lower()}."}, {"kind": "look"}]

    def go_on(self):
        """After load() and enter_realm(): back into a fight that was going on."""
        self.look()
        saved, self.saved_fight = self.saved_fight, None
        if not saved: return [] if self.card else self.unfinished_scene() or self.meet()
        extra = [Foe(**f) for f in saved["extra"]]
        foes = {f.id: f for f in [*self.foes, *extra]}
        fight = Fight(self.ground, self.party, [foes[id] for id in saved["foes"] if id in foes], self.dice, self.totals, self.shows_names, self.foes)
        for name in ("order", "turn", "round", "steps_left", "has_acted", "worth", "spawned"): setattr(fight, name, saved[name])
        fight.has_bonus, fight.extra, fight.held, fight.zones = saved.get("has_bonus", False), saved.get("extra_attacks", 0), saved.get("held", {}), saved.get("zones", [])
        fight.reacted = saved.get("reacted", [])
        fight.lay()
        fight.loot = [Foe(**f) for f in saved["loot"]]
        if not any(f.is_up for f in fight.foes) or not fight.now: return self.meet()
        self.fight = fight
        return [{"kind": "turn", "id": fight.now.id}]

    # --- Checks ---

    def best_at(self, skill):
        return max((m for m in self.party if m.is_up), key=lambda m: sum(value for _, value in m.skill_parts(skill)))

    def check(self, skill, difficulty, label="", who=None, worse=()):
        """The one who is best at it rolls. Returns (it worked, events)."""
        member = who or self.best_at(skill)
        sneaks = skill == "Stealth" and any(m.perks("sneaks") for m in self.party if m.is_up)
        die, other, why = (self.fight or Fight(self.ground, self.party, [], self.dice, self.totals)).twenty(member, ["the quiet boots"] if sneaks else (), worse)
        parts = member.skill_parts(skill) + ([("no trace", 10)] if skill == "Stealth" and any(m.quiet for m in self.party) else [])
        roll = Roll(member.name, f"{label} ({skill})" if label else skill, die, parts, difficulty, "", other, why)
        member.count("checks")
        return roll.works, [{"kind": "roll", "roll": roll, "id": member.id, "look": ""}]

    def difficulty(self, base): return base + (self.dungeon.danger if self.dungeon else (self.chapter - 1) * 4 + 1) // 3

    # --- Walking ---

    def path_to(self, x, y):
        """The way of the first hero, or next to it if it isn't free."""
        here, taken = spot(self.hero), {spot(f) for f in self.foes if f.is_up}
        traps = {(t["x"], t["y"]) for t in self.dungeon.things if t["kind"] == "trap" and not t["hidden"]} - {(x, y)} if self.dungeon else set()
        for avoided in (taken | traps, taken, ()): # A monster may stand in the only way. Then the hero walks up to it
            ways = self.ground.ways(here, taken=avoided)
            if self.dungeon: ways = {tile: path for tile, path in ways.items() if tile in self.dungeon.seen}
            beside = [ways[x + dx, y + dy] for dx, dy in DIRECTIONS if (x + dx, y + dy) in ways]
            path = ways[x, y] if (x, y) in ways else min(beside, key=len) if beside else None
            if path is not None: return path[:next((i for i, tile in enumerate(path) if tile in taken), None)]
        return []

    def step(self, x, y):
        """The first hero goes one tile, and the others follow."""
        if self.fight or self.card or far(spot(self.hero), (x, y)) != 1: return []
        other = next((f for f in self.foes if spot(f) == (x, y) and f.is_up), None)
        if other: return self.pet(other) if other.calm else self.meet() or self.touch(x, y)
        if not self.ground.is_floor(x, y): return self.touch(x, y)
        before, events = spot(self.hero), []
        self.hero.x, self.hero.y = x, y
        events.append({"kind": "move", "id": self.hero.id, "path": [(x, y)]})
        events += self.follow(before)
        self.count("steps")
        if self.dungeon:
            for member in self.party:
                events += burn(member)
                if self.never_dark and member is self.digit: member.charge = land.LAMP_CHARGE
                if member.perks("regrows") and member.is_up and self.totals["steps"] % 6 == 0: member.health = min(member.most_health, member.health + 1)
            self.look()
            events.append({"kind": "look"})
            events += self.look_out()
            thing = self.dungeon.thing_at(x, y)
            if thing: events += self.step_on(thing)
        else: events += self.move_walkers()
        events += self.tale_step()
        return events + (self.meet() if not self.card else [])

    def follow(self, before, most=CATCH_UP):
        """The others walk behind the hero in a line. before: where the hero just was. Whoever fell behind runs, up to `most` tiles at once."""
        events, foes = [], {spot(f) for f in self.foes if f.is_up}
        ways = self.ground.ways(spot(self.hero))
        # The closest one goes first, whoever that is. In a fixed order, two who stand in each other's way would wait forever
        for member in sorted(self.party[1:], key=lambda m: len(ways.get(spot(m), ways))):
            here = spot(member)
            path = [before] if far(here, before) <= 1 else self.ground.ways(here, taken=foes).get(before) or self.ground.ways(here).get(before) or []
            path = path[:next((i for i, tile in enumerate(path) if tile in foes), None)][:most]
            taken = {spot(m) for m in self.party if m is not member}
            while path and path[-1] in taken: path.pop() # Past a friend is fine, but not onto one
            if path and path[-1] != here:
                member.x, member.y = path[-1]
                events.append({"kind": "move", "id": member.id, "path": path})
            before = here if far(here, spot(self.hero)) <= far(spot(member), spot(self.hero)) + 1 else spot(member)
        return events

    def close_up(self):
        """Nobody is far away when a fight starts."""
        ways = self.ground.ways(spot(self.hero))
        if all(len(ways.get(spot(m), ways)) <= CATCH_UP for m in self.party[1:]): return []
        events, foes = [], [spot(f) for f in self.foes if f.is_up]
        for member in self.party[1:]:
            if len(ways.get(spot(member), ways)) <= CATCH_UP: continue
            taken = {spot(m) for m in self.party if m is not member} | set(foes)
            free = [t for t in ways if t not in taken and len(ways[t]) <= CATCH_UP]
            if not free: continue
            goal = min(free, key=lambda t: (any(far(t, f) <= 1 for f in foes), len(ways[t]))) # Close to the hero, but not right in front of a monster
            path = self.ground.ways(spot(member)).get(goal) or [goal]
            member.x, member.y = goal
            events.append({"kind": "move", "id": member.id, "path": path})
        if self.dungeon: self.look()
        return events + [{"kind": "look"}]

    def move_walkers(self):
        events, taken = [], {spot(m) for m in self.party} | {spot(f) for f in self.walkers}
        for foe in self.walkers:
            if self.dice.random.random() < 0.5: continue
            ways = [(foe.x + dx, foe.y + dy) for dx, dy in DIRECTIONS if self.realm.is_floor(foe.x + dx, foe.y + dy) and (foe.x + dx, foe.y + dy) not in taken]
            if not ways: continue
            hunts = far(spot(foe), spot(self.hero)) <= 4 and not foe.calm
            goal = min(ways, key=lambda t: math.hypot(t[0] - self.hero.x, t[1] - self.hero.y)) if hunts else self.dice.random.choice(ways)
            taken.discard(spot(foe))
            foe.x, foe.y = goal
            taken.add(goal)
            events.append({"kind": "move", "id": foe.id, "path": [goal]})
        return events

    def meet(self):
        """Starts a fight if monsters are close enough to notice."""
        moved = self.close_up()
        up = [m for m in self.party if m.is_up]
        lamp = any(m.light and m.light["kind"] == "lamp" for m in up)
        reach = {m.id: 2 if not self.dungeon else land.IN_THE_DARK if self.ground.is_dark(*spot(m)) else land.LAMP_SEEN if lamp else land.MONSTER_EYES for m in up}
        close = [f for f in self.foes if f.is_up and not f.calm and any(far(spot(f), spot(m)) <= reach[m.id] and self.ground.sees(spot(m), spot(f)) for m in up)]
        if not close: return moved
        # Those next to them come too
        close += [f for f in self.foes if f.is_up and not f.calm and f not in close and any(far(spot(f), spot(c)) <= 3 and self.ground.sees(spot(f), spot(c)) for c in close)]
        self.fight = Fight(self.ground, self.party, close, self.dice, self.totals, self.shows_names, self.foes)
        in_dark = self.dungeon and all(self.ground.is_dark(*spot(m)) for m in up)
        works, events = self.check("Stealth", self.difficulty(10 if in_dark else 14), "Sneak up in the dark" if in_dark else "Sneak up")
        self.count("fights")
        return moved + events + self.fight.begin(surprised=works) + self.boss_words()

    # --- Fights ---

    def after(self, events):
        """What a fight leaves behind. Call it with the events of everything done in a fight."""
        self.write_story(events)
        if not self.fight or not self.fight.result: return events
        fight, self.fight = self.fight, None
        told = len(events)
        events += self.write_story(self.end_fight(fight, list(events))[told:]) + self.tale_fought(fight.result)
        return self.after_card(events)

    def end_fight(self, fight, events):
        fight.ground.mud = frozenset()
        for unit in self.party + fight.foes:
            unit.status.clear()
            unit.notes.clear()
        for foe in fight.foes:
            foe.left_by.clear()
        if fight.result != "lost":
            for member in self.party:
                if member.is_up: continue
                self.ground.make_room(member, {spot(m) for m in self.party if m is not member} | {spot(f) for f in self.foes if f.is_up})
                member.health = max(1, member.most_health // 4) if fight.result == "won" else 1
                events.append({"kind": "rise", "id": member.id, "health": member.health})
        if fight.result == "fled":
            self.count("fled")
            if self.dungeon: return events + [{"kind": "log", "text": "You run all the way back out."}] + self.leave()
            for foe in fight.foes: # They lose track
                tile = self.away_from_party()
                if tile: foe.x, foe.y = tile
            return events + [{"kind": "log", "text": "You got away."}, {"kind": "look"}]
        if fight.result == "lost": return events + self.lose()
        self.count("won")
        for member in self.party: member.energy = min(member.most_energy, member.energy + 1)
        ids = {f.id for f in fight.foes}
        if self.dungeon: self.dungeon.foes = [f for f in self.dungeon.foes if f.id not in ids]
        else: self.walkers = [f for f in self.walkers if f.id not in ids]
        gold = sum(self.dice.one(6) + 2 * foe.danger + (30 + 10 * foe.danger if foe.is_boss else 0) for foe in fight.loot)
        self.bag["gold"] += gold
        self.count("gold", gold)
        events.append({"kind": "won", "gold": gold, "experience": fight.worth, "boss": any(f.is_boss for f in fight.loot)})
        events += self.learn(fight.worth)
        boss = next((f for f in fight.loot if f.is_boss), None)
        if boss: events += self.beat_boss(boss)
        elif self.is_early or self.is_own and self.tale["fight"]: pass # The story goes on right away
        elif self.dice.random.random() < 0.22: events += self.find_item()
        elif self.dice.random.random() < 0.3:
            self.bag["potions"] += 1
            events.append({"kind": "log", "text": "One of them had a potion."})
        return events

    def learn(self, experience):
        events = [{"kind": "log", "text": f"Everyone gets {experience} experience."}]
        for member in self.party:
            member.experience += experience
            while member.level < TOP_LEVEL and member.experience >= needed_for(member.level + 1):
                before = member.most_health
                self.raise_level(member, member is not self.hero)
                member.health = min(member.most_health, member.health + max(1, member.most_health - before))
                member.energy = member.most_energy
                new = [s.name for s in member.moves if s.level == member.level]
                events.append({"kind": "level", "id": member.id, "level": member.level, "skill": " and ".join(new)})
        return events

    def raise_level(self, member, chooses):
        """One level up. The user spends the point of their own hero. The others choose what their class needs."""
        member.level += 1
        if not chooses: member.points += 1
        else: self.raise_stat(member, next((s for s in (member.main, "CON", *member.rules.order) if member.stats[s] < (20 if s == member.main else 16)), "CON"))

    def raise_stat(self, member, stat):
        before = member.most_health
        member.stats[stat] += 1
        member.health = max(min(1, member.health), member.health + member.most_health - before)

    def spend(self, member, stat):
        """The user raises a stat on the character sheet."""
        if member.points < 1 or member.stats[stat] >= 20: return False
        member.points -= 1
        self.raise_stat(member, stat)
        return True

    def beat_boss(self, boss):
        self.count("bosses")
        dungeon, events = self.dungeon, []
        if not dungeon: return []
        dungeon.is_cleared = True
        dungeon.add("exit", spot(boss)) # The short way out
        self.unfinished.pop(dungeon.key, None)
        self.tell_story(f"The party beat {boss.rules.title} in {dungeon.title}.")
        if dungeon.key == LAIR:
            if not self.is_told: events += self.end_chapter() # Otherwise the story isn't over yet
        else:
            self.count("dungeons")
            self.done[dungeon.key] = self.done.get(dungeon.key, 0) + 1
            if dungeon.key not in self.keys and len(self.keys) < KEYS_NEEDED and not self.is_own:
                self.keys.append(dungeon.key)
                events.append({"kind": "key", "count": len(self.keys)})
        return events + self.find_dew(dungeon.danger) + self.find_item(better=1) + self.chapter_cleared(dungeon, boss)

    def end_chapter(self, told=""):
        """told: the last words of the story, if it was the story that ended it."""
        self.count("chapters")
        self.tell_story(f"Chapter {self.chapter} ended.")
        self.chapter += 1
        self.keys, self.done, self.unfinished = [], {}, {}
        return [{"kind": "chapter", "chapter": self.chapter, "told": told}]

    def is_worthy(self, danger):
        """Whether the Dewdrop of Dawn can grow behind this boss. Easy dungeons don't count for a strong hero, unless the realm has nothing better."""
        return danger >= min(self.hero.level - 2, max((p["danger"] for p in self.realm.places if p["kind"] == "dungeon"), default=0))

    def find_dew(self, danger):
        """The only thing that brings Digit's plant back. While it is dead, the third dungeon at the latest has it: nobody waits forever."""
        if not self.wish or self.has_dew or not self.is_worthy(danger): return []
        if self.wish == "dead":
            tries = self.totals["dew_tries"] = self.totals.get("dew_tries", 0) + 1 # In the totals, so that a new hero goes on counting
            if self.dice.random.random() >= DEW_CHANCES[min(tries, len(DEW_CHANCES)) - 1]: return [{"kind": "no dew", "tries": tries}]
        elif self.dice.random.random() >= SPARE_DEW_CHANCE: return []
        self.has_dew, self.totals["dew_tries"] = True, 0
        self.count("dewdrops")
        self.tell_story(story.DEW_STORY)
        return [{"kind": "dew"}]

    def lose(self):
        """Nobody dies for good. They wake up at the inn, with half their gold."""
        lost = self.bag["gold"] // 2
        self.bag["gold"] -= lost
        self.count("defeats")
        where = self.away if self.dungeon else spot(self.hero)
        self.leave_behind()
        inn = next((p for p in self.realm.places if p["kind"] == "inn"), None)
        self.sleep()
        self.gather(*((inn["x"], inn["y"]) if inn else where))
        return [{"kind": "lost", "gold": lost}, {"kind": "scene"}]

    def sleep(self):
        """A night's rest: everyone is healed, and the realm has a new day."""
        self.day += 1
        self.count("nights")
        for member in self.party:
            member.status.clear()
            member.health, member.energy, member.charge = member.most_health, member.most_energy, land.LAMP_CHARGE
            member.used = []
        self.done = {key: value for key, value in self.done.items() if any(p["key"] == key and p["kind"] == "dungeon" for p in self.realm.places)}
        self.fill_realm()

    # --- Things in a dungeon ---

    def look_out(self):
        """Hidden doors and traps close by: one Perception check for each. In the dark it's harder."""
        events = []
        for thing in [t for t in self.dungeon.things if t.get("hidden") and not t.get("tried") and far((t["x"], t["y"]), spot(self.hero)) <= 2]:
            tile, is_door = (thing["x"], thing["y"]), thing["kind"] == "secret"
            if not self.dungeon.shows(*tile): continue
            thing["tried"] = True
            seen, tried = self.check("Perception", self.difficulty(13 if is_door else 11), "Notice a hidden door" if is_door else "Notice a trap", worse=["it's dark"] if self.dungeon.is_dark(*tile) else ())
            if not seen: # Said later, when somebody steps on it. Until then nobody knows
                thing["missed"] = tried[0]["roll"].describe()
                continue
            self.dungeon.reveal(thing)
            self.look()
            self.count("secrets" if is_door else "traps")
            events += tried + [{"kind": "found", "what": thing["kind"], "text": "There's a draft here... A hidden door!" if is_door else "Stop! There's a trap on the floor. Walk around it, or step on it to disarm it."}, {"kind": "look"}]
        return events

    def spring(self, thing, clumsy=False):
        """A trap goes off under the hero."""
        self.dungeon.remove(thing)
        danger, hero, harm = self.dungeon.danger, self.hero, thing["harm"]
        name = {"piercing": "Spikes", "fire": "A jet of fire", "poison": "A poison dart"}[harm]
        events = [{"kind": "log", "text": f"Click! {name}!" + ("" if clumsy or not thing.get("missed") else f" Nobody saw it: {thing['missed']}.")}]
        damage, words = self.dice.throw(f"{1 + (danger + 1) // 3}d6")
        fight = Fight(self.ground, self.party, [], self.dice, self.totals) # Only for its rules
        works, tried = fight.resist(hero, "DEX", self.difficulty(12))
        damage = max(1, damage // 2 if works else damage)
        if harm in hero.born("resists") or harm in hero.perks("resists"): damage = max(1, damage // 2)
        damage = min(damage, hero.health - 1) # A trap alone doesn't beat anyone
        hero.health -= damage
        return events + tried + [{"kind": "log", "text": f"{words}, so {damage} damage to {hero.name}."}, {"kind": "hit", "id": hero.id, "damage": damage, "health": hero.health, "critical": False}, {"kind": "look"}]

    def do_disarm(self):
        thing = self.dungeon.thing_at(*spot(self.hero))
        works, events = self.check("Tinkering", self.difficulty(11), "Disarm the trap")
        if not works: return events + self.spring(thing, True) + self.meet()
        self.dungeon.remove(thing)
        return events + [{"kind": "log", "text": "It goes quiet. Nice work."}, {"kind": "look"}] + self.learn(5 + 5 * self.dungeon.danger) + self.meet()

    def step_on(self, thing):
        kind, dungeon = thing["kind"], self.dungeon
        if kind == "secret": return []
        told = self.own_thing(thing) if self.is_own and self.campaign else None
        if told is not None: return told
        if kind == "trap":
            if thing["hidden"]: return self.spring(thing)
            best = self.best_at("Tinkering")
            return self.show("A trap", "You stand right in front of it, and nothing has happened yet. Whoever is best at Tinkering can try to disarm it. If that fails, it goes off.", [(f"Disarm it ({best.name}, needs {self.difficulty(11)})", ("disarm",)), ("Step around it", ("close",))])
        if kind == "exit":
            return self.show(dungeon.title, "The way out. " + ("This place is cleared." if dungeon.is_cleared else "The boss is still in here." if any(f.is_boss for f in dungeon.foes) else ""), [("Leave", ("leave",)), ("Stay", ("close",))])
        if kind == "stairs":
            name = thing["name"] if self.shows_names and self.uses_names else "Another folder"
            return self.show("Stairs down", f"{name}. It's deeper in there: danger {dungeon.danger + 1}.", [("Go down", ("down", thing["path"], thing["name"])), ("Not yet", ("close",))])
        if kind == "camp": return self.show("A quiet corner", "You could rest here once. Everyone gets half their health and all their energy back.", [("Rest", ("camp",)), ("Not yet", ("close",))])
        dungeon.remove(thing)
        if kind == "gold":
            gold = self.dice.throw("3d6")[0] + 3 * dungeon.danger
            self.bag["gold"] += gold
            self.count("gold", gold)
            return [{"kind": "found", "what": "gold", "text": f"{gold} gold on the floor!"}]
        what = {"potion": "potions", "battery": "batteries", "torch": "torches"}[kind]
        self.bag[what] += 1
        return [{"kind": "found", "what": kind, "text": {"potion": "A healing potion!", "battery": "A battery! It gives 5 energy.", "torch": "A torch!"}[kind]}]

    def touch(self, x, y):
        """The hero walks against something."""
        if self.dungeon:
            thing = self.dungeon.thing_at(x, y)
            if thing and thing["kind"] == "chest": return self.open_chest(thing)
            return self.own_thing(thing) if thing and thing["kind"] == "person" and self.campaign else self.tale_step()
        place = self.realm.at(x, y)
        return self.visit(place) if place else []

    def open_chest(self, thing, key=""):
        name = f"\"{thing['name']}\". " if thing.get("name") and self.shows_names else ""
        seen = thing.get("looked")
        if seen is None: # Somebody looks at it first
            works, events = self.check("Perception", self.difficulty(12), "Look at the chest")
            thing["looked"] = works
        else: works, events = seen, []
        hint = ("It has teeth. It's a mimic!" if thing["mimic"] else "There's a trap on the lock." if thing["trap"] else "It looks safe.") if works else "It looks like a chest. Probably."
        pick, bash = self.best_at("Tinkering"), self.best_at("Athletics")
        goal = self.difficulty(11)
        options = [(f"Pick the lock ({pick.name}, needs {goal})", ("chest", "Tinkering", key)), (f"Bash it open ({bash.name}, needs {goal + 1})", ("chest", "Athletics", key)), ("Leave it", ("close",))]
        self.chest = thing
        return events + self.show("A chest", name + hint, options)

    def try_chest(self, skill, key):
        thing = self.chest
        if thing["mimic"]:
            foe = make_foe("", "mimic" if self.hero.level > 1 else "worm", max(1, self.dungeon.danger if self.dungeon else self.chapter * 2), f"mimic{self.totals.get('steps', 0)}")
            foe.x, foe.y = thing["x"], thing["y"]
            self.remove_chest(thing, key)
            if not self.dungeon: foe.x, foe.y = self.realm.free_near(spot(self.hero), 1, {spot(m) for m in self.party})[0]
            self.foes.append(foe)
            return [{"kind": "log", "text": "The chest bites! It was a mimic!"}, {"kind": "spawn", "id": foe.id}] + self.meet()
        works, events = self.check(skill, self.difficulty(11) + (skill == "Athletics"), "Pick the lock" if skill == "Tinkering" else "Bash it open")
        thing["tries"] = thing.get("tries", 0) + 1
        if not works:
            if thing["trap"]:
                thing["trap"] = False
                who = self.best_at(skill)
                hurt, words = self.dice.throw(f"{1 + (self.dungeon.danger if self.dungeon else self.chapter) // 3}d6")
                hurt = min(hurt, who.health - 1)
                who.health -= hurt
                events += [{"kind": "log", "text": f"A trap! {words} = {hurt} damage to {who.name}."}, {"kind": "hit", "id": who.id, "damage": hurt, "health": who.health, "critical": False}]
            if thing["tries"] >= 3:
                self.remove_chest(thing, key)
                return events + [{"kind": "log", "text": "The lock is jammed for good. Nothing to get here."}, {"kind": "look"}]
            return events + self.open_chest(thing, key)
        self.remove_chest(thing, key)
        self.count("chests")
        gold = self.dice.throw("4d6")[0] + 5 * (self.dungeon.danger if self.dungeon else self.chapter)
        self.bag["gold"] += gold
        self.count("gold", gold)
        events.append({"kind": "found", "what": "chest", "text": f"{gold} gold in the chest!"})
        if thing.get("treasure"): return events + self.find_item(better=1)
        if self.dice.random.random() < 0.5: return events + self.find_item()
        self.bag["potions"] += 1
        return events + [{"kind": "log", "text": "And a potion."}]

    def remove_chest(self, thing, key):
        if self.dungeon and thing in self.dungeon.things: self.dungeon.remove(thing)
        if key: self.done[key] = self.day

    def find_item(self, better=0):
        item = make_item(self.dice.random, (self.dungeon.danger if self.dungeon else self.hero.level) + 3 * better, [m.kind for m in self.party])
        return self.put_in(item)

    def offer_item(self, item, price):
        """In the shop: for somebody, or for the bag."""
        self.item = item
        options = []
        for member in self.party:
            if gear.why_not(member, item): continue
            told = ", ".join(f"{name} {before} to {after}" for name, before, after in gear.changes(member, item, gear.slot_for(member, item)))
            options.append((f"Buy it for {member.name}" + (f": {told}" if told else ""), ("equip", member.id, price)))
        return self.show(item["name"], f"{describe_item(item)}. {price} gold, and you have {self.bag['gold']}.", options + [("Buy it, and put it in the bag", ("pack", price)), ("Don't buy it", ("shop",))])

    # --- Places on the desktop ---

    def show(self, title, text, options, what=""):
        self.card = {"title": title, "text": text, "options": options, "what": what}
        return [{"kind": "card"}]

    def name_of(self, place):
        return place["name"] if self.shows_names and self.uses_names and place["name"] else ""

    def title_of_place(self, place):
        if place["kind"] == "dungeon" and not self.name_of(place) and place["name"]: return "A dungeon"
        return place["title"]

    def is_done(self, place): return self.done.get(place["key"], 0) == self.day if place["kind"] != "dungeon" else False

    def visit(self, place):
        kind, key = place["kind"], place["key"]
        title, name = self.title_of_place(place), self.name_of(place)
        used = self.is_done(place)
        self.place = place
        told = self.tale_visit(place)
        if told is not None: return told
        close = ("Leave", ("close",))
        if kind == "dungeon":
            cleared = self.done.get(key, 0)
            told = f"Danger {place['danger']}. Your hero is level {self.hero.level}. " + ("It has a key you need." if key not in self.keys and len(self.keys) < KEYS_NEEDED and not self.is_own else "")
            if key in self.unfinished: told += " You have been in here. The boss still stands."
            if self.wish == "dead" and not self.has_dew: told += " " + (story.DEW_HERE if self.is_worthy(place["danger"]) else story.DEW_NOT_HERE)
            if cleared: told += f" You cleared it {'once' if cleared == 1 else f'{cleared} times'} already."
            return self.show(title, told, [("Go in", ("enter",)), close], kind)
        if kind == "lair":
            if len(self.keys) < KEYS_NEEDED:
                return self.show(title, story.LAIR_LOCKED.format(have=len(self.keys), keys=KEYS_NEEDED), [close], kind)
            return self.show(title, f"{story.LAIR_OPEN} Danger {place['danger']}.", [("Go in", ("enter",)), close], kind)
        if kind == "castle":
            told = (story.DEW_GOAL + " " if self.wish == "dead" and not self.has_dew else "") + f"Chapter {self.chapter}. {story.GOAL.format(keys=KEYS_NEEDED)} You have {len(self.keys)}. It's day {self.day}."
            return self.show(title, told, ([(story.HEAR_IT, ("tale", "start"))] if not self.tale["at"] else []) + [close], kind)
        if kind == "inn": return self.show(title, (self.own_inn() if self.is_own else story.READMES_BACK + " " if self.ending == "freed" else story.INN_EMPTY + " " if self.tale["at"] else "") + f"A bed costs {self.bed_price()} gold. Everyone is healed, and a new day begins. You have {self.bag['gold']} gold.", self.inn_options() + [close], kind)
        if kind == "shop":
            self.tale.pop("shop", None) # A campaign can have others
            return self.show_shop(title)
        if used: return self.show(title, "Nothing more here today. Come back after a night at the inn.", [close], kind)
        if kind == "chest":
            luck = random.Random(number_from(self.seed, key, self.day))
            thing = self.chest if getattr(self, "chest_key", None) == (key, self.day) else {"kind": "chest", "x": place["x"], "y": place["y"], "name": name, "trap": luck.random() < 0.4, "mimic": luck.random() < 0.15}
            self.chest_key = key, self.day
            return self.open_chest(thing, key)
        if kind == "shrine": return self.show(title, f"{f'A picture hangs here: {name}. ' if name else ''}It's peaceful. Everyone gets half their health and energy back.", [("Rest a moment", ("shrine",)), close], kind)
        if kind == "scroll":
            reader = self.best_at("Lore")
            return self.show(title, f"{f'It says {name}. ' if name else ''}The letters are tiny. {reader.name} could try to read it. Needs {self.difficulty(12)}.", [("Read it", ("read",)), close], kind)
        if kind == "stage": return self.show(title, f"{f'They play {name}. ' if name else ''}Sing along? It lifts everyone's energy, if somebody can hold a tune.", [("Sing", ("sing",)), close], kind)
        if kind == "trainer": return self.show(title, f"\"Hit the dummy, get better!\" A lesson costs {self.lesson_price()} gold and gives everyone {25 * self.hero.level} experience.", [("Take a lesson", ("lesson",)), close], kind)
        if kind == "gambler": return self.show(title, "\"High roll wins, friend. One d20 each, no tricks.\" You both bet 10 gold.", [("Bet 10 gold", ("bet",)), close], kind)
        return self.show(title, "\"" + self.dice.random.choice(self.campaign and self.campaign.about.get("rumors") or story.RUMORS) + "\"", [("Ask for help", ("ask",)), close], kind)

    def own_inn(self): return f"{self.fill_in(self.campaign.about['inn'])} " if self.campaign and self.campaign.about.get("inn") else ""

    def bed_price(self): return 0 if self.ending == "freed" else (5 + 3 * self.hero.level) // (2 if self.picked.get("mail") == "kept" and not self.is_early else 1)

    def lesson_price(self): return 15 + 10 * self.hero.level

    def price(self, item):
        """Charisma pays off: 4% less for every point."""
        best = max(m.mod("CHA") for m in self.party)
        return max(1, round(item["price"] * (1 - 0.04 * max(0, best)) * (1.1 if self.ending == "kept" else 1))) # Nobody likes to see the one with the keys

    def inn_options(self):
        options = [(f"Sleep ({self.bed_price()} gold)", ("sleep",))]
        if len(self.party) < MOST_MEMBERS and (not self.campaign or self.campaign.about.get("usual friends", True)):
            here = [kind for kind in RECRUITS if kind not in [m.kind for m in self.party]]
            random.Random(number_from(self.seed, self.day)).shuffle(here)
            asked = self.done.get("persuaded") == self.day
            for kind in here[:2]:
                if not asked: options.append((f"Persuade {RECRUITS[kind]} the {KINDS[kind].title} to join (needs {self.difficulty(13)})", ("persuade", kind)))
                options.append((f"Hire {RECRUITS[kind]} the {KINDS[kind].title} ({40 + 20 * self.hero.level} gold)", ("hire", kind)))
        options += [(f"Say goodbye to {m.name}", ("goodbye", m.id)) for m in self.party if m.id not in ("hero", "digit")]
        return options

    def stock(self):
        """What the shop has today."""
        if self.is_own and (own := self.own_stock()) is not None: return own
        luck = random.Random(number_from(self.seed, "shop", self.day, self.place["key"]))
        return [make_item(luck, self.hero.level + 1, [m.kind for m in self.party], slot) for slot in ("weapon", "armor", "trinket", "off" if self.day % 2 else "head")]

    def show_shop(self, title="Cache & Carry"):
        sold = self.done.get("sold", {}).get(str(self.day), []) if isinstance(self.done.get("sold"), dict) else []
        options = [("A potion (15 gold)", ("buy", "potions", 15)), ("A battery (15 gold)", ("buy", "batteries", 15)), ("A torch (4 gold)", ("buy", "torches", 4))]
        if not self.bag["lantern"]: options.append(("A lantern that never burns down, and lights 6 tiles (90 gold)", ("buy", "lantern", 90)))
        options += [(f"{describe_item(item)}: {self.price(item)} gold", ("try", number)) for number, item in enumerate(self.stock()) if self.shelf_of(number) not in sold]
        shop = self.campaign.shops.get(self.tale.get("shop", "")) if self.campaign else None
        if shop: title = shop["name"]
        return self.show(title, f"{self.fill_in(shop['text']) if shop and shop.get('text') else chr(34) + 'Everything is fresh!' + chr(34)} You have {self.bag['gold']} gold. Potions: {self.bag['potions']}, batteries: {self.bag['batteries']}, torches: {self.bag['torches']}.", options + ([("Sell something from your bag", ("open bag",))] if self.pack else []) + [("Leave", ("close",))], "shop")

    def pay(self, price):
        if self.bag["gold"] < price: return False
        self.bag["gold"] -= price
        self.count("spent", price)
        return True

    # --- What the buttons on a card do ---

    def choose(self, action):
        """action: what stands behind the label of an option. "enter" and "down" need files, so quest.py does them."""
        self.card = None
        what, *more = action
        return self.after_card(getattr(self, f"do_{what}")(*more) or [{"kind": "look"}])

    def do_close(self): return self.meet()

    def do_leave(self): return self.leave()

    def leave(self):
        self.leave_behind()
        self.gather(*self.away)
        return [{"kind": "scene"}] + self.offer_tale()

    def leave_behind(self):
        """Out of the dungeon. If its boss still stands, it stays as it is until the party comes back."""
        old, self.dungeon = self.dungeon, None
        if self.is_own: self.tale["inside"] = ""
        for member in self.party: member.light, member.dark_eyes, member.quiet = None, 0, 0 # It's bright outside
        if old and (not old.is_cleared or old.key.startswith("\1")): # In a campaign, everything stays as the party left it
            old.foes = [f for f in old.foes if f.is_up]
            self.unfinished[old.key] = old.save()

    def go_back_into(self, key):
        """The dungeon with this key as the party left it, or None."""
        saved = self.unfinished.get(key)
        if not saved: return None
        dungeon = Dungeon.load(saved)
        for foe in dungeon.foes: foe.health = foe.most_health # They had time to rest
        return dungeon

    def enter(self, dungeon):
        """Into a folder, or one floor deeper."""
        if not self.dungeon: self.away = spot(self.hero)
        self.dungeon = dungeon
        self.gather(*dungeon.start)
        if self.lamp_on and self.digit and self.digit.is_up and self.digit.charge and not self.digit.light: self.digit.light = {"kind": self.digit.lamp, "left": 0}
        self.look()
        self.totals["deepest"] = max(self.totals.get("deepest", 0), dungeon.depth)
        events = [{"kind": "scene"}, {"kind": "enter", "title": dungeon.title, "depth": dungeon.depth}]
        if not self.has_light(): events.append({"kind": "dark", "text": "It's dark in here. Press L to make some light."})
        if self.is_own: return events + self.chapter_enter() + (self.meet() if not self.card and not self.fight else []) # First the words, then the monsters
        return events + self.meet() + self.chapter_enter()

    # --- Light ---

    def has_light(self): return any(land.light_of(m) for m in self.party)

    def light_options(self):
        """[(label, action), ...] of what could give light now, or put it out."""
        if not self.dungeon: return []
        known = []
        for name, action in (("Daylight", ("light", "daylight")), ("Darkvision", ("cast", "Darkvision")), ("Pass without Trace", ("cast", "Pass without Trace"))):
            if self.fight or name == "Daylight" and self.shines("daylight") or name == "Darkvision" and self.hero.dark_eyes or name.startswith("Pass") and self.hero.quiet: continue
            for member in self.party:
                spell = next((s for s in member.spells if s.name == name), None)
                if spell and member.is_up and member.energy >= spell.cost:
                    known.append((f"{member.name} casts {name} ({spell.cost} energy)", (*action, member.id)))
                    break
        options = [(f"Put out {land.LIGHTS[m.light['kind']][0]} ({m.name})", ("dark", m.id)) for m in self.party if m.light]
        digit = self.digit
        if digit and digit.is_up and digit.charge and not digit.light: options.append((f"Switch on {digit.name}'s {'chest lamp' if digit.lamp == 'lamp' else 'glow'} ({digit.charge} steps left)", ("light", digit.lamp, "digit")))
        if self.has_light(): return options + known
        if self.bag["lantern"]: options.append(("Light the lantern. It never burns down", ("light", "lantern", "hero")))
        if self.bag["torches"] > 0: options.append((f"Light a torch ({self.bag['torches']} left, each lasts {land.LIGHTS['torch'][2]} steps)", ("light", "torch", "hero")))
        return options + [(f"{m.name} casts Light (1 energy)", ("light", "spell", m.id)) for m in self.party if m.is_up and m.rules.makes_light and m.energy > 0] + known

    def shines(self, kind): return any(m.light and m.light["kind"] == kind for m in self.party)

    def ask_light(self):
        """The L key: does it if there is only one way, and asks if there are more."""
        options = self.light_options()
        if self.fight and self.fight.has_acted or self.card or not options: return []
        if self.fight: # Without a card
            action = next((a for _, a in options if a[0] == "light"), None) if not self.has_light() else options[0][1]
            return self.do_light(*action[1:]) if action and action[0] == "light" else self.do_dark(options[0][1][1])
        if len(options) == 1: return self.choose(options[0][1])
        return self.show("Light", "Monsters notice a light from further away. In the dark you can sneak up more easily, but you see almost nothing.", options + [("Not now", ("close",))])

    def do_light(self, kind, id):
        member = next(m for m in self.party if m.id == id)
        name, _, lasts = land.LIGHTS[kind]
        if kind == "torch": self.bag["torches"] -= 1
        if kind == "spell": member.energy -= 1
        if kind == "daylight":
            member.energy -= 3
            for other in self.party: other.light = None
        member.light = {"kind": kind, "left": lasts}
        if kind == member.lamp: self.lamp_on = True
        elif self.fight: self.fight.has_acted = True
        self.look()
        return [{"kind": "lit", "id": id, "text": f"{member.name} {'casts Light' if kind == 'spell' else 'casts Daylight' if kind == 'daylight' else 'switches on ' + name if kind == member.lamp else 'lights ' + name}."}, {"kind": "look"}] + (self.meet() if not self.fight else [])

    def do_cast(self, name, id):
        """A spell that isn't for fights. Both are on the hero, who goes first."""
        member = next(m for m in self.party if m.id == id)
        member.energy -= next(s.cost for s in member.spells if s.name == name)
        member.count("skills")
        if name == "Darkvision": self.hero.dark_eyes = land.SPELL_STEPS
        else: self.hero.quiet = land.QUIET_STEPS
        self.look()
        return [{"kind": "lit", "id": id, "text": f"{member.name} casts {name}."}, {"kind": "look"}]

    def mend(self):
        """Outside of a fight: whoever can heals the one who needs it most. Returns [] if that isn't possible."""
        if self.fight or self.card: return []
        hurt = min(self.party, key=lambda m: m.health / m.most_health)
        ways = [(s.cost, m is hurt, m.id, m, s) for m in self.party for s in m.moves if m.is_up and s.kind == "heal" and s.cost <= m.energy and (s.reach or m is hurt)]
        if hurt.health >= hurt.most_health or not ways: return []
        _, _, _, member, spell = min(ways, key=lambda way: (way[0], -average(way[4].dice), way[2]))
        member.energy -= spell.cost
        member.count("skills")
        healed, words = self.dice.throw(spell.dice)
        more = max(0, member.mod("WIS")) + member.level
        before, hurt.health = hurt.health, min(hurt.most_health, hurt.health + healed + more)
        member.count("healed", hurt.health - before)
        return [{"kind": "heal", "id": hurt.id, "amount": hurt.health - before, "health": hurt.health}, {"kind": "log", "text": f"{member.name} casts {spell.name} on {hurt.name}: {words} + {more} = {healed + more}."}]

    def do_dark(self, id):
        member = next(m for m in self.party if m.id == id)
        name = land.LIGHTS[member.light["kind"]][0]
        if member.light["kind"] == member.lamp: self.lamp_on = False
        member.light = None
        self.look()
        return [{"kind": "log", "text": f"{member.name} puts out {name}."}, {"kind": "look"}]

    def do_camp(self):
        self.dungeon.remove(self.dungeon.thing_at(*spot(self.hero)))
        if self.digit: self.digit.charge = min(land.LAMP_CHARGE, self.digit.charge + land.BATTERY_CHARGE)
        return self.restore(0.5, 1)

    def do_shrine(self):
        self.done[self.place["key"]] = self.day
        return self.restore(0.5, 0.5)

    def restore(self, health, energy):
        events = []
        for member in self.party:
            before = member.health
            member.health = min(member.most_health, member.health + math.ceil(member.most_health * health))
            member.energy = min(member.most_energy, member.energy + math.ceil(member.most_energy * energy))
            events.append({"kind": "heal", "id": member.id, "amount": member.health - before, "health": member.health})
        return events

    def do_chest(self, skill, key): return self.try_chest(skill, key)

    def do_read(self):
        self.done[self.place["key"]] = self.day
        works, events = self.check("Lore", self.difficulty(12), "Read the scroll")
        if not works: return events + [{"kind": "log", "text": "It might be a shopping list."}]
        self.count("scrolls")
        if self.dice.random.random() < 0.12:
            self.hero.points += 1
            return events + [{"kind": "found", "what": "scroll", "text": "Ancient wisdom! You get a stat point. Spend it on your sheet."}]
        return events + [{"kind": "found", "what": "scroll", "text": "It makes sense!"}] + self.learn(20 * self.hero.level)

    def do_sing(self):
        self.done[self.place["key"]] = self.day
        works, events = self.check("Persuasion", self.difficulty(10), "Sing along")
        if not works: return events + [{"kind": "log", "text": "The band asks you to stop."}]
        return events + self.restore(0, 1)

    def do_lesson(self):
        if not self.pay(self.lesson_price()): return self.show("The training yard", "\"No gold, no lesson.\"", [("Leave", ("close",))])
        self.done[self.place["key"]] = self.day
        return self.learn(25 * self.hero.level)

    def do_bet(self):
        if self.bag["gold"] < 10: return self.show("The Lucky Bit", "\"Come back with 10 gold.\"", [("Leave", ("close",))])
        yours, theirs = self.dice.one(20), self.dice.one(20)
        played = self.done.get("bets", [0, 0])
        played = [self.day, played[1] + 1 if played[0] == self.day else 1]
        self.done["bets"] = played
        if yours > theirs:
            self.bag["gold"] += 10
            self.count("gold", 10)
        elif yours < theirs: self.pay(10)
        text = f"You rolled {yours}, they rolled {theirs}. " + ("You win 10 gold!" if yours > theirs else "You lose 10 gold." if yours < theirs else "A tie. Everyone keeps their gold.")
        if played[1] >= 5: self.done[self.place["key"]] = self.day
        return [{"kind": "dice", "faces": [yours, theirs], "text": text}] + self.show("The Lucky Bit", text + f" You have {self.bag['gold']} gold.", ([("Again", ("bet",))] if played[1] < 5 else []) + [("Leave", ("close",))], "gambler")

    def do_ask(self):
        self.done[self.place["key"]] = self.day
        works, events = self.check("Persuasion", self.difficulty(12), "Ask for help")
        if not works: return events + [{"kind": "log", "text": "The door closes. Politely."}]
        gift = self.dice.random.choice(["potions", "batteries", "gold"])
        much = 10 + 5 * self.hero.level if gift == "gold" else 1
        self.bag[gift] += much
        if gift == "gold": self.count("gold", much)
        return events + [{"kind": "found", "what": gift, "text": {"potions": "They give you a potion.", "batteries": "They give you a battery.", "gold": f"They give you {much} gold."}[gift]}]

    def do_sleep(self):
        if not self.pay(self.bed_price()):
            if self.bag["gold"] < self.bed_price() and all(m.health > m.most_health // 2 for m in self.party): return self.show("The Sleep Mode Inn", "\"No gold, no bed.\"", [("Leave", ("close",))])
            self.bag["gold"] = 0 # Never stuck: whoever is hurt may sleep in the stable
        self.sleep()
        return [{"kind": "night", "day": self.day}, {"kind": "scene"}] + self.dream()

    def do_persuade(self, kind):
        self.done["persuaded"] = self.day
        works, events = self.check("Persuasion", self.difficulty(13), f"Persuade {RECRUITS[kind]}")
        if works: return events + self.join(kind)
        return events + self.show("The Sleep Mode Inn", f"{RECRUITS[kind]} looks into the cup. \"Not for free.\"", self.inn_options() + [("Leave", ("close",))], "inn")

    def do_hire(self, kind):
        if self.pay(40 + 20 * self.hero.level): return self.join(kind)
        return self.show("The Sleep Mode Inn", "You don't have that much gold.", self.inn_options() + [("Leave", ("close",))], "inn")

    def join(self, kind):
        member = self.new_member(kind, RECRUITS[kind], kind, [s for s, _ in roll_stats(self.dice)], level=self.hero.level, species=OLD_FRIENDS[kind])
        taken = {spot(m) for m in self.party} | {spot(f) for f in self.walkers}
        member.x, member.y = self.ground.free_near(spot(self.hero), 1, taken)[0]
        self.party.append(member)
        self.count("friends")
        return self.write_story([{"kind": "joined", "id": member.id}])

    def do_goodbye(self, id):
        member = next(m for m in self.party if m.id == id)
        self.party.remove(member)
        return [{"kind": "log", "text": f"{member.name} waves and walks off."}, {"kind": "scene"}]

    def do_buy(self, what, price):
        if self.pay(price): self.bag[what] += 1
        return self.show_shop()

    def do_try(self, number):
        item = self.stock()[number]
        if self.bag["gold"] < self.price(item): return self.show_shop()
        self.offered = self.shelf_of(number)
        return self.offer_item(item, self.price(item))

    def do_equip(self, id, price):
        member, item = next(m for m in self.party if m.id == id), self.item
        if price:
            if not self.pay(price): return self.show_shop()
            self.done["sold"] = {str(self.day): (self.done.get("sold") or {}).get(str(self.day), []) + [self.offered]}
        self.change(member, gear.slot_for(member, item), item)
        events = [{"kind": "log", "text": f"{member.name} now has {describe_item(item)}."}, {"kind": "look"}]
        return events + (self.show_shop() if price else self.meet())

    def do_pack(self, price):
        if self.pay(price):
            self.done["sold"] = {str(self.day): (self.done.get("sold") or {}).get(str(self.day), []) + [self.offered]}
            self.pack.append({**self.item, "new": True})
        return self.show_shop()

    def do_shop(self): return self.show_shop()

    def do_sell(self): # Only on a card from before there was a bag
        self.bag["gold"] += self.item["price"] // 2
        self.count("gold", self.item["price"] // 2)
        return self.meet()

    def drink(self, what, target):
        """Outside of a fight."""
        if self.fight or self.bag.get(what, 0) < 1: return []
        if what == "potions" and target.health >= target.most_health or what == "batteries" and target.energy >= target.most_energy and (not target.lamp or target.charge > land.LAMP_CHARGE - 30): return []
        return give(self.dice, self.bag, what, target)

    # --- Looking back ---

    def lifetime(self):
        """[(name, value), ...] for the sheet: everything since the first hero."""
        t = self.totals
        beaten = sorted(((kind, count) for kind, count in t.get("kinds", {}).items() if kind in BEASTS), key=lambda kind: -kind[1]) # Not the ones of another campaign
        rows = [("Monsters beaten", t.get("monsters", 0)), ("Bosses beaten", t.get("bosses", 0)), ("Dungeons cleared", t.get("dungeons", 0)), ("Deepest floor", t.get("deepest", 0)), ("Chapters won", t.get("chapters", 0)),
                ("Fights won", t.get("won", 0)), ("Defeats", t.get("defeats", 0)), ("Ran away", t.get("fled", 0)), ("Damage dealt", t.get("damage", 0)), ("Combos", t.get("combos", 0)), ("Gold earned", t.get("gold", 0)),
                ("Chests opened", t.get("chests", 0)), ("Steps taken", t.get("steps", 0)), ("Nights slept", t.get("nights", 0)), ("Heroes made", t.get("heroes", 0))]
        return rows + ([("Most beaten", f"{BEASTS[beaten[0][0]].title} ({beaten[0][1]})")] if beaten else [])
