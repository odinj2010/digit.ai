"""Plays a campaign that somebody wrote, inside Desktop Quest: its places on the map, its scenes, choices, goals and endings.

What a campaign is, and that nothing in it can run code, is in quest_campaign.py. By the time it gets here,
everything has been checked. The save only holds its name and what happened (tale["flags"] and so on), never its
texts. So its author can change a campaign while somebody plays it: a scene that is gone just doesn't come.

Every method here does nothing without a campaign. Then the game's own story runs, see quest_tale.py.
"""
import operator
import re

import quest_rules as rules # Which imports this file first, so its names are only used once everything is there
import quest_srd as srd

SIGNS = {">=": operator.ge, "<=": operator.le, "==": operator.eq, "<": operator.lt, ">": operator.gt}
MARK = "\1" # Starts the key of every dungeon and place of a campaign, see own_key()


def own_key(id, look=""): return f"{MARK}{look}{MARK}{id}"


class Teller:
    """The part of Game that plays a campaign. tale["at"] is "own" all the time then."""

    campaign = None # A Campaign from quest_campaign.py. quest.py sets it, and it's never saved

    def begin_campaign(self, campaign):
        """Before the hero is made, so that the realm fits."""
        self.campaign = campaign
        self.tale = {"at": "own", "picked": {}, "cart": None, "was_offered": True, "campaign": campaign.id, "title": campaign.title, "flags": {}, "seen": [], "lore": [], "cleared": [], "told_events": [], "waiting": [], "fight": None, "ending": "", "inside": ""}

    @property
    def is_own(self): return self.tale["at"] == "own"

    def start_campaign(self):
        """The first scene. Returns the events."""
        about = self.campaign.about
        while self.hero.level < about.get("level", 1):
            for member in self.party:
                self.raise_level(member, member is not self.hero)
                member.experience = rules.needed_for(member.level)
        for member in self.party: member.health, member.energy = member.most_health, member.most_energy
        self.tale["lore"] = [name for name, about_ in self.campaign.lore.items() if not about_.get("hidden")]
        self.fill_realm()
        return [{"kind": "scene"}] + self.hand_over(about.get("give", ()), quiet=True) + self.own_scene(about["start"])

    # --- What it remembers ---

    def holds(self, conditions):
        """Whether all of these are true now. conditions: from condition() in quest_campaign.py."""
        return all(self.holds_one(*each) for each in conditions)

    def holds_one(self, is_not, what, name, sign, much):
        if what == "number": found = SIGNS[sign](self.number_of(name), much)
        elif what == "flag": found = bool(self.tale["flags"].get(name))
        elif what == "has": found = self.bag.get(name, 0) > 0 if name in self.bag else self.where_is(name) is not None
        elif what == "with": found = any(m.id == f"own {name}" for m in self.party)
        elif what == "class": found = self.hero.kind == name
        elif what == "species": found = self.hero.species == name
        else: found = name in self.tale[what]
        return found != is_not

    def number_of(self, name):
        if name in self.bag: return self.bag[name]
        return {"level": self.hero.level, "day": self.day, "members": len(self.party)}[name] if name in ("level", "day", "members") else int(self.tale["flags"].get(name, 0))

    def where_is(self, name):
        """(who wears it and in which slot, or None, and the item) of something of the campaign, or None if the party hasn't got it."""
        name = self.campaign.name_of_item(name)
        for item in self.pack:
            if item["name"] == name: return None, item
        return next((((member, slot), item) for member in self.party for slot, item in member.gear.items() if item and item["name"] == name), None)

    def can_pay(self, things):
        return all(self.bag[what] >= sum(m for w, m in things if w == what) if what in self.bag else self.where_is(which) is not None for what, which in things)

    def fill_in(self, text):
        """{hero}, {digit}, {gold}, {day}, {level} and the campaign's own counters. Nothing else can be in {}."""
        words = {"hero": self.hero.name, "digit": self.digit.name if self.digit else "Digit"}
        def word(found):
            name = found[1].strip().lower()
            return words.get(name) or (str(self.number_of(name)) if name in ("gold", "day", "level") or name in self.tale["flags"] else found[0])
        return re.sub(r"\{([^{}\n]{1,60})\}", word, text)

    # --- Scenes ---

    def own_scene(self, name):
        """Shows a scene as a card, or lets it wait behind one that is open."""
        about = self.campaign.scenes.get(name) if name else None
        if not about: return []
        if self.card or self.fight:
            self.tale["waiting"].append(name)
            return []
        if name not in self.tale["seen"]: self.tale["seen"].append(name)
        events = self.take_effect(about)
        if self.card: # Somebody joined or such, and that has a card of its own
            self.tale["waiting"].append(name)
            return events
        options = [(self.fill_in(option["say"]), ("own", name, number)) for number, option in enumerate(about.get("options", [])) if self.holds(option.get("if", ())) and self.can_pay(option.get("take", ()))]
        return events + self.show(self.fill_in(about.get("title") or self.name_of_who(about.get("who", "")) or self.campaign.title), self.fill_in(about["text"]), options or [("Go on", ("close",))], self.picture_of_who(about.get("who", "")))

    def name_of_who(self, who): return next((entries[who.lower()]["name"] for entries in (self.campaign.people, self.campaign.monsters) if who.lower() in entries), "")

    def picture_of_who(self, who):
        """What the board draws on a card, see draw_card() there."""
        name = who.lower()
        if name in self.campaign.people:
            person = self.campaign.people[name]
            if not person.get("picture"): return f"figure {person.get('class', '') or 'villager'} {person.get('species', 'human')}" if person.get("class") else "villager"
            return self.picture_of_who(person["picture"])
        if name in self.campaign.monsters: return f"foe {self.campaign.beast_id(name)}"
        if name in rules.BEASTS: return f"foe {name}"
        if name in rules.KINDS: return f"figure {name} human"
        file = self.campaign.picture(who) if who else ""
        return f"picture {file}" if file else name

    def do_own(self, scene, number):
        """A button of a scene."""
        options = self.campaign.scenes.get(scene, {}).get("options", [])
        if number >= len(options): return self.own_scene(scene) # The author changed it since
        option = options[number]
        if not self.can_pay(option.get("take", ())): return self.own_scene(scene)
        events = self.take_effect(option)
        if option.get("leave") and self.dungeon: events += self.leave()
        if "check" in option:
            works, rolled = self.check(option["check"], option.get("difficulty") or self.difficulty(12), "")
            events += rolled + self.own_scene(option["success"] if works else option["failure"])
        elif "fight" in option: events += self.own_fight(scene, option)
        elif "shop" in option: events += self.own_shop(option["shop"])
        elif "enter" in option: events += self.own_enter(option["enter"])
        elif "ending" in option: events += self.end_campaign(option["ending"])
        elif "next" in option: events += self.own_scene(option["next"])
        return events + self.own_step() + (self.meet() if not self.card and not self.fight else [])

    def take_effect(self, about):
        """What a scene or an option changes. Returns the events."""
        events, flags = [], self.tale["flags"]
        for name in about.get("set", ()): flags[name] = max(1, flags.get(name, 0))
        for name in about.get("clear", ()): flags.pop(name, None)
        for name, much in about.get("add", {}).items(): flags[name] = max(-9999, min(9999, flags.get(name, 0) + much))
        for what, which in about.get("take", ()):
            if what in self.bag:
                self.bag[what] = max(0, self.bag[what] - which)
                events.append({"kind": "log", "text": f"You give away {which} {what}."})
            elif found := self.where_is(which):
                worn, item = found
                if worn: self.change(*worn, None)
                self.pack.remove(item)
                events.append({"kind": "log", "text": f"You give away {item['name']}."})
        events += self.hand_over(about.get("give", ()))
        if about.get("experience"): events += self.learn(about["experience"])
        if about.get("heal"):
            for member in self.party: member.used = []
            events += self.restore(1, 1) + [{"kind": "log", "text": "Everyone is healed."}]
        if about.get("journal"): self.tell_story(self.fill_in(about["journal"]))
        for name in about.get("lore", ()):
            if name in self.tale["lore"]: continue
            self.tale["lore"].append(name)
            events.append({"kind": "log", "text": f"New in the journal: {self.campaign.lore[name]['title']}. Press J to read it."})
        if about.get("goodbye"):
            for member in [m for m in self.party if m.id == f"own {about['goodbye']}"]: events += self.part_with(member)
        if about.get("join"): events += self.own_join(about["join"])
        if about.get("banner"): events.append({"kind": "banner", "text": self.fill_in(about["banner"]).upper(), "noise": "powerup"})
        return events

    def hand_over(self, things, quiet=False):
        """Gold, potions and items for the party."""
        events = []
        for what, which in things:
            if what in self.bag:
                self.bag[what] += which
                if what == "gold": self.count("gold", which)
                name = {"gold": "gold", "potions": "potion", "batteries": "battery", "torches": "torch", "lantern": "lantern"}[what]
                if not quiet: events.append({"kind": "found", "what": what, "text": f"You get {which} {name if which == 1 or what in ('gold', 'lantern') else what}."})
            elif what == "random": events += self.find_item()
            else: events += self.put_in(self.campaign.make_item(which))
        return [] if quiet else events

    def own_join(self, name):
        """Somebody of the campaign comes along, if there is room. Otherwise they wait where they are."""
        person = self.campaign.people.get(name)
        if not person or not person.get("class") or any(m.id == f"own {name}" for m in self.party): return []
        if len(self.party) >= rules.MOST_MEMBERS: # A story must not stop because of that. One of the inn's people goes home
            other = next((m for m in reversed(self.party) if m.id not in ("hero", "digit") and not m.id.startswith("own ")), None) or next((m for m in reversed(self.party) if m.id not in ("hero", "digit")), None)
            events = self.part_with(other)
        else: events = []
        member = self.new_member(f"own {name}", person["name"], person["class"], [s for s, _ in rules.roll_stats(self.dice)], person.get("title", ""), level=self.hero.level, species=person.get("species", "human"))
        member.stats.update(person.get("stats", {}))
        member.health = member.most_health
        member.picture = self.figure_of(person)
        taken = {rules.spot(m) for m in self.party} | {rules.spot(f) for f in self.foes if f.is_up}
        member.x, member.y = (self.ground.free_near(rules.spot(self.hero), 1, taken) or [rules.spot(self.hero)])[0]
        self.party.append(member)
        self.count("friends")
        if self.dungeon: # Whoever stood there is with the party now
            for thing in [t for t in self.dungeon.things if t["kind"] == "person" and t["who"] == name]: self.dungeon.remove(thing)
        return events + self.write_story([{"kind": "joined", "id": member.id}])

    def figure_of(self, person):
        """What the board draws for a member. An empty text is the usual figure of the class."""
        what = self.picture_of_who(person["picture"]) if person.get("picture") else ""
        return "" if what.startswith("figure ") else what

    def part_with(self, member):
        for slot, item in member.gear.items():
            if item: self.pack.append(item) # Nothing gets lost
        member.gear = {slot: None for slot in member.gear}
        self.party.remove(member)
        return [{"kind": "log", "text": f"{member.name} waves and walks off."}, {"kind": "scene"}]

    # --- Where it goes on ---

    def own_goal(self):
        """(what to do now, the tile it is at or None)"""
        if self.fight or not self.campaign: return "", None
        goal = next((g for g in self.campaign.goals if self.holds(g.get("if", ()))), None) if not self.tale["ending"] else None
        if not goal: return self.fill_in(self.campaign.about.get("goal", "")) if not self.tale["ending"] else "", None
        key = goal.get("at")
        place = next((p for p in self.realm.places if p.get("own") == key), None) if key and not self.dungeon else None
        return self.fill_in(goal["text"]), place and (place["x"], place["y"])

    def own_step(self):
        """After everything that can change something: is there a scene that comes by itself now?"""
        if self.card or self.fight or not self.campaign: return []
        if self.tale["waiting"]: return self.own_scene(self.tale["waiting"].pop(0))
        for number, event in enumerate(self.campaign.events):
            when = event.get("when", "anywhere")
            if event["scene"] in self.tale["told_events"] or when == "night" or when == "walking" and self.dungeon or when == "dungeon" and not self.dungeon or not self.holds(event.get("if", ())): continue
            self.tale["told_events"].append(event["scene"])
            return self.own_scene(event["scene"])
        return []

    def own_night(self):
        for event in self.campaign.events:
            if event.get("when") != "night" or event["scene"] in self.tale["told_events"] or not self.holds(event.get("if", ())): continue
            self.tale["told_events"].append(event["scene"])
            return self.own_scene(event["scene"])
        return self.own_step()

    def scene_for(self, about):
        """What somebody or some place has to say now: the first scene that fits."""
        for talk in [*about.get("scenes", ()), *([{"scene": about["scene"]}] if about.get("scene") else ())]:
            scene = self.campaign.scenes.get(talk["scene"])
            if scene and self.holds(talk.get("if", ())) and not (scene.get("once") and talk["scene"] in self.tale["seen"]): return talk["scene"]
        return ""

    # --- Places ---

    def own_visit(self, place):
        """At a door. None if the campaign has nothing to say there, and it is what it always is."""
        close, name = ("Leave", ("close",)), place.get("own")
        if name in self.campaign.dungeons: return self.at_dungeon(name)
        about = self.campaign.places.get(name)
        if about:
            title, picture = about["name"], self.picture_of_who(about["picture"]) if about.get("picture") else place["kind"]
            if not self.holds(about.get("if", ())): return self.show(title, self.fill_in(about.get("locked", "The door is closed.")), [close], picture)
            scene = self.scene_for(about)
            if scene: return self.own_scene(scene)
            if about.get("shop"): return self.own_shop(about["shop"])
            if about.get("text"): return self.show(title, self.fill_in(about["text"]), [close] if place["kind"] != "inn" else self.inn_options() + [close], picture)
            if place["kind"] in ("house", "castle", "lair", "dungeon"): return self.show(title, "Nobody is here right now.", [close], picture)
            return None
        if place["kind"] == "castle":
            text = self.own_goal()[0] or self.campaign.about.get("about", "")
            return self.show(place["title"], f"{self.fill_in(text)} It's day {self.day}.".strip(), [close], "castle")
        return None

    def at_dungeon(self, name):
        about = self.campaign.dungeons[name]
        picture = self.picture_of_who(about["picture"]) if about.get("picture") else "dungeon"
        if not self.holds(about.get("if", ())): return self.show(about["name"], self.fill_in(about.get("locked", "You can't get in there now.")), [("Leave", ("close",))], picture)
        told = self.fill_in(about.get("text", "")) + ("\n\n" if about.get("text") else "") + f"Danger {self.own_danger(about)}. Your hero is level {self.hero.level}." + (" You cleared this place." if name in self.tale["cleared"] else "")
        return self.show(about["name"], told, [("Go in", ("own_enter", name)), ("Leave", ("close",))], picture)

    def own_danger(self, about=None):
        """As dangerous as the party is strong, if the author doesn't say."""
        return about and about.get("danger") or max(1, min(20, round(self.hero.level * 0.7)))

    def places_for(self, ):
        """What make_realm() needs to know: [{"id", "at", "title", "key"}]."""
        found = [{"id": name, "at": about.get("at", "house"), "title": about["name"], "key": own_key(name)} for name, about in self.campaign.places.items()]
        return found + [{"id": name, "at": about.get("at", "dungeon"), "title": about["name"], "key": own_key(name, about.get("look", ""))} for name, about in self.campaign.dungeons.items() if about.get("at") != "nowhere"]

    # --- Dungeons ---

    def do_own_enter(self, name): return self.own_enter(name)

    def own_enter(self, name):
        about = self.campaign.dungeons.get(name)
        if not about: return []
        events, key, inside = [], own_key(name, about.get("look", "")), self.dungeon is not None
        if self.dungeon: # Up or down the stairs. This one stays as it is
            away = self.away
            self.leave_behind()
            self.away = away
        dungeon, away = self.go_back_into(key), self.away
        if not dungeon: dungeon = self.draw_dungeon(name, about, key) if about.get("map") else self.dig_dungeon(name, about, key)
        self.tale["inside"] = name
        events += self.enter(dungeon)
        if inside: self.away = away # The way out still leads to the realm
        return events

    def dig_dungeon(self, name, about, key):
        """One that the game builds, with the campaign's monsters in it."""
        beasts, boss = [self.campaign.beast_id(m) for m in about.get("monsters", ())], self.campaign.beast_id(about["boss"]) if about.get("boss") else ""
        dungeon = rules.make_dungeon([], 24, 14, rules.number_from(self.seed, key, self.day), len(self.party), key=key, title=about["name"], danger=self.own_danger(about), own=(beasts, boss))
        if about.get("below"):
            taken = {(t["x"], t["y"]) for t in dungeon.things} | {rules.spot(f) for f in dungeon.foes}
            far_away = [t for t in dungeon.ways(dungeon.start) if t not in taken and rules.far(t, dungeon.start) > 6] or [t for t in dungeon.ways(dungeon.start) if t not in taken]
            dungeon.add("stairs", max(far_away, key=lambda t: (len(dungeon.ways(dungeon.start)[t]), t)), own=about["below"], name="", path="")
        if about.get("bright"): dungeon.lights = [[dungeon.cols // 4 * i, dungeon.rows // 2, 12] for i in (1, 2, 3)] + self.everywhere(dungeon)
        return dungeon

    @staticmethod
    def everywhere(dungeon): return [[x, y, 3] for x in range(1, dungeon.cols, 3) for y in range(1, dungeon.rows, 3) if dungeon.is_floor(x, y)]

    def draw_dungeon(self, name, about, key):
        """One from a map in a file. The letters are in quest_campaign.py."""
        rows, own, danger, LETTERS = about["map"], about.get("letters", {}), self.own_danger(about), self.campaign.LETTERS
        dungeon = rules.Dungeon(len(rows[0]), len(rows), key, about["name"], danger)
        dungeon.grid, number = ["".join("#" if c == "#" or c not in LETTERS and c not in own else "." for c in row) for row in rows], 0
        for y, row in enumerate(rows):
            for x, letter in enumerate(row):
                kind, which = own.get(letter) or (LETTERS.get(letter, "wall"), "")
                tile = x, y
                if kind in ("monster", "boss"):
                    which = which or (about["boss"] if kind == "boss" else self.dice.random.choice(about["monsters"]))
                    foe = rules.make_foe("", self.campaign.beast_id(which), danger, number, kind == "boss")
                    foe.calm = bool(self.campaign.monsters.get(which, {}).get("calm"))
                    foe.x, foe.y, number = x, y, number + 1
                    dungeon.foes.append(foe)
                elif kind == "start":
                    dungeon.start = tile
                    dungeon.add("exit", tile)
                    dungeon.lights.append([x, y, 2])
                elif kind == "chest": dungeon.add("chest", tile, name="", trap=False, mimic=False, tries=0)
                elif kind in ("potion", "battery", "torch", "gold", "camp"): dungeon.add(kind, tile)
                elif kind == "trap": dungeon.add("trap", tile, hidden=True, harm=self.dice.random.choice(["piercing", "fire", "poison"]))
                elif kind == "light": dungeon.lights.append([x, y, 4])
                elif kind == "secret door":
                    dungeon.grid[y] = dungeon.grid[y][:x] + "#" + dungeon.grid[y][x + 1:]
                    dungeon.add("secret", tile, hidden=True)
                elif kind == "person": dungeon.add("person", tile, solid=True, who=which)
                elif kind == "thing": dungeon.add(which, tile, solid=True)
                elif kind == "picture": dungeon.add("picture", tile, solid=True, file=which)
                elif kind == "item": dungeon.add("item", tile, item=which)
                elif kind == "scene": dungeon.add("spot", tile, scene=which)
                elif kind == "stairs": dungeon.add("stairs", tile, own=which, name="", path="")
        dungeon.lights += [[t["x"], t["y"], 3] for t in dungeon.things if t["kind"] == "camp"]
        if about.get("bright"): dungeon.lights += self.everywhere(dungeon)
        return dungeon

    def own_entered(self):
        """After walking in: the scene for it, the first time."""
        about = self.campaign.dungeons.get(self.tale["inside"], {})
        name = about.get("enter")
        return (self.own_scene(name) if name and name not in self.tale["seen"] else []) + self.own_step()

    def own_clear(self):
        """A dungeon is cleared once its boss is beaten, or everybody if there was no boss."""
        name, dungeon = self.tale["inside"], self.dungeon
        about = self.campaign.dungeons.get(name)
        if not about or not dungeon or self.fight or name in self.tale["cleared"]: return []
        if any(f.is_up and (f.is_boss or not f.calm) for f in dungeon.foes) and not dungeon.is_cleared: return []
        dungeon.is_cleared = True
        self.tale["cleared"].append(name)
        return self.hand_over(about.get("reward", ())) + self.own_scene(about.get("cleared"))

    def own_thing(self, thing):
        """The hero walked onto something of the campaign, or against it. None if it isn't one."""
        kind = thing["kind"]
        if kind == "person":
            person = self.campaign.people.get(thing["who"])
            scene = self.scene_for(person) if person else ""
            return self.own_scene(scene) if scene else self.show(person["name"], person.get("about", "Nothing to say right now."), [("Leave", ("close",))], self.picture_of_who(thing["who"])) if person else []
        if kind == "spot":
            self.dungeon.remove(thing)
            return self.own_scene(thing["scene"])
        if kind == "item":
            self.dungeon.remove(thing)
            return self.put_in(self.campaign.make_item(thing["item"])) if thing["item"] in self.campaign.items or thing["item"] in srd.ITEMS else []
        if kind == "stairs" and thing.get("own"):
            below = self.campaign.dungeons.get(thing["own"])
            if not below: return []
            if not self.holds(below.get("if", ())): return self.show(below["name"], self.fill_in(below.get("locked", "The way is blocked.")), [("Leave", ("close",))])
            return self.show(below["name"], f"{self.fill_in(below.get('text', 'The stairs go on from here.'))}\n\nDanger {self.own_danger(below)}.", [("Go on", ("own_enter", thing["own"])), ("Not yet", ("close",))])
        return None

    # --- Monsters and animals ---

    def own_walkers(self, start):
        """The ones that walk around in the realm, besides the game's own. Returns new foes without a place."""
        foes, danger = [], self.own_danger()
        for name, about in self.campaign.monsters.items():
            if not about.get("wanders"): continue
            for _ in range(1 if about.get("calm") else 2):
                foe = rules.make_foe("", self.campaign.beast_id(name), danger, f"{start}-{len(foes)}")
                foe.calm = bool(about.get("calm"))
                foes.append(foe)
        return foes

    def pet(self, foe):
        """The hero walks up to something calm."""
        about = self.campaign.monsters.get(foe.beast.partition("/")[2], {}) if self.campaign else {}
        scene, here = about.get("scene"), rules.spot(self.hero)
        # Then it steps aside, or it could stand in the only way forever
        taken = {rules.spot(m) for m in self.party} | {rules.spot(f) for f in self.foes if f.is_up}
        tiles = [t for t in self.ground.ways(rules.spot(foe), 6) if t not in taken]
        events = []
        if tiles:
            path = self.ground.ways(rules.spot(foe))[goal := max(tiles, key=lambda t: (rules.far(t, here), t))]
            foe.x, foe.y = goal
            events = [{"kind": "move", "id": foe.id, "path": path}]
        return events + (self.own_scene(scene) if scene else [{"kind": "log", "text": f"{foe.rules.title} looks at you, and goes on with its day."}])

    def own_fight(self, scene, option):
        """A fight that belongs to a scene."""
        taken = {rules.spot(m) for m in self.party} | {rules.spot(f) for f in self.foes if f.is_up}
        here, danger = rules.spot(self.hero), self.own_danger(self.campaign.dungeons.get(self.tale["inside"]) if self.dungeon else None)
        tiles = [t for t in self.ground.free_near(here, 40, taken) if rules.far(t, here) >= 2 and self.ground.sees(here, t)] or self.ground.free_near(here, 9, taken)
        foes = []
        for number, (beast, tile) in enumerate(zip(option["fight"], tiles)):
            foe = rules.make_foe("", self.campaign.beast_id(beast), danger, f"own{self.totals.get('fights', 0)}-{number}")
            foe.x, foe.y = tile
            foes.append(foe)
        after = {result: option.get(result) or option.get("won", "") for result in ("won", "lost", "fled")} # Nobody gets stuck because of a fight that was lost
        if not foes: return self.own_scene(after["won"])
        self.tale["fight"] = {**after, "ids": [f.id for f in foes]}
        moved = self.close_up()
        self.foes.extend(foes)
        self.fight = rules.Fight(self.ground, self.party, foes, self.dice, self.totals, self.shows_names, self.foes)
        self.count("fights")
        return moved + [{"kind": "look"}] + self.fight.begin(surprised=bool(option.get("surprise")))

    def own_fought(self, result):
        """After any fight in a campaign."""
        fight, self.tale["fight"] = self.tale["fight"], None
        if fight and result != "won": # They don't wait there for the party
            self.walkers = [f for f in self.walkers if f.id not in fight["ids"]]
            for saved in self.unfinished.values(): saved["foes"] = [f for f in saved["foes"] if f["id"] not in fight["ids"]]
        return (self.own_scene(fight[result]) if fight else []) + self.own_clear() + self.own_step()

    # --- Shops ---

    def shelf_of(self, number):
        """What a sold item is remembered by. Two shops can sell something on the same place of their list."""
        return f"{self.tale['shop']}/{number}" if self.is_own and self.tale.get("shop") else number

    def own_shop(self, name):
        self.tale["shop"] = name
        return self.show_shop()

    def own_stock(self):
        """What the open shop of the campaign sells besides potions and such, or None in the usual one."""
        shop = self.campaign.shops.get(self.tale.get("shop", "")) if self.campaign else None
        return [self.campaign.make_item(which) for what, which in shop.get("sells", ()) if what == "item"] if shop else None

    # --- The end ---

    def end_campaign(self, name):
        about = self.campaign.endings[name]
        self.tale["ending"] = name
        self.count("campaigns")
        self.tell_story(f"The End: {about['title']}.")
        return [{"kind": "banner", "text": "THE END", "noise": "win"}, {"kind": "says", "what": "campaign over"}] + self.show(self.fill_in(about["title"]), self.fill_in(about["text"]), [("Close the book, and keep walking around", ("close",))], self.picture_of_who(about.get("who", "")))

    def told_lore(self):
        """[(title, text), ...] for the journal."""
        return [(self.campaign.lore[name]["title"], self.fill_in(self.campaign.lore[name]["text"])) for name in self.tale["lore"] if name in self.campaign.lore] if self.campaign else []
