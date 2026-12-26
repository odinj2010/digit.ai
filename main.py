"""Starts Digit. Its code is in the digit folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "digit"))

if __name__ == "__main__":
    import startup
    startup.prepare() # Before the slow imports, so starting Digit twice or a missing package shows right away
    import main # digit/main.py, because that folder comes first
    main.run()
