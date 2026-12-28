"""Ready-made places. Load one with stage.load_set(name); each has sprites(), build(), light(), camera(), move() and its lamp."""
from pathlib import Path

import cv2
import numpy as np

from .. import ink
from ..lettering import text


def put_words(sprite, words, cx, cy, size, color, width=None, font="cond"):
    """Prints words on a sprite, in place, with their middle at (cx, cy) px; smaller if they are wider than width px."""
    line = lambda s: ink.trim(text(words, font, s, color, weight=700 if font == "cond" else None))
    t = line(size)
    if width and t.shape[1] > width: t = line(size * width / t.shape[1])
    return ink.over(sprite, t, round(cx - t.shape[1] / 2), round(cy - t.shape[0] / 2))


def with_signs(sprite, signs):
    """put_words for a list of (words, cx, cy, size, color[, width])."""
    for s in signs: put_words(sprite, *s)
    return sprite


def picture(place, views, lamp, path=None, t=0.0, height=720, **build):
    """Draws views, a list of ("916" or "169", camera, u), of a set side by side into a PNG file next to its module."""
    from .. import stage                                                     # not at the top: stage loads the sets
    from ..lock import gpu_lock
    path = Path(path or place.__file__).with_suffix(".png"); cells = {}; sprites = place.sprites()
    with gpu_lock("set-preview"):
        for shape in dict.fromkeys(v[0] for v in views):
            st = stage.Stage(size=(1080, 1920) if shape == "916" else (1920, 1080), scale=1.0); place.light(st); place.build(st, sprites, **build)
            for i, (s, name, u) in enumerate(views):
                if s != shape: continue
                fr = st.render(0, t, place.camera(name, st, u), lamp)
                cell = cv2.resize(fr, (round(fr.shape[1] * height / fr.shape[0]), height), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
                cv2.putText(cell, f"{name} {u:g}", (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA); cells[i] = cell
            st.ctx.release()
    cv2.imencode(".png", np.hstack([cells[i] for i in sorted(cells)]))[1].tofile(str(path)); print("wrote", path)
