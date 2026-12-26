"""Builds Digit-Setup.exe, on Linux or in WSL.

    sudo apt install nsis unzip
    python3 build.py --app ../digit.ai-main --out Digit-Setup.exe

The version comes from digit/version.py. Beside the installer it also makes Digit-Update-....exe, a small one for people
who already have Digit with the same Python, packages and models. See "Updates" in GEMINI.md.

Needs uv (https://docs.astral.sh/uv). Downloads are kept in --work, so a second build is quicker.
Only files that belong to Digit go in. The build stops if Digit's folder has something that is on none of the
lists below, if a package is missing, or if the uninstaller doesn't know a personal file.
--check does everything except packing, in about a minute.
"""
import argparse
import ast
import compileall
import hashlib
import py_compile
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PYTHON = "cpython-3.13-windows-x86_64-none"

APP_FOLDERS = ["digit", "assets", "campaigns", "characters/animations", "characters/digit", "characters/tank"]
APP_FILES = ["main.py", "LICENSE", "README.md", "GEMINI.md", "requirements.txt", "digit.ico"]
IGNORED = {"installer", "tools", "docs", "__pycache__", ".venv", ".git", ".gitignore", ".gitattributes"} # In Digit's folder, but not for users
ADDED = {"models"} # From DOWNLOADS, not from Digit's folder
# All that Digit writes while it runs. The uninstaller (digit.nsi) deletes it too, if the user wants that
PERSONAL = {"data"}
# What the first test build wrote beside the program. Digit moves these into data when it starts (paths.py)
OLD_PERSONAL = {"config.json", "pet_state.json", "memory_db", "tidy_undo.json", "system_history.csv", "vision_cache.png"}
# Parts of Qt that Digit doesn't use
QT_UNUSED = ["Qt6/qml", "Qt6/bin/Qt6Quick3D*", "Qt6/bin/Qt6QuickControls2*", "Qt6/bin/Qt6QuickDialogs2*",
             "Qt6/bin/Qt6QuickTemplates2*", "Qt6/bin/Qt6QuickNativeStyle*", "Qt6/bin/Qt6LabsStyleKit*",
             "Qt6/bin/Qt6Designer*", "Qt6/bin/Qt6Help*", "Qt6/bin/Qt6Bluetooth*", "Qt6/bin/Qt6RemoteObjects*",
             "Qt6/bin/Qt6SpatialAudio*", "Qt6/bin/Qt6ShaderTools*",
             # Its other way to play sounds; sounds.py uses the Windows one
             "Qt6/bin/av*.dll", "Qt6/bin/sw*.dll", "Qt6/plugins/multimedia/ffmpeg*",
             "Qt6/plugins/assetimporters",
             "Qt6/plugins/sceneparsers", "Qt6/plugins/geometryloaders", "Qt6/plugins/renderers", "Qt6/plugins/qmlls",
             "Qt6/resources/*.debug.*", "QtQuick3D*", "QtDesigner*", "QtHelp*", "QtBluetooth*",
             "QtRemoteObjects*", "QtSpatialAudio*"]

