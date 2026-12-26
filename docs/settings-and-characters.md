# Settings and characters

[Back to the front page](../README.md)

## Settings

Right-click Digit and select **Settings** to:
*   Choose Digit's **Look**: a character, its size, its colors and number, or the classic sprites. In the chat, "make your eyes green", "wear the stealth colors" and "change your number to 42" work too.
*   Choose Digit's **Voice**, and how high and how much like a robot it sounds. Set the volume of the voice and the **Sound Effects**, or mute both.
*   Turn on the **Wake Word**, and choose what it is. While it waits, the microphone is on, so Windows shows its microphone sign. That can keep the computer from going to sleep, so Digit switches the microphone off when nobody has used the computer for 30 minutes (10 on battery) and nothing is playing. A Bluetooth headset may sound worse while its microphone is on.
*   Enable **Open Mic** (Hands-free mode).
*   Enable **Continuous Conversation**.
*   Edit **Trusted Apps** (Map voice commands to system programs). Digit only opens and closes apps on this list. It starts with common apps for your system, and "browser" is the one that Windows opens links in; to add one, enter its command or the full path to its program, such as `C:\Program Files\VideoLAN\VLC\vlc.exe`.
*   Enable **System Logging** (CSV).
*   On Windows, have Digit **start with Windows** or put a **shortcut on the desktop**.
*   Adjust **Idle Timeout** (Auto-sleep).

## Your own character

Digit can wear any VRM character, such as one made in [VRoid Studio](https://vroid.com/en/studio). Check that the character's license allows your use.

*   **Quick:** choose it in **Settings > Look**, or drop the file on Digit.
*   **In the list:** put the file in the `characters` folder, and it shows up in **Settings > Look**.
*   **Its own effects:** an `effects.json` next to the character can give it boot jets (`jets`), a burn mark where it lands (`scorch`), flames that spread over the taskbar when it flies low (`blast`), portals at the screen edges and for teleporting (`portal`), hovering (`hover`), a scanning beam (`scan`), lights that go out in its sleep (`power`), moments from robot movies (`movies`), moves it can do by itself (`moves`), and dances (`dance`, with the number of beats in each animation and how wild it is from 0 to 1). Copy the one in `characters/digit` to start from. A character without the file has no effects.
*   **Its own movements:** put the character in a folder of its own with an `animations` folder next to it. Digit uses `idle`, `walk`, `wave`, `talk`, `think`, `sleep`, `held`, `balance` (when the taskbar moves), `fall`, `land`, `hover`, `scan`, `sit`, `powerdown` and `powerup`, each ending in `.vrma`. It also plays `dance`, `nod`, `shrug` and `cheer` when a reply has an action such as `*dances*`, and `type` while you type. Without that folder, the character uses the shared movements in `characters/animations`.
*   **Digit's bodies:** Digit comes with two, the original one and the Tank, which rolls on treads. Choose one in **Settings > Look**, or say "change into the tank". Memory, voice, colors and number stay the same.
*   **Another body for Digit:** with `body` in its `effects.json`, a character is Digit itself in another shell, with the same memory, colors and voice. "Bodies" in [GEMINI.md](../GEMINI.md) explains it.
*   **Its own sounds:** `.wav` files in a `sounds` folder next to the character, named like the ones in `characters/digit/sounds`. A character without the folder makes no sounds.

A 3D character needs about 400 MB of memory. If your computer is short on memory, pick **Classic sprites** in **Settings > Look**. Digit also uses them when a character can't load.
