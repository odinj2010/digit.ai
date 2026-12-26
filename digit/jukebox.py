"""Digit's jukebox. songs.py finds songs and understands the user, this plays them.

- What the user asks for opens in their own player: "media player" in Trusted Apps, which is Windows Media Player.
- Digit's own quiet music plays inside Digit. So it has a volume of its own, and neither the computer's volume nor
  the player's is ever touched. Digit starts it by itself only if the user turned that on (own_music, off by
  default), and never while something else can be heard, in a call, in full-screen programs or while muted.
- YouTube only when the user's own words ask for it, or after their "yes".

Only ChatBubble.send_message(), taught tricks and Digit's own menu give text to this module.
"""
import os
import random
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from html import escape
from pathlib import Path

import sounds # Before QtMultimedia, because it chooses how Qt plays
from PyQt6.QtCore import QObject, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QSpinBox, QWidget

try:
    from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
except ImportError as e:
    print(f"Jukebox Warning: no quiet music ({e}).")
    QAudioOutput = QMediaPlayer = None

import app_control
import music_sense
import games
import songs
import tricks
import typing_sense
import web_lookup

FOLDER = Path("core_memory")
QUIET = 2 # Percent
HOW_OFTEN = {"Now and then": 60, "Often": 20} # About how many minutes without music in between
DEFAULT_HOW_OFTEN = "Now and then"
LINES = {
    "pick": ["I pick {song}. {why}", "Easy. {song}. {why}", "Trust me: {song}. {why}"],
    "mix": ["DJ {me} is in the house! First up: {song}.", "Coming right up. We start with {song}.", "I mixed you {n} songs. First: {song}."],
    "song": ["{song}, coming up!", "Good one. Here's {song}.", "{song}. Let's go!"],
    "liked": ["{song}! I like that one too. {why}", "Ooh, {song}. {why}"],
    "stop": ["Okay, music off.", "Fine. I'll hum on the inside."],
    "love": ["I knew it. We have the same taste!", "Right? I'm keeping that one close.", "Great. That's our song now."],
    "hate": ["Noted. I won't pick that one again.", "Ouch. Okay, it's off my list."],
}


class Finder(QThread):
    """Looks through the music and then does what needs all of it."""
    ready = pyqtSignal(object)
    FRESH = 300 # Seconds that the list counts as new, at most. A small library is looked through each time

    def __init__(self, library, folders, work, look=True):
        super().__init__()
        self.library, self.folders, self.work, self.look = library, folders, work, look

    def run(self):
        try:
            folders = songs.music_folders(self.folders)
            if self.look or tuple(folders) != self.library.folders or time.monotonic() - self.library.looked_at > min(self.FRESH, 60 * self.library.took):
                self.library.look(folders, self.isInterruptionRequested)
            if self.isInterruptionRequested(): return
            self.ready.emit(self.work(self.library.songs))
        except Exception as e:
            print(f"Song Error: {type(e).__name__}: {e}")
            self.ready.emit(None)


class VideoFinder(QThread):
    """Looks for a song on YouTube. Only after the user asked for that."""
    ready = pyqtSignal(str, str)

    def __init__(self, wanted):
        super().__init__()
        self.wanted = wanted

    def run(self):
        try: title, address = web_lookup.find_video(self.wanted)
        except Exception as e:
            print(f"Video Error: {type(e).__name__}: {e}")
            title = address = ""
        self.ready.emit(title, address)


class Ears(threading.Thread):
    """Asks Windows whether other programs can be heard or use the microphone. It hears no sound itself."""
    EVERY = 2

    def __init__(self):
        super().__init__(daemon=True, name="jukebox-ears")
        self.ending = threading.Event()
        self.answer = None # (when, others play, someone is in a call)

    def run(self):
        if music_sense.IS_WINDOWS: music_sense.ole32.CoInitializeEx(None, 0)
        while True:
            try: self.answer = (time.monotonic(), *self.ask())
            except OSError as e:
                print(f"Jukebox Ears Error: {e}")
                self.answer = None
            if self.ending.wait(self.EVERY): return

    @staticmethod
    def ask():
        if not music_sense.IS_WINDOWS: return False, False
        return music_sense.is_playing(), music_sense.is_recording()

    def hear(self):
        """(others play, a call), or None if that isn't known."""
        answer = self.answer
        return answer[1:] if answer and time.monotonic() - answer[0] < 10 else None


