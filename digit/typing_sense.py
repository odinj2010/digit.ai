"""Notices that the user is typing, without ever receiving a key.

Windows tells any program when the keyboard or mouse was last used, but not what was
pressed. This asks only for that moment, and for the moments the mouse, touchpad or
touchscreen was used. What is left over must be the keyboard. Never add a keyboard hook
or listener to Digit: the user was promised that it can't know what they type.

Only the last seconds are kept, in memory. Nothing is saved, logged or sent.
"""
import sys
import threading
import time
from collections import deque

IS_WINDOWS = sys.platform == "win32"


class TypingWatch:
    """Turns moments of keyboard use into "started", "fast", "stopped" and "finished"."""
    WINDOW = 3.0 # Seconds that count for the speed
    MIN_KEYS = 8 # In 4 seconds. Shortcuts and single keys aren't typing
    MIN_SECONDS = 1.5
    PAUSE = 4.0 # Seconds without a key that end the typing
    SUDDEN_AFTER = 20 # Seconds of typing before stopping can be a surprise
    BREAK = 45 # Seconds of rest that start a new stretch

    def __init__(self):
        self.usual = 7.0 # The user's normal speed, learned while they type and forgotten on exit
        self.stretch = 0.0 # Seconds typed without a long break
        self.reset()

    def reset(self):
        self.moments = deque()
        self.is_typing = False
        self.since = self.last_key = self.last_check = None
        self.quick_since = None
        self.told_fast = False
        self.speed_before = 0.0

    def key(self, when):
        self.moments.append(when)
        self.last_key = when

    def speed(self, now):
        """Moments of keyboard use per second. Pressing and letting go both count."""
        return sum(1 for when in self.moments if when > now - self.WINDOW) / self.WINDOW

    def rhythm(self, now):
        """How fast the user types right now compared to normal, or 0 during a pause."""
        if not self.is_typing or now - self.last_key > 0.7: return 0.0
        return max(0.5, min(1.8, self.speed(now) / self.usual))

    def check(self, now, mouse_used=False):
        """Call this a few times a second. Returns what just happened, or None."""
        while self.moments and self.moments[0] < now - 4: self.moments.popleft()
        passed = min(1.0, now - self.last_check) if self.last_check is not None else 0
        self.last_check = now
        if not self.is_typing:
            if self.last_key is None or now - self.last_key > self.BREAK: self.stretch = 0.0
            if len(self.moments) < self.MIN_KEYS or self.moments[-1] - self.moments[0] < self.MIN_SECONDS: return None
            self.is_typing, self.since = True, self.moments[0]
            self.quick_since, self.told_fast = None, False
            return "started"

        quiet = now - self.last_key
        if quiet > self.PAUSE:
            sudden = self.last_key - self.since > self.SUDDEN_AFTER and self.speed_before > 0.9 * self.usual and not mouse_used
            self.is_typing = False
            return "stopped" if sudden else "finished"
        if quiet > 0.7: return None
        self.stretch += passed
        speed = self.speed(now)
        if quiet < 0.2: self.speed_before = speed
        if now - self.since > self.WINDOW: # Before that the speed is too low
            self.usual += (max(4.0, speed) - self.usual) * min(1, passed / 60)
        if speed > 1.3 * self.usual and speed > 7:
            self.quick_since = self.quick_since or now
            if now - self.quick_since > 2.5 and now - self.since > 8 and not self.told_fast:
                self.told_fast = True # Once until the speed is back to normal
                return "fast"
        else:
            self.quick_since = None
            if speed < 1.05 * self.usual: self.told_fast = False
        return None


if IS_WINDOWS:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32")

    class LastInput(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("time", wintypes.DWORD)]

    class RawDevice(ctypes.Structure):
        _fields_ = [("page", wintypes.USHORT), ("usage", wintypes.USHORT), ("flags", wintypes.DWORD), ("window", wintypes.HWND)]

    class GuiThread(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("flags", wintypes.DWORD), ("active", wintypes.HWND), ("focus", wintypes.HWND),
                    ("capture", wintypes.HWND), ("menu", wintypes.HWND), ("move", wintypes.HWND), ("caret", wintypes.HWND),
                    ("caret_area", wintypes.RECT)]

    user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD] + [ctypes.c_int] * 4 + [wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RawDevice), wintypes.UINT, wintypes.UINT]
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT, wintypes.UINT]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LastInput)]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GuiThread)]
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]

WM_INPUT, WM_HOTKEY = 0x00FF, 0x0312
MESSAGE_ONLY = -3 # The parent of windows that never show
RIDEV_INPUTSINK = 0x100
MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x2, 0x4, 0x4000
# Usage page and usage of the mouse, touchpad, touchscreen and pen. The keyboard would be (1, 6): leave it out.
POINTERS = [(0x01, 0x02), (0x0D, 0x05), (0x0D, 0x04), (0x0D, 0x02)]


