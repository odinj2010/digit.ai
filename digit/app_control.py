"""Opens and closes the programs listed in Trusted Apps.

Commands come from Trusted Apps, never from the model, and never go through a
shell. Closing asks an app to quit, so it can still offer to save your work.
"""
import os
import re
import shlex
import subprocess
import sys

import psutil

IS_WINDOWS = sys.platform == "win32"

LINUX_APPS = {
    "browser": "firefox",
    "firefox": "firefox",
    "chrome": "google-chrome",
    "terminal": "gnome-terminal",
    "calculator": "gnome-calculator",
    "files": "nautilus",
    "spotify": "spotify",
    "discord": "discord",
    "code": "code",
    "notepad": "gedit",
}

# Names ending in ":" are links that Windows opens in the matching app. They
# work wherever the app is installed, including from the Microsoft Store.
WINDOWS_APPS = {
    "browser": "default browser",
    "firefox": "firefox",
    "chrome": "chrome",
    "terminal": "powershell",
    "calculator": "calc",
    "files": "explorer",
    "spotify": "spotify:",
    "discord": "discord:",
    "code": "vscode:",
    "notepad": "notepad",
    "windows media player": "wmplayer",
    "media player": "wmplayer",
}

DEFAULT_APPS = WINDOWS_APPS if IS_WINDOWS else LINUX_APPS

DEFAULT_BROWSER = "default browser" # As a command: the browser that Windows opens links in
# Names that lists saved by an older Digit don't have yet
NEW_APPS = ("windows media player", "media player")

# Programs whose process name differs from the command that starts them
PROCESS_NAMES = {
    "calc": {"calc", "calculator", "calculatorapp"},
    "gnome-terminal": {"gnome-terminal", "gnome-terminal-server"},
    "google-chrome": {"google-chrome", "chrome"},
    "google-chrome-stable": {"google-chrome-stable", "chrome"},
    "ms-settings": {"systemsettings"},
    # Windows 11 opens PowerShell inside Windows Terminal
    "powershell": {"powershell", "windowsterminal"},
    "vscode": {"code"},
    "wt": {"windowsterminal"},
}


class AppError(Exception):
    """An app couldn't be opened or closed. The message is shown to the user."""


def default_browser():
    """The program that Windows opens links in, such as C:\\...\\floorp.exe, or "" if it can't tell."""
    if not IS_WINDOWS:
        return ""
    import ctypes
    path, size = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ASSOCSTR_EXECUTABLE = 2
    failed = ctypes.windll.shlwapi.AssocQueryStringW(0, ASSOCSTR_EXECUTABLE, "https", "open", path, ctypes.byref(size))
    return path.value if not failed and path.value.lower().endswith(".exe") else ""


def upgrade_apps(config):
    """Brings the saved Trusted Apps up to date on Windows. New names are added only once, so the user can remove them."""
    if not IS_WINDOWS:
        return
    apps = {
        # "browser" used to be Edge, whichever browser the user had. msedge.exe still means Edge.
        name: WINDOWS_APPS[name] if command == LINUX_APPS.get(name) or name == "browser" and command == "msedge" else command
        for name, command in config["apps_map"].items()
    }
    added = list(config.get("apps_added", []))
    new = {name: WINDOWS_APPS[name] for name in NEW_APPS}
    browser = default_browser()
    if browser:
        new[_base_name(browser)] = _base_name(browser) if browser.lower().endswith(("\\msedge.exe", "\\chrome.exe", "\\firefox.exe")) else f'"{browser}"'
    known = {name.strip().lower() for name in apps}
    for name, command in new.items():
        if name not in added:
            added.append(name)
            if name not in known:
                apps[name] = command
    config["apps_map"], config["apps_added"] = apps, added


def find_command(apps, name):
    """Looks up a Trusted App by name, ignoring case."""
    wanted = name.strip().strip("\"'").lower()
    for trigger, command in apps.items():
        if trigger.strip().lower() == wanted and command.strip():
            if command.strip().lower() == DEFAULT_BROWSER:
                browser = default_browser()
                return f'"{browser}"' if browser else "msedge" if IS_WINDOWS else "firefox"
            return command.strip()
    raise AppError(f"I don't know an app called \"{wanted}\". You can add it in Settings > Apps.")


def open_app(apps, name):
    program, args = split_command(find_command(apps, name))
    try:
        if IS_WINDOWS:
            # Finds installed apps that aren't on the PATH, such as Chrome
            os.startfile(program, "open", args, os.path.expanduser("~"))
        else:
            subprocess.Popen([program, *args], start_new_session=True)
    except (OSError, ValueError) as e:
        print(f"Open App Error: {e}")
        raise AppError(f"I couldn't open {name}. Check its command in Settings > Apps.") from e


