# Make your own campaign for Desktop Quest

A campaign is a folder with text files in it. You don't need to program. If you can change a line in Notepad, you can make one.

## Start in three steps

1. Say "play Desktop Quest" to Digit. On the first page, click the campaign button next to "Start the adventure", then **Make my own**. Digit puts a copy of the example into `data/campaigns/my-campaign`.
2. Open the files in that folder with Notepad and change something, such as a name or a text. Save.
3. Press **Look again** in the game. If something is wrong, you see which file and which entry, and what to do about it. If not, press **Play this one**.

Someone sent you a campaign? Put its folder into `data/campaigns`, and press **Look again**. To share yours, zip your folder and send it.

Campaign files are only text and pictures. They can't run anything on a computer.

**Tip:** you can give this page and the example's files to an AI and say what your story is about. Then paste what it writes into your files, and let the game check it.

## How the files work

The files end with `.toml`. The names of the files don't matter, because the game reads them all together. If you prefer JSON, `.json` files work too, with the same words.

```toml
# This is a note for yourself. The game skips it.

[monsters.crab]              # A new monster. "crab" is the name you use for it in your files
name = "Lantern Crab"        # Text goes in quotes
health = 7                   # Numbers don't
wanders = true               # Neither do true and false
weak = ["fire", "cold"]      # A list goes in [ ]
```

- A name with a space needs quotes: `[monsters."lantern crab"]`.
- For a long text, use three quotes at the start and at the end. An empty line starts a new paragraph.
- To write a quote inside a text with single quotes around it, put `\` before it: `"\"Hello,\" says Pell."` Between three quotes, you don't need that.
- `{hero}`, `{digit}`, `{gold}`, `{day}` and `{level}` in a text are filled in by the game. So are your own counters, such as `{trust}`.

## The campaign

Every campaign needs one `[campaign]`, and at least one scene.

| In `[campaign]` | What it is |
| --- | --- |
| `title`, `author`, `about` | What the player sees in the list. `title` is needed |
| `start` | The name of the first scene. Needed |
| `goal` | What to do, when none of the `[[goals]]` fits |
| `level` | The level heroes start with, 1 to 20 |
| `give` | What they start with, such as `["50 gold", "2 potions"]` |
| `inn` | A sentence about the inn |
| `rumors` | What villagers say |
| `usual_dungeons`, `usual_monsters`, `usual_friends` | `false` takes out the game's own dungeons, the monsters on the map, or the people for hire at the inn |

`[names]` gives the usual places new names: `castle = "Harbor Hall"`.

## Scenes

A scene is a card with a text and up to seven buttons.

```toml
[scenes.bridge]
title = "The bridge"
who = "troll"                # Its picture: a person, a monster, or a picture file
text = """A troll sits on the bridge and knits."""

    [[scenes.bridge.options]]
    say = "Ask it nicely"
    check = "Persuasion"
    difficulty = 12
    success = "over the bridge"
    failure = "troll laughs"

    [[scenes.bridge.options]]
    say = "Pay the toll (10 gold)"
    take = ["10 gold"]
    next = "over the bridge"

    [[scenes.bridge.options]]
    say = "Fight"
    fight = ["troll"]
    won = "over the bridge"
    lost = "in the river"
