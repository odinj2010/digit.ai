"""Reads the desktop for Desktop Quest: which icons there are, and what is in a folder.

Names are only read after the user chose "Real names: yes" in the game, and a folder only when the user
goes in. Nothing is ever opened, moved, renamed or changed, no file's contents are read, and the names stay
on this computer: never give them to a model, the diary, the chat or a photo.
"""
import os
import time

from PyQt6.QtCore import QRect, QStandardPaths, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap

import desktop_icons

COMPUTER, BIN = "::{20D04FE0-3AEA-1069-A2D8-08002B30309D}", "::{645FF040-5081-101B-9F08-00AA002F954E}"
SCREEN_NAME, WHOLE_PATH = 0, 0x80028000 # What Windows calls the two names of an icon
FOLDER, STREAM = 0x20000000, 0x400000 # A zip file is both
MOST_FILES, MOST_SECONDS = 3000, 4
CAVES = ("DocumentsLocation", "DownloadLocation", "PicturesLocation", "MusicLocation", "MoviesLocation")

if desktop_icons.IS_WINDOWS:
    from ctypes import byref, c_int, c_void_p, wintypes, wstring_at

    def about(icon):
        """The name, path and kind of one icon."""
        item = icon.view.ask(29, icon.index, byref(desktop_icons.GUID("43826D1E-E718-42EE-BC55-A1E261C37BFE")), types=(c_int, c_void_p))
        def read(which):
            text = c_void_p()
            item.call(5, which, byref(text), types=(c_int, c_void_p))
            try: return wstring_at(text.value) if text else ""
            finally: desktop_icons.ole32.CoTaskMemFree(text)
        kind = wintypes.DWORD()
        item.call(6, FOLDER | STREAM, byref(kind), types=(wintypes.DWORD, c_void_p))
        path = read(WHOLE_PATH)
        if path.startswith("::"): # The computer, the bin and others that aren't files
            return {"name": read(SCREEN_NAME), "path": "", "is_folder": False, "special": {COMPUTER: "computer", BIN: "bin"}.get(path.upper(), "")}
        return {"name": os.path.basename(path), "path": path, "is_folder": kind.value & (FOLDER | STREAM) == FOLDER, "special": ""}
else:
    def about(icon): return {"name": "", "path": "", "is_folder": False, "special": ""}


def find_place(places):
    """The screen with the most icons, and all icons on it. Doesn't read any names."""
    icons = desktop_icons.find_icons()
    def on(place): return [i for i in icons if place.contains(i.left + i.width / 2, i.top + i.height / 2)]
    best = max(places, key=lambda place: len(on(place)), default=None)
    return (best, on(best)) if best and on(best) else (None, [])


def read_icons(icons, place, area, cols, rows, uses_names, size):
    """What make_realm() needs to know about each icon, and their pictures as {number: QPixmap}."""
    desktop_icons.place_pictures(icons, lambda icon: place.scale)
    found, pictures = [], {}
    icons = sorted(icons, key=lambda i: (i.left, i.top)) # Always the same order, so that a place keeps its key
    for number, icon in enumerate(icons):
        x, y = place.to_scaled(icon.left + icon.width / 2, icon.top + icon.height / 2)
        facts = {"name": "", "path": "", "is_folder": False, "special": ""}
        if uses_names:
            try: facts = about(icon)
            except OSError as e: print(f"Quest Icon Error: {e}")
        found.append({**facts, "x": int((x - area.left()) / area.width() * cols), "y": int((y - area.top()) / area.height() * rows), "icon": number})
        picture = desktop_icons.load_picture(icon, size)
        if picture is not None: pictures[number] = QPixmap.fromImage(picture)
    return found, pictures


def read_wallpaper(place, area):
    """The part of the wallpaper under the board, in real pixels, or None."""
    whole = desktop_icons.paint_wallpaper(desktop_icons.wallpaper(place.left, place.top), round(place.width), round(place.height))
    if whole is None: return None
    left, top = place.to_real(area.left(), area.top())
    return whole.copy(QRect(round(left - place.left), round(top - place.top), round(area.width() * place.scale), round(area.height() * place.scale)))


def find_caves():
    """(name, path) of the user's big folders. They become dungeons if the desktop has few folders."""
    paths = [QStandardPaths.writableLocation(getattr(QStandardPaths.StandardLocation, each)) for each in CAVES]
    home = os.path.normpath(os.path.expanduser("~"))
    return [(os.path.basename(path), path) for path in dict.fromkeys(map(os.path.normpath, filter(None, paths))) if path != home and os.path.isdir(path)]


def look_into(folder):
    """(name, size, is_folder, path) of what is in a folder. Only what Windows lists, without opening a file."""
    found, end = [], time.monotonic() + MOST_SECONDS
    try:
        with os.scandir(folder) as entries:
            for entry in entries:
                if len(found) >= MOST_FILES or time.monotonic() > end: break
                try:
                    if entry.name.startswith((".", "~$")) or entry.name.lower() in ("desktop.ini", "thumbs.db") or entry.is_symlink(): continue
                    facts = entry.stat(follow_symlinks=False)
                    if getattr(facts, "st_file_attributes", 0) & 0x406: continue # Hidden, a part of Windows, or a link
                    is_folder = entry.is_dir(follow_symlinks=False)
                    found.append((entry.name, 0 if is_folder else facts.st_size, is_folder, entry.path if is_folder else ""))
                except OSError: continue
    except OSError as e:
        print(f"Quest Folder Error: {type(e).__name__}") # Without the path, because the log is easy to share
    return found


class FolderReader(QThread):
    """Lists a folder in the background, because a slow disk would stop Digit."""
    done = pyqtSignal(list)

    def __init__(self, folder):
        super().__init__()
        self.folder = folder

    def run(self): self.done.emit(look_into(self.folder))
