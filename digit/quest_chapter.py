"""The rest of chapter 1 of Desktop Quest, after the opening in quest_tale.py: three dungeons with a choice each, a village that
knows more than it says, and the Recycle Bin. The texts are SCENES in quest_story.py.

tale["part"] counts the dungeons that were cleared since the opening, and tale["told"] has the names of the scenes that come only once.
Every scene can be missed without getting stuck: who walks past Temp (1) or never sleeps only hears less.
"""
import quest_land as land
import quest_rules as rules # Which imports this file first, so its names are only used once everything is there
import quest_story as story

LAST = land.LAST
ROOM = ["################", # Behind the small door
        "#..............#",
        "#..............#",
        "#..............#",
        "#..............#",
        "################"]
START, CHAIR, SHELVES = (1, 3), (4, 4), ((3, 1), (6, 1), (9, 1), (12, 1), (14, 3)) # The last one is the empty place
SHELF_SCENES = ("first shelf", "second shelf", "third shelf", "fourth shelf", "fifth")
VILLAGE = ("house", "trainer", "gambler", "shop", "stage")
ENDINGS = ("destroyed", "freed", "kept")
KEY_RING = {"slot": "trinket", "for": [], "bonus": 4, "stat": "WIS", "name": "The Collector's Ring of Keys", "price": 400}


