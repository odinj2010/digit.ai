"""The species, spells, monsters, magic items and conditions that Desktop Quest took from the free fifth edition rules.

They come from the System Reference Document 5.2.1, which may be used by everyone who shows CREDIT. So CREDIT has
to stay word for word: here, on the game's first page and in README.md. Nothing in here may come from any other
book, and no other trademark or name of the publisher belongs in the game or in what is said about it.

The numbers are fitted to our board: one tile is 5 feet, long ranges are shorter, a spell costs energy instead of a
spell slot, and monsters grow with the danger of a place. All descriptions are our own words. The rules that read
these tables are in quest_rules.py. A save only holds the names, so numbers can change.
"""
CREDIT = ("This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is "
          "licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.")
CHANGES = "The material was shortened, reworded and fitted to this game."

# --- Species ---

# eyes: how many tiles it sees in the dark. 60 feet are 4 of our tiles and 120 feet are 6, or everyone could see whole rooms.
# speed: more tiles each turn. health: more for every level. resists: half damage. saves: the stats it resists with advantage.
# moves: what it can do in a fight besides the skills of its class, like the spells further down
FLAMES = dict(name="Fire Breath", cost=2, kind="area", text="Everything in front of you burns. Stronger from level 5 and 11.", reach=3, shape="cone", look="fire")
SPECIES = {
    "human": dict(title="Human", eyes=0, traits=("skillful", "inspired"), text="Trained in one more skill. Once a day, a miss gets a second try. Sees almost nothing in the dark."),
    "dwarf": dict(title="Dwarf", eyes=6, health=1, resists=("poison",), text="Sees 6 tiles in the dark. 1 more health each level, and half damage from poison."),
    "elf": dict(title="Elf", eyes=4, traits=("keen",), text="Sees 4 tiles in the dark and is trained in Perception. Learns Misty Step at level 5.",
                moves=[dict(name="Misty Step", level=5, cost=3, kind="step", text="Silver mist, and you stand up to 6 tiles away.", reach=6, look="smoke", bonus=True)]),
    "gnome": dict(title="Gnome", eyes=4, saves=("INT", "WIS", "CHA"), text="Sees 4 tiles in the dark. Advantage against everything that attacks the mind, such as fear."),
    "halfling": dict(title="Halfling", eyes=0, traits=("lucky", "brave"), text="Lucky: every 1 on the big die is rolled again. Hard to scare. Sees almost nothing in the dark."),
    "orc": dict(title="Orc", eyes=6, traits=("relentless",), text="Sees 6 tiles in the dark. Once a day, stays up with 1 health instead of falling. Can rush ahead.",
                moves=[dict(name="Adrenaline Rush", level=1, cost=1, kind="rush", text="As many steps again, and your action stays free.", look="light", bonus=True)]),
    "goliath": dict(title="Goliath", eyes=0, speed=1, traits=("stone",), text="1 more tile each turn. Takes up to 12 less damage from the first big hit of every fight. Sees almost nothing in the dark."),
    "dragonborn": dict(title="Dragonborn", eyes=4, resists=("fire",), text="Sees 4 tiles in the dark, breathes fire, and takes half damage from it.",
                       moves=[dict(FLAMES, level=1, dice="1d10"), dict(FLAMES, level=5, dice="2d10"), dict(FLAMES, level=11, dice="3d10")]),
    "tiefling": dict(title="Tiefling", eyes=4, resists=("fire",), text="Sees 4 tiles in the dark, throws Fire Bolts, and takes half damage from fire.",
                     moves=[dict(name="Fire Bolt", level=1, cost=1, kind="attack", text="A mote of fire that flies 7 tiles.", reach=7, dice="1d10", alone=True, look="fire")]),
}
# Digit is no species from any book. It is a robot, with its lamp and sensors, and poison only does half to it
OURS = {"robot": dict(title="", eyes=0, resists=("poison",), text="A robot with a lamp in its chest.")}

# --- Spells ---

