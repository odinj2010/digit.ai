"""Lets Digit's own chess brain practice in the background, and shows how it is getting on.

The practice is a separate, low-priority program (chess_core.py), so Digit never waits for it. It
only runs while nobody uses the computer, it isn't on battery and there is memory to spare, and
it ends within a moment when any of that changes.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil
from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QCheckBox, QLabel, QVBoxLayout, QWidget

import chess_core
import typing_sense

HERE = Path(__file__).resolve().parent
IDLE_MINUTES = 3
FREE_MB = 500 # The practice itself takes about 65
KEEPS_MB = 300 # While it runs, this much has to stay free


def idle_seconds():
    """Since the last key or mouse movement anywhere, or None if this computer can't tell."""
    if not typing_sense.IS_WINDOWS: return None
    import ctypes
    class LastInput(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint), ("time", ctypes.c_uint)]
    last = LastInput(ctypes.sizeof(LastInput), 0)
    # Its own copies of the libraries, because typing_sense.py sets other types on its ones
    if not ctypes.WinDLL("user32").GetLastInputInfo(ctypes.byref(last)): return None
    return ((ctypes.WinDLL("kernel32").GetTickCount() - last.time) & 0xFFFFFFFF) / 1000


def waits_for_quiet(pet):
    """Why Digit can't learn anything in the background now, or "" if it can: the one rule for all learning."""
    if not pet.config.get("core_learning", True): return "Learning is off."
    idle = idle_seconds()
    if idle is None: idle = time.time() - pet.last_activity_time
    if idle < IDLE_MINUTES * 60 or pet.chat_bubble.isVisible() or pet.is_thinking():
        return f"Waiting until you have been away for {IDLE_MINUTES} minutes."
    battery = psutil.sensors_battery()
    if battery and not battery.power_plugged: return "Waiting for the charger."
    if typing_sense.is_full_screen(): return "Waiting, because a program fills the screen."
    return ""


class Training(QObject):
    CHECK_MS = 2000

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet
        self.process = None
        self.leaving = None # The one that was told to stop, while it still saves
        self.games_before = 0
        self.why_not = "" # What it waits for, for Settings
        self.failures = 0
        self.others_turn = False # Set while Digit learns something else, because there isn't memory for both
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(self.CHECK_MS)

    @property
    def is_running(self):
        return self.process is not None and self.process.poll() is None

    def waits_for(self):
        """Why it can't practice now, or "" if it can."""
        pet = self.pet
        if not pet.config.get("chess_learning", True): return "Paused."
        if self.failures >= 3: return "It stopped because of an error. Digit's log has the details."
        if pet.chess and pet.chess.is_open: return "Waiting, because the chess board is open."
        away = waits_for_quiet(pet)
        if away: return away
        if self.others_turn: return "Waiting, because Digit is learning something else."
        if psutil.virtual_memory().available / 1e6 < (KEEPS_MB if self.is_running else FREE_MB): return "Waiting for more free memory."
        return ""

    def check(self):
        if self.process is not None and not self.is_running:
            if self.process.returncode: # It ended by itself
                self.failures += 1
                print(f"Chess Training Error: it ended with code {self.process.returncode}")
            self.process = None
        self.why_not = self.waits_for()
        if self.why_not: self.stop()
        elif not self.is_running and (self.leaving is None or self.leaving.poll() is not None): self.start()

    def start(self):
        python = Path(sys.executable)
        if python.name.lower() == "pythonw.exe" and python.with_name("python.exe").exists(): python = python.with_name("python.exe")
        flags = subprocess.CREATE_NO_WINDOW | subprocess.IDLE_PRIORITY_CLASS if os.name == "nt" else 0
        surroundings = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
        try:
            self.process = subprocess.Popen([str(python), str(HERE / "chess_core.py"), str(chess_core.FOLDER.resolve())], stdin=subprocess.PIPE,
                                            cwd=os.getcwd(), env=surroundings, creationflags=flags)
        except OSError as e:
            self.failures += 1
            print(f"Chess Training Error: {e}")
            return
        self.games_before = chess_core.load_facts()["games"]
        print("Chess training started.")

    def stop(self, wait=False):
        """Closes its input, after which it saves and ends."""
        if self.process is None: return
        process, self.process = self.process, None
        self.leaving = process
        try: process.stdin.close()
        except OSError: pass
        if wait:
            try: process.wait(5)
            except subprocess.TimeoutExpired: process.kill() # Its files are replaced whole, so nothing breaks
        print("Chess training stopped.")

    def dream(self):
        """What Digit says after practicing while the user was away, or None. Only once each time."""
        games = chess_core.load_facts()["games"]
        more, self.games_before = games - self.games_before if self.games_before else 0, 0
        if more < 200: return None
        return f"I dreamed about chess again. {more:,} games, and I was both players."


class Curve(QWidget):
    """The brain's level over the games it has played."""

    def __init__(self):
        super().__init__()
        self.history = []
        self.setMinimumHeight(130)

    def show_history(self, history):
        self.history = history
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#1d2733"))
        box = QRectF(self.rect()).adjusted(44, 12, -14, -24)
        painter.setPen(QColor("#9db4c9"))
        if len(self.history) < 2:
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "The curve starts with the first test.")
            return
        top = max(700, max(level for _, level in self.history) + 100)
        most = max(1, self.history[-1][0])
        for level in range(0, int(top), 300):
            y = box.bottom() - box.height() * level / top
            painter.setPen(QPen(QColor(255, 255, 255, 30), 1))
            painter.drawLine(QPointF(box.left(), y), QPointF(box.right(), y))
            painter.setPen(QColor("#9db4c9"))
            painter.drawText(QRectF(0, y - 8, 38, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(level))
        painter.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 18), Qt.AlignmentFlag.AlignRight, f"{most:,} games")
        painter.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 18), Qt.AlignmentFlag.AlignLeft, "0")
        points = [QPointF(box.left() + box.width() * games / most, box.bottom() - box.height() * level / top) for games, level in self.history]
        painter.setPen(QPen(QColor("#63ecff"), 2.2))
        painter.drawPolyline(QPolygonF(points))
        painter.setBrush(QColor("#63ecff"))
        painter.drawEllipse(points[-1], 3.5, 3.5)


class Progress(QWidget):
    """How far the brain is, with a switch to pause it. In Settings, under Chess."""

    def __init__(self, name, config, training):
        super().__init__()
        self.name, self.training = name, training
        self.facts, self.state = QLabel(), QLabel()
        for label in (self.facts, self.state): label.setWordWrap(True)
        self.curve = Curve()
        self.learns = QCheckBox("Learn while I'm away and the charger is in")
        self.learns.setChecked(config.get("chess_learning", True))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for widget in (self.facts, self.curve, self.learns, self.state): layout.addWidget(widget)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def refresh(self):
        facts = chess_core.load_facts()
        history = facts["history"]
        level = f"Its level is about {history[-1][1]}. A beginner is about 600." if len(history) > 1 else "It only knows the rules so far."
        studied = f" It also studied {facts['studied']} of your games." if facts["studied"] else ""
        minutes = facts["seconds"] / 60
        practice = f"{minutes / 60:.1f} hours" if minutes >= 90 else f"{minutes:.0f} minute{'' if round(minutes) == 1 else 's'}"
        self.facts.setText(f"<b>{self.name}</b> has played {facts['games']:,} games against itself, in {practice}. {level}{studied}")
        self.curve.show_history(history)
        self.state.setText("Learning right now." if self.training.is_running else self.training.why_not)
