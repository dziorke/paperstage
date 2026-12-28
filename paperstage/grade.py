"""The last touch on every picture: darker corners, film grain, paper fibre and a little dust.

The plates are made once per frame size. `Stage` uploads them and applies them on the GPU; `finish` does the same to an
array. A pixel becomes (value * vignette + grain) * fibre * dust.
"""
from functools import lru_cache

import cv2
import numpy as np

GRAINS, DUSTS = 4, 3                 # plates that take turns; dust changes every DUST_HOLD frames
DUST_HOLD = 8


@lru_cache(maxsize=4)
def vignette(w, h, strength=0.08):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    # distance from the middle in units of the half diagonal; the inner 45 % stay untouched
    d = np.hypot((x + 0.5) / w - 0.5, (y + 0.5) / h - 0.5) * np.sqrt(2)
    t = np.clip((d - 0.45) / 0.55, 0, 1)
    return (1 - strength * t * t * (3 - 2 * t)).astype(np.float32)


@lru_cache(maxsize=4)
def grain(w, h, scale=1.0, amount=1.7):
    """GRAINS plates of noise in levels (0..255 scale); clumps about 1.3 design px wide."""
    plates = []
    for k in range(GRAINS):
        g = np.random.default_rng(9100 + k).normal(0, 1, (h, w)).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 0.55 * scale)
        plates.append(g * (amount / g.std()))
    return plates


@lru_cache(maxsize=4)
def fibre(w, h, scale=1.0):
    """The tooth of the paper the picture is printed on: fine and still, about +-1 %."""
    r = np.random.default_rng(417)
    n = r.normal(0, 1, (h, w)).astype(np.float32)
    across, down = cv2.GaussianBlur(n, (0, 0), sigmaX=2.6 * scale, sigmaY=0.6 * scale), cv2.GaussianBlur(n, (0, 0), sigmaX=0.6 * scale, sigmaY=2.6 * scale)
    tooth = np.maximum(across, down); tooth = (tooth - tooth.mean()) / tooth.std()
    small = r.normal(0, 1, (max(2, h // 160), max(2, w // 160))).astype(np.float32)
    return 1 + 0.005 * tooth + 0.004 * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)


@lru_cache(maxsize=4)
def dust(w, h, scale=1.0):
    """DUSTS plates: a few faint dark specks and hairs."""
    plates = []
    for k in range(DUSTS):
        r = np.random.default_rng(660 + k); p = np.ones((h, w), np.float32)
        for _ in range(int(26 * w * h / (1080 * 1920 * scale * scale))):
            x, y = r.uniform(0, w), r.uniform(0, h)
            cv2.circle(p, (int(x * 16), int(y * 16)), int(r.uniform(0.5, 1.5) * scale * 16), float(r.uniform(0.80, 0.93)), -1, cv2.LINE_AA, shift=4)
        for _ in range(2):
            t = np.linspace(0, 1, 14); a = r.uniform(0, 2 * np.pi, 2); x, y = r.uniform(0, w), r.uniform(0, h); n = r.uniform(12, 34) * scale
            pts = np.stack([x + n * t * np.cos(a[0]) + n * 0.4 * t * t * np.cos(a[1]), y + n * t * np.sin(a[0]) + n * 0.4 * t * t * np.sin(a[1])], 1)
            cv2.polylines(p, [np.round(pts * 16).astype(np.int32)], False, 0.90, max(1, round(scale)), cv2.LINE_AA, shift=4)
        plates.append(p)
    return plates


def plates(w, h, scale=1.0):
    """(vignette, [grain], fibre, [dust]) for a frame of w x h real pixels."""
    return vignette(w, h), grain(w, h, scale), fibre(w, h, scale), dust(w, h, scale)


def turn_of(f):
    """Which grain and dust plate frame f uses."""
    return f % GRAINS, (f // DUST_HOLD) % DUSTS


def finish(frame, f, scale=1.0):
    """The same finish for a frame that did not come from a Stage: uint8 or float RGB in, uint8 out."""
    h, w = frame.shape[:2]; v, g, p, d = plates(w, h, scale); i, j = turn_of(f)
    out = (frame.astype(np.float32) * v[..., None] + g[i][..., None]) * (p * d[j])[..., None]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
