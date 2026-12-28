"""Look at a film without rendering all of it.

    python -m paperstage.stills film.py                      12 frames spread over the film, in one picture
    python -m paperstage.stills film.py --time 0:04-0:08     12 frames of this part
    python -m paperstage.stills film.py --at 0:05            this frame, and what is on screen, spoken and sounding there
    python -m paperstage.stills film.py --at 0:05,0:07.5     the same for several times
    python -m paperstage.stills out/film.mp4 --at 0:05       frames of a finished video (picture only)

It runs the script up to its first film.make(...), takes picture(f) from there and draws only the wanted frames, with the
captions burned in. No video is written. picture(f) must depend on f alone, not on the frames before it.

The picture of a script is out/stills/film.png (film_at.png, film_part.png), that of a finished video film_video.png
(film_video_at.png, film_video_part.png). The times stand in a strip below each frame, not in the frame.

The list for --at names everything the script put up: its place in px, how much of it can be seen and what hides it. Give
cards a name (st.card(..., name="photo")); without one the list shows the line of the script that made them.
What is covered on purpose raises no warning with st.card(..., role="background") or role="hidden".
Words after `--` go to the script:  python -m paperstage.stills film.py --at 0:05 -- --music track.wav
"""
import argparse
from copy import copy
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

import numpy as np

from . import captions, checks, film, overlay, settings, sound, stage

SEEN_ENOUGH = 0.90                   # visible share below which the list says what hides a card
BRIGHT = np.ones(1, np.float32)


class _Done(BaseException):
    """Ends the script once its film has been looked at."""


# ---------------------------------------------------------------- times
def seconds(text):
    """'0:05', '1:02.5' or '5' -> seconds."""
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d+(?:\.\d+)?)\s*", text)
    if not m: raise SystemExit(f"{text!r} is not a time; write 0:05 or 1:02.5")
    return 60 * int(m[1] or 0) + float(m[2])


def clock(t):
    """Seconds -> '0:05.0'."""
    tenths = round(t * 10); return f"{tenths // 600}:{tenths // 10 % 60:02d}.{tenths % 10}"


def choose(frames, fps, at=None, time=None, count=12):
    """The frame numbers to look at."""
    def number(t):
        f = round(t * fps)
        if f > frames: raise SystemExit(f"{clock(t)} is after the end of the film ({clock(frames / fps)})")
        return min(f, frames - 1)
    if at: return [number(seconds(t)) for t in at.split(",")]
    a, b = 0, frames - 1
    if time:
        parts = time.split("-")
        if len(parts) != 2: raise SystemExit(f"--time {time!r} is not a range; write 0:04-0:08")
        a, b = (number(seconds(t)) for t in parts)
        if b < a: raise SystemExit(f"--time {time!r} ends before it starts")
    return sorted({round(v) for v in np.linspace(a, b, max(1, count))})


