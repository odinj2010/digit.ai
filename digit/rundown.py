"""The rundown: what is on today, in a few sentences. Also reads the weather.

Only fetch_weather() and fetch_day() go online. They send the name of the city to wttr.in, and for another
day than today where that city is to open-meteo.com, and nothing else. They only run when the user asked for
the weather, or turned it on for the rundown.
"""
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import psutil
from PyQt6.QtCore import QThread, pyqtSignal

import planner

MORNING = range(5, 12)
OLD_TODO_DAYS = 7
LOW_BATTERY, LOW_DISK_GB = 25, 8
HOLIDAYS = {(1, 1): "New Year's Day", (2, 14): "Valentine's Day", (3, 14): "Pi Day", (4, 1): "April Fools' Day. Trust nobody", (5, 4): "Star Wars Day", (10, 31): "Halloween",
            (12, 24): "Christmas Eve", (12, 25): "Christmas Day", (12, 31): "New Year's Eve"}
LAST_WORDS = ["That's it. Go be amazing.", "End of transmission.", "That's all. I'll be here, looking cute.", "And that's the news. Back to you."]

ASK = (r"(?:(?:give|tell|show) me |what's |what is |let's (?:hear|have) |do |read me |run |i want )?(?:the |my |a |today's |our )?(?:quick |short |daily |morning )*(?:run ?down|briefing|daily brief|morning brief|morning report|daily report)(?: (?:for )?(?:today|of (?:the|my) day|of today))?"
       r"|(?:run me through|brief me on|walk me through) (?:my|the) day|brief me|(?:catch|fill) me (?:up|in)(?: on (?:my|the) day)?|what(?:'s| is| does) (?:my|the) day look(?:ing)? like(?: today)?|what's (?:on|up|planned|happening|going on) (?:for )?today|what do i have (?:on )?today|how(?:'s| is) my day looking")
AUTO = r"(?:every|each) (?:morning|day)"
AUTO_ON = rf"(?:(?:give|tell) me |i want |do |start )(?:the |my |a )?(?:quick |daily |morning )*(?:run ?down|briefing) {AUTO}|{AUTO},? (?:give|tell) me (?:the |my |a )?(?:quick |daily |morning )*(?:run ?down|briefing)|turn on (?:the |my )?(?:daily |morning )?(?:run ?down|briefing)s?"
AUTO_OFF = rf"(?:stop|quit|no more|turn off|don't give me)(?: (?:giving me|with|doing))? ?(?:the |my |a )?(?:daily |morning )?(?:run ?down|briefing)s?(?: {AUTO})?"
WEATHER = (r"(?:what's|what is|whats|how's|how is|check|show me|tell me|give me|get me)? ?(?:the )?(?:weather|forecast|temperature)(?: (?:like|going to be))?(?: (?:like )?(?:today|outside|now|right now|out there|this (?:morning|afternoon|evening)))*"
           r"|(?:will|is) it (?:going to |gonna )?(?:rain|snow|be (?:hot|cold|warm|sunny|windy))(?: today)?|(?:do|will|should) i (?:need|take|bring|wear) (?:an? |my )?(?:umbrella|jacket|coat|sunscreen)(?: today)?|how (?:hot|cold|warm) is it(?: (?:today|outside|out there|right now))*|is it (?:hot|cold|raining|snowing)(?: outside| out there)?")
