"""Tidies a folder: sorts the loose files in it into folders by type.

Safety rules, which every change here has to keep:
- Files are only moved, and only within the folder being tidied. Nothing is deleted or overwritten.
- Files only move after the user has seen the plan and said yes. The model has no part in it.
- Every move is written down first (UNDO_FILE), so it can be undone, even after a crash.
"""
import json
import os
import re
import stat
import sys
import time
from collections import Counter
from dataclasses import dataclass, field

import commands
import paths

UNDO_FILE = "tidy_undo.json"
KEPT_TIDIES = 10 # How many can be undone, latest first
PLAN_LASTS = 10 * 60 # Seconds. After that, a yes no longer counts
SHOWN_NAMES = 4 # Per group, before "and 12 more"

# The folder each type goes to. Other files stay where they are.
GROUPS = {
    "Pictures": "jpg jpeg jfif png gif bmp webp heic heif avif tif tiff svg ico psd xcf raw cr2 cr3 nef arw dng",
    "Videos": "mp4 mkv mov avi wmv webm m4v mpg mpeg flv 3gp srt",
    "Music": "mp3 wav flac m4a aac ogg oga opus wma aiff mid midi",
    "Documents": "pdf doc docx docm odt rtf txt md epub mobi azw3 xls xlsx xlsm ods csv ppt pptx pptm odp ics",
    "Programs": "exe msi msix msixbundle appx appinstaller apk dmg pkg deb rpm appimage iso",
    "Zip files": "zip rar 7z tar gz tgz bz2 xz zst",
    "3D models": "vrm vrma stl obj fbx glb gltf blend 3mf step stp",
}
GROUP_OF = {"." + ending: group for group, endings in GROUPS.items() for ending in endings.split()}
# One item of each, for "1 picture"
ONE = {"Pictures": "picture", "Videos": "video", "Music": "music file", "Documents": "document", "Programs": "program",
       "Zip files": "zip file", "3D models": "3D model"}
# How the user may call them, for "leave the pictures"
GROUP_WORDS = {"Pictures": r"pictures?|photos?|images?", "Videos": r"videos?|movies?", "Music": r"music|songs?|music files?",
               "Documents": r"documents?|docs|pdfs?", "Programs": r"programs?|apps?|installers?",
               "Zip files": r"zips?|zip files?|archives?", "3D models": r"(?:3d )?models?"}
# These also have parts in other files, which have to stay together
SPLIT_ZIP = re.compile(r"\.(?:part\d+\.rar|r\d\d|z\d\d|(?:7z|zip|rar)\.\d{3})$", re.IGNORECASE)
# A folder with one of these is a program or project, which breaks when its files move
PROJECT_SIGNS = {".git", ".svn", ".venv", "package.json", "requirements.txt", "pyproject.toml", "makefile", "cargo.toml", "cmakelists.txt"}
PROJECT_ENDINGS = (".dll", ".sys", ".so", ".sln", ".csproj")


class TidyError(Exception):
    """A folder can't be tidied. The message is shown to the user."""


@dataclass
class Plan:
    folder: str
    files: dict # Group: [(name, size, time changed), ...]
    left: int = 0 # Files that stay because of their type
    made_at: float = field(default_factory=time.monotonic)

    @property
    def count(self):
        return sum(len(files) for files in self.files.values())


@dataclass
class Answer:
    text: str # Digit says and shows this
    emotion: str = "happy"
    details: str = "" # Only shown, before the text
    work: object = None # If set, call it in the background. It returns the final Answer


def user_folders():
    """Where Windows, or another system, keeps the user's folders. They may have been moved to OneDrive or another drive."""
    from PyQt6.QtCore import QStandardPaths
    places = QStandardPaths.StandardLocation
    return {name: os.path.normpath(QStandardPaths.writableLocation(place)) for name, place in {
        "Downloads": places.DownloadLocation, "Desktop": places.DesktopLocation, "Documents": places.DocumentsLocation,
        "Pictures": places.PicturesLocation, "Music": places.MusicLocation, "Videos": places.MoviesLocation}.items()}


