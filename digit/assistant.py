"""Digit as an assistant: to-dos and reminders (planner.py), help with copied text (clip_help.py), the rundown and
the weather (rundown.py) and the focus buddy (focus.py). This file connects them to Digit's window and chat.

Only ChatBubble.send_message() and Digit's own menu give text to answer(), so nothing but the user's own words
can read the clipboard or change the list. What is said here is marked as "local" in the chat, so it never goes
to an online model.
"""
import math
import re
import time
from datetime import datetime

from PyQt6.QtCore import QObject, QTimer
from PyQt6.QtWidgets import QApplication, QCheckBox, QFormLayout, QLabel, QLineEdit, QSpinBox, QWidget

import clip_help
import commands

import focus
import planner
import rundown
import typing_sense

CLIP_MENU = [("Explain it", "explain this"), ("Shorten it", "shorten this"), ("Key points", "give me the key points of this"), ("Fix the spelling", "fix this"),
             ("Make it nicer", "make this friendlier"), ("Write a reply", "write a reply to this"), ("Read it to me", "read this to me")]
READING_LIMIT = 700 # Characters that Digit reads out loud


def plain(text, pet_name):
    text = commands._strip_politeness(re.sub(r"\s+", " ", text.replace("’", "'")), pet_name)
    return re.sub(r"^(?:i (?:want|need) you to|i'd like you to|go ahead and)\s+", "", text, flags=re.IGNORECASE)


def understands(text, pet_name="Digit"):
    """Whether a message is a request for this module. Looks only at the words and changes nothing."""
    said = plain(text, pet_name)
    patterns = [*planner.ADD, planner.SHOW, planner.CLEAR, *planner.REMOVE, *planner.TIMER, planner.ALARM, planner.CANCEL, planner.SNOOZE, planner.SHOW_REMINDERS, planner.REMIND,
                rundown.ASK, rundown.AUTO_ON, rundown.AUTO_OFF, rundown.WEATHER, rundown.CITY, rundown.WITH_WEATHER,
                *focus.START, focus.PAUSE, focus.RESUME, focus.STOP, focus.HOW_LONG, focus.BREAK, focus.HIDE_TIME, focus.SHOW_TIME, focus.TODAY]
    return bool(planner._match(patterns, said) or rundown.find_day(said) or clip_help.find_request(text, pet_name))


