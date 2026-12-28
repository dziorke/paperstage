"""Writes docs/reference.md, the table of every function that a film script calls, from the source code:

    python docs/make_reference.py            write it
    python docs/make_reference.py --check    only say whether it is up to date (exit code 1 if not)

Names, arguments, defaults and descriptions are read from the source, the measurements of a set from its MEASURES and
CAMERAS. The units and what comes back are listed below; a new
argument, function or missing docstring stops this script, so nothing can be forgotten silently.
"""
import ast
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "paperstage"
sys.path.insert(0, str(HERE.parent))

from paperstage import stage

M, PX, S, DEG, FRAME, RGB, SPRITE, P01, SEED = ("metres", "px", "seconds", "degrees", "frame number", "(r, g, b) 0-255", "sprite", "0 to 1", "whole number")
POINT, PIC, PATH, TEXT, LIN = "(x, y, z) in metres", "frame", "file", "text", "(r, g, b) linear light, 1 = full"
PLAIN = None        # a count, a factor or a choice that the default or the description explains

# the unit of an argument, wherever this name is used; "module.function.argument" is an exception for one function
UNITS = {
    "x": M, "z": M, "y": M, "width": M, "sink": M, "thick": M, "radius": M, "r": M, "lift": M, "sag": M, "d": M, "size": "(w, h) px", "path": PATH, "video": PATH, "output": PATH,
    "eye": POINT, "target": POINT, "pos": POINT, "aim": POINT, "p0": POINT, "p1": POINT, "p": POINT, "a": POINT, "b": POINT, "c": POINT,
    "pts": "points in metres", "up": "direction", "extent": "(x0, x1, z0, z1) in metres", "focus": M, "near": M, "far": M, "rng": M,
    "yaw": DEG, "tilt": DEG, "roll": DEG, "angle": DEG, "degrees": DEG, "fov": DEG + ", vertical", "cone": DEG + ", half angle", "side_open": DEG, "fire_k": PLAIN,
    "t": S, "dur": S, "voice_start": S, "hold": S, "times": "list of seconds", "f": FRAME, "frame": PIC, "fps": "frames per second", "start": FRAME, "end": FRAME,
    "u": P01, "v": P01, "anchor": "(u, v) 0 to 1", "uv": "(u, v) 0 to 1", "ease": P01, "alpha": P01, "shadow": PLAIN, "upto": P01, "frames": "number of frames",
    "color": RGB, "ink_color": RGB, "rgb": RGB, "pin_col": "(r, g, b) 0-1", "timing": "the contents of timing.json", "white": "(r, g, b) 0-1", "background": RGB,
    "sprite": SPRITE, "picture": SPRITE, "base": SPRITE, "src": SPRITE, "dst": SPRITE, "seed": SEED, "seeds": SEED,
    "w": PX, "h": PX, "edge": PX, "tear": PX, "pad": PX, "tracking": PX, "margin": PX, "cell": PX, "label_size": PX, "letters": PX,
    "words": TEXT, "line": TEXT, "title": TEXT, "subtitle": TEXT, "label": TEXT, "note": TEXT, "name": TEXT, "quote": TEXT, "attribution": TEXT,
    "lines": "list of texts", "tokens": "list of words", "loudness": "LUFS", "music_lufs": "LUFS", "voice": PATH, "music": PATH, "script": TEXT,
    "board": "card", "st": "stage", "cam": "Camera", "torch": "Torch", "camera": "Camera", "events": "list of dicts", "boxes": "dict of (x0, y0, x1, y1) px",
    "torch_res": PX, "moon_res": PX, "mist_res": "(w, h) px", "res": "(w, h) px", "samples": "audio, 16 kHz mono", "glow_col": LIN,
    # sizes on the picture or in a sprite are px, not metres
    "overlay.put.x": PX, "overlay.put.y": PX, "overlay.put.drop": "(x, y) px", "overlay.put.blur": PX, "overlay.put.shadow": P01,
    "overlay.Title.x": PX, "overlay.Title.y": PX, "overlay.Title.size": PX, "overlay.Title.width": PX, "overlay.Title.frame_width": PX,
    "overlay.Title.every": "frames per letter", "overlay.Title.restless": "frames", "overlay.Title.lines": "text or list of texts",
    "overlay.Sticker.x": PX, "overlay.Sticker.y": PX, "overlay.land.u": "frames", "overlay.land.frames": "frames",
    "captions.ass.y": PX, "captions.ass.counts": "words in each group", "film.contact_sheet.frames": "list of frames", "film.contact_sheet.width": PX, "film.contact_sheet.labels": "list of texts",
    "film.read_frames.width": PX, "film.make.picture": "function: frame number -> frame", "film.make.captions": "text from captions.ass",
    "film.make.frames": "number of frames", "ink.noise.w": PX, "checks.layout.margin": "share of the width",
    "lettering.text.color": RGB, "lettering.text.size": PX, "lettering.font.size": PX, "ink.over.x": PX, "ink.over.y": PX, "ink.fit.width": PX,
    "ink.round_rect.c": "cairo context", "ink.round_rect.x": PX, "ink.round_rect.y": PX, "ink.round_rect.r": PX, "ink.load.path": PATH,
    "paper.print_on.x": PX, "paper.print_on.y": PX, "paper.tag.size": PX, "paper.dark_tag.size": PX, "paper.ransom.size": PX, "paper.rubber_stamp.size": PX,
    "paper.pin.d": PX, "paper.pen_stroke.points": "points in px", "paper.pen_stroke.width": PX, "paper.pen_ring.cx": PX,
    "stage.Path.ease": P01, "stage.Move.a": "dict", "stage.Move.b": "dict", "stage.Path.keys": "list of (seconds, value)", "stage.Hermite.keys": "list of (seconds, value, speed)",
    "stage.ease.x": P01, "stage.smoother.x": P01, "stage.Torch.color": LIN, "stage.Torch.size": M, "stage.Stage.tube.color": "(r, g, b) 0-1", "stage.Stage.sphere.color": "(r, g, b) 0-1",
    "stage.Stage.card.width": M, "stage.catenary.n": PLAIN, "stage.rot_x.a": "radians", "stage.rot_y.a": "radians", "stage.rot_z.a": "radians",
    "stage.Camera.max_coc": PX, "stage.Card.point.front": "1 front, -1 back", "stage.Snow.res": "(w, h) px", "stage.Snow.slope": "metres per metre", "stage.Snow.cm": M,
    "stage.Card.back": "(r, g, b) 0-1", "stage.Card.edge": "(r, g, b) 0-1", "sound.check.frames": "number of frames",
    "passage.Shot.dur": S, "passage.Shot.start": S, "passage.Shot.cut": S, "passage.transition.a": "Shot", "passage.transition.b": "Shot",
    "passage.transition.cover": "frames", "passage.transition.fg_dist": M, "ink.linear.x0": PX, "ink.radial.cx": PX,
    "investigator_desk.pin.color": "(r, g, b) 0-1", "investigator_desk.string_between.color": "(r, g, b) 0-1",
    "snow_slope_night.prints_along.trail_x": "function: z -> x, metres", "snow_slope_night.prints_along.z0": M, "snow_slope_night.prints_along.z1": M,
    "snow_slope_night.prints_along.lanes": "list of (offset, stride) in metres", "moon_x": M, "living_room_1987.crt.content": "sprite, None or \"off\"",
    "living_room_1987.crt.tint": "(r, g, b), 1 = unchanged", "living_room_1987.build.screen": "sprite of crt(), None or \"off\"",
    "w_m": M, "h_m": M, "hole_w": M, "hole_h": M, "px_per_m": "px per metre",
    "ink.opaque.rgb": "(h, w, 3) array, 0-1", "lock.gpu_lock.name": TEXT, "props.hiker_standing.h": PX, "words.timing.text": TEXT, "checks.video.path": PATH,
}
for _k in ("cx", "cy", "rx", "ry", "x0", "y0", "x1", "y1", "r0", "r1"): UNITS.setdefault(_k, PX)
for _f in ("index_card", "kraft_tag", "quote_card", "note_card", "speech_bubble", "diary_page"): UNITS[f"props.{_f}.size"] = PX
for _k in ("aperture max_coc intensity bend curl layers back edge emit trans lit foot_ao foot aniso fill glow additive scale msaa ctx kw pressure clamp keys "
           "counts role speed t0 aspect source uniforms sides gloss clip_plane read n cols labels crf captions sound layers every accent restless pop weight font rows stops ss "
           "paint k octaves style point pin text longest first last timing build cut via write plate plate_anim foreground dark max_depth thr plate_frames plate_thr tol "
           "turn_tol diff_tol peak cover_range check log enter shell leak_tol leak_from opening_b portal onwards layer_renderer recorded recordings picker default "
           "pose skis flag poles before after highlight red_rule num kind holes filler S fence sounds A_opening B_exit prints lug ripple broad mesh_step exaggerate cm "
           "drop blur dx cover step screen_k sofa plant scan vignette car bus burning fire_width cards").split():
    UNITS.setdefault(_k, PLAIN)

