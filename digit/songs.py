"""Finds songs in the user's music folders, understands what they ask for, and knows what Digit itself likes.

jukebox.py plays them. Nothing here uses a model, the internet or the window's thread: titles are compared
as words, and Digit's taste comes from its personality, what it danced to and what the user said about songs.
Song names stay on this computer.
"""
import difflib
import functools
import hashlib
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, replace
from pathlib import Path

try:
    from tinytag import TinyTag # Reads title, artist and so on
except ImportError:
    TinyTag = None

import commands
import games

IS_WINDOWS = sys.platform == "win32"
SOUND_FILES = {".mp3", ".m4a", ".wma", ".flac", ".wav", ".ogg", ".opus", ".aac"}
MOST_SONGS = 50000
WINDOWS_OWN = {"$recycle.bin", "$windows.~bt", "$windows.~ws", "$winreagent", "$sysreset", "system volume information"} # Not every "$": there is $uicideboy$
MIX = 25 # Songs for "play some music"
SHORTEST, LONGEST = 60, 900 # Seconds. Digit doesn't pick jingles, whole concerts and broken files, which have 0
ONLY_ONLINE = 0x1000 | 0x40000 | 0x400000 # Files that Windows would have to download first


@dataclass(frozen=True)
class Song:
    path: str
    title: str
    artist: str = ""
    album: str = ""
    genre: str = ""
    track: int = 0
    seconds: float = 0.0
    is_here: bool = True # False if it is only in the cloud, as with OneDrive
    filed_under: str = "" # The artist whose folder it is in, if the song itself has none

    @property
    def name(self):
        return f"\"{self.title}\" by {self.artist}" if self.artist else f"\"{self.title}\""

    @property
    def id(self):
        """The same for two copies of a song."""
        return f"{key(self.title)}|{key(self.artist)}"


# --- The library ---

def music_folders(more=()):
    """The folders of Windows' music library, which Media Player uses too, and those from Settings."""
    found = []
    if IS_WINDOWS:
        try:
            library = ElementTree.parse(Path(os.environ["APPDATA"]) / "Microsoft/Windows/Libraries/Music.library-ms")
            found = [_known_folder(each.text) for each in library.iter() if each.tag.endswith("}url") and each.text]
        except (OSError, KeyError, ElementTree.ParseError) as e:
            print(f"Music Library Warning: {e}")
        found.append(_known_folder("knownfolder:{4BD8D571-6D19-48D3-BE97-422220080E43}"))
    else: found = [str(Path.home() / "Music")]
    folders = []
    for folder in [*found, *more]:
        if folder and os.path.isdir(folder) and not any(_is_inside(folder, other) for other in folders): folders.append(folder)
    return folders


def _is_inside(folder, other):
    try: return os.path.commonpath([os.path.normcase(folder), os.path.normcase(other)]) == os.path.normcase(os.path.normpath(other))
    except ValueError: return False # On another drive


def _known_folder(name):
    if not name.lower().startswith("knownfolder:"): return name
    import ctypes
    guid, path = (ctypes.c_ubyte * 16)(), ctypes.c_wchar_p()
    try:
        ctypes.OleDLL("ole32").CLSIDFromString(ctypes.c_wchar_p(name.split(":", 1)[1]), guid)
        ctypes.OleDLL("shell32").SHGetKnownFolderPath(guid, 0, None, ctypes.byref(path))
        return path.value
    except OSError: return ""
    finally: ctypes.windll.ole32.CoTaskMemFree(path)


def _tag(value):
    text = " ".join(str(value or "").replace("\0", " ").split())
    return "" if re.fullmatch(r"unknown(?: \w+)?|(?:audio ?)?track \d+|various artists|untitled|<.*>", text, re.IGNORECASE) else text[:200]


def clean(song):
    """Without what downloads from YouTube leave in the names: "GHOSTEMANE - Topic", "Artist - Title ***NEW***"."""
    artist = re.sub(r"\s+-\s+Topic$|(?<=\w)VEVO$", "", song.artist)
    title = re.sub(r"\s*\*{2,}.*?\*{2,}|\s*[(\[](?:official|lyrics?|audio|hd|hq|4k|music video|video|visuali[sz]er)\b[^)\]]*[)\]]", "", song.title, flags=re.IGNORECASE).strip()
    start, dash, rest = title.partition(" - ")
    if dash and rest.strip() and artist and key(start) == key(artist): title = rest.strip()
    return replace(song, title=title or song.title, artist=artist, genre="" if song.genre.lower() in ("music", "other", "genre") else song.genre)


def read_song(path, details):
    is_here = not getattr(details, "st_file_attributes", 0) & ONLY_ONLINE
    title = artist = album = genre = ""
    track, seconds = 0, 0.0
    if TinyTag and is_here:
        try:
            tags = TinyTag.get(path)
            title, artist, album, genre = _tag(tags.title), _tag(tags.artist or tags.albumartist), _tag(tags.album), _tag(tags.genre)
            seconds = float(tags.duration or 0)
            track = int(tags.track or 0)
        except Exception: pass # A broken file still has a name
    if not title:
        # "01 - Queen - Bohemian Rhapsody.mp3"
        name = re.sub(r"^\d{1,3}(?:[ ._-]+)(?=\S)", "", Path(path).stem.replace("_", " ")).strip()
        parts = [part.strip() for part in re.split(r"\s+[-–]\s+", name) if part.strip()]
        if len(parts) > 1 and (not artist or key(parts[0]) == key(artist)): artist, name = artist or parts[0], " - ".join(parts[1:])
        title = name or Path(path).stem
    return Song(path, title, artist, album, genre, track, seconds, is_here)


class Library:
    """All songs. The list is kept in a file, so that only new and changed ones have to be read."""

    def __init__(self, save_json, path):
        self.save_json, self.path = save_json, Path(path)
        self.songs, self.looked_at, self.folders = [], 0.0, ()
        self.took = 0.0 # Seconds

    def look(self, folders, is_over=lambda: False):
        """Finds what is new. Slow, so only in a thread."""
        try: known = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError): known = {}
        kept, songs, start = {}, [], time.monotonic()
        for folder in folders:
            for place, inside, files in os.walk(folder):
                inside[:] = [name for name in inside if not name.startswith(".") and name.lower() not in WINDOWS_OWN]
                for file in files:
                    if is_over() or len(songs) >= MOST_SONGS: break
                    if os.path.splitext(file)[1].lower() not in SOUND_FILES or file.startswith("."): continue
                    path = os.path.join(place, file)
                    try:
                        details = os.stat(path)
                        stamp = [round(details.st_mtime), details.st_size, getattr(details, "st_file_attributes", 0) & ONLY_ONLINE]
                        before = known.get(path)
                        song = Song(path, *before[1]) if before and before[0] == stamp else read_song(path, details)
                    except (OSError, TypeError, IndexError): continue
                    kept[path] = [stamp, [song.title, song.artist, song.album, song.genre, song.track, song.seconds, song.is_here]]
                    songs.append(clean(song))
        if is_over(): return
        self.songs, self.looked_at, self.folders = file_under(songs), time.monotonic(), tuple(folders)
        self.took = self.looked_at - start
        if kept != known:
            try:
                self.path.parent.mkdir(exist_ok=True)
                self.save_json(str(self.path), kept)
            except OSError as e: print(f"Song List Error: {e}")


