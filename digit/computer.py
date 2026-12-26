"""What Digit can do to the computer itself: the recycle bin, volume, brightness, locking and so on.

Only fixed calls to Windows. No text of the user's or the model's ever becomes part of a command, nothing
needs administrator rights, and nothing deletes files, except for empty_bin(). pc_tasks.py decides when.
Everything here can take a moment, so it runs in the background. A Problem is shown to the user.
"""
import os
import subprocess
import sys
import time
from datetime import datetime

import psutil

IS_WINDOWS = sys.platform == "win32"


class Problem(Exception):
    """Something didn't work. The message is shown to the user."""


# What the user may call them, and where they are. Never built from what the user said
SETTINGS = {
    "": "ms-settings:", "display": "ms-settings:display", "sound": "ms-settings:sound", "wi-fi": "ms-settings:network-wifi", "network": "ms-settings:network",
    "bluetooth": "ms-settings:bluetooth", "battery": "ms-settings:batterysaver", "power": "ms-settings:powersleep", "storage": "ms-settings:storagesense",
    "apps": "ms-settings:appsfeatures", "default apps": "ms-settings:defaultapps", "startup apps": "ms-settings:startupapps", "notification": "ms-settings:notifications",
    "wallpaper": "ms-settings:personalization-background", "color": "ms-settings:colors", "taskbar": "ms-settings:taskbar", "lock screen": "ms-settings:lockscreen",
    "personalization": "ms-settings:personalization", "mouse": "ms-settings:mousetouchpad", "touchpad": "ms-settings:devices-touchpad", "keyboard": "ms-settings:typing",
    "printer": "ms-settings:printers", "time": "ms-settings:dateandtime", "language": "ms-settings:regionlanguage", "microphone": "ms-settings:privacy-microphone",
    "camera": "ms-settings:privacy-webcam", "privacy": "ms-settings:privacy", "update": "ms-settings:windowsupdate", "night light": "ms-settings:nightlight", "about": "ms-settings:about",
}
TOOLS = {"task manager": "taskmgr.exe", "control panel": "control.exe"}


def _windows_only():
    if not IS_WINDOWS: raise Problem("I only know how to do that on Windows.")


def _dll(name):
    import ctypes
    return ctypes.WinDLL(name, use_last_error=True)


class Com:
    """While it is open, this thread can use Windows objects."""
    def __enter__(self):
        if IS_WINDOWS: self.started = _dll("ole32").CoInitializeEx(None, 2) in (0, 1)
        return self

    def __exit__(self, *_):
        if IS_WINDOWS and self.started: _dll("ole32").CoUninitialize()


# --- Recycle bin ---

def look_in_bin():
    """Returns (how many things, how many bytes) are in the recycle bin, on all drives."""
    _windows_only()
    import ctypes
    class Info(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("bytes", ctypes.c_longlong), ("things", ctypes.c_longlong)]
    info = Info(ctypes.sizeof(Info))
    ask = _dll("shell32").SHQueryRecycleBinW
    ask.argtypes, ask.restype = [ctypes.c_wchar_p, ctypes.POINTER(Info)], ctypes.c_long
    if ask(None, ctypes.byref(info)) < 0: raise Problem("Windows won't tell me what's in the recycle bin.")
    return info.things, info.bytes


def empty_bin():
    """Deletes everything in the recycle bin for good. Only pc_tasks.py may call this, right after the user's yes."""
    _windows_only()
    import ctypes
    NO_QUESTION, NO_WINDOW, NO_SOUND = 1, 2, 4
    empty = _dll("shell32").SHEmptyRecycleBinW
    empty.argtypes, empty.restype = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_ulong], ctypes.c_long
    empty(None, None, NO_QUESTION | NO_WINDOW | NO_SOUND) # look_in_bin() tells whether it worked


# --- Drives, battery, network ---

def drives():
    """Returns [(name, bytes free, bytes in all), ...] of the drives inside the computer or plugged in."""
    found = []
    for part in psutil.disk_partitions():
        if "cdrom" in part.opts or not part.fstype or part.fstype in ("squashfs", "tmpfs", "overlay"): continue
        try: use = psutil.disk_usage(part.mountpoint)
        except OSError: continue # An empty card reader, or a locked drive
        found.append((part.mountpoint.rstrip("\\"), use.free, use.total))
    return found


def battery():
    """Returns (percent, whether it is plugged in, seconds left or None), or None without a battery."""
    state = psutil.sensors_battery()
    if not state: return None
    return round(state.percent), bool(state.power_plugged), state.secsleft if isinstance(state.secsleft, int) and 0 < state.secsleft < 86400 else None


