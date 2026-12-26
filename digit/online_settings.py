"""Settings > Online: turns the online brain on, and keeps its key."""
from PyQt6.QtCore import Qt, QThread, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

import online_brain

ABOUT = """For hard questions, Digit can ask Google Gemini, which is much smarter than the AI on this computer. It only does that when you say so:

"ask online: why do cats purr?"
or just "ask online" to repeat your last question there.

What leaves this computer: that one question. Not the rest of the chat, and nothing Digit knows about you.

With a free key, Google may use your questions to improve its products, and people there may read them. So don't ask about private things."""


class Asker(QThread):
    """Asks online in the background, for the chat and for the test in Settings."""
    answered = pyqtSignal(str, bool) # The answer or the problem, and whether it worked

    def __init__(self, question, pet_name="Digit", key=None):
        super().__init__()
        self.question, self.pet_name, self.key = question, pet_name, key

    def run(self):
        try:
            text = online_brain.clean(online_brain.ask(self.question, self.pet_name, self.key))
            if online_brain.UNSURE.search(text): text += " Say \"look up\" and the topic, and I'll search the web for it."
            self.answered.emit(text or "My online brain didn't have an answer to that.", bool(text))
        except online_brain.OnlineError as e:
            self.answered.emit(str(e), False)
        except Exception as e:
            print(f"Online Brain Error: {e}")
            self.answered.emit("Something went wrong with my online brain.", False)


class OnlineSettings(QWidget):
    def __init__(self, config, start_thread):
        super().__init__()
        self.start_thread, self.asker = start_thread, None
        layout = QVBoxLayout(self)
        about = QLabel(ABOUT)
        about.setWordWrap(True)
        about.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(about)
        self.chk_on = QCheckBox("Let me ask questions online with Google Gemini")
        self.chk_on.setChecked(bool(config.get("online_brain", False)))
        layout.addWidget(self.chk_on)

        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setMaxLength(200)
        layout.addWidget(self.key)
        row = QHBoxLayout()
        self.btn_get, self.btn_test, self.btn_delete = QPushButton("Get a free key"), QPushButton("Test"), QPushButton("Delete key")
        self.btn_get.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(online_brain.KEY_PAGE)))
        self.btn_test.clicked.connect(self.test)
        self.btn_delete.clicked.connect(self.delete)
        for button in (self.btn_get, self.btn_test, self.btn_delete):
            button.setAutoDefault(False)
            row.addWidget(button)
        layout.addLayout(row)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.message)
        layout.addStretch()
        self.show_state()

    def show_state(self):
        has_key = bool(online_brain.read_key())
        self.btn_delete.setEnabled(has_key)
        self.key.setPlaceholderText("Your key is saved. Paste another one to replace it." if has_key else "Paste your key here. Windows keeps it, encrypted.")

    def test(self):
        self.btn_test.setEnabled(False)
        self.message.setText("Asking Gemini to say hello...")
        self.asker = Asker("Say hello in one short sentence.", key=self.key.text().strip() or None)
        self.asker.answered.connect(self.show_test)
        self.start_thread(self.asker)

    def show_test(self, text, worked):
        self.btn_test.setEnabled(True)
        self.message.setText(f"It works. Gemini says: {text}" if worked else text)

    def delete(self):
        online_brain.delete_key()
        self.key.clear()
        self.message.setText("The key is deleted from this computer.")
        self.show_state()

    def save(self, config):
        config["online_brain"] = self.chk_on.isChecked()
        key = self.key.text().strip()
        if key:
            try:
                online_brain.save_key(key)
            except OSError as e:
                print(f"Online Key Error: {e}")