# The weather of another day, such as "what was the temperature like yesterday" or "will it snow on friday"
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DAY = re.compile(rf"\b(?:(?P<before>(?:the )?day before yesterday)|(?P<yesterday>yesterday|last night)|(?P<after>(?:the )?day after tomorrow)|(?P<tomorrow>tomorrow)|(?P<ago>\d{{1,2}}|two|three|four|five|six|seven|a few) days ago|(?P<last>last |this |next |on )?(?P<weekday>{'|'.join(WEEKDAYS)}))(?:'s)?\b", re.IGNORECASE)
SKY = r"(?:hot|cold|warm|cool|chilly|freezing|sunny|cloudy|windy|foggy|rain(?:y|ing)?|snow(?:y|ing)?|storm(?:y|ing)?|wet|dry)(?:er)?"
ABOUT_WEATHER = re.compile(rf"\b(?:weather|forecast|temperatures?|temps?)\b|\bit (?:(?:be|get|going to|gonna|really|very|that|so|much|any) )*{SKY}\b|\bhow (?:hot|cold|warm) (?:was|is|will|did|does) it\b", re.IGNORECASE)
ASKS_WEATHER = re.compile(r"(?:(?:and|so|but|hey|well|okay|do you know|can you tell me|could you tell me|i wonder) )*(?:what|how|was|were|is|will|did|does|check|show me|tell me|give me|get me|the |weather|forecast|temp|yesterday's|tomorrow's|last night's)", re.IGNORECASE)
NOT_WEATHER = re.compile(r"\b(?:you|we|they|cpu|gpu|computer|laptop|chip|oven|body|fever|water|movie|song|game|film)\b", re.IGNORECASE)
MOST_DAYS_BACK, MOST_DAYS_AHEAD = 60, 7
SKIES = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy", 95: "stormy", 96: "stormy", 99: "stormy"} # The weather service's numbers. Rain and snow are told by how much fell
NO_WEATHER = "I don't know, because I couldn't get the weather for that day. I won't make one up."
CITY = r"(?:(?:my |set my |set the |change my |change the )(?:weather )?(?:city|town|location) (?:is|to)|use) (?P<city>[^\d?!]{2,60}?)(?: for (?:the |my )?weather)?"
WITH_WEATHER = r"(?:add|put|include|show) (?:the )?weather (?:to|in|into) (?:my |the )?(?:daily |morning )*(?:run ?down|briefing)|(?P<off>(?:no|remove|take|leave) (?:the )?(?:more )?weather (?:in|from|out of) (?:my |the )?(?:daily |morning )*(?:run ?down|briefing))"


def read_city(text):
    """A city's name in the user's answer, or "" if it is about something else."""
    text = re.sub(r"^(?:(?:it's|its|in|i live in|i'm in|near|the city of|use|um|uh)\s+)+", "", text.strip().strip(".!"), flags=re.IGNORECASE)
    if not re.fullmatch(r"[^\W\d_][^\d?!:;/{}<>\"]{1,59}", text) or len(text.split()) > 5: return ""
    return text if any(c.isupper() for c in text) else text.title()


def find_day(said, today=None):
    """(how many days from today, a city or "") if this asks about another day's weather, or None."""
    day = DAY.search(said)
    if not day or len(said.split()) > 14 or not ASKS_WEATHER.match(said) or not ABOUT_WEATHER.search(DAY.sub(" ", said).replace("  ", " ")) or NOT_WEATHER.search(re.sub(r"^.*?\b(?:do|can|could) you (?:know|tell me)\b", "", said, flags=re.IGNORECASE)): return None
    if day["before"]: days = -2
    elif day["yesterday"]: days = -1
    elif day["tomorrow"]: days = 1
    elif day["after"]: days = 2
    elif day["ago"]: days = -(planner.NUMBERS.get(day["ago"].lower()) or (int(day["ago"]) if day["ago"].isdigit() else 3))
    else:
        ahead = (WEEKDAYS.index(day["weekday"].lower()) - (today or datetime.now().date()).weekday()) % 7
        is_past = (day["last"] or "").lower() == "last " or (day["last"] or "").lower() != "next " and re.search(r"\b(?:was|were|did)\b", said, re.IGNORECASE)
        days = ahead - 7 if is_past else ahead or 7
    place = re.search(r"\bin (?!the\b|fahrenheit|celsius|degrees)([^\W\d_][\w .,'-]{1,50})", DAY.sub("|", said), re.IGNORECASE)
    return days, read_city(re.sub(r"\s+(?:on|for|like|be)?\s*$", "", place[1])) if place else ""