# --- Finding ---

@functools.lru_cache(100000)
def key(text):
    """Words in a form that is the same however they are written."""
    text = re.sub(r"\$(?=[^\W\d])|(?<=[^\W\d])\$", "s", text) # "$uicideboy$"
    text = unicodedata.normalize("NFKD", text.lower().replace("&", " and ").replace("’", "'"))
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("'", "")
    return " ".join(re.findall(r"[^\W_]+", text))


@functools.lru_cache(100000)
def short(title):
    """A title without "(feat. ...)", "(Remastered 2011)" and the like."""
    title = re.sub(r"\s*[(\[][^)\]]*[)\]]|\s+-\s+(?:(?:\d{4} )?(?:digital )?remaster(?:ed)?|live|single|radio|mono|stereo).*|\s+(?:feat|ft|featuring)\.?\s.*", "", title, flags=re.IGNORECASE)
    return key(title)


GUESTS = re.compile(r"[(\[\s](?:feat|ft|featuring|with)\.?\s+([^)\]]+)", re.IGNORECASE)


@functools.lru_cache(100000)
def artists(song):
    """The keys of everyone in a song: the artist, and the guests in "Seppuku (feat. $uicideboy$ & Jgrxxn)"."""
    names = [song.artist, song.filed_under, *(re.split(r"\s+x\s+", song.artist, flags=re.IGNORECASE) if " x " in song.artist.lower() else ())]
    for text in (song.artist, song.title):
        for guests in GUESTS.findall(text): names += [guests, *re.split(r"\s*(?:,|&|\band\b|\bx\b)\s*", guests)]
    return tuple(dict.fromkeys(k for k in map(key, names) if k))


def file_under(songs):
    """A song that doesn't say who made it, but lies in a folder with the name of an artist, counts as theirs."""
    known = {key(name): name for s in songs if s.artist for name in (s.artist, *re.split(r"\s+x\s+", s.artist, flags=re.IGNORECASE))}
    def owner(song):
        return next((known[k] for part in reversed(Path(song.path).parts[:-1]) if (k := key(part)) in known), "")
    return [s if s.artist else replace(s, filed_under=owner(s)) for s in songs]


OTHER_VERSION = re.compile(r"\b(?:live|remix|karaoke|instrumental|cover|demo|acoustic|edit|commentary|mix)\b", re.IGNORECASE)


def alike(wanted, name):
    """How well two keys fit, from 0 to 1. Spoken and mistyped names fit too."""
    if not wanted or not name: return 0.0
    if wanted == name: return 1.0
    one, two = wanted.replace(" ", ""), name.replace(" ", "")
    if one == two: return 0.99
    if len(one) < 4: return 0.0 # Too short to guess
    if wanted.removeprefix("the ") == name.removeprefix("the "): return 0.98
    best = 0.0
    words, others = wanted.split(), name.split()
    if f" {wanted} " in f" {name} ": best = 0.80 + 0.15 * len(one) / len(two)
    elif len(words) > 1 and set(words) <= set(others): best = 0.78 + 0.1 * len(one) / len(two)
    if abs(len(one) - len(two)) <= 0.35 * max(len(one), len(two)):
        match = difflib.SequenceMatcher(None, one, two, autojunk=False)
        if match.real_quick_ratio() > 0.8 and match.quick_ratio() > 0.8: best = max(best, 0.96 * match.ratio() if match.ratio() > 0.8 else 0)
    return best


@dataclass
class Found:
    kind: str # "song", "artist", "album", "genre" or "mood"
    name: str
    songs: list


ENOUGH = 0.8
MOODS = [
    (r"calm(?:ing)?|chill(?:ed|ing)?|relax(?:ed|ing)?|quiet|soft|slow|sleepy|peaceful|mellow|gentle|cozy|study|focus", r"ambient|chill|lo-?fi|classical|acoustic|new age|lounge|jazz|instrumental|easy|soul|folk|downtempo|piano"),
    (r"loud|heavy|hard|angry|wild|energetic|upbeat|fast|workout|gym|party|pumped|hype", r"metal|punk|hard ?rock|hardcore|edm|electro\w*|house|techno|dance|trance|dubstep|drum|industrial|disco|funk"),
]


def find(songs, wanted, only="", rng=random):
    """The songs that fit best, or None. only: "song", "artist" or "album", if the user said so."""
    wanted = " ".join(wanted.split()).strip(" ,.!?\"“”")
    parts = [(wanted, "")]
    if only != "artist":
        parts = [(m[1], m[2]) for by in re.finditer(r"\s+(?:by|from)\s+", wanted, re.IGNORECASE) if (m := (None, wanted[:by.start()], wanted[by.end():]))] + parts
    options = []
    for what, by in parts:
        options += _fits(songs, what, by, only, rng)
        if by and options: break
    return max(options, key=lambda option: option[0])[1] if options else None