class Rhythm(threading.Thread):
    """Finds the beat of Digit's own music, so it can dance to it. music_sense.py doesn't hear Digit's own sounds.
    It reads the same file along with the player."""

    def __init__(self, path):
        super().__init__(daemon=True, name="jukebox-rhythm")
        self.path = path
        self.ending = threading.Event()
        self.at = None # (seconds into the song, time.perf_counter())
        self.music = None

    def run(self):
        try: self.follow()
        except Exception as e: print(f"Rhythm Error: {type(e).__name__}: {e}")
        self.music = None

    def follow(self):
        import av
        import numpy as np
        import beat
        finder = beat.BeatFinder()
        with av.open(self.path) as file:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=beat.RATE)
            read, pieces = 0, []
            for frame in file.decode(audio=0):
                for piece in resampler.resample(frame):
                    pieces.append(piece.to_ndarray().ravel()[:piece.samples])
                    read += piece.samples
                if sum(map(len, pieces)) < 0.1 * beat.RATE: continue
                while not self.ending.is_set() and self.ahead(read / beat.RATE) > 0: self.ending.wait(0.05)
                if self.ending.is_set(): return
                now = time.perf_counter() + self.ahead(read / beat.RATE) # When the end of this piece is heard
                if finder.feed(np.concatenate(pieces).astype(np.float32), now) and finder.period:
                    self.music = music_sense.Music(finder.period, finder.beat_at, finder.sureness, finder.energy, time.perf_counter())
                pieces = []

    def ahead(self, place):
        """Seconds until the player is at this place."""
        at = self.at
        return place - at[0] - (time.perf_counter() - at[1]) if at else 1.0


class QuietPlayer(QObject):
    """Plays files inside Digit, at a volume of its own."""
    ended = pyqtSignal()
    FADE = 2.0 # Seconds
    TICK_MS = 100

    def __init__(self, parent, dances):
        super().__init__(parent)
        self.dances = dances
        self.output = QAudioOutput(self)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.output)
        self.player.mediaStatusChanged.connect(self.status)
        self.player.errorOccurred.connect(self.failed)
        self.queue, self.song = [], None
        self.level = self.share = 0.0 # share: how far it is faded in
        self.leaving = False
        self.failures = 0
        self.rhythm = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def play(self, chosen, percent):
        self.level, self.queue, self.failures = percent / 100, list(chosen), 0
        self.leaving, self.share = False, 0.0
        self.output.setVolume(0)
        self.timer.start(self.TICK_MS)
        self.next()

    def next(self):
        """The next song, or the end."""
        self.stop_rhythm()
        if not self.queue: return self.end()
        self.song = self.queue.pop(0)
        self.player.setSource(QUrl.fromLocalFile(self.song.path))
        self.player.play()
        if self.dances():
            self.rhythm = Rhythm(self.song.path)
            self.rhythm.start()

    def leave(self):
        """Fades out."""
        self.leaving = True

    def end(self):
        was_on, self.song, self.queue = self.song is not None, None, []
        self.timer.stop()
        self.stop_rhythm()
        self.player.stop()
        self.player.setSource(QUrl())
        if was_on: self.ended.emit()

    def stop_rhythm(self):
        if self.rhythm: self.rhythm.ending.set()
        self.rhythm = None

    def status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia and self.song: QTimer.singleShot(0, self.next)

    def failed(self, error, words):
        if error == QMediaPlayer.Error.NoError or not self.song: return
        print(f"Quiet Music Error: {words}")
        self.failures += 1
        if self.failures > 3: self.queue = []
        QTimer.singleShot(0, self.next)

    def tick(self):
        step = self.TICK_MS / 1000 / self.FADE
        self.share = max(0.0, self.share - step) if self.leaving else min(1.0, self.share + step)
        # QAudioOutput takes the share of the wave's height, which is also what Windows' volume mixer shows for a program
        self.output.setVolume(self.level * self.share)
        if self.leaving and self.share == 0: return self.end()
        if self.rhythm and self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.rhythm.at = self.player.position() / 1000, time.perf_counter()

    def music(self):
        return self.rhythm.music if self.rhythm and not self.leaving else None


