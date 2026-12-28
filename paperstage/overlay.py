"""Paper on the picture itself: titles, tags and pen marks laid over a finished frame."""
import math

import cv2
import numpy as np

from . import paper

WATCH = None              # stills.py puts a list here: everything drawn on the picture is noted in it


def land(u, frames=5):
    """Size of something slapped onto the picture, u frames after it appears: comes in large, dips a little, rests at 1."""
    if u >= frames: return 1.0
    x = max(0.0, u) / frames
    return 1 + 0.35 * (1 - x) ** 2 * math.cos(1.5 * math.pi * x)


def put(frame, sprite, x, y, scale=1.0, angle=0.0, alpha=1.0, anchor=(0.5, 0.5), shadow=0.35, drop=(5, 8), blur=6.0):
    """Lay a sprite on a uint8 or float RGB frame, in place, its anchor point at (x, y). angle in degrees, clockwise.
    shadow = darkness of the soft shadow, moved by drop px."""
    h, w = sprite.shape[:2]; a = math.radians(angle); c, s = math.cos(a) * scale, math.sin(a) * scale
    ax, ay = anchor[0] * w, anchor[1] * h
    m = np.array([[c, -s, x - c * ax + s * ay], [s, c, y - s * ax - c * ay]])
    corners = m @ np.array([[0, w, 0, w], [0, 0, h, h], [1, 1, 1, 1]], float)
    room = 3 * blur + max(map(abs, drop)) if shadow > 0 else 1
    x0, y0 = np.floor(corners.min(1) - room).astype(int); x1, y1 = np.ceil(corners.max(1) + room).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(frame.shape[1], x1), min(frame.shape[0], y1)
    if x1 <= x0 or y1 <= y0: return frame
    m[:, 2] -= x0, y0; size = (int(x1 - x0), int(y1 - y0))
    art = cv2.warpAffine(sprite, m, size, flags=cv2.INTER_LINEAR) * alpha
    part = frame[y0:y1, x0:x1].astype(np.float32)
    if shadow > 0:
        moved = m.copy(); moved[:, 2] += drop
        dark = cv2.GaussianBlur(cv2.warpAffine(sprite[..., 3], moved, size, flags=cv2.INTER_LINEAR), (0, 0), blur)
        part *= 1 - shadow * alpha * dark[..., None]
    part = part * (1 - art[..., 3:]) + art[..., :3] * 255
    frame[y0:y1, x0:x1] = np.clip(part + (0.5 if frame.dtype == np.uint8 else 0), 0, 255)
    return frame


class Title:
    """Ransom lettering on screen. lines: one or more strings, each shrunk to `width` px if needed. The letters land one
    after another from frame `start`, `every` frames apart (every=0: all there at once), and shift a hair every
    `restless` frames as in stop motion."""

    def __init__(self, lines, y, size=110, x=None, width=960, start=0, every=2, seed=0, accent=True, restless=6, frame_width=1080):
        lines = [lines] if isinstance(lines, str) else list(lines)
        self.x = frame_width / 2 if x is None else x; self.name = " / ".join(lines)
        self.start, self.every, self.restless, self.seed = start, every, restless, seed
        self.parts, self.box = [], [math.inf, math.inf, -math.inf, -math.inf]
        for i, line in enumerate(lines):
            parts, w = paper.scraps(line, size, seed + i, accent and i % 2 == 1 if len(lines) > 1 else accent)
            k = min(1.0, width / w)
            for s, px, py, tilt in parts:
                cx, cy = self.x + px * k, y + py * k; self.parts.append((s, cx, cy, tilt, k))
                rw, rh = s.shape[1] * k / 2, s.shape[0] * k / 2
                self.box = [min(self.box[0], cx - rw), min(self.box[1], cy - rh), max(self.box[2], cx + rw), max(self.box[3], cy + rh)]
            y += 1.42 * size * k

    def draw(self, frame, f):
        """Draws the title onto frame number f, in place; returns the frame."""
        if WATCH is not None and (f >= self.start or not self.every): WATCH.append(("title", self.name, self.box))
        for i, (s, x, y, tilt, k) in enumerate(self.parts):
            u = f - self.start - i * self.every
            if u < 0 and self.every: break
            r = np.random.default_rng((self.seed, i, max(0, f) // self.restless)) if self.restless else None
            dx, dy, da = r.uniform(-1, 1, 3) * (0.9, 0.9, 0.5) if r is not None else (0, 0, 0)
            put(frame, s, x + dx, y + dy, k * (land(u) if self.every else 1.0), tilt + da)
        return frame


class Sticker:
    """One sprite on the picture between two frames: lands at `start`, is gone from `end` on."""

    def __init__(self, sprite, x, y, start=0, end=None, scale=1.0, angle=0.0, pop=True, name=None):
        self.name = name
        self.sprite, self.x, self.y, self.start, self.end, self.scale, self.angle, self.pop = sprite, x, y, start, end, scale, angle, pop
        w, h = sprite.shape[1] * scale / 2, sprite.shape[0] * scale / 2; self.box = [x - w, y - h, x + w, y + h]

    def draw(self, frame, f):
        """Draws it onto frame number f if it is there now, in place; returns the frame."""
        if f < self.start or (self.end is not None and f >= self.end): return frame
        if WATCH is not None: WATCH.append(("sticker", self.name, self.box))
        return put(frame, self.sprite, self.x, self.y, self.scale * (land(f - self.start) if self.pop else 1.0), self.angle)
