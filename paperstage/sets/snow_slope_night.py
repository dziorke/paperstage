r"""Set: a snow slope at night, two mountain ridges behind it.

Contains: a snow slope with optional footprints, a starry paper sky, a cut-paper moon,
two jagged paper mountain ridges (RIDGES), mist, the night light rig (low moon behind-left, cool moonlit fill, ambient, haze) and
camera presets for 16:9 and 9:16. No story props (tents, people, tags): the film script adds those.

    SN = R.load_set("snow_slope_night")
    SN.light(st); SN.build(st, prints=SN.prints_along(my_trail, -2.4, 3.4))
    cam = SN.camera("wide", st);  torch = SN.torch()      # presets: wide, high, low

Preview:  python -m paperstage.sets.snow_slope_night   -> snow_slope_night.png next to this file
"""
import math
import sys

import cv2
import numpy as np

from . import picture
from .. import ink, paper, stage as R

NAME = "snow_slope_night"
TAGS = ["snow", "night", "mountain", "slope", "moon", "outdoor", "cold"]

EXTENT = (-9, 12.5, -11, 4.5)       # snow floor x0, x1, z0, z1 (camera looks toward -z, the slope rises away);
                                    # reaches past every preset's horizon (16:9 sees to x ~ +12 on the right)
SLOPE = 0.12                        # height = SLOPE * -z (+ broad undulation)
STAGE_CENTRE = (0.35, -3.0)         # where the main prop goes (x, z): lit well, ridges framed behind it
TORCH = np.array([3.3, 2.35, 3.0])            # where torch() is held: front right, above