```

A scene without options gets a "Go on" button. `once = true` means that a place or a person shows it only once.

**What a button does.** Pick one of these:

| | |
| --- | --- |
| `next` | Shows another scene |
| `check`, `difficulty`, `success`, `failure` | Rolls the big die. Skills: Athletics, Stealth, Tinkering, Lore, Perception, Persuasion. 8 is easy, 12 is normal, 16 is hard |
| `fight`, `won`, `lost`, `fled` | A fight. Without `lost` or `fled`, the story goes on with `won`, so nobody gets stuck. `surprise = true` lets the heroes go first |
| `shop` | Opens one of your shops |
| `enter` | Goes into one of your dungeons |
| `leave = true` | Goes out of the dungeon. You can add `next` |
| `ending` | Ends the campaign |

**What changes.** Buttons and scenes can also have any of these:

| | |
| --- | --- |
| `set`, `clear` | Remembers a word, or forgets it: `set = ["met wick"]` |
| `add` | Counts: `add = { trust = 1 }` |
| `give`, `take` | Gold, potions, batteries, torches, a lantern or items: `give = ["20 gold", "Brass Lens"]`. `"random item"` works for `give`. A button with `take` is only there if the party has it |
| `experience`, `heal = true` | |
| `journal`, `lore` | A line for the story so far, or a page about the world |
| `join`, `goodbye` | Somebody joins the party, or leaves it |
| `banner` | A few big words across the screen |

## Conditions

Buttons, places, goals and events can have an `if`. Then they only count while all of it is true.

```toml
if = ["met wick", "not fed heron", "trust >= 2"]
```

| | |
| --- | --- |
| `"met wick"` | You used `set` with this word |
| `"trust >= 2"` | A counter, or `gold`, `level`, `day`, `members`, `potions`, `batteries`, `torches`. Also `<=`, `=`, `<` and `>` |
| `"has brass lens"` | The party has this item |
| `"with biscuit"` | This person is in the party |
| `"cleared tide cave"` | This dungeon is beaten |
| `"seen bridge"` | This scene was shown |
| `"class wizard"`, `"species elf"` | What the player's hero is |

Put `not` in front to turn it around.

## Places, goals and events

The map is the player's own desktop, so you can't draw it. Your places move into what is there: a house, a folder, the castle that stands on "This PC".

```toml
[places."net loft"]
name = "The Net Loft"
at = "house"
scene = "pell"
```

- **`at`:** `castle` (This PC), `lair` (the Recycle Bin), `dungeon`, `house`, `inn`, `shop`, `chest`, `shrine`, `scroll`, `stage`, `trainer` or `gambler`.
- **What happens there:** `scene`, or several `[[places.x.scenes]]` with an `if` each. The first one that fits comes. Or `shop`, or only a `text`.
- **`if` and `locked`:** who can't get in yet, and what they read at the door.

```toml
[[goals]]                    # The first one whose "if" is true is shown, with an arrow to the place
text = "Ask Old Pell about the lighthouse."
at = "net loft"

[[events]]                   # A scene that comes by itself, once
scene = "strange noise"
when = "night"               # walking, night, dungeon or anywhere
if = ["day >= 2"]
```

## Dungeons

The game can build one for you:

```toml
[dungeons.tower]
name = "The Lighthouse"
monsters = ["dust moth", "skeleton"]
boss = "moth"
cleared = "moth beaten"      # The scene after the boss
```

Or you draw it, up to 40 wide and 24 tall:

```toml
[dungeons.cellar]
name = "The Cellar"
monsters = ["rat"]
map = """
############
#@....#...c#
#.....+....#
#..m..#..$.#
####.#######
#.....W....#
############
"""
    [dungeons.cellar.letters]
    W = "person wick"
```

| Letter | | Letter | |
| --- | --- | --- | --- |
| `#` or a space | Rock | `$` | Gold |
| `.` | Floor | `^` | A hidden trap |
| `@` | The way in. Needed, once | `*` | A light |
| `B` | The boss | `z` | A place to rest |
| `m` | One of `monsters` | `+` | A secret door. Not everybody finds it, so put nothing important behind it |
| `c` | A chest | `p`, `b`, `t` | Potion, battery, torch |

For everything else, pick a letter and say what it is under `letters`:

- `"monster wolf"`, `"boss ogre"`, `"person wick"`, `"item Brass Lens"`
- `"scene altar"`: comes once, when somebody walks there. You can't see it on the floor
- `"stairs cellar"`: leads into another dungeon
- `"thing barrel"`: counter, cup, table, barrel, cart, door, lamp or tag
- `"picture statue.png"`: a picture of your own that stands there

More for a dungeon: `at` (where it is on the map, or `"nowhere"` if only stairs or a scene lead there), `text`, `danger` (1 to 20, or as hard as the hero is strong), `look` (halls, cave, crypt, mine, temple, ember, dump, inn), `bright = true`, `enter` (a scene when the party comes in), `reward`, `below` (stairs to another dungeon, in one that the game builds), `if` and `locked`.

## People