def _fits(songs, what, by, only, rng):
    what, by, found = key(what), key(by), []
    if by:
        people = {name: alike(by, name) for name in {name for s in songs for name in artists(s)}}
        albums = {name: alike(by, name) for name in {key(s.album) for s in songs}}
        songs = [s for s in songs if max([albums[key(s.album)], *(people[name] for name in artists(s))]) >= ENOUGH]
        if not songs: return []
        if re.fullmatch(r"(?:something|anything|music|stuff|(?:(?:a|some|any|random|good|the|all) )*(?:songs?|tunes?|tracks?|hits?|music))", what):
            return [(1.0, _of_artist(songs, rng))]
    if not only or only == "song":
        best, scores = 0.0, []
        for s in songs:
            title, plain = key(s.title), short(s.title)
            score = max(alike(what, title), alike(what, plain))
            if not by and s.artist and score < 0.97: # "Thunderstruck AC/DC"
                artist = key(s.artist)
                score = max(score, 0.99 * max(alike(what, f"{plain} {artist}"), alike(what, f"{artist} {plain}")) if len(what) > len(plain) else 0)
            if score < ENOUGH: continue
            other = OTHER_VERSION.search(s.title)
            if other and not re.search(rf"\b{other[0].lower()}\b", what): score -= 0.02
            scores.append((score - (0 if s.is_here else 0.005), s))
            best = max(best, scores[-1][0])
        if scores: found.append((best + (0.005 if only else 0), Found("song", "", [next(s for score, s in scores if score == best)])))
    for kind in ("artist", "album"):
        if only and only != kind or by and kind == "artist": continue
        keys = artists if kind == "artist" else lambda s: (key(s.album),)
        names = {name for s in songs for name in keys(s)}
        scores = {name: alike(what, name) for name in names if name}
        # "Jay-Z" also finds "Jay-Z feat. Alicia Keys"
        fits = {name for name, score in scores.items() if score >= ENOUGH}
        if not fits: continue
        best = max(scores[name] for name in fits)
        fits = {name for name in fits if scores[name] > best - (0.2 if kind == "artist" else 0.001)}
        if only == "song": continue
        chosen = [s for s in songs if fits & set(keys(s))]
        if kind == "artist": found.append((best + 0.002, _of_artist(chosen, rng, next((s.artist for s in chosen if scores.get(key(s.artist)) == best), what))))
        else:
            chosen.sort(key=lambda s: (key(s.album), os.path.dirname(s.path), s.track, s.path))
            found.append((best - 0.003, Found("album", chosen[0].album, chosen[:100])))
    if not only and not by:
        genre = re.sub(r"^(?:some|any|a bit of|something|good) | (?:music|songs?|tunes?|tracks?|stuff)$", "", what)
        chosen = [s for s in songs if s.genre and re.search(rf"\b{re.escape(genre)}\b", key(s.genre))] if genre else []
        if chosen: found.append((0.97 if genre != what else 0.96, Found("genre", genre, mix(chosen, rng))))
        else:
            for words, genres in MOODS:
                if re.fullmatch(rf"(?:{words})", genre):
                    chosen = [s for s in songs if re.search(rf"\b(?:{genres})\b", s.genre, re.IGNORECASE)]
                    if chosen: found.append((0.9, Found("mood", genre, mix(chosen, rng))))
    return found


def _of_artist(songs, rng, name=""):
    return Found("artist", name or songs[0].artist, mix(songs, rng, 50))


def mix(songs, rng=random, most=MIX):
    """A shuffled choice without the same song twice."""
    songs = list({s.id: s for s in sorted(songs, key=lambda s: s.is_here)}.values())
    return rng.sample(songs, min(most, len(songs)))


# --- Digit's own taste ---

GENRES = [ # (what, how much, what Digit says about it)
    (r"electro\w*|techno|house|trance|synth\w*|edm|idm|breakbeat|dubstep|industrial|drum (?:and|n) bass", 0.55, "It sounds like my motherboard humming."),
    (r"chiptune|8-?bit|game|video ?game", 0.55, "It's basically folk music where I come from."),
    (r"disco|funk|dance|new wave", 0.45, "My feet start without me."),
    (r"heavy metal|metal", 0.4, "Heavy metal. That's family."),
    (r"soundtrack|score|sci-?fi", 0.3, "It makes walking on a taskbar feel epic."),
    (r"rock|punk|alternative|indie|grunge", 0.25, "It has guitars, and guitars have cables. I respect that."),
    (r"hip.?hop|rap|r ?and ?b|soul", 0.22, "The timing is so exact, it could be a robot."),
    (r"pop", 0.2, "It got stuck in my memory, and I can't free it."),
    (r"jazz|blues|swing|reggae|latin", 0.15, "I can't predict a single note. It's thrilling."),
    (r"classical|baroque|opera|ambient|new age", 0.12, "It lowers my fan speed."),
    (r"country|folk", 0.05, "No robots in it, but a lot of trucks. Close enough."),
]
WORDS = [
    (r"robot\w*|roboto|android|cyborg|automaton|droid", 0.5, "It's about my people."),
    (r"machine\w*|mechanical|motor\w*|engine|steel|iron|metal|chrome", 0.3, "Any song with a machine in it has my vote."),
    (r"computer\w*|digital|digit|cyber\w*|binary|electric\w*|electro\w*|battery|power|wires?|circuit\w*|laser\w*|neon|pixel\w*|internet|technolog\w*", 0.3, "I feel seen."),
    (r"space\w*|star\w*|moon\w*|rocket\w*|cosmic|galaxy|planet\w*|satellite|alien\w*|mars", 0.22, "It makes my boot jets itch."),
    (r"blue", 0.12, "It has my eye color in it."),
]
ARTISTS = (r"daft punk|kraftwerk|gorillaz|justice|chemical brothers|the prodigy|devo|gary numan|electric light orchestra|deadmau5|squarepusher|"
           r"jean michel jarre|vangelis|styx|muse|perturbator|carpenter brut|aphex twin|new order|depeche mode|pet shop boys")
ARTIST_LINE = "They get robots. Or they are robots. I haven't ruled it out."
OWN_LINES = ["I can't explain it. Something in my circuits just says yes.", "I tried not to like it. My foot disagreed.", "It's the one I hum while you're not looking."]
NOT_MUSIC = re.compile(r"audio ?book|podcast|speech|spoken|comedy|hörbuch|voice memo|recording|lecture|sound effects?|ringtone", re.IGNORECASE)

# What Digit likes when nothing on the computer is its taste. All of these exist
FAMOUS = [
    ("Mr. Roboto", "Styx", "Finally, a song that says thank you to a robot."),
    ("Harder, Better, Faster, Stronger", "Daft Punk", "That's also my update plan."),
    ("The Robots", "Kraftwerk", "It's a documentary, really."),
    ("Intergalactic", "Beastie Boys", "A giant robot dances in the video. Goals."),
    ("Mr. Blue Sky", "Electric Light Orchestra", "It charges my battery to a hundred."),
    ("Technologic", "Daft Punk", "It's a to-do list with a beat."),
]