def _real(path):
    return os.path.normcase(os.path.realpath(path))


def _is_inside(path, folder):
    try:
        return os.path.commonpath([_real(path), _real(folder)]) == _real(folder)
    except ValueError: # On different drives
        return False


def check_folder(folder):
    """Raises TidyError if moving files in this folder could break something."""
    if not os.path.isdir(folder):
        raise TidyError("I can't find that folder. Check the path?")
    if folder.startswith(("\\\\", "//")):
        raise TidyError("I only tidy folders on this computer, not on the network.")
    if os.path.dirname(_real(folder)) == _real(folder):
        raise TidyError("That's a whole drive. I only tidy single folders.")
    home = os.path.expanduser("~")
    if _is_inside(home, folder):
        raise TidyError("Programs keep their own files there, so I'd better not touch it. Pick a folder inside it.")
    system = [os.environ.get(name) for name in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "APPDATA", "LOCALAPPDATA")]
    if sys.platform != "win32":
        system = ["/bin", "/boot", "/dev", "/etc", "/lib", "/opt", "/proc", "/sbin", "/sys", "/usr", "/var", "/System", "/Library", "/Applications"]
    if any(_is_inside(folder, place) for place in system if place):
        raise TidyError("That folder belongs to the system or to programs. I'm not touching it.")
    own = str(paths.ROOT)
    if _is_inside(folder, own):
        raise TidyError("That's where I live! I'm not moving my own brain around.")
    if _looks_like_project(folder):
        raise TidyError("That looks like a program or a project. It could break if I move its files, so I won't.")


def _looks_like_project(folder):
    names = [name.lower() for name in _list(folder)]
    return any(name in PROJECT_SIGNS or name.endswith(PROJECT_ENDINGS) for name in names)


def _list(folder):
    try:
        return os.listdir(folder)
    except OSError as e:
        print(f"Tidy Error: {e}")
        raise TidyError("I'm not allowed to look into that folder.") from e


def _own_group(folder):
    """Pictures already are in the right place in the Pictures folder."""
    name = os.path.basename(folder).lower()
    return next((group for group in GROUPS if group.lower() == name), None)


def make_plan(folder):
    """Works out what would go where. Changes nothing."""
    folder = os.path.abspath(folder)
    check_folder(folder)
    files, left = {}, 0
    own_group = _own_group(folder)
    for name in sorted(_list(folder), key=str.lower):
        try:
            info = os.lstat(os.path.join(folder, name))
        except OSError:
            continue
        hidden = name.startswith(".") or getattr(info, "st_file_attributes", 0) & (stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM)
        if not stat.S_ISREG(info.st_mode) or hidden:
            continue # Folders, links and hidden files don't count at all
        group = GROUP_OF.get(os.path.splitext(name)[1].lower())
        # Browsers reserve the name of a download with an empty file
        if group is None or group == own_group or SPLIT_ZIP.search(name) or info.st_size == 0:
            left += 1
            continue
        files.setdefault(group, []).append((name, info.st_size, info.st_mtime_ns))
    return Plan(folder, {group: files[group] for group in GROUPS if group in files}, left)