FR, NOTHING = "a frame", "nothing"
# what comes back; a class returns its object
RETURNS = {
    "stage.load_set": "the set's module", "stage.set_names": "list of names", "stage.catenary": "points for tube()", "stage.ease": P01, "stage.smoother": P01,
    "stage.translate": "4x4 matrix", "stage.rot_x": "4x4 matrix", "stage.rot_y": "4x4 matrix", "stage.rot_z": "4x4 matrix",
    "stage.Stage.add_snow": "the ground; its height(x, z) gives metres", "stage.Stage.card": "the Card", "stage.Stage.shader_card": "the Card", "stage.Stage.tube": "the mesh",
    "stage.Stage.sphere": "the mesh", "stage.Stage.render": "a frame; copy() it before you draw on it", "stage.Stage.read_depth": "metres per pixel",
    "stage.Card.point": POINT, "stage.Card.move_to": "the card",
    "film.make": "(LUFS, true peak dBTP), or None without sound", "film.contact_sheet": NOTHING, "film.read_frames": "frames, one after another",
    "overlay.put": FR, "overlay.land": "a scale factor", "overlay.Title.draw": FR, "overlay.Sticker.draw": FR,
    "captions.ass": "text for film.make(captions=)", "captions.excerpt": "(words, their times in seconds)", "captions.burn": NOTHING,
    "ink.colour": "three numbers 0-1 for cairo", "ink.linear": "a cairo pattern", "ink.radial": "a cairo pattern", "ink.round_rect": NOTHING, "ink.noise": "(h, w) array, about -1 to 1",
    "ink.to_bytes": FR, "lettering.font": "font", "lock.gpu_lock": "for a `with` block",
    "paper.pen_stroke": "(sprite, x, y)", "paper.pen_ring": "(sprite, x, y)", "paper.print_on": "the sheet",
    "props.hiker_standing": "(sprite, info)", "props.diary_page": "(sprite, info)",
    "sound.generated_layers": "stems for film.make(layers=)", "sound.render_layers": "stems for film.make(layers=)", "sound.check": NOTHING, "sound.measure": "(LUFS, true peak dBTP)", "sound.stems": "(bed, foley)",
    "checks.layout": "list of problems", "checks.video": "(problems, facts)", "words.read_audio": "audio, 16 kHz mono", "words.timing": "the contents of timing.json",
    "passage.transition": "report", "passage.portal": "a Portal for transition(portal=)",
    "sets.build": "dict of the set's cards", "sets.light": NOTHING, "sets.camera": "a Camera", "sets.move": "a function: seconds -> Camera", "sets.lamp": "a Torch", "sets.torch": "a Torch",
    "sets.fire": "a Torch", "sets.pin_to_board": "the card; card.pin is the head of its pin", "sets.pin": POINT, "sets.string_between": "the mesh", "sets.lay_on_desk": "the card", "sets.board_point": POINT,
    "sets.tv_light": "a Torch", "sets.crt": "a sprite for build(screen=)", "sets.prints_along": "list for build(prints=)", "sets.pump_point": POINT, "sets.window_point": POINT,
    "sets.cedar_gap": "a cover for transition(opening=)",
}
SPRITES = {"ink", "paper", "props", "lettering"}        # modules whose other functions return a sprite

