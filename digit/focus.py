"""The focus buddy: Digit sits down and keeps quiet while the user works, keeps the time and celebrates.

It only knows the time. It doesn't look at the screen, at which programs are used or at what is typed.
The session is kept in planner.json, so it goes on after a restart.
"""
import re
import time

from PyQt6.QtCore import QObject, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QWidget

import bodies
import planner
import typing_sense

LENGTH = planner.LENGTH
DEFAULT_MINUTES, DEFAULT_BREAK = 25, 5
LONGEST = 4 * 3600
WORTH_COUNTING = 5 # Minutes. A shorter session that was stopped doesn't count

WORDS = r"(?:focus(?: (?:mode|time|session|buddy|timer))?|pomodoro(?: (?:timer|session))?|work session|study session)"
START = [rf"(?:(?:please |let's |lets |i (?:want|need|have|wanna) (?:to )?|time to |help me (?:to )?|let me |start |begin |do |set |go into |turn on |enter )+(?:a |an |another |some |my )?)?(?:(?P<length0>{LENGTH})(?: of)? )?{WORDS}(?: (?:with me|on|now|again|please))?(?: (?:for|of) (?P<length>{LENGTH}))?(?: (?:on|for|with) (?P<what>.+?))?(?: for (?P<length2>{LENGTH}))?",
         rf"(?:(?:please )?(?:keep|be) quiet|keep me company|don't (?:disturb|bother|distract) me|let me (?:work|study|concentrate)|i (?:want|need|have) to (?:concentrate|work in peace)|do not disturb)(?: while i (?:work|study|read|write))?(?: for (?P<length>{LENGTH}))?"]
PAUSE = r"pause(?: (?:it|focus|focusing|the (?:focus|session|timer|clock)|my (?:focus|session)|for a (?:bit|moment|minute)))?|hold on(?: a (?:second|moment|minute))?|one (?:second|moment)"
RESUME = r"(?:resume|continue|go on|unpause|keep going|i'm back|back to work|let's (?:go on|continue))(?: (?:it|focus|focusing|the (?:focus|session|timer|clock)|with .+))?"
STOP = r"(?:stop|end|quit|cancel|leave|exit|turn off)(?: (?:it|focus|focusing|(?:the |my |this )?(?:focus(?: (?:mode|session|time))?|session|break)))?|(?:i'm|i am) (?:done|finished)(?: (?:early|already|focusing|working|now))?|that's enough|enough"
HOW_LONG = r"(?:how (?:much time|much longer|long|many minutes)(?: (?:is|are|do i have|have i got))?(?: (?:left|until .+|to go))?|(?:what's |what is )?(?:the )?time left|(?:is it|are we) (?:over|done) (?:yet|soon)|are we there yet)"
MORE = rf"(?:(?:add|give me|make it|just) )*(?P<more>{LENGTH}) (?:more|longer|extra)|(?:add|give me another|another) (?P<more2>{LENGTH})|(?:(?:add|give me|just) )*(?P<more3>{planner.NUMBER}) more (?P<unit>{planner.UNIT})"
BREAK = rf"(?:(?:let's |i (?:need|want) (?:to )?|time for |start )?(?:take |have )?)?(?:a |an )?(?:(?P<length>{LENGTH}) |short |quick |little )?break(?: (?:for|of) (?P<length2>{LENGTH}))?(?: time)?"
HIDE_TIME = r"(?:hide|don't show|remove) (?:the |my )?(?:time|timer|clock|time left|countdown)"
SHOW_TIME = r"show (?:me )?(?:the |my )?(?:time|timer|clock|time left|countdown)"
TODAY = r"how (?:much|long) (?:did i|have i|did we) focus(?:ed)?(?: (?:today|this week))?"

GO = ["I'll sit here and be quiet. Go get them!", "I'll keep the time and my mouth shut. You've got this.", "Not a word from me until then. Go!"]
DONE = ["Time's up, and you did it! {minutes} of pure focus.", "And done! {minutes}, no distractions. I'm proud of us. Mostly of you.", "Ding! {minutes} of focus. I didn't move the whole time. Okay, almost."]
BREAK_OVER = ["Break's over! Say \"focus\" when you're ready to go again.", "That was your break. Ready for more? Say \"focus\"."]


def find(patterns, text):
    return planner._match(patterns, text)


