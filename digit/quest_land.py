"""The land around the icons in Desktop Quest, and what light does in its dungeons. Only rules, no pictures.

shape_land() turns the free tiles of a realm into a landscape: one or two lakes, mountains, forests, and roads
that lead to every place. The same seed and icons always give the same land.
"""
import heapq
import math
import random

WATER, MOUNTAIN, FOREST, ROAD, BRIDGE = "water", "mountain", "forest", "road", "bridge"
WALLS = {WATER, MOUNTAIN} # Nobody walks here
SIDES = [(0, 1), (1, 0), (-1, 0), (0, -1)]
AROUND = SIDES + [(1, 1), (-1, 1), (1, -1), (-1, -1)]

# How far a light reaches, in tiles, and how many steps or rounds it lasts
LIGHTS = {"torch": ("a torch", 4, 150), "lantern": ("the lantern", 6, 0), "spell": ("a light spell", 5, 120), "daylight": ("the daylight", 9, 150),
          "lamp": ("the chest lamp", 10, 0), "glow": ("its own glow", 5, 0)} # These two are Digit's, and run on its charge
LAMP_CHARGE = 160 # Steps and rounds that Digit's light lasts. Enough for most of a dungeon, but not for all of it
BATTERY_CHARGE = 60 # What a battery adds
SPELL_EYES, SPELL_STEPS, QUIET_STEPS = 8, 300, 100 # How far Darkvision lets someone see, how long it lasts, and how long Pass without Trace does
BEAM = 4 # Tiles that the lamp reaches in a corridor, and out of the room that Digit is in
EVEN_BLIND = 1 # The tiles right next to someone can be felt, so nobody is ever stuck
LAMP_SEEN = 7 # How far away a monster notices someone in the light of the lamp
MONSTER_EYES = 5 # How far away a monster notices someone with a light, or in one
IN_THE_DARK = 3 # The same for someone in the dark

# The looks of dungeons. Which one a folder has depends only on the folder. The number is how many of its rooms have a light
THEMES = {"halls": 0.45, "cave": 0.4, "crypt": 0.35, "mine": 0.4, "temple": 0.4, "ember": 0.7}
LAIR_THEME = "dump"
INN = "\0inn" # The key of the inn when the story goes in, see quest_tale.py
LAST = "\0last" # The key of the last room of chapter 1, see quest_chapter.py


def light_of(member):
    """How many tiles the light that someone carries or wears reaches."""
    if not member.light or member.light["kind"] in ("lamp", "glow") and not member.is_up: return member.glow
    return max(LIGHTS[member.light["kind"]][1], member.glow)


def noise(cols, rows, size, luck):
    """Soft random hills: {tile: 0 to 1}. size is about how many tiles one hill is wide."""
    wide, tall = int(cols / size) + 3, int(rows / size) + 3
    knots = [[luck.random() for _ in range(wide)] for _ in range(tall)]
    def soft(t): return t * t * (3 - 2 * t)
    found = {}
    for x in range(cols):
        for y in range(rows):
            a, b = x / size, y / size
            i, j, u, v = int(a), int(b), soft(a % 1), soft(b % 1)
            found[x, y] = (knots[j][i] * (1 - u) + knots[j][i + 1] * u) * (1 - v) + (knots[j + 1][i] * (1 - u) + knots[j + 1][i + 1] * u) * v
    return found


def open_ground(realm):
    """The biggest piece of land that is left between the places, if there were no water and no mountains."""
    left, best = {(x, y) for x in range(realm.cols) for y in range(realm.rows)} - set(realm.taken), set()
    while left:
        piece, border = set(), [left.pop()]
        while border:
            x, y = border.pop()
            piece.add((x, y))
            for dx, dy in SIDES:
                if (x + dx, y + dy) in left:
                    left.discard((x + dx, y + dy))
                    border.append((x + dx, y + dy))
        if len(piece) > len(best): best = piece
    return best


def spread_places(realm):
    """Icons can stand so close together that nobody gets to some of them. Then one after the other moves to a free spot, until all can be reached."""
    def shut_off(land): return sum(not any((p["x"] + dx, p["y"] + dy) in land for dx, dy in AROUND) for p in realm.places)
    land = open_ground(realm)
    shut = shut_off(land)
    for _ in range(2 * len(realm.places)):
        if not shut: return
        # The one that opens up the most when it is gone
        def opens(place):
            here = place["x"], place["y"]
            del realm.taken[here]
            left = open_ground(realm)
            realm.taken[here] = place
            return shut_off(left) - (place["kind"] in ("castle", "lair")) * 0.1, -len(left)
        place = min(realm.places, key=opens)
        here = place["x"], place["y"]
        del realm.taken[here]
        for tile in sorted(open_ground(realm) - {here}, key=lambda t: (math.hypot(t[0] - here[0], t[1] - here[1]), t)):
            realm.taken[tile] = place
            place["x"], place["y"] = tile
            left = open_ground(realm)
            if (shut_off(left), -len(left)) < (shut, -len(land)): break
            del realm.taken[tile]
        else:
            realm.taken[here] = place
            place["x"], place["y"] = here
            return
        land, shut = left, shut_off(left)