# module: (title, text, names; None = everything public)
PARTS = [
    ("stage", "Stage, cards, light and camera: `stage`", "The camera looks towards -z, y is up, the floor is y = 0.",
     ["load_set", "set_names", "Stage", "Stage.card", "Card", "Card.point", "Card.move_to", "Stage.tube", "Stage.sphere", "Stage.add_snow", "Snow", "Stage.shader_card", "Stage.render",
      "Stage.read_depth", "Camera", "Move", "Path", "Hermite", "Torch", "catenary", "ease", "smoother", "translate", "rot_x", "rot_y", "rot_z"]),
    ("film", "The finished file: `film`", "", ["make", "contact_sheet", "read_frames"]),
    ("overlay", "On top of the picture: `overlay`", "Places are px in the finished picture, (0, 0) is the top left corner.", ["Title", "Title.draw", "Sticker", "Sticker.draw", "put", "land"]),
    ("captions", "Captions: `captions`", "", ["ass", "excerpt", "burn"]),
    ("paper", "Paper things: `paper`", "All return sprites. A card on the stage is as wide as you say in metres; the px only decide how sharp it is.",
     ["photo_print", "document", "cut_out", "sheet", "print_on", "tag", "dark_tag", "ransom", "rubber_stamp", "pin", "tape", "pen_stroke", "pen_ring"]),
    ("props", "Drawn props: `props`", "", None),
    ("ink", "Drawing your own sprites: `ink`", "", ["draw", "load", "colour", "linear", "radial", "round_rect", "opaque", "over", "turn", "fit", "trim", "noise", "to_bytes"]),
    ("lettering", "Text: `lettering`", "Fonts: `anton` poster capitals, `cond` condensed, `slab` fat serif, `type` typewriter, `hand` handwriting, `marker` felt pen, `serif_i` italic serif.", ["text", "font"]),
    ("sound", "Sound: `sound`", "`events` for `film.make` are dicts, each with a `frame` from 0:\n\n- `{\"type\": \"brush\", \"frame\": 40, \"material\": \"paper\"}`: a rustle when a card lands; `paper` or `cloth`, optional `gain_db`\n- `{\"type\": \"bed\", \"frame\": 0, \"set\": \"investigator_desk\"}`: ambience from here on, needs the recordings; names: `BED_LEVELS` in `paperstage/beds.py`; `None` = silence\n- `{\"type\": \"air\", \"frame\": 0, \"speed\": [0.1, 0.2]}`: the camera moving through air, metres per second for each frame, needs the recordings", ["generated_layers", "render_layers", "stems", "check", "measure"]),
    ("words", "Word times: `words`", "", ["read_audio", "timing"]),
    ("checks", "Checks: `checks`", "", ["layout", "video"]),
    ("passage", "Hidden cuts: `passage`", "A plain cut needs none of this. The rules of a hidden one are in the docstring of `transition` in `paperstage/passage.py`.", ["Shot", "transition", "portal"]),
    ("lock", "One render at a time: `lock`", "", ["gpu_lock"]),
]
SET_HIDDEN = {"preview", "sprites", "aspect_key", "st_normalize"}
missing = []


