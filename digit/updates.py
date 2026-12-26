"""Finds and installs new versions of Digit, from the Releases page of its own repository and nowhere else.

newest() asks GitHub, download() gets the installer and checks it, and install() hands over to it. Updates (as
pet.updates) connects that to the chat and to Settings. Digit only looks when the user asks, or once a day if they
turned that on, and it installs only after a yes. The installer never touches data/. See "Updates" in GEMINI.md.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from PyQt6.QtCore import QObject, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

import commands
import paths
import startup
from version import VERSION

REPOSITORY = "NfgOdin/digit.ai"
PAGE = f"https://github.com/{REPOSITORY}/releases/latest"
NEWEST = f"https://api.github.com/repos/{REPOSITORY}/releases/latest" # Never a draft or a pre-release
FILES = f"https://github.com/{REPOSITORY}/releases/download/" # Where every file of a release is
HEADERS = {"User-Agent": "Digit", "Accept": "application/vnd.github+json"} # Says nothing about the user

SETUP_NAME = re.compile(r"Digit-Setup.*\.exe", re.IGNORECASE)
SMALL_NAME = re.compile(r"Digit-Update-(?P<runtime>[0-9a-f]{12}).*\.exe", re.IGNORECASE) # Only Digit's own files
RUNTIME_FILE = paths.ROOT / "python/runtime.txt" # Which Python, packages and models are installed. build.py writes it

DAY = 24 * 3600
SETUP_SPACE = 3e9 # Free space for the full installer while it works
SMALL_SPACE = 3e8
MOST_NOTES = 900 # Characters of "what's new" in the chat
OFFER_LASTS = 1800 # Seconds in which "yes" still means the update
FOLDER = "digit_update_" # Of the download, in the user's temporary folder


class UpdateError(Exception):
    """Has a message that the user can act on."""


class Release:
    def __init__(self, version, notes="", file=None):
        self.version, self.notes = version, notes
        self.file = file # (name, address, size, sha256) of the installer, or None if there is none

    @property
    def is_newer(self): return numbers(self.version) > numbers(VERSION)


def numbers(version):
    """"1.0.2" as (1, 0, 2), to compare."""
    return tuple(int(n) for n in version.split("."))


def find_version(text):
    """The version in a tag or title such as "v1.0.2", "1.1" or "Digit 1.0.2", or ""."""
    found = re.search(r"(?<![\d.])(\d{1,4})\.(\d{1,4})(?:\.(\d{1,4}))?(?![\d.])", text or "")
    return ".".join(str(int(n or 0)) for n in found.groups()) if found else ""


def plain_notes(text):
    """The release's own words without Markdown, links and pictures."""
    text = re.sub(r"<[^>]*>|!\[[^\]]*\]\([^)]*\)", "", (text or "").replace("\r", ""))
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*[-*+]\s+", "• ", re.sub(r"^#+\s*", "", text, flags=re.MULTILINE), flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", re.sub(r"[*_`{}]", "", text)).strip()
    return text if len(text) <= MOST_NOTES else text[:MOST_NOTES].rsplit(None, 1)[0] + "..."


def is_installed():
    """Whether the Windows installer put this Digit here. A copy that runs from source is never changed."""
    return startup.IS_WINDOWS and (paths.ROOT / "Uninstall Digit.exe").exists() and Path(sys.executable).parent == paths.ROOT / "python"


def runtime():
    try: return RUNTIME_FILE.read_text(encoding="ascii").strip()
    except (OSError, ValueError): return ""


# --- GitHub ---

def newest():
    """The newest Release, or None if there is none yet. Raises UpdateError."""
    try:
        with urllib.request.urlopen(urllib.request.Request(NEWEST, headers=HEADERS), timeout=20) as answer:
            return read_release(json.loads(answer.read(2_000_000)), runtime())
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        if e.code in (403, 429): raise UpdateError("GitHub gets too many questions from here right now. Try again in an hour.") from e
        raise UpdateError(f"GitHub has a problem right now (error {e.code}). Try again later.") from e
    except (OSError, ValueError) as e:
        print(f"Update Check Error: {type(e).__name__}: {e}")
        raise UpdateError("I couldn't reach GitHub, where my updates are. Is the internet on?") from e