# Each one: name, the level of the hero that learns it, energy, kind, text, and whatever else Skill in quest_rules.py has.
# holds: needs concentration, so one at a time, and damage can end it. bonus: leaves the action free. lifts: works on the fallen.
MISSILE = dict(cost=2, kind="missiles", text="Three glowing darts that never miss. More at higher levels.", reach=7, dice="1d4+1", times=3, look="spark", harm="force")
WARD = dict(cost=2, kind="buff", text="+5 armor until your next turn.", status="barrier", rounds=1, look="shield", bonus=True)
CURE = dict(cost=2, kind="heal", text="A touch that heals, even someone who is down.", reach=1, dice="2d8", look="heal", lifts=True)
FAITH = dict(cost=2, kind="boon", text="A shimmering field: +2 armor for one friend.", reach=5, status="faith", rounds=20, look="shield", holds=True, bonus=True)
HASTE = dict(cost=4, kind="boon", text="A friend moves twice as far, has +2 armor and one more attack each turn.", reach=4, status="hasted", rounds=10, look="lightning", holds=True)
MISTY = dict(cost=3, kind="step", text="Silver mist, and you stand up to 6 tiles away.", reach=6, look="smoke", bonus=True)
UNSEEN = dict(cost=3, kind="boon", text="Nobody sees a friend until they attack or cast. That first attack has advantage.", reach=1, status="invisible", rounds=20, look="smoke", holds=True)
IMAGES = dict(cost=3, kind="buff", text="Three copies of you. Most attacks hit a copy instead.", status="images", rounds=10, look="smoke")
SLOW = dict(cost=4, kind="area", text="Time gets thick: half the steps, -2 armor.", reach=7, radius=2, save="WIS", status="slowed", rounds=10, look="frost", holds=True)

SPELLS = {
    "knight": [
        dict(name="Cure Wounds", level=3, **CURE),
        dict(name="Shield of Faith", level=3, **FAITH),
        dict(name="Action Surge", level=4, cost=4, kind="again", text="Push yourself: act once more in this turn.", look="light", bonus=True),
        dict(name="Divine Smite", level=5, cost=3, kind="attack", text="Your weapon shines: 2d8 more, and 1d8 on top against the undead.", dice="2d8", look="light", harm="radiant")],
    "wizard": [
        dict(name="Magic Missile", level=1, **MISSILE),
        dict(name="Sleep", level=1, cost=2, kind="area", text="They nod off until something hurts them. Hits on sleepers are critical.", reach=6, radius=1, save="WIS", status="asleep", rounds=10, look="smoke", holds=True),
        dict(name="Shield", level=2, **WARD),
        dict(name="Darkvision", level=3, cost=2, kind="utility", text="The hero sees 8 tiles in the dark for 300 steps. Cast it with L.", look="light"),
        dict(name="Misty Step", level=3, **MISTY),
        dict(name="Web", level=3, cost=3, kind="zone", text="Sticky webs hold what is in them, and what walks in.", reach=6, radius=1, save="DEX", status="restrained", rounds=10, look="web", holds=True),
        dict(name="Scorching Ray", level=4, cost=3, kind="chain", text="Three rays of fire, each for a different monster.", reach=7, dice="2d6", times=3, look="fire"),
        dict(name="Lightning Bolt", level=5, cost=4, kind="area", text="Through everything in one line.", reach=8, shape="line", dice="5d6", look="lightning"),
        dict(name="Haste", level=6, **HASTE),
        dict(name="Fear", level=7, cost=4, kind="area", text="Everyone in front of you wants to be elsewhere.", reach=4, shape="cone", save="WIS", status="afraid", rounds=10, look="smoke", holds=True),
        dict(name="Cone of Cold", level=9, cost=6, kind="area", text="A blast of cold air in front of you.", reach=6, shape="cone", save="CON", dice="8d8", look="frost"),
        dict(name="Hold Monster", level=10, cost=5, kind="hex", text="It can't do anything, and hits from close by are critical.", reach=7, save="WIS", status="held", rounds=10, look="light", holds=True),
        dict(name="Disintegrate", level=12, cost=8, kind="hex", text="A thin green ray. What doesn't dodge is mostly dust.", reach=7, save="DEX", dice="10d6+30", look="acid", harm="force")],
    "ranger": [
        dict(name="Cure Wounds", level=2, **CURE),
        dict(name="Entangle", level=2, cost=2, kind="zone", text="Roots grab what is there, and what walks in.", reach=7, radius=1, save="STR", status="restrained", rounds=10, look="thorns", holds=True),
        dict(name="Darkvision", level=5, cost=2, kind="utility", text="The hero sees 8 tiles in the dark for 300 steps. Cast it with L.", look="light"),
        dict(name="Pass without Trace", level=5, cost=3, kind="utility", text="+10 to sneak up on monsters for 100 steps. Cast it with L.", look="smoke"),
        dict(name="Spike Growth", level=6, cost=3, kind="zone", text="Thorns: 2d4 damage for every tile that something walks there.", reach=7, radius=2, dice="2d4", rounds=10, look="thorns", holds=True)],
    "cleric": [
        dict(name="Guiding Bolt", level=1, cost=2, kind="attack", text="A bolt of light. The next attack on the target has advantage.", reach=7, dice="4d6", alone=True, status="glowing", rounds=2, look="light"),
        dict(name="Healing Word", level=1, cost=2, kind="heal", text="One word from far away. Also gets the fallen up.", reach=7, dice="2d4", look="heal", bonus=True, lifts=True),
        dict(name="Shield of Faith", level=2, **FAITH),
        dict(name="Daylight", level=5, cost=3, kind="utility", text="Sunlight, 9 tiles far, for 150 steps. Some monsters hate it. Cast it with L.", look="light"),
        dict(name="Spirit Guardians", level=5, cost=4, kind="zone", text="Spirits circle you: 3d8 to whoever starts a turn within 2 tiles, or half.", radius=2, save="WIS", dice="3d8", rounds=10, look="light", holds=True),
        dict(name="Revivify", level=6, cost=5, kind="revive", text="Brings a fallen friend back.", reach=1, look="heal"),
        dict(name="Mass Healing Word", level=7, cost=5, kind="heal all", text="Heals everyone, also the fallen, and leaves your action free.", dice="2d4", look="heal", bonus=True, lifts=True),
        dict(name="Flame Strike", level=9, cost=6, kind="area", text="A column of holy fire.", reach=7, radius=2, dice="10d6", look="fire")],
    "rogue": [
        dict(name="Invisibility", level=3, **UNSEEN),
        dict(name="Mirror Image", level=4, **IMAGES),
        dict(name="Misty Step", level=5, **MISTY)],
    "robot": [
        dict(name="Faerie Fire", level=2, cost=2, kind="area", text="Paints them in light. Everyone has advantage against them.", reach=6, radius=1, save="DEX", status="outlined", rounds=10, look="light", holds=True),
        dict(name="Magic Missile", level=3, **MISSILE),
        dict(name="Shield", level=3, **WARD),
        dict(name="Slow", level=5, **SLOW),
        dict(name="Haste", level=7, **HASTE)],
}

