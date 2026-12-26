"""What Digit feels like doing when nobody needs it.

There is no schedule. Boredom grows while nothing happens, faster on some days than
others. Digit then picks what to do by how it feels: bored, cheerful, tired or lonely.
Doing the same thing again helps less each time, so it looks for something else.

This is only about movement. Looking at the screen and sharing thoughts still follow
the Boredom Rate setting.
"""
import math
import random

# How much boredom each activity takes away
RELIEF = {"stand": 0, "stroll": 3, "sit": 12, "headspin": 15, "dance": 25, "hover": 25, "greet": 20, "fly": 45, "teleport": 45, "visit": 50, "mischief": 55, "weapons": 35, "groove": 25, "mimic": 18, "lair": 20,
          # While the user types
          "glance": 6, "nod": 6, "watch": 15, "type": 18, "cheer": 15, "startle": 6, "wonder": 8}
FORGET_SECONDS = 500 # After this, a repeated activity is about half as dull


class Mind:
    def __init__(self, rng=random):
        self.random = rng
        self.boredom = rng.uniform(10, 40) # 0 to 100
        self.restlessness = rng.uniform(8, 18) # Boredom per minute, which drifts
        self.loneliness = 0.0 # 0 to 1
        self.clock = 0.0 # Seconds Digit has lived since it started
        self.last_visit = {} # Spot: when Digit was there
        self.liking = {} # Spot: how much Digit likes it, from 0 to 3
        self.playfulness = 0.0 # How much Digit may play with the desktop, from Settings
        self.groove = 0.0 # How much the music makes Digit want to dance, from dancing.py
        self.fondness = lambda name: 1 # How much the user enjoys an activity, from core.py
        self.dullness = {} # How tired Digit is of each activity, from 0 to 1

    def pass_time(self, seconds):
        self.clock += seconds
        for spot in self.liking:
            self.liking[spot] *= 0.5 ** (seconds / 14400) # Tastes change
        self.restlessness = max(5, min(24, self.restlessness + self.random.gauss(0, 1.2) * math.sqrt(seconds / 30)))
        self.boredom = min(100, self.boredom + self.restlessness * seconds / 60)
        self.loneliness = min(1, self.loneliness + seconds / 2400)
        for name in self.dullness:
            self.dullness[name] *= 0.5 ** (seconds / FORGET_SECONDS)

    def had_company(self):
        """Someone talked to Digit or played with it."""
        self.boredom *= 0.4
        self.loneliness = 0

    def did(self, name):
        dull = self.dullness.get(name, 0)
        self.boredom = max(0, self.boredom - RELIEF[name] * (1 - 0.6 * dull))
        if name == "greet": self.loneliness *= 0.3
        if name in ("watch", "type"): self.loneliness *= 0.7
        if RELIEF[name] > 5: self.dullness[name] = 1.0

    def weights(self, options, happiness, energy):
        bored, joy, pep = self.boredom / 100, happiness / 100, energy / 100
        urge = {
            "stand": 0.7 + 1.2 * (1 - pep) + 0.8 * (1 - bored),
            "stroll": 0.9 + 0.4 * pep + 0.5 * bored,
            "sit": 0.12 + 1.2 * (1 - pep) ** 2,
            "headspin": 0.7 * bored,
            "dance": 0.9 * bored * joy,
            "hover": 0.9 * bored * pep,
            "greet": 0.7 * self.loneliness,
            "fly": 2.4 * bored ** 2 * pep,
            "teleport": 1.8 * bored ** 2,
            "visit": 2.6 * bored ** 2,
            "mischief": 2.6 * bored ** 2 * self.playfulness,
            "weapons": 1.6 * bored ** 2 * pep * self.playfulness,
            "groove": (0.6 + 1.2 * joy * pep + 0.8 * bored) * self.groove,
            "watch": 0.2 + 0.6 * self.loneliness + 0.6 * bored, # The user types on another screen
            "mimic": 0.3 + 0.9 * bored * joy + 0.5 * self.loneliness, # The user moves the mouse a lot
            "lair": 0.8 + 1.6 * bored, # Its room is open
        }
        return self._fresh(urge, options)

    def typing_weights(self, options, happiness, energy, event=None, minutes=0, in_the_way=0):
        """Like weights(), while the user types. event is what just happened, from typing_sense.py.
        Mostly Digit lets them work, and the same thing again gets dull."""
        bored, joy, pep = self.boredom / 100, happiness / 100, energy / 100
        long = min(1, max(0, minutes - 3) / 12) # They have typed for a while
        new, fast, stopped = event == "started", event == "fast", event == "stopped"
        urge = {
            "stand": 1.0 if fast or stopped else 1.6 if new else 4.5,
            "sit": 0.1 + 1.2 * (1 - pep) ** 2 + 0.3 * long,
            "headspin": 0.25 * bored,
            "glance": 0.6 + (0.6 if new else 0),
            "watch": 0.3 + 0.7 * self.loneliness + 0.5 * bored + (0.4 if new else 0),
            "type": 0.25 + 0.5 * bored * pep + 0.3 * joy + (0.8 if fast else 0),
            "nod": 0.25,
            "cheer": (0.3 + 0.8 * joy) * (1.5 if fast else long),
            "startle": 1.6 if fast or stopped else 0,
            "wonder": 1.4 if stopped else 0.1,
        }
        weights = self._fresh(urge, options)
        # in_the_way: 1 before the window, 2 right on the text
        if in_the_way and "watch" in options: weights[options.index("watch")] += (0, 0.5, 3)[in_the_way] * sum(weights)
        return weights

    def _fresh(self, urge, options):
        return [max(0.001, self.fondness(name) * urge[name] * (1 - 0.85 * self.dullness.get(name, 0))) for name in options]

    def choose(self, options, happiness, energy):
        return self.random.choices(options, self.weights(options, happiness, energy))[0]

    def react_to_typing(self, options, *feelings, **situation):
        return self.random.choices(options, self.typing_weights(options, *feelings, **situation))[0]

    def how_long(self, name):
        """Seconds until Digit thinks about what to do next. Standing can take a moment or minutes."""
        if name == "stand":
            return max(1, min(300, self.random.lognormvariate(math.log(10 + 14 * (1 - self.boredom / 100)), 1.0)))
        return max(0.5, min(20, self.random.lognormvariate(math.log(2.5), 0.8)))

    # --- Strolling. A spot is a part of a screen, and has a name such as "TV|3". ---

    def been_at(self, spot):
        self.last_visit[spot] = self.clock

    def liked(self, spot, amount):
        """Something nice happened there, so it becomes a favorite."""
        self.liking[spot] = min(3, self.liking.get(spot, 0) + amount)

    def pick_spot(self, spots, here, mouse=None):
        """Returns (spot, why). mouse is the spot where the user is busy, if they are there."""
        bored = self.boredom / 100
        others = [spot for spot in spots if spot != here]
        if not others: return here, "wander"
        reasons = {"wander": 0.7, "new": 0.4 + 1.5 * bored}
        if any(self.liking.get(spot) for spot in others): reasons["favorite"] = 1.1 - 0.7 * bored
        if mouse in others: reasons["mouse"] = 0.4 + 0.9 * self.loneliness
        why = self.random.choices(list(reasons), list(reasons.values()))[0]
        if why == "mouse": return mouse, why
        if why == "favorite":
            return self.random.choices(others, [0.01 + self.liking.get(spot, 0) ** 2 for spot in others])[0], why
        if why == "new":
            away = [min(3600, self.clock - self.last_visit.get(spot, self.clock - 3600)) for spot in others]
            return self.random.choices(others, [1 + (seconds / 60) ** 1.5 for seconds in away])[0], why
        return self.random.choice(others), why

    def pace(self, energy, why="wander"):
        """How fast Digit walks, compared to its normal speed."""
        speed = 0.65 + 0.35 * energy / 100 + 0.2 * self.boredom / 100 + (0.2 if why == "mouse" else 0)
        return max(0.5, min(1.7, speed * self.random.lognormvariate(0, 0.18)))

    def second_thought(self, seconds, energy):
        """What crosses Digit's mind while it walks: "pause", "stop", "elsewhere", "pace", or mostly None."""
        per_minute = {"pause": 2.0 + 2.5 * (1 - energy / 100), "stop": 0.9, "elsewhere": 0.9 + 0.8 * self.boredom / 100, "pace": 3.0}
        for thought, rate in per_minute.items():
            if self.random.random() < rate * seconds / 60: return thought
        return None

    def pause_seconds(self):
        return max(0.6, min(25, self.random.lognormvariate(math.log(2.8), 0.8)))

    # --- What stays when Digit is closed ---

    def save(self):
        return {"boredom": round(self.boredom, 1), "loneliness": round(self.loneliness, 3),
                "liking": {spot: round(amount, 2) for spot, amount in self.liking.items() if amount > 0.05}}

    def load(self, saved):
        try:
            self.boredom = max(0, min(100, float(saved.get("boredom", self.boredom))))
            self.loneliness = max(0, min(1, float(saved.get("loneliness", 0))))
            self.liking = {str(spot): min(3, float(amount)) for spot, amount in saved.get("liking", {}).items()}
        except (AttributeError, TypeError, ValueError) as e:
            print(f"Mind Load Error: {e}")
