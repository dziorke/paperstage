"""Paper things: torn sheets, cut-outs, tags, ransom lettering, prints, documents, pins, tape and felt-pen marks.

Torn edges are made the way paper tears: the printed face ends a little earlier than the white core below it, and both
edges wander on their own. Cut-outs use the distance to the drawing, so the margin has an even width with a slight
hand wobble.
"""
import math

import cv2
import numpy as np

from . import ink
from .lettering import text

CREAM, WHITE, BLACK = (232, 224, 204), (240, 236, 226), (22, 22, 28)
YELLOW, RED = (236, 214, 40), (184, 24, 32)
CORE = (244, 240, 230)                      # the inside of torn paper


# ---------------------------------------------------------------- sheets
def _grain(w, h, seed):
    """Brightness of plain paper, about 1: soft clouds and short fibres."""
    r = np.random.default_rng(seed)
    fibres = cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), sigmaX=2.2, sigmaY=0.7)
    return 1 + 0.018 * ink.noise(w, h, 90, seed + 1) + 0.05 * fibres


def _torn(w, h, pad, tear, seed, inset=0.0):
    """Coverage (h + 2 pad, w + 2 pad) of a w x h rectangle whose sides wander by about `tear` px."""
    H, W = h + 2 * pad, w + 2 * pad
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)

    def side(n, k):
        coarse, fine = ink.wander(n, 13, seed + 10 * k), ink.wander(n, 3.5, seed + 10 * k + 1)
        return tear * (0.75 * coarse + 0.45 * fine) + inset

    top, bottom, left, right = side(W, 1), side(W, 2), side(H, 3), side(H, 4)
    depth = np.minimum(np.minimum(y - pad - top[None], pad + h - bottom[None] - y),
                       np.minimum(x - pad - left[:, None], pad + w - right[:, None] - x))
    return np.clip(depth + 0.5, 0, 1)


def sheet(w, h, color=CREAM, seed=0, tear=2.0):
    """A torn piece of paper about w x h px, on a slightly larger canvas."""
    w, h = int(w), int(h); pad = int(math.ceil(1.6 * tear)) + 3
    body = _torn(w, h, pad, tear, seed)
    face = np.minimum(_torn(w, h, pad, tear, seed + 500, inset=0.9 * tear), body)[..., None]
    tone = _grain(w + 2 * pad, h + 2 * pad, seed)[..., None]
    rgb = (np.array(ink.colour(color)) * face + np.array(ink.colour(CORE)) * (1 - face)) * tone
    return np.dstack((np.clip(rgb, 0, 1) * body[..., None], body)).astype(np.float32)


def print_on(base, sprite, x, y):
    """Print a sprite onto a sheet, in place: it never reaches past the paper. Returns the sheet."""
    paper = base[..., 3:].copy(); ink.over(base, sprite, x, y)
    keep = np.minimum(1, paper / np.maximum(base[..., 3:], 1e-4)); base *= keep
    return base


