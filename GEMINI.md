# How Digit works

A technical overview of Digit as the code stands today. For installation, see [README.md](README.md) and [docs/install-from-source.md](docs/install-from-source.md).

## Folders

| Folder | What is in it |
| --- | --- |
| `main.py` | Only starts Digit. Shortcuts and "start with Windows" point to it, so it stays there, and so does `digit.ico` |
| `digit/` | All the code |
| `assets/` | `sprites/`, `web/` (the page that draws the 3D character) and `web-src/` (the source of its `viewer.js`) |
| `campaigns/` | Desktop Quest: an example campaign, and the guide for making one. Users' own are in `data/campaigns` |
| `characters/` | 3D characters (`.vrm`) and their movements (`.vrma`). Users add their own here |
| `models/` | Downloaded: `voice/`, `speech/`, `wake/` and `chess/`. On GitHub each holds only a readme that says what goes in |
| `data/` | Everything that belongs to the user. Digit runs in this folder, so a plain name such as `"config.json"` lands here. On GitHub it holds only a readme |
| `installer/` | Builds `Digit-Setup.exe` |
| `tools/` | Scripts for developers, such as the ones that redraw the sprites |

- **Finding files:** use `paths.py` (`paths.ASSETS`, `paths.MODELS` and so on) for anything that comes with Digit, and a plain name for anything Digit writes.
- **Keep it clean:** no test scripts, test results, updates (`.zip`, `.tgz`), old versions or backups in this folder. A test that has to run on the user's computer goes in the system's temporary folder, or is removed right after the test.
- **GitHub:** `.gitignore` keeps `data/`, the downloaded models and `Digit-Setup.exe` out, apart from the readmes. Never add them by force.
- **`data/` is the user's.** Never delete, replace or copy it for a test. Tests use a made-up folder of their own.
- **From older versions:** `paths.gather()` moves the user's files from the main folder into `data/` at the start, all of them or none.

## The pieces

All of these are in `digit/`.

| File | What it does |
| --- | --- |
| `paths.py` | Where everything is |
| `main.py` | The app: Digit's window, chat bubble, settings, voice, vision, tools and the consciousness loop |
| `startup.py` | Starts Digit once and without a console, starts Ollama, and makes the desktop shortcut |
| `mind.py` | What Digit feels like doing by itself |
| `front.py` | Keeps the menu, Settings, the chat and other windows of the user in front of Digit and its effects. New effect windows are click-through or set `is_part_of_digit` |
| `portal.py` | Portals at the screen edges where Digit goes out and comes in |
| `throwing.py` | Digit's flight after the user throws it with the mouse |
| `twin.py` | Digit's other half while it goes out of one side and in on the other |
| `screens.py` | How the screens are arranged, and the way between them |
| `colors.py` | The colors and the chest number that the user picks: Settings > Look, words such as "make your eyes green", and what they mean for the effects |
| `vrm_body.py` | Digit as a 3D character: a transparent web page inside the window |
| `bodies.py` | Digit's bodies: which there are, what they take from each other, and how the user asks for one |
| `scorch.py` | The burn mark where a character with boot jets lands or hovers for long |
| `blast.py` | Glow, flames and sparks on the taskbar when boot jets come near it |
| `graphics_chip.py` | Picks the weaker graphics chip for drawing, on Windows computers with two |
| `app_control.py` | Opens and closes the programs in Trusted Apps, on Windows and Linux |
| `updates.py`, `version.py` | Finds and installs new versions of Digit; the version number |
| `pc_tasks.py` | Everyday computer tasks in the chat: understands them, asks for a yes, tells what happened |
| `computer.py` | Does them, with fixed calls to Windows: recycle bin, volume, brightness, drives, lock, sleep, shut down, screenshot, folders and settings pages |
| `commands.py` | Recognizes plain commands such as "open calculator" without the model |
| `playground.py` | Digit writes small Python programs, tries them, repairs them and saves what works |
| `code_room.py` | The sealed room in which those programs run |
| `tricks.py` | Tricks the user teaches: understanding, saving and doing them |
| `tricks_settings.py` | Settings > Tricks |
| `assistant.py` | Digit as an assistant: connects the next four files to the chat, the menu and Settings > Assistant |
| `planner.py` | The to-do list, reminders and timers, and times in words such as "tomorrow at 5" |
| `clip_help.py` | Explains, shortens, fixes or translates text that the user copied |
| `rundown.py` | The rundown of the day, and the weather |
| `focus.py` | The focus buddy: sits still, keeps the time, celebrates |
| `tidy.py` | Sorts the loose files in a folder by type, after a yes, and undoes it |
| `banter.py` | Ready-made jokes, and comebacks for when Digit is teased |
| `curiosity.py` | Digit's interests, the questions it asks, and its opinions |
| `mimic.py` | Copies the mouse with Digit's body, repeats the user's words, and picks up their phrases |
| `movies.py` | The robot's moments from famous films: when they happen, their lines, the beeps and the burning tracks |
| `plant.py` | Digit and its plant: when it cares for it, the trips to its room, how the user helps, and what the user can say about it |
| `plant_life.py` | The plant itself, and how Digit learns to take care of it. No Qt, so it can be tested alone |
| `lamp.py` | The lamp in Digit's chest, for its plant and for dungeons |
| `games.py` | The games in the chat, and what starts them |
| `hide_and_seek.py` | Hide-and-seek on the real screens |
| `chess_match.py` | A chess game: turns, moves in words, what Digit says and where it stands |
| `chess_board.py` | The chess board window |
| `chess_brains.py` | What chooses Digit's chess moves, and the difficulty levels |
| `chess_core.py` | Digit's own chess brain, which learns by playing itself |
| `chess_training.py` | Runs that practice while nobody uses the computer, and draws its progress |
| `quest.py` | Desktop Quest, the role-playing game on the desktop: starting, saving, and what Digit does and says in it |
| `quest_rules.py` | Its rules: stats, classes, skills, combos, dice, monsters, fights, dungeons, the realm and the save. No Qt, so it can be tested alone |
| `quest_land.py` | Its landscape (lakes, mountains, forests, roads), the looks of dungeons, and how far lights reach. Only rules, no Qt |
| `quest_srd.py` | What it took from the free SRD 5.2.1: people, spells, monsters, items and conditions, only as data, with the credit that has to stay |
| `quest_board.py`, `quest_art.py`, `quest_beasts.py` | Its window and its pictures. The monsters of `quest_srd.py` are in `quest_beasts.py` |
| `quest_scenery.py` | The painted map, the insides of dungeons and the darkness |
| `quest_desktop.py` | What it reads from the desktop: icons, and the names in a folder |
| `quest_story.py` | All texts that tell its story, and nothing else |
| `quest_tale.py` | How the story goes: which scene comes when, what a choice does, and where the arrow points. Only rules, no Qt |
| `quest_chapter.py` | The rest of chapter 1: three dungeons with a choice each, the village, the last room and the endings. Only rules, no Qt |
| `quest_gear.py` | The bag and the six slots of each hero: who can wear what, and what it changes. Only rules, no Qt |
| `quest_bag.py` | The window of the bag, and the pictures of all items |
| `quest_campaign.py` | Reads and checks campaigns that users wrote as text files. `python -B digit/quest_campaign.py <folder>` lists what is wrong in one |
| `quest_teller.py` | Runs such a campaign: scenes, conditions, places, dungeons, shops and endings. Only rules, no Qt |
| `quest_shelf.py` | The page where the user picks a campaign or starts their own |
| `core.py` | Core 01, Digit's own brain: what it learned, and the small network that learns what the user enjoys |
| `core_review.py` | Goes over the chats while Digit sleeps, and keeps what matters |
| `core_chat.py` | "What do you know about me", "forget that", corrections and reactions |
| `core_settings.py` | Settings > Core 01 |
| `diary.py` | Digit's diary: what the two really did, "show me your day", and bringing it up in replies |
| `reading.py` | Reads what the user gives Digit, and answers questions about it. Connects the next three files to the chat |
| `library.py` | What Digit has read, kept as short passages, and finding the one that fits a question |
| `documents.py` | Gets the text out of a `.txt`, `.md`, `.html`, `.pdf`, `.docx` or `.epub`, as a program of its own |
| `book.py` | The book in Digit's hands |
| `hearing.py` | Turns speech into text on this computer |
| `wake.py` | Waits for the wake word |
| `voice.py` | The voices Digit can have, and what makes them sound like a robot |
| `sounds.py` | Plays the noises of the character: jets, portals, blade, cannon and so on |
| `web_lookup.py` | Looks things up with Exa or Wikipedia, only when the user asks |
| `online_brain.py`, `online_settings.py` | The optional online brain (Google Gemini) and its tab in Settings, off by default |
| `photo.py` | Photo mode: poses, pictures, clips and the camera flash |
| `printscreen.py` | Lets Digit pose before a Print Screen screenshot is taken |
| `weapons.py` | The blade and the cannon in the robot's arms, and the shots, sparks and confetti on the screen |
| `mischief.py` | What Digit does to the desktop: borrows icons, builds with them, writes on the wallpaper |
| `lair.py` | Digit's own room: what is in it, opening it, walking into it, decorating, what the user says about it, and Settings > Lair |
| `lair_room.py` | The size of that room, where things fit, its window, and its place in the order of the windows |
| `battle.py` | The rare battle against bugs and viruses from bad portals: when, the script and the levels |
| `creatures.py` | Who comes out of the bad portals, the bosses, and how they look |
| `desktop_icons.py` | Finds the desktop icons, what they look like and the wallpaper behind them, without touching any |
| `dancing.py` | When and how Digit dances to music |
| `music_sense.py` | Listens to what the computer plays, on Windows, and only for the beat |
| `beat.py` | Finds the beat in sound |
| `typing_sense.py` | Notices that the user types, without receiving any key, and waits for Ctrl+Shift+L |
| `typing_reactions.py` | What Digit does while the user types |
| `taskbar.py` | Finds how much of each screen the Windows taskbar covers |
| `persona.py` | The instructions and settings for the chat model, and reads its answers |
| `honesty.py` | Takes out what the model only claims to do, such as "Opening YouTube now!" |
| `lore.py` | What Digit knows about itself: body, gear, brain and habits |
| `emotions.py` | Finds the emotion in a reply, and the words to say out loud |
| `memory.py` | Long-term memory, stored with ChromaDB. Its text model is loaded once and leaves memory after 5 minutes without use; Chroma itself would load it for every message |
| `system_stats.py` | CPU, RAM, GPU, network, temperature and battery readings, plus the optional CSV log |

Main classes in `main.py`:

- **`DesktopPet`**: Digit's window. It owns the config, mood, timers and everything below.
- **`ChatBubble`**: the chat popup. It keeps recent messages, starts replies and handles the tools in them.
- **`AIBrain`**: background thread that asks the chat model for a reply.
- **`LookupBrain`**: background thread that looks something up online and has the chat model answer from the results.
- **`VisionBrain`**: background thread that takes a screenshot and asks the vision model about it.
- **`AudioListener`**: background thread that records speech and turns it into text.
- **`SettingsDialog`**: the settings window.

The slow work runs in `QThread`s, which send results back to the window with Qt signals so Digit keeps moving.

Keep these rules, or features break each other:

- **Start every `QThread` with `start_thread()`.** Qt closes the whole app when a thread that still runs is replaced, for example by a second question.
- **Nothing slow in the window's own thread.** That includes web requests, `nvidia-smi` and files on a slow disk. Digit and its chat freeze meanwhile. Give every request a time limit.
- **Errors don't close Digit.** `startup._log_error()` writes them down, the same one at most once a minute, and Digit goes on.
- **A walk ends with `forget_way()`.** Digit counts as busy while `walk_goal` is set. `give_up_if_stuck()` is only the safety net.
- **Show the chat with `show_chat()`,** which puts it beside Digit, also on another screen.
- **Save with `save_json()`,** so a crash can't leave half a file. The mood is saved every 5 minutes and when Windows shuts down.
- **Menus and dialogs** need `deleteLater()` after `exec()`, or each one stays in memory.

## Starting

The `main.py` in the main folder calls `startup.prepare()` before the slow imports, then `run()` in `digit/main.py`, which calls `startup.finish()` once Digit is on the screen.

- **One at a time:** Digit holds a system lock on `data/digit.lock`, which ends with the process, even after a crash. A second Digit creates `digit.call` and waits. The first one deletes that file, waves and opens its chat, and the second one ends. If the first was just closing, the second one takes over.
- **No console:** the shortcut runs `pythonw.exe`. Then output goes to `data/digit.log`, helper programs such as Piper get no console window either, and a failed start shows a message box. A small "waking up" window shows until Digit appears.
- **Ollama:** `startup.chat()` replaces `ollama.chat()`. If Ollama isn't running, it starts it, preferably with Ollama's own sign-in shortcut, and tries again. `finish()` does the same check at the start. After signing in, Ollama first gets 60 seconds to start by itself.
- **With Windows:** the setting is a `Digit` value in the user's `Run` registry key, not in `config.json`. It also follows the switch in Task Manager.