def read_release(data, installed_runtime=""):
    """What newest() returns, from GitHub's answer. People fill in releases by hand, so it forgives small slips."""
    version = find_version(data.get("tag_name")) or find_version(data.get("name"))
    if not version: return None
    full = small = None
    for asset in data.get("assets") or []:
        name, address, count = asset.get("name") or "", asset.get("browser_download_url") or "", asset.get("size") or 0
        kind, _, code = (asset.get("digest") or "").partition(":") # GitHub computes it when the file is uploaded
        if asset.get("state") != "uploaded" or not address.startswith(FILES) or kind != "sha256" or not re.fullmatch(r"[0-9a-f]{64}", code): continue
        file = (name, address, count, code)
        fits = SMALL_NAME.fullmatch(name)
        if SETUP_NAME.fullmatch(name): full = full or file
        elif fits and fits["runtime"].lower() == installed_runtime: small = file
    return Release(version, plain_notes(data.get("body")), small or full)


def download(release, report=lambda done, total: None, is_stopped=lambda: False):
    """Returns the checked installer in a new temporary folder, or None if it was stopped. Raises UpdateError."""
    name, address, size, wanted = release.file
    folder = Path(tempfile.mkdtemp(prefix=FOLDER))
    try:
        needed = size + (SMALL_SPACE if SMALL_NAME.fullmatch(name) else SETUP_SPACE)
        for place in (folder, paths.ROOT):
            if shutil.disk_usage(place).free < needed: raise UpdateError(f"The drive {place.anchor} needs about {needed / 1e9:.1f} GB of free space for this update.")
        program, code, done = folder / "Digit-Setup.exe", hashlib.sha256(), 0
        with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "Digit"}), timeout=60) as answer, open(program, "wb") as file:
            place = urlsplit(answer.url) # GitHub keeps the files themselves on another address
            if place.scheme != "https" or not re.fullmatch(r"(?:.+\.)?(?:github\.com|githubusercontent\.com)", place.hostname or ""): raise UpdateError("The download didn't come from GitHub, so I stopped.")
            while chunk := answer.read(1 << 18):
                if is_stopped():
                    file.close()
                    shutil.rmtree(folder, ignore_errors=True)
                    return None
                file.write(chunk)
                code.update(chunk)
                done += len(chunk)
                report(done, size)
                if done > size: break
        if done != size or code.hexdigest() != wanted: raise UpdateError("The download is damaged or incomplete, so I didn't install it. Please try again.")
        inside = version_inside(program)
        if not inside: raise UpdateError("The file on my Releases page isn't my installer, so I didn't run it.")
        if numbers(inside) <= numbers(VERSION): raise UpdateError(f"The release says {release.version}, but the installer in it is version {inside}. I didn't install it.")
        return program
    except BaseException as e:
        shutil.rmtree(folder, ignore_errors=True)
        if isinstance(e, OSError):
            print(f"Update Download Error: {type(e).__name__}: {e}")
            raise UpdateError("The download stopped. Check the internet connection and try again.") from e
        raise


def version_inside(program):
    """The version that Digit's installer carries, or "" if this isn't Digit's installer."""
    with open(program, "rb") as file: start = file.read(4_000_000)
    def value(name):
        found = re.search(re.escape(name.encode("utf-16-le")) + rb"\0{2,6}((?:[\x20-\x7e]\0)+)", start)
        return found[1].decode("utf-16-le") if found else ""
    return find_version(value("FileVersion")) if start[:2] == b"MZ" and value("ProductName") == "Digit" else ""