def cut_out(sprite, edge=8, seed=1, white=(0.93, 0.91, 0.86)):
    """The sprite as if cut from paper with scissors: a margin about `edge` px wide in the tone `white` (0..1).
    The canvas grows by edge + 6 px on every side."""
    pad = edge + 6
    art = cv2.copyMakeBorder(sprite, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    h, w = art.shape[:2]
    gap = cv2.distanceTransform((art[..., 3] < 0.5).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_5)
    gap = cv2.GaussianBlur(gap, (0, 0), 1.6)                              # scissors do not follow every small corner
    hand = edge * (0.92 + 0.09 * ink.noise(w, h, 34, seed + 77, octaves=2))
    margin = np.maximum(np.clip(hand - gap + 0.5, 0, 1), art[..., 3])[..., None]
    card = np.concatenate((margin * np.array(white, np.float32), margin), axis=2).astype(np.float32)
    return card * (1 - art[..., 3:]) + art


# ---------------------------------------------------------------- tags and lettering
def tag(words, size=56, color=YELLOW, ink_color=BLACK, font="cond", weight=500, seed=None):
    """A torn strip with one line of text."""
    seed = sum(map(ord, words)) if seed is None else seed
    t = ink.trim(text(words, font, size, ink_color, tracking=round(size * 0.05), weight=weight if font == "cond" else None))
    s = sheet(t.shape[1] + size * 0.8, t.shape[0] + size * 0.75, color, seed, tear=max(1.2, size / 28))
    return print_on(s, t, (s.shape[1] - t.shape[1]) // 2, (s.shape[0] - t.shape[0]) // 2)


def dark_tag(words, size=56, **kw):
    """The same strip in black with white letters."""
    return tag(words, size, color=BLACK, ink_color=WHITE, **kw)


# (font, height of the letter, paper, ink): a title walks through a shuffled deck of these
_SCRAPS = [("anton", 1.00, WHITE, BLACK), ("slab", 0.98, BLACK, WHITE), ("anton", 0.96, YELLOW, BLACK), ("type", 1.02, WHITE, BLACK),
           ("slab", 0.94, YELLOW, BLACK), ("cond", 1.00, BLACK, YELLOW), ("type", 0.96, CREAM, BLACK), ("slab", 1.00, CREAM, BLACK)]
_ACCENTS = [("slab", 1.02, RED, WHITE), ("anton", 0.98, RED, WHITE)]


def scrap(letter, size, style, seed):
    """One letter cut from a paper: (sprite, tilt in degrees, vertical offset in px)."""
    name, k, paper, color = style; r = np.random.default_rng(seed)
    t = ink.trim(text(letter, name, size * k, color, weight=700 if name == "cond" else None))
    side, high = size * r.uniform(0.15, 0.24), size * r.uniform(0.17, 0.30)
    # short marks (. , ' -) keep the place they have in a line of capitals
    cap = ink.trim(text("H", name, size * k, color)).shape[0]
    s = sheet(t.shape[1] + 2 * side, max(cap, t.shape[0]) + 2 * high, paper, seed, tear=max(1.0, size / 60))
    y = {"'": high, "\u2019": high, ".": high + cap - t.shape[0], ",": high + cap - 0.7 * t.shape[0]}.get(letter, (s.shape[0] - t.shape[0]) / 2)
    print_on(s, t, (s.shape[1] - t.shape[1]) // 2, y)
    return s, r.uniform(-5, 5), r.uniform(-0.05, 0.05) * size


def scraps(line, size, seed=0, accent=False):
    """The letters of one line: [(sprite, centre x, centre y, tilt)] round (0, 0), and the line's width.
    accent adds red papers. Neighbours never share a style."""
    r = np.random.default_rng(seed); deck, last = [], None
    placed, x = [], 0.0
    for i, ch in enumerate(line):
        if ch == " ": x += size * 0.36; continue
        if not deck: deck = list(r.permutation(len(_SCRAPS) + (2 * len(_ACCENTS) if accent else 0)))
        k = next((d for d in deck if d != last), deck[0]); deck.remove(k); last = k
        style = _SCRAPS[k] if k < len(_SCRAPS) else _ACCENTS[(k - len(_SCRAPS)) % len(_ACCENTS)]
        s, tilt, dy = scrap(ch, size, style, 1000 * seed + i)
        w = s.shape[1] - 0.10 * size
        placed.append((s, x + w / 2, dy, tilt)); x += w
    return [(s, cx - x / 2, dy, tilt) for s, cx, dy, tilt in placed], x


def ransom(line, size=120, seed=0, accent=False):
    """A whole line of cut letters as one sprite (for a card in the set; for the screen see overlay.Title)."""
    parts, width = scraps(line, size, seed, accent)
    h = max(max(s.shape[:2]) for s, *_ in parts) + size // 2
    out = np.zeros((int(h), int(width + size), 4), np.float32)
    for s, x, y, tilt in parts:
        t = ink.turn(s, tilt); ink.over(out, t, out.shape[1] / 2 + x - t.shape[1] / 2, h / 2 + y - t.shape[0] / 2)
    return ink.trim(out, 2)


# ---------------------------------------------------------------- prints and documents
def photo_print(picture, label=None, w=420, seed=0, label_size=None):
    """A square-ish instant print: picture (a sprite, filled to the window), white border, typed label below."""
    m, foot = round(w * 0.06), round(w * 0.21); iw, ih = w - 2 * m, round((w - 2 * m) * 1.02); h = m + ih + foot
    tone = _grain(w, h, seed)[..., None]
    out = ink.opaque(np.array(ink.colour((240, 236, 226))) * tone)
    ph, pw = picture.shape[:2]; k = max(iw / pw, ih / ph)
    p = cv2.resize(picture, (math.ceil(pw * k), math.ceil(ph * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR)
    y0, x0 = (p.shape[0] - ih) // 3, (p.shape[1] - iw) // 2; p = p[y0:y0 + ih, x0:x0 + iw]
    window = out[m:m + ih, m:m + iw]; window[:] = p + window * 0.35 * (1 - p[..., 3:]); window[..., 3] = 1
    yy, xx = np.mgrid[0:ih, 0:iw].astype(np.float32)                    # the picture lies a little deeper than the border
    rim = np.minimum(np.minimum(xx, iw - 1 - xx), np.minimum(yy, ih - 1 - yy))
    window[..., :3] *= (0.80 + 0.20 * np.clip(rim / 5, 0, 1))[..., None]
    if label:
        t = ink.trim(text(label, "type", label_size or w * 0.085, (40, 36, 34), tracking=1))
        if t.shape[1] > iw: t = ink.fit(t, iw)
        ink.over(out, t, (w - t.shape[1]) // 2, m + ih + (foot - t.shape[0]) // 2)
    return out


def document(title=None, subtitle=None, w=760, h=1000, seed=0, rows=16, note=None):
    """A torn page: heading, double rule, then grey bars in place of text (nothing invented to read)."""
    r = np.random.default_rng(seed); s = sheet(w, h, (238, 232, 216), seed, tear=2.4)
    W, m, y = s.shape[1], round(w * 0.08), round(h * 0.07)
    for words, name, size in ((title, "cond", h * 0.062), (subtitle, "type", h * 0.040)):
        if not words: continue
        t = ink.trim(text(words, name, size, (34, 28, 26), tracking=round(size * 0.05), weight=700 if name == "cond" else None))
        if t.shape[1] > w - 2 * m: t = ink.fit(t, w - 2 * m)
        print_on(s, t, (W - t.shape[1]) // 2, y); y += t.shape[0] + round(h * 0.022)
    step = (h * 0.93 - y) / (rows + 1)

    def lines(c):
        c.set_source_rgba(0.18, 0.14, 0.12, 0.9); c.set_line_width(max(1.5, h * 0.003))
        for k in (0, 1): c.move_to(m, y + 7 * k); c.line_to(W - m, y + 7 * k); c.stroke()
        c.set_source_rgba(0.45, 0.38, 0.28, 0.30)
        for i in range(rows):
            ends = r.uniform(0.55, 0.78) if i % 5 == 4 else r.uniform(0.92, 1.0)
            c.rectangle(m, y + (i + 1) * step, (W - 2 * m) * ends, max(3, step * 0.30)); c.fill()

    print_on(s, ink.draw(W, s.shape[0], lines), 0, 0)
    if note:
        t = ink.trim(text(note, "cond", h * 0.024, (150, 128, 84), tracking=3)); print_on(s, t, W - m - t.shape[1], s.shape[0] - round(h * 0.055))
    return s


def rubber_stamp(words, size=80, color=(160, 28, 32), seed=0):
    """Capitals in a double frame with patchy ink."""
    t = ink.trim(text(words, "cond", size, color, tracking=round(size * 0.06), weight=700)); th, tw = t.shape[:2]
    w, h = tw + round(size * 0.9), th + round(size * 0.8)

    def frame(c):
        c.set_source_rgb(*ink.colour(color))
        for inset, line in ((size * 0.05, size * 0.06), (size * 0.16, size * 0.02)):
            c.set_line_width(line); ink.round_rect(c, inset, inset, w - 2 * inset, h - 2 * inset, size * 0.1); c.stroke()

    s = ink.over(ink.draw(w, h, frame, ss=2), t, (w - tw) // 2, (h - th) // 2)
    return s * np.clip(0.82 + 0.5 * ink.noise(w, h, size // 5, seed), 0, 0.95)[..., None]


# ---------------------------------------------------------------- small things
def pin(d=56, color=(196, 30, 34)):
    """The head of a push pin from the front."""
    def paint(c):
        c.arc(d / 2, d / 2, d * 0.44, 0, 2 * math.pi)
        c.set_source(ink.radial(d * 0.40, d * 0.36, 0, d * 0.5, [(0, [min(255, v + 70) for v in color]), (0.5, color), (1, [v * 0.5 for v in color])])); c.fill()
        c.arc(d * 0.38, d * 0.34, d * 0.07, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.75); c.fill()
    return ink.draw(d, d, paint, ss=2)


def tape(w=150, h=44, seed=0, color=(226, 214, 172)):
    """See-through tape with toothed ends."""
    r = np.random.default_rng(seed); n = max(4, h // 6)

    def paint(c):
        ys = np.linspace(0, h, n + 1)
        c.move_to(5 * r.random(), 0)
        for i, y in enumerate(ys): c.line_to(w - (6 if i % 2 else 0) - 2 * r.random(), y)
        for i, y in enumerate(ys[::-1]): c.line_to((6 if i % 2 else 0) + 2 * r.random(), y)
        c.close_path(); c.set_source(ink.linear(0, 0, 0, h, [(0, color, 0.72), (0.5, color, 0.58), (1, color, 0.70)])); c.fill()
    return ink.draw(w, h, paint, ss=2)


def pen_stroke(points, width=9, color=(226, 70, 44), seed=0, upto=1.0):
    """A felt-pen line through points (px), drawn up to the share `upto` of its length. Returns (sprite, x, y):
    lay the sprite with its top-left corner at (x, y)."""
    p = np.asarray(points, np.float64); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    n = max(8, int(d[-1] / 3)); at = np.linspace(0, d[-1], n)
    q = np.stack([np.interp(at, d, p[:, k]) for k in (0, 1)], 1) + np.stack([ink.wander(n, 14, seed + k) for k in (0, 1)], 1) * width * 0.12
    x0, y0 = np.floor(p.min(0) - 2 * width); w, h = np.ceil(p.max(0) + 2 * width - (x0, y0)).astype(int)
    thick = width * (1 + 0.16 * ink.wander(n, 9, seed + 5)); m = max(2, int(round(n * min(1.0, max(0.0, upto)))))

    def paint(c):
        c.set_source_rgb(*ink.colour(color)); c.set_line_cap(1)
        for i in range(m - 1): c.set_line_width(thick[i]); c.move_to(*(q[i] - (x0, y0))); c.line_to(*(q[i + 1] - (x0, y0))); c.stroke()
    return ink.draw(w, h, paint, ss=2) * 0.94, int(x0), int(y0)


def pen_ring(cx, cy, rx, ry, **kw):
    """A hand-drawn ring round something; its ends overlap."""
    a = np.radians(np.linspace(-110, 275, 60)); grow = np.linspace(1.0, 1.07, 60)
    return pen_stroke(np.stack([cx + rx * grow * np.cos(a), cy + ry * grow * np.sin(a)], 1), **kw)
