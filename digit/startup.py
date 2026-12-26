"""Starts Digit: from a shortcut or with Windows, without a console, and only once.

Run "python digit/startup.py" to put a Digit shortcut on the Windows desktop.
"""
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import paths

IS_WINDOWS = sys.platform == "win32"
ICON = paths.ROOT / "digit.ico" # Where shortcuts look for it
SPLASH_IMAGE = paths.ASSETS / "sprites/splash.png"
LOG_FILE = paths.DATA / "digit.log"
LOCK_FILE = paths.DATA / "digit.lock"
CALL_FILE = paths.DATA / "digit.call" # A second Digit leaves this to get the first one's attention
SETUP_FILE = paths.ROOT / "setup.pending" # The Windows installer leaves this until the AI model is ready

WITH_WINDOWS = "--with-windows" # Tells Digit that it was started at sign-in
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Where Task Manager and Windows Settings keep their own on/off switch
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

SETUP_CLOSED = 3 # first_setup.py ends with this when its window is closed: don't start Digit

ANSWER_TIMEOUT = 60  # Seconds a second Digit waits for the first one to answer or close
OLLAMA_AT_SIGN_IN = 60 # Seconds that Ollama gets to start by itself when Windows starts
OLLAMA_TIMEOUT = 45  # Seconds to wait after starting Ollama
ANSWER_LIMIT = 300   # Seconds that the model gets for one answer, including loading it

_lock = None # Stays open, because closing the file frees the lock
_splash = None
_ollama_lock = threading.Lock()
_ollama = None # The connection for chat()


# --- Starting -----------------------------------------------------------------

def prepare():
    """The first thing main.py does, before the slow imports."""
    paths.DATA.mkdir(exist_ok=True)
    if not wait_for_turn():
        sys.exit()
    try:
        paths.gather()
    except OSError as e:
        _tell(f"Digit can't move its files into its data folder yet. If Digit is still running, close it. Otherwise restart the computer, then try again.\n\n{e}")
        sys.exit(1)
    os.chdir(paths.DATA) # What Digit writes lands here
    sys.excepthook = _show_failure
    if IS_WINDOWS and not _has_console():
        _hide_consoles()
    if sys.stdout is None or sys.stderr is None: # Started without a console
        log = open(LOG_FILE, "w", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    if SETUP_FILE.exists() and WITH_WINDOWS not in sys.argv:
        _run_first_setup()
    if sys.stdout is not sys.__stdout__ and WITH_WINDOWS not in sys.argv: # Started without a console
        _show_splash()


def finish(pet, answer_call):
    """Digit is on the screen. answer_call runs when someone tries to start Digit again."""
    from PyQt6.QtCore import QTimer

    sys.excepthook = _log_error
    if _splash:
        _splash.stdin.close() # The splash closes when its input ends

    CALL_FILE.unlink(missing_ok=True) # Impatient double-clicks while Digit was starting

    def check():
        if CALL_FILE.exists():
            try:
                CALL_FILE.unlink()
            except OSError:
                return # Still being written, so try again next time
            answer_call()
    timer = QTimer(pet)
    timer.timeout.connect(check)
    timer.start(500)

    patience = OLLAMA_AT_SIGN_IN if WITH_WINDOWS in sys.argv else 0
    threading.Thread(target=wake_ollama, args=(patience,), daemon=True).start()


def wait_for_turn():
    """True if this is the only Digit. Otherwise calls the running one, and returns False."""
    if _take_lock():
        return True
    CALL_FILE.touch()
    deadline = time.monotonic() + ANSWER_TIMEOUT
    while time.monotonic() < deadline:
        time.sleep(0.2)
        if not CALL_FILE.exists():
            return False # It answered
        if _take_lock(): # It was just closing
            CALL_FILE.unlink(missing_ok=True)
            return True
    CALL_FILE.unlink(missing_ok=True)
    _tell("Digit is already running but isn't answering. Close it in Task Manager (it is called Python), then try again.")
    return False


def _take_lock():
    """The system frees the lock when Digit ends, even after a crash."""
    global _lock
    file = open(LOCK_FILE, "a")
    try:
        if IS_WINDOWS:
            import msvcrt
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        file.close()
        return False
    _lock = file
    return True


def _has_console():
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetConsoleWindow.restype = ctypes.c_void_p
    return bool(kernel32.GetConsoleWindow())


def _hide_consoles():
    """Without a console of its own, Digit would flash one for each helper, such as the voice."""
    original = subprocess.Popen.__init__

    def start(self, *args, creationflags=0, **kwargs):
        if not creationflags & (subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS):
            creationflags |= subprocess.CREATE_NO_WINDOW
        original(self, *args, creationflags=creationflags, **kwargs)
    subprocess.Popen.__init__ = start


def _show_failure(kind, error, trace):
    """Without a console, a failed start would show nothing at all."""
    traceback.print_exception(kind, error, trace)
    if issubclass(kind, KeyboardInterrupt):
        return
    where = f"\n\nThe details are in {LOG_FILE}" if sys.stderr is not sys.__stderr__ else ""
    _tell(f"Digit couldn't start.\n\n{kind.__name__}: {error}{where}")


_logged = {} # Where an error came from: when it was last written down


def _log_error(kind, error, trace):
    """While Digit runs. Without this, Qt closes Digit after an error in any one feature."""
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, error, trace)
        return
    last = trace
    while last and last.tb_next:
        last = last.tb_next
    where = (kind, last and (last.tb_frame.f_code.co_filename, last.tb_lineno))
    if time.monotonic() - _logged.get(where, -60) >= 60: # Some things run 30 times a second
        _logged[where] = time.monotonic()
        traceback.print_exception(kind, error, trace)