PIPER = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip"
VOICES = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/"
SPEECH = "https://huggingface.co/Systran/faster-whisper-base.en/resolve/main/"
WAKE = "https://huggingface.co/mobilebytesensei/sherpa-onnx-kws-zipformer-gigaspeech-3.3M/resolve/main/"
PUNKT = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/punkt_tab.zip"
CHESS = "https://huggingface.co/bqrio/maia3-onnx/resolve/main/"
DOWNLOADS = {
    "maia3-5m.fp32.onnx": (CHESS + "maia3-5m.fp32.onnx", "02944645ab2454f628aa814887e5d4bdcd1b4f58b1aed6cfdbd1bbfbc55b7e4a"),
    "piper.zip": (PIPER, "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea"),
    "en_US-bryce-medium.onnx": (VOICES + "bryce/medium/en_US-bryce-medium.onnx", "dc9caa6c313199ffb5ac698b6e542fa6cba388aeaf2731e25262e33b9810aef1"),
    "en_US-bryce-medium.onnx.json": (VOICES + "bryce/medium/en_US-bryce-medium.onnx.json", "7ceb1bc4af6d4e41b6d1edbb86c67e91e01eaa71f66db4cd0ae92ac704d415be"),
    "en_US-kristin-medium.onnx": (VOICES + "kristin/medium/en_US-kristin-medium.onnx", "5849957f929cbf720c258f8458692d6103fff2f0e3d3b19c8259474bb06a18d4"),
    "en_US-kristin-medium.onnx.json": (VOICES + "kristin/medium/en_US-kristin-medium.onnx.json", "5681426d4aead22195de70531eeeeddb46493cfaffc5764b2ea3db73428b651c"),
    # What hearing.py needs
    "speech/model.bin": (SPEECH + "model.bin", "2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef"),
    "speech/config.json": (SPEECH + "config.json", "f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb"),
    "speech/tokenizer.json": (SPEECH + "tokenizer.json",
                              "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df"),
    "speech/vocabulary.txt": (SPEECH + "vocabulary.txt",
                              "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf"),
    # What wake.py needs
    "wake/encoder.onnx": (WAKE + "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx", "1e721676515bcd42a186979733981213c66c80db680e1cc582dfedf3be76e678"),
    "wake/decoder.onnx": (WAKE + "decoder-epoch-12-avg-2-chunk-16-left-64.onnx", "f61ebd3eed3773a44d088d53dfae92dbb6aec4839f4dcaee2d402414741663a3"),
    "wake/joiner.onnx": (WAKE + "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx", "eae9da0c7e1e6c6a3f4cc42d167899c388f6c6701b94cb96320e4f55df79624c"),
    "wake/tokens.txt": (WAKE + "tokens.txt", "fd2ded4050a55d2b1578870ba8697d02371980217806b7558bd0a5cc60f3ba53"),
    "wake/bpe.model": (WAKE + "bpe.model", "c8a2a0129c4ab8e463164c142f82d25649661b122c8cd0b7aab5c9e80b90ad24"),
    "punkt_tab.zip": (PUNKT, "e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106"),
}


