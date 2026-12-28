"""Settings shared by all modules, and the errors for things that are missing.

Every setting is looked up in this order: environment variable, paperstage.toml in the current folder, paperstage.toml in
the folder of the script that is started, paperstage.toml in the package's repository, default.

    paperstage.toml   variable             default
    sounds            PAPERSTAGE_SOUNDS    sounds/ in the current folder; the recordings listed in SOUNDS.md
    ffmpeg            FFMPEG               ffmpeg, found on the PATH; ffprobe is expected next to it
    lock              PAPERSTAGE_LOCK      paperstage.lock in the system's temporary folder
    frame             FRAME                1920x1080; design size of a Stage that is made without size=
    scale             SCALE                1; pixels per design unit of a Stage that is made without scale=

Folders and files in paperstage.toml are relative to it. The files are read once, at the first question.
"""
from functools import lru_cache
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tomllib

PACKAGE = Path(__file__).resolve().parent
REPO = PACKAGE.parent
FILE = "paperstage.toml"
VARIABLES = {"sounds": "PAPERSTAGE_SOUNDS", "ffmpeg": "FFMPEG", "lock": "PAPERSTAGE_LOCK", "frame": "FRAME", "scale": "SCALE"}


class Missing(RuntimeError):
    """Something outside the package is not there; the message names the next step."""


def _read(path):
    """{name: text} from one paperstage.toml; a mistake in it stops the program with an explanation."""
    try: data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(f"cannot read {path}: {e}\n  Write Windows folders with / or in single quotes: sounds = 'D:\\sounds'") from None
    out = {}
    for key, value in data.items():
        if key not in VARIABLES: raise SystemExit(f"{path}: unknown setting {key!r}; there are {', '.join(VARIABLES)}")
        value = str(value)
        if key in ("sounds", "lock") or (key == "ffmpeg" and re.search(r"[\\/]", value)):
            value = str((path.parent / Path(value).expanduser()).resolve())
        out[key] = value
    return out


@lru_cache(maxsize=1)
def _files():
    folders = [Path.cwd()]
    for a in sys.argv[:2]:                                   # python film.py, python -m paperstage.stills film.py
        p = Path(a)
        if a.endswith(".py") and p.is_file() and PACKAGE not in p.resolve().parents: folders.append(p.resolve().parent)
    paths = dict.fromkeys(f / FILE for f in (*folders, REPO))
    return [(p, _read(p)) for p in paths if p.is_file()]


def find(key, default):
    """(value, where it comes from)"""
    if os.environ.get(VARIABLES[key]): return os.environ[VARIABLES[key]], VARIABLES[key]
    for path, values in _files():
        if key in values: return values[key], str(path)
    return default, "default"


def sounds():
    """The folder with the recordings."""
    return Path(find("sounds", Path.cwd() / "sounds")[0])


def lock():
    return Path(find("lock", Path(tempfile.gettempdir()) / "paperstage.lock")[0])


def frame(default="1920x1080"):
    """Design size (w, h)."""
    text, source = find("frame", default)
    m = re.fullmatch(r"\s*(\d+)\s*x\s*(\d+)\s*", text.lower())
    if not m: raise ValueError(f"frame = {text!r} (from {source}) is not a size; write for example 1080x1920")
    return int(m[1]), int(m[2])


def scale():
    text, source = find("scale", "1")
    try: return float(text)
    except ValueError: raise ValueError(f"scale = {text!r} (from {source}) is not a number") from None


def ffmpeg(program="ffmpeg"):
    """The path of ffmpeg, or of the ffprobe that belongs to it."""
    name, source = find("ffmpeg", "ffmpeg")
    if program == "ffprobe":
        base = Path(name)
        name = str(base.with_name(base.name.replace("ffmpeg", "ffprobe")))
    found = shutil.which(name)
    if not found:
        raise Missing(f"{program} was not found ({name}, from: {source}).\n"
                      "  Next: install it (Windows: winget install Gyan.FFmpeg, others: https://ffmpeg.org/download.html) and open a\n"
                      f"  new terminal, or write ffmpeg = 'D:/tools/ffmpeg/bin/ffmpeg.exe' into {FILE} next to your film.\n"
                      "  python -m paperstage.doctor checks it.")
    return found


def no_recording(what):
    """The error for a recording that is not in the sounds folder."""
    folder = sounds()
    return Missing(f"missing recording: {what}\n"
                   f"  The sounds folder is {folder}{'' if folder.is_dir() else ' (this folder does not exist)'}.\n"
                   "  Next: to work without recordings, give film.make(layers=sound.generated_layers). Or download them from the\n"
                   f"  pages in {PACKAGE / 'SOUNDS.md'} and write sounds = 'your folder' into {FILE} next to your film.\n"
                   "  python -m paperstage.doctor lists what is missing.")
