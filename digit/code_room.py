"""The sealed room in which Digit's own programs run.

Python runs here inside a hidden web page (Pyodide, Python made for browsers). The page has no files besides its own,
and every other address is refused, so a program can't reach the user's files, other programs or the internet.
See "The playground" in GEMINI.md before changing anything here.
"""
import json
import time

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QObject, QTimer, QUrl
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestJob, QWebEngineUrlSchemeHandler

import vrm_body # Registers the "digit" scheme
from paths import ASSETS

FOLDER = ASSETS / "python"
HOST = "room"
TYPES = {"room.html": b"text/html", "room.js": b"text/javascript", "worker.js": b"text/javascript", "pyodide.mjs": b"text/javascript", "pyodide.asm.mjs": b"text/javascript",
         "pyodide.asm.wasm": b"application/wasm", "python_stdlib.zip": b"application/zip", "pyodide-lock.json": b"application/json"}
RULES = b"default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; sandbox allow-scripts allow-same-origin"
SECONDS = 10 # A program that takes longer is ended
PATIENCE = 90 # Then the room itself is broken


def is_here():
    return all((FOLDER / name).is_file() for name in TYPES)


class _Files(QWebEngineUrlSchemeHandler):
    """Gives out the files in TYPES and nothing else."""
    def requestStarted(self, job):
        url = job.requestUrl()
        name = url.path().lstrip("/")
        if url.host() != HOST or name not in TYPES or job.requestMethod() != b"GET": return job.fail(QWebEngineUrlRequestJob.Error.RequestDenied)
        try: content = (FOLDER / name).read_bytes()
        except OSError: return job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
        buffer = QBuffer(job)
        buffer.setData(QByteArray(content))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.setAdditionalResponseHeaders({QByteArray(b"Content-Security-Policy"): [QByteArray(RULES)]})
        job.reply(TYPES[name], buffer)


class _Guard(QWebEngineUrlRequestInterceptor):
    """Refuses every address outside the room."""
    def interceptRequest(self, info):
        url = info.requestUrl()
        if url.scheme() != "digit" or url.host() != HOST: info.block(True)


class _Page(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, is_main): return url.toString() == f"digit://{HOST}/room.html"
    def createWindow(self, kind): return None
    def javaScriptConsoleMessage(self, *_): pass
    def javaScriptAlert(self, *_): pass
    def javaScriptConfirm(self, *_): return False
    def javaScriptPrompt(self, *_): return False, ""
    def chooseFiles(self, *_): return []


class Room(QObject):
    """Runs one program at a time. Lives in the window's thread; the page is only there while it is needed."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.page = self.profile = self.done = None
        self.code, self.since = "", 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.look)

    def run(self, code, done):
        """done gets {"kind", "out", "error"}. kind: "ok", "error", "typing" (it waits for input), "too long" or "no room"."""
        self.close()
        self.code, self.done, self.since = code, done, time.monotonic()
        if not is_here(): return QTimer.singleShot(0, lambda: self.finish({"kind": "no room", "out": "", "error": "Files are missing"}))
        self.profile = QWebEngineProfile(self) # Keeps nothing on disk
        self.files, self.guard = _Files(self.profile), _Guard(self.profile)
        self.profile.installUrlSchemeHandler(vrm_body.SCHEME, self.files)
        self.profile.setUrlRequestInterceptor(self.guard)
        self.profile.downloadRequested.connect(lambda download: download.cancel())
        self.page = _Page(self.profile, self)
        self.page.loadFinished.connect(self.begin)
        self.page.renderProcessTerminated.connect(lambda *_: self.finish({"kind": "error", "out": "", "error": "MemoryError: the program used too much"}))
        self.page.load(QUrl(f"digit://{HOST}/room.html"))
        self.timer.start(150)

    def begin(self, is_loaded):
        if not is_loaded: return self.finish({"kind": "no room", "out": "", "error": "The page didn't load"})
        self.page.runJavaScript(f"room.start({json.dumps(self.code)}, {SECONDS}); 0")

    def look(self):
        if time.monotonic() - self.since > PATIENCE: return self.finish({"kind": "no room", "out": "", "error": "No answer"})
        page = self.page
        def got(text):
            if text and page is self.page: self.finish(json.loads(text))
        page.runJavaScript("typeof room == 'object' ? room.take() : null", got)

    def finish(self, result):
        done, self.done = self.done, None
        self.close()
        if done: done(result)

    def close(self):
        self.timer.stop()
        page, profile, self.page, self.profile, self.done = self.page, self.profile, None, None, None
        if page:
            page.destroyed.connect(profile.deleteLater) # A page has to go before its profile
            page.deleteLater()
