"""The first start after installing: gets Ollama and the AI model, with the user's OK.

startup.py opens this window as long as setup.pending exists, which only the Windows installer creates.
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

import graphics_chip
import paths
import startup

# The models that chat and see the screen: download size, and an Ollama version that surely runs them
MODEL = "bonsai-2:4b" # Smart, but needs a graphics chip: far too slow on a processor
SMALL_MODEL = "qwen3-vl:2b-instruct" # For computers without one
MODELS = {MODEL: (1.6e9, (0, 40, 25)), SMALL_MODEL: (1.9e9, (0, 12, 7))}
MODEL_MEMORY = 2.8e9 # Of the graphics chip's own memory, so 3 GB chips count too
OLLAMA_SETUP = "https://ollama.com/download/OllamaSetup.exe"
OLLAMA_SIZE = 2.1e9 # Its download, as of December 2026
OLLAMA_SPACE = 4e9 # What Ollama says it needs
CONFIG = paths.DATA / "config.json"

BACKGROUND, TEXT, QUIET, ACCENT = "#16202b", "#e8f4f8", "#9fb3c1", "#2b7bff"


class SetupError(Exception):
    """Has a message that the user can act on."""


class OldOllama(SetupError):
    """Ollama is there, but may not know the model."""


def pick_model():
    """The best model that this computer can run quickly."""
    try:
        memory = max((chip[2] for chip in graphics_chip.list_chips()), default=0)
    except Exception as e:
        print(f"Graphics chips not listed, so taking the small model: {e}")
        memory = 0
    return MODEL if memory >= MODEL_MEMORY else SMALL_MODEL


def use_model():
    """A new Digit uses the model that this window gets. Never changes existing settings."""
    if not CONFIG.exists():
        model = pick_model()
        CONFIG.write_text(json.dumps({"chat_model": model, "vision_model": model}, indent=4), encoding="utf-8")


def choose_updates():
    """The user wants Digit to look for new versions once a day. See updates.py."""
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        CONFIG.write_text(json.dumps({**config, "update_check": True}, indent=4), encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"Update Setting Error: {e}")


def wanted_model():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8")).get("chat_model", MODEL)
    except (OSError, ValueError):
        return MODEL


def ollama_version():
    """Such as (0, 40, 25), or None if Ollama isn't running or doesn't say."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=5) as answer:
            return tuple(int(n) for n in re.findall(r"\d+", json.load(answer)["version"])[:3])
    except (OSError, ValueError, KeyError):
        return None


def too_old(name):
    version, needed = ollama_version(), MODELS.get(name, (0, None))[1]
    return bool(version and needed and (0, 0, 0) < version < needed) # 0.0.0 is a build from source


def model_size(name):
    return MODELS.get(name, (0, None))[0]


def has_model(name):
    import ollama
    full = name if ":" in name else name + ":latest"
    return any(m.model == full for m in ollama.Client(timeout=10).list().models)


def size(count):
    return f"{count / 1e9:.1f} GB" if count >= 1e9 else f"{count / 1e6:.0f} MB"


# --- The steps, which run outside the window's thread ---------------------------