# --- Conditions ---

CONDITIONS = {"barrier": "Shielded", "faith": "Shield of Faith", "hasted": "Hasted", "invisible": "Invisible", "images": "Mirror images", "slowed": "Slowed", "asleep": "Asleep", "held": "Held", "afraid": "Afraid",
              "restrained": "Restrained", "prone": "On the ground", "outlined": "Outlined", "glowing": "Glowing"}
SKIPS = {"asleep", "held"} # Whoever has one of these does nothing
EASY_TO_HIT = {"asleep": "it's asleep", "held": "it's held", "restrained": "it's restrained", "outlined": "it's outlined", "glowing": "it glows"} # Attacks on them have advantage
HARD_TO_AIM = {"restrained": "restrained", "afraid": "afraid", "prone": "on the ground"} # Their own attacks have disadvantage

# --- Monsters ---

# health, armor, to hit, dice, reach, speed, DEX, experience, from which danger. All at danger 1, like the ones in quest_rules.py.
# will and body: what they add to saves with WIS, and with STR or CON.
NIGHT = ("asleep", "poisoned") # The undead and things that never lived don't sleep
MONSTERS = {
    "rat": dict(title="Giant Rat", health=6, armor=12, bonus=4, dice="1d4", reach=1, speed=4, dex=3, worth=17, traits=("pack",)),
    "kobold": dict(title="Kobold", health=6, armor=13, bonus=4, dice="1d4", reach=4, speed=4, dex=2, worth=20, will=-2, body=-1, traits=("pack", "hates sun")),
    "goblin": dict(title="Goblin", health=9, armor=14, bonus=4, dice="1d6", reach=1, speed=4, dex=2, worth=26, will=-1, traits=("sly",)),
    "archer": dict(title="Goblin Archer", health=8, armor=13, bonus=4, dice="1d6", reach=6, speed=4, dex=2, worth=30, from_danger=2, will=-1, traits=("sly",)),
    "wolf": dict(title="Wolf", health=10, armor=12, bonus=4, dice="1d6", reach=1, speed=6, dex=2, worth=30, body=1, traits=("pack", "knocks")),
    "skeleton": dict(title="Skeleton", health=11, armor=13, bonus=4, dice="1d6", reach=1, speed=4, dex=3, worth=28, will=-1, body=1, weak=("bludgeoning", "radiant"), immune=("poison", *NIGHT), traits=("undead",)),
    "zombie": dict(title="Zombie", health=14, armor=8, bonus=3, dice="1d8", reach=1, speed=2, dex=-2, worth=28, will=-1, body=3, weak=("radiant",), immune=("poison", *NIGHT), traits=("undead", "stubborn")),
    "spider": dict(title="Giant Spider", health=14, armor=13, bonus=4, dice="1d8", reach=1, speed=5, dex=3, worth=42, from_danger=2, body=1, traits=("webs", "venom")),
    "magmin": dict(title="Magmin", health=11, armor=13, bonus=4, dice="2d4", reach=1, speed=4, dex=2, worth=36, from_danger=2, harm="fire", weak=("cold",), immune=("fire",), traits=("bursts",)),
    "specter": dict(title="Specter", health=13, armor=12, bonus=4, dice="2d4", reach=1, speed=6, dex=2, worth=46, from_danger=3, harm="necrotic", resists=("fire", "cold", "lightning", "slashing", "piercing", "bludgeoning"), weak=("radiant",),
                    immune=("necrotic", "poison", "restrained", "held", "prone", *NIGHT), traits=("undead", "drains", "hates sun")),
    "armor": dict(title="Animated Armor", health=17, armor=16, bonus=4, dice="1d4", reach=1, speed=3, dex=0, worth=50, from_danger=3, will=-4, body=2, immune=("poison", "afraid", "held", *NIGHT), traits=("twice",)),
    "cube": dict(title="Gelatinous Cube", health=30, armor=6, bonus=4, dice="1d10", reach=1, speed=2, dex=-4, worth=60, from_danger=4, will=-2, body=5, harm="acid", immune=("acid", "prone", "afraid"), traits=("grabs",)),
    "mimic": dict(title="Mimic", health=22, armor=12, bonus=5, dice="1d8", reach=1, speed=2, dex=1, worth=60, will=1, body=2, harm="acid", immune=("acid", "prone"), traits=("grabs",)),
    # Bosses
    "ogre": dict(title="the Ogre", health=44, armor=11, bonus=5, dice="2d6", reach=1, speed=4, dex=-1, worth=140, will=-2, body=4),
    "minotaur": dict(title="the Minotaur", health=44, armor=13, bonus=5, dice="1d12", reach=1, speed=5, dex=0, worth=155, from_danger=3, will=3, body=4, traits=("charges",)),
    "troll": dict(title="the Troll", health=40, armor=13, bonus=5, dice="1d8", reach=2, speed=4, dex=1, worth=165, from_danger=5, will=-1, body=5, traits=("twice", "regrows")),
    "dragon": dict(title="the Red Dragon", health=52, armor=16, bonus=6, dice="2d6", reach=2, speed=5, dex=0, worth=220, from_danger=7, will=3, body=5, immune=("fire",), weak=("cold",)),
}
BOSSES = ["ogre", "minotaur", "troll", "dragon"]
# Who lives in which kind of dungeon, besides what crawls out of the files, and which bosses like it there. See THEMES in quest_land.py
NATIVES = {"halls": ["rat", "goblin", "armor", "archer"], "cave": ["rat", "wolf", "spider", "goblin", "cube"], "crypt": ["skeleton", "zombie", "specter"], "mine": ["kobold", "rat", "spider", "cube"],
           "temple": ["skeleton", "armor", "specter", "kobold"], "ember": ["magmin", "kobold", "armor"], "dump": ["rat", "zombie", "cube"]}
