"""Digit's optional online brain: Google Gemini, for questions that are too hard for the local model.

It is off until the user turns it on, and only runs when their own words ask for it
("ask online: ..."). Then this one question goes to Google, with a fixed instruction and
Digit's name. The chat, memories, the user's name, files and pictures never do. Nothing else
in Digit may call ask(): everything else uses startup.chat(), which stays on this computer.
"""
import ctypes
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta/interactions"
KEY_PAGE = "https://aistudio.google.com/apikey"
# The best one that is free, then one with more free questions a day
MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite")
TIMEOUT = 40 # Seconds, for each model
MAX_QUESTION_CHARS = 2000
LONGEST_ANSWER = 1200 # Characters. It is also read aloud
KEY_NAME = "Digit online brain" # In the Windows Credential Manager

INSTRUCTIONS = """You are {name}, a small, playful and slightly cheeky robot who lives on the user's desktop.
Answer the question correctly and clearly, in at most four short sentences. Your answer is read aloud: use plain words, no lists, no markdown, no emoji and no links.
If you don't know something with exactly the name in the question, first say that you don't know it by that name. Then you may name the closest thing you do know, and ask if that was meant. Never answer about something else as if it was what they asked for.
If you aren't sure, or the answer may have changed recently, say only that you aren't sure. Don't explain what you can or can't look up, and don't talk about your memory or training. You can't do anything on the computer, so never offer to."""


# Google's free key can't search the web, but web_lookup.py can
UNSURE = re.compile(r"\b(?:I(?:'m| am) not (?:\w+ )?(?:sure|certain|familiar|aware)|I (?:don't|do not) (?:\w+ )?(?:know|recognize)|I(?:'ve| have) never heard|I haven't heard|did you mean)\b", re.IGNORECASE)

class OnlineError(Exception):
    """The message is shown to the user."""


# --- What asks for it ---------------------------------------------------------

BRAIN = r"(?:(?:your|the) (?:online|big|other) brain|online|gemini|the internet brain)"
POLITE = r"(?:(?:please|now|then|ok|okay|so|and|just|(?:can|could|would|will) you)[\s,]+)*"
ASK_ABOUT_THAT = re.compile(rf"{POLITE}ask {BRAIN}(?: (?:about )?(?:that|this|it))?|{POLITE}ask (?:that|this|it) {BRAIN}|{POLITE}ask {BRAIN} instead", re.IGNORECASE)
ASK = re.compile(rf"{POLITE}ask {BRAIN}(?:\s*[:,-]\s*|\s+)(?:about\s+|to\s+)?(.+)", re.IGNORECASE | re.DOTALL)


def find_question(text, pet_name, chat_history=()):
    """What to ask online if the user's words ask for that, or None. Empty if it isn't clear what.

    "Ask online" alone is about what the user said before, unless that must stay on this computer."""
    text = text.strip().replace("’", "'")
    text = re.sub(rf"^(?:(?:hey|hi|ok|okay)[\s,]+)?{re.escape(pet_name)}\b[\s,]*", "", text, flags=re.IGNORECASE)
    if ASK_ABOUT_THAT.fullmatch(re.sub(r"(?:[\s,]*please)?[\s.!?]*$", "", text, flags=re.IGNORECASE)):
        before = next((m for m in reversed(chat_history) if m["role"] == "user"), None)
        return before["content"].strip()[:MAX_QUESTION_CHARS] if before and not before.get("local") else ""
    asked = ASK.fullmatch(text)
    return asked[1].strip()[:MAX_QUESTION_CHARS] if asked else None


# --- The key ------------------------------------------------------------------
# Windows keeps it, encrypted for this user. It is never in config.json, so it can't be shared with Digit's files.

class _Credential(ctypes.Structure):
    _fields_ = [("Flags", ctypes.c_uint32), ("Type", ctypes.c_uint32), ("TargetName", ctypes.c_wchar_p), ("Comment", ctypes.c_wchar_p),
                ("LastWritten", ctypes.c_uint32 * 2), ("BlobSize", ctypes.c_uint32), ("Blob", ctypes.c_void_p), ("Persist", ctypes.c_uint32),
                ("AttributeCount", ctypes.c_uint32), ("Attributes", ctypes.c_void_p), ("TargetAlias", ctypes.c_wchar_p), ("UserName", ctypes.c_wchar_p)]