def is_start(text):
    """Whether this asks for a focus session. "Focus" alone does too."""
    return bool(find(START, text))


class TimeLeft(QWidget):
    """The time left, small and see-through, above Digit's head. Clicks go through it."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowTransparentForInput | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(76, 26)
        self.words, self.share, self.is_break = "", 0.0, False
        self.color = "#63ecff"

    def set(self, words, share, is_break):
        share = round(share, 2)
        if (words, share, is_break) == (self.words, self.share, self.is_break): return
        self.words, self.share, self.is_break = words, share, is_break
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(18, 24, 34, 165))
            painter.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 12.5, 12.5)
            ring = QRectF(7, 7, 12, 12)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, 60), 2.4))
            painter.drawEllipse(ring)
            painter.setPen(QPen(QColor("#8ff0a4" if self.is_break else self.color), 2.4, cap=Qt.PenCapStyle.RoundCap))
            painter.drawArc(ring, 90 * 16, round(-360 * 16 * self.share))
            font = QFont(self.font())
            font.setPixelSize(12)
            painter.setFont(font)
            painter.setPen(QColor(255, 255, 255, 220))
            painter.drawText(QRectF(24, 0, self.width() - 29, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter, self.words)
        except Exception as e: # An error that leaves a paintEvent would close Digit
            print(f"Focus Drawing Error: {e}")
        finally:
            painter.end()


class Focus(QObject):
    TICK_MS = 500

    def __init__(self, pet, plan, tell):
        super().__init__(pet)
        self.pet, self.plan, self.tell = pet, plan, tell # tell(answer) says something by itself, and opens the chat for it
        self.offers_break = False
        self.goal = None # Where Digit wants to sit, until it is there or was put elsewhere
        self.label = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        state = plan.focus
        try: # From before a restart
            if state and (state["left"] or float(state["until"]) > time.time()): self.timer.start(self.TICK_MS)
            else: plan.focus = None
        except (KeyError, TypeError, ValueError): plan.focus = None

    # state: {"kind": "focus" or "break", "until": time, "seconds": in total, "what": "", "left": seconds while it is paused, or None}

    @property
    def state(self): return self.plan.focus

    @property
    def is_active(self):
        """Whether the user focuses right now, so Digit has to be quiet. Not in a pause or a break."""
        return bool(self.state and self.state["kind"] == "focus" and self.state["left"] is None)

    def left(self):
        return self.state["left"] if self.state["left"] is not None else max(0, self.state["until"] - time.time())

    # --- What the user says ---

    def answer(self, text):
        """An Answer, or None. text is without "please" and Digit's name."""
        offered, self.offers_break = self.offers_break, False
        if offered:
            if planner.YES.fullmatch(text): return self.start("break", self.break_minutes() * 60)
            if planner.NO.fullmatch(text): return planner.Answer("Okay. Say \"focus\" to go again.", "relaxed")
        if find(HIDE_TIME, text) and self.state: return self.show_time(False)
        if find(SHOW_TIME, text) and self.state: return self.show_time(True)
        if find(TODAY, text): return self.describe_today("week" in text.lower())
        if self.state:
            is_break = self.state["kind"] == "break"
            if find(HOW_LONG, text):
                left = planner.length_text(self.left() if self.left() < 60 else round(self.left() / 60) * 60)
                return planner.Answer(f"{left[:1].upper() + left[1:]} left{' of your break' if is_break else ''}{', but you paused' if self.state['left'] is not None else ''}.")
            if find(PAUSE, text) and self.state["left"] is None: return self.pause()
            if find(RESUME, text):
                if self.state["left"] is not None: return self.resume()
                if is_break: return self.start("focus", self.minutes() * 60)
            more = find(MORE, text)
            if more: return self.add(planner.read_length(more["more"] or more["more2"] or f"{more['more3']} {more['unit']}"))
            if find(STOP, text): return self.stop()
        match = find(START, text)
        if match:
            found = {name: value for name, value in match.groupdict().items() if value}
            length = found.get("length0") or found.get("length") or found.get("length2")
            what = re.sub(r"^(?:my |the |a |an )(?=\w)", "", found.get("what", ""), flags=re.IGNORECASE)
            if re.fullmatch(r"(?:a (?:bit|while|moment)|now|me|it|that|this|work|you|yourself)", found.get("what", ""), re.IGNORECASE): what = ""
            return self.start("focus", planner.read_length(length) if length else self.minutes() * 60, what)
        match = find(BREAK, text)
        if match and (self.state or match["length"] or match["length2"] or re.search(r"take|need|time for|start", text, re.IGNORECASE)):
            length = match["length"] or match["length2"]
            if self.is_active: self.count()
            return self.start("break", planner.read_length(length) if length else self.break_minutes() * 60)
        return None

    def minutes(self): return max(1, int(self.pet.config.get("focus_minutes", DEFAULT_MINUTES)))

    def break_minutes(self): return max(1, int(self.pet.config.get("break_minutes", DEFAULT_BREAK)))

    def start(self, kind, seconds, what=""):
        if not 60 <= seconds <= LONGEST: return planner.Answer("I can do anything from 1 minute to 4 hours.", "neutral")
        if kind == "focus" and self.is_active and not what and seconds == self.state["seconds"]:
            return planner.Answer(f"We're already at it. {planner.length_text(round(self.left() / 60) * 60 or 60).capitalize()} left.", "happy")
        todo = self.plan.find_todo(what) if what else None
        what = todo["text"] if todo else what[:80]
        self.plan.focus = {"kind": kind, "until": time.time() + seconds, "seconds": seconds, "what": what, "left": None}
        self.plan.save()
        self.goal = None
        self.timer.start(self.TICK_MS)
        length = planner.length_text(seconds)
        if kind == "break":
            self.rise()
            return planner.Answer(f"Break time! {length.capitalize()}. Stretch, drink some water, look at something that isn't me.", "happy", move="cheer")
        self.settle_down()
        _, line = self.pet.banter.pick([("happy", line) for line in GO])
        return planner.Answer(f"{length.capitalize()} of focus{f' on: {what}' if what else ''}. {line}", "happy", closes=True)

    def pause(self):
        self.state["left"] = self.left()
        self.plan.save()
        self.rise()
        return planner.Answer("Paused. Say \"continue\" when you're ready.", "relaxed")

    def resume(self):
        self.state["until"], self.state["left"] = time.time() + self.state["left"], None
        self.plan.save()
        if self.is_active: self.settle_down()
        return planner.Answer(f"And on we go. {planner.length_text(max(60, round(self.left() / 60) * 60)).capitalize()} left.", "happy", closes=True)

    def add(self, seconds):
        if self.left() + seconds > LONGEST: return planner.Answer("That's more than 4 hours. Even robots recharge.", "surprised")
        self.state["seconds"] += seconds
        if self.state["left"] is not None: self.state["left"] += seconds
        else: self.state["until"] += seconds
        self.plan.save()
        return planner.Answer(f"Okay, {planner.length_text(seconds)} more.", "happy", closes=self.is_active)

    def stop(self):
        was_focus, minutes = self.state["kind"] == "focus", self.count()
        self.end()
        if not was_focus: return planner.Answer("Okay, break's over.", "neutral")
        return planner.Answer(f"Okay, we stop here. {planner.length_text(minutes * 60).capitalize()} still count." if minutes >= WORTH_COUNTING else "Okay, stopped. We can try again any time.", "relaxed")

    def show_time(self, on):
        self.pet.config["focus_shows_time"] = on
        self.pet.save_config()
        return planner.Answer("There it is." if on else "Hidden. Ask me how much time is left if you want to know.", "neutral")

    def describe_today(self, week=False):
        today = self.plan.clock().date()
        minutes = self.plan.focus_minutes.get(today.isoformat(), 0)
        if week:
            minutes = sum(m for day, m in self.plan.focus_minutes.items() if 0 <= (today - type(today).fromisoformat(day)).days < 7)
        when = "in the last 7 days" if week else "today"
        return planner.Answer(f"You focused for {planner.length_text(minutes * 60)} {when}. Not bad for a human!" if minutes else f"No focus sessions {when} yet. Say \"focus\" and I'll keep the time.", "happy")

    # --- Time goes by ---

    def count(self):
        """Writes down how long the user focused. Returns the minutes."""
        if not self.state or self.state["kind"] != "focus": return 0
        minutes = round((self.state["seconds"] - self.left()) / 60)
        if minutes >= min(WORTH_COUNTING, self.state["seconds"] / 60):
            today = self.plan.clock().date()
            days = self.plan.focus_minutes
            days[today.isoformat()] = days.get(today.isoformat(), 0) + minutes
            for day in sorted(days)[:-self.plan.KEPT_FOCUS_DAYS]: del days[day]
            diary = getattr(self.pet.core, "diary", None)
            if diary: diary.note("focus", f"You focused for {planner.length_text(minutes * 60)}, and I kept time.")
        return minutes

    def end(self):
        self.plan.focus = None
        self.plan.save()
        self.timer.stop()
        self.rise()
        if self.label: self.label.hide()

    def tick(self):
        if not self.state:
            self.end()
            return
        if self.state["left"] is None and time.time() >= self.state["until"]: self.finish()
        else: self.show_label()

    def finish(self):
        state, late = self.state, time.time() - self.state["until"]
        self.count()
        self.end()
        if late > 1800: return # The computer slept, so nobody waits for this anymore
        if state["kind"] == "break":
            _, line = self.pet.banter.pick([("happy", line) for line in BREAK_OVER])
            self.tell(planner.Answer(line, "happy", move="wave"))
            return
        _, line = self.pet.banter.pick([("happy", line) for line in DONE])
        line = line.format(minutes=planner.length_text(state["seconds"]).capitalize() if line.startswith("{") else planner.length_text(state["seconds"]))
        if any(todo["text"] == state["what"] for todo in self.plan.todos): question = f"Is \"{state['what']}\" done?"
        else: question = f"Want a {self.break_minutes()}-minute break?"
        self.tell(planner.Answer(f"{line} {question}", "happy", move="cheer", celebrates=True))
        if question.startswith("Is"): self.plan.pending = ("finished", state["what"], self.plan.clock())
        else: self.offers_break = True

    # --- Digit's body ---

    def settle_down(self):
        """Digit gets out of the way: off to the nearer corner of its screen, and sits down there."""
        pet = self.pet
        if pet.mischief.is_active: pet.mischief.end_now()
        if pet.weapons.is_active: pet.weapons.stop()
        pet.typing.calm_down()
        pet.stop_hovering()
        pet.pause_timer.stop()
        area, room, middle = pet.current_screen().availableGeometry(), pet.side_room(pet.current_screen()), pet.x_pos + pet.wide / 2
        self.goal = area.left() + room if middle < area.center().x() else area.right() - room

    def sit(self):
        """Called by live() instead of choosing something to do. Goes to its corner, then sits."""
        pet = self.pet
        if pet.is_dragged or pet.chat_bubble.isVisible() or pet.is_thinking() or not pet.is_steady() or pet.walk_goal is not None: return
        if self.goal is not None:
            goal, self.goal = self.goal, None # Once. If the user puts Digit somewhere else, it stays there
            if pet.walk_to(goal): return
        pet.is_walking = False
        if pet.body: pet.body.set_seated(True)

    def rise(self):
        self.goal = None
        if self.pet.body: self.pet.body.set_seated(False)

    def show_label(self):
        pet = self.pet
        if not pet.config.get("focus_shows_time", True) or typing_sense.is_full_screen() or not pet.isVisible() or pet.hide_game.active or pet.chat_bubble.isVisible():
            if self.label: self.label.hide()
            return
        if not self.label: self.label = TimeLeft()
        self.label.color = self.pet.energy_color()
        left = self.left()
        self.label.set("paused" if self.state["left"] is not None else f"{round(left)} s" if left < 60 else f"{round(left / 60)} min", left / self.state["seconds"], self.state["kind"] == "break")
        area = pet.current_screen().availableGeometry()
        x = min(area.right() - self.label.width() - 4, max(area.left() + 4, pet.x_pos + pet.wide / 2 - self.label.width() / 2))
        self.label.move(round(x), round(max(area.top(), pet.y_pos + self.head() - self.label.height())))
        if not self.label.isVisible(): self.label.show()

    def head(self):
        """How far below the top of Digit's window its head is. Lower while it sits."""
        pet = self.pet
        return pet.feet * bodies.build(pet.body.effects)["sinks"] if pet.body and pet.body.is_seated and pet.label.isHidden() else 0

    def close(self):
        self.timer.stop()
        if self.label: self.label.close()
