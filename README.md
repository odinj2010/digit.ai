# Digit
> *A little robot with a mind of its own, living on your desktop*

Digit walks along your taskbar, flies between your screens, talks with you and remembers what you like. It can look at your screen, open your apps, keep your to-do list, play chess, and get bored. Its brain is an AI model that runs on your own computer.

![Digit in seven poses: waving, with its blade, flying and stepping through a portal](docs/pictures/poses.jpg)

*Born on Christmas Day 2026.*

## Highlights

*   **A real companion:** it has moods, gets tired, and decides for itself where to go and what to do.
*   **It learns:** it remembers what you tell it, and you can see, correct and delete everything it knows.
*   **It talks and listens:** type, or say "Hey Digit" (off until you turn it on).
*   **It helps:** apps, music, reminders, a focus timer, tidying folders, copied text, books and documents.
*   **It plays:** chess, hide-and-seek, riddles, and Desktop Quest, which turns your desktop into a role-playing game. You can even [write your own campaigns](campaigns/README.md).
*   **It has a life:** a lair to decorate, a plant to keep alive, and now and then a battle with cartoon viruses.
*   **It's yours:** change its colors and number, swap its body for a tank, or use your own `.vrm` character.

**[See everything Digit can do](docs/features.md)**

| Digit's lair | Desktop Quest |
| --- | --- |
| ![Digit in its lair, with a desk, a shelf and its charging dock](docs/pictures/lair.jpg) | ![The desktop as a landscape, with icons as houses](docs/pictures/desktop-quest.jpg) |

## Installation

### Windows

If the [Releases page](https://github.com/NfgOdin/digit.ai/releases) has a `Digit-Setup.exe`, download and run it. It brings its own Python, voice and speech recognition, so there is nothing else to set up, and it doesn't need an administrator. On its first start, Digit offers to download its AI model (1.6 GB, or a simpler one of 1.9 GB if the computer has no graphics chip with about 3 GB of its own memory) and [Ollama](https://ollama.com/) (about 2.1 GB), if you don't have it or yours is too old. You need a 64-bit Windows 10 or 11 and about 8 GB of free space.

*   Windows may say that it doesn't know the program, because the installer isn't signed. Click **More info**, then **Run anyway**, if you got the file from someone you trust.
*   Say "check for updates" and Digit gets its newest version from this page, after a yes. It keeps its memories and settings. Running a newer `Digit-Setup.exe` does the same.
*   To remove Digit, use **Settings > Apps** in Windows. It asks whether to delete its memories too. Ollama and its models stay, and have their own entry there.

### Linux, or from the source code

Follow [the steps for running Digit from its source code](docs/install-from-source.md). On Linux, some features are missing, such as playing with your icons.

## First things to say

*   "Hi, my name is ..."
*   "What can you do?"
*   "Tell me a joke", "strike a pose" or "suit up"
*   "Open your lair"
*   "Let's play chess" or "turn my desktop into an RPG"
*   "Change into the tank"

### Controls
*   **Left Click + Drag:** Move Digit around.
*   **Drop a `.vrm` file on Digit:** Change into that character.
*   **Right Click:** Open Menu (Listen, Settings, Close).
*   **Ctrl + Shift + L:** Quick Listen. Turn it on first in **Settings > Audio > Microphone Mode > Hotkey**.
*   **Click:** Wake up / Open Chat.

Everything can be adjusted: see [settings and characters](docs/settings-and-characters.md).

## Privacy

*   Digit thinks, listens and speaks on your computer. Its memories, chats and settings stay in its `data` folder there.
*   It goes online only for things you ask for or turn on, such as looking something up, the weather or updates. Its first start also downloads some parts that it needs.
*   Asking a smarter AI online (Google Gemini) is off until you add your own key, and sends only that one question.
*   It moves files, shuts down the computer and the like only after telling you what it will do and hearing your yes.

## For developers

The code is in `digit`, the characters are in `characters`, and what you download is in `models`. [GEMINI.md](GEMINI.md) explains how everything works inside. Found a problem? [Open an issue](https://github.com/NfgOdin/digit.ai/issues).

## License and credits

*   **Digit's code** is under the [MIT license](LICENSE).
*   **Desktop Quest:** This work includes material from the System Reference Document 5.2.1 (“SRD 5.2.1”) by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode. The material was shortened, reworded and fitted to this game.
*   **Digit's robot characters** (`characters/digit` and `characters/tank`) may be used and shared as part of Digit, but not in other projects. See [the license](characters/digit/LICENSE.txt).
*   **Work by others**, such as Piper, Whisper, Maia-3, PyQt6, Pyodide and three.js, has its own licenses: see [installer/THIRD-PARTY.txt](installer/THIRD-PARTY.txt), [assets/web/LICENSES.txt](assets/web/LICENSES.txt) and [assets/python/LICENSE.txt](assets/python/LICENSE.txt). PyQt6 and the chess package are under the GPL v3, and the Maia-3 chess brain is under the AGPL v3. That matters if you share Digit packed together with them.
*   **Movie moments** are a fan's nod to famous films. Digit has no connection to their makers.

---
*Powered by PyQt6, Ollama, and Coffee.*