def network():
    """Returns (names of the networks in use, whether the internet can be reached)."""
    _windows_only()
    import ctypes
    from music_sense import Guid, Com as Pointer, ole32
    manager = ctypes.c_void_p()
    ole32.CoCreateInstance(ctypes.byref(Guid("DCB00C01-570F-4A9B-8D69-199FDBA5723B")), None, 23, ctypes.byref(Guid("DCB00000-570F-4A9B-8D69-199FDBA5723B")), ctypes.byref(manager))
    names, CONNECTED = [], 1
    with Pointer(manager.value) as manager:
        online = manager.number(11, ctypes.c_short) != 0
        with manager.get(7, (ctypes.c_int, CONNECTED)) as networks:
            for _ in range(8):
                item, count = ctypes.c_void_p(), ctypes.c_ulong()
                networks.call(8, (ctypes.c_ulong, 1), (ctypes.c_void_p, ctypes.addressof(item)), (ctypes.c_void_p, ctypes.addressof(count)))
                if not count.value or not item.value: break
                with Pointer(item.value) as one:
                    text = ctypes.c_void_p()
                    one.call(7, (ctypes.c_void_p, ctypes.addressof(text)))
                    if text.value:
                        names.append(ctypes.wstring_at(text.value))
                        ctypes.WinDLL("oleaut32").SysFreeString(text)
    return names, online


# --- Volume ---

def _volume():
    _windows_only()
    import ctypes
    from music_sense import DEVICE_ENUMERATOR, EVERYTHING, I_DEVICE_ENUMERATOR, Guid, Com as Pointer, ole32
    found = ctypes.c_void_p()
    ole32.CoCreateInstance(ctypes.byref(DEVICE_ENUMERATOR), None, EVERYTHING, ctypes.byref(I_DEVICE_ENUMERATOR), ctypes.byref(found))
    kind = Guid("5CDF2C82-841E-4546-9722-0CF74078229A")
    with Pointer(found.value) as enumerator, enumerator.get(4, (ctypes.c_int, 0), (ctypes.c_int, 1)) as speaker:
        return speaker.get(3, (ctypes.c_void_p, ctypes.addressof(kind)), (ctypes.c_ulong, EVERYTHING), (ctypes.c_void_p, None))


def volume():
    """Returns (percent, whether the sound is off)."""
    import ctypes
    try:
        with _volume() as control: return round(control.number(9, ctypes.c_float) * 100), control.number(15, ctypes.c_int) != 0
    except OSError as e: raise Problem("I can't find the speakers.") from e


def set_volume(percent=None, silent=None):
    import ctypes
    try:
        with _volume() as control:
            if percent is not None: control.call(7, (ctypes.c_float, max(0, min(100, percent)) / 100), (ctypes.c_void_p, None))
            if silent is not None: control.call(14, (ctypes.c_int, int(silent)), (ctypes.c_void_p, None))
    except OSError as e: raise Problem("I couldn't change the volume.") from e


# --- What plays ---

def players():
    """The names of the programs that can be heard now, such as ["wmplayer"], without .exe. Digit isn't one of them."""
    _windows_only()
    import music_sense
    found = {}
    for attempt in range(4): # Songs have silent moments
        with Com(): programs = list(music_sense.sessions(music_sense.PLAYING))
        for process, level in programs:
            if process and level > 0.001: found[process] = max(level, found.get(process, 0))
        if found: break
        time.sleep(0.15)
    names = []
    for process in sorted(found, key=found.get, reverse=True):
        try: name = psutil.Process(process).name().lower().removesuffix(".exe")
        except psutil.Error: continue
        if name not in names: names.append(name)
    return names


def press_media(what, player=""):
    """Presses "next", "previous" or "play" (which also pauses), in Windows Media Player itself or with the keyboard's media key."""
    _windows_only()
    import ctypes
    user32 = _dll("user32")
    if player == "wmplayer": # The key could go to a browser that is paused
        user32.FindWindowW.argtypes, user32.FindWindowW.restype = [ctypes.c_wchar_p, ctypes.c_wchar_p], ctypes.c_void_p
        user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        window, WM_COMMAND = user32.FindWindowW("WMPlayerApp", None), 0x0111
        if window and user32.PostMessageW(window, WM_COMMAND, {"next": 18811, "previous": 18810, "play": 18808}[what], 0): return
    key, EXTENDED, UP = {"next": 0xB0, "previous": 0xB1, "play": 0xB3}[what], 1, 2
    user32.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ulong, ctypes.c_size_t]
    user32.keybd_event(key, 0, EXTENDED, 0)
    user32.keybd_event(key, 0, EXTENDED | UP, 0)


# --- Brightness. Windows has it only for a laptop's own screen ---