def close_app(apps, name):
    program, _ = split_command(find_command(apps, name))
    names = process_names(program)
    if IS_WINDOWS:
        found = _close_windows(names, name)
    else:
        found = _terminate(names, name)
    if not found:
        raise AppError(f"I couldn't find {name} running.")


def split_command(command):
    """Splits a command into the program and its arguments.

    The arguments are a string on Windows and a list elsewhere, which is what
    each system's way of starting programs expects.
    """
    if not IS_WINDOWS:
        try:
            program, *args = shlex.split(os.path.expanduser(command))
        except ValueError as e:
            raise AppError(f"This command in Settings > Apps isn't valid: {command}") from e
        return program, args

    command = os.path.expandvars(command)
    # A quoted path, a full path that may contain spaces, or a single word
    match = (re.match(r'"([^"]+)"\s*(.*)$', command)
             or re.match(r"((?:[a-z]:|\\)\\.+?\.(?:exe|bat|cmd|lnk))(?:\s+(.*))?$", command, re.IGNORECASE)
             or re.match(r"(\S+)\s*(.*)$", command))
    return match[1], match[2] or ""


def process_names(program):
    """The process names, in lower case, that a program can run as."""
    link = re.match(r"([a-z][a-z0-9+.-]+):", program, re.IGNORECASE) # Not a drive letter
    name = link[1] if link else _base_name(program)
    return PROCESS_NAMES.get(name.lower(), {name.lower()})


def _base_name(path):
    name = re.split(r"[\\/]", path)[-1].lower()
    return re.sub(r"\.(exe|bat|cmd|lnk)$", "", name)


def _own_pids():
    """Digit's process and everything it was started from, such as a terminal."""
    me = psutil.Process()
    return {me.pid, *(p.pid for p in me.parents())}


def _refuse_own(name):
    raise AppError(f"I'm running inside {name}, so closing it would close me too.")


def _terminate(names, name):
    """Linux/Mac: asks matching processes of this user to quit."""
    matches = {}
    for proc in psutil.process_iter():
        try:
            if proc.uids().real != os.getuid() or proc.status() == psutil.STATUS_ZOMBIE:
                continue
            candidates = {proc.name(), _base_name(proc.exe())}
            candidates.update(_base_name(arg) for arg in proc.cmdline()[:1])
            if names & {c.lower() for c in candidates}:
                matches[proc.pid] = proc
        except psutil.Error:
            continue

    if matches.keys() & _own_pids():
        _refuse_own(name)
    for proc in matches.values():
        try:
            # An app's helper processes quit along with it
            if proc.ppid() not in matches:
                proc.terminate()
        except psutil.Error as e:
            print(f"Close App Error: {e}")
    return bool(matches)


def _close_windows(names, name):
    """Windows: does the same as clicking X on each of the app's windows."""
    import ctypes
    from ctypes import wintypes

    WM_CLOSE = 0x0010
    GA_ROOTOWNER = 3
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32")
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.EnumChildWindows.argtypes = [wintypes.HWND, callback_type, wintypes.LPARAM]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    kernel32.GetConsoleWindow.restype = wintypes.HWND

    def collect(enumerate_windows, *args):
        handles = []

        @callback_type
        def add(hwnd, _):
            handles.append(hwnd)
            return True

        enumerate_windows(*args, add, 0)
        return handles

    def window_pid(hwnd):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    def window_class(hwnd):
        buffer = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buffer, len(buffer))
        return buffer.value

    process_name = {}
    for proc in psutil.process_iter(["name"]):
        process_name[proc.pid] = _base_name(proc.info["name"] or "")

    targets = []
    for hwnd in collect(user32.EnumWindows):
        if not user32.IsWindowVisible(hwnd):
            continue
        kind = window_class(hwnd)
        pids = {window_pid(hwnd)}
        if kind == "ApplicationFrameWindow":
            # Windows draws the frame of Store apps; the app itself is inside
            pids = {window_pid(child) for child in collect(user32.EnumChildWindows, hwnd)} - pids
        pids = {pid for pid in pids if process_name.get(pid) in names}
        # Explorer also draws the desktop and taskbar, so only close its folder windows
        if pids and (names != {"explorer"} or kind == "CabinetWClass"):
            targets.append((hwnd, pids))

    own_pids = _own_pids()
    console = kernel32.GetConsoleWindow()
    own_window = user32.GetAncestor(console, GA_ROOTOWNER) if console else None
    for hwnd, pids in targets:
        # Folder windows are safe to close even if Digit was started from one
        started_from = bool(pids & own_pids) and names != {"explorer"}
        # Windows Terminal hides which of its windows Digit is in on some versions
        hidden_terminal = (own_window and window_class(own_window) == "PseudoConsoleWindow"
                           and any(process_name[pid] == "windowsterminal" for pid in pids))
        if hwnd == own_window or started_from or hidden_terminal:
            _refuse_own(name)

    for hwnd, _ in targets:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    return bool(targets)
