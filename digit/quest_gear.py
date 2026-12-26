"""What the party of Desktop Quest carries and wears: the bag, the slots of each hero, and what an item would change. No Qt."""
import copy

import quest_rules as rules # Which imports this file first, so its names are only used once everything is there
import quest_srd as srd

SLOTS = {"weapon": "Weapon", "armor": "Armor", "off": "Off hand", "head": "Head", "trinket": "Trinket", "trinket2": "Trinket"}
ROBOT_SLOTS = {"weapon": "Cannon module", "armor": "Plating", "off": "Deflector", "head": "Sensors", "trinket": "Port 1", "trinket2": "Port 2"}
OFF_HAND = {"knight": ("Shield", "armor"), "cleric": ("Shield", "armor"), "rogue": ("Parrying Dagger", "armor"), "robot": ("Deflector", "armor"), "wizard": ("Orb", "damage"), "ranger": ("Quiver", "damage")} # What it is called, and what it gives


def used_up():
    """What can be used up: {what: (name, text)}."""
    lights = rules.land.LIGHTS
    return {"potions": ("Healing Potion", f"Heals {rules.POTION}, and 2 more for each level. Also gets someone up who is down, if you stand next to them."),
            "batteries": ("Battery", f"Gives {rules.BATTERY} energy back. For Digit, also {rules.land.BATTERY_CHARGE} more steps of light."),
            "torches": ("Torch", f"Lights {lights['torch'][1]} tiles for {lights['torch'][2]} steps."), "lantern": ("Lantern", f"Lights {lights['lantern'][1]} tiles, and never burns down.")}


def no_gear(): return {slot: None for slot in SLOTS}


def tidy(gear):
    """The slots of a hero from an older save. Nothing gets lost."""
    gear = {**no_gear(), **gear}
    worn = gear["trinket"]
    if worn and srd.ITEMS.get(worn["name"], {}).get("slot") == "head" and worn.get("magic") and not gear["head"]: gear["head"], gear["trinket"] = {**worn, "slot": "head"}, None
    return gear


def why_not(member, item):
    """Why someone can't wear this, or an empty text."""
    if item["slot"] == "story": return "Nobody can wear this. It belongs to the story"
    if not item["for"] or member.kind in item["for"]: return ""
    return f"Only for a {' or a '.join(rules.KINDS[kind].title.lower() for kind in item['for'])}"


def slot_for(member, item, wish=""):
    """Where it goes: the slot the user picked if it fits, or a free one."""
    if item["slot"] != "trinket": return item["slot"]
    if wish in ("trinket", "trinket2"): return wish
    return "trinket2" if member.gear["trinket"] and not member.gear["trinket2"] else "trinket"


def numbers(member):
    """Everything that gear can change, as {name: value}."""
    found = {"Armor": member.armor, "To hit": sum(v for _, v in member.hit_parts()), "Damage": member.damage_bonus(), "Health": member.most_health, "Energy": member.most_energy, "Tiles a turn": member.speed,
             "Sees in the dark": max(1, member.eyes), "Saves": sum(member.perks("ward"))}
    return {**found, **{rules.STATS[stat]: member.score(stat) for stat in rules.STATS}}


def changes(member, item, slot):
    """[(name, before, after), ...] of what would be different. item: None takes off what is there."""
    other = copy.copy(member)
    other.gear = {**member.gear, slot: item}
    before, after = numbers(member), numbers(other)
    return [(name, before[name], after[name]) for name in before if before[name] != after[name]]


def special_of(item):
    """What it does besides its numbers."""
    return srd.ITEMS.get(item["name"], {}).get("text", "") if item and item.get("magic") else ""


def is_better(member, item):
    """Whether it beats what someone wears in that place. By price, which goes by how good something is."""
    if why_not(member, item): return False
    worn = member.gear[slot_for(member, item)]
    return worn is None or item["price"] > worn["price"] * 1.05


class Pack:
    """The part of Game that owns things. pack: the items nobody wears."""

    def new_pack(self): self.pack = []

    def member(self, id): return next(m for m in self.party if m.id == id)

    def put_in(self, item):
        """Something found. Returns the events."""
        item["new"] = True
        self.pack.append(item)
        better = [m for m in self.party if is_better(m, item)]
        return [{"kind": "found", "what": "item", "text": f"You found {rules.describe_item(item)}! It's in your bag."}] + ([{"kind": "says", "what": "better"}] if better and any(m.gear[item["slot"]] for m in better) else [])

    def wear(self, member, item, slot=""):
        """Puts an item from the bag on someone. Returns (events, what is wrong)."""
        problem = why_not(member, item)
        slot = slot_for(member, item, slot)
        if self.fight and not problem:
            if slot != "weapon": problem = "In a fight there's only time to change a weapon."
            elif self.fight.now is not member: problem = f"It isn't {member.name}'s turn."
            elif self.fight.has_acted: problem = "You already acted this turn."
        if problem: return [], problem
        if self.fight: self.fight.has_acted = True
        self.pack.remove(item)
        self.change(member, slot, item)
        return [{"kind": "log", "text": f"{member.name} now has {rules.describe_item(item)}."}, {"kind": "look"}], ""

    def change(self, member, slot, item):
        """The one place where gear changes. What was there goes into the bag."""
        part, old = member.health / member.most_health, member.gear[slot]
        member.gear[slot] = item
        if item: item.pop("new", None)
        if old: self.pack.append(old)
        if member.is_up: member.health = max(1, min(member.most_health, round(member.most_health * part))) # Gear can change Constitution
        member.energy = min(member.energy, member.most_energy)
        if self.ground: self.look()

    def take_off(self, member, slot):
        if self.fight: return [], "Not in a fight."
        if not member.gear[slot]: return [], "There's nothing there."
        name = member.gear[slot]["name"]
        self.change(member, slot, None)
        return [{"kind": "log", "text": f"{member.name} puts {name} into the bag."}, {"kind": "look"}], ""

    @property
    def is_at_shop(self): return bool(self.card and self.card["what"] == "shop")

    def sell(self, item):
        if not self.is_at_shop or item not in self.pack or item["slot"] == "story": return []
        self.pack.remove(item)
        gold = item["price"] // 2
        self.bag["gold"] += gold
        self.count("gold", gold)
        return [{"kind": "log", "text": f"Sold {item['name']} for {gold} gold."}, *self.show_shop()]

    def throw_away(self, item):
        if item["slot"] == "story": return [{"kind": "log", "text": "You might still need that."}]
        self.pack.remove(item)
        return [{"kind": "log", "text": f"You leave {item['name']} behind."}]

    def dress(self, members=None):
        """The best of the bag for everyone who wants it. Returns the events."""
        events = []
        for member in members or self.party:
            for item in sorted(self.pack, key=lambda i: -i["price"]):
                if item in self.pack and is_better(member, item): events += self.wear(member, item)[0]
        return events