def day_name(days, today=None):
    if days in (-2, -1, 1, 2): return {-2: "the day before yesterday", -1: "yesterday", 1: "tomorrow", 2: "the day after tomorrow"}[days]
    day = (today or datetime.now().date()) + timedelta(days=days)
    return f"on {day:%A}, {day:%B} {day.day}"


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "curl"})
    with urllib.request.urlopen(request, timeout=15) as answer:
        return json.loads(answer.read(2_000_000).decode("utf-8"))


def fetch_day(city, days):
    """One sentence about the weather on another day, or "" if the service doesn't have it. Slow, and goes online."""
    data = _get(f"https://wttr.in/{urllib.parse.quote(city)}?format=j1") # Knows where the city is
    place = data.get("data", data)["nearest_area"][0]
    unit = _unit(data.get("data", data))
    day = (datetime.now().date() + timedelta(days=days)).isoformat()
    asked = {"latitude": f"{float(place['latitude']):.2f}", "longitude": f"{float(place['longitude']):.2f}", "start_date": day, "end_date": day, "timezone": "auto",
             "temperature_unit": "fahrenheit" if unit == "F" else "celsius", "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,precipitation_probability_max"}
    return describe_day(_get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(asked)), city, days, day)


def describe_day(data, city, days, day):
    daily = data["daily"]
    def value(name): return (daily.get(name) or [None])[0]
    low, high = value("temperature_2m_min"), value("temperature_2m_max")
    if daily["time"][0] != day or low is None or high is None: return ""
    sky = SKIES.get(value("weather_code"), "")
    fell = "snow" if (value("snowfall_sum") or 0) >= 0.1 else "rain" if (value("precipitation_sum") or 0) >= 0.2 else ""
    chance = value("precipitation_probability_max")
    if days < 0: wet = f"with some {fell}" if fell else "without rain"
    elif chance is None: wet = f"with some {fell}" if fell else "without rain"
    else: wet = f"with a {round(chance)}% chance of {fell or 'rain'}" if chance >= 20 else "without rain"
    when = day_name(days)
    return f"{when[0].upper()}{when[1:]} it {'was' if days < 0 else 'should be'} {round(low)} to {round(high)} degrees in {city}, {f'{sky} and ' if sky else ''}{wet}."


def fetch_weather(city):
    """One sentence about today's weather, such as "Phoenix: sunny, 58°F now, 44 to 67°F today". Slow, and goes online."""
    data = _get(f"https://wttr.in/{urllib.parse.quote(city)}?format=j1")
    return describe_weather(data.get("data", data), city)


def _unit(data):
    """F or C, as people there use it."""
    try: country = data["nearest_area"][0]["country"][0]["value"]
    except (KeyError, IndexError, TypeError): country = ""
    return "F" if country.startswith("United States") or country in ("USA", "") else "C"


