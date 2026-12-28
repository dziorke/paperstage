"""Text sprites. The fonts are in fonts/, each with its licence (list: fonts/SOURCES.md)."""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).parent / "fonts"
FONTS = {
    "anton": "anton/Anton-Regular.ttf",                              # poster caps, captions
    "cond": "oswald/Oswald-Variable.ttf",                            # condensed headings, tags (weight 200..700)
    "slab": "abrilfatface/AbrilFatface-Regular.ttf",                 # fat newspaper serif
    "type": "specialelite/SpecialElite-Regular.ttf",                 # typewriter
    "hand": "caveat/Caveat-Variable.ttf",                            # handwriting (weight 400..700)
    "marker": "permanentmarker/PermanentMarker-Regular.ttf",         # felt pen
    "serif_i": "dmserifdisplay/DMSerifDisplay-Italic.ttf",           # quotes
}


@lru_cache(maxsize=256)
def font(name, size, weight=None):
    """A font from FONTS; size in px, weight only for cond and hand."""
    if name not in FONTS: raise ValueError(f"there is no font {name!r}; there are {', '.join(FONTS)}")
    f = ImageFont.truetype(str(FONT_DIR / FONTS[name]), max(1, round(size)))
    if weight is not None: f.set_variation_by_axes([weight])
    return f


def text(line, name, size, color=(20, 20, 20), pad=0, tracking=0, weight=None):
    """One line of text as a sprite. Its height is the font's line box plus pad on both sides, whatever the letters,
    so lines set below each other keep their baselines. tracking = extra px between letters."""
    f = font(name, size, weight); up, down = f.getmetrics()
    xs, x = [], 0.0
    for i, ch in enumerate(line):                                       # advance incl. kerning with the next letter
        xs.append(x); pair = line[i:i + 2]
        x += (f.getlength(pair) - f.getlength(pair[1]) if len(pair) == 2 else f.getlength(ch)) + tracking
    slack = round(size * 0.12)                                          # room for swashes past the last advance
    mask = Image.new("L", (max(1, int(np.ceil(x - (tracking if line else 0))) + slack + 2 * pad), up + down + 2 * pad), 0)
    pen = ImageDraw.Draw(mask)
    if tracking:
        for ch, at in zip(line, xs): pen.text((pad + at, pad), ch, font=f, fill=255)
    else:
        pen.text((pad, pad), line, font=f, fill=255)
    a = np.asarray(mask, np.float32)[..., None] / 255
    return np.concatenate((a * (np.array(color, np.float32) / 255), a), axis=2).astype(np.float32)