def install(program):
    """Starts the installer, which waits until this Digit is closed and then starts the new one."""
    # Its last option goes without quotes, even with spaces in it, so this can't be a list
    subprocess.Popen(f'"{program}" /UPDATE /D={paths.ROOT}', cwd=str(Path(program).parent), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def clean_up():
    """Removes the download of an update that is finished."""
    for folder in Path(tempfile.gettempdir()).glob(FOLDER + "*"):
        try:
            if time.time() - folder.stat().st_mtime > 60: shutil.rmtree(folder, ignore_errors=True)
        except OSError: pass


# --- What the user says ---

SELF = r"(?:yourself|you|digit|your (?:software|program|code|version|app))"
CHECK = re.compile(rf"(?:(?:check|look|search)(?: online)?(?: (?:if|whether) there (?:is|are|'s))?(?: (?:for|to see if there are))? (?:(?:any|a|an|some|your|new|digit|software|the latest|the newest) )*(?:updates?|(?:new |newer |latest |newest )versions?)(?: (?:of|for) {SELF})?(?: now)?"
                   rf"|(?:is there|are there|got|do you have|have you got|any) (?:(?:any|a|an|some|new|newer) )*(?:updates?|versions?)(?: (?:of|for) {SELF})?(?: available| out)?"
                   rf"|(?:update|upgrade)(?: {SELF})?(?: now)?|(?:get|install|download) (?:(?:the|your|a|any) )*(?:new |newest |latest )*(?:updates?|version)(?: (?:of|for) {SELF})?(?: now)?|check updates"
                   rf"|are you (?:up to date|up-to-date|updated|the (?:latest|newest) version)|do you need (?:an? )?updat(?:e|ing))", re.IGNORECASE)
WHICH = re.compile(rf"(?:what|which) version (?:are you|do you have|is this|of (?:digit|yourself) (?:is this|are you|do i have))(?: running| on)?|(?:what's|what is) your version(?: number)?|(?:your )?version(?: number)?", re.IGNORECASE)
YES = re.compile(r"(?:(?:yes|yeah|yep|yup|sure|ok|okay|absolutely|definitely|go ahead|do it|go for it|install(?: it| the update)?|update(?: now| it| yourself)?|download(?: it)?|please|now)[\s,.!]*)+", re.IGNORECASE)
NO = re.compile(r"(?:(?:no|nope|nah|not now|not yet|later|maybe later|never ?mind|don't|skip it|cancel|thanks|thank you)[\s,.!]*)+", re.IGNORECASE)
STOP = re.compile(r"(?:please )?(?:stop|cancel|abort)(?: (?:it|that|the (?:update|download)|updating|downloading))?", re.IGNORECASE)
HOW_FAR = re.compile(r"how (?:far|long)(?: .*)?|(?:is|are) (?:the (?:update|download)|it|you) (?:done|ready|finished|still (?:downloading|updating))(?: yet)?", re.IGNORECASE)


def find(text, pet_name="Digit"):
    """"check", "which" or None."""
    text = commands.clean_answer(commands._strip_politeness(text.replace("’", "'"), pet_name), pet_name)
    return "check" if CHECK.fullmatch(text) else "which" if WHICH.fullmatch(text) else None


# --- In Digit ---

class Worker(QThread):
    """Asks GitHub or gets the installer, in the background."""
    finished_work = pyqtSignal(object) # What the work returned, or its UpdateError

    def __init__(self, work):
        super().__init__()
        self.work = work

    def run(self):
        try: result = self.work()
        except UpdateError as e: result = e
        except Exception as e:
            print(f"Update Error: {type(e).__name__}: {e}")
            result = UpdateError("Something went wrong with the update. Nothing was changed.")
        self.finished_work.emit(result)


class Updates(QObject):
    """pet is the DesktopPet."""
    changed = pyqtSignal() # For Settings: there is something new in status

    def __init__(self, pet, start_thread):
        super().__init__(pet)
        self.pet, self.start_thread = pet, start_thread
        self.release = None # The newer one that was found
        self.worker = None
        self.offered = 0 # When Digit asked whether to install it
        self.question = "" # How it asked
        self.is_loading = self.is_stopped = False
        self.done = self.total = 0
        self.status = f"This is version {VERSION}."
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_daily)
        self.timer.start(30 * 60 * 1000)
        QTimer.singleShot(90 * 1000, self.start_day)
        threading.Thread(target=clean_up, daemon=True).start()

    @property
    def chat(self): return self.pet.chat_bubble

    @property
    def is_busy(self): return self.worker is not None and self.worker.isRunning()

    def start_day(self):
        """A moment after the start: says so if this is a new version."""
        before = self.pet.config.get("last_version")
        if before != VERSION:
            self.pet.config["last_version"] = VERSION
            self.pet.save_config()
            if before and find_version(before) and numbers(before) < numbers(VERSION) and self.is_quiet(): self.tell(f"My update worked! I'm version {VERSION} now, and I still remember everything.", "happy")
        self.check_daily()

    def is_quiet(self):
        pet = self.pet
        return not (pet.is_sleeping or pet.focus.is_active or pet.hide_game.active or pet.quest.is_open or self.chat.isVisible())

    def tell(self, text, emotion="neutral"):
        """Something Digit says by itself."""
        self.chat.add_remark(text)
        self.pet.show_chat()
        self.pet.say(text, emotion)

    # --- Checking ---

    def check_daily(self):
        """Only if the user turned it on. Keeps quiet unless there is something to install."""
        config = self.pet.config
        if not config.get("update_check", False) or self.is_busy or self.is_loading or not self.is_quiet(): return
        if 0 <= time.time() - config.get("update_checked", 0) < DAY: return
        config["update_checked"] = int(time.time())
        self.pet.save_config()
        self.look(self.found_by_itself)

    def look(self, then):
        self.worker = Worker(newest)
        self.worker.finished_work.connect(lambda result: self.looked(result, then))
        self.start_thread(self.worker)

    def looked(self, result, then):
        self.worker = None
        is_error = isinstance(result, UpdateError)
        self.release = result if not is_error and result and result.is_newer else None
        self.status = str(result) if is_error else self.describe()
        self.changed.emit()
        then(result)

    def describe(self):
        if not self.release: return f"This is version {VERSION}, the newest one."
        if not self.release.file: return f"Version {self.release.version} is coming, but its installer isn't on GitHub yet."
        return f"Version {self.release.version} is there. This is version {VERSION}."

    def found_by_itself(self, result):
        if not self.release or not self.release.file or self.pet.config.get("update_told") == self.release.version or not self.is_quiet(): return
        self.pet.config["update_told"] = self.release.version # Once for each version is enough
        self.pet.save_config()
        self.show_notes()
        self.tell(self.offer(), "happy")
        self.asked()

    def show_notes(self):
        """What's new, only on the screen: words from the web aren't spoken, and the chat model never gets them."""
        if self.release.notes: self.chat.append_message("ai", f"What's new in version {self.release.version}:\n{self.release.notes}")

    def offer(self):
        text = f"There's a new version of me: {self.release.version}. You have {VERSION}."
        if not is_installed(): return f"{text} This copy of me runs from its source code, so I don't change it. The new one is on my page on GitHub, under Releases."
        return f"{text} Shall I install it? It downloads {self.release.file[2] / 1e6:.0f} MB, then I close and come back by myself. Your settings, chats and memories stay."

    def asked(self):
        """A yes counts for answer_first() from now on, as long as the question is the last thing in the chat."""
        if is_installed(): self.offered, self.question = time.monotonic(), self.chat.chat_history[-1]["content"]

    # --- In the chat ---

    def reply(self, text, answer, emotion="neutral"):
        self.chat.tidier.forget()
        self.chat.chat_history.append({"role": "user", "content": text})
        self.chat.show_reply(answer, emotion)
        return True

    def answer_first(self, text):
        """The answer to Digit's question about an update. Comes before everything else that a yes could mean."""
        said = commands.clean_answer(text, self.pet.config.get("pet_name", "Digit"))
        if self.is_loading:
            if STOP.fullmatch(said):
                self.is_stopped = True
                return self.reply(text, "Okay, I stopped the update. Nothing was changed.")
            if HOW_FAR.fullmatch(said): return self.reply(text, f"My update is {self.percent()}% downloaded.")
        offered, self.offered = self.offered, 0
        history = self.chat.chat_history
        if not offered or not self.release or time.monotonic() - offered > OFFER_LASTS or not history or history[-1]["content"] != self.question: return False
        if YES.fullmatch(said):
            self.reply(text, "Great! I'm downloading it now. I'll close and come back when it's ready. Say \"stop the update\" if you change your mind.", "happy")
            self.load()
            return True
        if NO.fullmatch(said): return self.reply(text, "Okay, I'll stay as I am. Say \"check for updates\" whenever you want it.")
        return False

    def answer(self, text):
        wish = find(text, self.pet.config.get("pet_name", "Digit"))
        if wish == "which": return self.reply(text, f"I'm version {VERSION}. Say \"check for updates\", and I'll look for a newer one.")
        if wish != "check": return False
        if self.is_loading: return self.reply(text, f"I'm already on it: my update is {self.percent()}% downloaded.")
        if self.is_busy: return self.reply(text, "I'm already looking.")
        self.chat.tidier.forget()
        self.chat.chat_history.append({"role": "user", "content": text})
        self.chat.append_message("ai", "Asking GitHub for the newest version of me...")
        self.look(self.answer_check)
        return True

    def answer_check(self, result):
        if isinstance(result, UpdateError): self.chat.show_reply(str(result), "sad")
        elif not self.release: self.chat.show_reply(f"I'm up to date! Version {VERSION} is the newest there is.", "happy")
        elif not self.release.file: self.chat.show_reply(self.describe() + " Try again a bit later.")
        else:
            self.show_notes()
            self.chat.show_reply(self.offer(), "happy")
            self.asked()

    # --- Installing ---

    def percent(self): return int(100 * self.done / self.total) if self.total else 0

    def load(self):
        """The user said yes."""
        if self.is_loading or not self.release or not self.release.file or not is_installed(): return
        self.is_loading, self.is_stopped, self.done, self.total = True, False, 0, self.release.file[2]
        release = self.release
        def note(done, total): self.done = done # From the worker's thread, so no more than a number
        self.worker = Worker(lambda: download(release, note, lambda: self.is_stopped))
        self.worker.finished_work.connect(self.loaded)
        self.start_thread(self.worker)

    def loaded(self, result):
        self.worker, self.is_loading = None, False
        if self.is_stopped or result is None:
            if isinstance(result, Path): shutil.rmtree(result.parent, ignore_errors=True)
            self.status = "The update was stopped. Nothing was changed."
            self.changed.emit()
            return
        if not isinstance(result, UpdateError):
            try:
                install(result)
                print(f"Installing version {self.release.version}")
                self.pet.quit_app()
                return
            except OSError as e:
                print(f"Update Start Error: {e}")
                shutil.rmtree(result.parent, ignore_errors=True)
                result = UpdateError("Windows didn't let me start the installer. It may help to download it yourself: " + PAGE)
        self.status = str(result)
        self.changed.emit()
        self.tell(str(result), "sad")

    def shut_down(self):
        self.timer.stop()
        self.is_stopped = True # A download that still runs ends
        if self.is_busy: self.worker.wait(5000)


