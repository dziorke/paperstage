"""Shows what works on this computer:

    python -m paperstage.doctor                       graphics, ffmpeg, fonts, sets, sounds, word times, settings
    python -m paperstage.doctor --voice voice.json    also checks the files named in a narration config
    python -m paperstage.doctor --json                the same as JSON

Nothing is downloaded. The graphics check draws one tiny picture. It exits with code 1 if films cannot be made here; missing
recordings or a missing speech model are no error, because a film can do without them.
"""
import argparse
import contextlib
import importlib.metadata
import json
import platform
import subprocess
import sys

from . import settings

PACKAGES = ("numpy", "opencv-python-headless", "pillow", "pycairo", "moderngl", "pocketsphinx", "av", "soundfile")
FILTERS = ("ass", "ebur128", "loudnorm", "sidechaincompress", "acompressor", "alimiter", "amix")


def check_packages():
    out = {}
    for p in PACKAGES:
        try: out[p] = importlib.metadata.version(p)
        except importlib.metadata.PackageNotFoundError: out[p] = None
    return out


def check_graphics():
    """Draws one small card and looks whether it is there."""
    r = {"ok": False, "card": None, "opengl": None, "error": None}
    try:
        import numpy as np
        from . import stage
        st = stage.Stage(size=(192, 108), scale=1.0, moon_res=256, torch_res=256)
        r["card"], r["opengl"] = st.ctx.info["GL_RENDERER"], st.ctx.info["GL_VERSION"]
        st.card(np.ones((8, 8, 4), np.float32), 0, 0, 1.0, y=0.0, emit=1.0)
        frame = st.render(0, 0.0, stage.Camera((0, 0.5, 2), (0, 0.5, 0)), stage.Torch((0, 2, 2), (0, 0, 0)))
        r["ok"] = bool(frame[54, 96].min() > 100); st.ctx.release()
        if not r["ok"]: r["error"] = "the test picture came out dark"
    except Exception as e: r["error"] = f"{type(e).__name__}: {e}"
    return r


def check_ffmpeg():
    r = {"ok": False, "path": None, "ffprobe": None, "version": None, "missing": [], "error": None}
    try:
        r["path"] = settings.ffmpeg()
        run = lambda *a: subprocess.run([r["path"], "-hide_banner", *a], capture_output=True, text=True, errors="replace").stdout
        r["version"] = run("-version").split("\n")[0].replace("ffmpeg version ", "").split(" Copyright")[0]
        have = {line.split()[1] for line in run("-filters").splitlines() if len(line.split()) > 2}
        r["missing"] = [f"filter {f}" for f in FILTERS if f not in have] + ([] if "libx264" in run("-encoders") else ["encoder libx264"])
        r["ok"] = not r["missing"]
        if r["missing"]: r["error"] = "this ffmpeg was built without " + ", ".join(r["missing"]) + "; take a full build"
        r["ffprobe"] = settings.ffmpeg("ffprobe")
    except settings.Missing as e: r["error"] = r["error"] or str(e)
    return r


def check_fonts():
    from .lettering import FONT_DIR, FONTS, font
    lost = {}
    for name in FONTS:
        try: font(name, 20)
        except Exception as e: lost[name] = f"{FONT_DIR / FONTS[name]}: {e}"
    return {"ok": not lost, "names": list(FONTS), "missing": lost}


