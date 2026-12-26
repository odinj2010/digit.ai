"""Digit dances when music plays, and when someone asks for it.

music_sense.py finds the beat, and only on this computer. mind.py decides whether Digit feels like
dancing, so it joins some songs right away, others late or not at all, and stops when it had enough.
The moves are the character's own: the "dance" part of its effects.json lists them, with how many
beats each one has and how wild it is. A character with only a "dance" animation does just that one.
"""
import math
import random
import time

from PyQt6.QtCore import QObject, QTimer

import music_sense
import typing_sense

HOW_OFTEN = {"Never": 0.0, "Now and then": 0.7, "Often": 2.0, "Every song": 8.0}
DEFAULT_HOW_OFTEN = "Often"
SURE = 0.45 # How sure the beat must be to start, and to go on
STILL_SURE = 0.2
FREE_PERIOD = (0.46, 0.58) # Seconds per beat without music
REPLIES = {
    "music": ["Oh, I love this one!", "Finally, a dance floor.", "Watch the feet. They're new.", "This beat has my name on it."],
    "no music": ["No music? I'll hum it in my head.", "Silent disco! My favorite.", "I bring my own beat."],
    "stop": ["Okay, okay. Dance floor closed.", "Fine. My feet will remember this.", "And... freeze."],
    "still": ["I'm not dancing. That was just my left foot.", "Okay, I'll keep my feet still for a while."],
}


