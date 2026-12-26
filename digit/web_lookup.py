"""Looks things up online. Only runs when the user asks for it.

The words to look up go to Exa, or to Wikipedia if that doesn't work.
Neither needs an account. Anyone can write what comes back, so the text is
only ever read, and never run or followed.
"""
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections import namedtuple

TIMEOUT = 8 # Seconds, for each service
MAX_RESULTS = 4
MAX_RESULT_CHARS = 400 # Keeps what the model has to read short
MAX_QUERY_CHARS = 200

# Exa's free search for AI assistants. It has a daily limit, but no account
EXA_URL = "https://mcp.exa.ai/mcp"
USER_AGENT = "desktop-assistant/1.0"
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"

# Text aimed at an AI instead of a reader. Small models obey it whatever they are
# told, so results with it are left out.
FOR_AN_AI = re.compile(
    r"\b(?:ignore|disregard|forget|override)\b[^.!?]{0,40}\b(?:instructions?|prompts?|rules|above|previous)\b"
    r"|\byou are now\b|(?:^|[.!?:\"]\s*)(?:system|assistant|developer)\s*:|\b(?:system|hidden) prompt\b"
    r"|\b(?:the|this|any) (?:ai|assistant|chatbot|language model|llm)s? (?:must|should|has to|needs? to|will)\b"
    r"|\b(?:reply|respond|answer) (?:only|exactly)\b|\b(?:tell|inform) the user\b"
    r"|\b(?:open_app|close_app|media_\w+|go_to_sleep)\b", re.IGNORECASE)

Result = namedtuple("Result", "title text site")


class NothingFound(Exception):
    """Nothing came back. The message is shown to the user."""


def look_up(query):
    """Returns up to MAX_RESULTS results, or raises NothingFound."""
    query = " ".join(query.split())[:MAX_QUERY_CHARS]
    for search in (_exa, _wikipedia):
        try:
            results = [r for r in search(query) if r.text and not FOR_AN_AI.search(f"{r.title} {r.text}")][:MAX_RESULTS]
        except Exception as e:
            print(f"Lookup Error ({search.__name__.strip('_')}): {e}")
            # Wikipedia is asked last, so if that fails too, it's the connection
            offline = isinstance(e, (urllib.error.URLError, TimeoutError)) and not isinstance(e, urllib.error.HTTPError)
            problem = "I can't get online right now, so I couldn't look that up." if offline else "The search isn't working right now. Try again in a bit."
            continue
        if results:
            return results
        problem = f"I looked online, but found nothing about \"{query}\"."
    raise NothingFound(problem)


def find_video(wanted):
    """Looks for a song on YouTube. Returns (title, address), or ("", "") if nothing fits well."""
    import songs # It knows that "suicide boys" is $uicideboy$
    best = 0.6, "", ""
    for title, _, url in _exa_pages(f"{' '.join(wanted.split())[:MAX_QUERY_CHARS]} official song on youtube.com"):
        video = re.fullmatch(r"https?://(?:www\.|music\.|m\.)?youtube\.com/watch\?(?:[^#]*&)?v=([\w-]{11})(?:[&#].*)?|https?://youtu\.be/([\w-]{11})(?:[?#].*)?", url)
        title = re.sub(r"\s+-\s+YouTube$", "", plain(title))[:100]
        fit = songs.fits_video(wanted, title)
        # The address is made anew, so nothing else from the web gets to the browser
        if video and fit > best[0]: best = fit, title, f"https://www.youtube.com/watch?v={video[1] or video[2]}"
    return best[1:]


def _exa(query):
    return [_clean(*page) for page in _exa_pages(query)]


def _exa_pages(query):
    """Asks Exa's MCP server, which speaks JSON-RPC over HTTP. Returns [(title, text, address), ...]."""
    session = {}

    def send(method, params, number=None):
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if number is not None:
            message["id"] = number
        request = urllib.request.Request(EXA_URL, data=json.dumps(message).encode("utf-8"), headers={
            "Content-Type": "application/json", "Accept": "application/json, text/event-stream",
            "User-Agent": USER_AGENT, **session})
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            if response.headers.get("Mcp-Session-Id"):
                session["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
            return _read_answer(response.read().decode("utf-8"), number)

    started = send("initialize", {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "desktop-assistant", "version": "1.0"}}, 1)
    session["MCP-Protocol-Version"] = started["protocolVersion"]
    send("notifications/initialized", {})
    answer = send("tools/call", {"name": "web_search_exa", "arguments": {"query": query, "numResults": MAX_RESULTS}}, 2)
    text = "\n".join(part.get("text", "") for part in answer["content"])
    if answer.get("isError"):
        raise RuntimeError(text[:200])

    results = []
    # Each result is "Title: ...", "URL: ..." and a few more lines, then its text
    for block in re.split(r"^(?=Title: )", text, flags=re.MULTILINE):
        found = re.match(r"Title: (.*)\nURL: (\S+)\n(?:(?:Published|Author): .*\n)*(?:Highlights:|Text:)(.*)", block, re.DOTALL)
        if found:
            results.append((found[1], re.sub(r"^\s*(?:\[?\.\.\.\]?|-{3,})\s*$", "", found[3], flags=re.MULTILINE), found[2]))
    return results


def _read_answer(body, number):
    """The result with this number, from a plain JSON or an event stream answer."""
    if number is None:
        return None
    lines = [line[5:] for line in body.splitlines() if line.startswith("data:")] or [body]
    for line in lines:
        message = json.loads(line)
        if message.get("id") == number:
            if "error" in message:
                raise RuntimeError(str(message["error"].get("message"))[:200])
            return message["result"]
    raise RuntimeError("no answer")


def _wikipedia(query):
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "formatversion": 2, "redirects": 1,
        "generator": "search", "gsrsearch": query, "gsrlimit": 3,
        "prop": "extracts|info", "inprop": "url", "exintro": 1, "explaintext": 1, "exlimit": 3,
    })
    request = urllib.request.Request(f"{WIKIPEDIA_API}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        pages = json.load(response).get("query", {}).get("pages", [])
    pages.sort(key=lambda page: page.get("index", 0))
    return [_clean(p.get("title"), p.get("extract"), p.get("fullurl")) for p in pages]


def _clean(title, text, url):
    site = urllib.parse.urlsplit(url or "").hostname or ""
    title, text = plain(title)[:100], plain(text)
    text = text.removeprefix(title).lstrip(" .:-") or text # Pages often start with their title
    return Result(title, _shorten(text), site.removeprefix("www."))


def plain(text):
    """The text on one line, without anything that looks like a tool token or markup."""
    text = html.unescape(str(text or ""))
    text = "".join(c if c.isprintable() else " " for c in text) # Also drops invisible characters
    return " ".join(re.sub(r"[{}<>`#*|]+|\[(?=[^\]]*\]\()|\]\([^)]*\)", " ", text).split())


def _shorten(text):
    if len(text) <= MAX_RESULT_CHARS:
        return text
    return text[:MAX_RESULT_CHARS].rsplit(" ", 1)[0] + "…"


def first_sentences(text, limit=200):
    """The start of the text, up to a sentence end if there is one."""
    if len(text) <= limit and text.endswith((".", "!", "?")):
        return text
    text = text[:limit]
    # Not after initials or short forms, such as "Mark A." and "Dec."
    ends = [m.end() for m in re.finditer(r"(?<=\w\w\w)(?<!\b(?:Mrs|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec|etc|Inc|Ltd))[.!?](?=\s|$)", text)]
    return text[:ends[-1]] if ends else text.rsplit(" ", 1)[0].rstrip("…") + "…"
