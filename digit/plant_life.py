"""How Digit's plant lives, and how Digit learns to take care of it. No Qt, so it can be tested alone.

- Life is the plant: water, light, food, the size of its pot, health and growth. signs() is what anybody
  can see of that.
- Gardener is what Digit knows about plants. It starts with nothing: it sees the same signs as the user,
  tries something, looks at the plant again later, and remembers how that went. What the user does counts
  as an example. It never gets to see the numbers in Life, so what it says it learned, it really learned.
"""
import math
import random
import time

HOUR, DAY = 3600, 86400


class Life:
    """Water, light, food and health go from 0 to 1. A bit more than 1 is too much of it.

    All hours are hours in which Digit could have cared for the plant. Otherwise it rests: it dries
    slowly, never dries out, and its health stays the same. So it can't die while Digit is closed."""
    DRIES = 0.055, 0.08 # Water per hour, as a seedling and fully grown
    FADES = 0.045        # Light per hour. A desktop has none, so all of it comes from Digit's lamp
    EATS = 0.012         # Food per hour
    WITHERS, DROWNS = 0.045, 0.035 # Health per hour without water, and in too much of it
    PALES, BURNS = 0.012, 0.015 # Health per hour in the dark, and with far too much food
    RECOVERS = 0.045
    LAMP_HEALS = 2.5     # With enough light, it gets healthy again this many times faster
    RESTS = 0.12         # How fast it dries while it rests, compared to normal
    RESTING_WATER = 0.3  # It never gets drier than this meanwhile
    GROWS_ASLEEP = 3 * 24 # It grows for this many hours of one rest, and then waits
    HOLDS_ON, WARNS_FOR = 0.12, 8 # It never gets worse than this before the user could see for so many hours that it is ill
    ILL = 0.5
    # Where one sign becomes the next one
    DROOPY, DRY, WET, SWAMPY = 0.3, 0.6, 0.95, 1.15
    PALE, HOT = 0.35, 1.15
    HUNGRY, CRUSTY = 0.3, 1.25
    ROOTS = 5.0, 14.0    # Grown this much, it needs the next bigger pot
    # How much one of each gives
    SPLASH, SHINE, PINCH = 0.3, 0.4, 0.45

    def __init__(self, name, born=None):
        self.name = name
        self.born = born or time.time()
        self.water, self.light, self.food, self.health = 0.75, 0.8, 0.9, 1.0
        self.pot = 1 # Up to 3
        self.grown = 0.0 # Healthy days, which decide how big it is
        self.died = 0.0
        self.cause = "" # "thirst", "water", "dark" or "food"
        self.watered = self.born # When Digit or the user last did that
        self.helped = 0 # How often the user did something for it
        self.rested = 0.0 # Hours
        self.revived = 0 # How often it came back
        self.seen_ill = 0.0 # Hours in which the user was there and could see that it is ill

    @property
    def is_alive(self):
        return not self.died

    @property
    def is_tight(self):
        """Whether its roots need a bigger pot."""
        return self.pot < 3 and self.grown >= self.ROOTS[self.pot - 1]

    def pass_time(self, hours, cared_for=True, watched=True):
        """cared_for: whether Digit could take care of it meanwhile. watched: whether the user was there."""
        if self.died: return
        while hours > 0:
            step = min(hours, 0.25)
            hours -= step
            hurt = {}
            if cared_for:
                self.rested = 0.0
                dries = self.DRIES[0] + (self.DRIES[1] - self.DRIES[0]) * min(1, self.grown / 9)
                self.water = max(0.0, self.water - dries * step * (1.3 if self.is_tight else 1) * (1.6 if self.light > self.HOT else 1))
                self.light = max(0.0, self.light - self.FADES * step)
                self.food = max(0.0, self.food - self.EATS * step * (3 if self.food > 1 else 1))
                if self.water < 0.03: hurt["thirst"] = self.WITHERS
                elif self.water > self.SWAMPY: hurt["water"] = self.DROWNS
                if self.light < 0.05: hurt["dark"] = self.PALES
                if self.food > self.CRUSTY: hurt["food"] = self.BURNS
                if self.health < self.ILL: self.seen_ill += step * watched
                elif self.health > self.ILL + 0.1: self.seen_ill = 0.0
                if hurt: self.health = max(self.health - sum(hurt.values()) * step, 0 if self.seen_ill >= self.WARNS_FOR else min(self.health, self.HOLDS_ON))
                elif self.health < 1 and self.water > 0.1:
                    heals = self.RECOVERS * (self.LAMP_HEALS if self.light > 0.6 else 1)
                    self.health = min(1.0, self.health + heals * step)
            else:
                self.rested += step
                self.water = max(min(self.water, self.RESTING_WATER), self.water - self.DRIES[0] * self.RESTS * step)
                if self.rested > self.GROWS_ASLEEP: return
            if self.health > 0.6 and self.water > 0.1 and not self.is_tight: # Tight roots stop it
                self.grown += step / 24 * (0.6 + 0.6 * min(1, self.light)) * (0.5 if self.food < self.HUNGRY else 1)
            if self.health <= 0:
                self.health, self.died = 0.0, time.time()
                self.cause = max(hurt, key=hurt.get)
                return

    def give(self, topic, amount, by_user=False):
        """amount: splashes of water, turns of the lamp, or pinches of food. For the pot, 1 is the next bigger one."""
        if not amount or not self.is_alive: return
        if topic == "water":
            self.water = min(1.6, self.water + self.SPLASH * amount)
            self.watered = time.time()
        elif topic == "light": self.light = min(1.6, self.light + self.SHINE * amount)
        elif topic == "food": self.food = min(1.8, self.food + self.PINCH * amount)
        elif topic == "pot" and self.pot < 3:
            self.pot += 1
            self.food = max(self.food, 0.8) # Fresh earth
        self.helped += by_user

    def revive(self):
        """It comes back small and weak, and needs care again."""
        self.died, self.cause, self.rested = 0.0, "", 0.0
        self.health, self.water, self.light, self.food = 0.35, 0.5, 0.45, 0.6
        self.grown, self.pot = min(self.grown, 1.6), 1
        self.seen_ill = 0.0
        self.revived += 1

    def trouble(self):
        """What makes it worse right now, as in cause, or ""."""
        if not self.is_alive: return ""
        return "thirst" if self.water < 0.03 else "water" if self.water > self.SWAMPY else "food" if self.food > self.CRUSTY else "dark" if self.light < 0.05 else ""

    def days(self):
        return ((self.died or time.time()) - self.born) / DAY

    # --- What anybody can see. Also in assets/web-src/plant.js ---

    def signs(self):
        """What the plant looks like right now, one sign for each topic."""
        water, light, food = self.water, self.light, self.food
        return {"water": "droopy" if water < self.DROOPY else "dry" if water < self.DRY else "damp" if water < self.WET else "wet" if water <= self.SWAMPY else "swampy",
                "light": "pale" if light < self.PALE else "green" if light <= self.HOT else "hot",
                "food": "hungry" if food < self.HUNGRY else "fed" if food <= self.CRUSTY else "crusty",
                "pot": "tight" if self.is_tight else "roomy"}

    def leaves(self):
        return 2 + 2 * min(4, int(self.grown / 1.5))

    def bloom(self):
        """0 without a flower, up to 0.4 for a bud, 1 in full flower. It flowers again and again."""
        if self.grown < 9: return 0.0
        at = (self.grown - 9) % 9
        return min(0.4, 0.2 + at * 0.1) if at < 2 else min(1.0, 0.4 + (at - 2) * 1.2) if at < 7 else max(0.0, 1 - (at - 7) / 2)

    def look(self):
        signs, alive = self.signs(), self.is_alive
        soggy = max(0, min(1, (self.water - self.SWAMPY) / 0.35)) if alive else 0
        thirst = max(0, 0.45 + 0.55 * (self.DROOPY - self.water) / self.DROOPY) if alive and signs["water"] == "droopy" else 0 if alive else 1
        ill = max(0, min(1, (0.75 - self.health) / 0.75))
        return {"leaves": self.leaves(), "tall": round(0.44 + 0.34 * min(1, self.grown / 9), 3), "bloom": round(self.bloom() * (1 - ill), 2),
                "droop": round(max(0.6 * thirst, ill, 0.3 * (signs["water"] == "swampy") + 0.3 * soggy), 2), "brown": round(ill, 2),
                "pale": round(0.35 + 0.5 * (self.PALE - self.light) / self.PALE, 1) if signs["light"] == "pale" else 0,
                "wet": round(min(1, max(0, self.water - 0.25) / 0.65), 1), "puddle": signs["water"] == "swampy" and alive,
                "hungry": signs["food"] == "hungry", "crusty": signs["food"] == "crusty", "hot": signs["light"] == "hot",
                "roots": self.is_tight, "pot": self.pot, "dead": not alive}

    def needs(self):
        """What it is missing, the most urgent first. For the little signs above it, which are for the user."""
        if not self.is_alive: return []
        signs = self.signs()
        return [topic for topic, sign in (("water", "droopy"), ("light", "pale"), ("food", "hungry"), ("pot", "tight")) if signs[topic] == sign]

    # --- What stays when Digit is closed ---

    KEPT = {"name": str, "born": float, "water": float, "light": float, "food": float, "health": float, "pot": int, "grown": float, "died": float, "cause": str,
            "watered": float, "helped": int, "rested": float, "revived": int, "seen_ill": float}

    def save(self):
        return {key: round(getattr(self, key), 4) if kind is float else getattr(self, key) for key, kind in self.KEPT.items()}

    @classmethod
    def load(cls, saved):
        life = cls(str(saved["name"]) or "Fern")
        for key, kind in cls.KEPT.items():
            if key in saved: setattr(life, key, kind(saved[key]))
        if not all(math.isfinite(getattr(life, key)) for key, kind in cls.KEPT.items() if kind is float): raise ValueError("not a number")
        life.pot = max(1, min(3, life.pot))
        return life