class KeyFilter:
    """Lets through only keyboard use that can be typing. A key held down repeats at almost every
    look, and nobody types while moving the mouse. Both happen in games."""
    LOOKS = 16
    MOUSE_LOOKS = 20 # About a second

    def __init__(self):
        self.looks = deque(maxlen=self.LOOKS)
        self.mouse = deque(maxlen=self.MOUSE_LOOKS)
        self.is_held = False

    def look(self, key, mouse):
        """key and mouse: whether each was used since the last look."""
        self.mouse.append(mouse)
        if key or not mouse: self.looks.append(key) # The mouse can hide a key, so that look tells nothing
        # A look or two can miss a repeat, and it only ends once there are real gaps
        self.is_held = sum(self.looks) >= self.LOOKS * (0.8 if self.is_held else 0.93)
        return key and not self.is_held and sum(self.mouse) < 4 # A bumped desk can move the mouse a little


class Sense(threading.Thread):
    """Collects the moments of keyboard use, and hears Digit's own shortcut, Ctrl+Shift+L.

    Windows itself recognizes the shortcut and reports only that, so no other key gets here.
    """
    POLL = 0.05
    REST = 0.2 # Seconds between looks while nobody uses the computer
    SAME_INPUT = 40 # Milliseconds between a mouse message and the input it belongs to

    def __init__(self, typing=True, on_shortcut=None):
        super().__init__(daemon=True, name="typing-sense")
        self.typing, self.on_shortcut = typing, on_shortcut
        self.moments = deque(maxlen=200)
        self.ending = threading.Event()

    def take(self):
        """The moments since the last call, as time.monotonic() values."""
        taken = []
        while self.moments: taken.append(self.moments.popleft())
        return taken

    def stop(self):
        self.ending.set()
        if self.is_alive(): self.join(1) # The shortcut has to be free before it is asked for again

    def run(self):
        try:
            self.listen()
        except Exception as e:
            print(f"Typing Sense Error: {e}")

    def listen(self):
        windows = []
        if self.typing:
            # The mouse has its own window, because a palm on the touchpad is normal while typing
            windows = [user32.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, wintypes.HWND(MESSAGE_ONLY), None, None, None) for _ in range(2)]
            for page, usage in POINTERS:
                window = windows[0 if page == 0x01 else 1]
                device = RawDevice(page, usage, RIDEV_INPUTSINK, window)
                worked = user32.RegisterRawInputDevices(ctypes.byref(device), 1, ctypes.sizeof(device))
                if not worked and usage == 0x02 and page == 0x01:
                    print("Typing Sense: off, because mouse and keyboard can't be told apart here.")
                    self.typing = False
        if self.on_shortcut:
            if user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, ord("L")):
                print("Hotkey Ready (Ctrl+Shift+L)")
            else:
                print("Hotkey Error: another program already uses Ctrl+Shift+L.")
        try:
            self.watch(windows[0] if windows else None)
        finally:
            if self.on_shortcut: user32.UnregisterHotKey(None, 1)
            for window in windows: user32.DestroyWindow(window)

    def watch(self, mouse_window):
        message, info, cursor = wintypes.MSG(), LastInput(), wintypes.POINT()
        info.size = ctypes.sizeof(info)
        pointer_times = deque(maxlen=64)
        last_place = seen = waiting = None
        keys = KeyFilter()
        last_change = time.monotonic()
        while not self.ending.wait(self.POLL if time.monotonic() - last_change < 5 else self.REST):
            mouse = False
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                if message.message == WM_HOTKEY and self.on_shortcut:
                    self.on_shortcut()
                elif message.message == WM_INPUT:
                    pointer_times.append(message.time)
                    mouse = mouse or message.hWnd == mouse_window
                    user32.DispatchMessageW(ctypes.byref(message)) # Windows cleans up after it
                else:
                    user32.DispatchMessageW(ctypes.byref(message))
            if not self.typing: continue
            user32.GetLastInputInfo(ctypes.byref(info))
            user32.GetCursorPos(ctypes.byref(cursor))
            place = (cursor.x, cursor.y)
            moved, last_place = place != last_place and last_place is not None, place
            key = False
            # One look later, because the mouse's own message can come after the time changes
            if waiting is not None:
                by_pointer = moved or any(abs((waiting - t + 0x80000000) % 0x100000000 - 0x80000000) <= self.SAME_INPUT for t in pointer_times)
                key = not by_pointer
            if keys.look(key, mouse or moved): self.moments.append(time.monotonic())
            waiting = None
            if seen is not None and info.time != seen:
                waiting, last_change = info.time, time.monotonic()
            seen = info.time


def active_window():
    """Where the window the user works in is, in real pixels: (left, top, right, bottom, (x, y) of the text cursor).

    The last one is None if the program doesn't tell. Never reads a title or any text.
    """
    if not IS_WINDOWS: return None
    window, rect = user32.GetForegroundWindow(), wintypes.RECT()
    if not window or not user32.GetWindowRect(window, ctypes.byref(rect)): return None
    caret = None
    info = GuiThread()
    info.size = ctypes.sizeof(info)
    if user32.GetGUIThreadInfo(user32.GetWindowThreadProcessId(window, None), ctypes.byref(info)) and info.caret:
        point = wintypes.POINT(info.caret_area.left, info.caret_area.top)
        if user32.ClientToScreen(info.caret, ctypes.byref(point)): caret = (point.x, point.y)
    return rect.left, rect.top, rect.right, rect.bottom, caret


def is_full_screen():
    """True during a game, a presentation or a full-screen video."""
    if not IS_WINDOWS: return False
    state = ctypes.c_int()
    return shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4)
