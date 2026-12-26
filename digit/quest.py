"""Desktop Quest: turns the desktop into a tabletop role-playing game, with Digit as game master and companion.

The rules are in quest_rules.py, the pictures in quest_art.py, the window in quest_board.py, and what the game
reads from the desktop in quest_desktop.py. This connects them with Digit: where it stands, what it says, its
sounds and cannon, the diary and the saved game. No model takes part.

Digit never says or writes down the name of an icon or file. Only the board shows them.
"""
import json
import os
import random
import re
import time

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtGui import QColor

import colors
import lore
import quest_campaign
import quest_desktop
import quest_rules as rules
import quest_story as story
from quest_board import QuestBoard

SAVED = "quest.json"
HEROES = "quest_heroes.json" # The ones who wait while another one plays
MOST_HEROES = 6 # On the first page
IDLE_SECONDS = 900 # Then Digit goes its own way, while the board stays open
QUIET_SECONDS = 25 # Between two remarks, at least
ALWAYS = ("cart", "dark", "tag", "dew", "boss", "boss won", "lost", "chapter", "chapter told", "campaign over", "key", "level", "new combo") # Worth a word also right after another one

LINES = {
    "start": [("happy", "Roll for initiative! I've always wanted to say that."), ("happy", "Welcome, hero! I'm your companion and the game master. No conflict of interest at all."), ("excited", "Your desktop has monsters. I knew it. I live here.")],
    "resume": [("happy", "Welcome back, hero! The monsters missed you."), ("happy", "Previously, on our desktop..."), ("relaxed", "I kept your place. I also kept an eye on the potions.")],
    "enter": [("surprised", "It's dark in here. I'd turn on my eyes, but they're already on."), ("neutral", "Stay close. I'm made of expensive parts."), ("happy", "A dungeon! Smells like old data.")],
    "fight": [("angry", "Monsters! Stay behind me. Or in front of me. In front is good."), ("happy", "Here they come! Dice ready?"), ("angry", "Not on my desktop!")],
    "boss": [("surprised", "That one is big. Are bosses always this big?"), ("angry", "The boss! Everything we've got!"), ("surprised", "I calculated our chances. I'm not telling you.")],
    "combo": [("excited", "Combo! We should give that move a name. Oh, it has one."), ("happy", "Teamwork! I did the science part."), ("excited", "Did you see that? Do it again!")],
    "new combo": [("excited", "A new combo! That one goes into the journal."), ("excited", "Ooh, we discovered something! Write that down. I did.")],
    "critical": [("happy", "A twenty! Did you see that?"), ("excited", "Critical hit! Frame that one!"), ("happy", "Ouch. For them, I mean.")],
    "fumble": [("happy", "A one. Impressive, in a way."), ("neutral", "Let's never speak of that roll again."), ("happy", "The dice are fair. I checked. Sorry.")],
    "digit down": [("sad", "Robot down! Did anyone bring a screwdriver?"), ("sad", "Tell my icons... I was brave.")],
    "down": [("sad", "One of us is down! A potion works on them, if you stand next to them."), ("surprised", "Hang in there! Potion, quick!")],
    "won": [("happy", "That's how we do it!"), ("happy", "Victory! I'll sweep up the pixels."), ("relaxed", "And stay deleted!")],
    "boss won": [("excited", "We beat the boss! I'm telling everyone. That's you."), ("excited", "Down it goes! That was legendary!")],
    "lost": [("sad", "We lost that one. But nobody is gone for good here. We'll get them tomorrow."), ("sad", "Ow. Let's level up a little and come back angry.")],
    "level": [("excited", "Level up! Spend your point on the character sheet."), ("happy", "You're getting stronger. Remember who was nice to you.")],
    "item": [("happy", "Ooh, shiny! Who gets it?"), ("happy", "Loot! The best word there is.")],
    "better": [("happy", "That's better than what one of us is wearing. Have a look in the bag."), ("neutral", "Somebody could use that. I'm not saying who. It's in the bag.")],
    "key": [("happy", "A key! The Garbage Collector is getting nervous."), ("excited", "Another key for the Recycle Bin!")],
    "chapter": [("excited", "We did it! The Garbage Collector is history! You're a real hero, and I'm a real sidekick!")],
    "chapter told": [("relaxed", "Thank you for staying until the end. I mean it."), ("relaxed", "That was a story. Shall we have some tea? You drink it, I hold the cup.")],
    "campaign over": [("relaxed", "The end! Somebody made that up, and we lived in it for a while."), ("happy", "What an ending! We could write one ourselves, you know.")],
    "dew": [("excited", "The Dewdrop of Dawn! We actually found it!"), ("happy", "Is that... the Dewdrop? Nobody breathe on it.")],
    "wilted": [("sad", "My plant is still dead. The Dewdrop of Dawn is in one of these dungeons. Please, let's find it."), ("sad", "We're here for the Dewdrop of Dawn. It's the only thing that brings my plant back.")],
    "cart": [("surprised", "That's our cart. That's not how carts usually lie.")],
    "dark": [("surprised", "I didn't touch anything. For once, I really didn't.")],
    "tag": [("neutral", "I don't know what that means. I really don't.")],
    "night": [("relaxed", "Good morning! I guarded us all night. Mostly awake.")],
    "joined": [("happy", "Welcome to the party! I'm in charge of the jokes.")],
}
STOP = re.compile(r"(?:let's |can we |please |i want to )?(?:stop|quit|leave|exit|end|close|pause|save(?: and quit)?)(?: (?:playing|it|this|the (?:game|quest|board|rpg)|for now|now|desktop quest))*|(?:that's )?enough(?: for (?:now|today))?|back to (?:the |my )?desktop", re.IGNORECASE)
ATTACK = re.compile(r"(?:i )?(?:attack|hit|strike|fight|shoot|stab|swing(?: at)?)(?: (?:it|them|him|her|the .+|that .+|again))?", re.IGNORECASE)
POTION = re.compile(r"(?:i |use |drink |take |have |a |the |healing |our |my )*potion", re.IGNORECASE)
END_TURN = re.compile(r"(?:i )?(?:end|finish|skip|pass)(?: (?:my|the|this))?(?: turn)?|(?:i'm |i am )?done|next(?: turn)?|your turn", re.IGNORECASE)
RUN = re.compile(r"(?:let's |we |i )?(?:run(?: away)?|flee|retreat|escape)", re.IGNORECASE)
SHEET = re.compile(r"(?:show (?:me )?|open |what are |what's |see )?(?:my |our |the |your )?(?:stats?|character(?: sheet)?|sheet|level|skills?|party|levels|record)", re.IGNORECASE)
SELF = re.compile(r"(?:you )?play (?:for )?yourself|(?:you |digit )?(?:decide|choose|play|fight) (?:for yourself|on your own|alone)", re.IGNORECASE)
FOR_DIGIT = re.compile(r"(?:i(?:'ll| will| want to|'d like to)|let me) (?:play|control|move) (?:you|for you|your (?:figure|turns?))(?: too)?", re.IGNORECASE)
HELP = re.compile(r"(?:help(?: me)?|(?:any |a )?hints?|what (?:now|should (?:i|we) do(?: now)?|do (?:i|we) do(?: now)?)|how (?:do (?:i|we|you) play|does (?:it|this) work)|(?:the )?rules)", re.IGNORECASE)