def _tell(message):
    print(message)
    if IS_WINDOWS and not _has_console():
        import ctypes
        ctypes.WinDLL("user32").MessageBoxW(None, message, "Digit", 0x40 | 0x10000) # Info icon, in front


def _run_first_setup():
    """After installing: gets Ollama and the AI model, in a window of its own."""
    setup = subprocess.Popen([sys.executable, str(paths.CODE / "first_setup.py")], stdin=subprocess.DEVNULL,
                             stdout=sys.stdout, stderr=sys.stderr)
    while setup.poll() is None:
        CALL_FILE.unlink(missing_ok=True) # The setup window is already open, so a second start can end
        time.sleep(0.3)
    if setup.returncode == SETUP_CLOSED:
        sys.exit()
    # Any other failure shouldn't keep Digit from starting


# --- "Waking up" picture ------------------------------------------------------

def _show_splash():
    """In its own small process, because the slow imports would freeze it here."""
    global _splash
    try:
        _splash = subprocess.Popen([sys.executable, str(paths.CODE / "startup.py"), "--splash"], stdin=subprocess.PIPE,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        print(f"Splash Error: {e}")


def _run_splash():
    import tkinter

    def wait_for_end():
        sys.stdin.buffer.read() # Ends when Digit is ready, and also if it crashes
        os._exit(0)
    threading.Thread(target=wait_for_end, daemon=True).start()

    window = tkinter.Tk()
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.configure(bg="#16202b")
    image = tkinter.PhotoImage(file=str(SPLASH_IMAGE))
    tkinter.Label(window, image=image, bg="#16202b").pack(padx=48, pady=(24, 8))
    tkinter.Label(window, text="Digit is waking up...", bg="#16202b", fg="#e8f4f8",
                  font=("Segoe UI", 12)).pack(padx=32, pady=(0, 22))
    window.update_idletasks()
    x = (window.winfo_screenwidth() - window.winfo_reqwidth()) // 2
    y = (window.winfo_screenheight() - window.winfo_reqheight()) // 2
    window.geometry(f"+{x}+{y}")
    window.mainloop()


# --- Ollama -------------------------------------------------------------------

def chat(**kwargs):
    """ollama.chat(), but starts Ollama first if it isn't running, and doesn't wait forever."""
    global _ollama
    import httpx
    import ollama
    if _ollama is None:
        _ollama = ollama.Client(timeout=ANSWER_LIMIT)
    try:
        try:
            return _ollama.chat(**kwargs)
        except ConnectionError:
            if not wake_ollama():
                raise ConnectionError("Ollama, which runs my AI model, isn't running and I couldn't start it. "
                                      "Open Ollama, or get it from ollama.com, then try again.") from None
            return _ollama.chat(**kwargs)
    except httpx.TimeoutException:
        raise TimeoutError("My AI model didn't answer. The computer may be low on memory.") from None


def wake_ollama(patience=0):
    """Starts Ollama if it isn't running after this many seconds. True once it runs."""
    if _ollama_runs():
        return True
    with _ollama_lock: # A chat message and the start can both need it
        if _wait_for_ollama(patience):
            return True
        print("Ollama isn't running, so starting it...")
        if _start_ollama() and _wait_for_ollama(OLLAMA_TIMEOUT):
            print("Ollama is ready.")
            return True
    print("Ollama didn't start.")
    return False


def _ollama_runs():
    import ollama
    try:
        ollama.Client(timeout=3).list()
        return True
    except Exception:
        return False


def _wait_for_ollama(seconds):
    deadline = time.monotonic() + seconds
    while not _ollama_runs():
        if time.monotonic() >= deadline:
            return False
        time.sleep(1)
    return True


def find_ollama():
    """The Ollama program, or None if it isn't installed."""
    program = shutil.which("ollama")
    if not program and IS_WINDOWS:
        # A fresh install isn't on this program's PATH yet
        usual = Path(os.environ["LOCALAPPDATA"], r"Programs\Ollama\ollama.exe")
        program = usual if usual.exists() else None
    return program


def _start_ollama():
    if IS_WINDOWS:
        # Ollama's own sign-in shortcut starts it quietly, with its tray icon
        shortcut = Path(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs\Startup\Ollama.lnk")
        try:
            os.startfile(shortcut)
            return True
        except OSError:
            pass # Removed, for example because Ollama shouldn't start with Windows
    program = find_ollama()
    if not program:
        return False
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {"start_new_session": True}
    try:
        subprocess.Popen([str(program), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, **options)
        return True
    except OSError as e:
        print(f"Ollama Start Error: {e}")
        return False


# --- Desktop shortcut and starting with Windows ---------------------------------

def _pythonw():
    """The Python that runs Digit now, in its version without a console."""
    windowless = Path(sys.executable).with_name("pythonw.exe")
    return str(windowless if windowless.exists() else sys.executable)


def add_desktop_shortcut():
    """Puts Digit on the desktop. Raises OSError if that fails."""
    # Values go in as environment variables, so no path can break the script
    script = """
        $ErrorActionPreference = 'Stop'
        $folder = [Environment]::GetFolderPath('DesktopDirectory')
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $folder 'Digit.lnk'))
        $link.TargetPath = $env:DIGIT_PYTHON
        $link.Arguments = '"' + $env:DIGIT_MAIN + '"'
        $link.WorkingDirectory = $env:DIGIT_FOLDER
        $link.IconLocation = $env:DIGIT_ICON
        $link.Description = 'Start Digit'
        $link.Save()
    """
    values = {"DIGIT_PYTHON": _pythonw(), "DIGIT_MAIN": str(paths.ROOT / "main.py"),
              "DIGIT_FOLDER": str(paths.ROOT), "DIGIT_ICON": str(ICON)}
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env={**os.environ, **values},
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", check=True,
                       timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.SubprocessError as e:
        raise OSError(getattr(e, "stderr", None) or str(e)) from e


def _start_command():
    return f'"{_pythonw()}" "{paths.ROOT / "main.py"}" {WITH_WINDOWS}'


def starts_with_windows():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if winreg.QueryValueEx(key, "Digit")[0] != _start_command():
                return False # For a Digit in another folder
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY) as key:
            return not winreg.QueryValueEx(key, "Digit")[0][0] & 1 # Odd: turned off in Task Manager
    except (OSError, IndexError, TypeError):
        return True


def set_start_with_windows(wanted):
    import winreg
    if wanted:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, "Digit", 0, winreg.REG_SZ, _start_command())
    for path in [APPROVED_KEY] if wanted else [RUN_KEY, APPROVED_KEY]:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, "Digit")
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    if "--splash" in sys.argv:
        _run_splash()
    elif IS_WINDOWS:
        add_desktop_shortcut()
        print("Digit is on your desktop.")
    else:
        print("The desktop shortcut only works on Windows. Start Digit with: python main.py")