def unit(module, function, argument):
    for key in (f"{module}.{function}.{argument}", argument):
        if key in UNITS: return UNITS[key]
    missing.append(f"argument {argument!r} of {module}.{function}: add its unit to UNITS"); return None


def described(node):
    """The first paragraph of the docstring, at most about 420 letters, cut at the end of a sentence."""
    doc = " ".join((ast.get_docstring(node) or "").split("\n\n")[0].split())
    if len(doc) > 420: doc = re.match(r".{1,420}[.)](?= |$)", doc)[0] if re.match(r".{1,420}[.)](?= |$)", doc) else doc[:420] + " ..."
    return doc.rstrip(".")


def row(module, names, node, label=None, prefix=None):
    """One line of a table. names: 'function', 'Class' or 'Class.method'."""
    cls = isinstance(node, ast.ClassDef); method = "." in names
    f = next((x for x in node.body if isinstance(x, ast.FunctionDef) and x.name == "__init__"), None) if cls else node
    pairs, extra = [], []
    if f is not None:
        a = f.args; args = [x.arg for x in (*a.posonlyargs, *a.args)]; defaults = [None] * (len(args) - len(a.defaults)) + a.defaults
        pairs = list(zip(args, defaults))[1 if cls or method else 0:]
        if names == "Card": pairs = pairs[1:]                                     # st: made by Stage.card
        if names == "Snow": pairs = pairs[1:]
        extra = ["*"] * bool(a.kwonlyargs and not a.vararg) + [(k.arg, d) for k, d in zip(a.kwonlyargs, a.kw_defaults)]
        tail = ([f"*{a.vararg.arg}"] if a.vararg else []) + ([f"**{a.kwarg.arg}"] if a.kwarg else [])
    else: tail = []
    text = lambda p: p if isinstance(p, str) else p[0] if p[1] is None else f"{p[0]}={ast.unparse(p[1])}"
    call = f"`{label or names.split('.')[-1]}({', '.join([*map(text, pairs), *map(text, extra), *tail])})`"
    units = {}
    for n in [p[0] for p in (*pairs, *extra) if not isinstance(p, str)]:
        u = unit(module, names, n)
        if u: units.setdefault(u, []).append(n)
    key = f"{prefix or module}.{names}"
    back = "the object" if cls else RETURNS.get(key, "a sprite" if module in SPRITES else None)
    if back is None: missing.append(f"{key}: add what it returns to RETURNS")
    doc = described(node) or (described(f) if f is not None else "")
    if not doc: missing.append(f"{module}.{names} has no docstring")
    return "| " + " | ".join(str(c).replace("|", "\\|") for c in (call, "; ".join(f"{', '.join(v)}: {k}" for k, v in units.items()), back, doc)) + " |"