class Taste:
    """What Digit likes. Its favorites are its own, and they shift with what the two of them live through."""
    MOST = 3000

    def __init__(self, save_json, path):
        self.save_json, self.path = save_json, Path(path)
        self.seed = random.randrange(10 ** 9) # So each Digit has its own quirks
        self.favorite = None # {"id", "title", "artist"}
        self.lived = {} # Song id: {"danced", "loved", "picked"}. loved is from -1 to 1, what the user said
        try:
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            self.seed = int(saved["seed"])
            favorite = saved.get("favorite")
            if isinstance(favorite, dict) and all(isinstance(favorite.get(name), str) for name in ("id", "title", "artist")): self.favorite = favorite
            if self.favorite: self.favorite = {**self.favorite, "id": self.favorite["id"].removesuffix(" topic"), "artist": self.favorite["artist"].removesuffix(" - Topic")}
            self.lived = {str(id).removesuffix(" topic"): {name: float(each.get(name, 0)) for name in ("danced", "loved", "picked")} for id, each in saved["lived"].items()}
        except FileNotFoundError: pass
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Song Taste Load Error: {e}")
            try: os.replace(self.path, f"{self.path}.broken")
            except OSError: pass

    def save(self):
        if len(self.lived) > self.MOST:
            newest = sorted(self.lived, key=lambda id: (abs(self.lived[id]["loved"]), self.lived[id]["picked"]))[-self.MOST:]
            self.lived = {id: self.lived[id] for id in newest}
        try:
            self.path.parent.mkdir(exist_ok=True)
            self.save_json(str(self.path), {"seed": self.seed, "favorite": self.favorite, "lived": self.lived})
        except OSError as e: print(f"Song Taste Save Error: {e}")

    def note(self, song, **what):
        """danced=1 adds up; loved and picked replace."""
        lived = self.lived.setdefault(song.id, {"danced": 0.0, "loved": 0.0, "picked": 0.0})
        lived["danced"] = min(20, lived["danced"] + what.pop("danced", 0))
        lived.update(what)
        self.save()

    def _reasons(self, song):
        """[(how much, line)]"""
        reasons = [(value, line) for words, value, line in GENRES if re.search(rf"\b(?:{words})\b", song.genre.replace("&", "and"), re.IGNORECASE)][:1]
        reasons += [(value, line) for words, value, line in WORDS if re.search(rf"\b(?:{words})\b", f"{song.title} {song.artist}", re.IGNORECASE)]
        if re.search(rf"\b(?:{ARTISTS})\b", key(song.artist)): reasons.append((0.5, ARTIST_LINE))
        return reasons

    def _quirk(self, text):
        return int.from_bytes(hashlib.blake2b(f"{self.seed}|{text}".encode(), digest_size=4).digest()) / 2 ** 32

    def score(self, song):
        lived = self.lived.get(song.id, {})
        likes = sorted((value for value, _ in self._reasons(song)), reverse=True)
        return (sum(value / (i + 1) for i, value in enumerate(likes)) + 0.35 * self._quirk(song.id) + 0.15 * self._quirk(key(song.artist))
                + 0.08 * math.sqrt(lived.get("danced", 0)) + 0.3 * lived.get("loved", 0) - (0.1 if OTHER_VERSION.search(song.title) else 0))

    def why(self, song):
        lived = self.lived.get(song.id, {})
        if lived.get("loved", 0) > 0 and self._quirk("why" + song.id) < 0.6: return "You love it too, so it's kind of our song."
        if lived.get("danced", 0) >= 3: return "I've danced to it so often that I know every step."
        reasons = self._reasons(song)
        return max(reasons)[1] if reasons else OWN_LINES[int(self._quirk(song.id) * len(OWN_LINES))]

    @staticmethod
    def pickable(songs):
        return [s for s in songs if s.is_here and (SHORTEST <= s.seconds <= LONGEST or not TinyTag) and not NOT_MUSIC.search(f"{s.genre} {s.album} {s.path}")]

    def choose_favorite(self, songs):
        """Returns (the favorite song, or None without music; what it was before, if that changed)."""
        songs = self.pickable(songs)
        if not songs: return None, None
        best = max(songs, key=lambda s: (self.score(s), s.id))
        before = self.favorite
        current = next((s for s in songs if before and s.id == before["id"]), None)
        if current and self.score(best) < self.score(current) + 0.12: return current, None # Digit is loyal
        self.favorite = {"id": best.id, "title": best.title, "artist": best.artist}
        self.save()
        return best, before if before and before["id"] != best.id else None

    def favorites(self, songs, most=MIX):
        """The best ones, but not all by the same artist."""
        ranked, counts, chosen = sorted({s.id: s for s in self.pickable(songs)}.values(), key=self.score, reverse=True), {}, []
        for s in ranked:
            artist = key(s.artist)
            if artist and counts.get(artist, 0) >= 3: continue
            counts[artist] = counts.get(artist, 0) + 1
            chosen.append(s)
            if len(chosen) == most: break
        return chosen

    def pick(self, songs, count=1, rng=random):
        """What Digit feels like now: mostly what it likes, not always the same, and nothing the user can't stand."""
        now, left, chosen = time.time(), {s.id: s for s in self.pickable(songs)}, []
        weights = {}
        for id, s in left.items():
            lived = self.lived.get(id, {})
            hours = (now - lived.get("picked", 0)) / 3600
            weights[id] = 0 if lived.get("loved", 0) < 0 else math.exp(3.5 * self.score(s)) * (1 - 0.98 * 0.5 ** (max(0, hours) / 24))
        ids = [id for id in left if weights[id] > 0]
        while ids and len(chosen) < count:
            id = rng.choices(ids, [weights[id] for id in ids])[0]
            ids.remove(id)
            chosen.append(left[id])
        return chosen

    def loved_by_user(self, songs):
        return [s for s in {s.id: s for s in songs}.values() if self.lived.get(s.id, {}).get("loved", 0) > 0]

    def describe(self):
        """For the chat model."""
        if self.favorite: return f"Your favorite song is \"{self.favorite['title']}\"{' by ' + self.favorite['artist'] if self.favorite['artist'] else ''}."
        return f"Your favorite song is \"{FAMOUS[self.famous()][0]}\" by {FAMOUS[self.famous()][1]}."

    def famous(self):
        return int(self._quirk("famous") * len(FAMOUS))


# --- What the user can say ---

@dataclass
class Request:
    kind: str
    what: str = ""      # A song, an artist and so on
    only: str = ""      # "song", "artist" or "album"
    quietly: bool = False # Digit plays it itself, at the volume for its own music
    percent: int = 0
    site: str = ""      # "youtube" or "spotify"
    maybe: bool = False # Only a request if there is such a song