class Chapter:
    """The part of Game that tells how the chapter goes on. tale["at"] is "dungeon", then "chapter", "last room" and "done"."""

    @property
    def is_told(self): return self.tale["at"] in ("dungeon", "chapter", "last room")

    @property
    def part(self): return self.tale.get("part", 0)

    @property
    def is_solemn(self): return bool(self.is_told and self.dungeon and self.dungeon.key in (rules.LAIR, LAST)) # No jokes down there

    @property
    def ending(self): return self.picked.get("ending", "")

    def older_numbers(self):
        """The ones before Digit, by the name of their place in the texts."""
        tag = int(self.tag())
        return {"one": f"{(tag - 3) % 100:02d}", "two": f"{(tag - 2) % 100:02d}", "three": f"{(tag - 1) % 100:02d}"}

    def once(self, name):
        """Whether this scene still has to be told. From now on it counts as told."""
        told = self.tale.setdefault("told", [])
        if name in told: return False
        told.append(name)
        return True

    def has_told(self, name): return name in self.tale.get("told", [])

    def note(self, name): self.tell_story(story.JOURNAL[name].format(**self.words()))

    # --- Where it goes on ---

    def chapter_goal(self):
        """(what to do now, the tile it is at or None), after the opening."""
        def closest(kinds): return min((p for p in self.realm.places if p["kind"] in kinds), key=lambda p: rules.far((p["x"], p["y"]), rules.spot(self.hero)), default=None)
        if self.dungeon:
            if self.dungeon.key != LAST: return "", None
            left = [tile for name, tile in zip(SHELF_SCENES, SHELVES) if not self.has_told(name)]
            return (story.GOALS["fifth" if len(left) == 1 else "shelves"], left[0]) if left else ("", None)
        name, place = "", None
        if self.tale["at"] == "dungeon": name, place = "dungeon", self.next_dungeon()
        elif self.waiting_scene(): name, place = "village", closest(VILLAGE)
        elif self.part >= 2 and not self.has_told("dream"): name, place = "sleep", closest(("inn",))
        if not place: name, place = ("lair", closest(("lair",))) if self.part >= 3 and len(self.keys) >= rules.KEYS_NEEDED else ("next", self.next_dungeon())
        return story.GOALS[name].format(**self.words()), place and (place["x"], place["y"])

    def waiting_scene(self):
        """What the village would tell now."""
        if self.tale["at"] != "chapter": return ""
        return next((name for name, part in (("wrong number", 1), ("door", 2)) if self.part >= part and not self.has_told(name)), "")

    # --- In the realm ---

    def chapter_visit(self, place):
        """At a door in the village. None if nobody has anything to say."""
        name = self.waiting_scene() if place["kind"] in VILLAGE else ""
        if not name or not self.once(name): return None
        self.note("village" if name == "wrong number" else name)
        return self.scene(name)

    def tale_go_in(self): return self.visit(self.place) if self.place and not self.dungeon else []

    def dream(self):
        """In the night at the inn, once the party has seen a little."""
        if self.is_own: return self.own_night()
        if self.tale["at"] != "chapter" or not self.once("dream"): return []
        self.note("dream")
        return self.scene("dream")

    # --- In a dungeon ---

    def chapter_enter(self):
        """After walking into a dungeon."""
        if self.is_own: return self.own_entered()
        if not self.is_told: return []
        dungeon = self.dungeon
        if dungeon.key == rules.LAIR:
            if not self.once("lair door"): return []
            events = [] if self.fight or not self.once("bin") else self.scene("bin")
            if self.picked.get("temp") == "helped":
                for member in self.party: member.health, member.energy, member.charge = member.most_health, member.most_energy, land.LAMP_CHARGE
                events = [{"kind": "log", "text": story.MENDED}] + events
            if self.picked.get("beg") == "spared" and (boss := next((f for f in dungeon.foes if f.is_boss), None)):
                noticed = self.fight.foes if self.fight else []
                gone = sorted((f for f in dungeon.foes if not f.is_boss and f not in noticed), key=lambda f: rules.far(rules.spot(f), rules.spot(boss)))[:2]
                dungeon.foes = [f for f in dungeon.foes if f not in gone]
                if gone: events = [{"kind": "log", "text": story.DUST}] + events
            return [{"kind": "look"}] + events
        if self.tale["at"] == "dungeon" and dungeon.depth == 1 and not self.has_told("temp") and not any(t["kind"] == "temp" for t in dungeon.things):
            taken = {rules.spot(m) for m in self.party} | {rules.spot(f) for f in dungeon.foes} | {(t["x"], t["y"]) for t in dungeon.things}
            tiles = [t for t in dungeon.free_near(dungeon.start, 40, taken) if 2 <= rules.far(t, dungeon.start) <= 3 and dungeon.sees(dungeon.start, t)]
            ways = len(dungeon.ways(dungeon.start))
            for tile in reversed(tiles):
                dungeon.add("temp", tile, solid=True)
                if len(dungeon.ways(dungeon.start)) == ways - 1: break
                dungeon.remove(dungeon.things[-1]) # It would close off a part
        return []

    def chapter_step(self):
        """After each step in a dungeon."""
        here = rules.spot(self.hero)
        if self.dungeon.key == LAST:
            left = [(name, tile) for name, tile in zip(SHELF_SCENES, SHELVES) if not self.has_told(name)]
            for name, tile in left:
                if rules.far(here, tile) > 1 or name == "fifth" and len(left) > 1: continue
                self.once(name)
                return self.scene("fourth shelf lamp" if name == "fourth shelf" and self.picked.get("lamp") == "back" else name)
            return []
        if self.dungeon.key == rules.LAIR: return self.scene("bin") if self.once("bin") else []
        temp = next((t for t in self.dungeon.things if t["kind"] == "temp"), None)
        if temp and rules.far(here, (temp["x"], temp["y"])) <= 3 and self.ground.sees(here, (temp["x"], temp["y"])) and self.once("temp"): return self.scene("temp")
        return []

    def tale_look_closely(self):
        works, events = self.check("Perception", self.difficulty(11), "Look at Temp (1)")
        return events + self.scene("temp caught" if works else "temp believed")

    def boss_words(self):
        """The Garbage Collector says something before the last fight."""
        if not self.is_told or not self.dungeon or self.dungeon.key != rules.LAIR or not any(f.is_boss for f in self.fight.foes) or not self.once("collector"): return []
        return self.scene("collector")

    def chapter_cleared(self, dungeon, boss):
        """After the boss of a dungeon. Each of the first three has its own choice."""
        if not self.is_told: return []
        if dungeon.key == rules.LAIR:
            self.tale["at"] = "last room"
            return self.scene("beaten")
        self.tale.update(at="chapter", part=self.part + 1)
        if self.part == 1:
            self.note("stamp")
            return self.scene("stamp")
        if self.part == 2:
            self.tale["boss"] = boss.beast
            return self.scene("beg")
        return self.scene("lamp") if self.part == 3 else []

    def tale_stamp(self): return self.scene("temp true" if self.has_told("temp") else "temp late") if not self.picked.get("temp") else [{"kind": "look"}]

    def tale_temp_helped(self):
        self.bag["potions"] = max(0, self.bag["potions"] - 1)
        return self.temp_goes("temp helped")

    def tale_temp_left(self): return self.temp_goes("temp left")

    def temp_goes(self, name):
        for thing in list(self.dungeon.things) if self.dungeon and name == "temp helped" else []:
            if thing["kind"] == "temp": self.dungeon.remove(thing)
        self.note(name)
        return [{"kind": "look"}] + self.scene(name)

    def tale_spared(self):
        self.note("spared")
        return self.scene("spared")

    def tale_finished(self):
        """Mercy costs something: this chest is the best one of the chapter."""
        self.note("finished")
        gold = 40 + 20 * (self.dungeon.danger if self.dungeon else self.hero.level)
        self.bag["gold"] += gold
        self.count("gold", gold)
        return [{"kind": "log", "text": f"There are {gold} gold in the chest."}] + self.find_item(better=1) + self.scene("finished")

    def tale_lamp_kept(self):
        self.note("lamp kept")
        if self.digit: self.digit.charge = land.LAMP_CHARGE
        return [{"kind": "look"}] + self.scene("lamp kept")

    def tale_lamp_back(self):
        self.note("lamp back")
        return self.scene("lamp back")

    @property
    def never_dark(self): return self.picked.get("lamp") == "kept" # The lamp of the one before

    # --- The last room ---

    def tale_last_room(self):
        self.note("shelves")
        numbers = [*self.older_numbers().values(), self.tag()]
        room = rules.Dungeon(len(ROOM[0]), len(ROOM), LAST, story.TITLES["lair"], 1)
        room.grid, room.start, room.is_cleared = list(ROOM), START, True
        room.lights = [[x, y, 3] for x, y in SHELVES[:4]] + [[*CHAIR, 2]]
        for number, tile in zip(numbers, SHELVES): room.add(f"shelf {number}", tile, solid=True)
        room.add(f"empty shelf {self.number}", SHELVES[4], solid=True)
        room.add("collector", CHAIR, solid=True)
        for member in self.party:
            member.light = None
            if not member.is_up: member.health = 1
        self.dungeon = room
        self.gather(*START)
        self.look()
        return [{"kind": "scene"}, {"kind": "banner", "text": "", "noise": "powerup"}, {"kind": "look"}]

    def reason(self):
        """(whether Digit has more reasons to trust the user than not to, and the one it says)."""
        good, bad = ([words for (topic, answer), words in story.REASONS[side].items() if self.picked.get(topic) == answer] for side in ("good", "bad"))
        trusts = len(good) > len(bad)
        return trusts, (good if trusts else bad or good or [""])[0]

    def answer(self, yes, no):
        trusts, self.tale["reason"] = self.reason()
        self.picked["trust"] = "yes" if trusts else "no"
        return self.scene(yes if trusts else no)

    def tale_never(self): return self.answer("believes", "doubts")

    def tale_unsure(self): return self.answer("unsure good", "unsure bad")

    def tale_destroyed(self):
        self.note("destroyed")
        return [{"kind": "banner", "text": "", "noise": "powerdown"}] + self.scene("destroyed")

    def tale_freed(self):
        self.note("freed")
        return [{"kind": "banner", "text": "", "noise": "powerup"}] + self.scene("freed")

    def tale_kept(self):
        self.note("kept")
        self.put_in(dict(KEY_RING))
        return self.scene("kept")

    def tale_over(self):
        """Back into the realm, which is a new one now."""
        self.tale["at"] = "done"
        events = self.leave() if self.dungeon else []
        return events + self.end_chapter(story.ENDINGS.get(self.ending, ""))

    def unfinished_scene(self):
        """The scene that has to be on the board now, after a save from the wrong moment. The last room has no other way out."""
        if self.tale["at"] != "last room" or self.card or self.fight: return []
        if not self.dungeon or self.dungeon.key != LAST: return self.scene("beaten")
        if not self.has_told("fifth"): return []
        return self.scene(self.ending or ("choice" if self.picked.get("answer") else "fifth"))