def _move(source, target):
    """Moves a file within a drive, and never over another one."""
    if sys.platform == "win32":
        os.rename(source, target) # Fails if the target exists
        return
    # Elsewhere, renaming replaces the target, so take the name first with an empty file
    os.close(os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    try:
        os.rename(source, target)
    except OSError:
        os.unlink(target) # The empty file from above
        raise


def _free_name(folder, name, taken):
    """The name, or "name (2)" if there is such a file already."""
    stem, ending = os.path.splitext(name)
    number = 1
    while True:
        candidate = name if number == 1 else f"{stem} ({number}){ending}"
        if candidate.lower() not in taken and not os.path.lexists(os.path.join(folder, candidate)):
            taken.add(candidate.lower())
            return candidate
        number += 1


def load_tidies(path=UNDO_FILE):
    """The tidies that can be undone, oldest first."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []


def save_tidies(tidies, path=UNDO_FILE):
    # Written next to the old file first, so that a crash can't damage it
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(tidies[-KEPT_TIDIES:], f, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def carry_out(plan, undo_path=UNDO_FILE):
    """Moves the files in the plan. Returns ({group: files moved}, files that couldn't be moved)."""
    check_folder(plan.folder)
    try:
        tidies = load_tidies(undo_path)
    except (OSError, ValueError) as e:
        print(f"Tidy Error: {e}")
        raise TidyError("I can't read my undo list, so I didn't move anything.") from e

    moves, failed = [], 0
    for group, files in plan.files.items():
        target = os.path.join(plan.folder, group)
        # A link there could lead anywhere, and a file can't hold others
        if os.path.lexists(target) and (not os.path.isdir(target) or os.path.dirname(_real(target)) != _real(plan.folder)):
            failed += len(files)
            continue
        taken = set()
        moves += [(group, name, _free_name(target, name, taken), size, changed) for name, size, changed in files]

    new_folders = [group for group in {move[0]: 0 for move in moves} if not os.path.lexists(os.path.join(plan.folder, group))]
    record = {"folder": plan.folder, "time": time.time(), "new_folders": new_folders,
              "moves": [[name, os.path.join(group, new_name)] for group, name, new_name, _, _ in moves]}
    try:
        save_tidies(tidies + [record], undo_path)
    except OSError as e:
        print(f"Tidy Error: {e}")
        raise TidyError("I can't write my undo list, so I didn't move anything.") from e

    moved, done = Counter(), []
    for group, name, new_name, size, changed in moves:
        source = os.path.join(plan.folder, name)
        try:
            info = os.lstat(source)
            if (info.st_size, info.st_mtime_ns) != (size, changed) or not stat.S_ISREG(info.st_mode):
                raise OSError("it changed after the plan was made")
            os.makedirs(os.path.join(plan.folder, group), exist_ok=True)
            _move(source, os.path.join(plan.folder, group, new_name))
        except OSError as e:
            print(f"Tidy: left a file where it was ({type(e).__name__})") # Without its name, which is private
            failed += 1
            continue
        moved[group] += 1
        done.append([name, os.path.join(group, new_name)])
    _remove_empty(plan.folder, new_folders)
    record["moves"] = done
    try:
        save_tidies(tidies + [record] if done else tidies, undo_path)
    except OSError as e:
        print(f"Tidy Error: {e}") # The list from before still works: undo skips what didn't move
    return moved, failed


def _remove_empty(folder, names):
    """Removes folders that Digit made, if nothing is in them."""
    for name in names:
        try:
            os.rmdir(os.path.join(folder, name)) # Fails if anything is in it
        except OSError:
            pass


def undo(undo_path=UNDO_FILE):
    """Puts the files of the latest tidy back. Returns (folder, files put back, files that couldn't be)."""
    try:
        tidies = load_tidies(undo_path)
    except (OSError, ValueError) as e:
        print(f"Tidy Error: {e}")
        raise TidyError("I can't read my undo list, so I left everything as it is.") from e
    if not tidies:
        raise TidyError("There's nothing to undo. I haven't moved any files.")
    record = tidies.pop()
    folder, back, stuck = record["folder"], 0, []
    for name, new_name in record["moves"]:
        source, target = os.path.join(folder, new_name), os.path.join(folder, name)
        if not os.path.lexists(source):
            stuck.append(None) # The user has moved or deleted it since
            continue
        try:
            _move(source, target)
            back += 1
        except OSError as e:
            print(f"Tidy: couldn't put a file back ({type(e).__name__})")
            stuck.append([name, new_name])
    _remove_empty(folder, record["new_folders"])
    # Files that are open in a program can be put back later. If nothing worked, don't block older tidies.
    record["moves"] = [move for move in stuck if move]
    if back and record["moves"]:
        tidies.append(record)
    try:
        save_tidies(tidies, undo_path)
    except OSError as e:
        print(f"Tidy Error: {e}")
    return folder, back, len(stuck)


YES = re.compile(r"(?:(?:yes|yeah|yep|yup|sure|ok|okay|alright|please|do it|do that|go ahead|go for it|move (?:them|it)(?: all)?|sounds good|looks good|perfect|great|tidy it(?: up)?)(?:[\s,.!]+|$))+")
NO = re.compile(r"(?:(?:no|nope|nah|cancel(?: it| that)?|stop(?: it)?|don't(?: do (?:it|that)| move (?:them|it|anything))?|do not|never ?mind|not now|leave (?:them|it)(?: (?:alone|there))?|forget (?:it|about it)|thanks|thank you)(?:[\s,.!]+|$))+")
SHOW_ALL = re.compile(r"(?:(?:show|list|tell|give)\b.*\b(?:all|them|full|whole|files|list|rest|more|everything)|(?:which|what) (?:files|ones)\b.*|what (?:would|will) you move|show all|see all)")
ANY_GROUP = rf"(?:the |my |all )*({'|'.join(GROUP_WORDS.values())})"
WITHOUT = re.compile(rf"(?:yes,? |ok(?:ay)?,? |but |just )*(?:not|except(?: for)?|without|leave|skip|keep|don't (?:move|touch)) {ANY_GROUP}(?: (?:alone|there|where they are|out))?")
ONLY = re.compile(rf"(?:yes,? |ok(?:ay)?,? |but )*(?:only|just)(?: move| do| tidy| sort)? {ANY_GROUP}")
# After a plan, the model would answer these as if it had moved something
ABOUT_PLAN = re.compile(r"^(?:yes|yeah|yep|sure|ok|okay|no|nope)\b|\b(?:mov(?:e|ed|ing)|files?|folders?|except|only)\b")
NOTHING_MOVED = "Nothing was moved."


def _amount(group, count):
    return f"{count} {ONE[group]}{'' if count == 1 else 's'}"


def _join(parts):
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"


def _files(count):
    return "1 file" if count == 1 else f"{count} files"


class Tidier:
    """Talks the user through it: the plan, then a yes or no, then the moves."""

    def __init__(self, folders=None, undo_path=UNDO_FILE):
        self.folders = folders # Filled when needed
        self.undo_path = undo_path
        self.plan = None # Waiting for a yes or no
        self.asked_folder = False # Waiting for the name of a folder
        self.busy = False
        self.moved = 0 # Files in the last tidy, or below 0 if they went back, until the diary has it

    def forget(self):
        """Something else was said, so a "yes" is no longer about the plan."""
        self.plan, self.asked_folder = None, False

    def answer(self, text, pet_name="Digit"):
        """Returns an Answer, or None if the message isn't about tidying."""
        plan, asked_folder = self.plan, self.asked_folder
        self.forget()
        said = commands.clean_answer(text, pet_name)
        request = commands.find_tidy(text, pet_name, bare_folder=asked_folder)
        undo_asked = commands.asks_to_undo_tidy(text, pet_name)
        if self.busy and (request is not None or undo_asked):
            return Answer("One moment, I'm still moving files.")
        if undo_asked and (undo_asked == "clear" or self.tidied_lately()):
            return self.start(self.put_back, "Putting them back...")
        if request is not None:
            return self.suggest(request)
        if asked_folder and NO.fullmatch(said):
            return Answer("Okay, the mess stays.")
        return self.decide(plan, said) if plan else None

    def tidied_lately(self):
        """Without a word about files, "undo that" is only clear right after a tidy."""
        try:
            tidies = load_tidies(self.undo_path)
        except (OSError, ValueError):
            return False
        return bool(tidies) and time.time() - tidies[-1]["time"] < 3600

    def suggest(self, wanted):
        if not wanted:
            self.asked_folder = True
            return Answer("Which folder? I know Downloads, Desktop, Documents, Pictures, Music and Videos. You can also type the path of another one.")
        if self.folders is None:
            self.folders = user_folders()
        try:
            plan = make_plan(self.folders.get(wanted) or os.path.expanduser(wanted))
        except TidyError as e:
            return Answer(str(e), "sad")
        name = os.path.basename(plan.folder)
        if not plan.count:
            why = f"{_files(plan.left)} there can stay where {'it is' if plan.left == 1 else 'they are'}." if plan.left else "There are no loose files in it."
            return Answer(f"{name} needs no tidying. {why}")
        return self.show(plan)

    def show(self, plan, every_name=False):
        self.plan = plan
        name = os.path.basename(plan.folder)
        lines = []
        for group, files in plan.files.items():
            shown = files if every_name or len(files) <= SHOWN_NAMES + 1 else files[:SHOWN_NAMES]
            more = f" and {len(files) - len(shown)} more" if len(shown) < len(files) else ""
            lines.append(f"→ {group} ({len(files)}): {', '.join(file[0] for file in shown)}{more}")
        details = f"My plan for {plan.folder}:\n" + "\n".join(lines)
        if plan.left:
            details += f"\n{_files(plan.left)} would stay where {'it is' if plan.left == 1 else 'they are'}."
        if any(" more" in line[-12:] for line in lines):
            details += "\nSay \"show all\" for every name."
        kinds = _join([_amount(group, len(files)) for group, files in plan.files.items()])
        text = f"In {name}, I'd sort {kinds} into folders. Nothing gets deleted. Should I move {'it' if plan.count == 1 else 'them'}? Yes or no?"
        return Answer(text, "neutral", details)

    def decide(self, plan, said):
        if time.monotonic() - plan.made_at > PLAN_LASTS:
            if YES.fullmatch(said):
                return Answer(f"That plan is too old now. {NOTHING_MOVED} Ask me to tidy again.", "neutral")
            return None
        if YES.fullmatch(said):
            return self.start(lambda: self.move(plan), f"Moving {_files(plan.count)}...")
        if NO.fullmatch(said):
            return Answer(f"Okay. {NOTHING_MOVED}")
        if SHOW_ALL.fullmatch(said):
            return self.show(plan, every_name=True)
        chosen = WITHOUT.fullmatch(said) or ONLY.fullmatch(said)
        if chosen:
            group = next(group for group, words in GROUP_WORDS.items() if re.fullmatch(words, chosen[1]))
            keep = (lambda g: g == group) if ONLY.fullmatch(said) else (lambda g: g != group)
            files = {g: names for g, names in plan.files.items() if keep(g)}
            stay = plan.count - sum(len(names) for names in files.values())
            if not files:
                return Answer(f"Then there's nothing left to move. {NOTHING_MOVED}", "neutral")
            return self.show(Plan(plan.folder, files, plan.left + stay))
        if ABOUT_PLAN.search(said):
            self.plan = plan
            return Answer(f"{NOTHING_MOVED} Say yes to move them, no to cancel, or something like \"leave the pictures\".", "neutral")
        return None

    def start(self, work, text):
        def run():
            try:
                return work()
            except TidyError as e:
                return Answer(str(e), "sad")
            except Exception as e:
                print(f"Tidy Error: {e!r}")
                return Answer("Something went wrong, so I stopped. Say \"undo the tidy\" to put back what I moved.", "sad")
            finally:
                self.busy = False
        self.busy = True
        return Answer(text, work=run)

    def move(self, plan):
        moved, failed = carry_out(plan, self.undo_path)
        count = sum(moved.values())
        if not count:
            return Answer(f"I couldn't move any of them. They may be open in a program. {NOTHING_MOVED}", "sad")
        self.moved = count
        text = f"Done! I moved {_files(count)}."
        if failed:
            text += f" {_files(failed)} stayed, because {'it' if failed == 1 else 'they'} changed or couldn't be moved."
        return Answer(f"{text} Say \"undo the tidy\" if you liked the mess better.")

    def put_back(self):
        folder, back, stuck = undo(self.undo_path)
        name = os.path.basename(folder)
        if not back:
            return Answer(f"I couldn't put anything back in {name}. The files were moved, renamed or are in use.", "sad")
        self.moved = -back
        text = f"Done! I put {_files(back)} back in {name}, just how you had {'it' if back == 1 else 'them'}."
        if stuck:
            text = f"I put {_files(back)} back in {name}. {_files(stuck)} couldn't go back, and nothing was overwritten."
        return Answer(text)