SONGS = r"(?:songs?|music|tunes?|tracks?)"
ANY = r"(?:(?:me|us) (?!and\b))?"
START = r"(?:(?:let's|lets|let me|i (?:want|wanna|need)(?: you)?(?: to)?|i'd like(?: you)? to|we|and|so|now|maybe|just|go ahead and|you should) )*"
PLAY = r"(?:play|start playing|put on|throw on|queue(?: up)?|hear|listen to)"
BY_ITSELF = r"(?:by yourself|on your own|yourself|whenever you (?:want|like|feel like it|wish)|when you(?: feel like it|'re bored| want| like)|without (?:me )?asking(?: me)?|automatically)"
QUIETLY = re.compile(r"[\s,]+(?:(?:very|really|super|nice and|but|and) )*(?:quietly|softly|in the background|(?:at|on) (?:a )?low volume|(?:at|on) (?P<n>\d{1,3}) ?(?:%|percent)(?: volume)?)$", re.IGNORECASE)
SITE = re.compile(r"[\s,]+(?:on|from|in|using|with) (?:(?P<youtube>you ?tube(?: music)?|the (?:internet|web)|floorp|(?:my|the) browser)|(?P<spotify>spotify))$|[\s,]+(?P<online>online)$", re.IGNORECASE)
PLAYER = re.compile(r"[\s,]+(?:on|in|with|using) (?:(?:the |my )?(?:windows )?media player|wmp)$", re.IGNORECASE)
IN_LIBRARY = r"(?: (?:in|from|on) (?:my|the) (?:music(?: folder| library)?|library|collection|computer|laptop|pc))"

STOP = re.compile(rf"(?:stop|pause|turn off|quit|kill|end|shut off|cut|enough(?: with)?|no more)(?: playing)?(?: (?:the|your|that|this|my))?(?: own)?(?: (?:{SONGS}|it|that))?|(?:be )?quiet|silence", re.IGNORECASE)
NEXT = re.compile(rf"(?:(?:play |put on |skip to )?(?:the )?(?:next|another)(?: (?:{SONGS}|one))?|skip(?: (?:it|this|that|the)(?: (?:{SONGS}|one))?)?)", re.IGNORECASE)
AUTO_OFF = re.compile(rf"(?:don't|do not|stop|never|no|quit|no more)(?: (?:ever|play|playing|putting on|put on|start|starting))*(?: (?:any|your|your own|own|some|the|more))* ?{SONGS}? {BY_ITSELF}(?: (?:anymore|again))?", re.IGNORECASE)
AUTO_ON = re.compile(rf"(?:(?:you (?:can|may|could|should)|feel free to|start) )?(?:play(?:ing)?|put(?:ting)? on)(?: (?:some|your|your own|own|quiet))* ?{SONGS} (?:(?:very |really )*(?:quietly|softly) )?{BY_ITSELF}(?: (?:very |really )*(?:quietly|softly))?", re.IGNORECASE)
VOLUME = re.compile(rf"(?:(?:set|turn|put|change|make|play) )?your(?: own)? {SONGS}(?: volume)? (?:(?:to|at|on) (?P<n>\d{{1,3}}) ?(?:%|percent)?(?: volume)?|(?P<up>up|louder)|(?P<down>down|quieter|softer|lower))(?: a (?:bit|little))?", re.IGNORECASE)
WHAT = re.compile(rf"(?:what(?:'s| is) (?:this|that|the) {SONGS}(?: (?:called|playing|now|name))*|what {SONGS} (?:is|was) (?:this|that|it|playing|on)|what(?:'s| is) (?:playing|on)(?: right)?|what are you (?:playing|listening to)|who(?:'s| is| sings| made)(?: singing)? (?:this|that)(?: {SONGS})?|what(?:'s| is) the name of (?:this|that|the) {SONGS}|name (?:of )?(?:this|that) {SONGS}|what (?:did you|are you going to) play)", re.IGNORECASE)
VERY = r"(?:(?:really|so|just|absolutely|totally|kind of|actually) )*"
IT = rf"(?:this|that)(?: (?:{SONGS}|one))?|the {SONGS}|your (?:pick|choice|taste|{SONGS}|taste in {SONGS})"
LOVE = re.compile(rf"(?:i )?{VERY}(?:love|like|enjoy|dig|adore) (?:{IT})|(?:{IT})(?:'s| is| are)? {VERY}(?:a )?(?:(?:great|good|awesome|amazing|nice|cool|fantastic|perfect|banger|bop|rocks|slaps)(?: (?:{SONGS}|one))?)|(?:great|good|nice|awesome|excellent|perfect|cool) (?:{SONGS}|pick|choice|taste|one)", re.IGNORECASE)
HATE = re.compile(rf"(?:i )?{VERY}(?:hate|dislike|don't like|do not like|can't stand) (?:{IT})|(?:{IT})(?:'s| is)? {VERY}(?:a )?(?:bad|awful|terrible|horrible|boring|annoying|sucks|stinks)(?: (?:{SONGS}|one))?|(?:bad|terrible|awful) (?:{SONGS}|pick|choice)|(?:never|don't) play (?:{IT}|it)(?: ever)?(?: again)?|not this (?:one|song)", re.IGNORECASE)
FAVORITE = re.compile(rf"(?:(?:so|and|hey) )?(?:(?:what|which|who)(?:'s| is| are|'re) your (?:(?:all[- ]time|absolute|very|own|personal|current) )*favou?rite (?:{SONGS}|bands?|artists?|singers?|musicians?)(?: (?:of all time|right now|at the moment|ever|now))?|(?:tell|show) me your favou?rite {SONGS}|do you have (?:a|any) favou?rite {SONGS}|what (?:song|tune|track) (?:do you (?:{VERY})?(?:like|love|prefer|enjoy)(?: (?:most|best|the most))?|is your favou?rite))", re.IGNORECASE)
TASTE = re.compile(rf"(?:what (?:(?:kind|type|sort|style)s? of )?{SONGS} (?:do you (?:{VERY})?(?:like|love|enjoy|listen to|prefer)|are you into)|do you (?:{VERY})?(?:like|love|enjoy|listen to) {SONGS}|what(?:'s| is) your (?:taste in {SONGS}|music taste|favou?rite (?:kind|type|genre)(?: of {SONGS})?)|(?:what|which) are your favou?rites|(?:tell|show) me (?:about )?your (?:taste in {SONGS}|favou?rites|favou?rite {SONGS} list|playlist)|your top (?:five|ten|5|10)(?: {SONGS})?)", re.IGNORECASE)
WHY = re.compile(rf"(?:but )?why(?: (?:do you (?:like|love) (?:it|that|this|that one)(?: (?:so much|{SONGS}))?|(?:that|this)(?: one| {SONGS})?|is (?:it|that) your favou?rite(?: {SONGS})?|did you (?:pick|choose|play) (?:it|that|this)(?: (?:one|{SONGS}))?))", re.IGNORECASE)
HOW_MANY = re.compile(rf"(?:(?:how (?:many|much)|what|which) {SONGS} (?:do i have|are there|can you (?:play|find|see)|have i got)(?: {IN_LIBRARY[4:-1]})?)|(?:look|search) (?:for|through) my {SONGS}(?: again)?", re.IGNORECASE)
OWN_FAVORITE = re.compile(rf"{START}{PLAY} {ANY}(?:(?P<some>one of|some of|a few of) )?your (?:(?:very )?own |absolute |all[- ]time )*(?:favou?rites?(?: {SONGS})?|{SONGS}|picks?|playlist|(?:{SONGS}|one) you (?:like|love)(?: (?:most|best))?)", re.IGNORECASE)
USERS_FAVORITES = re.compile(rf"{START}{PLAY} {ANY}(?:(?:one|some|a few|all) of )?(?:my favou?rites?(?: {SONGS})?|(?:the )?{SONGS} (?:that )?i (?:like|love)|something i (?:like|love))", re.IGNORECASE)
GOOD = r"(?:(?:a|an|some|any|good|nice|random|cool|fun|great|new|of your|other) )*"
MUSIC = rf"(?:{GOOD}{SONGS}|something|anything)(?: (?:good|nice|cool|fun|random|else|you (?:want|like|love|think i'd like)|to (?:listen to|play|hear|dance to)|for (?:me|us)))*{IN_LIBRARY}?"
PICK = re.compile(
    rf"{START}(?:(?:pick|choose|select|find|suggest|recommend)(?: out)? {ANY}(?P<a>{GOOD}{SONGS}(?: (?:for (?:me|us)|to (?:play|listen to|hear)|you (?:like|love|want)|from my (?:music|library|collection)|yourself))*)(?: and (?:then )?(?:play|start) (?:it|them))?"
    rf"|{PLAY} {ANY}(?P<b>{MUSIC})|(?:play|put on) {ANY}(?P<d>whatever (?:you (?:want|like|feel like)|{SONGS}))|you (?:pick|choose)(?: (?:a|the) {SONGS}| something)?(?: to play)?|(?:surprise me with|give me|i need|let's have) (?P<c>{GOOD}{SONGS})"
    rf"|(?:be (?:my|the) dj|dj(?: mode| time)?|you're the dj|shuffle(?: (?:all )?my (?:{SONGS}|library))?|play (?:all )?my (?:music|library|songs)))", re.IGNORECASE)
