"""Plays the scenes of quest_story.py inside Desktop Quest: cards with choices, what they do, and what the realm remembers.

A scene is an entry in story.SCENES. Its texts can change at any time. What the save holds is only where the
story is (`at`), and what the user picked (`picked`), so other scenes can ask for it later.
"""
import quest_chapter as chapter
import quest_land as land
import quest_rules as rules # Which imports this file first, so its names are only used once everything is there
import quest_story as story
import quest_teller as teller

INN = land.INN
ROOM = ["##############", # The inn from the inside
        "#.........####",
        "#.........#..#",
        "#............#",
        "#.........#..#",
        "#.........####",
        "#.........####",
        "##############"]
INN_START, KEEPER, IN_THE_PANTRY = (2, 5), (7, 1), (12, 3)
INN_LAMPS = [[1, 1, 7], [9, 1, 7], [9, 6, 7]]
EARLY = ("road", "cart", "fight on the road", "trail", "inn", "talk", "dark", "fight in the dark", "tag") # Before the realm opens up


class Tale(chapter.Chapter, teller.Teller):
    """The part of Game that tells the story. at: "" (never started), one of EARLY, "dungeon", "done", or "own" in a campaign that somebody wrote, see quest_teller.py."""

    def new_tale(self):
        self.tale = {"at": "", "picked": {}, "cart": None, "was_offered": False}
        self.number = "05" # On Digit's chest. From quest.py, never saved

    @property
    def picked(self): return self.tale["picked"]

    @property
    def is_early(self): return self.tale["at"] in EARLY

    def tag(self):
        """The number on what was found at the inn: the one before Digit's own."""
        return self.picked.get("number") or f"{(int(self.number) - 1) % 100:02d}"

    # --- Scenes ---

    def scene(self, name):
        """Shows a scene as a card, or puts it behind one that is open."""
        about = story.SCENES[name]
        words = self.words()
        options = [(label.format(**words), ("tale", *what)) for label, *what in about["options"]]
        card = {"title": about["title"].format(**words), "text": about["text"].format(**words), "options": options, "what": f"foe {self.tale['boss']}" if about.get("who") == "boss" else about.get("who", "")}
        if self.card: self.card_before = card
        else: self.card = card
        return [{"kind": "card"}]

    def words(self):
        """What {} in a text of the story stands for."""
        return {"hero": self.hero.name, "digit": self.digit.name if self.digit else "Digit", "tag": self.tag(), "number": self.number, "reason": self.tale.get("reason", ""), **self.older_numbers()}

    def do_tale(self, name="", topic="", answer=""):
        """A button of a scene. name: the next scene, or one of the things below that happen."""
        if topic: self.picked[topic] = answer
        happens = getattr(self, f"tale_{name.replace(' ', '_')}", None) if name else None
        return happens() if happens else self.scene(name) if name else [{"kind": "look"}]

    def after_card(self, events):
        """The scene that had to wait for another card."""
        if self.is_own and not self.card_before: return events + self.own_step()
        if self.card or self.fight or not self.card_before: return events
        self.card, self.card_before = self.card_before, None
        return events + [{"kind": "card"}]

    # --- The opening ---

    def offer_tale(self):
        """Once, for a hero from before there was a story."""
        if self.tale["at"] or self.tale["was_offered"] or self.dungeon or self.fight: return []
        self.tale["was_offered"] = True
        return self.scene("offer")

    def tale_start(self):
        """The party stands on a road, on its way to the inn. The cart lies in between."""
        self.tale = {"at": "road", "picked": {}, "cart": None, "was_offered": True, "part": 0, "told": []}
        self.walkers = []
        way = self.way_to_inn()
        if len(way) < 5: return self.tale_trail() # A tiny desktop
        self.gather(*way[0])
        self.tale["cart"] = list(way[min(6, len(way) - 2)])
        self.tell_story(story.JOURNAL["start"])
        return [{"kind": "scene"}] + self.scene("road")

    def way_to_inn(self):
        """A walk of up to 14 tiles that ends at the inn's door."""
        inn = next((p for p in self.realm.places if p["kind"] == "inn"), None)
        doors = [t for dx, dy in rules.DIRECTIONS if inn and self.realm.is_floor(*(t := (inn["x"] + dx, inn["y"] + dy)))]
        if not doors: return []
        ways = {tile: way for tile, way in self.realm.ways(doors[0]).items() if self.realm.land.get(tile) in (land.ROAD, None)}
        if not ways: return []
        best = max(ways, key=lambda t: (min(len(ways[t]), 14), self.realm.land.get(t) == land.ROAD, -len(ways[t]), t))
        return list(reversed(ways[best][:-1])) and [best, *reversed(ways[best][:-1]), doors[0]]

    def cart(self):
        """Where the cart lies, or None. The desktop may have changed since."""
        at = self.tale["cart"]
        if not at or self.dungeon or not self.is_early: return None
        if not self.realm.is_floor(*at): at = self.tale["cart"] = list((self.realm.free_near(rules.spot(self.hero), 9) or [rules.spot(self.hero)])[-1])
        return tuple(at)

    def goal(self):
        """(what to do now, the tile it is at or None)"""
        at = self.tale["at"]
        if self.is_own: return self.own_goal()
        if self.is_told and not self.fight: return self.chapter_goal()
        if self.fight or at not in story.GOALS: return "", None
        if self.dungeon: return (story.GOALS["talk" if at != "dark" else "gone"], KEEPER) if self.dungeon.key == INN else ("", None)
        if at in ("road", "cart"): tile = self.cart()
        else: tile = next(((p["x"], p["y"]) for p in self.realm.places if p["kind"] == "inn"), None)
        return story.GOALS[at], tile

    def next_dungeon(self): return min((p for p in self.realm.places if p["kind"] == "dungeon"), key=lambda p: (p["key"] in self.keys, p["danger"]), default=None)

    def tale_step(self):
        """After each step of the hero."""
        if self.card or self.fight: return []
        if self.is_own: return self.own_step()
        at, here = self.tale["at"], rules.spot(self.hero)
        if at in ("road", "cart") and (cart := self.cart()) and rules.far(here, cart) <= 1:
            self.tale["at"] = "cart"
            return [{"kind": "says", "what": "cart"}] + self.scene("cart")
        if self.dungeon and self.dungeon.key == INN and at in ("inn", "talk") and rules.far(here, KEEPER) <= 2:
            self.tale["at"] = "talk"
            return self.scene("keeper")
        return self.chapter_step() if self.dungeon and self.is_told else []

    def tale_visit(self, place):
        """At the door of a place. None if the story has nothing to do with it now."""
        if self.is_own: return self.own_visit(place)
        if self.is_told: return self.chapter_visit(place)
        if place["kind"] != "inn" or not self.is_early: return None
        return self.scene("too early") if self.tale["at"] in ("road", "cart") else self.enter_inn()

    def tale_foes(self, beasts, tiles):
        danger = max(1, (self.chapter - 1) * 4 + min(4, (self.hero.level + 1) // 2))
        foes = []
        for number, (beast, tile) in enumerate(zip(beasts, tiles)):
            foe = rules.make_foe("", beast, danger, f"tale{number}")
            foe.x, foe.y = tile
            foes.append(foe)
        return foes

    def tale_fight(self, foes, surprised):
        if self.dungeon: self.dungeon.foes = foes
        else: self.walkers = foes
        self.fight = rules.Fight(self.ground, self.party, foes, self.dice, self.totals, self.shows_names, self.foes)
        self.count("fights")
        return [{"kind": "look"}] + self.fight.begin(surprised=surprised)

    def tale_ambush(self):
        """Bugs from the bushes. Whoever picked up the letters first didn't hear them."""
        self.tale["at"] = "fight on the road"
        taken = {rules.spot(m) for m in self.party}
        tiles = [t for t in self.realm.ways(rules.spot(self.hero), 9) if t not in taken and 2 <= rules.far(t, rules.spot(self.hero)) <= 4 and self.realm.sees(rules.spot(self.hero), t)]
        tiles.sort(key=lambda t: (self.realm.land.get(t) != land.FOREST, -rules.far(t, rules.spot(self.hero)), t))
        tiles += [t for t in self.realm.free_near(rules.spot(self.hero), 9, taken) if t not in tiles]
        if not tiles: return self.tale_trail() # No room for anybody else on a crowded desktop
        listened = self.picked.get("mail") != "kept"
        return [{"kind": "log", "text": story.AMBUSH["heard" if listened else "missed"]}, {"kind": "log", "text": story.HOW_TO_FIGHT}] + self.tale_fight(self.tale_foes(["bug", "bug"], [tiles[0], tiles[min(2, len(tiles) - 1)]]), listened)

    def tale_fought(self, result):
        """A fight of the story is over. Nobody has to do it twice: a defeat only changes how it goes on."""
        at = self.tale["at"]
        if self.is_own: return self.own_fought(result)
        if at == "fight on the road":
            self.tale["at"] = "trail"
            if result != "won": self.walkers = []
            self.picked["ambush"] = result
            return self.scene({"won": "trail", "fled": "trail fled", "lost": "trail lost"}[result])
        if at == "fight in the dark":
            self.tale["at"] = "tag"
            self.picked.update(sweeper=result, number=self.tag())
            return self.scene("tag" if result == "won" else "tag lost")
        return []

    def tale_trail(self):
        self.tale.update(at="inn", cart=None)
        self.tell_story(story.JOURNAL["trail"])
        return [{"kind": "look"}]

    def enter_inn(self):
        """The common room and a pantry. Not a dungeon with a boss, so it counts as cleared."""
        room = rules.Dungeon(len(ROOM[0]), len(ROOM), INN, story.TITLES["inn"], 1)
        room.grid, room.start, room.is_cleared = list(ROOM), INN_START, True
        room.lights = [list(lamp) for lamp in INN_LAMPS]
        room.add("keeper", KEEPER, solid=True)
        for x in (6, 7, 8): room.add("cup" if x == 8 else "counter", (x, 2), solid=True)
        for tile in ((4, 3), (3, 6), (7, 5)): room.add("table", tile, solid=True)
        room.add("barrel", (12, 2), solid=True)
        room.add("barrel", (11, 4), solid=True)
        self.away, self.dungeon = rules.spot(self.hero), room
        self.gather(*INN_START)
        self.look()
        return [{"kind": "scene"}, {"kind": "banner", "text": story.TITLES["inn"].upper(), "noise": "portal_open"}, {"kind": "look"}]

    def tale_listen(self):
        self.bag["potions"] += 1
        self.bag["torches"] += 1
        return self.scene("listened")

    def tale_mail(self): return self.scene("mail kept" if self.picked.get("mail") == "kept" else "mail left")

    def lamps(self, on):
        self.dungeon.lights, self.dungeon.glow = [list(lamp) for lamp in INN_LAMPS] if on else [], None
        if not on:
            for member in self.party: member.light = None
        self.look()

    def tale_dark(self):
        """In the middle of its sentence."""
        self.tale["at"] = "dark"
        self.dungeon.remove(next(t for t in self.dungeon.things if t["kind"] == "keeper"))
        self.lamps(False)
        self.tell_story(story.JOURNAL["dark"])
        return [{"kind": "banner", "text": "", "noise": "powerdown"}, {"kind": "look"}, {"kind": "says", "what": "dark"}, {"kind": "pause", "seconds": 1.6}] + self.scene("dark")

    def tale_gone(self):
        self.lamps(True)
        return [{"kind": "banner", "text": "", "noise": "powerup"}, {"kind": "look"}, {"kind": "pause", "seconds": 1.2}] + self.scene("gone")

    def tale_breath(self):
        self.lamps(False)
        return [{"kind": "banner", "text": "", "noise": "powerdown"}, {"kind": "look"}, {"kind": "pause", "seconds": 1.2}] + self.scene("breath")

    def tale_lamp(self):
        """With Digit's light on: everyone sees everyone."""
        if self.digit and self.digit.is_up:
            self.digit.charge = max(60, self.digit.charge)
            self.digit.light = {"kind": self.digit.lamp, "left": 0}
        self.look()
        return self.tale_sweeper(False)

    def tale_hush(self): return self.tale_sweeper(True)

    def tale_sweeper(self, surprised):
        self.tale["at"] = "fight in the dark"
        return [{"kind": "log", "text": story.HOW_TO_LISTEN}] + self.tale_fight(self.tale_foes(["sweeper"], [IN_THE_PANTRY]), surprised)

    def tale_shown(self): return [{"kind": "says", "what": "tag"}] + self.scene("tag shown")

    def tale_follow(self):
        """Out into the realm, which is open from now on."""
        self.tale["at"] = "dungeon"
        self.tell_story(story.JOURNAL["tag"].format(tag=self.tag()))
        events = self.leave() if self.dungeon else []
        self.fill_realm()
        return events + [{"kind": "scene"}]

    def tale_skip(self):
        self.tale.update(at="done", cart=None)
        self.fill_realm()
        return [{"kind": "scene"}]