def download(name, work):
    url, wanted = DOWNLOADS[name]
    path = work / name
    if not path.exists():
        print("Downloading", name)
        path.parent.mkdir(exist_ok=True)
        part = path.with_suffix(".part")
        with urllib.request.urlopen(url) as answer, open(part, "wb") as file:
            shutil.copyfileobj(answer, file)
        part.rename(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != wanted:
        raise SystemExit(f"{path} isn't the file this build was made with. Delete it and try again.")
    return path


def add_python(stage, work):
    subprocess.run(["uv", "python", "install", PYTHON, "--install-dir", str(work / "python")], check=True)
    source = max((work / "python").glob("cpython-3.13.*-windows-x86_64-none"))
    python = stage / "python"
    shutil.copytree(source, python, ignore_dangling_symlinks=True, ignore=shutil.ignore_patterns(
        "include", "libs", "Scripts", "BUILD", "pip", "pip-*", "ensurepip", "idlelib", "test", "__pycache__", "*.pdb"))
    (python / "Lib/EXTERNALLY-MANAGED").unlink(missing_ok=True)

    packages = python / "Lib/site-packages"
    subprocess.run(["uv", "pip", "install", "--quiet", "--target", str(packages), "--link-mode", "copy",
                    "--python-platform", "x86_64-pc-windows-msvc", "--python-version", "3.13",
                    "-r", str(HERE / "python-packages.txt")], check=True)
    # chromadb only uses kubernetes to run as a server on many machines
    shutil.rmtree(packages / "kubernetes")
    shutil.rmtree(packages / "bin", ignore_errors=True)
    # Another speech recognizer's model
    shutil.rmtree(packages / "speech_recognition/pocketsphinx-data")
    for pattern in QT_UNUSED:
        for path in (packages / "PyQt6").glob(pattern):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    # Unlike a developer's computer, many have no Visual C++ files
    for dll in (packages / "PyQt6/Qt6/bin").glob("msvcp140*.dll"):
        shutil.copy2(dll, python)
    # Keeps any other Python on the computer out of this one
    shutil.copy2(HERE / "python313._pth", python)

    data = python / "nltk_data/tokenizers"
    with zipfile.ZipFile(download("punkt_tab.zip", work)) as file:
        file.extractall(data)
    for folder in (data / "punkt_tab").iterdir():
        if folder.is_dir() and folder.name != "english":
            shutil.rmtree(folder)

    print("Compiling Python files")
    if sys.version_info[:2] != (3, 13):
        raise SystemExit("Run this with Python 3.13, so that the compiled files fit.")
    compileall.compile_dir(python / "Lib", quiet=2, workers=0, stripdir=str(stage),
                           invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)


def add_voice(stage, work):
    folder = stage / "models/voice"
    with zipfile.ZipFile(download("piper.zip", work)) as file:
        file.extractall(folder)
    for name in DOWNLOADS: # voice.py lists only the voices it finds
        if name.startswith("en_US-"): shutil.copy2(download(name, work), folder)
    for name in ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        shutil.copy2(stage / "python" / name, folder / "piper")


def add_speech(stage, work):
    for kind in ("speech", "wake"):
        folder = stage / "models" / kind
        folder.mkdir(parents=True)
        for name in DOWNLOADS:
            if name.startswith(f"{kind}/"):
                shutil.copy2(download(name, work), folder)


def add_chess(stage, work):
    folder = stage / "models/chess"
    folder.mkdir(parents=True)
    shutil.copy2(download("maia3-5m.fp32.onnx", work), folder)


def add_app(stage, app):
    for name in APP_FILES:
        shutil.copy2(app / name, stage)
    for name in APP_FOLDERS:
        shutil.copytree(app / name, stage / name, ignore=shutil.ignore_patterns("*Zone.Identifier", "__pycache__"))
    shutil.copy2(HERE / "THIRD-PARTY.txt", stage)
    (stage / "setup.pending").write_text("Digit removes this file once its AI model is ready.\n")


def runtime_code(work):
    """Changes when Python, a package, a model or the way they are trimmed changes. updates.py compares it."""
    source = max((work / "python").glob("cpython-3.13.*-windows-x86_64-none")).name
    parts = [source, (HERE / "python-packages.txt").read_text(), (HERE / "python313._pth").read_text(), repr(sorted(DOWNLOADS.items())), repr(QT_UNUSED)]
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:12]


def pack(stage, out, version, fast, *defines):
    kilobytes = sum(p.stat().st_size for p in stage.rglob("*") if p.is_file()) // 1024
    print(f"Packing {kilobytes // 1024} MB")
    subprocess.run(["makensis", "-V2", f"-DSTAGE={stage}", f"-DOUT={out.resolve()}", f"-DVERSION={version}", f"-DSIZE={kilobytes}",
                    *(["-DFAST"] if fast else []), *defines, str(HERE / "digit.nsi")], check=True)
    print(f"{out}: {out.stat().st_size / 1e6:.0f} MB")