THAT = rf"(?:it|that|this|that one|this one|(?:that|this|the) {SONGS})"
REPLAY = re.compile(rf"{START}(?:{PLAY}|repeat) {ANY}{THAT}(?: (?:again|once more|one more time|then|for me|instead))*|(?:one more time|encore)", re.IGNORECASE)
FILLER = re.compile(r"^(?:(?:well|so|no|nah|yeah|yes|yep|okay|ok|hey|um|uh|oh|alright|all right|and|but|then|sure|actually|fair enough|cool|nice|come on|i said|i mean|i meant|listen)\b[\s,.!]+(?=\w))+", re.IGNORECASE)
HAVE = r"(?:have you got|do you have|you got|you have|have we got|do we have|do i have|have i got|are there|is there|can you play|do you know|you know)"
LIST = re.compile(rf"(?:what|which)(?: (?:other|more|else|kind of|all|the))* {SONGS}(?: else)? {HAVE}(?: (?:there|here|now|then|for me|on (?:here|this computer)))?|what else (?:{HAVE}|is there)(?: to (?:play|listen to))?|(?:do you have|have you got|got|are there)(?: any)? (?:other|more) {SONGS}|(?:list|show|tell|read|name)(?: me)?(?: all)?(?: of)? (?:my|the|your|our) (?:{SONGS}|(?:music|song) (?:list|library))(?: list)?|(?:what|which) {SONGS} are (?:there|on (?:here|this computer|my computer))", re.IGNORECASE)
GOT_IT = re.compile(rf"[\s,.?!]+(?:what(?:'ve| have| do)? you got|what do you have|what have you got|(?:have you )?got (?:any|anything|some|it)|do you have (?:any|anything|it|them)|you got (?:any|it))$", re.IGNORECASE)
KNOW = re.compile(rf"(?:so )?(?:{HAVE}|do you know of|ever heard(?: of)?|have you (?:ever )?heard(?: of)?|got)(?: (?:any|some|anything|something|the))*(?: (?P<clear>{SONGS}|by|from))*(?: (?:called|named|by|from))? (?P<what>.+?)(?: (?P<end>{SONGS}))?", re.IGNORECASE)
HOW_ABOUT = re.compile(rf"(?:how|what) about (?:(?:some|any|something by|anything by|a song by|the song) )?(?P<what>.+?)(?: {SONGS})?", re.IGNORECASE)
I_MEAN = re.compile(rf"(?:(?:yes|yeah|yep|no|nope|nah|well|oh|sorry|actually)[\s,.]+)*(?:i (?:mean|meant)|i'm talking about|i am talking about)[\s,]+(?!you\b|i\b|to\b|it\b|that\b)(?:the (?:song|one) )?(?P<what>.+)", re.IGNORECASE)
DETAILS = re.compile(rf"(?:(?:and |but )?(?:it's|it is|its|that's|the (?:{SONGS}|artist|band) is|it was|the one)(?: (?:a )?(?:song|one|track))? (?:(?:by|from) )?|(?:by|from) )(?P<by>.+)", re.IGNORECASE)
YES_START = re.compile(r"(?:(?:yes|yeah|yep|yup|ya|sure|ok|okay|please|go ahead|of course|absolutely|definitely|why not|sounds good|do it|go for it)\b[\s,.!]*(?:and |then )*)+", re.IGNORECASE)
LOOK = re.compile(rf"(?:(?:please|can you|could you|just|go|and|then|i want you to|you can) )*(?:(?:look|search|check|pull|bring|open|find|play|get)(?: for)? (?:{THAT}|them)(?: up)?|(?:look|open|pull|bring) up {THAT}|look|search|check)?(?: ?(?:on|from|in) (?:you ?tube|the internet|my browser|floorp)| ?online)?(?: ?(?:for me|please|then|now|and (?:play|open) {THAT}))*", re.IGNORECASE)
BROWSER = r"(?:open|launch|start|pull|bring|use|go to)(?: up)? (?:(?:my|the|a|floorp|web|internet) )*(?:browser|floorp)(?: (?:up|for me))?"
TO_SITE = re.compile(rf"(?:please |can you |could you |just |go ahead and |i want you to |i need you to )*(?:(?:{BROWSER}[\s,]*(?:(?:and|then) )*(?:(?:go|head|navigate|take me|switch)(?: over)? )?(?:to|on|at|with|open|open up)|(?:open|open up|go to|take me to|pull up|launch|bring up)) (?P<site>[\w.]+(?: ?tube| music)?)(?: (?:in|on) (?:my|the) (?:web )?browser)?)(?P<do>[\s,]*(?:(?:and|then) )*(?:open|play|put on|find|search for|search|look up|look for|pull up|bring up|start)(?: up)? (?P<what>.+?))?(?: (?:for me|there|please))*", re.IGNORECASE)
ON_YOUTUBE = re.compile(rf"(?:please |can you |could you |just |go |i want you to )*(?:(?:search|look on|check) you ?tube for (?P<a>.+)|(?:look up|look for|search for|find|search|open|open up|pull up|look) (?P<b>.+?)(?: up)? on you ?tube)(?: (?:for me|please))*", re.IGNORECASE)
SONG_WORDS = rf"(?:(?:the|a|that|this|some|any|good|all|(?:the )?(?:whole|entire|full)) )*"
CLEARLY = re.compile(rf"{START}(?:find|look for|search for|pick|choose)(?: me)? (?P<what>{SONG_WORDS}(?:(?:songs?|music|tunes?|tracks?|albums?) (?:called |named |by |from )|(?:song|album) ).+?|.+?(?={IN_LIBRARY})){IN_LIBRARY}?(?: and (?:then )?(?:play|start) (?:it|them))?", re.IGNORECASE)
GENERAL = re.compile(rf"{START}(?P<verb>{PLAY}) {ANY}(?P<what>.+)", re.IGNORECASE)
NO_SONG = re.compile(
    r"(?:then|now|already|together|too|first|something else)|(?:(?:a|an|another|the|some|one more|my|your) )*(?:hangman|trivia|charades|pictionary|pong|tetris|snake|minecraft|roblox|fortnite|uno|go fish|i spy|simon says|(?:20|twenty) questions|truth or dare|would you rather|wordle|sudoku|connect (?:4|four)|battleship|blackjack|solitaire|monopoly|word games?|games?|rounds?|match|chess|checkers|cards|poker|fetch|catch|tag|ball|dead|dumb|nice|fair|cool|along|pretend|tricks?|pranks?|jokes?|videos?|movies?|films?|shows?|episodes?|netflix|"
    r"pause|dress up|hide|seek|outside|around|sounds?|noises?|role|piano|guitar|drums|instruments?|it|that|this|them|again|with (?!or\b).*|against|next|previous|last|hooky|possum|doctor|favorites|"
    r"(?:the )?(?:music|song)|(?:desktop )?icons)\b(?!.* by )(?: (?:with|against|for|again|now|song|one|track|video|on (?:me|you|him|her|them|my|your))\b.*)?", re.IGNORECASE)
