"""Lets Digit strike a pose when the user presses Print Screen, before the screenshot is taken.

Windows takes the screenshot the moment the key arrives. So this reserves that one key (RegisterHotKey),
tells Digit, waits until it stands still, and then presses the key again for Windows, which does what it
always does. Windows reports only this one key: never add a keyboard hook or listener.

A screenshot matters more than a pose. That is why the key is held by a small helper program and not by
Digit itself: this file, started with "helper". If Digit hangs, the helper passes the key on after a
moment. If Digit ends or crashes, the helper ends too, and Windows then gives the key back by itself.
"""
import subprocess
import sys
import threading
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
ANSWER_SECONDS = 0.15 # How long Digit may take to say whether it poses
LONGEST_WAIT = 1.0 # A screenshot never waits longer for a pose
WATCH_SECONDS = 60 # How long a picture may take to arrive, for example while the user picks a part of the screen


class PrintScreen:
    """Digit's side. on_key() runs when the key was pressed, and answer() has to follow at once.
    on_taken() runs when there is a picture. Both run in a thread of their own."""

    def __init__(self, on_key, on_taken):
        self.on_key, self.on_taken = on_key, on_taken
        self.helper = None

    def start(self):
        if not IS_WINDOWS or self.helper and self.helper.poll() is None: return
        python = getattr(sys, "_base_executable", None) or sys.executable # Without the extra process of a .venv
        try:
            self.helper = subprocess.Popen([python, "-I", "-S", str(Path(__file__).resolve()), "helper"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL, text=True, bufsize=1, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as e:
            print(f"Print Screen Error: {e}")
            return
        threading.Thread(target=self.listen, args=(self.helper,), daemon=True, name="print-screen").start()

    def stop(self):
        helper, self.helper = self.helper, None
        if helper:
            try: helper.stdin.close() # It ends by itself then
            except OSError: pass

    def listen(self, helper):
        for line in helper.stdout:
            if helper is not self.helper: break
            if line == "key\n": self.on_key()
            elif line == "taken\n": self.on_taken()
            else: print("Print Screen:", line.strip())

    def answer(self, seconds):
        """How long the screenshot should wait for the pose. 0 if there is none."""
        try:
            self.helper.stdin.write(f"{seconds}\n")
            self.helper.stdin.flush()
        except (AttributeError, OSError, ValueError): pass # The helper has ended


# ---------------------------------------------------------------------------
# The helper. Only the standard library, and nothing that can take long.
# ---------------------------------------------------------------------------
def run_helper():
    import ctypes
    import os
    import queue
    import time
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    SNAPSHOT, NO_REPEAT, WM_HOTKEY, QS_ALLINPUT = 0x2C, 0x4000, 0x0312, 0x04FF
    EXTENDED, KEY_UP = 1, 2

    class KeyInput(ctypes.Structure):
        _fields_ = [("key", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class AnyInput(ctypes.Union):
        _fields_ = [("keyboard", KeyInput), ("room", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]

    class Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("what", AnyInput)]

    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]

    answers = queue.Queue()

    def read():
        for line in sys.stdin: answers.put(line)
        os._exit(0) # Digit is gone. Windows gives the key back.

    def tell(word):
        try:
            sys.stdout.write(word + "\n")
            sys.stdout.flush()
        except (OSError, ValueError): os._exit(0)

    def is_elevated(process):
        """Whether a program runs as administrator. Windows wouldn't let the key through to it."""
        handle = kernel32.OpenProcess(0x1000, False, process)
        if not handle: return True
        token, value, size = wintypes.HANDLE(), wintypes.DWORD(), wintypes.DWORD()
        try:
            if not advapi32.OpenProcessToken(handle, 8, ctypes.byref(token)): return True
            known = advapi32.GetTokenInformation(token, 20, ctypes.byref(value), 4, ctypes.byref(size))
            kernel32.CloseHandle(token)
            return bool(value.value) if known else True
        finally:
            kernel32.CloseHandle(handle)

    itself_elevated = is_elevated(os.getpid())
    elevated = {} # By process, for the last few

    def should_reserve():
        """Not during a game or a full-screen film, where a pause would hurt, and not in front of an administrator's window."""
        state = ctypes.c_int()
        if shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0 and state.value in (2, 3, 4): return False
        process = wintypes.DWORD()
        window = user32.GetForegroundWindow()
        if not window or itself_elevated: return True
        user32.GetWindowThreadProcessId(window, ctypes.byref(process))
        if process.value not in elevated:
            if len(elevated) > 20: elevated.clear()
            elevated[process.value] = is_elevated(process.value)
        return not elevated[process.value]

    reserved = refused = False

    def reserve(wanted):
        nonlocal reserved, refused
        if wanted == reserved: return
        if not wanted:
            user32.UnregisterHotKey(None, 1)
            reserved = False
            return
        reserved = bool(user32.RegisterHotKey(None, 1, NO_REPEAT, SNAPSHOT))
        if not reserved and not refused:
            refused = True
            tell(f"another program has the key (error {ctypes.get_last_error()}), so Digit doesn't pose for it.")

    def has_picture():
        """Whether the clipboard holds a picture. Doesn't open it."""
        return any(user32.IsClipboardFormatAvailable(kind) for kind in (2, 8, 17))

    def pass_on():
        """Presses the key for Windows, which takes the screenshot as always."""
        reserve(False)
        keys = (Input * 3)() # The user's own finger may still be on the key, so it goes up first
        for each, flags in zip(keys, (KEY_UP, 0, KEY_UP)):
            each.type = 1
            each.what.keyboard = KeyInput(SNAPSHOT, user32.MapVirtualKeyW(SNAPSHOT, 0), flags | EXTENDED, 0, 0)
        if user32.SendInput(3, keys, ctypes.sizeof(Input)) != 3:
            tell("Windows refused the key.")
            shell32.ShellExecuteW(None, "open", "ms-screenclip:", None, None, 1)

    threading.Thread(target=read, daemon=True).start()
    message = wintypes.MSG()
    watching, before = 0.0, 0 # Until when a picture may arrive, and the clipboard's number until then
    again = 0.0 # When the key may be reserved again
    last_pass = -9.0
    while True:
        now = time.monotonic()
        if now >= again: reserve(should_reserve())
        while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
            if message.message != WM_HOTKEY: continue
            before = user32.GetClipboardSequenceNumber()
            if time.monotonic() - last_pass > 0.6: # Otherwise it is the key that was just passed on
                while not answers.empty(): answers.get()
                tell("key")
                try: wait = min(LONGEST_WAIT, max(0.0, float(answers.get(timeout=ANSWER_SECONDS))))
                except (queue.Empty, ValueError): wait = 0.0
                time.sleep(wait)
            pass_on()
            last_pass = time.monotonic()
            again, watching = last_pass + 0.3, last_pass + WATCH_SECONDS
        if watching and user32.GetClipboardSequenceNumber() != before:
            before = user32.GetClipboardSequenceNumber()
            if has_picture():
                watching = 0.0
                tell("taken")
        if watching and time.monotonic() > watching: watching = 0.0
        user32.MsgWaitForMultipleObjects(0, None, False, 50 if watching or time.monotonic() < again else 300, QS_ALLINPUT)


if __name__ == "__main__" and sys.argv[1:] == ["helper"] and IS_WINDOWS:
    run_helper()