def tree(path): return ast.parse(path.read_text(encoding="utf-8"))


def lookup(body, name):
    first, _, rest = name.partition(".")
    node = next(x for x in body if isinstance(x, (ast.FunctionDef, ast.ClassDef)) and x.name == first)
    return lookup(node.body, rest) if rest else node


def cameras(module):
    """{"916": [names], "169": [names]} from the CAMERAS table."""
    table = next(x.value for x in module.body if isinstance(x, ast.Assign) and getattr(x.targets[0], "id", "") == "CAMERAS")
    return {k.value: [n.value for n in v.keys] for k, v in zip(table.keys, table.values)}


def parts(module):
    """The names under which build() of a set returns its cards."""
    body = lookup(module.body, "build"); found = []
    for x in ast.walk(body):
        if isinstance(x, ast.Assign):
            for t in x.targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in ("cards", "out"): found.append((x.lineno, t.slice))
        if isinstance(x, ast.Return) and isinstance(x.value, ast.Call) and getattr(x.value.func, "id", "") == "dict":
            found += [(x.lineno, ast.Constant(k.arg)) for k in x.value.keywords]
    names = [n.value if isinstance(n, ast.Constant) else ast.unparse(n)[2:-1] for _, n in sorted(found, key=lambda f: f[0])]
    if not names: missing.append(f"no names of cards found in {body.name}()")
    return list(dict.fromkeys(names))


def views(place):
    """Table of a set's cameras: where they stand and how much they show at their target."""
    out = ["| Camera | From | Looks at | fov | Shows there, m |", "|---|---|---|---|---|"]
    point = lambda p: "(" + ", ".join(f"{float(v):.2f}" for v in p) + ")"
    for shape, aspect, word in (("916", 9 / 16, "upright"), ("169", 16 / 9, "wide")):
        for name, p in place.CAMERAS[shape].items():
            ends = [{**p, **p["a"]}, {**p, **p["b"]}] if "a" in p else [p]
            high = [2 * math.dist(e["eye"], e["target"]) * math.tan(math.radians(e["fov"] / 2)) for e in ends]
            both = lambda texts: " to ".join(dict.fromkeys(texts))
            out.append(f"| `{name}`, {word} | {both(point(e['eye']) for e in ends)} | {both(point(e['target']) for e in ends)} | {both(format(e['fov'], 'g') for e in ends)} "
                       f"| {both(f'{h * aspect:.1f} x {h:.1f}' for h in high)} |")
    return out


HEAD = "| Call | Units | Returns | What it is |\n|---|---|---|---|"