def describe_weather(data, city):
    now, today = data["current_condition"][0], data["weather"][0]
    unit = _unit(data)
    sky = " ".join(re.sub(r"[^\w ,'-]", "", str(now["weatherDesc"][0]["value"])).split())[:60].lower()
    low, high = int(today[f"mintemp{unit}"]), int(today[f"maxtemp{unit}"])
    text = f"{city}: {sky}, {int(now[f'temp_{unit}'])}°{unit} now, {low} to {high}°{unit} today"
    hours = [h for h in today.get("hourly", []) if int(h.get("time", 0)) // 100 + 3 > datetime.now().hour] or today.get("hourly", [])
    for name, key in (("snow", "chanceofsnow"), ("rain", "chanceofrain")):
        chance = max((int(h.get(key, 0)) for h in hours), default=0)
        if chance >= 20: return f"{text}, {chance}% chance of {name}."
    return f"{text}, no rain."


def spoken_weather(text):
    return re.sub(r"°[FC]", " degrees", text).replace(":", " is", 1).replace(" degrees now, ", " degrees now, and ", 1)


def check_computer():
    """What about the computer is worth mentioning. Usually nothing."""
    notes = []
    try:
        battery = psutil.sensors_battery()
        if battery and not battery.power_plugged and battery.percent <= LOW_BATTERY: notes.append(f"Your battery is at {battery.percent:.0f}%. Feed it.")
        free = psutil.disk_usage(os.environ.get("SystemDrive", "") + os.sep).free / 1e9
        if free < LOW_DISK_GB: notes.append(f"Your disk has only {free:.0f} GB left.")
    except (OSError, AttributeError) as e:
        print(f"Rundown Error: {e}")
    return notes


def compose(plan, name="", weather=None, notes=(), last_words="", hint="", missed=()):
    """Returns (what Digit says, what the chat shows). weather is None if it wasn't wanted, and "" if it didn't work."""
    now = plan.clock()
    hello = "Good morning" if now.hour in range(4, 12) else "Good afternoon" if now.hour in range(12, 18) else "Good evening"
    says = [f"{hello}{f', {name}' if name else ''}! It's {now:%A}, {now:%B} {now.day}."]
    shows = []
    holiday = HOLIDAYS.get((now.month, now.day))
    if holiday: says.append(f"It's {holiday}!")
    if weather: 
        says.append(f"{spoken_weather(weather)}")
        shows.append(f"🌤️ {weather}")
    elif weather == "": says.append("I couldn't get the weather.")
    reminders = plan.due_today()
    if not plan.todos and not reminders: says.append("Nothing on your list and no reminders. The day is yours.")
    elif plan.todos:
        first = plan.todos[0]["text"]
        says.append(f"There's one thing on your list: {first}." if len(plan.todos) == 1 else f"You have {len(plan.todos)} things on your list, starting with: {first}.")
        shows.append("📝 To do:\n" + plan.list_text())
        try: days, old = max(((now.date() - datetime.fromisoformat(t["added"]).date()).days, t["text"]) for t in plan.todos if t["added"])
        except ValueError: days, old = 0, ""
        if days >= OLD_TODO_DAYS: says.append(f"\"{old}\" has been there for {days} days. Just saying.")
    if reminders:
        soon = reminders[0]
        at = planner.clock_text(datetime.fromtimestamp(soon["when"]))
        what = soon["text"] or "a timer"
        says.append(f"One reminder today: {what}, at {at}." if len(reminders) == 1 else f"{len(reminders)} reminders today. The next one is {what}, at {at}.")
        shows.append("\n".join(f"⏰ {planner.clock_text(datetime.fromtimestamp(r['when']))}  {r['text'] or 'Timer'}" for r in reminders))
    says += notes
    if last_words: says.append(last_words)
    if hint: shows.append(hint)
    return " ".join(says), "\n\n".join(shows)


class DayWorker(QThread):
    """Asks for the weather of another day, which can take a while."""
    ready = pyqtSignal(str)

    def __init__(self, city, days):
        super().__init__()
        self.city, self.days = city, days

    def run(self):
        try: weather = fetch_day(self.city, self.days)
        except Exception as e:
            print(f"Weather Error: {type(e).__name__}")
            weather = ""
        self.ready.emit(weather or NO_WEATHER)


class RundownWorker(QThread):
    """The slow parts of a rundown."""
    ready = pyqtSignal(object, object) # weather, notes: as in compose()

    def __init__(self, city=""):
        super().__init__()
        self.city = city # "" to stay offline

    def run(self):
        weather = None
        if self.city:
            try: weather = fetch_weather(self.city)
            except Exception as e:
                print(f"Weather Error: {type(e).__name__}")
                weather = ""
        self.ready.emit(weather, check_computer())