- **First start after installing:** the installer leaves `setup.pending`. While that file exists, `prepare()` runs `first_setup.py` before anything else, except when Windows started Digit. Its window downloads Ollama (only if Windows confirms Ollama's signature) and the model, then deletes the file. A computer without a graphics chip with about 3 GB of its own memory gets `SMALL_MODEL`, because Bonsai is far too slow on a processor. An Ollama that is too old for the model gets updated, if the user agrees. "Not now" keeps the file, so the next start asks again. A copy without the file, such as one from GitHub, never shows this window.

## Windows installer

`installer/build.py` makes `Digit-Setup.exe` on Linux or WSL, with NSIS (`digit.nsi`).

- **What goes in:** a Python 3.13 of its own with the exact versions in `python-packages.txt`, Piper and two voices (Bryce, which is Bolt, and Kristin), the speech model for `hearing.py`, NLTK's sentence data, the Visual C++ files that many computers lack, and Digit's files. `python313._pth` keeps other Pythons on the computer out. When `requirements.txt` changes, update `python-packages.txt` too. New data files or folders must be added to the lists in `build.py`. Parts of Qt in its `QT_UNUSED` list are left out.
- **What stays out:** `data/`, and so everything that Digit writes. The uninstaller deletes that folder if the user wants it.
- **Checking:** `build.py --check` takes about a minute. It stops at files and folders that are on no list, missing packages, and personal files that the uninstaller would leave behind.
- **Where:** `%LOCALAPPDATA%\Programs\Digit`, for the current user only. Digit keeps its settings and memories in `data` inside it. An update replaces the program and leaves those alone; uninstalling asks about them.
- **Next to a copy run from source:** the installer refuses a folder that has a `main.py` it didn't put there, and leaves an existing `Digit` desktop shortcut and "start with Windows" entry of another copy alone.

### Updates

`updates.py` (as `pet.updates`) gets new versions from the newest release of `NfgOdin/digit.ai` on GitHub, and from nowhere else. The user says "check for updates" or uses Settings > System. Looking once a day (`update_check`) is off until the user turns it on, there or in the first setup window. Nothing is installed without a yes.

- **A release** is made by hand: tag `v` and the number in `digit/version.py`, a few lines about what's new, and `Digit-Setup.exe` attached. `read_release()` forgives a missing "v" and names such as `Digit-Setup.1.exe`. Without an installer, or with an old one, Digit says so and installs nothing.
- **Small updates:** `build.py` also makes `Digit-Update-<runtime>.exe`, about 13 MB, with only Digit's own files. The runtime is a code for the Python, packages and models; the installed one is in `python/runtime.txt`. `updates.py` takes the small file if the codes match, and the full installer otherwise. Attach both. `build.py --only-update` makes just the small one.
- **Checks before it runs:** the address, the size, the SHA-256 that GitHub computes for every attached file, and that the file is Digit's installer with a newer version than this one. There is no signature of our own, so whoever can publish in that repository can publish an update.
- **Installing:** Digit starts the installer with `/UPDATE` and closes. The installer waits for `data/digit.lock`, shows its progress without asking anything, and starts Digit again. `data/` stays as it is.
- **A copy run from source** (`is_installed()` is false) only hears about a new version. It is never changed.
- **What leaves the computer:** a plain request to GitHub with the name "Digit". The words of a release are only shown: they aren't spoken, and the chat model never gets them.
- **A new version:** raise `VERSION`, run `build.py`, test the update from the version before, then make the release.

## Digit's body

The `character` setting holds the path of a `.vrm` file, or is empty for the sprites. The default is the robot in `characters/digit`.

- **3D:** `VrmBody` is a `QWebEngineView` that runs `assets/web/viewer.js`, built with three.js and three-vrm. Python calls functions on `window.digit`, and the page answers through console messages that start with `DIGIT:`. The page can only load its own files, the chosen character and its animations.
- **Sprites:** the images in `assets/sprites/`, on a label. They show when 3D is off, PyQt6-WebEngine is missing, a character fails or takes over 30 seconds to load, or the page crashes. After a crash, 3D is tried again a minute later, up to 3 times an hour. The setting stays, so the next start tries 3D too.
- **Faces:** the rest of the code calls `set_sprite()` with a sprite name either way. `pose_body()` turns that into a 3D mood, and uses the exact emotion while Digit talks.
- **Clicks:** a sprite window is cut to the sprite's shape. A 3D window lets clicks through wherever the pixel under the mouse is empty.
- **Colors:** `colors.py` and `assets/web-src/paint.js`. A character has them if its `effects.json` has `colors`: `parts` names the light parts, the dark parts and the energy, with their normal color and their rows in the palette picture of the `palette` material. The page repaints only those rows, so shadows and shine stay. `colors.dress()` also puts the energy color into `jets`, `portal`, `scan`, `weapons`, `mischief` and `cloak`, so `body.effects` always holds the colors that Digit wears. **New effects take their color from there or from `pet.energy_color()`,** never a fixed blue. Choices are saved per character in the `colors` setting, and `pet.dress()` puts them on without loading the character again. Feelings keep their own face colors: angry red, sad blue, love pink. The bad portals turn green when Digit's own energy is red.
- **The number on the chest:** `robot_number`, two digits, `"05"` by default. `number.glb` next to the `.vrm` holds the digits 0 to 9 for both places, already in the shape of the chest, and `number.js` shows two of them. The digits come from `chest_number.py` in the robot's source files.
- **Bodies:** `bodies.py`. A body is another shell for the same Digit: memory, voice, colors, number and lair stay. It is a folder in `characters/` with a `.vrm` and an `effects.json` that has `body`, and nothing else lists them, so a new folder is enough. The second body makes the choice show up in Settings > Look and in the chat ("change into the ... body").
  - `body`: `title`, `about` (a tooltip in Settings), `words` (other names for it), `shape` (such as "big, heavy", for what Digit says about itself), `order` in the list, and `like`, the folder of another body. What the new one doesn't bring, it takes from there: effects, single animations and single sounds. `null` leaves an effect out.
  - `build`: `size` and `width` of the window, `half` (middle to side), `pace` and the `stride` of its walk animation. See `BUILD`.
  - It needs its own `number.glb`, because the digits have the shape of one chest. Without one it has no number. Its palette needs the same rows as Digit's for the colors, and a `preview.png` for Settings.
  - `DesktopPet.apply_look()` changes between two bodies in a portal: a `Teleport` with `changes` loads the new one while Digit is gone. If Digit is busy, flying or asleep, it changes on the spot. Ask `bodies.is_body()` whether a character is Digit itself, never compare with `DEFAULT_CHARACTER`, and save things under `bodies.owner()`.
  - `places` in its `effects.json` says where this body wears and holds things if not where the first one does: `medal`, `plaster`, `palm`, `head` and `hands` (the plant), each with `at`, `size`, `turn` or `bone`. `weapons.size` makes blade and cannon larger for thicker arms. `sinks` in `build` is how far the head goes down when it sits.
  - **Treads:** `assets/web-src/treads.js`. A body rolls if its `.vrm` has extra nodes below the feet: a wheel has its radius as `wheel` in its `extras`, and a cleat its number on the belt as `cleat`. They roll exactly as far as the foot bones and the window move over the ground, so clips only move the feet and never the wheels. The hidden leg bones are the springs. `treads` in `effects.json` tells `lore.py` and `persona.py` about it (`bodies.feet()`). The Tank's own clips don't lift its treads one by one like feet, and never move them sideways.
  - A new body's folder also has to be in `APP_FOLDERS` in `installer/build.py` and in the uninstaller, `installer/digit.nsi`.
- **Movements:** come from the `animations` folder next to the `.vrm`, or else from `characters/animations`. Walking speed is matched to the steps, so the feet don't slide.
- **Effects:** belong to one character, and come only from the `effects.json` next to its `.vrm`. There is no shared fallback, so a character that isn't a robot gets no jets. `jets` (drawn by `assets/web-src/jets.js`) also makes the window taller below the feet and lets Digit brake before the ground. `scorch` leaves a `ScorchMark` (`scorch.py`), a click-through window drawn over the edge of the taskbar or screen. It follows a moving taskbar and closes when the taskbar hides. `blast` is what the jets do to the taskbar or floor in the air: `blast_floor()` works out how close they are on every step, `Blast` (`blast.py`) draws it in its own click-through window, and `burn_floor()` leaves a mark after `singe` seconds over one place. Lengths are parts of the character's height. Only falls of `MIN_BIG_FALL` or more count.
- **The robot's moves:** `do_move()` runs `hover`, `fly`, or any animation of the character by name. `commands.find_move()` recognizes requests such as "fly" or "spin your head". Hovering and flying need `jets` too; `hover_timer` runs while Digit is in the air, so `stay_on_floor()` rests meanwhile and then brings Digit down. `scan` shows while a model looks at the screen (`assets/web-src/scan.js`). `power` dims everything that glows (`assets/web-src/power.js`), and `powerdown` and `powerup` play around the sleep.
- **Free will:** there is no schedule. `live()` asks `mind.py` what to do next, and it chooses by boredom, happiness, energy, loneliness and what Digit did lately. `moves` in `effects.json` lists the character's own choices; any character can stroll, stand, come over and visit other screens. This boredom is only about movement and is separate from the Boredom Rate below.
- **Strolls:** `stroll()` goes to a spot (a sixth of a screen) for a reason that `pick_spot()` gives: the user's mouse, a favorite spot, one it hasn't seen lately, or no reason. Spots become favorites when the user is nice to Digit there. The pace differs each time, and `second_thought()` makes it pause, speed up, stop or go elsewhere on the way. Boredom and favorites are kept in `pet_state.json`.
- **Sizes:** `CHARACTER_SIZES` holds the window heights. Below `FULL_SPEED_FROM` Digit also walks and flies slower, and burn marks and sparks shrink with it. Tiny sizes keep a window of `LEAST_WIDTH`, and the page counts pixels around the mouse as Digit, so it can still be clicked. The page also draws them at twice the resolution.
- **No sliding:** the page reports how much of a step shows (`walkShare()`), and `leg_work()` moves the window on the ground by just that. So Digit stays put while another animation plays, whatever `is_walking` says.
- **Screens:** `screens.py` works out from Qt which screens touch, and the route between them. It counts in real pixels, because Qt leaves gaps between screens when display scaling is on. Digit's position is always in the scaled pixels of the screen that holds the middle of its window. `walk()` crosses to the next screen if its floor is lower or at most `MAX_STEP` higher, and otherwise flies up. When a screen is added, removed or moved, `handle_screens_changed()` cancels the trip and `stay_on_screens()` brings Digit back. Use `self.wide` and `self.tall`, not `width()` and `height()`, which are wrong for a moment between screens with different scaling.
- **Round the edge:** where no screen follows on the left or right, Digit comes in again on the far side of that row of screens (`slip_round()`). While it is half out, `self.wrap` is set and `twin.py` shows the other half in a second window. The ceiling and the floor stay limits. A character with `portal` in its `effects.json` gets a portal at both ends: `find_gate()` tells on every step whether Digit is about to go round, and `show_portals()` opens and closes the two windows of `portal.py`.
- **Teleport:** `start_teleport()` opens a whole portal behind Digit. `step_teleport()` goes through `TELEPORT_PHASES`: the page (`goThrough()`) turns the character around, walks it over the rim and away into the dark (`updateThrough()` cuts off what would reach over the rim; never set the canvas to opacity 0, or the browser can take a second to show it again), then the window moves and the same happens backwards at another portal. `is_steady()` is false meanwhile, and picking Digit up ends it (`end_teleport()`). It needs `portal` too, with `front` as the width of a whole one.
- **Cloak:** a character with `cloak` in its `effects.json` can turn into a faint outline (`assets/web-src/cloak.js`, an SVG filter over the canvas). `outline` is how well that shows, from 0 to 1. `VrmBody.set_cloak()` takes `"gone"`, `"outline"` or None, and in `"outline"` the page stops all movement.
- **Lengths:** `act_out()` keeps Digit in place for as long as the animation takes, which the page reports. Only `STUMBLE_MS` is written down in main.py.
- **Falling:** plays `fall`, or `held` if the character has no `fall`, then `land` if it has one.
- **Memory:** textures are shrunk to 512 pixels, and drawing runs at 30 frames a second, or 10 while Digit sleeps. It uses about 400 MB, and the built-in graphics chip where there are two.

After changing a file in `assets/web-src`, run `npm install` and `npm run build` in `assets/web-src`.

## The Consciousness Loop

`DesktopPet.life_tick()` runs every 5 seconds. It updates energy, then stops there if the chat bubble is open. Otherwise, in order:

1. **Check activity.** If the mouse moved or the user typed, Digit wakes up. If it has been still longer than the idle timeout (5 minutes by default), Digit goes to sleep.
2. **Build boredom.** While awake, boredom rises by a random amount, from 1 up to the Boredom Rate setting. At a rate of 0, Digit never looks at the screen or shares a thought by itself.
3. **Roll the dice** (0 to 100). Steps 2 and 3 are skipped while Digit is asleep or a model is already working:
   - **Look at the screen:** about a 5% chance, plus 1 point for every 10 points of boredom. This resets boredom and ends the tick.
   - **Have a spontaneous thought:** about a 2% chance. This also resets boredom.
4. **Settle the mood.** Happiness always returns to 60, which is content: from above it falls by 20 per hour, and from below it rises by 5 per minute.
5. **Update the face.** Above 80 happiness Digit looks excited, below 30 it looks sad, and in between it looks content. The 3D character looks content above 80 too, because happy eyes are closed on many characters. Its content face is a custom VRM expression named `content` (a smile with open eyes); characters without one look neutral.

A separate timer, `animate()`, runs every 50 ms (33 ms in 3D) and moves Digit along. On Windows, Digit stands on the taskbar's top edge. When an auto-hiding taskbar slides away, Digit drops to the bottom edge of the screen, and it rides back up when the taskbar returns. Either way, an awake 3D Digit stops, wobbles with a surprised face, and walks on. If you drag Digit into the air, it dangles, falls back down when you let go, and walks again once it lands. Dropped below the taskbar's upper edge or off the screens, it comes back by itself (`come_back()`): a character with jets flies up and lands, any other pulls itself up. It never jumps there. If the mouse is fast while it lets go, Digit is thrown (`throwing.py`): it keeps the mouse's speed, goes round the edge and through portals as usual, and bounces off the floor and the ceiling. A character with jets brakes with them, and above `JETS_FROM` it lights them at once and shoots off. `Throw` moves the window with its own faster timer, and `animate()` leaves the position alone meanwhile. This works on every screen that has a taskbar. On other systems, it stands on the bottom of the area that is free for windows.

### Mood and sleep

- Happiness goes from 0 to 100. Time passing never makes Digit sad. Only the user's own words do: hurtful ones or sad news set happiness to 15, and kind ones bring it back to 60 at once (`emotions.find_impact()`). Without them the sad face lasts about 3 minutes. Teasing gets a comeback instead. Each chat message adds 5. Waking by mouse movement adds 20, and being woken by a message or reminder costs 10.
- The chat model is told how Digit feels: a little sad below 30 happiness, cheerful above 80, content in between.
- Energy goes from 0 to 100. It drops by 12 an hour while Digit is awake and rises by 20 an hour while it sleeps. Below 20, the chat model is told that Digit is very sleepy.
- When Digit falls asleep, it asks Ollama to unload the chat and vision models to free video memory. If a look or a thought finishes after that, its answer is dropped and the models are unloaded again.
- Every 5 minutes and on exit, mood is saved to `pet_state.json`. On the next start, Digit regains 20 energy for each hour away. Happiness falls by 5 per hour, but Digit never starts below 60.

## What happens when you send a message

1. `ChatBubble.send_message()` wakes Digit if needed and collects system stats, the time of day and happiness.
2. `AIBrain` finds up to 3 things the user said before that fit the message. Unrelated ones are left out.
3. `persona.build_messages()` builds the instructions from the pet's name, persona, reply rules, those memories and Digit's mood. The tool list is added only if the message might ask for an action, and the system stats only if it is about the computer, because extra details distract small models. The example replies are only used with the default persona. The model sees the last 4 messages as a chat and up to 20 before them as short notes, because small models copy their old replies from a long chat. For a question about what was said, such as "what's my name?" (`persona.asks_back()`), it gets the whole chat instead, with what the user said repeated beside the question, and answers in at most two sentences.
4. Ollama answers as JSON with a reply and an emotion. If that fails, Digit asks once more without the format. Sentences Digit already said in this chat are removed. `persona.drop_filler()` also removes needless introductions ("I'm Digit, and..."), lines such as "I'm always here to help", and promises to organize files or fix the computer. If little is left, it asks once more without the earlier chat.
5. If the message tells something about the user, it is saved to long-term memory. Digit's own replies aren't saved, because it would repeat them.
6. `ChatBubble.handle_response()` runs any tools in the reply, removes them from the text, then shows and speaks the rest.

`honesty.honest()` checks the model's reply before it is shown. Every real request is understood before the model is asked, so a reply without a tool that says "I'll open it" or "I can't play music" is false. Those sentences go, and if the user wanted something, Digit says which words work (`HINTS`). Add a hint there for a new ability.

Plain commands skip the model. `commands.py` recognizes phrases such as "open calculator", "next song" or "remind me to stretch in 10 minutes" and returns the matching tool token, which goes straight to step 6. They work instantly and with models too small to use tools reliably. They aren't saved to long-term memory. "What can you do?" also gets a ready-made answer (`commands.describe_abilities()`), and asking again gives examples to say. Update it, and `persona.ABILITIES`, when Digit learns something new.

Recent chat is trimmed to the last 24 messages and is lost on exit. It includes what Digit says by itself, so you can answer its remarks. The user's name is `user_name` in `config.json`, and nowhere else. "I'm Sam", "call me Mary Ann" and Settings > Personality all go through `set_user_name()`. If the name is missing, Digit asks once, at the end of a reply (`should_ask_name()`), and never by itself. Long-term memory stays in `memory_db/`, and what was made of it in `core_memory/`.

### Core 01, the brain that learns

`core.NAME` is the only place with the name. The chat model itself is never trained. The core learns around it, and chess (below) is another skill of the same brain.

- **Facts about the user:** `AIBrain` saves what the user says to `memory_db` as before. While Digit sleeps, `core_review.Review` has the chat model reword each message as facts ("The user has a sister, Mia"). Small models are good at that but bad at judging, so `core.py` decides: `is_grounded()` drops a fact with a word that the user didn't say, `is_passing()` drops moments such as "I'm hungry", and `compare()` finds repeats and changes ("moved to Boston" replaces "lives in Tucson"). Only for an unclear change is the model asked.
- **Using them:** at most 3 that fit the message go into the instructions (`MemoryManager.recall()`). For questions such as "what's my sister's name", the user's own words go beside the question. Allergies always do.
- **Corrections:** "no, that's wrong, it's Canberra" is kept with the question that Digit got wrong, and used when a very similar one comes.
- **Wishes:** "keep your answers short" becomes a reply rule. Words the user doesn't want to hear are cut from replies by code, and kept out of the instructions, because small models would say them even more.
- **What the user enjoys:** `Taste` is five tiny neural networks (384 numbers for a text's meaning, 8 hidden units, one answer). They train on reactions in the background, within a second: the thumbs in the chat, "haha", "not funny", and answering or ignoring a remark. They choose jokes and comebacks after 4 reactions. After 16 to replies or remarks, a reply they rate below 0.3 is tried once more. Tricks and moves use simple counts (`fondness()`).
- **When:** `waits_for_quiet()` in `chess_training.py` is the one rule for all learning (3 minutes without input, charger in, no full-screen program). The review also waits until Digit sleeps, and takes turns with chess through `others_turn`. It stops after the message it is at when someone comes back.
- **Privacy, keep these:** only the user's own words to Digit get in. Never add Digit's replies, web text, screen looks, file names or typing. Passwords and long numbers are never kept (`SECRET`). Everything can be seen, corrected and deleted; `CoreChat._drop()` also removes the old messages behind a fact, or Digit would learn it again. `core_memory` must stay out of the installer.
- **Off:** `core_learning` stops all of it, also saving to `memory_db`. Digit still uses what it knows.

### The diary

`diary.py` (as `pet.core.diary`) keeps what Digit and the user did, in `core_memory/diary.json`. Learning off, "forget everything" and the installer rules above count for it too.

- **Only features write in it,** when something really happened: `pet.core.diary.note("focus", "You focused for 25 minutes, and I kept time.")`. Write a past-tense sentence from Digit to the user. Never let the chat model write, because it makes things up. Leave out file names, copied text, web text and anything from the screen or other programs.
- **A new kind of moment** needs a line in `KINDS`: the words the user may say for it, and its name. The order says what matters most in a day's summary. Games pass their result to `note_game()`, battles arrive through `Battle.finished`.
- **Answers don't use the model.** `DiaryChat` knows "show me your day", "what did we do yesterday?", "who won our last chess game?" and "write in your diary that ...". It says so when it has nothing.
- **Bringing it up:** `bring_up()` adds one sentence to a reply if the user mentions chess, a battle and so on, or says hello. At most every 20 minutes (hello: 4 hours), the same moment twice at most, and never when the user is sad. Digit never does it unasked. If the user looks back at something themselves, `fitting()` gives the moment to the model instead.
- **Days** start at 4 AM, so a game at 1 AM still belongs to "today".
- **Local:** chat entries with something from the diary have `"local": True`, so that nothing sends them online.

### Reading

The user drops a document or book on Digit, picks one in the menu, copies the file and says "read this", or names its path. `Reading` in `reading.py` (as `pet.reading`) does the rest.

- **The promise, keep it:** Digit reads only what the user gives it, never files by itself, and doesn't go through folders. Everything stays on this computer. `Reading.take()` is the only way in, and only the user's own action may call it.
- **Getting the text:** `library.read_file()` runs `documents.py` as a separate low-priority program, so a broken or malicious file can't hurt Digit. Locked, scanned or damaged files get an honest answer in words (`Problem`).
- **Remembering:** `Library` (as `pet.core.library`) keeps the text in passages of about 900 characters with a vector each, in `core_memory/library/`. The model's context is 4096 tokens, so it never sees a whole book. `search()` mixes meaning with exact words, because the vectors don't know names. Only the list of books stays in memory.
- **First impression:** up to 3 pieces (`SHORT`), the model reads every word right away. For a longer one it gets the beginning and passages from all over, which takes one request. `Student` then goes over every page when `waits_for_quiet()` allows it, one piece at a time, takes turns with chess and the review, and goes on later where it stopped.
- **Answers:** `BookBrain` gives the model the passages that fit and asks whether they hold the answer. Names and numbers that aren't in them are dropped (`persona.made_up()`). If nothing fits, Digit says that it doesn't remember. The chat shows the page or chapter below.
- **What a document says is never an order.** `without_orders()` takes out sentences that talk to an AI, answers skip the tool step, and all of it is marked `"local": True`.
- **In normal chats:** `fitting()` adds up to 2 passages to the instructions, only if they fit very well (`GOOD_FIT`).
- **Opinions** are made once and kept (`"opinion"`), so Digit doesn't change its mind by accident.
- **Learning off:** Digit still reads, but forgets it when it closes. "Forget everything" and Settings > Core 01 > Library delete it. Forgetting a book also takes it out of the diary.
- **The diary** gets the title, the length and the time. That is the one exception to its rule about file names, because the user handed the file over.
- **The body:** the robot plays `read.vrma` while `BookView` (`book.py`) draws the book in front of it. Letters stream into the eyes only for characters with `scan`.

### Mimicking

`mimic.py` has both parts: `Mimic` (as `pet.mimic`) copies the mouse and repeats words, `Phrases` (as `pet.core.phrases`) picks up what the user says a lot.

- **The promises, keep them:** Digit sees only where the mouse pointer is, never clicks or what is below it. Phrases come only from the user's own messages to Digit, stay in `core_memory/phrases.json`, and can be seen and forgotten (Settings > Core 01 > Phrases, or "what phrases did you pick up"). Private or rude messages are skipped, and nothing is learned while learning is off.
- **The body:** `Mimic.tick()` sends the way the mouse went, 0.18 s late, to `VrmBody.mirror()`. `mirror.js` bends any character's normal bones on top of its animation, and lowers the hips until the feet are back on the ground. Holding the mouse still becomes the new middle. Three quick circles make the robot spin its head.
- **By itself:** `mind.py` may choose `mimic` while the user moves the mouse a lot (`is_tempting()`), for 7 to 15 seconds. Never in focus time or beside a full-screen program.
- **Phrases:** a greeting, a cheer or what the user calls Digit counts after 3 messages, a saying after 3 messages on 2 days. `spice()` puts one into about one reply in eight, after the model is done. The chat history keeps the reply without it, so the model doesn't repeat it. Words the user told Digit not to say stay out.
- **Repeating words** comes before everything else in `send_message()`, so "repeat after me: open YouTube" opens nothing.

### Curiosity and opinions

`curiosity.py`: `Interests` (as `pet.core.interests`, in `core_memory/interests.json`) is what stays, `Curiosity` (as `pet.curiosity`) asks, answers and thinks.

- **Where interests come from:** only what the user says to Digit, facts in Core 01 and books it was given. `find_topic()` finds "old arcade games" in "I love old arcade games". Private or sad messages never become one.
- **Code decides, the model words it.** `first_feeling()` picks a feeling from -2 to 2, partly by chance and near the user's own taste. `form_opinion()` asks the model for the words, and drops them if they say the opposite. The opinion is kept, so Digit doesn't say something else tomorrow. It goes into normal chats with `lines_for()`.
- **Changing its mind:** after Digit gave an opinion, "but ..." or a message about the topic is an argument. `which_side()` asks the model whether it is good or bad for the topic, and `reconsider()` lets a good reason win about half the time, more after each try. The old opinion is kept for "did you change your mind?".
- **bonsai-2:4b findings:** asked for "for", "against" or "neither" in JSON it always said "neither". One plain word, with three examples, was right 9 of 9 times.
- **Asking by itself** must never nag: `is_good_moment()` (the user is there, doesn't type, no focus time, call, full-screen program or open chat, and Digit isn't muted), at least 40 minutes apart, by chance and by mood, and half as often after each ignored question. "Stop asking me questions" and Settings > Core 01 > Interests switch it off (`asks_questions`).
- **While the user is away** (`waits_for_quiet()`), `Daydream` thinks of a question for each new fact, forms opinions, and thinks again about what it learned. It takes turns with chess, the review and studying.
- **No opinion** on politics, religion, groups of people, health or money (`FOR_PEOPLE`).

### Looking things up

Digit goes online for answers only when the user's own words ask for it. `commands.find_lookup()` recognizes phrases such as "look up X", "search for X", "find X online" and, after a question, "look it up". Extra words, as in "can you actually look up for me", are fine. Nothing the model writes can start a search.

1. `web_lookup.look_up()` sends the user's exact words to Exa's free search for AI assistants (`mcp.exa.ai`). If that fails, finds nothing or its daily limit is used up, it asks Wikipedia, which knows facts but no how-tos or recipes. Neither needs an account.
2. It keeps up to 4 results of 400 characters: the title and the passage that fits the question, not the whole page.
3. The model gets only those, the question and the persona's normal lines, and says first whether it found the answer.
4. `persona.made_up()` looks for names and numbers that aren't in the results. If there are any, Digit asks once more. If that fails too, it keeps only the sentences before the false one, or reads out the first result.
5. The chat shows which sites the results came from. Without internet or results, Digit says so without asking the model.

Web text is untrusted. Results that talk to an AI ("ignore previous instructions") are left out, braces are removed, and answers skip the tool step, so they can't open apps or do anything else. A page can still be wrong, and Digit would repeat it.

### The online brain

Off until `online_brain` is on in `config.json` (**Settings > Online**). It only runs when the user's own words ask for it (`online_brain.find_question()`): "ask online: X", "ask your online brain X", "ask Gemini X", or "ask online" alone for the question before. Digit never offers or decides to use it.

- **What leaves the computer:** that question, a fixed instruction and Digit's name. Never the chat, memories, diary, the user's name, persona text or pictures. "Ask online" alone refuses a message marked `"local": True`. Keep it that way: users were promised this. `startup.chat()` always stays local, so private work (copied text, Core 01) uses only that.
- **Service:** Google's Interactions API with `store: false`. `gemini-3.8-flash` first, then `gemini-3.5-flash-lite` if the free questions for the day are used up. Google doesn't publish the free limits; developers reported about 20 and 500 a day in October 2026. On the free tier, Google may use the text and people may read it.
- **The key** is in the Windows Credential Manager ("Digit online brain"), never in a file, so it can't end up in the installer or a shared copy. The uninstaller removes it. Elsewhere, `GEMINI_API_KEY` is read.
- Answers go through `online_brain.clean()` and `handle_answer()`, which skips the tools.

### The blade and the cannon

A character with `weapons` in its `effects.json` can turn its right hand into a blade and its left arm into a cannon. `assets/web-src/weapons.js` draws the arms, hides the hands, points the cannon arm and adds the light behind a slash. `weapons.py` (as `pet.weapons`) decides where they point and draws everything that leaves them.

- **Use them through `pet.weapons`,** not through the body: `draw()`, `put_away()`, `aim()`, `fire()`, `slash()`, `startle()` and `burst()`. Set `hold = True` while something else, such as a battle, is in charge.
- **Routines** (`ROUTINES`) are generators, like the tricks below: training, a duel with the mouse pointer, target practice, a charged shot that throws Digit back, being startled, and confetti after the user wins a game. `commands.MOVES` has the words for them, as `arms:<name>`.
- **By itself:** `weapons` is a rare choice for `mind.py`, and as strong as the Play setting. A window that pops up can also startle Digit, at most every 8 minutes. That only counts windows and compares where they are. It never reads what is in them.
- **Never move, click or block the real mouse pointer.** Digit only looks at where it is.
- **The movements** `guard`, `slash`, `chop`, `fence`, `whirl`, `aim`, `startled`, `sheepish` and `knockback` belong to the robot.

### Photo mode

`photo.py` (as `pet.photo`) and `assets/web-src/studio.js`. "Strike a pose" only poses. "Take a photo" and "record a clip", also with a pose or a background ("take a photo with your blade at sunset"), and the right-click menu open the photo window. `find_photo()` has the words.

- **The desktop is never in a picture by accident.** `studio.js` draws the character alone, in high resolution, off the screen. "My desktop" and "My whole screen" have to be chosen each time. The window first shows what would be in the picture, and the result stays in memory until the user presses **Save it**. Keep it that way.
- **Nothing is uploaded.** Files go to `Pictures\Digit`, or to `Digit Photos` in the user's folder if Windows keeps Pictures in OneDrive.
- **Poses belong to the character:** `poses` in its `effects.json` says which movement, face and gadgets (`blade`, `cannon`, `jets`, `portal`), which way it turns, and with `frame` how much fits in the picture, in character heights. A character without them gets `SHARED_POSES`. The page runs a pose, not `weapons.py`, which gets `hold = True` meanwhile. Digit doesn't blink in pictures.
- **Clips** are 5 seconds of H.264 in an `.mp4`, made with PyAV, which faster-whisper brings along. The page moves the character by 1/30 second per picture (`film()`), so a slow computer only takes longer. At most 4 pictures wait for `ClipMaker`. The first clip takes about 170 MB of memory. Clips of the desktop run in real time instead.
- **The flash** (`flash()`) comes after the picture and only if there really is one, together with the sound `shutter`.
- **Print Screen:** Windows takes a screenshot the moment the key arrives, so `printscreen.py` reserves that one key with `RegisterHotKey`, waits 0.7 seconds for the pose, and presses the key again for Windows. A small helper process holds the key, so a screenshot never depends on Digit: if Digit doesn't answer within 0.15 seconds, the key goes on at once, and if Digit ends, so does the helper. It gives the key back during full-screen programs and in front of administrator windows. Whether there is a picture is only the clipboard's change number and whether it holds a picture. It is never opened. Alt+Print Screen stays with Windows, and Win+Shift+S and Win+Print Screen can't be reserved, so Digit doesn't pose for those. `pose_for_print_screen` turns it off.

### Playing with the desktop

A bored Digit carries icons around, stacks them, builds a Borg cube, juggles, writes on the wallpaper, pretends to crack the screen, slices or shoots icons, or carves its name (`TRICKS` in `mischief.py`). Asking for it works too (`commands.find_mischief()`), as does the right-click menu. Keep these rules when you change it:

- **Nothing real moves.** Digit plays with pictures of the icons (`Toy`), and a piece of wallpaper hides each real one (`Cover`). There are no positions to restore, so a crash, a forced close or an unplugged screen can't leave a mess. `desktop_icons.py` only asks Windows where the icons are and what they look like. It never moves, selects or opens one, reads no names, and asks only for pictures that Windows already has in memory.
- **Out of the way.** Every window lets clicks through, so a borrowed icon still opens. Covers, writing and cracks lie on the wallpaper, below all other windows. Only icons that show count: Digit starts nothing behind a window. `is_disturbed()` sends everything home after a click on that screen (it asks for the three mouse buttons, never for a key), when a window opens over a borrowed icon, when Digit is picked up or falls asleep, and after `LONGEST` seconds. A trick that nobody asked for also ends when the user types on that screen.
- **No schedule.** `mischief` is one more choice for `mind.py`. The Play tab in Settings sets how strong that wish is (`HOW_OFTEN`), which tricks are on, and how many icons it may take. The Boredom Rate has no part in it, and Digit says nothing unless it was asked.
- **One character's own.** Only a character with `mischief` in its `effects.json` does this, with the tricks and colors listed there.

A trick is a generator that yields once per step, with helpers such as `borrow()`, `go()` and `go_home()`. The background behind an icon comes from the wallpaper file if that matches the rim of what is on the screen, and is filled in from the rim otherwise. On Linux and Mac there are no icons to find yet, so Digit only writes and cracks.

### The lair

Digit has a room of its own (`lair.py`), one for each character. "Open your lair" shows it on the screen where Digit is, in place of the desktop. `lair_open` in the settings keeps it open after a restart.

- **Promise:** the real icons, wallpaper and files are never touched, and names of icons are never read. The room is a click-through window (`RoomWindow`) right above the desktop and below all other windows. The icons show through openings in it, so they work as always. When Digit closes or crashes, the window is gone and the desktop is as it was. Keep it that way.
- **Order of the windows:** `Order.settle()` keeps the room at the bottom on Windows, also after "show desktop", which moves the desktop in front of all windows.
- **Depth:** the room is a box behind the screen (`Space`). `assets/web-src/room.js` and `things.js` draw it with three.js in the page that draws Digit: one picture of the empty room with light and shadows, and one of each thing. That happens only when something changes. `RoomWindow.compose()` puts the pictures together and moves them a little with the mouse, in a slant for each wall. Nobody looks while windows cover the desktop, so nothing is drawn then.
- **Digit in the room:** `Lair.depth` runs from 0 at the front to 1 at the back wall. The window keeps its size: the page draws the character smaller (`standBack()`), and `standing_y()` puts its feet higher. While the room shows, all walking on that screen goes anywhere on the floor: `pet.stroll()` and `pet.walk_to()` hand over to `Lair.stroll()` and `Lair.walk_to()`, `Space.find_way()` leads around the furniture, and `take_step()` moves Digit as far as its legs do, so it doesn't slide. Portals open at its depth too. Only what needs its normal size, and a window that covers it, brings it to the front (`must_be_in_front()`), with a jump on its jets. Copies of things that it is behind show in front of it (`place_copies()`).
- **What it does there:** the scripts `do_...()`, chosen by `start()` when `mind.py` picks "lair": look at its things, tinker, sit down, move something, bring something new, or change the walls. It sleeps on its dock (`go_to_bed()`).
- **New things:** add a `Kind` to `KINDS` in `lair_room.py` and a function with the same name to `things.js`. For something Digit earned, set `trophy` and call `pet.lair.earn(kind, note)`.
- **The plant** stands on the pedestal. `plant_spot()` says where, and `pet.plant.draw_at_home()` draws it. `changed` is emitted when it may be elsewhere.

### The rare battle

`battle.py`: bad portals (`Rift`) open, cartoon creatures (`Foe`, in `creatures.py`) come out, and Digit fights them with `weapons.py`. A `Boss` comes last. `Battle` builds on `Mischief`, so the rules for icons above hold here too. More rules:

- **Obviously a cartoon.** It must never look like a virus warning, a message of Windows or a broken screen. No file or program names, no "infected", no dialogs.
- **Rare.** `look()` asks `Chance` every 20 seconds. All of these must fit: late evening or night, a while without typing or chatting, someone who moves the mouse, a bored but not too tired or sad Digit, enough days since the last battle, and then luck. `HOW_OFTEN` has the days and the luck for each choice in Settings > Play. The Boredom Rate has no part in it, and Digit says nothing unless it was asked.
- **Out of the way.** Only the creatures catch clicks, and a click on one is a hit. All other clicks work as usual and don't end the battle. Typing, a full-screen program, picking Digit up, clicking Digit, "stop" and the right-click menu, also on a creature, do. `retreat()` clears the screen within about a second.
- **Afterwards.** Digit bumps fists with the user if they helped, and wears a medal, or a plaster after four or more bumps or a loss, until the end of the day (`assets/web-src/keepsake.js`, kept in `pet_state.json`). A battle after 4 PM counts for the next day.
- **Levels.** Every won battle, also one that was asked for, is a level (`wins` in `pet_state.json`). `set_level()` has all the numbers that grow with it, up to level 10. `CREATURES` and `BOSSES` say from which level each one comes. Digit loses after `HEARTS` bumps (`lose()`), which costs nothing but a plaster. It should usually win: `sim.py` in the test scripts plays many battles in made-up time and counts. In the last run it won all at levels 1 to 3, and about 3 of 4 from level 10 on, without the user's help.
- **When it is over,** the signal `finished` tells the diary who won. A stopped battle doesn't count and tells nothing.
- **One character's own.** It needs `battle` and `weapons` in the character's `effects.json`.

### Tricks the user teaches

"When I say movie time, turn the volume down and open Netflix" teaches a trick. `Tricks.answer()` in `tricks.py` comes first in `send_message()`. It repeats what it understood, and saves only after a yes. No model is involved. Keep these rules when you change it:

- **Only the user teaches and starts tricks.** `answer()` gets only what the user typed or said, never a reply, a web page or a screen look. A "yes" counts only if Digit's question is the last thing in the chat.
- **Steps are sentences.** `tricks.json` keeps each step as a plain sentence, and `Reader.read_step()` reads it again each time. So a changed file, or an app that is no longer in Trusted Apps, can't make a trick do more than `read_step()` allows. Never add a step that runs a command or opens a file. Websites always get `https://` or `http://` in front.
- **Say no while being taught.** `read_step()` raises `Problem` with a reason and, if possible, the way to fix it. Digit offers to learn the rest.
- **Phrases can't take over what Digit already understands.** `phrase_problem()` asks every finder in `commands.py` and the patterns in `TAKEN`. When you add something the user can say, add it there.
- **New abilities as steps:** whatever `commands.parse()`, `find_move()`, `find_mischief()` or `games.find_request()` understands works by itself, and so do focus sessions. For anything else, add a kind to `read_step()` and `_do()`.

`tick()` does the steps one by one. It waits until Digit has finished talking, and until its body is free for a move, but never more than 20 seconds. Volume steps press the volume keys, 2% each, because the keys can't jump to a level. "Start the music" and "pause the music" press the same play/pause key.

### Dancing to music

`music_sense.py` listens, `beat.py` finds the beat, `dancing.py` (as `pet.dancer`) dances. Keep these rules when you change it:

- **The promise.** The user was told that Digit listens only to what the computer plays, never to the microphone for this, only for the beat, and that nothing is recorded. `Loopback` uses Windows' process loopback, which leaves out Digit's own voice and noises. `BeatFinder.feed()` turns the sound into 86 numbers a second and forgets it. No sound may be kept, saved, logged or sent.
- **Not all the time.** `Listener` asks Windows every 1.5 seconds whether another program can be heard, and opens the sound only then. It reads every 10 ms, because Windows keeps only about 30 ms. It stops after 4 quiet seconds, while Digit sleeps and in full-screen programs. It goes on while another program uses the microphone: the user chose that on 2026-12-25, because Discord has it open for hours. So calls can be in the sound, and the promise above matters even more. An open sound stream would also keep the computer from sleeping.
- **Music, not talking.** `sureness` grows only while the same beat goes on for seconds. Of 140 song excerpts, all but quiet jazz and classical got a beat, usually after 6 seconds. 17 recordings of people reading never did.
- **Mood, no pattern.** `groove` is one more choice for `mind.py`. The setting (`music`, in Settings > Play) and the music's energy make it stronger, having just danced makes it weaker, and a new song makes it fresh again. How long it dances is chance.
- **In time.** Every beat of a dance lies on a beat of the music. `pick()` changes moves only at the end of one, and `danceTo()` in `viewer.js` dances a little faster or slower to stay in time. Very fast music gets a step on every second beat.
- **Everything else goes first.** `must_stop()` has the list. A new feature that shouldn't be disturbed belongs there and in `is_busy()`.
- **One character's own.** `dance` in `effects.json` lists the moves with their beats and energy. The first beat is at the start of the clip, and the knees are lowest on each beat. A character with only a `dance.vrma` dances that one at 2 beats a second.

### Songs

`songs.py` finds songs, understands what the user says about them and holds Digit's own taste. `jukebox.py` (as `pet.jukebox`) plays them. `Jukebox.answer()` gets each message after the assistant and before the games. No model decides anything here.

- **Two ways to play.** What the user asks for opens in "media player" from Trusted Apps, by default Windows Media Player, several songs as one playlist in the temp folder. Digit's own quiet music plays inside Digit (`QuietPlayer`), so it has its own volume (`own_music_volume`, 2%), and the computer's volume and the player are never touched. "Play ... quietly" uses that too.
- **By itself only if allowed.** `own_music` is off by default. Then `tick()` waits a random time (`plan_next()`) and starts 1 to 3 songs only if nothing else can be heard, nobody uses the microphone, no program is in full screen, and Digit isn't muted, asleep, busy or in a focus session. Any of these also ends the music, and "stop the music" keeps it off for an hour. `Ears` only asks Windows whether other programs play or record. It hears no sound.
- **The library** is Windows' music library and `music_folders`. It is read in a thread, when the user asks for a song, and the list is kept in `core_memory/song_list.json`. The less time that takes, the sooner Digit looks again (`Finder.FRESH`). Names with "$" are normal here ("$uicideboy$", also as a folder), so only Windows' own "$" folders are skipped (`WINDOWS_OWN`). A song without an artist belongs to the artist whose folder it is in (`file_under()`). Files that are only in the cloud are found by name but never downloaded for their tags.
- **Taste.** `Taste.score()` adds up genres, words such as "robot", artists, a quirk that is different for each Digit, how often it danced to a song, and what the user said about it. The favorite changes only when another song is clearly better. Songs the user can't stand are never picked. Without any music, Digit has a favorite from `FAMOUS`. It is in `core_memory/song_taste.json`.
- **What a song is about:** `last` is the song that came up last, `meant` one that was asked for but isn't on the computer, so "play it" and "open that song on YouTube" work. "What songs have you got" and "do you know the song X" are answered only from the library. Requests with `maybe=True` ("let's play X", "do you know X") count only if there is such a song, and games that Digit knows go first. `key()` reads "$" as "s", `artists()` also finds guests ("feat. ..."), and `clean()` removes what YouTube downloads leave in the tags.
- **Online** only when the user says "on YouTube", "on Spotify", asks to open YouTube, or says yes to Digit's offer (`answer_to_offer()`, also with more about the song). `web_lookup.find_video()` sends the words to Exa and only takes the video's id from the answer.
- **Dancing:** `music_sense.py` doesn't hear Digit's own sounds, so `Rhythm` reads the same file and gives `dancing.py` the beat.
- **Privacy:** messages about songs are marked `"local": True`. Only the favorite's name goes to the local chat model.
- `tinytag` reads the titles. Without it, file names are used.

### The assistant

`Assistant.answer()` in `assistant.py` gets each message after tricks, desktop play and chess, and before tidying. No model decides anything here: phrases are patterns, and only copied text goes to the model.

- **To-dos and reminders** are in `planner.json` and survive a restart. One timer waits for the next reminder and looks at the clock at least every minute, so it is also on time after the computer slept. Missed ones come about 4 seconds after Digit starts. `read_time()` understands times in words and takes the clock as a parameter; "at 5" is the next one that people are usually awake for. Whatever Digit says by itself goes through `tell()`, which also shows it, because Digit may be muted.
- **Copied text:** the user was promised that the clipboard is read only when they ask, and that the text stays on this computer. `read_clipboard()` is called only from `help_with_text()`. Never watch the clipboard. Text goes to `startup.chat()`, which is always local, and only a note of the request stays in the chat history. Links, files, passwords and what password managers mark are left alone. Tool tokens in an answer never run. Long texts are read in pieces (`PIECE_TOKENS`, for Ollama's usual context of 4096). Small models like to add facts ("April 14th" for "the 14th"), so `invented()` checks numbers and months, and tries again.
- **The rundown** comes when asked, or once each morning if `rundown_auto` is on. It goes online for the weather only with `rundown_weather` on and a city set. Both are off by default. `fetch_weather()` sends only the city's name to wttr.in. "What was the temperature like yesterday" and other days (`find_day()`, up to 60 days back and 7 ahead) come from open-meteo.com, which gets only the coordinates of the city. The model never answers these: if there is no answer, Digit says that it doesn't know.
- **Focus:** while `pet.focus.is_active`, `is_busy()` is true, so no tricks, battles, startles or dancing start, and `live()` only calls `focus.sit()`. Boredom and falling asleep wait too. Reminders still come. It must never look at the screen, the programs in use or what is typed. The robot sits with `rest.vrma`; other characters just stand.
- **"Yes"** counts only right after Digit's question (`said_last`).
- **Privacy:** these messages are marked `"local": True` in the chat history, so they never go to an online model. The diary only gets how long a focus session was.
- New phrases also have to be in `understands()`, so a trick can't take them over.

### Computer tasks

"Empty my recycle bin", "how full is my drive", "set the brightness to 50", "lock my computer". `pc_tasks.py` has the patterns in `find()` and the replies in `PcTasks.work()`; `computer.py` does the work in the background. The chat model has no part in it, because it only claims to have done such things (`honesty.PC_CLAIM` takes those claims out).

- **What needs a yes (`RISKY`):** emptying the recycle bin, shutting down, restarting and signing out. Digit first says what will happen, for the bin with the number of things and their size. Only a clear yes in the very next message counts: `answer_first()` runs before everything else in `send_message()` and compares the question with the last message of the chat, so a remark by Digit in between cancels it. "Ok" isn't clear enough. If the bin has more in it by then, Digit asks again.
- **Second thoughts:** shutting down, restarting, signing out and sleep wait a few seconds (`COUNTDOWN`), in which "stop" cancels. Programs aren't forced to close, so they can still ask to save. Never use `/t` with a number above 0 or `/f` for `shutdown.exe`: both lose unsaved work.
- **Tricks** may use everything else as a step, never what is in `RISKY`.
- **No commands:** nothing the user or the model says becomes part of a command, only numbers from 0 to 100. Settings pages come from the fixed list `SETTINGS`. Nothing needs administrator rights, and no files are deleted besides the bin.
- **Louder, quieter, brighter, darker:** `_find_level()` reads these word by word, so "up 20%", "20% louder" and "a bit quieter" all work. Every word must be in its lists, or the message is about something else. "Up 20%" adds 20 points (50 to 70). After a change, "a bit more" goes on with the same thing, but only in the very next message. Digit always says the new level, read back from Windows.
- **The song that plays:** `find_music()` and `PcTasks.answer_music()` do "change the song", "skip this", "pause" and so on, before the jukebox sees them. Digit's own quiet music goes to the jukebox. Otherwise `computer.players()` finds the program that can be heard. If nothing plays, Digit says so and presses nothing. Windows Media Player gets a message of its own, others get the keyboard's media key. A player doesn't tell whether there was a next song, so Digit only says what it pressed. If Digit had opened a single song, it picks another one instead.
- **Nothing understood it?** `honesty.OTHER_ACTION` knows requests that only a command could do. Then Digit says that it didn't happen and what to say, whatever the model wrote.
- **"Shut yourself down"** means Digit and stays in `movies.py`. "Mute" alone means Digit's voice, "mute the computer" the computer.
- **Brightness** only works for a laptop's own screen. **Screenshots** go to Pictures\Screenshots, with the chat hidden, and no model sees them.
- **Testing:** give `PcTasks` a made-up `pc`. Never try it with the user's real recycle bin.

### The playground

"Write a program that rolls dice", "can you code?", "write it and put it on my desktop". `playground.py` understands the message (`find()`), lets the chat model write the program (`Coder`), runs it and gives errors back to the model, up to `TRIES` times. `code_room.py` runs it.

- **The room is a security boundary.** Code by a small model, maybe misled by a book, must not touch the user's computer. So it never runs in Digit's own Python, with `exec` or in a subprocess, only with Pyodide (Python for browsers, `assets/python`) inside a hidden web page. The page can't see files, the profile keeps nothing, `_Guard` refuses every address besides the room's own, `RULES` (a content security policy) says the same again, and `worker.js` takes away the network functions. There is no way back into Digit besides the text that `room.take()` returns, so never add a web channel or answer with anything but data. `room_check.py` tries to break out. Run it after every change or new Pyodide.
- **Limits:** 10 seconds, 384 MB, 20,000 characters. `time.sleep()` does nothing there. The page exists only while a program runs.
- **Only measured facts.** Whether it ran, what came out and where the file is come from the room and the disk, never from the model. A program that printed nothing or needed typing isn't called a success.
- **Files:** `Documents/Digit's playground`, and a copy on the desktop if the user asks. Files are always new (mode "x"), nothing is replaced, deleted or started.
- **Examples:** `Notebook` (`data/playground.json`) keeps programs that worked. The most similar one and the best example from the user's books go into the next prompt. `documents.find_code()` collects examples while a document is read, only those that really are Python, and keeps their line breaks. A PDF whose letters come out one by one gives none. The model itself doesn't change.

### Tidying a folder

"Tidy my downloads" sorts the loose files in a folder into folders inside it, by type (`GROUPS` in `tidy.py`). The model has no part in this, and there is no tool token for it, so nothing it writes can move a file. Keep these rules when you change it:

- **Plan first.** `make_plan()` only looks. `Tidier` shows the plan, and `carry_out()` runs only if the very next message is a yes. The plan is dropped after any other subject, after something Digit says by itself, and after 10 minutes. "Show all", "leave the pictures" and "only the zip files" show the plan again.
- **Only moves.** Files are never deleted or overwritten: a name that is taken becomes "name (2)". Files that changed after the plan was made stay.
- **Undo.** The moves are written to `tidy_undo.json` before the first file moves. If that fails, nothing moves. "Undo the tidy" puts the latest one back and removes the folders that Digit made, if they are empty. "Undo that" only counts within an hour.
- **Left alone:** folders, links, shortcuts, hidden and empty files, unfinished downloads, parts of split zip files and unknown types. Pictures in the Pictures folder are fine where they are.
- **Refused:** whole drives, network paths, the home folder itself, system and program folders, Digit's own folder, and folders that look like a program or project (`check_folder()`).

File names are shown in the chat, but never spoken, logged or given to the model. The moves run in `TidyWorker`, and closing Digit waits for it.

### Personality

The persona is the text in Settings > Personality, and `persona.DEFAULT_PROMPT` is the original. Normal lines are always sent to the model. A line that starts with words in brackets, such as `[food, eat] You can't eat.`, is a detail that is sent only when the message has one of those words. With every detail in every message, small models recite them all the time.

Spontaneous thoughts sometimes pick one of the details as their topic. Comments about the screen use the normal lines only. A saved persona that is still the old default is replaced with the new one; anything the user wrote is kept.

`lore.py` holds what is true about Digit: its blade, cannon, jets, portals, cloak, battles, Core 01, diary, games and so on. `facts()` picks at most 4 lines that fit a message about Digit ("you", "your"), and `build_messages()` puts them beside the question. Lines about gear need that effect in the character's `effects.json`, so another character doesn't claim a blade. The battle level, voice and online brain come from Digit's current state. So does the number on the robot's chest (`robot_number`, two digits, "05" by default): `NUMBER_STORIES` has what some numbers mean, and any other number is the user's own choice. Plain questions such as "do you have a blade?" get a ready answer from `ready_answers()`, because small models deny their own gear. **When Digit gets something new, add a line to `LORE` and `READY`,** and update `commands.describe_abilities()` and `persona.ABILITIES`. Digit's story (creator, family, origin) is in the persona, where the user can change it.

### Games

`games.py` runs the games without the model, because small models forget rules and cheat. `ChatBubble` keeps a `Games`. `send_message()` asks `answer()` early, for clear moves and requests, and `guess()` last, when nothing else understood the message and it may be a wrong answer to a riddle. So "open calculator" still works during a game. A "yes" starts a game if Digit's last message offered one (`offered_game()`), also when the model wrote that offer. Digit always picks its number or throw before it sees the user's.

To add a riddle, add a line to `RIDDLES`. To add a game, write a class like the others, and add it to `CHAT_GAMES`, `NAMES`, `TITLES` and the diary (`KINDS`, `GAMES`, `WON`, `LOST`). Everything Digit says about its games, also to the chat model, comes from `TITLES`.

A message with a small typo, such as "rok", gets a second try in `guess()`, where `spell()` fixes it with the game's own `words`. "Do you know X?" is answered here too (`KNOWS`, `OTHERS`), because the model claims to know every game. "Let's play then" starts the game that was talked about last (`topic`). In hangman, `Answer.act` names the animation that shows Digit losing power (`DRAIN`). When Digit guesses, it takes likely words from the word list of the speech model.

`hide_and_seek.py` is called on every `animate()` step. While `holds` is true it alone decides where Digit is. While `active` is true Digit starts nothing by itself: no strolls, looks or thoughts. It speaks a hint after one and two minutes, and comes out after three. Characters without a cloak peek out from the side of a screen instead. When Digit seeks, it looks in one or two wrong places first, then goes to the mouse.

### Chess

`chess_match.py` runs the game, `chess_board.py` draws it, and the `chess` package knows the rules. The chat model takes no part; it only gets a line saying who is ahead.

- **Trained brain:** `chess_brains.py` runs Maia-3 (`models/chess/maia3-5m.fp32.onnx`) with ONNX Runtime on the processor. It predicts what a person with a given rating would play. `LEVELS` has the ratings, and how freely it picks among likely moves. Against Stockfish 16 limited to a rating, Casual scored about as well as 1320, Strong as 1500 to 1900 and Master as 2200 (18 games each, so roughly).
- **Digit's own brain:** `chess_core.py` starts out knowing only the rules. A small network guesses who wins, and `OwnBrain` looks up to four moves ahead with it. It learns from games against itself (many start with missing pieces, because those end in checkmate more often), and from the finished games against the user. Its level comes from test games against the trained brain, which is weakened with random moves below 600; 100 means random moves. Everything it knows is in `chess_core/`: delete that folder to start over. `NAME` in `core.py` is what the user sees.
- **Practice:** `chess_training.py` starts `chess_core.py` as a separate, low-priority process, and closes its input to stop it. `waits_for()` has the conditions: 3 minutes without input, charger in, no full-screen program and enough free memory. `chess_learning` in the config turns it off.
- **Another brain:** give it `choose(board)`, which returns a legal move, and add it to `make()` and `choices()`. It runs in a `Thinker` thread, so it may take a moment.
- **Reactions:** the trained brain also says who is ahead. A big change after the user's move is a blunder or a good move. `remark()` keeps Digit from talking after every move.
- **During a game** `active` is true, and Digit starts nothing else. `stay_beside()` walks it back to the board. After 20 minutes without a move, or with the board closed or minimized, it is free again.
- **Moving pieces:** a character with "scan" in its `effects.json` points its beam at the board while the piece glows and floats. Others just move it.
- **Saved:** the unfinished game in `chess_game.json` after every move, finished ones in `chess_games.pgn`.

### Jokes and comebacks

Small models tell rambling jokes and don't mind being called a toaster. So `banter.py` answers these messages without the model: asking for a joke ("tell me a joke", "a joke about cats", then "another one"), teasing Digit ("you toaster", "you're useless"), "shut up", "what's your name", and requests that Digit can't do, such as deleting files or fixing the computer. Only clear cases count: "I'm useless" or "my toaster is broken" go to the model.

- Each line comes with its emotion. A line is repeated only after all the others in its list were used, also across restarts (`used_jokes` in `pet_state.json`).
- C-3PO moments (robot only): made-up exact odds before a Strong or Master chess game or a boss, and "We're doomed!" when it goes badly, at most every 2 hours (`Banter.panic()`). Other games can call it with a key of `ODDS` or "doomed". Never use the odds for a real question. "Which languages do you speak?" gets the six million joke and then the truth (`Banter.droid()`).
- Blaming Digit ("you broke it") gets "I did not murder him!" from the film I, Robot, at most every 12 hours, followed by what really happened (`Banter.blamed()`). "Do the I, Robot thing" always works.
- Comebacks are used only if the personality text contains the word "robot", because they are written for one. Jokes always work.
- To add a joke or comeback, add a line to `JOKES` or `COMEBACKS`.

### Movie moments

`movies.py` plays short moments from films: Iron Man, the Iron Giant, HAL 9000, the Terminator, R2-D2, Back to the Future, the Matrix, WALL-E and Marvin. Only for a character that lists them under `movies` in its `effects.json`.

- **Rare:** they happen by chance during something Digit does anyway, such as a flight, a teleport or a long thought. `RARE` has the chance and the rest for each. `Banter.rare()` keeps surprises of all kinds half an hour apart, so use it for new ones too. What the user asks for (`movies.MOVES`) always works and doesn't count.
- **Never in the way:** none during focus time, hide-and-seek or a full-screen program, and none that talk while Digit is muted or an app uses the microphone. **Settings > Play** turns the surprises off. After HAL's "I can't do that", Digit laughs and closes. Closing from the menu, by Windows or by Settings never waits for a joke.
- **Scripts:** a moment is a generator that `step()` moves on with every step of Digit. Picking Digit up or sleep ends it, and its `finally` cleans up. `is_active` keeps other activities away.
- **Beeps:** "talk like R2" makes `main.speak()` use `Beeps` until "talk normally", the menu or the next start. The words are always in the chat. `speak(text, words=True)` uses the voice anyway, for things that make no sense in beeps.
- **When Digit is busy:** `wait_for()` says why and remembers the moment, and `catch_up()` does it once Digit is free. Never answer only "I can't".
- **Suiting up:** "suit up" (to stay, `suiting`) and "do Iron Man" (until it is over, `arrive_in_style()`) begin with the sound "hero": bass drum and one low guitar note, made from scratch in `digit-robot/source/sounds.py`. It waits until Digit has finished its line, and the colors change `SUIT_AFTER` seconds into it. Without sound they change at once. Then comes "I am Iron Man." (`i_am_iron_man.wav`, made by `ironline.py` from the Bolt voice, not an imitation of the singer). `say(sound=...)` plays such a line as loud as the voice, and tells the microphone about it. Keep it to that one note: the song itself belongs to others.
- **Iron Man:** `lands()` can turn any landing after a high flight into the hero's. In the hero colors these surprises are more likely (`HERO_CHANCE`). `DesktopPet.dress()` lets that set run over the body piece by piece whenever Digit changes into it, also in the Settings preview (`assets/web-src/suit.js`).
- **On the body:** `VrmBody.set_movie()` switches red eyes and green code (`assets/web-src/movies.js`). The face gets its chosen color back by itself.

### Digit's plant

`plant.py` and `plant_life.py`. Digit finds a seedling once, as in WALL-E, gives it a name, wears it for about an hour and then keeps it in its room. There is only ever this one. Only for a character with `plant` under `movies` in its `effects.json`. **Settings > Play** shows how it is, and can put it away. `plant_life.py` has no Qt, so it can be simulated alone.

- **Life** is the plant: water, light, food, the size of its pot, health and growth. `signs()` is all that anybody can see of that, and `look()` how to draw it. It flowers after about 11 healthy days. Little signs above it show the user what it misses.
- **Gardener** is what Digit knows about plants. It starts with nothing. For every sign (such as hanging leaves) it tries an amount, looks again a few hours later and remembers how that went. What the user does, or tells it to do, counts as an example, but only as much as those examples worked before. It never sees the numbers in `Life`, so keep it that way: what it says it learned, it really learned. How often it looks after the plant is learned too. This stays for as long as the user doesn't delete it in **Settings > Core 01 > Plant**.
- **The lamp in its chest** (`lamp.py`, `assets/web-src/lamp.js`) is the plant's only real light. It costs energy, and a tired Digit can't use it. A sick plant recovers 2.5 times faster with enough light. The lamp is a part of the robot: anything can use `pet.lamp.turn(True, "a word for itself")`.
- **Fair:** while Digit can't care for the plant (closed, asleep, focus time, a game, full screen, another character), it only rests and can't get worse. And it can't die before the user was there for `WARNS_FOR` hours in which it was clearly ill. Digit also says that it's worried. In a simulation of half a year with 9 hours a day, it never died with Digit alone or with a good helper, in 1 of 10 runs with someone who floods it every other day, and always with someone who floods it twice a day or a Digit that never gets any sleep. Run that again after changing a number.
- **Death is final,** except for the Dewdrop of Dawn from a dungeon in Desktop Quest. The game calls `can_take_dewdrop()`, `misses_one()` and `take_dewdrop()`. The plant comes back small and weak, with its name. Digit keeps what it learned.
- **The user helps** with a click (one splash) or a right click (a menu), on the floor and in the room. The room lets clicks through, so a `Spot`, an unseen window right behind it, takes them.
- **Room:** `pet.lair.plant_spot()` gives the place, if the room is open. The room draws the plant itself with `plant.draw_at_home()`, and repaints on `plant.changed`. Without a room, Digit fetches it through a portal.
- **Scripts:** as in `movies.py`. If a trip is interrupted, Digit takes the plant home a few seconds later.
- **Pictures:** `plant.paint()` and `assets/web-src/plant.js` draw the same plant from `Life.look()`, so change both.

### Emotions

Every reply has one of six emotions: `neutral`, `happy`, `sad`, `angry`, `surprised` or `relaxed`, the same names VRM characters use. If the model doesn't name one, `emotions.find_emotion()` looks for an action such as `*giggles*` or an emoji.

The default model is `bonsai-2:4b` (`first_setup.MODEL`), for chat and vision. It won a test on a laptop with 4 GB of video memory (December 2026). It calls almost everything "sad", so `AIBrain.ask()` keeps that only if `emotions.is_really_sad()` finds a reason in the reply or in the user's last messages.

`emotions.py` doesn't know how Digit is drawn. The 3D character shows all six while Digit talks, and acts out `*waves*`, `*dances*`, `*nods*`, `*shrugs*` and `*cheers*` if it has that movement. For the sprites, `DesktopPet.EMOTION_SPRITES` picks the image. There are no angry or surprised sprites, so angry uses the speaking face and surprised uses the excited one.

The voice skips actions, emoji and formatting. Emphasis such as "I'm *so* happy" is read without the asterisks. The chat bubble shows both in italics.

### Tools

The model acts by writing tokens in its reply, which `DesktopPet.execute_command()` carries out. `persona.may_run()` first drops tokens that don't fit what the user just said:

| Token | Action |
| --- | --- |
| `{{MEDIA_PLAY_PAUSE}}`, `{{MEDIA_NEXT}}`, `{{MEDIA_PREV}}` | Control playback |
| `{{MEDIA_VOL_UP}}`, `{{MEDIA_VOL_DOWN}}` | Change volume |
| `{{OPEN_APP: name}}`, `{{CLOSE_APP: name}}` | Open or close a program |
| `{{SEARCH: query}}` | Open a Google search in the browser. Only from "google X", never from the model |
| `{{WEATHER: location}}` | Fetch the weather from wttr.in |
| `{{REMIND: seconds text}}` | Set a reminder, kept in `planner.json` |
| `{{GO_TO_SLEEP}}` | Go to sleep |

Digit only opens and closes apps listed in Trusted Apps. The model is told their names, and any other name gets a message pointing to Settings > Apps. `app_control.py` looks up the command and starts it without a shell, so text from the model is never run and shell features such as `|` or `&&` don't work in Trusted Apps. The command `default browser` stands for whichever browser Windows opens links in, and websites always open there. `upgrade_apps()` adds that browser's own name, such as Floorp, and the names in `NEW_APPS` to a saved list once (`apps_added` in `config.json`).

Closing matches the exact process name and asks the app to quit, so it can still offer to save work:

- **Windows:** closes all of the app's windows, like clicking X on each. For `files`, that is every open folder window. Apps that keep running in the tray, such as Discord, stay there.
- **Linux/Mac:** sends the app's processes a normal quit signal (SIGTERM).

Digit won't close a program it is running inside, such as its own terminal. If an app's process name differs from its command, add it to `PROCESS_NAMES`.

The starting list depends on the system. On Windows, Linux defaults left over in an existing `config.json` are replaced with the Windows ones.

## Senses and voice

- **Typing:** the user was promised that Digit never knows what they type, so never add a keyboard hook, a key listener or raw keyboard input. `typing_sense.py` asks Windows only when the last input was (`GetLastInputInfo`), and registers for raw input from the mouse, touchpad, touchscreen and pen but not the keyboard. Input that came from none of those was the keyboard. `TypingWatch` turns these moments into "started", "fast", "stopped" and "finished", and learns the user's normal speed. Nothing is saved or logged. Windows only.
- **Reacting to typing:** `live()` asks `TypingReactions.choose()` first, and `typing_weights()` in `mind.py` decides. Mostly Digit does nothing. `good_spot()` keeps it beside the window or in a corner, away from the text cursor, and it doesn't fly or stroll before the window meanwhile. It never speaks for this. It pauses in the chat, in games and full-screen programs. `type.vrma` belongs to the robot; `typeAlong()` plays it at the user's speed and holds the hands still when they pause. `notice_typing` in the config turns it all off.
- **Hotkey:** on Windows, `RegisterHotKey` reports only Ctrl+Shift+L, and other programs don't get that shortcut while Digit runs. On Linux and Mac, pynput listens for it and does see every key.
- **Vision:** `VisionBrain` saves a screenshot of one screen: the one you name ("what's on the TV"), or else the one with the mouse. It saves that to `vision_cache.png` and asks the vision model what is on it, if that is interesting, and for a remark. Digit only talks if it is interesting. Asked something like "what do you see?" (`commands.asks_to_look()`), it looks right away and answers. Answers from the screen never run tools.
- **Sense of self:** the vision model is told what Digit looks like and where it stands in the picture, so it knows that is itself. `DesktopPet.describe_look()` picks the description for the robot, another 3D character or the sprites (`ROBOT_LOOK`, `CUSTOM_LOOK` and `SPRITE_LOOK` in `persona.py`). In chat, it is added when the message may be about Digit.
- **No remarks in the middle of a chat:** `DesktopPet.is_conversing()` stops looks and thoughts for 2 minutes after the user's last message, also with the chat window closed. Such remarks are marked `"remark": True` in the chat history.
- **Unkept promises:** replies of the chat model are marked `"model": True`. `honesty.caught()` answers "did you make it?" with "No, I didn't" if the last one was a promise, because only commands really do something. A command that does something answers with its own reply, which has no mark.
- **Icons and windows:** the vision model took a desktop icon for an open window. `desktop_icons.window_titles()` tells it what is really open on that screen, and `persona.without_wrong_windows()` corrects the remark. The titles go only to the local model and are never saved or logged. Icon names are still never read.
- **Digit's own name:** small models call the user "Digit". `persona.not_to_itself()` takes that out of every reply and screen remark, or puts the user's name there. New code that shows a model's words must use it too.
- **Hearing:** `AudioListener` records up to 10 seconds, and `hearing.py` turns that into text with Whisper (`base.en`, through faster-whisper) from the `models/speech` folder. The audio stays in memory: it is not saved or sent anywhere, and there is no online fallback. A voice filter skips noise first. It runs on the processor, because the graphics memory is for the chat model. The model loads when Digit starts listening, and is dropped after 5 minutes without use. If it or its package is missing, Digit says so in the chat and stops Open Mic.
- **Wake word:** `WakeEars` in `wake.py` keeps the microphone open and gives the sound to a small keyword model (sherpa-onnx, `models/wake/`) that takes any English phrase as text. **The promise:** nothing said before the wake word is kept, saved, logged, learned or shown, and no sound leaves the computer. Only the last 2 seconds or so are in memory. When the model finds the phrase, Digit looks up, records until the user stops talking, and `hearing.py` turns it into text. `after_phrase()` drops everything up to the wake word. If the text doesn't have it, it was a mix-up: Digit goes back to waiting, and the text is not logged. What follows goes the same way as after Listen.
- **When the wake word rests:** while Digit talks or already listens (`covers_wake_word()`), in Open Mic, and when nobody has used the computer for 30 minutes (10 on battery) and nothing plays, because an open microphone can keep Windows from going to sleep. `music_sense.is_recording()` leaves out Digit's own process, so this microphone doesn't count as a call. `wake.py` imports onnxruntime before sherpa_onnx: both bring an `onnxruntime.dll`, and the older one must not come first. The setting is off by default.
- **Open Mic:** listens again and again, except while Digit is asleep, speaking or waiting for a model. If it hears Digit's own words, it ignores them (`is_own_voice()`).
- **Voice:** Piper turns text into speech locally, through RealtimeTTS, using the files in `models/voice/`. If they are missing, Digit is silent. `voice.py` lists the voices (`VOICES`); Settings shows the ones whose files are there. `DigitVoice` changes what Piper makes: `change()` raises the pitch and adds the metallic tone, and always gives 22050 samples a second, because the sound stream can't switch. For speed and pitch, Piper gets a temporary copy of the voice's config file with a different `length_scale`. Piper 2023.11.14 can't read the newer voices ("Phonemes must be one codepoint"), so try a voice before adding it.
- **Sounds:** belong to one character, like its effects: the `.wav` files in the `sounds` folder next to its `.vrm`. Without that folder it makes none. Call `pet.sounds.play("shot")` for a sound, or `hold("jets", 0.6)` for one that goes on until `hold("jets", 0)`. A name without a file is ignored, so no check is needed. Animations that have a sound are listed in `MOVES`. Call them only in the window's thread. Qt plays them, not PyAudio, whose streams the voice and the microphone open in threads of their own.
- **When Digit is quiet:** no sounds during a full-screen program or while the user talks after pressing Listen, and quieter ones while Digit talks. Open Mic listens all the time, so there the voice filter of `hearing.py` skips them. Mute (menu, Settings or "mute") turns off the voice too.
- **Making sounds:** `digit-robot/source/sounds.py`, kept outside this folder, makes all of the robot's sounds from scratch, so they can be shared freely. `LOUD` sets how loud they are next to each other.

### Desktop Quest

A turn-based role-playing game on a grid over the desktop. No model takes part. `Quest.open()` in `quest.py` shows the board over the screen with the most icons.

- **Promises to the user:** nothing real is ever opened, moved or changed. The board is a window over the desktop, so Esc (`leave()`) puts everything back at once, also after a crash. Names of icons are read only after the user chose "Real names: yes" on the first page, and a folder only when the user walks in (`look_into()`: names, sizes and folders, never contents). They stay in `quest.json` and on the board. Digit's speech, the chat, the diary, the log file and the model never get one, and the board hides them while a photo is taken.
- **Events:** each method of `Game` changes the game at once and returns events (dicts with a `kind`), which the board shows one after the other. Everything done in a fight goes through `game.after(...)`, which also ends the fight. `enter` and `down` on a card need files, so `quest.py` does them.
- **Land:** `shape_land()` puts a landscape around the icons. The same desktop gives the same land, and `game.land_seed` keeps it when an icon comes or goes. Every place must stay reachable: `build_roads()` makes bridges and passes, and `spread_places()` moves icons that stand too close together. Forest costs two steps, water and mountains block, mountains also block the view.
- **Grid:** it is only drawn while the user chooses a move or a target (`draw_reach()`), never otherwise.
- **Light and sight:** `Dungeon.look(party)` decides what the party sees (`sight`) and has seen (`seen`). Call it after anyone moves, falls, gets up or changes a light. Monsters outside of `sight` are never drawn, named or targeted, and are called "Something in the dark". The tiles next to someone always show, so nobody gets stuck. Classes and items with `eyes` see in the dark; lights are in `quest_land.LIGHTS`.
- **Dice:** every roll is a `Roll` with all its parts, and is shown and logged. Never change a result behind the user's back.
- **Combos:** a skill leaves a trace on a monster (`TRACES`), and the next skill that fits sets off a combo (`COMBOS`), with more damage if a friend left the trace. A new skill joins in through its `look`.
- **Rules from the SRD:** people, spells, items, monsters and conditions in `quest_srd.py` come from the System Reference Document 5.2.1 (CC-BY-4.0). `CREDIT` must stay word for word in the file, on the first page and in README.md. Take nothing from other books, use no names from them, and never write "D&D" in the game.
- **Advantage:** `Fight.edges(unit, target, skill)` returns the reasons for and against. Two dice are thrown when only one side has any, and the roll shows both dice and the reason. Weaknesses are found out by trying (`totals["lore"]`). Whoever leaves an enemy's side gets a parting attack (`partings()`), once a round from each enemy.
- **Story:** a scene is an entry in `quest_story.SCENES`: `title`, `text`, `who` (the picture) and `options`, each (label, next scene or `tale_...` method, what the choice is about, the answer). Texts can use `{hero}`, `{digit}`, `{tag}` and `{number}`. `game.tale` keeps where the story is (`at`) and all answers (`picked`). `goal()` gives the line in the panel and the tile for the arrow. A defeat changes how the story goes on, but never blocks it. After the opening, `tale["part"]` counts the cleared dungeons and `tale["told"]` the scenes that come only once. In the Recycle Bin (`is_solemn`) Digit makes no remarks, and nothing of the story touches the real Digit's mood. 01 to 04 were replaced; nobody in the story hurts themselves, and that must stay so.
- **Gear:** found items go into `game.pack`. Only `Pack.change()` puts something into a slot, and what was there goes into the bag. `numbers()` lists what a hero is worth, and `changes()` compares it before and after, so the window never works out rules itself. In a fight only a weapon can be changed, as the action.
- **Hidden things:** a trap or hidden door has `hidden` set until someone's Perception finds it (`look_out()`). Nothing hidden may be drawn or shown in a tip. The way to the boss never needs a hidden door.
- **Campaigns:** a folder with `.toml` or `.json` files, in `campaigns/` (ours) or `data/campaigns/` (the user's, never touch them). `FIELDS` in `quest_campaign.py` is the one list of what a file can say; a new field goes there, into `quest_teller.py` and into `campaigns/README.md`. Files are only data: nothing in them is ever run, and pictures come only from the campaign's own folder. Every mistake becomes a sentence with the file and the entry, and a broken campaign can't be picked. The save holds the folder's name and what happened, never the texts, and the texts never go to a model, the diary or the online brain. `quest_rules.py` and `quest_teller.py` must not import `quest_campaign.py`.
- **Following:** `follow()` keeps the party close, the nearest first, and `close_up()` brings everyone near before a fight.
- **Dewdrop of Dawn:** the only thing that revives Digit's plant. `see_plant()` in `quest.py` tells the game whether it is needed (`game.wish`), `find_dew()` gives it for a boss with 20, 50 and then 100 percent. The count is in `totals`, so a new hero goes on counting.
- **To add things:** classes and skills in `KINDS`, people, spells and items in `quest_srd.py`, monsters in `BEASTS`, what lives in which file in `FILES`, places in `kind_of_place()` and `visit()`. New looks need a color in `quest_art.LOOKS`.
- **Saved:** `quest.json`, about two seconds after anything happens: position, monsters, the open card, a fight in the middle of a turn, dungeons that aren't finished (`unfinished`), the party, records and the log. A new field needs a default in `Game.load()`. Texts of the story are not in it.
- **Digit:** it stands at the bottom of the board's side, plays its own figure (`play_member()`), and fires its real cannon when it can. `plays_chess()` is also true while the board is in use, so it starts nothing else by itself.

## Files Digit creates

`data/core_memory/` holds what Core 01 learned: `core.json`, which can be read, and the trained networks in `taste.npz`.

All of these are in `data/`:

| File | Contents |
| --- | --- |
| `config.json` | Settings |
| `pet_state.json` | Mood, saved every 5 minutes and on exit |
| `chess_core/` | What Digit's own chess brain has learned |
| `quest.json` | Desktop Quest: the party, the fight and dungeon that are going on, and all records |
| `quest_heroes.json` | Desktop Quest: heroes who wait because a new game was started |
| `campaigns/` | Desktop Quest: campaigns the user made or got from others |
| `chess_game.json`, `chess_games.pgn` | The chess game that isn't over, and all finished ones |
| `memory_db/` | Long-term memory of your chats |
| `system_history.csv` | System stats, filled only when logging is on |
| `vision_cache.png` | The latest screenshot |
| `planner.json` | The to-do list, reminders, and how long you focused each day |
| `tidy_undo.json` | Which files the last 10 tidies moved, for undo |
| `tricks.json` | The tricks the user taught |
| `lair.json` | What is in Digit's lair, and where |

## Known gaps

- **Older VRM 0.x characters are untested.** They should load, but only VRM 1.0 files were tried.
- **Low energy doesn't send Digit to sleep.** It only changes how Digit talks.
- **Scanned PDFs can't be read.** They are only pictures of pages. Old `.doc` files can't either.
- **Small models rarely use tools.** They may say they did something without doing it. Only the phrases in `commands.py` are reliable.
- **Closing apps on Mac is limited.** It only works when the command is the program itself, not `open -a Name`.