YES = re.compile(r"(?:(?:yes|yeah|yep|yup|ya|sure|ok|okay|please|do it|go ahead|go for it|look|look it up|find it|why not|of course|absolutely|definitely|sounds good|play it|let's hear it)(?:[\s,!.]+|$))+", re.IGNORECASE)
NO = re.compile(r"(?:(?:no|nope|nah|not now|no thanks|no thank you|never ?mind|don't|leave it|it's (?:ok|okay|fine)|i'm good)(?:[\s,!.]+|$))+", re.IGNORECASE)


def understand(text, pet_name="Digit", is_playing=False, about_song=False, maybes=False):
    """Returns a Request, or None if the message isn't about songs.

    is_playing: Digit itself plays music now. about_song: a song came up just before, so "I love this one" is about it.
    maybes: also returns requests that only count if there is such a song (maybe=True)."""
    said = commands._strip_politeness(" ".join(text.replace("’", "'").split()), pet_name).strip(" ,")
    # What "play me a song" sounds like to the microphone
    said = re.sub(rf"^(?:call|claim|clay|plate|pray|played|blame)(?: me)? (?=(?:a|some|another|my|your)(?: \w+)? {SONGS}\b)", "play ", said, flags=re.IGNORECASE)
    said = re.sub(r"[\s,]+(?:while i (?:work|study|cook|clean|type|play|read)|to me|right now)$", "", said, flags=re.IGNORECASE)
    if not said or len(said) > 160 or "{{" in said: return None
    match = lambda pattern: pattern.fullmatch(said)
    meant = match(I_MEAN)
    said = commands._strip_politeness(FILLER.sub("", said), pet_name) or said

    if found := match(ON_YOUTUBE):
        what = (found["a"] or found["b"]).strip(" ,\"“”")
        return Request("play", what="" if re.fullmatch(THAT, what, re.IGNORECASE) else what, site="youtube")
    if found := match(TO_SITE):
        is_browser = re.match(rf"\W*(?:\w+ )*?{BROWSER}", said, re.IGNORECASE)
        site = re.sub(r"\s", "", found["site"].lower()).removesuffix(".com").removeprefix("www.")
        if site == "youtube" and (is_browser or found["do"]):
            what = re.sub(r"\s+(?:for me|there|please)$", "", (found["what"] or "").strip(" ,\"“”"))
            if not what: return Request("site", what="youtube")
            return Request("play", what="" if re.fullmatch(THAT, what, re.IGNORECASE) else what, site="youtube")
        if is_browser and not found["do"] and site not in ("it", "that", "the", "my", "a"): return Request("site", what=found["site"])
    if not about_song and re.fullmatch(rf"{START}{PLAY} {THAT} on you ?tube(?: for me)?", said, re.IGNORECASE): return Request("play", site="youtube")
    if meant and about_song: return Request("know", what=re.sub(r"[\s,]+(?:please|for me)$", "", meant["what"]).strip(" ,\"“”"), maybe=not re.search(r"\bby\b", meant["what"], re.IGNORECASE))
    asks_what, said = GOT_IT.search(said), GOT_IT.sub("", said) or said
    if match(LIST): return Request("list")
    if not match(FAVORITE) and not (about_song and (match(WHY) or match(WHAT))):
        if (found := match(KNOW)) and not re.match(r"(?:that|what|how|who|why|where|when|if|me|my|your|you|a game|games?|chess|the way|way|no|not)\b", found["what"], re.IGNORECASE):
            clear = found["clear"] and found["clear"].lower() not in ("from",) or found["end"] or re.search(r"\bsongs? by |\bby ", said, re.IGNORECASE) and about_song
            if clear or maybes: return Request("know", what=found["what"].strip(" ,\"“”"), maybe=not clear)
        if about_song and (found := match(HOW_ABOUT)) and (asks_what or maybes) and not re.match(r"(?:you|me|no|not|that|this|it|a game|games?|we|i)\b", found["what"], re.IGNORECASE): return Request("know", what=found["what"].strip(" ,\"“”"), maybe=not asks_what)

    if match(AUTO_OFF): return Request("auto off")
    if match(AUTO_ON): return Request("auto on")
    if found := match(VOLUME): return Request("volume", what="up" if found["up"] else "down" if found["down"] else "", percent=int(found["n"] or 0))
    if is_playing:
        if match(STOP): return Request("stop")
        if match(NEXT): return Request("next")
    if match(FAVORITE): return Request("favorite", only="artist" if re.search(r"\b(?:bands?|artists?|singers?|musicians?)\b", said, re.IGNORECASE) else "")
    if match(TASTE): return Request("taste")
    if match(HOW_MANY): return Request("how many")
    if about_song or is_playing:
        if match(WHAT): return Request("what")
        if match(HATE): return Request("hate")
        if match(LOVE): return Request("love")
        if match(WHY): return Request("why")

    quietly, percent, site = False, 0, ""
    if found := QUIETLY.search(said):
        quietly, percent, said = True, min(100, int(found["n"] or 0)), said[:found.start()]
    said = PLAYER.sub("", said)
    if found := SITE.search(said):
        site, said = "spotify" if found["spotify"] else "youtube", said[:found.start()]
    request = functools.partial(Request, quietly=quietly and not site, percent=percent, site=site)

    found = match(REPLAY)
    if found: return request("again") if about_song or is_playing else None
    if not (site or quietly) and re.fullmatch(r"(?:play|start|resume|pause|stop) the (?:music|song|video)|play (?:my|the) (?:video)", said, re.IGNORECASE): return None # The play key
    found = match(OWN_FAVORITE)
    if found: return request("own favorite" if not found["some"] and re.search(r"favou?rite(?: song| track| tune)?$", said, re.IGNORECASE) else "own favorites")
    if match(USERS_FAVORITES): return request("user's favorites")
    found = match(PICK)
    if found:
        words = next((found[name] for name in "abcd" if found[name]), "")
        one = re.search(r"\b(?:song|tune|track)\b", words, re.IGNORECASE) and not re.search(r"\bsome\b", words, re.IGNORECASE)
        return request("pick" if one or not words and re.search(r"pick|choose", said, re.IGNORECASE) else "mix")

    found = match(CLEARLY)
    if not found:
        game = games.find_request(said, pet_name)
        if game and not game.startswith("unknown:"): return None
        found = match(GENERAL)
        if not found or NO_SONG.fullmatch(re.sub(r"[\s,]+(?:then|now|again|instead|together|with (?:me|you))$", "", found["what"], flags=re.IGNORECASE)) and not site: return None
        clear = re.match(rf"{SONG_WORDS}(?:songs?|music|albums?|tunes?|tracks?)\b|some\b|.+ by .+|.+ (?:music|songs?|album)$", found["what"], re.IGNORECASE)
        if found["verb"].lower() not in ("play", "start playing") and not clear and not site and not re.match(r"(?:\w+ )*?i (?:want|wanna|'d like)|i'd like", said, re.IGNORECASE): return None # "Put on your cloak"
    what = found["what"].strip(" ,\"“”")
    only = ""
    # "Let's play hangman" is about a game, unless there is a song with that name
    maybe = not site and not quietly and bool(re.match(r"(?:\w+[\s,]+){0,2}?(?:let's|lets|let us|we|(?:do you )?wan(?:na|t to)|shall we|can we)\b", said, re.IGNORECASE)) and not re.search(rf"\b(?:{SONGS}|albums?|by)\b", said, re.IGNORECASE) and not re.match(r"i ", said, re.IGNORECASE)
    if maybe and not maybes: return None
    if named := re.fullmatch(rf"{SONG_WORDS}(?P<kind>songs?|music|tunes?|tracks?|albums?)(?: (?P<how>called|named|by|from))? (?P<what>.+)", what, re.IGNORECASE):
        kind = named["kind"].lower()
        if named["how"] and named["how"].lower() in ("by", "from"): what, only = named["what"], "album" if kind.startswith("album") else "artist"
        else: what, only = named["what"], "album" if kind.startswith("album") else "song"
        if only == "album" and named["how"] and named["how"].lower() == "by": only = "artist"
    elif named := re.fullmatch(r"(?:the )?(?P<what>.+?) album", what, re.IGNORECASE): what, only = named["what"], "album"
    elif re.match(r"(?:something|anything) (?:by|from) ", what, re.IGNORECASE): what, only = re.sub(r"^\w+ \w+ ", "", what), "artist"
    elif re.match(r"some ", what, re.IGNORECASE): what = what[5:]
    return request("play", what=what, only=only, maybe=maybe)


