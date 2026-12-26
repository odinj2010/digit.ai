"""Turns speech into text on this computer, with Whisper. No audio leaves it.

The model is loaded while Digit is listening, and dropped again when it hasn't
been needed for a while, because it takes about 300 MB of memory.
"""
import threading

import numpy as np

import paths

MODEL_FOLDER = paths.MODELS / "speech"
MODEL_FILES = ("model.bin", "config.json", "tokenizer.json", "vocabulary.txt")
SAMPLE_RATE = 16000 # What Whisper expects
KEEP_LOADED = 300   # Seconds

_lock = threading.Lock() # Held while the model loads or works
_model = None
_unload_timer = None


class HearingError(Exception):
    """Has a message for the user."""


def check():
    """Raises HearingError if Digit can't understand speech on this computer."""
    if not all((MODEL_FOLDER / name).is_file() for name in MODEL_FILES):
        raise HearingError("I can't understand speech yet, because my speech model is missing. "
                           "The README explains how to download it.")


def warm_up():
    """Loads the model in the background, so it is ready when the user stops talking."""
    def load():
        try:
            with _lock:
                _load()
                _unload_later()
        except Exception as e:
            print(f"Speech Model Error: {e}") # transcribe() tries again, and tells the user
    threading.Thread(target=load, daemon=True).start()


def transcribe(audio):
    """Returns the words in a recording (speech_recognition.AudioData), or "" if nobody spoke."""
    sound = audio.get_raw_data(convert_rate=SAMPLE_RATE, convert_width=2)
    samples = np.frombuffer(sound, np.int16).astype(np.float32) / 32768
    with _lock:
        _load()
        try:
            # The voice filter skips noise, in which Whisper would hear words that nobody said
            parts, _ = _model.transcribe(samples, language="en", beam_size=1, vad_filter=True,
                                         without_timestamps=True, condition_on_previous_text=False)
            return " ".join(part.text.strip() for part in parts).strip()
        finally:
            _unload_later()


def _load():
    global _model
    if _model is not None:
        return
    check()
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise HearingError("I can't understand speech yet, because a package is missing. "
                           "Run: pip install -r requirements.txt") from e
    # On the processor, because the graphics memory is for the chat model
    _model = WhisperModel(str(MODEL_FOLDER), device="cpu", compute_type="int8", local_files_only=True)


def _unload_later():
    global _unload_timer
    if _unload_timer:
        _unload_timer.cancel()
    _unload_timer = threading.Timer(KEEP_LOADED, _unload)
    _unload_timer.daemon = True
    _unload_timer.start()


def _unload():
    global _model
    with _lock:
        if threading.current_thread() is _unload_timer: # Not needed again in the meantime
            _model = None