def get_ollama(report):
    folder = tempfile.mkdtemp(prefix="digit_setup_")
    try:
        program = Path(folder, "OllamaSetup.exe")
        with urllib.request.urlopen(OLLAMA_SETUP, timeout=60) as answer, open(program, "wb") as file:
            total, done = int(answer.headers.get("Content-Length") or 0), 0
            while chunk := answer.read(1 << 18):
                file.write(chunk)
                done += len(chunk)
                report("Downloading Ollama", done, total)
        if total and done != total:
            raise SetupError("The Ollama download stopped early. Check your internet connection and try again.")
        report("Checking the Ollama download")
        check_signature(program)
        report("Installing Ollama. This can take a few minutes")
        result = subprocess.run([str(program), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"])
        if result.returncode or not startup.find_ollama():
            raise SetupError("Ollama didn't install. Get it from ollama.com, then start Digit again.")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check_signature(program):
    """Only runs an installer that Windows says is really signed by Ollama."""
    script = ("$s = Get-AuthenticodeSignature -LiteralPath $env:DIGIT_FILE; "
              "\"$($s.Status)|$($s.SignerCertificate.Subject)\"")
    # A PowerShell 7 parent would leave module paths that Windows PowerShell can't use
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    answer = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                            env={**env, "DIGIT_FILE": str(program)}, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, errors="replace", timeout=120,
                            creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
    print(f"Ollama's signature: {answer}")
    status, _, signer = answer.partition("|")
    if status != "Valid" or "ollama" not in signer.lower():
        raise SetupError("Windows couldn't confirm that the download comes from Ollama, so it wasn't installed. "
                         "Get Ollama from ollama.com, then start Digit again.")


def get_model(name, report):
    import ollama
    parts = {}
    for step in ollama.Client().pull(name, stream=True):
        if step.digest and step.total:
            parts[step.digest] = (step.completed or 0, step.total)
            report("Downloading the AI model", sum(p[0] for p in parts.values()), sum(p[1] for p in parts.values()))
        else:
            report("Checking the AI model")


def get_memory_model(report):
    """Digit's long-term memory would otherwise get this during the first chat."""
    report("Preparing Digit's memory")
    try:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
        ONNXMiniLM_L6_V2()(["Hello"])
    except Exception as e:
        print(f"Memory Model Error: {e}") # The first chat tries again


def run_steps(report, may_update):
    import ollama
    name = wanted_model()
    if not startup.find_ollama() or may_update and too_old(name):
        get_ollama(report)
    report("Starting Ollama")
    if not startup.wake_ollama():
        raise SetupError("Ollama is installed but didn't start. Open Ollama from the Start menu, then try again.")
    old = OldOllama("Your Ollama is too old for Digit's AI model. Digit can update it: "
                    f"that is another download, about {size(OLLAMA_SIZE)}.")
    if too_old(name):
        raise old
    if not has_model(name):
        try:
            get_model(name, report)
        except ollama.ResponseError as e:
            if "newer version" not in str(e):
                raise
            raise old from e
    get_memory_model(report)


def missing_space(needs_ollama, name):
    """How much more room the user's drive needs, or 0."""
    needed = model_size(name) + (OLLAMA_SPACE if needs_ollama else 0)
    return max(0, needed - shutil.disk_usage(Path.home()).free)


# --- The window -----------------------------------------------------------------

class Window:
    def __init__(self):
        import tkinter
        from tkinter import ttk
        self.news = queue.Queue()
        self.result = startup.SETUP_CLOSED
        self.model = wanted_model()
        found = startup.find_ollama()
        self.needs_ollama = not found or too_old(self.model)

        self.root = root = tkinter.Tk()
        root.title("Set up Digit")
        root.configure(bg=BACKGROUND, padx=32, pady=24)
        root.resizable(False, False)
        root.iconbitmap(default=str(startup.ICON))

        def label(text, color, points, weight="normal", space=(0, 10)):
            widget = tkinter.Label(root, text=text, bg=BACKGROUND, fg=color, font=("Segoe UI", points, weight),
                                   justify="left", anchor="w", wraplength=460)
            widget.pack(fill="x", pady=space)
            return widget

        label("One more thing before Digit wakes up", TEXT, 15, "bold")
        items = [f"•  A newer Ollama, because yours is too old, about {size(OLLAMA_SIZE)}" if found else
                 f"•  Ollama, the free program that runs the AI model, about {size(OLLAMA_SIZE)}"] if self.needs_ollama else []
        items.append(f"•  The AI model, about {size(model_size(self.model))}" if self.model in MODELS else f"•  The AI model, {self.model}")
        label("Digit thinks with an AI model that runs on your own computer. "
              "To get it, Digit will download:\n\n" + "\n".join(items) +
              "\n\nThis only happens once. How long it takes depends on your internet.", TEXT, 10)

        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Digit.Horizontal.TProgressbar", background="#63ecff", troughcolor="#0d141b",
                        bordercolor=BACKGROUND, lightcolor="#63ecff", darkcolor="#63ecff")
        self.bar = ttk.Progressbar(root, style="Digit.Horizontal.TProgressbar", length=460)
        self.bar.pack(fill="x", pady=(8, 6))
        self.status = label(" ", QUIET, 9, space=(0, 14))

        self.updates = tkinter.BooleanVar(root, False)
        tkinter.Checkbutton(root, text="Look for new versions of Digit once a day. It asks GitHub and sends nothing about you.",
                            variable=self.updates, bg=BACKGROUND, fg=TEXT, selectcolor="#0d141b", activebackground=BACKGROUND, padx=0, bd=0, highlightthickness=0,
                            activeforeground=TEXT, font=("Segoe UI", 9), anchor="w", justify="left", wraplength=430).pack(fill="x", pady=(0, 14))

        buttons = tkinter.Frame(root, bg=BACKGROUND)
        buttons.pack(fill="x")
        look = {"font": ("Segoe UI", 10), "relief": "flat", "padx": 16, "pady": 6, "cursor": "hand2"}
        self.go = tkinter.Button(buttons, text="Download and start", command=self.begin, bg=ACCENT, fg="white",
                                 activebackground="#1f66dd", activeforeground="white", **look)
        self.go.pack(side="right")
        self.later = tkinter.Button(buttons, text="Not now, just start Digit", command=self.skip, bg="#263442",
                                    fg=TEXT, activebackground="#314354", activeforeground=TEXT, **look)
        self.later.pack(side="right", padx=(0, 10))

        root.update_idletasks()
        x = (root.winfo_screenwidth() - root.winfo_reqwidth()) // 2
        y = (root.winfo_screenheight() - root.winfo_reqheight()) // 3
        root.geometry(f"+{x}+{y}")
        root.lift()
        root.focus_force()

    def begin(self):
        missing = missing_space(self.needs_ollama, self.model)
        if missing:
            self.status.config(text=f"Your drive needs {size(missing)} more free space first.")
            return
        self.go.config(state="disabled")
        self.later.config(state="disabled")
        threading.Thread(target=self.work, daemon=True).start()
        self.follow()

    def work(self):
        try:
            run_steps(lambda text, done=0, total=0: self.news.put(("step", text, done, total)), self.needs_ollama)
            self.news.put(("done",))
        except OldOllama as e:
            self.needs_ollama = True
            self.news.put(("failed", str(e), "Update Ollama"))
        except SetupError as e:
            self.news.put(("failed", str(e)))
        except Exception as e:
            print(f"Setup Error: {type(e).__name__}: {e}")
            self.news.put(("failed", f"That didn't work. Check your internet connection and try again.\n({e})"))

    def follow(self):
        news = None
        while not self.news.empty():
            news = self.news.get()
            if news[0] != "step":
                break
        if news and news[0] == "done":
            startup.SETUP_FILE.unlink(missing_ok=True)
            return self.leave()
        if news and news[0] == "failed":
            self.bar.stop()
            self.bar.config(mode="determinate", value=0)
            self.status.config(text=news[1])
            self.go.config(state="normal", text=news[2] if len(news) > 2 else "Try again")
            self.later.config(state="normal")
            return
        if news:
            self.show(*news[1:])
        self.root.after(100, self.follow)

    def show(self, text, done, total):
        if total:
            self.bar.stop()
            self.bar.config(mode="determinate", maximum=total, value=done)
            text += f": {size(done)} of {size(total)}"
        elif str(self.bar.cget("mode")) != "indeterminate":
            self.bar.config(mode="indeterminate", maximum=100)
            self.bar.start(15)
        self.status.config(text=text + ("" if total else "..."))

    def skip(self): # setup.pending stays, so the next start asks again
        self.leave()

    def leave(self):
        if self.updates.get(): choose_updates()
        self.result = 0
        self.root.destroy()


def main():
    use_model()
    if startup.IS_WINDOWS:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1) # Sharp text on scaled screens
    if startup.find_ollama() and startup.wake_ollama() and has_model(wanted_model()):
        startup.SETUP_FILE.unlink(missing_ok=True) # Nothing to get
        return 0
    window = Window()
    window.root.mainloop()
    return window.result


if __name__ == "__main__":
    sys.exit(main())