GENERIC, THIS_COMPUTER = 1, 2


def _vault():
    vault = ctypes.WinDLL("advapi32", use_last_error=True)
    vault.CredReadW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.POINTER(ctypes.POINTER(_Credential))]
    vault.CredWriteW.argtypes = [ctypes.POINTER(_Credential), ctypes.c_uint32]
    vault.CredDeleteW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32]
    vault.CredFree.argtypes = [ctypes.c_void_p]
    vault.CredFree.restype = None
    return vault


def read_key():
    """The saved key, or "". Outside Windows, it is only read from GEMINI_API_KEY."""
    if sys.platform != "win32":
        return os.environ.get("GEMINI_API_KEY", "")
    vault, found = _vault(), ctypes.POINTER(_Credential)()
    if not vault.CredReadW(KEY_NAME, GENERIC, 0, ctypes.byref(found)):
        return ""
    try:
        return ctypes.string_at(found.contents.Blob, found.contents.BlobSize).decode("utf-16-le")
    finally:
        vault.CredFree(found)


def save_key(key):
    """Raises OSError if it doesn't work."""
    if sys.platform != "win32":
        raise OSError("Set GEMINI_API_KEY instead.")
    data = key.encode("utf-16-le")
    blob = ctypes.create_string_buffer(data, len(data))
    credential = _Credential(Type=GENERIC, TargetName=KEY_NAME, BlobSize=len(data), Blob=ctypes.cast(blob, ctypes.c_void_p),
                             Persist=THIS_COMPUTER, UserName="Digit")
    if not _vault().CredWriteW(ctypes.byref(credential), 0):
        raise ctypes.WinError(ctypes.get_last_error())


def delete_key():
    if sys.platform == "win32":
        _vault().CredDeleteW(KEY_NAME, GENERIC, 0) # Fails if there is none, which is fine


# --- Asking -------------------------------------------------------------------

def ask(question, pet_name="Digit", key=None):
    """Sends this question to Google and returns the answer. Raises OnlineError."""
    key = key or read_key()
    if not key:
        raise OnlineError("My online brain has no key yet. You can add one in Settings, under Online.")
    problem = None
    for model in MODELS:
        body = {"model": model, "input": question[:MAX_QUESTION_CHARS], "system_instruction": INSTRUCTIONS.format(name=pet_name),
                "generation_config": {"thinking_level": "low", "max_output_tokens": 3000}, # Thinking counts too
                "store": False} # Google shouldn't keep it as a conversation
        request = urllib.request.Request(API, data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                text = _read(json.loads(response.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            details = e.read().decode("utf-8", "replace")
            print(f"Online Brain Error ({model}): {e.code} {details[:300]}")
            if e.code in (401, 403) or "api key" in details.lower() or "API_KEY" in details:
                raise OnlineError("Google didn't accept my key. Please check it in Settings, under Online.") from None
            problem = ("I've used up my free online questions for now. Try again later, or tomorrow." if e.code == 429
                       else "My online brain isn't answering right now. Try again in a bit.")
            continue # The other model may still work
        except (OSError, ValueError) as e: # No connection, a timeout or a broken answer
            print(f"Online Brain Error ({model}): {e}")
            raise OnlineError("I can't reach my online brain right now.") from None
        if text:
            return text
        problem = "My online brain didn't have an answer to that."
    raise OnlineError(problem)


def _read(answer):
    """The text of the model's last step."""
    for step in reversed(answer.get("steps") or []):
        if step.get("type") == "model_output":
            return "".join(part.get("text", "") for part in step.get("content") or [] if part.get("type", "text") == "text").strip()
    return ""


def clean(text):
    """The answer as plain text, without markdown, links or anything that looks like one of Digit's tools."""
    text = re.sub(r"\{\{.*?(?:\}\}|$)", "", text, flags=re.DOTALL)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\(?\bhttps?://\S+", "", text)
    text = re.sub(r"^\s*(?:#+|[-*•])\s+", "", text, flags=re.MULTILINE)
    text = " ".join(re.sub(r"\*+|`+|[{}]", "", text).split())
    if len(text) > LONGEST_ANSWER:
        text = text[:LONGEST_ANSWER]
        text = text[:max(text.rfind(end) for end in ".!?") + 1] or text
    return text
