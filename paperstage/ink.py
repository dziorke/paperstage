"""Sprites: drawing them with cairo, and the few array operations everything else is built on.

A sprite is a float32 array (height, width, 4), RGB multiplied by alpha, 0..1, top row first.
Colours are written as 0..255 triples.
"""
import contextlib

import cairo
import cv2
import numpy as np

_detail = 1.0


def colour(rgb):
    """0..255 triple -> three floats for cairo."""
    return tuple(v / 255 for v in rgb[:3])


def _stops(pattern, stops):
    for at, rgb, *alpha in stops:
        pattern.add_color_stop_rgba(at, *colour(rgb), alpha[0] if alpha else 1.0)
    return pattern


def linear(x0, y0, x1, y1, stops):
    """Gradient along a line. stops: (offset 0..1, rgb) or (offset, rgb, alpha)."""
    return _stops(cairo.LinearGradient(x0, y0, x1, y1), stops)


def radial(cx, cy, r0, r1, stops):
    """Gradient from a circle of radius r0 out to r1; stops as in linear."""
    return _stops(cairo.RadialGradient(cx, cy, r0, cx, cy, r1), stops)


def round_rect(c, x, y, w, h, r):
    """Adds the path; fill or stroke it yourself."""
    r = max(0.0, min(r, w / 2, h / 2)); q = np.pi / 2
    c.new_sub_path()
    for k, (cx, cy) in enumerate(((x + w - r, y + r), (x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r))):
        c.arc(cx, cy, r, (k - 1) * q, k * q)
    c.close_path()


@contextlib.contextmanager
def detail(k):
    """Sprites drawn inside this block come out k times larger (same layout), for props seen close up.
    Only for props that do not address their sprite in pixels afterwards."""
    global _detail
    before, _detail = _detail, float(k)
    try: yield
    finally: _detail = before


def draw(w, h, paint, ss=1):
    """A w x h sprite painted by paint(context) in w x h units. ss = supersampling per side."""
    pw, ph = round(w * _detail), round(h * _detail)
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw * ss, ph * ss)
    c = cairo.Context(surface); c.scale(pw * ss / w, ph * ss / h)
    paint(c)
    surface.flush()
    px = np.ndarray((ph * ss, pw * ss, 4), np.uint8, surface.get_data(), strides=(surface.get_stride(), 4, 1))
    px = px[..., (2, 1, 0, 3)].astype(np.float32) / 255
    return cv2.resize(px, (pw, ph), interpolation=cv2.INTER_AREA) if ss > 1 else px


def opaque(rgb):
    """(h, w, 3) colour 0..1 -> sprite without transparency."""
    return np.dstack((np.clip(rgb, 0, 1), np.ones(rgb.shape[:2]))).astype(np.float32)


def load(path):
    """An image file as a sprite."""
    im = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None: raise ValueError(f"not a readable image: {path}")
    im = im.astype(np.float32) / np.iinfo(im.dtype).max
    if im.ndim == 2: im = im[..., None]
    if im.shape[2] == 1: im = np.repeat(im, 3, axis=2)
    alpha = im[..., 3:4] if im.shape[2] == 4 else np.ones_like(im[..., :1])
    return np.concatenate((im[..., 2::-1] * alpha, alpha), axis=2)


def over(dst, src, x, y):
    """Lay src on dst with its top-left corner at (x, y), in place, cut off at dst's border. Returns dst."""
    x, y = int(x), int(y); h, w = src.shape[:2]
    top, left = max(0, -y), max(0, -x); bottom, right = min(h, dst.shape[0] - y), min(w, dst.shape[1] - x)
    if bottom > top and right > left:
        s = src[top:bottom, left:right]; d = dst[y + top:y + bottom, x + left:x + right]
        d *= 1 - s[..., 3:]; d += s if dst.shape[2] == 4 else s[..., :3]
    return dst


def turn(sprite, degrees, scale=1.0):
    """The sprite rotated clockwise about its middle, on a canvas just large enough."""
    h, w = sprite.shape[:2]; a = np.radians(degrees); c, s = np.cos(a) * scale, np.sin(a) * scale
    W, H = int(np.ceil(abs(w * c) + abs(h * s))) + 2, int(np.ceil(abs(w * s) + abs(h * c))) + 2
    m = np.array([[c, -s, W / 2 - c * w / 2 + s * h / 2], [s, c, H / 2 - s * w / 2 - c * h / 2]])
    return cv2.warpAffine(sprite, m, (W, H), flags=cv2.INTER_AREA if scale < 0.6 else cv2.INTER_LINEAR)


def fit(sprite, width):
    """The sprite scaled to `width` px."""
    h, w = sprite.shape[:2]; size = int(round(width)), max(1, int(round(h * width / w)))
    return cv2.resize(sprite, size, interpolation=cv2.INTER_AREA if width < w else cv2.INTER_CUBIC)


def trim(sprite, margin=0):
    """Cut off fully transparent borders."""
    ys, xs = np.nonzero(sprite[..., 3] > 0.01)
    if not len(ys): return sprite
    a, b = max(0, ys.min() - margin), max(0, xs.min() - margin)
    return sprite[a:ys.max() + 1 + margin, b:xs.max() + 1 + margin].copy()


def noise(w, h, cell, seed, octaves=3):
    """Smooth noise, about -1..1; cell = size of the coarsest blobs in px."""
    r = np.random.default_rng(seed); total, weight = np.zeros((h, w), np.float32), 0.0
    for k in range(octaves):
        size = max(1, int(cell) >> k); amp = 0.5 ** k
        g = r.normal(0, 1, (max(2, h // size), max(2, w // size))).astype(np.float32)
        total += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC); weight += amp
    return total / weight


def wander(n, step, seed):
    """A smooth random line of n values, about -1..1, changing direction roughly every `step` samples."""
    r = np.random.default_rng(seed); k = max(2, int(np.ceil(n / max(step, 1))) + 1)
    return np.interp(np.linspace(0, k - 1, n), np.arange(k), r.uniform(-1, 1, k)).astype(np.float32)


def to_bytes(sprite, background=(0, 0, 0)):
    """Sprite on a plain background as uint8 RGB (for saving a look at it)."""
    rgb = sprite[..., :3] + (1 - sprite[..., 3:]) * np.array(colour(background), np.float32)
    return (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