class Dancer(QObject):
    TICK_MS = 200
    TELL = 0.8 # Seconds between two corrections of the beat
    LISTEN_FIRST = 2.5 # Seconds of a clear beat before Digit thinks about it
    LEAVE_ME = 1800 # Seconds without unasked dancing after "stop dancing"
    AWAKE = (15, 40) # Minutes that music keeps Digit awake while nobody moves the mouse

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.listener = None # music_sense.Listener, only on Windows
        self.move = None # The name of the animation while Digit dances
        self.asked = False
        self.wanted = None # (move or "", until when) after someone asked, until Digit can start
        self.period = 0.5 # Of the music, in seconds
        self.anchor = 0.0 # The beat on which the current move began
        self.next_move = self.enough_at = self.told_at = 0.0
        self.lost_since = None
        self.heard_since = self.song_period = None
        self.leave_until = 0.0
        self.awake_minutes = random.uniform(*self.AWAKE)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(self.TICK_MS)

    def apply(self):
        """Listens or not, as the settings say."""
        wants = music_sense.IS_WINDOWS and self.how_often() > 0
        if wants and not self.listener:
            self.listener = music_sense.Listener()
            self.listener.start()
        elif not wants and self.listener:
            self.listener.stop()
            self.listener = None
        if not self.how_often() and self.is_active and not self.asked: self.stop()

    def shut_down(self):
        self.timer.stop()
        if self.listener: self.listener.stop()
        self.listener = None

    def how_often(self):
        return HOW_OFTEN.get(self.pet.config.get("music", DEFAULT_HOW_OFTEN), 0.0)

    @property
    def is_active(self):
        return self.move is not None

    def moves(self):
        """{name: (beats, energy)} of this character."""
        pet = self.pet
        if not (pet.body and pet.label.isHidden()): return {}
        lengths = pet.body.animations
        own = pet.body.effects.get("dance")
        if isinstance(own, dict):
            try:
                return {name: (int(each["beats"]), float(each.get("energy", 0.5))) for name, each in own.items() if name in lengths and int(each["beats"]) > 0}
            except (KeyError, TypeError, ValueError) as e:
                print(f'Dance Error: "dance" in effects.json needs beats for each move ({e})')
        return {"dance": (max(1, round(lengths["dance"] * 2)), 0.5)} if "dance" in lengths else {}

    # --- The music ---

    def music(self):
        """What plays now, if it has a beat."""
        now = time.perf_counter()
        music = self.listener.music if self.listener else None
        if music is None: music = self.pet.jukebox.rhythm() # Its own quiet music
        if music is None or now - music.at > 2: return None
        return music if music.sureness > (STILL_SURE if self.is_active and self.lost_since is None else SURE) else None

    def notice(self, now):
        """Keeps track of songs. Something new to dance to makes Digit think."""
        music = self.music()
        if music is None:
            if self.heard_since is not None and self.lost_since is None: self.lost_since = now
            if self.lost_since is not None and now - self.lost_since > 3: self.heard_since = None
            return
        self.lost_since = None
        # Half or double the speed is the same song
        turns = math.log2(music.period / self.song_period) if self.song_period else 0.5
        is_new = self.heard_since is None or abs(turns - round(turns)) > 0.06
        if not is_new: return
        self.heard_since, self.song_period = now, music.period
        self.awake_minutes = random.uniform(*self.AWAKE)
        mind = self.pet.mind
        if "groove" in mind.dullness: mind.dullness["groove"] *= random.uniform(0.2, 0.8) # A fresh song
        if self.pull() and not self.pet.is_busy():
            self.pet.decide_timer.start(round(1000 * (self.LISTEN_FIRST + random.expovariate(1 / 4))))

    def pull(self):
        """How much the music and the settings make Digit want to dance."""
        if time.perf_counter() < self.leave_until or not self.moves() or typing_sense.is_full_screen(): return 0.0
        music = self.music()
        return self.how_often() * (0.6 + 0.8 * music.energy) if music else 0.0

    def feels_the_beat(self):
        """For options() in main.py: whether dancing is something to choose now."""
        mind = self.pet.mind
        steady = self.heard_since is not None and time.perf_counter() - self.heard_since > self.LISTEN_FIRST
        mind.groove = self.pull() if steady and not self.typing() else 0.0
        return mind.groove > 0

    def keeps_awake(self):
        """Nobody sleeps through a good song, but a whole night of music is too much."""
        return self.is_active or bool(self.pull()) and time.time() - self.pet.last_activity_time < self.awake_minutes * 60

    def typing(self):
        return self.pet.typing.watch.is_typing

    # --- Dancing ---

    def ask(self, name=""):
        """Someone asked for it. Returns what to say."""
        moves = self.moves()
        if not moves or name and name not in moves: return "This body doesn't have the moves for that."
        self.leave_until = 0.0
        self.wanted = (name, time.perf_counter() + 8)
        self.pet.forget_way() # Stops walking
        self.pet.is_walking = False
        if self.is_active: self.stop()
        self.tick()
        return random.choice(REPLIES["music" if self.music() else "no music"])

    def ask_to_stop(self):
        was_dancing = self.is_active or self.wanted
        self.stop()
        self.wanted = None
        self.leave_until = time.perf_counter() + self.LEAVE_ME
        return random.choice(REPLIES["stop" if was_dancing else "still"])

    def start(self, asked=False, name=""):
        """Returns False if Digit can't dance now."""
        moves, music, now = self.moves(), self.music(), time.perf_counter()
        if not moves or self.must_stop(asked) or not (music or asked): return False
        self.pet.is_walking = False
        self.asked = asked
        self.lost_since = None
        self.period = music.period if music else random.uniform(*FREE_PERIOD)
        self.in_time = bool(music)
        energy = music.energy if music else 0.5
        # Some dances are short, some go on for the whole song
        seconds = random.lognormvariate(math.log((22 if asked and not music else 30) + 35 * energy * self.pet.energy / 100), 0.6)
        self.enough_at = now + max(12, min(40 if asked and not music else 240, seconds))
        self.anchor = music.beat_at + math.ceil((now - music.beat_at) / music.period) * music.period if music else now
        self.pick(name)
        return True

    def stop(self):
        if self.move is None: return
        self.move, self.asked = None, False
        if self.pet.body: self.pet.body.dance_to(None)

    def pace(self):
        """Seconds per beat of the dance. Digit takes every second beat of very fast music."""
        period = self.period
        while period < 0.4: period *= 2
        while period > 0.95: period /= 2
        return period

    def pick(self, name=""):
        """Chooses the next move, which begins at the anchor, and how long to do it."""
        moves, music = self.moves(), self.music()
        if not name:
            feels = 0.75 * (music.energy if music else 0.5) + 0.25 * self.pet.energy / 100 + random.gauss(0, 0.12)
            others = [each for each in moves if each != self.move] or list(moves)
            name = random.choices(others, [0.03 + math.exp(-((moves[each][1] - feels) / 0.22) ** 2) for each in others])[0]
        self.move, self.beats = name, moves[name][0]
        loops = random.choice([1, 1, 2, 2, 3]) * (2 if self.beats <= 4 else 1)
        self.next_move = self.anchor + loops * self.beats * self.pace()
        self.tell()

    def tell(self):
        now = self.told_at = time.perf_counter()
        self.pet.body.dance_to(self.move, self.beats, self.pace(), self.anchor - now)

    def must_stop(self, asked):
        """Everything else goes before dancing."""
        pet = self.pet
        if getattr(getattr(pet, "focus", None), "is_active", False): return True # A focus session
        if getattr(getattr(pet, "photo", None), "is_active", False): return True # Poses for a picture
        if (pet.is_sleeping or pet.is_dragged or pet.hide_game.active or pet.plays_chess() or pet.mischief.is_active or pet.battle.is_active
                or pet.weapons.is_active or pet.walk_goal is not None or not pet.is_steady()): return True
        return not asked and (self.typing() or pet.chat_bubble.isVisible() or typing_sense.is_full_screen())

    def tick(self):
        now = time.perf_counter()
        if self.listener: self.listener.resting = self.pet.is_sleeping or typing_sense.is_full_screen()
        self.notice(now)
        if self.wanted:
            name, until = self.wanted
            if now > until or self.start(asked=True, name=name): self.wanted = None
        if not self.is_active: return
        if self.must_stop(self.asked) or not self.moves(): return self.stop()
        self.follow(now)
        if now < self.next_move:
            if now - self.told_at > self.TELL: self.tell()
        elif now > self.enough_at:
            self.finish()
        else:
            self.anchor = self.next_move
            self.pick()

    def follow(self, now):
        """Moves the anchor along with the beat of the music."""
        music = self.music()
        if music is None:
            if self.in_time and self.lost_since is not None and now - self.lost_since > 1.5: self.enough_at = min(self.enough_at, now)
            return
        count = round((self.anchor - music.beat_at) / music.period)
        left = self.next_move - self.anchor
        self.anchor = music.beat_at + count * music.period
        self.next_move = self.anchor + left * music.period / self.period
        self.period, self.in_time = music.period, True

    def finish(self):
        """Had enough. Sometimes with a bow to the crowd, but not always the same."""
        self.stop()
        last = random.choice([None, None, "cheer", "nod", "wave"])
        if last: self.pet.act_out(last)