class Jukebox(QObject):
    TICK_MS = 1000
    ABOUT_SECONDS = 900 # How long "this song" can mean the last one
    LEAVE_ME = 3600 # Seconds without unasked music after "stop"
    THERE = 600 # Digit doesn't play for an empty chair

    def __init__(self, pet, save_json, start_thread):
        super().__init__(pet)
        self.pet, self.start_thread = pet, start_thread
        self.library = songs.Library(save_json, FOLDER / "song_list.json")
        self.taste = songs.Taste(save_json, FOLDER / "song_taste.json")
        self.own = None # QuietPlayer, once it is needed
        self.ears = None
        self.worker = self.video = None
        self.last, self.last_at, self.last_was_own = None, -1e9, False # The song that came up last. last_was_own: Digit's choice
        self.last_list = []
        self.offer, self.said_last = "", "" # What Digit offered to look for on YouTube, and the message with that
        self.offers_song = None # The songs that Digit offered to play instead
        self.meant = "" # A song that was asked for but isn't here. "Play it" means this one, until another song comes up
        self.by_itself = False
        self.danced = None # The song that this dance was counted for
        self.others_since = None
        self.leave_until = 0.0
        self.next_at = time.monotonic() + random.uniform(120, 600)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(self.TICK_MS)

    @property
    def chat(self): return self.pet.chat_bubble

    @property
    def is_playing(self):
        return bool(self.own and self.own.song and not self.own.leaving)

    def percent(self):
        return max(1, min(100, int(self.pet.config.get("own_music_volume", QUIET))))

    def shut_down(self):
        self.timer.stop()
        if self.own: self.own.end()
        if self.ears: self.ears.ending.set()
        for worker in (self.worker, self.video):
            if worker and worker.isRunning():
                worker.requestInterruption()
                worker.wait(3000)

    # --- The user says something ---

    def understands(self, text, pet_name="Digit"):
        """Whether a message is a request for this module. Changes nothing."""
        return songs.understand(text, pet_name) is not None

    def answer(self, text):
        """Handles a message if it is about songs. Returns whether it was."""
        history, name = self.chat.chat_history, self.pet.config.get("pet_name", "Digit")
        offer, self.offer = self.offer, ""
        ready, self.offers_song = self.offers_song, None
        if (offer or ready) and history and history[-1]["content"] == self.said_last:
            answer = songs.answer_to_offer(text, offer or "", name)
            if answer == "no":
                self.hear(text)
                self.reply("Okay, no detective work today." if offer else "Okay, maybe later.", "relaxed")
                return True
            if answer and ready and answer[1]:
                self.hear(text)
                self.say = self.reply
                self.play(ready, songs.Request("play"), f"{ready[0].name}, coming up!", False)
                return True
            if answer and offer:
                self.hear(text)
                self.say = self.reply
                if answer[1]: self.look_online(answer[0])
                else: self.do(songs.Request("play", what=answer[0])) # More about the song, but no yes yet
                return True
        about_song = bool(self.last or self.meant) and time.monotonic() - self.last_at < self.ABOUT_SECONDS
        request = songs.understand(text, name, self.is_playing, about_song, maybes=True)
        if request and request.kind in ("play", "know") and not request.site: # "Let's play hangman" is for the games
            game = games.find_request(text, name)
            if game and not game.startswith("unknown:") and (request.maybe or game != "menu"): return False
        corrects = offer and history and history[-1]["content"] == self.said_last and request and request.kind == "know" and len(request.what.split()) < 6 # "I mean West End", right after the offer
        if request and request.maybe and not corrects and not songs.find(self.library.songs, request.what): return False
        if request and not self.last and request.kind in ("what", "love", "hate", "why") and not self.is_playing: return False
        if not request: return False
        self.hear(text)
        self.do(request)
        return True

    def hear(self, text):
        self.chat.tidier.forget() # A "yes" isn't about its plan anymore
        self.chat.games.offer = self.chat.core_chat.pending = None
        self.chat.chat_history.append({"role": "user", "content": text, "local": True})

    def reply(self, text, emotion="happy", shown=""):
        if shown: self.chat.append_message("ai", shown)
        self.chat.show_reply(text, emotion)
        self.chat.chat_history[-1]["local"] = True # Names of songs stay on this computer
        self.said_last = self.chat.chat_history[-1]["content"]

    def do(self, request, tell=None):
        """tell: gets the words instead of the chat, for a step in a trick."""
        self.say = tell or self.reply
        kind, name = request.kind, self.pet.config.get("pet_name", "Digit")
        if kind == "stop":
            self.stop()
            self.say(random.choice(LINES["stop"]), "relaxed")
        elif kind == "next": self.skip()
        elif kind in ("auto on", "auto off"): self.switch(kind == "auto on")
        elif kind == "volume": self.change_volume(request)
        elif kind == "what": self.say(self.describe_last(), "happy")
        elif kind in ("love", "hate"): self.judged(kind == "love")
        elif kind == "why": self.say(self.taste.why(self.last), "happy")
        elif kind == "site":
            site = tricks.find_site(request.what)
            if site and webbrowser.open(site[1]): self.say(f"Opening {site[0]} in your browser!", "happy")
            else: self.say(f"I don't know a website called \"{request.what}\". Give me its address, like example.com.", "neutral")
        elif kind == "again" and self.meant: self.do(songs.Request("play", what=self.meant, quietly=request.quietly, percent=request.percent, site=request.site), tell)
        elif kind == "again" and request.site: self.look_online(self.named(self.last), request.site)
        elif kind == "again": self.play([self.last], request, f"{self.last.name}, once more!", self.last_was_own)
        elif request.site:
            if kind in ("pick", "mix", "own favorite", "own favorites", "user's favorites"):
                famous = songs.FAMOUS[self.taste.famous()]
                self.look_online(f"{famous[0]} {famous[1]}", request.site)
            elif request.what: self.look_online(request.what, request.site)
            elif self.meant or self.last: self.look_online(self.meant or self.named(self.last), request.site)
            else: self.say("Which song? Say \"play\", its name and \"on YouTube\".", "neutral")
        else: self.with_songs(lambda all_songs: self.choose(all_songs, request, name), lambda result: self.present(result, request))

    @staticmethod
    def named(song):
        return f"{song.title} by {song.artist}" if song.artist else song.title

    def with_songs(self, work, then, look=False):
        if self.worker and self.worker.isRunning():
            self.say("Hold on, I'm still looking through your music.", "neutral")
            return
        self.pet.set_sprite("thinking")
        self.worker = self.chat.ai_thread = Finder(self.library, self.pet.config.get("music_folders", []), work, look) # Counts as thinking, so Open Mic waits
        self.worker.ready.connect(then)
        self.start_thread(self.worker)

    def choose(self, all_songs, request, me):
        """In the thread. Returns (what to play, words, emotion, the song it is about, whether Digit chose, what to offer online, a list to show)."""
        kind, taste = request.kind, self.taste
        pick = lambda key, song, n=0: random.choice(LINES[key]).format(song=song.name, why=taste.why(song), me=me, n=n)
        nothing = [], "", "neutral", None, False, "", ""
        quoted = lambda some: ", ".join('"' + s.title + '"' for s in some)
        if kind == "list":
            if not all_songs: return *nothing[:1], self.no_music(), "sad", *nothing[3:]
            others = sorted((s for s in {s.id: s for s in all_songs}.values() if s is not self.last), key=lambda s: (songs.key(s.artist) or "~", songs.key(s.title))) or all_songs
            shown = "\n".join(f"• {s.title}{' – ' + s.artist if s.artist else ''}" for s in others[:40]) + (f"\n...and {len(others) - 40:,} more" if len(others) > 40 else "")
            few = random.sample(others, min(3, len(others)))
            return [], f"{len(others):,} more: {quoted(few)}{' and so on' if len(others) > 3 else ''}. Which one?", "happy", None, False, "", shown
        if kind == "know":
            found = songs.find(all_songs, request.what)
            if not found: return [], f"I don't have \"{request.what}\" here. Want me to look on YouTube?", "neutral", None, False, request.what, ""
            song, count = found.songs[0], len(found.songs)
            if count == 1: words = f"Yes, I have {song.name}. Want me to play it?"
            else: words = f"Yes, {count} songs: {quoted(found.songs[:3])}{' and more' if count > 3 else ''}. Want me to play them?"
            self.offers_song = found.songs
            return [], words, "happy", song, False, "", ""
        if kind == "play":
            found = songs.find(all_songs, request.what, request.only)
            wanted = re.sub(r"\s+", " ", request.what)
            if not found:
                words = f"I can't find \"{wanted}\" in your music." if all_songs else f"I don't see any music on this computer, so no \"{wanted}\"."
                return [], f"{words} Want me to look on YouTube?", "neutral", None, False, wanted, ""
            song = found.songs[0]
            if found.kind == "song": words = pick("liked" if taste.lived.get(song.id, {}).get("loved", 0) >= 0 and taste.score(song) > 0.75 else "song", song)
            elif found.kind == "album": words = f"The album \"{found.name}\", from the top!"
            elif found.kind == "artist": words = f"{len(found.songs)} songs by {found.name}. First up: \"{song.title}\"." if len(found.songs) > 1 else f"{song.name}. That's the only one you have."
            else: words = f"Some {found.name} music, coming up. We start with {song.name}."
            return found.songs, words, "happy", song, False, "", ""
        if kind == "user's favorites":
            chosen = songs.mix(taste.loved_by_user(all_songs))
            if not chosen: return *nothing[:1], "I don't know them yet. When I play something good, say \"I love this song\", and I'll remember.", *nothing[2:]
            return chosen, f"Your favorites! First up: {chosen[0].name}.", "happy", chosen[0], False, "", ""
        if kind == "how many":
            if not all_songs: return *nothing[:1], self.no_music(), "sad", *nothing[3:]
            counts = {}
            for s in all_songs:
                if s.artist: counts.setdefault(songs.key(s.artist), []).append(s.artist)
            top = [names[0] for names in sorted(counts.values(), key=len, reverse=True)[:3]]
            by = f" Mostly {top[0]}, {top[1]} and {top[2]}." if len(top) == 3 and len(counts[songs.key(top[2])]) > 1 else ""
            return [], f"I found {len(all_songs):,} song{'' if len(all_songs) == 1 else 's'} on this computer.{by}", "happy", None, False, "", ""

        favorite, before = taste.choose_favorite(all_songs)
        if not favorite: # Digit has a taste even without any music
            title, artist, line = songs.FAMOUS[taste.famous()]
            if kind == "favorite": return [], f"{artist}! {line}" if request.only else f"\"{title}\" by {artist}. {line}", "happy", None, False, "", ""
            if kind == "taste": return [], f"Anything with robots, machines or a good beat. Right now, it's \"{title}\" by {artist}. {line}", "happy", None, False, "", ""
            return [], f"{self.no_music()} I'd play \"{title}\" by {artist}. Want me to look on YouTube?", "neutral", None, False, f"{title} {artist}", ""
        if kind == "favorite":
            if request.only and favorite.artist: return [], f"{favorite.artist}, because of \"{favorite.title}\". {taste.why(favorite)}", "happy", favorite, True, "", ""
            old = f"It used to be \"{before['title']}\", but tastes change. Now it's" if before else "It's"
            return [], f"{old} {favorite.name}. {taste.why(favorite)}", "happy", favorite, True, "", ""
        if kind == "taste":
            best = [favorite] + [s for s in taste.favorites(all_songs, 6) if s.id != favorite.id][:4]
            shown = "My favorites:\n" + "\n".join(f"{i}. {s.title}{' – ' + s.artist if s.artist else ''}" for i, s in enumerate(best, 1))
            return [], f"Anything with robots, machines or a good beat. Of your songs, my number one is {favorite.name}. Say \"play your favorites\" and I'll prove it.", "happy", favorite, True, "", shown
        if kind == "own favorite": return [favorite], f"My favorite! {favorite.name}. {taste.why(favorite)}", "happy", favorite, True, "", ""
        if kind == "own favorites":
            chosen = songs.mix(taste.favorites(all_songs))
            return chosen, pick("mix", chosen[0], len(chosen)), "happy", chosen[0], True, "", ""
        chosen = taste.pick(all_songs, 1 if kind == "pick" else songs.MIX)
        if not chosen: return *nothing[:1], "You turned down every song you have! Tell me one to play.", "surprised", *nothing[3:]
        return chosen, pick("pick" if kind == "pick" or len(chosen) == 1 else "mix", chosen[0], len(chosen)), "happy", chosen[0], True, "", ""

    @staticmethod
    def no_music():
        return "I don't see any music in your music folder. If it is somewhere else, add that folder in Settings, under Music."

    def present(self, result, request):
        if result is None: return self.say("Something went wrong while I looked through your music. Try again?", "sad")
        chosen, words, emotion, about, is_own, offer, shown = result
        if chosen: return self.play(chosen, request, words, is_own)
        if about: self.remember(about, is_own)
        self.offer = offer
        if offer: self.meant, self.last_at = offer, time.monotonic()
        if shown and self.say == self.reply: self.reply(words, emotion, shown)
        else: self.say(words, emotion)

    def remember(self, song, is_own):
        self.last, self.last_at, self.last_was_own, self.meant = song, time.monotonic(), is_own, ""

    def play(self, chosen, request, words, is_own):
        """Opens the songs in the user's player, or plays them here if they should be quiet."""
        if request.quietly:
            if not self.start_own(chosen, request.percent or self.percent()): return self.say("I can't play music by myself on this computer. Something is missing.", "sad")
        else:
            try: self.open_in_player(chosen)
            except app_control.AppError as e: return self.say(str(e), "sad")
            except OSError as e:
                print(f"Player Error: {e}")
                return self.say("I found it, but your player didn't start. Check \"media player\" in Settings > Apps.", "sad")
            if self.own: self.own.leave() # Not two songs at once
        self.by_itself = False
        self.remember(chosen[0], is_own)
        self.last_list = [s.id for s in chosen]
        if is_own: self.taste.note(chosen[0], picked=time.time())
        self.say(words, "happy")

    def open_in_player(self, chosen):
        try: command = app_control.find_command(self.pet.config["apps_map"], "media player")
        except app_control.AppError: command = "wmplayer" if app_control.IS_WINDOWS else "xdg-open"
        program, args = app_control.split_command(command)
        is_wmp = re.sub(r"\.exe$", "", re.split(r"[\\/]", program)[-1].lower()) == "wmplayer"
        file = chosen[0].path if len(chosen) == 1 else self.write_playlist(chosen, is_wmp)
        if app_control.IS_WINDOWS:
            if program.endswith(":"): os.startfile(file) # A link can't take a file, so Windows' default player gets it
            else: os.startfile(program, "open", f"{args} /prefetch:6 /Open \"{file}\"".strip() if is_wmp else f"{args} \"{file}\"".strip(), os.path.expanduser("~"))
        else:
            import subprocess
            subprocess.Popen([program, *args, file], start_new_session=True)

    @staticmethod
    def write_playlist(chosen, is_wmp):
        """Always the same file, so they don't pile up. Windows Media Player reads other letters only from its own kind."""
        if is_wmp:
            path = Path(tempfile.gettempdir()) / "Digit's songs.wpl"
            media = "".join(f"<media src=\"{escape(s.path)}\"/>" for s in chosen)
            path.write_text(f"<?wpl version=\"1.0\"?>\r\n<smil><head><title>Digit's songs</title></head><body><seq>{media}</seq></body></smil>", encoding="utf-8")
        else:
            path = Path(tempfile.gettempdir()) / "Digit's songs.m3u8"
            path.write_text("#EXTM3U\n" + "\n".join(s.path for s in chosen), encoding="utf-8")
        return str(path)

    def describe_last(self):
        song = self.own.song if self.is_playing else self.last
        if not self.is_playing and len(self.last_list) > 1 and self.last and self.last.id == self.last_list[0]:
            return f"I started with {song.name}. Your player knows which one it is at now."
        return f"That's {song.name}." + (f" {self.taste.why(song)}" if self.last_was_own else "")

    def judged(self, loved):
        song = self.own.song if self.is_playing else self.last
        self.taste.note(song, loved=1.0 if loved else -1.0)
        if loved and self.last_was_own: self.pet.core.diary.note("song", f"You loved \"{song.title}\", a song I picked.")
        self.say(random.choice(LINES["love" if loved else "hate"]), "happy" if loved else "sad")
        if not loved and self.is_playing: self.own.next()

    # --- Online ---

    def look_online(self, wanted, site="youtube"):
        """The user asked for this, or said yes."""
        if site == "spotify":
            webbrowser.open(f"https://open.spotify.com/search/{urllib.parse.quote(wanted, safe='')}")
            return self.say(f"Here's what Spotify has for \"{wanted}\". Pick one there.", "happy")
        if self.video and self.video.isRunning(): return self.say("I'm still looking for the last one!", "neutral")
        self.pet.set_sprite("thinking")
        self.video = self.chat.ai_thread = VideoFinder(wanted)
        self.video.ready.connect(lambda title, address: self.show_video(wanted, title, address))
        self.start_thread(self.video)

    def show_video(self, wanted, title, address):
        if self.own: self.own.leave()
        self.meant, self.last_at = wanted, time.monotonic()
        if address:
            webbrowser.open(address)
            return self.say(f"Found it: \"{title}\". If it stays silent, press play. Browsers like to be asked.", "happy")
        webbrowser.open(f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(wanted)}")
        self.say(f"Here's what YouTube has for \"{wanted}\". Pick the best one!", "happy")

    # --- Digit's own quiet music ---

    def start_own(self, chosen, percent):
        if not QMediaPlayer: return False
        if not self.own:
            self.own = QuietPlayer(self, lambda: self.pet.dancer.how_often() > 0)
            self.own.ended.connect(self.own_ended)
        self.others_since = None
        self.own.play([s for s in chosen if s.is_here] or chosen, percent)
        return True

    def stop(self):
        self.leave_until = time.monotonic() + self.LEAVE_ME
        if self.own: self.own.leave()

    def skip(self):
        if self.by_itself and not self.own.queue: self.own.queue = self.taste.pick(self.library.songs)
        if not self.own.queue:
            self.stop()
            return self.say("That was the last one.", "neutral")
        self.own.next()
        self.remember(self.own.song, self.last_was_own)
        self.say(f"Next: {self.own.song.name}.", "happy")

    def own_ended(self):
        self.by_itself = False
        self.plan_next()

    def plan_next(self):
        """When Digit may feel like music again. Chance, not a schedule."""
        minutes = HOW_OFTEN.get(self.pet.config.get("own_music_often"), HOW_OFTEN[DEFAULT_HOW_OFTEN])
        self.next_at = time.monotonic() + 60 * max(minutes / 6, random.expovariate(1 / minutes))

    def switch(self, on):
        self.set("own_music", on)
        if not on:
            if self.by_itself: self.own.leave()
            return self.say("Okay. I only play music when you ask.", "neutral")
        self.leave_until, self.next_at = 0.0, time.monotonic() + random.uniform(60, 300)
        self.say(f"Yes! When I feel like it, I'll put on one of my favorites, very quietly, at {self.percent()}%. Say \"stop the music\" any time.", "excited")

    def change_volume(self, request):
        now = self.percent()
        step = 1 if now < 5 else 5 if now < 40 else 10
        percent = max(1, min(100, request.percent or (now + step if request.what == "up" else now - step if request.what == "down" else now)))
        self.set("own_music_volume", percent)
        if self.own: self.own.level = percent / 100
        self.say(f"My own music is at {percent}% now.", "neutral")

    def set(self, name, value):
        self.pet.config[name] = value
        self.pet.save_config()

    def apply(self):
        """After a change in Settings."""
        wants = bool(self.pet.config.get("own_music")) and QMediaPlayer is not None
        if self.own and self.is_playing:
            if self.by_itself: self.own.level = self.percent() / 100
            if self.by_itself and not wants: self.own.leave()
        if wants and self.next_at - time.monotonic() > 600: self.next_at = time.monotonic() + random.uniform(60, 600)

    def rhythm(self):
        """For dancing.py: the beat of Digit's own music."""
        return self.own.music() if self.own else None

    def in_the_way(self):
        """What keeps Digit's own music off, whoever started it."""
        return self.pet.config.get("muted") or self.pet.is_sleeping or typing_sense.is_full_screen()

    def tick(self):
        pet, now = self.pet, time.monotonic()
        wants = bool(pet.config.get("own_music")) and QMediaPlayer is not None and now > self.leave_until and now > self.next_at - 15
        if self.is_playing or wants:
            if not self.ears:
                self.ears = Ears()
                self.ears.start()
        elif self.ears:
            self.ears.ending.set()
            self.ears = None
        if self.is_playing: return self.watch(now)
        self.count_dance()
        if not wants or now < self.next_at: return
        if self.in_the_way() or pet.is_busy() or pet.focus.is_active or time.time() - pet.last_activity_time > self.THERE or self.worker and self.worker.isRunning():
            self.next_at = now + random.uniform(20, 90) # Some other time
            return
        heard = self.ears.hear()
        if heard is None and self.ears.answer is None and now - self.next_at < 10: return # It is still asking
        if heard is None or any(heard):
            self.next_at = now + random.uniform(60, 300)
            return
        self.plan_next() # In case there is nothing to play
        self.worker = Finder(self.library, pet.config.get("music_folders", []), lambda all_songs: self.taste.pick(all_songs, random.choice([1, 1, 2, 3])), look=False)
        self.worker.ready.connect(self.start_by_itself)
        self.start_thread(self.worker)

    def start_by_itself(self, chosen):
        heard = self.ears.hear() if self.ears else None
        if not chosen or heard is None or any(heard) or self.is_playing or self.in_the_way() or not self.pet.config.get("own_music"): return
        self.by_itself = self.start_own(chosen, self.percent())
        if not self.by_itself: return
        self.remember(self.own.song, True)
        self.last_list = []
        self.taste.note(self.own.song, picked=time.time())
        print("Jukebox: my own music, by myself")

    def watch(self, now):
        """While Digit's own music plays: other sound, a call and so on end it."""
        if self.last is not self.own.song:
            self.remember(self.own.song, self.last_was_own)
            if self.by_itself: self.taste.note(self.own.song, picked=time.time())
        self.last_at = now
        self.count_dance()
        others, call = self.ears.hear() or (False, False)
        if not others: self.others_since = None
        elif self.others_since is None: self.others_since = now
        # A "ding" is no reason to stop
        if self.in_the_way() or call or self.by_itself and self.pet.focus.is_active or self.others_since is not None and now - self.others_since > 3: self.own.leave()

    def count_dance(self):
        """Digit gets attached to songs it dances to."""
        if not self.last or not self.pet.dancer.is_active: return
        if not self.is_playing and (len(self.last_list) != 1 or time.monotonic() - self.last_at > (self.last.seconds or 180)): return # Not sure which song it is
        if self.danced == (self.last.id, self.last_at if not self.is_playing else 0): return
        self.danced = (self.last.id, self.last_at if not self.is_playing else 0)
        self.taste.note(self.last, danced=1)

    # --- The menu ---

    def fill_menu(self, menu):
        if self.is_playing: menu.addAction("⏹️ Stop my music").triggered.connect(self.stop)
        else: menu.addAction("🎵 Pick a song").triggered.connect(lambda: self.pet.assistant.ask_from_menu("pick a song"))


