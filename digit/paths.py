"""Where Digit's files are. See "Folders" in GEMINI.md.

The folder that Digit runs in is DATA, so a plain name such as "config.json" lands there.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = ROOT / "digit"
ASSETS = ROOT / "assets" # Pictures, and the web page that draws the 3D character
CHARACTERS = ROOT / "characters"
MODELS = ROOT / "models" # Voices, speech recognition and the chess brain
DATA = ROOT / "data" # Everything that belongs to the user: settings, chats, memory

# Until December 2026, Digit kept these in ROOT. Newer files were never there, so this list is complete.
OLD_DATA = ["config.json", "pet_state.json", "memory_db", "core_memory", "chess_core", "chess_game.json", "chess_games.pgn",
            "planner.json", "planner.json.broken", "tricks.json", "tricks.json.broken", "tidy_undo.json",
            "system_history.csv", "vision_cache.png"]


def gather():
    """Moves the user's files from ROOT into DATA, all of them or none. Raises OSError if one is in use."""
    for name in ("digit.lock", "digit.call", "digit.log"):
        (ROOT / name).unlink(missing_ok=True) # Windows refuses this while an older Digit is still running
    moved = []
    try:
        for name in OLD_DATA:
            if (ROOT / name).exists() and not (DATA / name).exists():
                (ROOT / name).rename(DATA / name)
                moved.append(name)
    except OSError:
        for name in moved: (DATA / name).rename(ROOT / name)
        raise
    if moved: print(f"Moved into {DATA}: {', '.join(moved)}")