LORDS = {"halls": ["ogre", "minotaur"], "cave": ["ogre", "troll"], "crypt": ["minotaur"], "mine": ["ogre", "troll"], "temple": ["minotaur"], "ember": ["dragon", "ogre"]}
WANDERERS = ["wolf", "goblin", "archer", "rat"] # In the realm
# What the user reads about a trait, once such a monster was beaten
TRAITS = {"pack": "Hits better next to its friends", "hates sun": "Hates daylight", "sly": "Hits harder with advantage", "knocks": "Knocks you over", "undead": "Undead", "stubborn": "May get up once more, but not from light or a critical hit",
          "webs": "Throws webs", "venom": "Poisonous bite", "scares": "Frightens you", "bursts": "Explodes when it's beaten", "drains": "Drains energy", "twice": "Attacks twice", "grabs": "Holds on to you", "charges": "Charges from a distance", "regrows": "Heals each turn, unless fire or acid burned it"}

# --- Magic items ---

# slot, who can use it ("for", empty is everyone), from which danger it is found, price, and what it does:
# bonus (weapon: to hit and damage, armor: armor), dice and harm (more damage), only (only against these), ward (armor and saves),
# fixed (a stat that counts as this much), speed, eyes, energy, regrows, sneaks (advantage), blurs (attacks on you have disadvantage), solid (no critical hits), glows (tiles of light)
ITEMS = {
    "Flame Tongue": dict(slot="weapon", users=["knight", "rogue"], level=5, price=600, bonus=1, dice="2d6", harm="fire", glows=5, text="2d6 more fire damage, and it lights your way"),
    "Frost Brand": dict(slot="weapon", users=["knight", "rogue"], level=8, price=800, bonus=3, dice="1d6", harm="cold", resists="fire", text="1d6 more cold damage, half damage from fire"),
    "Dagger of Venom": dict(slot="weapon", users=["rogue"], level=3, price=320, bonus=1, dice="1d6", harm="poison", text="1d6 more poison damage"),
    "Mace of Disruption": dict(slot="weapon", users=["cleric"], level=4, price=450, bonus=1, dice="2d6", harm="radiant", only="undead", glows=4, text="2d6 more against the undead, and it lights your way"),
    "Oathbow": dict(slot="weapon", users=["ranger"], level=6, price=650, bonus=1, dice="2d6", harm="piercing", only="boss", text="2d6 more against bosses"),
    "Wand of the War Mage": dict(slot="weapon", users=["wizard"], level=4, price=480, bonus=2, dice="1d6", harm="force", text="1d6 more damage"),
    "Cloak of Protection": dict(slot="armor", users=[], level=1, price=160, bonus=1, ward=1, text="1 more armor, and +1 to all saves"),
    "Adamantine Armor": dict(slot="armor", users=[], level=4, price=380, bonus=2, solid=True, text="nobody lands a critical hit on you"),
    "Cloak of Displacement": dict(slot="armor", users=[], level=7, price=700, bonus=2, blurs=True, text="attacks on you have disadvantage until one hurts you"),
    "Goggles of Night": dict(slot="head", users=[], level=1, price=120, eyes=5, text="see 5 tiles in the dark, or 5 more"),
    "Driftglobe": dict(slot="trinket", users=[], level=1, price=140, glows=5, text="a floating light, 5 tiles far, that never burns down"),
    "Boots of Elvenkind": dict(slot="trinket", users=[], level=1, price=140, sneaks=True, text="advantage when you sneak"),
    "Gauntlets of Ogre Power": dict(slot="trinket", users=["knight"], level=2, price=260, fixed=("STR", 19), text="your Strength is 19"),
    "Headband of Intellect": dict(slot="head", users=["wizard"], level=2, price=260, fixed=("INT", 19), text="your Intelligence is 19"),
    "Pearl of Power": dict(slot="trinket", users=[], level=3, price=280, energy=3, text="3 more energy"),
    "Ring of Protection": dict(slot="trinket", users=[], level=3, price=280, ward=1, text="+1 armor, and +1 to all saves"),
    "Amulet of Health": dict(slot="trinket", users=[], level=4, price=360, fixed=("CON", 19), text="your Constitution is 19"),
    "Boots of Speed": dict(slot="trinket", users=[], level=5, price=420, speed=2, text="2 more tiles each turn"),
    "Ring of Regeneration": dict(slot="trinket", users=[], level=7, price=650, regrows=True, text="heals you a little each turn, and while you walk"),
}