def check(stage, app):
    problems = [f"{name} is personal, and must not go in the installer" for name in PERSONAL | OLD_PERSONAL if (stage / name).exists()]

    known = PERSONAL | OLD_PERSONAL | IGNORED | ADDED | set(APP_FILES) | {name.split("/")[0] for name in APP_FOLDERS}
    problems += [f"{path.name} in Digit's folder is on none of the lists in build.py" for path in app.iterdir()
                 if path.name not in known]
    shipped = {path.split("/")[1] for path in APP_FOLDERS if "/" in path}
    problems += [f"characters/{path.name} isn't in APP_FOLDERS" for path in (app / "characters").iterdir()
                 if path.name not in shipped]

    uninstaller = (HERE / "digit.nsi").read_text(encoding="utf-8").partition('Section "Uninstall"')[2]
    problems += [f"The uninstaller in digit.nsi leaves {name} behind" for name in PERSONAL | OLD_PERSONAL
                 if f"$INSTDIR\\{name}\"" not in uninstaller]

    packages = stage / "python/Lib/site-packages"
    for path in [stage / "main.py", *sorted((stage / "digit").glob("*.py"))]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [f"PyQt6.{alias.name}" for alias in node.names] if node.module == "PyQt6" else [node.module]
            for name in names:
                first, *rest = name.split(".")
                where = packages / "PyQt6" / f"{rest[0]}.pyd" if first == "PyQt6" and rest else None
                if first in sys.stdlib_module_names or (stage / "digit" / f"{first}.py").exists():
                    continue
                if not (where.exists() if where else any(packages.glob(f"{first}.*")) or (packages / first).exists()):
                    print(f"Look at {path.name}:{node.lineno}: {name} isn't in the installer")
                    if where or not _optional(path, node): # Qt parts are only missing because QT_UNUSED has them
                        problems.append(f"{path.name} needs {name}: see python-packages.txt and QT_UNUSED")
    if problems:
        raise SystemExit("The installer isn't ready:\n- " + "\n- ".join(sorted(set(problems))))

    longest = max(len(str(p.relative_to(stage))) for p in stage.rglob("*"))
    print(f"Longest path inside Digit's folder: {longest} characters (Windows allows about 259 in total)")


def _optional(path, node):
    """Whether this import is inside a try, so Digit can do without it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return any(isinstance(block, ast.Try) and block.lineno < node.lineno <= block.handlers[0].lineno
               for block in ast.walk(tree) if isinstance(block, ast.Try) and block.handlers)


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--app", type=Path, required=True, help="Digit's folder")
    options.add_argument("--out", type=Path, required=True, help="the installer to write")
    options.add_argument("--work", type=Path, default=Path("/tmp/digit-installer"), help="for downloads and copies")
    options.add_argument("--version", help="for tests: another one than in digit/version.py")
    options.add_argument("--only-update", action="store_true", help="only the small Digit-Update-....exe, in a minute")
    options.add_argument("--fast", action="store_true", help="much quicker to build, for tests, but a bigger file")
    options.add_argument("--check", action="store_true", help="only see whether everything is ready for a build")
    choice = options.parse_args()

    choice.work.mkdir(parents=True, exist_ok=True)
    stage = choice.work / "stage"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir()
    add_python(stage, choice.work)
    add_voice(stage, choice.work)
    add_speech(stage, choice.work)
    add_chess(stage, choice.work)
    add_app(stage, choice.app.resolve())
    if choice.version:
        (stage / "digit/version.py").write_text(f'VERSION = "{choice.version}"\n')
    version = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"', (stage / "digit/version.py").read_text(encoding="utf-8"), re.MULTILINE)[1]
    runtime = runtime_code(choice.work)
    (stage / "python/runtime.txt").write_text(runtime)
    check(stage, choice.app.resolve())
    print(f"Version {version}, runtime {runtime}")
    if choice.check:
        print("Ready to build.")
        return

    small = choice.work / "small"
    shutil.rmtree(small, ignore_errors=True)
    shutil.copytree(stage, small, ignore=lambda folder, names: ["python", "models", "setup.pending"] if Path(folder) == stage else [])
    pack(small, choice.out.with_name(f"Digit-Update-{runtime}.exe"), version, choice.fast, f"-DRUNTIME={runtime}")
    if not choice.only_update:
        pack(stage, choice.out, version, choice.fast)


if __name__ == "__main__":
    main()