class Assistant(QObject):
    LOOK_MS = 10000 # How often it asks itself whether to give the morning's rundown

    def __init__(self, pet, save_json, start_thread, speak):
        super().__init__(pet)
        self.pet, self.start_thread, self.speak = pet, start_thread, speak
        self.plan = planner.Planner(save_json)
        self.focus = focus.Focus(pet, self.plan, self.tell)
        self.plan.changed = self.wait_for_next
        self.clip = clip_help.LastAnswer()
        self.said_last = "" # So a "yes" is only about the question right before it
        self.asked_city = False
        self.asked_day = 0 # The day that the question about the city was for, in days from today
        self.worker = None
        self.closing = QTimer(self) # Closes the chat when a focus session starts
        self.closing.setSingleShot(True)
        self.closing.timeout.connect(self.close_chat)
        self.reminder_timer = QTimer(self)
        self.reminder_timer.setSingleShot(True)
        self.reminder_timer.timeout.connect(self.ring)
        self.look_timer = QTimer(self)
        self.look_timer.timeout.connect(self.look)
        self.look_timer.start(self.LOOK_MS)
        self.started = time.monotonic()
        QTimer.singleShot(4000, self.ring_missed)

    @property
    def chat(self): return self.pet.chat_bubble

    @property
    def pet_name(self): return self.pet.config.get("pet_name", "Digit")

    # --- The user says something ---

    def answer(self, text):
        """Handles a message if it is for the assistant. Returns whether it was."""
        history = self.chat.chat_history
        if not history or history[-1]["content"] != self.said_last:
            self.forget_questions()
        asked_city, self.asked_city = self.asked_city, False
        self.closing.stop()
        said, playing = plain(text, self.pet_name), bool(self.chat.games.game)

        request = clip_help.find_request(text, self.pet_name, self.clip.is_next and self.clip.is_recent() and not playing)
        if request:
            self.hear(text)
            self.help_with_text(request)
            return True
        self.clip.is_next = False

        answer = self.answer_about_day(text, said, asked_city)
        if answer is None and not (playing and planner._match([focus.PAUSE, focus.RESUME, focus.STOP, focus.HOW_LONG], said)): answer = self.focus.answer(said)
        if answer is None and not playing: answer = self.plan.answer(text, self.pet_name)
        elif answer is None and understands(text, self.pet_name): answer = self.plan.answer(text, self.pet_name) # In a riddle, "it is done" may be a guess
        if answer is None: return False
        self.hear(text)
        if answer != "later": self.reply(answer)
        return True

    def forget_questions(self):
        self.plan.pending, self.plan.shown_list = None, False
        self.asked_city = self.focus.offers_break = self.clip.is_next = False

    def hear(self, text):
        self.chat.tidier.forget() # A "yes" isn't about its plan anymore
        self.chat.games.offer = self.chat.core_chat.pending = None
        self.chat.chat_history.append({"role": "user", "content": text, "local": True})

    def reply(self, answer):
        """Shows an Answer in the chat, says it and acts it out."""
        chat = self.chat
        if answer.shown: chat.append_message("ai", answer.shown)
        chat.show_reply(answer.text, answer.emotion)
        chat.chat_history[-1]["local"] = True
        self.said_last = chat.chat_history[-1]["content"]
        self.act(answer)
        if answer.closes: self.closing.start(4000)

    def act(self, answer):
        body = self.pet.body
        if answer.move and body and not self.focus.is_active: body.play(answer.move)
        if answer.celebrates and not typing_sense.is_full_screen(): self.pet.weapons.celebrate()

    def close_chat(self):
        if not self.chat.input.text() and self.chat.input.isEnabled(): self.chat.hide()

    def tell(self, answer):
        """Digit says something that the user asked for earlier, such as a reminder."""
        pet, chat = self.pet, self.chat
        if pet.is_sleeping: pet.wake_up(force=True)
        self.forget_questions()
        chat.games.offer = chat.core_chat.pending = None
        pet.show_chat()
        if answer.shown: chat.append_message("ai", answer.shown)
        chat.add_remark(answer.text)
        chat.showed("", "") # Not something to like or dislike
        chat.chat_history[-1]["local"] = True
        self.said_last = chat.chat_history[-1]["content"]
        pet.say(answer.text, answer.emotion)
        self.act(answer)

    # --- Reminders ---

    def wait_for_next(self):
        """Looks at the clock at least every minute, so it is also on time after the computer slept."""
        self.reminder_timer.stop()
        if self.plan.reminders:
            left = self.plan.reminders[0]["when"] - time.time()
            self.reminder_timer.start(math.ceil(max(0.05, min(left, 60)) * 1000))

    def ring(self):
        due = self.plan.take_due()
        self.wait_for_next()
        if not due: return
        late = [r for r in due if time.time() - r["when"] > 300]
        texts = [r["text"] or "Time's up!" for r in due]
        shown = "\n".join(f"⏰ {text}{f' (it was for {self.when_text(r)})' if r in late else ''}" for text, r in zip(texts, due))
        if len(due) == 1: spoken = texts[0] if due[0]["timer"] and not due[0]["text"] else f"Time's up: {texts[0]}" if due[0]["timer"] else f"Reminder: {texts[0]}"
        else: spoken = f"{len(due)} reminders: {'; '.join(texts)}"
        if late: spoken = f"You missed something while I was away. {spoken}"
        if spoken[-1] not in ".!?": spoken += "."
        self.tell(planner.Answer(spoken, "surprised" if late else "happy", shown=shown, move="wave"))

    def ring_missed(self):
        self.ring()

    @staticmethod
    def when_text(reminder):
        when, now = datetime.fromtimestamp(reminder["when"]), datetime.now()
        return planner.clock_text(when) if when.date() == now.date() else f"{when:%A} {planner.clock_text(when)}"

    # --- The day and the weather ---

    def answer_about_day(self, text, said, asked_city):
        """An Answer, "later" if it comes from a thread, or None."""
        config, match = self.pet.config, planner._match
        if asked_city:
            if planner.NO.fullmatch(said): return planner.Answer("Okay, no weather then.", "relaxed")
            city = rundown.read_city(said) if not understands(text, self.pet_name) else ""
            if city and self.asked_day:
                self.set("weather_city", city)
                return self.look_up_day(city, self.asked_day)
            if city: return self.set_city(city, show=True)
        if match(rundown.AUTO_ON, said):
            self.set("rundown_auto", True)
            return planner.Answer("Deal! Each morning, when you first use the computer, I'll tell you what's on. Say \"stop the morning rundown\" if you get tired of it.", "happy", move="nod")
        if match(rundown.AUTO_OFF, said):
            self.set("rundown_auto", False)
            return planner.Answer("Okay, only when you ask.", "neutral", move="nod")
        found = match(rundown.WITH_WEATHER, said)
        if found:
            self.set("rundown_weather", not found["off"])
            if found["off"]: return planner.Answer("Okay, no weather in your rundown.", "neutral", move="nod")
            if not config.get("weather_city"): return self.ask_city()
            return planner.Answer(f"Done. For each rundown, I'll ask wttr.in about {config['weather_city']}. That needs the internet.", "happy", move="nod")
        found = match(rundown.CITY, said)
        if found and rundown.read_city(found["city"]): return self.set_city(rundown.read_city(found["city"]), show="weather" in said.lower() and said.lower().startswith("use"))
        if match(rundown.ASK, said):
            self.begin_rundown()
            return "later"
        other_day = rundown.find_day(said)
        if other_day:
            days, city = other_day
            if days < -rundown.MOST_DAYS_BACK or days > rundown.MOST_DAYS_AHEAD: return planner.Answer("I don't know. That's further away than my weather goes.", "neutral")
            if not city and not config.get("weather_city"): return self.ask_city(days)
            return self.look_up_day(city or config["weather_city"], days)
        if match(rundown.WEATHER, said):
            if not config.get("weather_city"): return self.ask_city()
            self.pet.execute_command(f"{{{{WEATHER: {config['weather_city']}}}}}")
            return planner.Answer("Let me stick my head out of the window...", "happy")
        return None

    def set(self, name, value):
        self.pet.config[name] = value
        self.pet.save_config()

    def look_up_day(self, city, days):
        """The weather of another day. The answer comes from a thread."""
        self.worker = self.chat.ai_thread = rundown.DayWorker(city, days) # Counts as thinking, so Open Mic waits
        self.worker.ready.connect(lambda weather: self.reply(planner.Answer(weather, "surprised" if weather == rundown.NO_WEATHER else "neutral")))
        self.pet.set_sprite("thinking")
        self.start_thread(self.worker)
        return "later"

    def ask_city(self, days=0):
        self.asked_city, self.asked_day = True, days
        return planner.Answer("For which city? I'll remember it. I look it up online, at wttr.in, and only when you ask.")

    def set_city(self, city, show=False):
        self.set("weather_city", city)
        if show:
            self.pet.execute_command(f"{{{{WEATHER: {city}}}}}")
            return planner.Answer(f"{city}, got it. Checking...", "happy")
        return planner.Answer(f"{city}, got it. Now just ask \"what's the weather\".", "happy", move="nod")

    def begin_rundown(self, by_itself=False):
        config = self.pet.config
        today = datetime.now().date().isoformat()
        if self.plan.rundown_day != today and datetime.now().hour in rundown.MORNING:
            self.plan.rundown_day = today # Not again by itself
            self.plan.save()
        self.worker = rundown.RundownWorker(config.get("weather_city", "") if config.get("rundown_weather") else "")
        self.worker.ready.connect(lambda weather, notes: self.give_rundown(weather, notes, by_itself))
        if not by_itself:
            self.pet.set_sprite("thinking")
            self.chat.ai_thread = self.worker # Counts as thinking, so Open Mic waits
        self.start_thread(self.worker)

    def give_rundown(self, weather, notes, by_itself):
        last_words = self.pet.banter.pick([("happy", line) for line in rundown.LAST_WORDS])[1]
        hint = "" if by_itself or self.pet.config.get("rundown_weather") else "Want the weather here too? Say \"add the weather to my rundown\". It needs the internet."
        says, shows = rundown.compose(self.plan, self.pet.config.get("user_name", ""), weather, notes, last_words, hint)
        answer = planner.Answer(says, "happy", shown=shows, move="wave")
        if by_itself: self.tell(answer)
        else: self.reply(answer)

    def look(self):
        """The morning's rundown by itself, if the user turned that on: once a day, when they are there and nothing is in the way."""
        pet, now = self.pet, datetime.now()
        if not pet.config.get("rundown_auto") or now.hour not in rundown.MORNING or self.plan.rundown_day == now.date().isoformat(): return
        if time.monotonic() - self.started < 15 or time.time() - pet.last_activity_time > 30 or pet.typing.watch.is_typing or typing_sense.is_full_screen(): return
        if self.focus.is_active or pet.is_busy() or QApplication.activeModalWidget() or QApplication.activePopupWidget(): return
        self.begin_rundown(by_itself=True)

    # --- Copied text ---

    def help_with_text(self, request):
        chat, pet = self.chat, self.pet
        if request.task == "copy":
            QApplication.clipboard().setText(self.clip.text)
            self.reply(planner.Answer("Copied. Paste it with Ctrl+V.", "happy", move="nod"))
            self.clip.is_next = True
            return
        if request.follows: text, problem = self.clip.source if request.task in ("simple", "style", "translate") else self.clip.text, ""
        elif request.text: text, problem = request.text, "" # It came with the request
        else:
            if request.task != "show" and pet.reading.take_copied(QApplication.clipboard().mimeData()): return # The user copied a file
            text, problem = clip_help.read_clipboard()
            problem = problem or clip_help.problem_with(text)
        if problem:
            self.reply(planner.Answer(problem, "surprised"))
            return
        if not request.follows and not request.text: chat.append_message("ai", clip_help.preview(text))
        if request.task == "translate" and "language" not in request.details: request.details["language"] = "English"
        words = len(text.split())
        if request.task == "show": self.reply(planner.Answer("That's what you copied."))
        elif request.task == "count": self.reply(planner.Answer(f"{words} word{'' if words == 1 else 's'} and {len(text)} characters."))
        elif request.task == "read":
            part = text if len(text) <= READING_LIMIT else clip_help.split_text(text, clip_help.tokens(text[:READING_LIMIT]))[0]
            self.reply(planner.Answer("I'm muted, so I can't read out loud. Say \"unmute\" first." if pet.config.get("muted") else "Okay, listen!" if part == text else "It's long, so I'll read you the first part."))
            if not pet.config.get("muted"): self.speak(part)
        else:
            self.clip = clip_help.LastAnswer("", text)
            pet.set_sprite("thinking")
            brain = chat.ai_thread = clip_help.ClipBrain(request, text, pet.config.get("chat_model", "llama3.2"), self.pet_name)
            brain.done.connect(lambda result, remark: self.show_result(request.task, text, result, remark))
            brain.failed.connect(lambda problem: self.reply(planner.Answer(problem, "sad")))
            self.start_thread(brain)
            return
        self.clip = clip_help.LastAnswer(text, text)

    def show_result(self, task, source, result, remark):
        self.clip = clip_help.LastAnswer(result, source)
        if task in clip_help.REWRITES: # To be pasted, so it isn't read out
            line = clip_help.LINES[task]
            if task == "fix" and result.split() == source.split(): line = "I found nothing to fix. Show-off."
            self.reply(planner.Answer(f"{remark} {line}".strip(), "happy", shown=result))
        else: self.reply(planner.Answer(f"{result} {remark}".strip() if task != "points" else remark or "Those are the main points.", "neutral", shown=result if task == "points" else ""))
        self.clip.is_next = True

    # --- The menu, and the end ---

    def ask_from_menu(self, text):
        """As if the user had typed it."""
        if self.pet.is_sleeping: self.pet.wake_up(force=True)
        self.pet.open_chat()
        if not self.chat.input.isEnabled(): return # Still thinking about something else
        self.chat.input.setText(text)
        self.chat.send_message()

    def fill_menu(self, menu):
        if self.focus.state:
            menu.addAction("⏹️ End the focus session" if self.focus.state["kind"] == "focus" else "⏹️ End the break").triggered.connect(lambda: self.ask_from_menu("stop"))
        else: menu.addAction(f"🎯 Focus for {self.focus.minutes()} minutes").triggered.connect(lambda: self.ask_from_menu("focus"))
        menu.addAction("☀️ Rundown").triggered.connect(lambda: self.ask_from_menu("give me the rundown"))
        menu.addAction("📝 To-do list").triggered.connect(lambda: self.ask_from_menu("show my to-do list"))
        copied = menu.addMenu("📋 Copied text")
        for title, words in CLIP_MENU: copied.addAction(title).triggered.connect(lambda _, words=words: self.ask_from_menu(words))

    def shut_down(self):
        self.look_timer.stop()
        self.reminder_timer.stop()
        self.focus.close()
        self.plan.save()