class UpdateSettings(QWidget):
    """For Settings > System."""

    def __init__(self, config, updates):
        super().__init__()
        self.updates = updates
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.chk_daily = QCheckBox("Look for updates once a day (asks GitHub, sends nothing about you)")
        self.chk_daily.setChecked(bool(config.get("update_check", False)))
        layout.addWidget(self.chk_daily)
        row = QHBoxLayout()
        self.btn_check, self.btn_install = QPushButton("Check for updates"), QPushButton("Install")
        self.btn_check.clicked.connect(self.check)
        self.btn_install.clicked.connect(self.install)
        for button in (self.btn_check, self.btn_install):
            button.setAutoDefault(False)
            row.addWidget(button)
        layout.addLayout(row)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setMaximumWidth(420)
        layout.addWidget(self.message)
        self.timer = QTimer(self) # Shows how far the download is
        self.timer.timeout.connect(self.show_state)
        self.timer.start(500)
        updates.changed.connect(self.show_state)
        self.show_state()

    def show_state(self):
        updates = self.updates
        found = updates.release if updates.release and updates.release.file else None
        self.btn_check.setEnabled(not updates.is_busy and not updates.is_loading)
        self.btn_install.setVisible(bool(found))
        self.btn_install.setEnabled(not updates.is_loading)
        self.btn_install.setText("Install" if is_installed() else "Open the download page")
        text = f"Downloading: {updates.percent()}%. Digit closes and comes back by itself." if updates.is_loading else updates.status
        if found and not updates.is_loading and updates.status == updates.describe() and found.notes: text += f"\n\nWhat's new:\n{found.notes}"
        if self.message.text() != text: self.message.setText(text)

    def check(self):
        self.message.setText("Asking GitHub...")
        self.updates.look(lambda result: None)
        self.btn_check.setEnabled(False)

    def install(self):
        if is_installed(): self.updates.load()
        else: QDesktopServices.openUrl(QUrl(PAGE))
        self.show_state()

    def save(self, config):
        config["update_check"] = self.chk_daily.isChecked()