```toml
[people.wick]
name = "Wick"
picture = "keeper"
about = "\"I'm fine down here.\""     # When there's no scene for them
scene = "wick"                        # Or several, as with places
```

`picture` can be `keeper`, `villager`, `temp`, `digit`, a class, any monster, or your own file.

With a `class`, somebody can join the party: knight, wizard, ranger, cleric, rogue or robot. You can add `species` (human, dwarf, elf, gnome, halfling, orc, goliath, dragonborn, tiefling), `title` and `stats = { DEX = 15 }`. The party has room for four. If it's full, somebody goes home, and leaves their things behind.

## Monsters and animals

`like` is a monster that the game has. Yours starts as a copy of it, and you only write what is different.

bug, moth, spike, worm, ghost, can, tank, horse, rat, kobold, goblin, archer, wolf, skeleton, zombie, spider, magmin, specter, armor, cube, mimic, sweeper. Bosses: king, queen, glitch, ogre, minotaur, troll, dragon, collector.

| | |
| --- | --- |
| `picture` | Your own file, or a monster that it should look like |
| `health`, `armor`, `hit`, `damage` | At danger 1. A wolf has 10, 12, 4 and `"1d6"`. A boss has about 40, 14, 5 and `"1d10"`. They grow with the danger by themselves |
| `reach`, `speed` | In tiles |
| `dodge`, `mind`, `body` | What it adds when it resists something, from -5 to 8 |
| `kind_of_damage` | fire, cold, lightning, radiant, force, poison, acid, necrotic, slashing, piercing or bludgeoning |
| `weak`, `resists`, `immune` | Double, half and no damage from these |
| `traits` | pack, hates sun, sly, knocks, undead, stubborn, webs, venom, scares, bursts, drains, twice, grabs, charges, regrows |
| `special`, `special_name`, `summons` | Every third turn: slam, breath, summon or none |
| `experience` | |
| `wanders = true` | Some walk around on the map |
| `calm = true`, `scene` | An animal that never fights. The scene comes when somebody walks up to it |

## Items and shops

```toml
[items.coat]
name = "Keeper's Coat"
slot = "armor"
bonus = 1
resists = "cold"
price = 60
```

- **Without a `slot`,** it is something for the story, such as a key or a letter. It stays in the bag, and `"has ..."` can ask for it.
- **`slot`:** weapon, armor, off (the other hand), head or trinket.
- **`for`:** `["knight", "rogue"]`. Without it, everybody can use it.
- **Numbers:** `bonus` for weapons (to hit and damage) and armor. `armor`, `damage`, `health`, `energy`, `saves`, `speed` for anything. `raises = { DEX = 2 }` for the head and trinkets.
- **Special things:** `extra_damage = "1d6"` with `kind_of_damage` and maybe `only_against` (undead or boss), `resists`, `sees_in_the_dark`, `light`, `heals`, `quiet`, `hard_to_hit`, `no_critical_hits`.
- **`found_from_danger`:** then it can also turn up in chests, from that danger on.
- **More:** `price`, `about`, `picture`.

```toml
[shops.pell]
name = "Pell's table"
text = "\"Everything here was in the sea once.\""
sells = ["Keeper's Coat", "Harpoon"]
```

## Lore and endings

```toml
[lore.coast]                 # A page in the journal: J, then "The world"
title = "The coast"
text = """Forty houses, one harbor, and rocks with names."""
hidden = true                # Only after a scene or a button has: lore = "coast"

[endings.shared]
title = "Every eleventh turn"
text = """The light is back, and it has a hiccup."""
```

After an ending, the player can close the book and keep walking around.

## Pictures

PNG, JPG or WebP, in your campaign's folder, up to 5 MB. Square ones of about 256 pixels with a see-through background look best. Monsters should look to the right.

## Good to know

- **Saved games** keep what happened, not your texts. So you can fix a text while somebody plays. Don't rename a campaign's folder, or its saved games won't find it.
- **What you can't do:** new classes, new spells or new rules. Those are part of the game itself.
- **Only use what is yours.** Don't copy names, texts or pictures from books, films or other games into something that you share.
- **Check without the game:** `python digit/quest_campaign.py data/campaigns/my-campaign`