def shape_land(realm, seed):
    luck = random.Random(f"land {seed}")
    cols, rows, land = realm.cols, realm.rows, {}
    spread_places(realm)
    ground = open_ground(realm)
    high, wet = noise(cols, rows, 4.2, luck), noise(cols, rows, 3.1, luck)
    near = {(p["x"] + dx, p["y"] + dy) for p in realm.places for dx, dy in SIDES}
    free = sorted(ground - near)
    if free:
        def edge(share, field): return sorted(field[t] for t in free)[min(len(free) - 1, int(share * len(free)))]
        low, top, damp = edge(0.17, high), edge(0.83, high), edge(0.62, wet)
        for tile in free:
            if high[tile] < low: land[tile] = WATER
            elif high[tile] > top: land[tile] = MOUNTAIN
        for tile in sorted(ground):
            if tile not in land and wet[tile] > damp: land[tile] = FOREST
        for tile in [t for t in land if land[t] in WALLS]: # A single tile of water is a puddle
            if not any(land.get((tile[0] + dx, tile[1] + dy)) == land[tile] for dx, dy in SIDES): land[tile] = FOREST
    build_roads(realm, land, ground, high)
    # Nobody can be on a meadow that no way leads to
    reached, border = set(), [next(iter(sorted(t for t in ground if land.get(t) in (ROAD, BRIDGE))), None)]
    while border and border[0]:
        x, y = border.pop()
        if (x, y) in reached: continue
        reached.add((x, y))
        border += [t for dx, dy in SIDES if (t := (x + dx, y + dy)) in ground and land.get(t) not in WALLS and t not in reached]
    for x in range(cols):
        for y in range(rows):
            if reached and (x, y) not in realm.taken and (x, y) not in reached and land.get((x, y)) not in WALLS: land[x, y] = MOUNTAIN
    realm.land = land


def build_roads(realm, land, ground, high):
    """From the castle to every place, around lakes and mountains where that isn't too far. Otherwise there is a bridge or a pass."""
    prices = {None: 1.0, FOREST: 1.7, WATER: 6.0, MOUNTAIN: 7.0, ROAD: 0.25, BRIDGE: 0.25}
    def beside(place): return [t for dx, dy in AROUND if (t := (place["x"] + dx, place["y"] + dy)) in ground]
    places = [p for p in realm.places if beside(p)]
    if not places: return
    first = next((p for p in places if p["kind"] == "castle"), places[0])
    start = beside(first)[0]
    land[start], network = ROAD, {start}
    for place in sorted(places, key=lambda p: math.hypot(p["x"] - first["x"], p["y"] - first["y"])):
        doors = beside(place)
        if any(t in network for t in doors): continue
        costs, came, border = {t: 0.0 for t in network}, {}, [(0.0, t) for t in sorted(network)]
        heapq.heapify(border)
        while border:
            cost, tile = heapq.heappop(border)
            if cost > costs[tile]: continue
            if tile in doors: break
            for dx, dy in SIDES:
                after = tile[0] + dx, tile[1] + dy
                if after not in ground: continue
                price = cost + prices[land.get(after)] + 0.8 * high[after]
                if price < costs.get(after, 1e9):
                    costs[after], came[after] = price, tile
                    heapq.heappush(border, (price, after))
        else: continue
        while tile not in network:
            network.add(tile)
            land[tile] = BRIDGE if land.get(tile) == WATER else ROAD
            tile = came[tile]


def theme_of(key, is_lair=False):
    """The look of a dungeon. key: the place's."""
    if is_lair: return LAIR_THEME
    if key == LAST: return LAIR_THEME
    if key == INN: return "inn"
    if str(key).startswith("\1"): # Of a campaign, with its look in between, see own_key() in quest_teller.py
        _, look, key = str(key).split("\1", 2)
        if look: return look
    return list(THEMES)[sum(ord(c) * (i + 3) for i, c in enumerate(str(key))) % len(THEMES)]