def answer_to_offer(text, wanted, pet_name="Digit"):
    """The user's answer to "Want me to look on YouTube?": (what to look for, whether they said yes), "no", or None if it is about something else.
    "Sure, look it up on YouTube for me, it's by the suicide boys" is a yes with more about the song."""
    said = commands._strip_politeness(" ".join(text.replace("’", "'").split()), pet_name).strip(" ,.!?")
    if NO.fullmatch(said): return "no"
    said_yes = YES_START.match(said)
    rest = said[said_yes.end():] if said_yes else FILLER.sub("", said)
    if rest.lower() in ("do", "please do"): rest, said_yes = "", True
    for part in [m.start() for m in re.finditer(r"[\s,.!]+(?=\w)", rest)] + [len(rest)]: # "look it up for me" and "it's by the suicide boys"
        order, about = rest[:part].strip(" ,.!"), rest[part:].strip(" ,.!")
        if not LOOK.fullmatch(order) or not (said_yes or order): continue
        details = DETAILS.fullmatch(about) if about else None
        if about and not details: continue
        if details: wanted = f"{re.split(r' by ', wanted, flags=re.IGNORECASE)[0]} by {re.sub(r'^(?:by|from) ', '', details['by'])}"
        return wanted, bool(said_yes or order)
    if rest and (details := DETAILS.fullmatch(rest)) and (said_yes or re.search(r"\b(?:by|from|artist|band|singer)\b", rest, re.IGNORECASE)): return f"{re.split(r' by ', wanted, flags=re.IGNORECASE)[0]} by {details['by']}", bool(said_yes)
    return None


def fits_video(wanted, title):
    """How well a video's title fits what the user asked for, from 0 to 1."""
    title = key(title)
    together = title.replace(" ", "")
    name, _, by = wanted.rpartition(" by ") if " by " in wanted else (wanted, "", "")
    def fits(text):
        text = key(text)
        if not text: return 0.0
        if text.replace(" ", "") in together or text.removeprefix("the ").replace(" ", "") in together: return 1.0
        words = [word for word in text.split() if word not in ("the", "and", "by", "a", "song")]
        return sum(word in title.split() for word in words) / len(words) if words else 0.0
    return 0.75 * fits(name) + 0.25 * fits(by) if by else fits(name)