class AssistantSettings(QWidget):
    def __init__(self, config):
        super().__init__()
        layout = QFormLayout(self)
        self.auto = QCheckBox("Give me the rundown each morning")
        self.auto.setChecked(config.get("rundown_auto", False))
        layout.addRow("Rundown:", self.auto)
        layout.addRow("", self.hint("Digit tells you what's on your list, once a day, when you first use the computer between 5 AM and noon. Or ask any time: \"give me the rundown\"."))
        self.city = QLineEdit(config.get("weather_city", ""))
        self.city.setPlaceholderText("For example Tucson")
        self.city.setMaxLength(60)
        layout.addRow("Weather city:", self.city)
        self.weather = QCheckBox("Include the weather in the rundown")
        self.weather.setChecked(config.get("rundown_weather", False))
        layout.addRow("", self.weather)
        layout.addRow("", self.hint("The weather needs the internet: Digit sends the name of the city to wttr.in, and nothing else. If you ask about another day, such as yesterday, it also asks open-meteo.com, and sends only where that city is. With this off, the rundown stays offline."))
        self.minutes, self.pause = QSpinBox(), QSpinBox()
        self.minutes.setRange(1, 240)
        self.minutes.setValue(int(config.get("focus_minutes", focus.DEFAULT_MINUTES)))
        self.pause.setRange(1, 60)
        self.pause.setValue(int(config.get("break_minutes", focus.DEFAULT_BREAK)))
        for box in (self.minutes, self.pause): box.setSuffix(" min")
        layout.addRow("Focus session:", self.minutes)
        layout.addRow("Break:", self.pause)
        self.shows_time = QCheckBox("Show the time left above Digit")
        self.shows_time.setChecked(config.get("focus_shows_time", True))
        layout.addRow("", self.shows_time)
        layout.addRow(self.hint("Copied text: say \"explain this\", \"shorten this\" or \"fix this\" after pressing Ctrl+C. Digit only looks at the clipboard when you ask, and the text stays on this computer."))

    @staticmethod
    def hint(text):
        label = QLabel(text)
        label.setWordWrap(True)
        return label

    def save(self, config):
        config.update(rundown_auto=self.auto.isChecked(), rundown_weather=self.weather.isChecked(), weather_city=" ".join(self.city.text().split()),
                      focus_minutes=self.minutes.value(), break_minutes=self.pause.value(), focus_shows_time=self.shows_time.isChecked())