def check_sets():
    from . import stage
    out = {}
    for name in stage.set_names():
        try:
            m = stage.load_set(name)
            out[name] = {"ok": True, "about": (m.__doc__ or "").strip().split("\n")[0].removeprefix("Set: "),
                         "upright": list(m.CAMERAS["916"]), "wide": list(m.CAMERAS["169"])}
        except Exception as e: out[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    return out


def check_sounds():
    from . import beds, foley
    folder = settings.sounds()
    pools = {p: any(True for pattern in v[0] for _ in folder.glob(pattern)) for p, v in foley.POOLS.items()}
    ambience = {name: beds.missing(name) for name in beds.LAYERS}
    return {"folder": str(folder), "exists": folder.is_dir(), "ambience": {k: not v for k, v in ambience.items()},
            "hits": pools, "missing_files": sorted({f for v in ambience.values() for f in v}), "list": str(settings.PACKAGE / "SOUNDS.md")}


def check_words():
    """Can the recogniser and its English model be loaded?"""
    try:
        from .words import Ear
        return {"ok": Ear().fitter.lookup_word("paper") is not None, "language": "English", "error": None}
    except Exception as e: return {"ok": False, "language": "English", "error": f"{type(e).__name__}: {e}"}


def check_voice(path):
    if path is None: return {"ok": None, "config": None, "error": None}
    from .voice.make import read_config
    try: read_config(path); return {"ok": True, "config": str(path), "error": None}
    except (SystemExit, ValueError) as e: return {"ok": False, "config": str(path), "error": str(e)}


def examine(voice=None):
    """Everything as one dict."""
    guide = settings.REPO / "AGENTS.md"
    where = {k: settings.find(k, d) for k, d in (("sounds", settings.sounds()), ("ffmpeg", "ffmpeg"), ("lock", settings.lock()), ("frame", "1920x1080"), ("scale", "1"))}
    r = {"python": platform.python_version(), "program": sys.executable, "system": platform.platform(), "package": str(settings.PACKAGE),
         "guide": str(guide) if guide.is_file() else None, "settings": {k: {"value": str(v), "from": s} for k, (v, s) in where.items()},
         "packages": check_packages(), "graphics": check_graphics(), "ffmpeg": check_ffmpeg(), "fonts": check_fonts(), "sets": check_sets(),
         "sounds": check_sounds(), "word_times": check_words(), "voice": check_voice(voice)}
    r["films_work"] = bool(r["graphics"]["ok"] and r["ffmpeg"]["ok"] and r["fonts"]["ok"] and all(r["packages"].values()))
    return r


def show(r):
    """The result as text."""
    yes = lambda ok: "ok     " if ok else "MISSING"
    print(("Films can be made here." if r["films_work"] else "Films can NOT be made here yet; see MISSING below.") + "\n")
    print("python     ", r["python"], "-", r["program"])
    print("package    ", r["package"]); print("guide      ", r["guide"] or "not here; install from the cloned repository with pip install -e")
    lost = [p for p, v in r["packages"].items() if v is None]
    print("packages   ", yes(not lost), ", ".join(lost) + ("; run python -m pip install -e <repository>" if lost else ""))
    g = r["graphics"]; print("graphics   ", yes(g["ok"]), g["error"] or f"{g['card']}, OpenGL {g['opengl']}")
    f = r["ffmpeg"]; print("ffmpeg     ", yes(f["ok"]), f["error"] or f"{f['version']} ({f['path']})")
    print("fonts      ", yes(r["fonts"]["ok"]), ", ".join(r["fonts"]["names"]) if r["fonts"]["ok"] else r["fonts"]["missing"])
    w = r["word_times"]; print("word times ", yes(w["ok"]), w["error"] or "PocketSphinx, English recordings")
    print("\nsettings (environment variable, then paperstage.toml next to the film, then the one in the repository)")
    for k, v in r["settings"].items(): print(f"  {k:<8} {v['value']}  (from: {v['from']})")
    print("\nsets, with their cameras")
    for name, s in r["sets"].items():
        if not s["ok"]: print(f"  {name}: {s['error']}"); continue
        print(f"  {name}: {s['about']}\n      upright: {', '.join(s['upright'])}; wide: {', '.join(s['wide'])}")
    s = r["sounds"]; good = [k for k, v in s["ambience"].items() if v]; hits = [k for k, v in s["hits"].items() if v]
    print(f"\nrecordings in {s['folder']}{'' if s['exists'] else ' (does not exist)'}")
    if len(good) < len(s["ambience"]) or len(hits) < len(s["hits"]):
        print(f"  ambience: {len(good)} of {len(s['ambience'])} ({', '.join(good) or 'none'}); hits: {len(hits)} of {len(s['hits'])}\n"
              f"  Films work without them: film.make(..., layers=sound.generated_layers). Sources: {s['list']}")
        for x in s["missing_files"]: print("  missing", x)
    else: print("  all there")
    v = r["voice"]
    print("\nnarration   " + (v["error"] or f"ok, {v['config']}" if v["config"] else "not checked; the speech model is your own, check it with --voice voice.json"))


def main():
    ap = argparse.ArgumentParser(prog="python -m paperstage.doctor", description="Shows what works on this computer.")
    ap.add_argument("--json", action="store_true", help="print JSON"); ap.add_argument("--voice", metavar="voice.json", help="check a narration config")
    a = ap.parse_args()
    with contextlib.redirect_stdout(sys.stderr): r = examine(a.voice)
    if a.json: print(json.dumps(r, indent=1))
    else: show(r)
    sys.exit(not r["films_work"])


if __name__ == "__main__":
    main()
