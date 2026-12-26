"""Settings > Core 01: what Digit's brain has learned, to see, correct or delete, and its switches."""
import time

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget

import core
import curiosity
import diary
import mimic
import plant
import reading


def _wrapped(text=""):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText) # It can hold what the user wrote
    return label


class DiaryPage(QWidget):
    """What Digit and the user did, to read, correct and delete. Changes count right away."""

    def __init__(self, book):
        super().__init__()
        self.book, self.shown = book, None
        inside = QVBoxLayout(self)
        inside.addWidget(_wrapped("What the two of us did, such as chess, battles and games. Say \"show me your day\" to hear about it."))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["When", "What happened (double-click to correct it)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setWordWrap(True)
        self.table.itemChanged.connect(self.correct)
        inside.addWidget(self.table)
        buttons = QHBoxLayout()
        self.btn_delete, self.btn_clear = QPushButton("Delete selected"), QPushButton("Clear the diary...")
        self.btn_delete.clicked.connect(self.delete)
        self.btn_clear.clicked.connect(self.clear)
        buttons.addWidget(self.btn_delete)
        buttons.addWidget(self.btn_clear)
        inside.addLayout(buttons)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def refresh(self):
        with self.book.lock: moments = self.book.moments[::-1]
        state = [(m["when"], m["text"]) for m in moments]
        if state == self.shown or self.table.state() == QTableWidget.State.EditingState: return
        self.shown, self.rows = state, moments
        self.table.blockSignals(True)
        self.table.setRowCount(len(moments))
        for i, moment in enumerate(moments):
            day = diary.day_name(diary.day_of(moment["when"]), time.time()).removeprefix("on ")
            when = QTableWidgetItem(f"{day[:1].upper() + day[1:]}, {diary.clock(moment['when'])}")
            when.setFlags(when.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(i, 0, when)
            self.table.setItem(i, 1, QTableWidgetItem(moment["text"]))
        self.table.resizeRowsToContents()
        self.table.blockSignals(False)

    def correct(self, item):
        moment, text = self.rows[item.row()], item.text().strip()
        if text and text != moment["text"]: self.book.change(moment, text)
        self.shown = None # Shows it as it was saved
        QTimer.singleShot(0, self.refresh)

    def delete(self):
        self.book.delete([self.rows[row] for row in {index.row() for index in self.table.selectedIndexes()}])
        self.refresh()

    def clear(self):
        if not self.book.moments: return
        question = "Clear the whole diary? This can't be undone."
        if QMessageBox.question(self, "Clear the diary", question) != QMessageBox.StandardButton.Yes: return
        self.book.clear()
        self.refresh()


class CoreSettings(QWidget):
    """Changes to the list count right away, the switches when the user saves."""

    def __init__(self, config, pet, chess_progress=None):
        super().__init__()
        self.pet, self.core = pet, pet.chat_bubble.memory_manager.core
        self.chess_progress = chess_progress
        layout = QVBoxLayout(self)
        self.learns = QCheckBox(f"{core.NAME} learns from our chats and how I react")
        self.learns.setChecked(config.get("core_learning", True))
        layout.addWidget(self.learns)
        layout.addWidget(_wrapped("It learns only from what you say to Digit, never from what you type elsewhere, and it all stays on this computer. "
                                  "It goes over the chats while Digit sleeps and the charger is in."))
        self.state = _wrapped()
        layout.addWidget(self.state)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        # --- What it knows ---
        page = QWidget()
        inside = QVBoxLayout(page)
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["About", "What I know (double-click to correct it)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setWordWrap(True)
        self.table.itemChanged.connect(self.correct)
        inside.addWidget(self.table)
        buttons = QHBoxLayout()
        self.btn_forget, self.btn_forget_all = QPushButton("Forget selected"), QPushButton("Forget everything...")
        self.btn_forget.clicked.connect(self.forget)
        self.btn_forget_all.clicked.connect(self.forget_all)
        buttons.addWidget(self.btn_forget)
        buttons.addWidget(self.btn_forget_all)
        inside.addLayout(buttons)
        tabs.addTab(page, "You")

        tabs.addTab(DiaryPage(self.core.diary), "Diary")
        tabs.addTab(reading.LibraryPage(pet.reading), "Library")
        tabs.addTab(mimic.PhrasesPage(self.core.phrases), "Phrases")
        tabs.addTab(curiosity.InterestsPage(pet.curiosity), "Interests")
        if pet.plant.may_have_one: tabs.addTab(plant.LessonsPage(pet.plant), "Plant")

        # --- What the user enjoys ---
        page = QWidget()
        inside = QVBoxLayout(page)
        self.taste, self.habits = _wrapped(), _wrapped()
        inside.addWidget(self.taste)
        inside.addWidget(self.habits)
        inside.addStretch()
        tabs.addTab(page, "What you like")

        if chess_progress: tabs.addTab(chess_progress, "Chess")
        self.shown = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def refresh(self):
        with self.core.lock:
            rows = [("fact", f) for f in reversed(self.core.facts)] + [("fix", f) for f in reversed(self.core.fixes)]
            state = [(kind, f.get("text") or f.get("right")) for kind, f in rows]
            reactions, accuracy = list(self.core.taste.reactions), self.core.taste.accuracy
        if state != self.shown and self.table.state() != QTableWidget.State.EditingState:
            self.shown = state
            self.fill(rows)
        learner = self.pet.learner
        self.state.setText("Going over our chats right now." if learner.is_running else
                           "Up to date." if not self.core.learning or not learner.memory.has_new else f"There is something new to go over. {learner.why_not}")

        liked = sum(r[2] for r in reactions)
        text = (f"A small neural network learns what you enjoy from your reactions: the thumbs in the chat, and words such as \"haha\" or \"not funny\". "
                f"So far there are {len(reactions)}: {liked} good and {len(reactions) - liked} bad. ")
        if not self.core.taste.ready(): text += "It starts choosing once it has 4, with at least one of each."
        elif accuracy is None: text += "It already helps to choose jokes and comebacks. With 4 of each, I can show how often it's right."
        else: text += f"Tested on reactions it hadn't seen, it was right {accuracy:.0%} of the time. Guessing would be about 50%."
        self.taste.setText(text)
        habits = self.core.habits()
        self.habits.setText("\n".join(["What I noticed:"] + [f"- {habit}" for habit in habits]) if habits else "I haven't noticed any habits yet.")

    def fill(self, rows):
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for i, (kind, entry) in enumerate(rows):
            day = time.strftime("%B %d, %Y", time.localtime(entry["when"])) if entry["when"] else "earlier"
            if kind == "fact":
                about, text = core.KINDS.get(entry["kind"], "Other"), entry["text"] if entry["kind"] == "wish" else core.to_user(entry["text"])
                hint = (f"You said: \"{entry['said']}\"\n" if entry["said"] else "") + (f"Before: {core.to_user(entry['before'])}\n" if entry["before"] else "") + day
            else: about, text, hint = "Corrections", entry["right"], f"You asked: \"{entry['asked']}\"\n{day}"
            for column, words in enumerate((about, text)):
                item = QTableWidgetItem(words)
                item.setToolTip(hint)
                item.setData(Qt.ItemDataRole.UserRole, (kind, entry))
                if column == 0: item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(i, column, item)
        self.table.resizeRowsToContents()
        self.table.blockSignals(False)

    def _entry(self, row):
        """The real entry behind a row. Qt hands out copies."""
        kind, copy = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        with self.core.lock: entries = self.core.facts if kind == "fact" else self.core.fixes
        return kind, next((e for e in entries if e == copy), None)

    def correct(self, item):
        kind, entry = self._entry(item.row())
        text = item.text().strip()
        if entry is not None and text:
            if kind == "fix":
                with self.core.lock: entry["right"] = text
                self.core.save()
            elif text != core.to_user(entry["text"]):
                from core_chat import as_fact
                if entry["said"]: self.pet.chat_bubble.memory_manager.forget(lambda said, old=entry["said"]: said == old)
                self.core.change_fact(entry, text if entry["kind"] == "wish" else as_fact(from_user_view(text)))
        self.shown = None # Shows it as it was saved
        QTimer.singleShot(0, self.refresh)

    def forget(self):
        rows = {index.row() for index in self.table.selectedIndexes()}
        entries = [self._entry(row) for row in rows]
        facts, fixes = [e for kind, e in entries if kind == "fact" and e], [e for kind, e in entries if kind == "fix" and e]
        self.pet.chat_bubble.core_chat._drop(facts, fixes, lambda text: False)
        self.refresh()

    def forget_all(self):
        question = QMessageBox(QMessageBox.Icon.Warning, core.NAME, "Forget everything about you, all reactions, the diary and all old chat memories? This can't be undone.\n\nChess practice and what it learned about plants stay.",
                               QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, self)
        question.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if question.exec() == QMessageBox.StandardButton.Yes: self.pet.chat_bubble.core_chat.forget_everything()
        question.deleteLater()
        self.refresh()

    def save(self, config):
        config["core_learning"] = self.learns.isChecked()
        if self.chess_progress: config["chess_learning"] = self.chess_progress.learns.isChecked()


def from_user_view(text):
    """"Your sister is here, you like her" as the user would say it: "My sister is here, I like her"."""
    import re
    text = re.sub(r"\byour\b", "my", text, flags=re.IGNORECASE)
    text = re.sub(r"\byou are\b|\byou're\b", "I am", text, flags=re.IGNORECASE)
    return re.sub(r"\byou\b", "I", text, flags=re.IGNORECASE)