class Quest(QObject):
    def __init__(self, pet, save_json, start_thread):
        super().__init__(pet)
        self.pet, self.save_json, self.start_thread = pet, save_json, start_thread
        self.board = self.game = self.reader = None
        self.place, self.area, self.icons = None, None, []
        self.went_down = None # The folder that is being read, when it is one floor further down
        self.shines = False # Whether the 3D Digit's lamp is on for the game
        self.next_words = 0.0
        self.saved_log = []
        self.began = {} # The totals when this evening started, for the diary
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.tick)

    # --- What the rest of Digit asks ---

    @property
    def is_open(self): return self.board is not None and self.board.isVisible() and not self.board.isMinimized()

    @property
    def active(self):
        """True while Digit has to stay with the game, instead of doing something by itself."""
        return self.is_open and time.monotonic() - self.board.used < IDLE_SECONDS

    def describe(self):
        """For the chat model, which can't see the board. Never with names of files."""
        if not self.active or not self.game: return ""
        game = self.game
        now = "in a fight" if game.fight else "in a dungeon" if game.dungeon else "walking around the realm"
        return f" You're playing Desktop Quest with the user right now, a role-playing game on their desktop. You are in the same party, {now}. Their hero {game.hero.name} is a level {game.hero.level} {game.hero.class_name}."

    # --- Starting and leaving ---

    def open(self):
        """Shows the first page, over the screen with the icons. Returns "start" or "resume"."""
        pet = self.pet
        if self.is_open:
            self.board.activateWindow()
            return "resume"
        places = pet.places()
        self.place, self.icons = quest_desktop.find_place(places)
        if not self.place: self.place = pet.place()
        screen = self.place.screen
        self.area = screen.availableGeometry()
        if self.area == screen.geometry(): self.area.setHeight(self.area.height() - 2) # Or it would count as a full-screen program, and Digit hides from those
        if not self.board: self.build()
        board = self.board
        middle = self.area.center().x() * 1.0
        board.panel_on_right = sum(self.place.to_scaled(i.left, i.top)[0] < middle for i in self.icons) * 2 >= len(self.icons)
        board.setGeometry(self.area)
        board.digit_name = pet.config.get("pet_name", "Digit")
        is_robot = "robot" in pet.effects_now()
        board.digit_kind = "robot" if is_robot else "familiar"
        board.digit_colors = colors.chosen(pet.config, pet.shown_character) if is_robot else {}
        board.wallpaper = quest_desktop.read_wallpaper(self.place, self.area)
        saved = self.show_first_page()
        board.show()
        board.raise_()
        board.activateWindow()
        board.setFocus()
        self.lair_steps_aside(True)
        self.timer.start()
        self.tick()
        return "resume" if saved else "start"

    def show_first_page(self):
        """Returns the game that can go on, or None."""
        saved = self.game or self.load()
        self.board.show_title(bool(saved), saved.hero.name if saved else self.pet.config.get("user_name") or "Hero", self.who_waits())
        return saved

    def build(self):
        board = self.board = QuestBoard()
        board.left.connect(self.leave)
        board.changed.connect(self.save)
        board.noise.connect(lambda name: self.pet.sounds.play(name) if name else None)
        board.happened.connect(self.remark)
        board.wants_start.connect(self.start)
        board.wants_hero.connect(self.swap)
        board.wants_folder.connect(self.go_in)
        board.wants_realm.connect(self.make_realm)
        board.shoots.connect(self.shoot)
        board.digit_can_shoot = self.can_shoot

    def start(self, kind, scores, name, uses_names):
        """Goes on with the saved game, or starts a new one if there is a kind."""
        saved = self.load() or self.game # The file is what the game really goes on from, so it's always tried
        id = self.board.pick["campaign"] if kind or not saved else saved.tale.get("campaign", "")
        campaign = quest_campaign.find(id)
        if id and not (campaign and campaign.works): # Nothing is lost. Once its files are back or fixed, it goes on
            self.show_first_page()
            name = saved.tale.get("title", id) if saved and not kind else id
            return self.board.show_message(f"The campaign \"{name}\" has a mistake in its files now. Pick it from the list of campaigns to see what's wrong." if campaign else f"The files of the campaign \"{name}\" are gone. Put its folder \"{id}\" back, and you can go on.")
        quest_campaign.use(campaign)
        if kind or not saved:
            totals = dict(saved.totals) if saved else {}
            if saved: self.let_wait(saved)
            self.game = game = rules.Game()
            game.totals, game.uses_names = totals, uses_names
            if campaign: game.begin_campaign(campaign)
            robot = self.board.digit_kind == "robot"
            game.start(name or "Hero", kind or "knight", scores or [s for s, _ in rules.roll_stats(rules.Dice())], self.board.digit_name, "robot", "" if robot else rules.FAMILIAR, self.board.pick["species"])
            self.board.log = []
        else:
            self.game = game = saved
            game.campaign = campaign
            self.board.log_from_save(self.saved_log)
            game.digit.name, game.digit.title = self.board.digit_name, "" if self.board.digit_kind == "robot" else rules.FAMILIAR
        self.began = {**game.totals, "level": game.hero.level}
        is_new = game.realm_size is None
        self.make_realm()
        game.number = lore.two_digits(self.pet.config.get("robot_number")) if "number" in self.pet.effects_now() else lore.DEFAULT_NUMBER
        events = game.go_on() if not is_new else game.start_campaign() if campaign else game.do_tale("start")
        if not game.card: events += game.offer_tale()
        game.ask_species()
        self.see_plant()
        self.board.show_game(game, events)
        if is_new:
            for line in story.FIRST_WORDS: self.board.tell(line)
        self.save()
        self.remark("wilted" if game.wish == "dead" and not game.has_dew else "start" if is_new else "resume")

    def see_plant(self):
        """What the plant needs from the game, and gives Digit the dewdrop once it was found, see plant.py."""
        plant, game = getattr(self.pet, "plant", None), self.game
        if not game: return
        can_take = bool(plant and plant.can_take_dewdrop())
        if game.has_dew and plant and not (self.board and self.board.is_busy): # A moment after it was seen
            if can_take: plant.take_dewdrop()
            game.has_dew = False
            self.save()
            can_take = False
        game.wish = "" if not can_take else "dead" if plant.misses_one() else "spare"

    # --- Heroes who wait ---

    def heroes(self):
        """Their saves, the newest first."""
        try:
            with open(HEROES, encoding="utf-8") as file: return [each for each in json.load(file) if isinstance(each, dict) and each.get("party")]
        except FileNotFoundError: return []
        except (OSError, ValueError) as e:
            print(f"Quest Heroes Error: {e}")
            return []

    def who_waits(self):
        found = []
        for saved in self.heroes()[:MOST_HEROES]:
            hero = saved["party"][0]
            campaign = str(saved.get("tale", {}).get("title", ""))[:20]
            found.append((str(hero["name"]), f"{rules.KINDS[hero['kind']].title} {hero['level']}, {campaign}" if campaign and hero.get("kind") in rules.KINDS else f"{rules.KINDS[hero['kind']].title}, level {hero['level']}" if hero.get("kind") in rules.KINDS else ""))
        return found

    def let_wait(self, game):
        """The hero steps aside for another one, and nothing is lost."""
        self.save_json(HEROES, [{**game.save(), "log": self.saved_log}] + self.heroes())

    def swap(self, number):
        """A hero who waited goes on, and the one from now waits. The records belong to all of them."""
        heroes, now = self.heroes(), self.load()
        if not 0 <= number < len(heroes): return
        picked = heroes.pop(number)
        if now:
            picked["totals"] = now.totals
            heroes.insert(0, {**now.save(), "log": self.saved_log})
        try:
            self.save_json(HEROES, [picked] + heroes) # In between, one may be in both files, but never in none
            self.save_json(SAVED, picked)
            self.save_json(HEROES, heroes)
        except OSError as e: return print(f"Quest Heroes Error: {e}")
        self.game = None
        self.start("", [], "", True)

    def make_realm(self):
        """Reads the desktop and turns it into the realm."""
        game, board = self.game, self.board
        cols, rows = board.size_for_realm()
        table = board.table()
        size = round(max(32, min(96, table.width() / cols * 0.5)) * self.place.scale)
        icons, board.icons = quest_desktop.read_icons(self.icons, self.place, self.area, cols, rows, game.uses_names, size)
        for each in icons: # A realm without real names is made up, and never touches a folder
            if not game.uses_names: each.update(name="", path="")
        game.enter_realm(rules.make_realm(icons, cols, rows, game.seed + game.chapter, game.chapter, quest_desktop.find_caves() if game.uses_names else (), game.land_seed,
                                          (game.places_for(), game.campaign.about.get("usual dungeons", True), game.campaign.names) if game.campaign else None))
        if board.game is game and game.dungeon is None: board.new_scene()

    def leave(self):
        """The board is gone already. Everything else ends here."""
        self.timer.stop()
        self.lair_steps_aside(False)
        self.save()
        self.lower_cannon()
        self.shine_lamp(ends=True)
        if self.game: self.note_evening()
        self.pet.last_activity_time = time.time()
        self.pet.carry_on()

    def close(self):
        """Ends it from outside, such as when the screens change."""
        if self.is_open or self.timer.isActive(): self.board.leave()

    def lair_steps_aside(self, aside):
        """Digit's furniture on the wallpaper isn't drawn while the board covers it."""
        lair = getattr(self.pet, "lair", None)
        if lair: lair.step_aside(aside)

    def show_trophy(self, event):
        """Something for the shelf in Digit's lair."""
        lair = getattr(self.pet, "lair", None)
        if not lair: return
        if event.startswith("chapter"): lair.earn("sword", story.TROPHY)
        elif self.game.totals.get("dungeons"): lair.earn("d20", "First dungeon cleared")

    def shut_down(self):
        self.close()
        if self.reader: self.reader.wait()
        if self.board: self.board.deleteLater()
        self.board = None

    def save(self):
        if not self.game or not self.game.party: return
        try: self.save_json(SAVED, {**self.game.save(), "log": self.board.log_to_save() if self.board else []})
        except (OSError, TypeError, ValueError) as e: print(f"Quest Save Error: {e}")

    def load(self):
        try:
            with open(SAVED, encoding="utf-8") as file: saved = json.load(file)
            self.saved_log = saved.get("log", [])
            return rules.Game.load(saved)
        except FileNotFoundError: return None
        except Exception as e: # Kept, so that nothing is lost for good
            print(f"Quest Load Error: {type(e).__name__}: {e}")
            try: os.replace(SAVED, "quest.broken.json")
            except OSError: pass
            return None

    # --- Folders ---

    def go_in(self, where):
        """where: a place of the realm, or ("down", path, name) for the stairs in a dungeon."""
        if self.reader and self.reader.isRunning(): return
        self.went_down = where if isinstance(where, tuple) else None
        place = self.game.place if not self.went_down else None
        path = where[1] if self.went_down else "" if place["kind"] == "lair" else place["path"]
        if not path or not self.game.uses_names or place and place["key"] in self.game.unfinished: return self.entered([]) # Made up
        self.reader = quest_desktop.FolderReader(path)
        self.reader.done.connect(self.entered)
        self.start_thread(self.reader)

    def entered(self, files):
        game = self.game
        if not game or not self.board: return
        seen_before = None if self.went_down else game.go_back_into(game.place["key"])
        if seen_before:
            self.board.is_loading = False
            return self.board.do(game.enter(seen_before))
        if self.went_down:
            _, path, name = self.went_down
            old = game.dungeon
            if old is None: return
            about = dict(key=old.key, title=name if name else old.title, danger=old.danger + 1, depth=old.depth + 1)
            seed = path or f"{old.key} {old.depth}"
        else:
            place = game.place
            about = dict(key=place["key"], title=place["title"], danger=place["danger"], is_lair=place["kind"] == "lair")
            seed = place["key"]
        table = self.board.table()
        cols = max(16, min(30, round(table.width() / 52)))
        rows = max(10, min(20, round(table.height() / 52)))
        dungeon = rules.make_dungeon(files, cols, rows, rules.number_from(game.seed, seed, game.day), len(game.party), **about)
        self.board.is_loading = False
        self.board.do(game.enter(dungeon))

    # --- Digit ---

    def tick(self):
        if not self.is_open or not self.board: return
        pet, board = self.pet, self.board
        board.seat = pet.wide, pet.feet
        hides = bool(pet.photo.is_active)
        if hides != board.hides_names: # A picture may show the board, but no names of files
            board.hides_names = hides
            board.update()
        if self.game:
            self.game.shows_names = not hides
            if board.page not in ("title", "shelf"): self.see_plant()
        if not self.active: return
        if board.isActiveWindow(): pet.last_activity_time = time.time()
        if not (self.game and self.game.fight): self.lower_cannon()
        self.shine_lamp()
        self.stay_there()

    def shine_lamp(self, ends=False):
        """The lamp on the 3D Digit's chest is on while it is on in the game, see lamp.py. Its charge in the game has nothing to do with the real Digit."""
        digit = self.game.digit if self.game and not ends else None
        is_on = bool(digit and digit.light and digit.light["kind"] == "lamp")
        lamp = getattr(self.pet, "lamp", None)
        if is_on != self.shines and lamp:
            lamp.turn(is_on, "quest")
            if is_on and self.board: self.board.lamp_color = QColor(lamp.color())
        self.shines = is_on

    def stay_there(self):
        """Digit stands at the bottom of the board's side."""
        pet = self.pet
        if (pet.is_dragged or pet.is_sleeping or pet.chat_bubble.isVisible() or pet.mischief.is_active or pet.battle.is_active or pet.photo.is_active or pet.hide_game.active
                or not pet.is_steady() or pet.wrap or pet.walk_goal is not None or pet.route): return
        wide = self.board.panel_wide
        x = self.area.right() - wide / 2 if self.board.panel_on_right else self.area.left() + wide / 2
        half = pet.side_room(self.place.screen)
        x = max(self.area.left() + half, min(self.area.right() - half, x))
        if self.place.screen is not pet.current_screen():
            place = next((p for p in pet.places() if p.screen is self.place.screen), None)
            if place: pet.travel(place, x)
        elif abs(x - pet.x_pos - pet.wide / 2) > max(20, 0.2 * pet.wide):
            if pet.walk_to(x): pet.pace = 1.7

    def remark(self, event):
        """Digit says something, but not all the time."""
        pet, now = self.pet, time.monotonic()
        if event not in LINES or not self.board: return
        if event in ("boss won", "chapter", "chapter told"): self.show_trophy(event)
        if self.game.is_solemn and event != "lost": return # Digit gets quiet down there
        if event not in ("start", "resume", "wilted"):
            if now < self.next_words and event not in ALWAYS: return
            if event not in ALWAYS and random.random() < 0.45: return
            if pet.talk_timer.isActive() or pet.is_thinking() or pet.chat_bubble.isVisible(): return
        emotion, line = pet.banter.pick(LINES[event])
        self.next_words = now + QUIET_SECONDS
        self.board.tell(line, "#9be8ff", self.board.digit_name)
        pet.say(line, emotion)
        if event.startswith("chapter"): pet.core.diary.note("quest", (story.DIARY_CHAPTER if event == "chapter" else story.DIARY_TOLD).format(self.game.chapter - 1), "won")
        if event in ("boss won", "chapter") and pet.is_steady(): pet.act_out("cheer")

    def can_shoot(self):
        """Whether Digit itself can fire now, and not only its figure."""
        pet = self.pet
        return bool(pet.weapons.available() and pet.is_steady() and pet.walk_goal is None and not pet.is_walking and not pet.chat_bubble.isVisible() and pet.current_screen() is self.place.screen
                    and pet.weapons.script is None and not pet.battle.is_active and not pet.mischief.is_active)

    def shoot(self, target, on_hit):
        """target: a point on the screen. on_hit runs when the shot arrives."""
        weapons, at = self.pet.weapons, (target.x(), target.y())
        wait = weapons.draw("cannon")
        if wait is None or not weapons.aim(at): return on_hit()
        weapons.hold = True
        QTimer.singleShot(round(1000 * wait) + 200, lambda: self.is_open and weapons.fire(at, on_hit) or on_hit())

    def lower_cannon(self):
        weapons = self.pet.weapons
        if weapons.hold and weapons.out["cannon"] and not self.pet.battle.is_active:
            weapons.hold = False
            weapons.aim(None)
            weapons.put_away("cannon")

    def note_evening(self):
        """One line for the diary about what happened since the board was opened."""
        game, before, self.began = self.game, self.began, {}
        if not before: return
        def since(what): return game.totals.get(what, 0) - before.get(what, 0)
        parts = []
        for what, one, many in (("dungeons", "cleared a dungeon", "cleared {} dungeons"), ("monsters", "beat a monster", "beat {} monsters"), ("defeats", "lost a fight", "lost {} fights")):
            if since(what) > 0: parts.append(one if since(what) == 1 else many.format(since(what)))
        if not parts: return
        done = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
        level = f" Your hero is level {game.hero.level} now." if game.hero.level > before.get("level", 1) else ""
        self.pet.core.diary.note("quest", f"We played Desktop Quest and {done}.{level}")
        self.pet.change_happiness(5)

    # --- Words in the chat ---

    def answer(self, said):
        """What to say to a message that belongs to the game, or None. said: without politeness and marks at the end."""
        if not self.is_open: return None
        board, game = self.board, self.game
        if STOP.fullmatch(said):
            board.leave()
            return "Game saved. Your desktop is back, exactly as it was."
        if not game or board.page in ("title", "shelf"): return None
        if SHEET.fullmatch(said):
            board.open_sheet()
            return "Here's the sheet."
        if FOR_DIGIT.fullmatch(said) or SELF.fullmatch(said):
            game.digit.plays_itself = bool(SELF.fullmatch(said))
            return "I'll handle myself." if game.digit.plays_itself else "Okay, you move my figure now. Be gentle."
        if HELP.fullmatch(said): return self.hint()
        fight = game.fight
        if not fight: return "There's nobody to fight right now." if ATTACK.fullmatch(said) else None
        skill = next((s for s in fight.now.moves if s.name.lower() in said.lower()), None) if fight.now and not fight.now.is_foe else None
        if not (skill or any(each.fullmatch(said) for each in (ATTACK, POTION, END_TURN, RUN))): return None
        if not board.is_users_turn: return "Wait for your turn!"
        if POTION.fullmatch(said): board.drink("potions")
        elif END_TURN.fullmatch(said): board.end_turn()
        elif RUN.fullmatch(said): board.flee()
        else:
            problem = fight.why_not(skill)
            if problem: return problem
            board.act(skill)
            if skill and board.aiming is None: return "Done!"
            friendly = skill and skill.kind in ("heal", "revive", "boon")
            targets = fight.targets(skill) if friendly else [f for f in fight.foes if f.is_up]
            if not targets: return "There's nobody to do that to."
            me = rules.spot(fight.now)
            target = min(targets, key=lambda u: u.health / u.most_health) if friendly else min(targets, key=lambda u: (rules.far(me, rules.spot(u)), u.health))
            before = len(board.queue)
            board.click_in_fight(rules.spot(target))
            if len(board.queue) == before: return board.message[0] or "I can't reach anyone."
        return "On it!"

    def hint(self):
        game = self.game
        if game.fight: return "Click a blue tile to move, or an enemy to attack it. You get one move and one action each turn, then Space ends it."
        if game.dungeon and not game.has_light() and game.light_options(): return "It's dark in here. Press L to make some light. Monsters notice it, but so do we notice them."
        if game.dungeon and game.digit.lamp and game.digit.charge < 60: return "My light is almost empty. A battery charges it, and so does a night at the inn. Torches work too."
        if game.dungeon: return "Find the boss of this place. Chests are worth a look, and a quiet corner heals you once."
        low = min(m.health / m.most_health for m in game.party)
        if low < 0.5: return "We're hurt. Let's sleep at the inn first."
        if game.wish == "dead": return story.DEW_GOAL
        if game.hero.points: return "You have a stat point. Open the character sheet with C."
        if game.is_own: return game.goal()[0] or "Talk to people, and look at the places with a name."
        if len(game.keys) >= rules.KEYS_NEEDED: return story.ALL_KEYS
        if len(game.party) < 3: return "Two of us is a small party. Ask at the inn for more people, then try the dungeon with the lowest danger."
        return "Try the dungeon with the lowest danger that still has a key."