# ---------------------------------------------------------------- captions
def with_captions(frame, text, t):
    """The frame with the captions of time t burned in."""
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([settings.ffmpeg(), "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{frame.shape[1]}x{frame.shape[0]}", "-i", "-",
                            "-vf", f"setpts=PTS+{t:.4f}/TB,format=rgb24,{captions.prepare(text, tmp)}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           input=np.ascontiguousarray(frame).tobytes(), capture_output=True, cwd=tmp)
    if r.returncode: raise RuntimeError(f"ffmpeg could not draw the captions: {r.stderr.decode(errors='replace')}")
    return np.frombuffer(r.stdout, np.uint8).reshape(frame.shape)


def spoken(text, t):
    """{"line": caption at time t, "word": the marked word in it}, or None."""
    def secs(v): h, m, s = v.split(":"); return 3600 * int(h) + 60 * int(m) + float(s)
    marked = captions._colour(captions.SPOKEN)
    for row in re.findall(r"^Dialogue: (.*)$", text, re.M):
        _, a, b, *_, words = row.split(",", 9)
        if secs(a) <= t < secs(b):
            after = words.split(marked, 1)[1] if marked in words else ""
            return {"line": re.sub(r"\{[^}]*\}", "", words).strip(), "word": re.split(r"[ {]", after)[0]}
    return None


# ---------------------------------------------------------------- what is on the stage
def _seen(st, card, args):
    """Pixels in which the front of a card is visible: it is drawn black, then glowing, and what differs is the card."""
    f, t, cam, torch = args; cam = copy(cam); cam.max_coc = 0.0          # sharp: blur would soften the edges
    kept = card.glow, card.glow_col, card.gain
    try:
        card.gain = 0.0; black = st.render(f, t, cam, torch).astype(np.int16); card.gain = kept[2]
        if not card.additive: card.glow, card.glow_col = st.ctx.texture((1, 1), 1, BRIGHT.tobytes(), dtype="f4"), (50.0, 50.0, 50.0)
        bright = st.render(f, t, cam, torch).astype(np.int16)
    finally: card.glow, card.glow_col, card.gain = kept
    return (bright - black).max(2) > (12 if card.additive else 110)


def _label(card):
    return card.name or f"card from {card.origin[1]}"


def _box(mask, scale):
    ys, xs = np.nonzero(mask)
    return [round(float(v) / scale) for v in (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)]


def on_stage(st, args):
    """The script's cards on a stage as it was last rendered: [{name, box, share, visible, hidden_by}], largest first."""
    everything = list(st.cards); story = [c for c in everything if c.origin[0] == "script"]; out = []
    masks = {id(c): _seen(st, c, args) for c in story}
    try:
        for c in story:
            seen = masks[id(c)]; st.cards[:] = [c]; meshes, st.meshes = st.meshes, []; snow, st.snow_obj = st.snow_obj, None
            alone = _seen(st, c, args)                                          # the card without anything in front of it
            st.cards[:] = everything; st.meshes, st.snow_obj = meshes, snow
            if not alone.any(): continue
            row = {"kind": "card", "name": _label(c), "role": c.role, "box": _box(alone, st.scale), "share": round(float(alone.mean()), 3),
                   "visible": round(min(1.0, float(seen.sum() / alone.sum())), 2), "hidden_by": [], "_mask": alone}
            if row["visible"] < SEEN_ENOUGH:
                hidden = alone & ~seen
                row["hidden_by"] = [_label(o) for o in story if o is not c and (masks[id(o)] & hidden).sum() > 0.03 * alone.sum()] or ["the set"]
            out.append(row)
    finally: st.cards[:] = everything; st.moon_dirty = True
    return sorted(out, key=lambda r: -r["share"])


def _inside(box, shape, scale):
    m = np.zeros(shape, bool); x0, y0, x1, y1 = (max(0, round(v * scale)) for v in box); m[y0:y1, x0:x1] = True
    return m


def own_layers(plan, f):
    """A line about the script's own layers= function: how loud its stems are within half a second of frame f."""
    layers, fps = plan["layers"], plan["fps"]
    if layers in (None, sound.generated_layers, sound.render_layers): return []
    if "stems" not in plan: plan["stems"] = sound.stems(layers, plan["frames"], fps, plan["events"])
    a, b = max(0, round((f / fps - 0.5) * sound.RATE)), round((f / fps + 0.5) * sound.RATE); said = []
    for what, data in zip(("bed", "foley"), plan["stems"]):
        level = float(np.sqrt(np.mean(np.square(data[a:b], dtype=np.float64))))
        said.append(f"{what} {20 * np.log10(level):.0f} dB" if level > 1e-5 else f"{what} silent")
    return [f"own sounds from {getattr(layers, '__name__', type(layers).__name__)}(): {', '.join(said)} (the whole mix is then set to {plan['loudness']:g} LUFS)"]


def sounding(plan, f):
    """Lines about what is heard at frame f."""
    fps, t, out = plan["fps"], f / plan["fps"], []
    if not plan["sound"]: return ["the film is made without sound"]
    beds = [e for e in plan["events"] if e["type"] == "bed" and e["frame"] <= f]
    if beds and beds[-1].get("set"): out.append(f"ambience {max(beds, key=lambda e: e['frame'])['set']}")
    out += [f"{e['type']} {e.get('material', '')} at {clock(e['frame'] / fps)}".replace("  ", " ") for e in plan["events"]
            if e["type"] != "bed" and abs(e["frame"] - f) <= 0.5 * fps]
    if plan["voice"] is not None: out.append(f"voice {Path(plan['voice']).name} at its time {clock(t + plan['voice_start'])}")
    if plan["music"] is not None: out.append(f"music {Path(plan['music']).name} at its time {clock(t)}")
    return out + own_layers(plan, f)


def examine(plan, f):
    """(the frame with captions, what is there) for one frame of a film."""
    stage.WATCH, overlay.WATCH = [], []
    frame = plan["picture"](f).copy(); stages, drawn = stage.WATCH, overlay.WATCH
    stage.WATCH = overlay.WATCH = None
    t = f / plan["fps"]; h, w = frame.shape[:2]
    rows, scale = [], stages[-1][0].scale if stages else 1.0
    if stages: rows = on_stage(stages[-1][0], stages[-1][1:])
    size = (w / scale, h / scale); warn = []
    for r in rows: r["_mask"] = r["_mask"] if r["_mask"].shape == (h, w) else np.zeros((h, w), bool)
    for kind, name, box in drawn:
        rows.append({"kind": kind, "name": name or kind, "box": [round(float(v)) for v in box], "_mask": _inside(box, (h, w), scale)})
        if checks.outside(box, size): warn.append(f"{kind} {name or ''} is too close to the edge of the picture or past it")
    said = None
    if plan["captions"]:
        said = spoken(plan["captions"], t); plain = frame; frame = with_captions(frame, plan["captions"], t)
        mask = np.abs(frame.astype(np.int16) - plain).max(2) > 24
        if said and mask.any():
            rows.append({"kind": "captions", "name": said["line"], "box": _box(mask, scale), "_mask": _inside(_box(mask, scale), (h, w), scale)})
    for r in rows:
        if r["kind"] == "card" and not r["role"] and r["visible"] < SEEN_ENOUGH: warn.append(f"{r['name']}: only {r['visible']:.0%} can be seen, hidden by {', '.join(r['hidden_by'])}")
    flat = [r for r in rows if r["kind"] != "card"]
    for i, a in enumerate(flat):
        for b in [r for r in rows if r["kind"] == "card" and r["role"] != "background"] + flat[:i]:
            both = float((a["_mask"] & b["_mask"]).sum()) / max(1, b["_mask"].sum())
            if both > 0.05: warn.append(f"{a['kind']} {a['name']!r} lies over {both:.0%} of {b['name']!r}")
    for r in rows: del r["_mask"]
    return frame, {"time": clock(t), "frame": f, "on_screen": rows, "spoken": said, "sounding": sounding(plan, f), "warnings": warn}


# ---------------------------------------------------------------- the two kinds of input
def plan_of(script, rest=()):
    """Runs a film script and returns a generator-like helper: look(plan) is called at its film.make(...)."""
    def run(look):
        def stop(**plan): look(plan); raise _Done
        script_path = Path(script).resolve(); old = sys.argv, list(sys.path), film.looker
        sys.argv, film.looker = [str(script), *rest], stop; sys.path.insert(0, str(script_path.parent))
        try: runpy.run_path(str(script_path), run_name="__main__")
        except _Done: return
        finally: sys.argv, sys.path[:], film.looker = old[0], old[1], old[2]
        raise SystemExit(f"{script} ended without calling film.make(...), so there is nothing to look at")
    return run


def save(frames, labels, path, width=None):
    """One picture with all frames, each `width` px wide (default by their number and shape)."""
    h, w = frames[0].shape[:2]; n = len(frames)
    cols = 1 if n == 1 else min(n, 6 if h > w else 3)
    width = width or (w if n == 1 else 360 if h > w else 640)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    film.contact_sheet(frames, path, cols=cols, width=min(w, width), labels=labels)


def show(r):
    """The list for one time as text."""
    print(f"\n{r['time']} (frame {r['frame']})")
    for x in r["on_screen"]:
        extra = f", {x['share']:.0%} of the picture, {x['visible']:.0%} of it visible{' (' + x['role'] + ')' if x['role'] else ''}" if x["kind"] == "card" else ""
        print(f"  {x['kind']:<9}{x['name']}  x {x['box'][0]}-{x['box'][2]}, y {x['box'][1]}-{x['box'][3]}{extra}")
    if not r["on_screen"]: print("  nothing from the script, only the set")
    if r["spoken"]: print(f"  spoken   {r['spoken']['word']}")
    print("  sound    " + ("; ".join(r["sounding"]) or "nothing"))
    for w in r["warnings"]: print("  LOOK     " + w)


def main():
    if not sys.stdout.isatty(): sys.stdout.reconfigure(encoding="utf-8")         # a Windows pipe would get an old code page
    argv, rest = sys.argv[1:], []
    if "--" in argv: i = argv.index("--"); argv, rest = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="python -m paperstage.stills", description="Look at frames of a film without rendering all of it.")
    ap.add_argument("film", help="the script of the film, or a finished video")
    ap.add_argument("--at", help="times, e.g. 0:05 or 0:05,0:07.5; also lists what is there")
    ap.add_argument("--time", help="a part, e.g. 0:04-0:08")
    ap.add_argument("--count", type=int, default=12, help="number of frames without --at (default 12)")
    ap.add_argument("--out", help="the picture (default out/stills/<film>.png, <film>_at.png with --at, <film>_video.png for a finished video)")
    ap.add_argument("--width", type=int, help="width of each frame in the picture, px")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    a = ap.parse_args(argv); source = Path(a.film)
    if a.at and a.time: ap.error("use --at or --time, not both")
    if not source.is_file(): raise SystemExit(f"there is no file {source.resolve()}")
    kind = ("" if source.suffix == ".py" else "_video") + ("_at" if a.at else "_part" if a.time else "")
    out = Path(a.out or Path("out/stills") / f"{source.stem}{kind}.png")
    frames, facts = [], []

    if source.suffix == ".py":
        def look(plan):
            for f in choose(plan["frames"], plan["fps"], a.at, a.time, a.count):
                if a.at: frame, r = examine(plan, f)
                else:
                    frame = plan["picture"](f).copy(); r = {"time": clock(f / plan["fps"]), "frame": f}
                    if plan["captions"]: frame = with_captions(frame, plan["captions"], f / plan["fps"])
                frames.append(frame); facts.append(r)
        if a.json: sys.stdout, real = sys.stderr, sys.stdout
        try: plan_of(source, rest)(look)
        finally:
            if a.json: sys.stdout = real
    else:
        import av
        with av.open(str(source)) as v:
            track = v.streams.video[0]; fps = float(track.average_rate); n = track.frames or round(float(track.duration * track.time_base) * fps)
        want = choose(n, fps, a.at, a.time, a.count)
        found = {f: frame for f, frame in enumerate(film.read_frames(source)) if f in set(want)}
        frames = [found[f] for f in want if f in found]; facts = [{"time": clock(f / fps), "frame": f} for f in want if f in found]
    save(frames, [r["time"] for r in facts], out, a.width)
    if a.json: print(json.dumps({"picture": str(out), "frames": facts}, indent=1))              # plain ASCII: curly quotes as \u201c
    else:
        if a.at and source.suffix == ".py":
            for r in facts: show(r)
        print(f"wrote {out}: " + ", ".join(r["time"] for r in facts))


if __name__ == "__main__":
    main()