def _powershell(script):
    """Runs one of the two fixed lines below."""
    program = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    done = subprocess.run([program, "-NoProfile", "-NonInteractive", "-Command", f"$ErrorActionPreference='Stop'; {script}"], capture_output=True, text=True, timeout=20,
                          stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode: raise OSError("powershell failed")
    return done.stdout


def brightness():
    _windows_only()
    try: return int(_powershell("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Where-Object Active | Select-Object -First 1).CurrentBrightness").strip())
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        raise Problem("I can't change the brightness here. It only works for a laptop's own screen. A TV or monitor has its own buttons.") from e


def set_brightness(percent):
    _windows_only()
    percent = max(0, min(100, int(percent)))
    try: _powershell(f"Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | Where-Object Active | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=[uint32]0; Brightness=[byte]{percent}}} | Out-Null")
    except (OSError, subprocess.SubprocessError) as e: raise Problem("I couldn't change the brightness.") from e


# --- Windows, screen, power ---

def _tell_taskbar(message):
    _windows_only()
    import ctypes
    user32 = _dll("user32")
    user32.FindWindowW.argtypes, user32.FindWindowW.restype = [ctypes.c_wchar_p, ctypes.c_wchar_p], ctypes.c_void_p
    user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    WM_COMMAND = 0x0111
    taskbar = user32.FindWindowW("Shell_TrayWnd", None)
    if not taskbar or not user32.PostMessageW(taskbar, WM_COMMAND, message, 0): raise Problem("I couldn't reach your windows.")


def minimize_all(): _tell_taskbar(419) # What the taskbar's own menu sends


def bring_back(): _tell_taskbar(416)


def lock():
    _windows_only()
    if not _dll("user32").LockWorkStation(): raise Problem("Windows wouldn't let me lock it.")


def _may_power_off():
    """Turns on the right to shut down, which every user's programs have but which is off at first."""
    import ctypes
    class Right(ctypes.Structure):
        _pack_ = 4
        _fields_ = [("count", ctypes.c_ulong), ("id", ctypes.c_longlong), ("state", ctypes.c_ulong)]
    advapi, kernel = _dll("advapi32"), _dll("kernel32")
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    advapi.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p)]
    advapi.LookupPrivilegeValueW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p]
    advapi.AdjustTokenPrivileges.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    token, right = ctypes.c_void_p(), Right(1, 0, 2)
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x28, ctypes.byref(token)): return
    if advapi.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.addressof(right) + Right.id.offset): advapi.AdjustTokenPrivileges(token, False, ctypes.byref(right), 0, None, None)
    kernel.CloseHandle(token)


def sleep_kind():
    """"sleep" for the classic kind, "standby" for newer laptops that only turn off the screen and doze, or ""."""
    _windows_only()
    import ctypes
    known = (ctypes.c_ubyte * 256)() # SYSTEM_POWER_CAPABILITIES. S1 to S3 are bytes 3 to 5, AoAc is byte 20
    if not _dll("powrprof").GetPwrCapabilities(known): return ""
    return "sleep" if any(known[3:6]) else "standby" if known[20] else ""


def sleep():
    import ctypes
    kind = sleep_kind()
    if kind == "sleep":
        _may_power_off()
        if not _dll("powrprof").SetSuspendState(0, 0, 0): raise Problem("Windows wouldn't go to sleep.")
    elif kind == "standby":
        user32 = _dll("user32")
        user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        EVERYONE, WM_SYSCOMMAND, SC_MONITORPOWER, OFF = 0xFFFF, 0x0112, 0xF170, 2
        user32.PostMessageW(EVERYONE, WM_SYSCOMMAND, SC_MONITORPOWER, OFF)
    else: raise Problem("This computer can't sleep.")


def power(what):
    """"shut down", "restart" or "sign out". Without force, so programs can still ask to save. Only right after the user's yes."""
    _windows_only()
    if what == "sign out":
        if not _dll("user32").ExitWindowsEx(0, 0): raise Problem("Windows wouldn't sign you out.")
        return
    program = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shutdown.exe")
    # Not /t with a number above 0: Windows would then close programs without asking to save
    done = subprocess.run([program, {"shut down": "/s", "restart": "/r"}[what], "/t", "0"], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode: raise Problem(f"Windows wouldn't {what}.")


# --- Opening things ---

def open_place(where):
    """Opens a folder, or one of the fixed addresses from above."""
    try:
        if IS_WINDOWS: os.startfile(where)
        elif os.path.isdir(where): subprocess.Popen(["xdg-open", where], start_new_session=True)
        else: _windows_only()
    except OSError as e: raise Problem("Windows wouldn't open that.") from e


def open_setting(name): open_place(SETTINGS[name])


def open_tool(name):
    _windows_only()
    open_place(TOOLS[name])


def take_screenshot(folder):
    """Saves a picture of all screens, never over another file. Returns its path. Nobody else gets it, not even the model."""
    from PIL import ImageGrab
    try:
        picture = ImageGrab.grab(all_screens=True) if IS_WINDOWS else ImageGrab.grab()
        os.makedirs(folder, exist_ok=True)
        name, number = datetime.now().strftime("Screenshot %Y-%m-%d %H%M%S"), 1
        while True:
            path = os.path.join(folder, f"{name}{f' ({number})' if number > 1 else ''}.png")
            try: file = open(path, "xb")
            except FileExistsError: number += 1
            else: break
        with file: picture.save(file, "PNG")
    except OSError as e: raise Problem("I couldn't take the screenshot.") from e
    return path