def build():
    out = ["# Reference", "",
           "Every function that a film script calls, with its defaults. This page is made from the source code by",
           "`python docs/make_reference.py`; do not edit it by hand. How a film is put together is in [AGENTS.md](../AGENTS.md).", "",
           "- A **sprite** is a picture with transparency: a float32 array (height, width, 4), 0 to 1, colours multiplied by alpha.",
           "- A **frame** is a finished picture: a uint8 array (height, width, 3), RGB. Time in films is counted in frames from 0; second = f / fps.",
           "- `**kw` of a function that puts up a card takes every option of `Card`.", ""]
    count = 0
    for module, title, text, names in PARTS:
        body = tree(PACKAGE / f"{module}.py").body
        names = names or [x.name for x in body if isinstance(x, ast.FunctionDef) and not x.name.startswith("_")]
        rows = [row(module, n, lookup(body, n), label=None if "." not in n else {"Stage": "st"}.get(n.split(".")[0], n.split(".")[0].lower()) + "." + n.split(".")[1]) for n in names]
        count += len(rows); out += [f"## {title}", ""] + ([text, ""] if text else []) + [HEAD, *rows, ""]
    out += ["## The sets", "", "`place = stage.load_set(\"name\")` gives a module; `place.light(st)` and `cards = place.build(st)` put it on a stage. Each has",
            "`camera(name, st, u=0.0, **kw)`, a preset as a fixed `Camera` (u = 0 to 1 along a move; kw changes eye, target, fov, focus ...),",
            "and `move(name, st, dur, ease=0.5, clamp=True)`, the move as a function: seconds -> `Camera`. `python -m paperstage.sets.<name>` draws a picture of it.", "",
            "The measurements are metres: x to the right, y up, z towards the camera. \"Shows there\" is width x height of the picture at the point the camera",
            "looks at. Any other camera is `stage.Move(dict(eye=, target=, fov=), dict(...), seconds)`. The parts are the names in the dict that `build` returns;",
            "`st.cards.remove(cards[\"name\"])` leaves one out ([recipe](recipes.md#leave-out-parts-of-a-set)). `{k}` in a name stands for a number; `print(list(cards))` shows them all.", ""]
    for path in sorted((PACKAGE / "sets").glob("*.py")):
        if path.stem == "__init__": continue
        t = tree(path); c = cameras(t); doc = ast.get_docstring(t)
        about = " ".join(re.split(r"\n\s*\n", doc)[1].split())
        first = " ".join(doc.split("\n\n")[0].split()).removeprefix("Set: ").rstrip(".")
        out += [f"### `{path.stem}`", "", first[0].upper() + first[1:] + ". " + about, "",
                f"Cameras: upright {', '.join(f'`{n}`' for n in c['916'])}; wide {', '.join(f'`{n}`' for n in c['169'])}.", "", HEAD]
        for x in t.body:
            if isinstance(x, ast.FunctionDef) and not x.name.startswith("_") and x.name not in SET_HIDDEN | {"camera", "move"} and f"sets.{x.name}" in RETURNS:
                out.append(row(path.stem, x.name, x, prefix="sets")); count += 1
        place = stage.load_set(path.stem)
        if not hasattr(place, "MEASURES"): missing.append(f"sets/{path.name} needs a table MEASURES, {{what: text}}"); continue
        out += ["", "| Measurement | |", "|---|---|", *(f"| {k} | {v} |" for k, v in place.MEASURES.items()), "", *views(place), "",
                "Parts: " + ", ".join(f"`{n}`" for n in parts(t)) + ".", ""]
    if missing: raise SystemExit("not complete:\n  " + "\n  ".join(dict.fromkeys(missing)))
    return "\n".join(out), count


if __name__ == "__main__":
    text, count = build(); path = HERE / "reference.md"
    if "--check" in sys.argv:
        same = path.is_file() and path.read_text(encoding="utf-8") == text
        print(f"{count} functions;", "up to date" if same else "reference.md is OUT OF DATE, run python docs/make_reference.py"); sys.exit(not same)
    path.write_text(text, encoding="utf-8", newline="\n"); print(f"wrote {count} functions to {path}")
