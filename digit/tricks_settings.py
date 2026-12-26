"""Settings > Tricks: what the user taught Digit, to see, change, try, add or delete."""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

import tricks


def _wrapped(text=""):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText) # It can hold what the user wrote
    return label


class TricksSettings(QWidget):
    """Changes count right away, not only after Save & Apply."""

    def __init__(self, pet):
        super().__init__()
        self.pet, self.tricks, self.book = pet, pet.tricks, pet.tricks.book
        layout = QVBoxLayout(self)
        layout.addWidget(_wrapped(f"Teach me in the chat or by voice: \"{tricks.EXAMPLE}\". Or add a trick here. Double-click one to change it."))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["When you say", "I do this, step by step"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setWordWrap(True)
        self.table.itemChanged.connect(self.change)
        layout.addWidget(self.table)

        row = QHBoxLayout()
        self.btn_try, self.btn_delete = QPushButton("Try selected"), QPushButton("Delete selected")
        self.btn_try.clicked.connect(self.try_out)
        self.btn_delete.clicked.connect(self.delete)
        for button in (self.btn_try, self.btn_delete): row.addWidget(button)
        layout.addLayout(row)

        form = QFormLayout()
        self.phrase, self.steps = QLineEdit(), QLineEdit()
        self.phrase.setMaxLength(tricks.LONGEST_PHRASE)
        self.phrase.setPlaceholderText("movie time")
        self.steps.setPlaceholderText("turn the volume down, open Netflix, say enjoy the show")
        form.addRow("When you say:", self.phrase)
        form.addRow("I should:", self.steps)
        layout.addLayout(form)
        self.btn_add = QPushButton("Add trick")
        self.btn_add.clicked.connect(self.add)
        layout.addWidget(self.btn_add)
        for button in (self.btn_try, self.btn_delete, self.btn_add): button.setAutoDefault(False) # Enter in a text field shouldn't press one
        self.steps.returnPressed.connect(self.add)
        self.message = _wrapped()
        layout.addWidget(self.message)
        self.fill()

    def fill(self):
        self.table.blockSignals(True)
        self.shown = list(self.book.tricks)
        self.table.setRowCount(len(self.shown))
        for i, trick in enumerate(self.shown):
            steps, problems = self.tricks._read(trick)
            for column, text in enumerate((trick["phrase"], self.as_text(trick["steps"]))):
                item = QTableWidgetItem(("⚠ " if column and problems else "") + text)
                item.setToolTip("\n".join([f"{n}. {step.label}" for n, step in enumerate(steps, 1)] + [why for _, why in problems]))
                self.table.setItem(i, column, item)
        self.table.resizeRowsToContents()
        self.table.blockSignals(False)

    @staticmethod
    def as_text(steps):
        """The steps in one line that read_steps() splits in the same way."""
        parts = []
        for step in steps:
            said = tricks.SAY.fullmatch(step)
            parts.append(f"say \"{said[1].strip(' \"')}\"" if said and "\"" not in said[1].strip(" \"") and not step.lower().startswith("tell") else step)
        return ", ".join(parts)

    def store(self, phrase, text, old=None):
        """Checks and saves a trick. Says what is wrong if it can't."""
        phrase = tricks.commands._strip_politeness(tricks._plain(phrase), self.tricks.pet_name).strip(" ,.;:!?\"“”")
        reader = self.tricks.reader()
        same = self.book.find(phrase, self.tricks.pet_name)
        if same is not None and same is not old: return self.tell(f"You already have a trick for \"{phrase}\".")
        problem = "" if same else reader.phrase_problem(phrase)
        if problem: return self.tell(problem)
        steps, problems = reader.read_steps(text.replace("⚠", ""))
        if problems: return self.tell(" ".join(dict.fromkeys(why for _, why in problems)))
        if not steps: return self.tell("Tell me what I should do.")
        if old is None and len(self.book.tricks) >= tricks.MOST_TRICKS: return self.tell(f"I can't keep more than {tricks.MOST_TRICKS} tricks.")
        if not self.book.put(phrase, steps, self.tricks.pet_name, old): return self.tell("I couldn't save that. Is the disk full?")
        self.message.setText(f"Saved. When you say \"{phrase}\", I {tricks.join([step.label for step in steps])}.")
        return True

    def tell(self, problem):
        self.message.setText(problem)
        return False

    def add(self):
        if self.store(self.phrase.text(), self.steps.text()):
            self.phrase.clear()
            self.steps.clear()
            self.fill()

    def change(self, item):
        row = item.row()
        self.store(self.table.item(row, 0).text(), self.table.item(row, 1).text(), self.shown[row])
        QTimer.singleShot(0, self.fill) # Shows it as it was saved

    def selected(self):
        return [self.shown[row] for row in sorted({index.row() for index in self.table.selectedIndexes()})]

    def try_out(self):
        chosen = self.selected()
        if not chosen: return self.tell("Select a trick first.")
        self.message.setText(f"Trying \"{chosen[0]['phrase']}\"...")
        self.pet.say(*self.tricks.start(chosen[0]))

    def delete(self):
        chosen = self.selected()
        if not chosen: return self.tell("Select a trick first.")
        if self.book.remove(chosen): self.message.setText("Deleted.")
        else: self.tell("I couldn't save that. Is the disk full?")
        self.fill()