class JukeboxSettings(QWidget):
    def __init__(self, config):
        super().__init__()
        layout = QFormLayout(self)
        self.on = QCheckBox("Let Digit put on its favorites by itself")
        self.on.setChecked(bool(config.get("own_music", False)))
        layout.addRow("Own music:", self.on)
        self.volume = QSpinBox()
        self.volume.setRange(1, 100)
        self.volume.setSuffix(" %")
        self.volume.setValue(max(1, min(100, int(config.get("own_music_volume", QUIET)))))
        layout.addRow("Its volume:", self.volume)
        self.often = QComboBox()
        self.often.addItems(HOW_OFTEN)
        self.often.setCurrentText(config.get("own_music_often", DEFAULT_HOW_OFTEN))
        layout.addRow("How often:", self.often)
        layout.addRow("", self.hint("Very quiet, and only for Digit's own music: the computer's volume and your player stay as they are. Digit doesn't start while something else plays, "
                                    "in a call, in full-screen programs, while you focus or while it is muted. \"Stop the music\" ends it."))
        self.folders = QListWidget()
        self.folders.addItems(config.get("music_folders", []))
        self.folders.setMaximumHeight(80)
        layout.addRow("More music folders:", self.folders)
        row = QHBoxLayout()
        for title, action in (("Add a folder...", self.add), ("Remove", self.remove)):
            button = QPushButton(title)
            button.setAutoDefault(False)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addRow("", row)
        layout.addRow("", self.hint("Digit already knows Windows' music folder. Songs you ask for open in \"media player\" from the Apps tab. Try \"play\" and a song or artist, "
                                    "\"pick a song\", \"what's your favorite song?\" or \"play something quietly\"."))

    @staticmethod
    def hint(text):
        label = QLabel(text)
        label.setWordWrap(True)
        return label

    def add(self):
        folder = QFileDialog.getExistingDirectory(self, "Where is your music?")
        if folder and not self.folders.findItems(os.path.normpath(folder), Qt.MatchFlag.MatchFixedString): self.folders.addItem(os.path.normpath(folder))

    def remove(self):
        for item in self.folders.selectedItems(): self.folders.takeItem(self.folders.row(item))

    def save(self, config):
        config.update(own_music=self.on.isChecked(), own_music_volume=self.volume.value(), own_music_often=self.often.currentText(),
                      music_folders=[self.folders.item(i).text() for i in range(self.folders.count())])