# ------------------------------------------------------------------ sprites
def sky_sprite(w=4000, h=1500, seed=4):
    r = np.random.default_rng(seed)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, mid, low = np.array([7, 10, 22], np.float32), np.array([18, 26, 50], np.float32), np.array([52, 64, 96], np.float32)
    col = np.where(y < 0.55, top + (mid - top) * (y / 0.55), mid + (low - mid) * ((y - 0.55) / 0.45)) / 255
    col = np.broadcast_to(col, (h, w, 3)).copy()
    fib = cv2.resize(r.normal(0, 1, (h // 60, w // 60)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    col *= (1 + 0.05 * fib)[..., None]
    stars = np.zeros((h, w), np.float32)
    for _ in range(900):                                         # pinholes in the paper
        x, yy = int(r.integers(0, w)), int(r.integers(0, int(h * 0.62)))
        cv2.circle(stars, (x, yy), int(r.choice([1, 1, 1, 2, 2, 3])), float(r.uniform(0.35, 1.0)), -1, cv2.LINE_AA)
    stars = cv2.GaussianBlur(stars, (0, 0), 0.8)
    col = col + stars[..., None] * np.array([0.95, 0.95, 1.0], np.float32) * 1.6
    out = np.ones((h, w, 4), np.float32); out[..., :3] = np.clip(col, 0, 1)
    return out


def moon_sprite(d=420):
    def draw(c):
        c.arc(d / 2, d / 2, d / 2 - 4, 0, 2 * math.pi)
        c.set_source(ink.radial(d * 0.42, d * 0.40, d * 0.05, d * 0.5, [(0, (240, 236, 222)), (1, (196, 194, 184))])); c.fill()
        rr = np.random.default_rng(3)
        for _ in range(9):
            x, y, s = rr.uniform(d * .2, d * .8), rr.uniform(d * .2, d * .8), rr.uniform(d * .04, d * .1)
            c.arc(x, y, s, 0, 2 * math.pi); c.set_source_rgba(0.45, 0.45, 0.48, 0.25); c.fill()
    return paper.cut_out(ink.draw(d, d, draw, ss=2), edge=12, seed=9)


# The two ridges. x0..x1: world span of the card; skyline: (world x, y) control points, y = 0 top .. 1 bottom of the
# drawing. The snow hides everything below y ~ 0.83, so every skyline starts and ends at 1.0: a mountain slopes into
# the ground at both ends and no card edge can show. summits: world x of the crests that get snow gullies.
RIDGES = {
    "ridge_l": dict(x0=-11.0, x1=1.8, ppm=240, z=-9.9, tone=[(0, (96, 112, 148)), (1, (56, 68, 96))], yaw=1.5, bend=0.02, seed=2,
                    skyline=((-11.0, 1.0), (-10.1, 0.82), (-9.0, 0.54), (-8.2, 0.61), (-7.0, 0.36), (-5.8, 0.10),
                             (-4.9, 0.36), (-4.2, 0.31), (-3.4, 0.54), (-2.6, 0.28), (-1.9, 0.45), (-1.1, 0.34),
                             (-0.3, 0.18), (0.25, 0.40), (0.75, 0.62), (1.35, 0.92), (1.8, 1.0)),
                    summits=(-9.0, -5.8, -2.6, -0.3)),
    "ridge_r": dict(x0=-2.0, x1=12.2, ppm=282, z=-9.0, tone=[(0, (70, 80, 104)), (1, (34, 40, 58))], yaw=-3.0, bend=0.03, seed=7,
                    skyline=((-2.0, 1.0), (-1.55, 0.92), (-0.9, 0.70), (-0.3, 0.52), (0.1, 0.49), (0.68, 0.22),
                             (1.4, 0.46), (2.2, 0.33), (3.15, 0.06), (4.0, 0.37), (4.8, 0.47), (5.8, 0.30),
                             (6.8, 0.55), (7.8, 0.46), (9.2, 0.64), (10.9, 0.84), (12.2, 1.0)),
                    summits=(0.68, 3.15, 5.8, 7.8)),
}
RIDGE_H = 700                                                    # drawing height (px)


def ridge_sprite(name):
    """A dark, jagged cut-paper ridge with tapered snow gullies running down from its summits."""
    R_ = RIDGES[name]; ppm, x0, x1, h = R_["ppm"], R_["x0"], R_["x1"], RIDGE_H
    w = int(round((x1 - x0) * ppm))
    r = np.random.default_rng(R_["seed"])
    kx, ky = np.array(R_["skyline"]).T
    xs = np.linspace(0, w, w // 26 + 1)
    top = np.interp(xs, (kx - x0) * ppm, ky)
    top = top + r.normal(0, 0.016, xs.size) * np.clip((0.90 - top) / 0.25, 0, 1)      # jagged crest, smooth feet
    top = np.clip(top, 0.04, 1.0) * h

    def outline(c):
        c.move_to(0, h)
        for x, y in zip(xs, top): c.line_to(x, y)
        c.line_to(w, h); c.close_path()

    def gully(c, sx, side, length, width, slant):
        """A wedge of snow: wide under the crest, ending in a point, bending down the flank it starts on."""
        sy = float(np.interp(sx, xs, top)) + 9
        t = np.linspace(0, 1, 9)
        cx = sx + side * slant * length * (0.75 * t + 0.25 * t * t)
        cx[1:-1] += r.normal(0, width * 0.16, t.size - 2)
        cy = sy + length * t
        half = 0.5 * width * (1 - t) ** 0.85
        c.move_to(cx[0] - half[0], cy[0] - 6)
        for x, y, d in zip(cx, cy, half): c.line_to(x - d, y)
        for x, y, d in zip(cx[::-1], cy[::-1], half[::-1]): c.line_to(x + d, y)
        c.line_to(cx[0] + half[0], cy[0] - 6); c.close_path(); c.fill()

    def draw(c):
        outline(c)
        c.set_source(ink.linear(0, 0, 0, h, R_["tone"])); c.fill()
        c.save(); outline(c); c.clip()                           # snow stays inside the cut-out
        c.set_source_rgba(0.80, 0.84, 0.92, 0.82)
        for px in R_["summits"]:
            sx = (px - x0) * ppm; drop = h * 0.80 - float(np.interp(sx, xs, top))     # crest -> snow line
            # (offset from the summit m, side, length as a part of the drop, width m)
            for off, side, ln, wd in ((-0.30, -1, 0.42, 0.13), (0.03, 1, 0.66, 0.17), (0.46, 1, 0.36, 0.11)):
                gully(c, sx + (off + r.uniform(-0.05, 0.05)) * ppm, side, drop * ln * r.uniform(0.85, 1.1),
                      wd * ppm, r.uniform(0.38, 0.52))
        c.restore()
    return paper.cut_out(ink.draw(w, h, draw, ss=1), edge=14, seed=R_["seed"])


def sprites():
    return dict(sky=sky_sprite(), moon=moon_sprite(), ridge_l=ridge_sprite("ridge_l"), ridge_r=ridge_sprite("ridge_r"))


# ------------------------------------------------------------------ footprints (the film decides where)
def prints_along(trail_x, z0, z1, lanes=((-0.20, 0.47), (0.0, 0.44), (0.21, 0.50)), seed=12,
                 pressure=(0.95, -1.15)):
    """Lanes of alternating left/right prints along x = trail_x(z), from z0 (far) to z1 (near).
    lanes: (offset from the trail, stride). pressure: (a, b) -> a + b * u over the trail (u = 0 far .. 1 near)."""
    r = np.random.default_rng(seed); out = []
    for lane, (off, stride) in enumerate(lanes):
        z, side = z0 + r.uniform(0, 0.1) + 0.04 * lane, (1 if lane % 2 else -1)
        while z < z1:
            xc = trail_x(z) + off
            dz = 0.05; tx = (trail_x(z + dz) - trail_x(z - dz)) / (2 * dz)
            a = math.atan2(tx, 1.0) + math.radians(r.uniform(-7, 7)) + side * math.radians(5)
            u = (z - z0) / max(z1 - z0, 1e-6)
            out.append(dict(x=xc + side * 0.075 + r.uniform(-0.02, 0.02), z=z, dir=(math.sin(a), math.cos(a)), side=side,
                            pressure=float(np.clip(pressure[0] + pressure[1] * u + r.uniform(-0.15, 0.15), -0.6, 1.0)),
                            scale=float(r.uniform(0.92, 1.02))))
            z += stride * r.uniform(0.92, 1.08); side = -side
    return out


# ------------------------------------------------------------------ build + light
MOON_X = {"169": -3.4, "916": -2.2}                             # moon sprite x per frame shape (whole in the narrow frame)


def build(st, S=None, prints=(), res=(5504, 4096), lug=0.0, exaggerate=2.2, moon_x=None):
    """Snow floor (with the given prints), sky, moon, two ridges. Returns the set's cards.
    moon_x: where the moon sprite hangs (default per aspect, MOON_X); the moonlight direction does not change."""
    S = S or sprites()
    if moon_x is None: moon_x = MOON_X[aspect_key(st)]
    st.add_snow(extent=EXTENT, res=res, slope=SLOPE, prints=prints, lug=lug, exaggerate=exaggerate)
    sky = st.card(S["sky"], 0.0, -10.4, 30.0, bend=0.10, sink=0.3, lit=0.0, emit=1.0, shadow=False, foot=False, layers=1, foot_ao=0.0, fill=0.0)
    moon = st.card(S["moon"], moon_x, -10.2, 0.95, y=3.05, lit=0.0, emit=1.25, shadow=False, foot=False, layers=3, thick=0.02, bend=0.0,
                   foot_ao=0.0, fill=0.0)
    def ridge(name, **kw):
        g = RIDGES[name]
        return st.card(S[name], (g["x0"] + g["x1"]) / 2, g["z"], g["x1"] - g["x0"], sink=0.5, bend=g["bend"], yaw=g["yaw"],
                       trans=0.0, fill=0.5, **kw)
    rl = ridge("ridge_l", lit=0.7)
    rr = ridge("ridge_r", lit=0.8)
    return dict(sky=sky, moon=moon, ridge_l=rl, ridge_r=rr)


def torch(k=1.0, aim=None):
    """A flashlight from the front right on the middle of the slope, or on aim; k = strength, 0 leaves only the moon."""
    aim = (STAGE_CENTRE[0], 0.6, STAGE_CENTRE[1]) if aim is None else aim
    return R.Torch(TORCH, aim, cone=15.0, intensity=20.0 * k)


def light(st):
    """The night rig: low moon behind-left (long shadows toward the camera, grazing light on the prints), a cool
    moonlit fill from the front so props facing the camera still read (cards take it fully, the snow a little),
    blue ambient, haze, mist in front of the ridges. torch() is extra."""
    st.moon_dir = st_normalize((-0.62, 0.40, -0.67)); st.moon_col = np.array((0.42, 0.52, 0.85)) * 0.75
    st.fill_dir = st_normalize((0.28, 0.42, 0.86)); st.fill_col = np.array((0.105, 0.135, 0.235))
    st.fill_ground = 0.22; st.fill_mesh = 0.8
    st.amb_sky = np.array((0.030, 0.042, 0.085)); st.amb_ground = np.array((0.030, 0.034, 0.048))
    st.haze_col = np.array((0.020, 0.028, 0.055)); st.haze_k = 0.04
    st.mist_k = 0.28; st.mist_depth = (7.0, 12.0); st.mist_speed = 0.35; st.mist_tint = (0.40, 0.48, 0.66)
    st.exposure = 1.15; st.beam = 0.0; st.beam_near = 3.0; st.beam_core = 0.45


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Ground": f"snow rising to the back, about y = {SLOPE:g} * -z; `st.snow.height(x, z)` gives it exactly, and a card without `y=` stands on it",
    "Snow floor": f"x {EXTENT[0]:g} to {EXTENT[1]:g}, z {EXTENT[2]:g} to {EXTENT[3]:g}",
    "Place for the main thing": f"x {STAGE_CENTRE[0]:g}, z {STAGE_CENTRE[1]:g}",
    "Mountain ridges": f"z {RIDGES['ridge_l']['z']:g} and {RIDGES['ridge_r']['z']:g}",
    "Moon": f"x {MOON_X['916']:g} upright, {MOON_X['169']:g} wide",
}


# ------------------------------------------------------------------ camera presets (eye, target, vertical fov)
CAMERAS = {
    "169": {
        "wide":  dict(eye=(-0.70, 1.15, 4.6), target=(0.10, 0.50, -2.8), fov=38.0),   # the whole slope, ridges behind
        "high":  dict(eye=(0.30, 1.60, 2.2), target=(0.37, 0.60, -3.0), fov=38.0),    # over the trail onto the centre
        "low":   dict(eye=(-0.40, 0.45, 2.2), target=(0.35, 0.55, -3.0), fov=40.0),   # snow-level, prints in the foreground
    },
    "916": {
        "wide":  dict(eye=(-0.45, 1.55, 5.0), target=(0.15, 0.55, -2.8), fov=66.0),
        "high":  dict(eye=(0.30, 1.95, 2.6), target=(0.37, 0.55, -3.0), fov=66.0),
        "low":   dict(eye=(-0.20, 0.55, 2.6), target=(0.35, 0.75, -3.0), fov=68.0),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    a, b = R.preset(CAMERAS, st, name); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = R.preset(CAMERAS, st, name); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=None):
    """Some of the cameras side by side, as a PNG file next to this one."""
    trail = lambda z: 0.35 - 0.75 * (z + 2.55) / 5.6
    picture(sys.modules[__name__], (("169", "wide", 0), ("169", "low", 0), ("169", "high", 0), ("916", "wide", 0)), torch(0), path, prints=prints_along(trail, -2.45, 3.4))


if __name__ == "__main__":
    preview()