class Gardener:
    """What Digit knows about plants: for every sign, how well each amount went. It stays for the next plant."""
    AMOUNTS = {"water": 4, "light": 3, "food": 3, "pot": 2} # How many choices there are, from 0
    CHECKS = {"water": 3, "light": 3, "food": 4, "pot": 0.5} # Hours until Digit can tell how it went
    NEED = {"water": "droopy", "light": "pale", "food": "hungry", "pot": "tight"} # It came too late, or did too little
    TOO_MUCH = {"water": "swampy", "light": "hot", "food": "crusty"}
    SCALES = {"water": ("droopy", "dry", "damp", "wet", "swampy"), "light": ("pale", "green", "hot"), "food": ("hungry", "fed", "crusty")}
    EFFORT = 0.08 # Why it doesn't do something for nothing
    MEMORY = 10 # Results that count for one lesson. Older ones fade, so a wrong lesson can be corrected
    FIRST_EVERY, EVERY = 6.0, (2.0, 10.0) # Hours between two looks at the plant

    def __init__(self, rng=random):
        self.random = rng
        self.forget()

    def forget(self):
        self.lessons = {} # (topic, sign): [[how often tried, how well that went on average, how often the user did it]] for each amount
        self.every = self.FIRST_EVERY
        self.trust = 0.8 # In the user's examples, 0 to 1
        self.due = 2.0 # Hours until the next look
        self.waiting = {} # topic: what was done and isn't judged yet
        self.told = set() # The lessons it already talked about
        self.news = [] # (what, topic, sign, amount, by_user), for plant.py

    # --- Choosing ---

    def lesson(self, topic, sign):
        return self.lessons.setdefault((topic, sign), [[0, 0.0, 0] for _ in range(self.AMOUNTS[topic])])

    def worth(self, tried, went, shown):
        """What it expects, and how much that is based on."""
        weight = tried + 1.5 * shown * self.trust
        return (tried * went + 1.2 * shown * self.trust) / (weight + 0.5), weight

    def choose(self, topic, sign, least=0):
        """An amount. The less it knows, the more it just tries something."""
        def guess(amount):
            worth, weight = self.worth(*self.lesson(topic, sign)[amount])
            return worth - self.EFFORT * amount + self.random.gauss(0, 0.45 / (1 + weight))
        return max(range(least, self.AMOUNTS[topic]), key=guess)

    def knows(self, topic, sign):
        """The amount it is sure about, or None."""
        worths = [self.worth(*each) for each in self.lesson(topic, sign)]
        best = max(range(len(worths)), key=lambda i: worths[i][0] - self.EFFORT * i)
        return best if worths[best][0] > 0.4 and worths[best][1] >= 1.8 else None

    def is_bad(self, topic, sign, amount):
        """Whether it knows that this goes wrong."""
        worth, weight = self.worth(*self.lesson(topic, sign)[min(amount, self.AMOUNTS[topic] - 1)])
        return weight >= 0.5 and worth < -0.3

    # --- Looking after it ---

    def pass_time(self, hours, life, pep=1.0):
        """pep: 0 to 1. A tired or hurt Digit thinks of its plant less often."""
        self.due -= hours * (0.25 + 0.75 * min(1, 1.4 * pep))
        if not life.is_alive:
            self.waiting.clear()
            return
        signs = life.signs()
        for topic, done in list(self.waiting.items()):
            done["left"] -= hours
            too_much = signs[topic] == self.TOO_MUCH.get(topic) and done["sign"] != signs[topic]
            if done["left"] <= 0 or too_much: self.judge(topic, signs[topic])

    def look_at(self, life, energy=100):
        """Looks at the plant, and decides what to do. Returns [(topic, sign, amount)]."""
        signs = life.signs()
        plan = []
        for topic, sign in signs.items():
            if topic == "pot" and sign == "roomy": continue
            waits = self.waiting.get(topic)
            if waits and waits["sign"] == sign and waits["amount"] and waits["left"] > 0.5: continue # It is still working
            if waits: self.judge(topic, sign)
            amount = self.choose(topic, sign)
            if topic == "light" and amount: amount = 0 if energy < 12 else min(amount, 1) if energy < 35 else amount # The lamp runs on Digit's energy
            plan.append((topic, sign, amount))
        late = signs["water"] == "droopy" or signs["light"] == "pale"
        if late: self.every *= 0.78
        elif not any(amount for _, _, amount in plan): self.every *= 1.1
        self.every = max(self.EVERY[0], min(self.EVERY[1], self.every))
        self.due = self.every * self.random.uniform(0.75, 1.25)
        return plan

    def did(self, topic, sign, amount, by_user=False):
        """After Digit, or the user, did something. sign: how it looked before."""
        amount = min(amount, self.AMOUNTS[topic] - 1)
        if by_user:
            cell = self.lesson(topic, sign)[amount]
            cell[2] = min(3, cell[2] + 1)
            if sign == self.NEED[topic]: self.every = max(self.EVERY[0], self.every * 0.85) # It should have seen that by itself
            self.settle(topic, sign)
        self.waiting[topic] = {"sign": sign, "amount": amount, "left": self.CHECKS[topic], "by_user": by_user}

    def judge(self, topic, now):
        """How did it go? now: how the plant looks."""
        done = self.waiting.pop(topic)
        sign, amount = done["sign"], done["amount"]
        if sign == self.TOO_MUCH.get(topic): went = -1 if amount else 1 # It takes a while to get better
        elif now in (self.NEED[topic], self.TOO_MUCH.get(topic)): went = -1
        else: went = 1
        self.learn(topic, sign, amount, went)
        if went < 0 and now == self.TOO_MUCH.get(topic):
            # More of it would be too much as well, and so would the same when it needs it even less
            scale = self.SCALES[topic]
            for later in scale[scale.index(sign):]:
                for more in range(amount, self.AMOUNTS[topic]):
                    if (later, more) != (sign, amount) and not self.lesson(topic, later)[more][0]: self.learn(topic, later, more, went, counts=0.5) # Only a guess, so it counts less
        if done["by_user"]: self.trust = max(0.1, min(1, self.trust + 0.2 * ((went > 0) - self.trust)))
        if went < 0:
            self.due = min(self.due, 0.3) # It wants to see that again
            self.news.append(("mistake", topic, sign, amount, done["by_user"]))
        self.settle(topic, sign)

    def learn(self, topic, sign, amount, went, counts=1):
        cell = self.lesson(topic, sign)[amount]
        cell[0] = min(self.MEMORY, cell[0] + counts)
        cell[1] += (went - cell[1]) * counts / cell[0]

    def settle(self, topic, sign):
        """Notices when it has understood something."""
        known = self.knows(topic, sign)
        if known is None: self.told -= {each for each in self.told if each[:2] == (topic, sign)}
        elif (topic, sign, known) not in self.told:
            self.told = {each for each in self.told if each[:2] != (topic, sign)} | {(topic, sign, known)}
            self.news.append(("learned", topic, sign, known, self.showed(topic, sign, known)))

    def showed(self, topic, sign, amount):
        """Whether it has this more from the user than from its own tries."""
        tried, went, shown = self.lesson(topic, sign)[amount]
        return shown > 0 and self.trust > 0.4

    # --- In words ---

    LOOKS = {"droopy": "the leaves hang and the earth is dry", "dry": "the earth looks dry", "damp": "the earth is still dark", "wet": "the earth is wet", "swampy": "there is a puddle in the pot",
             "pale": "the leaves are pale", "green": "the leaves are nice and green", "hot": "the leaf tips curl", "hungry": "it gets yellow spots", "fed": "there are no spots", "crusty": "there is a white crust on the earth",
             "tight": "the roots peek out", "roomy": "the roots have room"}
    GIVES = {"water": ("I don't water it", "I give it one splash", "I give it two splashes", "I give it three splashes"),
             "light": ("I keep my lamp off", "I give it a little light", "I give it a long light"),
             "food": ("I don't feed it", "I give it a pinch of food", "I give it a big spoon of food"), "pot": ("I leave it in its pot", "I give it a bigger pot")}
    TRIED = {"water": ("not watering it", "one splash", "two splashes", "three splashes"), "light": ("no light", "a little light", "a long light"),
             "food": ("no food", "a pinch of food", "a big spoon of food"), "pot": ("the old pot", "a bigger pot")}
    ORDER = ("droopy", "dry", "damp", "wet", "swampy", "pale", "green", "hot", "hungry", "fed", "crusty", "tight")

    def sentence(self, topic, sign, amount, by_user=None):
        by_user = self.showed(topic, sign, amount) if by_user is None else by_user
        return f"When {self.LOOKS[sign]}, {self.GIVES[topic][amount]}." + (" You showed me." if by_user else "")

    def knowledge(self):
        """[(topic, sign, amount, sentence)] of all it is sure about."""
        cells = sorted(self.lessons, key=lambda cell: self.ORDER.index(cell[1]) if cell[1] in self.ORDER else 99)
        found = [(topic, sign, self.knows(topic, sign)) for topic, sign in cells]
        return [(topic, sign, amount, self.sentence(topic, sign, amount)) for topic, sign, amount in found if amount is not None]

    def mistakes(self):
        """What it knows it must not do."""
        return [f"When {self.LOOKS[sign]}, {self.TRIED[topic][amount]} {'was' if amount in (0, 1) or topic != 'water' else 'were'} a mistake."
                for (topic, sign), cell in self.lessons.items() for amount, (tried, went, shown) in enumerate(cell) if tried >= 1 and self.is_bad(topic, sign, amount)]

    def forget_lesson(self, topic, sign):
        self.lessons.pop((topic, sign), None)
        self.told = {each for each in self.told if each[:2] != (topic, sign)}
        self.waiting.pop(topic, None)

    # --- What stays when Digit is closed ---

    def save(self):
        return {"lessons": [[topic, sign, [[tried, round(went, 6), shown] for tried, went, shown in cell]] for (topic, sign), cell in self.lessons.items() if any(tried or shown for tried, _, shown in cell)],
                "every": round(self.every, 2), "trust": round(self.trust, 6), "due": round(self.due, 2), "waiting": self.waiting, "told": sorted(map(list, self.told))}

    def load(self, saved):
        """Leaves out whatever isn't as save() wrote it."""
        self.forget()
        if not isinstance(saved, dict): return
        try:
            for topic, sign, cell in saved.get("lessons", []):
                if topic in self.AMOUNTS and sign in self.LOOKS and len(cell) == self.AMOUNTS[topic]:
                    self.lessons[topic, sign] = [[max(0.0, min(self.MEMORY, float(tried))), max(-1.0, min(1.0, float(went))), max(0, min(3, int(shown)))] for tried, went, shown in cell]
            self.every = max(self.EVERY[0], min(self.EVERY[1], float(saved.get("every", self.FIRST_EVERY))))
            self.trust = max(0.1, min(1.0, float(saved.get("trust", 0.8))))
            self.due = max(0.0, min(self.EVERY[1] * 1.3, float(saved.get("due", 2))))
            self.told = {(topic, sign, amount) for topic, sign, amount in saved.get("told", []) if (topic, sign) in self.lessons}
            for topic, done in saved.get("waiting", {}).items():
                if topic in self.AMOUNTS and done["sign"] in self.LOOKS and 0 <= int(done["amount"]) < self.AMOUNTS[topic]:
                    self.waiting[topic] = {"sign": done["sign"], "amount": int(done["amount"]), "left": float(done["left"]), "by_user": bool(done["by_user"])}
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            print(f"Plant Lessons Load Error: {e}")
