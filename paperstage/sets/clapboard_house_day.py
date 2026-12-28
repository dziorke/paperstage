r"""Set: a narrow New England clapboard town house on a summer morning, 1890s.

Contains: a two-and-a-half-storey gable-front house in drab clapboard with cream trim and dark shutters (`FACADE_Z`), a
panelled front door up three steps (`DOOR_X`), the long left side wall running back with a side door (`SIDE_Z`), whose
wooden screen leaf can stand ajar (`build(side_open=deg)`), a picket fence with a gate gap, a brick sidewalk and a dirt
street, two neighbour houses, a small barn behind, trees, a pale morning sky. No people, no story props, no text.

    HO = R.load_set("clapboard_house_day")
    S = HO.sprites(); HO.light(st); HO.build(st, S, side_open=0)
    cam = HO.move("hook", st, dur=4.0)(t);  torch = HO.torch()              # presets: hook, wide, door, side

Preview:  python -m paperstage.sets.clapboard_house_day   -> clapboard_house_day.png next to this file
"""
import math, os
import numpy as np, cv2

from .. import ink, paper, stage as R
from ..lock import gpu_lock

NAME = "clapboard_house_day"
TAGS = ["house", "exterior", "day", "morning", "summer", "clapboard", "town house", "victorian", "1880s", "1890s",
        "new england", "front door", "side door", "screen door", "picket fence", "street", "barn", "paper"]

# layout (metres; the camera looks toward -z)
FACADE_Z = -2.0
HOUSE_W, WALL_H, RIDGE_H = 6.0, 5.9, 8.7
DEPTH = 9.0                                  # the side wall runs from FACADE_Z back to FACADE_Z - DEPTH
PPM = 170
BASE_H = 0.55                                # foundation / floor level
DOOR_X = -1.75                               # front door centre
DOOR_W, DOOR_H = 1.05, 2.25
SIDE_Z = FACADE_Z - 4.2                      # side door centre
SIDE_W, SIDE_H = 0.95, 2.10
LEFT = -HOUSE_W / 2
FENCE_Z = -0.35
WALL, TRIM, SHUT = (158, 152, 122), (232, 226, 206), (54, 72, 58)
MARGIN = (0.80, 0.78, 0.71)


def _n(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


def _cut(spr, seed, edge=5, white=MARGIN):
    return paper.cut_out(spr, edge=edge, seed=seed, white=white)


def _grain(s, k, cell, seed):
    s[..., :3] *= (1 + k * ink.noise(s.shape[1], s.shape[0], cell, seed))[..., None]
    return np.clip(s, 0, 1)


def _clap(c, x0, x1, y0, y1, r):
    c.set_source_rgb(*ink.colour(WALL)); c.rectangle(x0, y0, x1 - x0, y1 - y0); c.fill()
    for yy in np.arange(y0, y1, 0.13 * PPM):
        c.set_source_rgba(0.16, 0.14, 0.09, r.uniform(0.30, 0.46)); c.rectangle(x0, yy, x1 - x0, 2.4); c.fill()
        c.set_source_rgba(1, 1, 0.92, 0.10); c.rectangle(x0, yy + 2.4, x1 - x0, 3); c.fill()


def _window(c, cx, top, w, h, shutters=True):
    """Two-over-two sash window; cx, top, w, h in px."""
    rgb = ink.colour; x = cx - w / 2; m = 0.07 * PPM
    if shutters:
        for sx in (x - m - w * 0.46, x + w + m):
            c.set_source_rgb(*rgb(SHUT)); c.rectangle(sx, top - m * 0.4, w * 0.46, h + m * 0.8); c.fill()
            c.set_source_rgba(0, 0, 0, 0.30); c.set_line_width(2)
            for yy in np.arange(top + 8, top + h - 6, 9): c.move_to(sx + 7, yy); c.line_to(sx + w * 0.46 - 7, yy); c.stroke()
    c.set_source_rgb(*rgb(TRIM)); c.rectangle(x - m, top - m, w + 2 * m, h + 2 * m); c.fill()
    c.rectangle(x - m * 1.5, top - m * 1.9, w + 3 * m, m); c.fill(); c.rectangle(x - m * 1.5, top + h + m * 0.7, w + 3 * m, m * 0.8); c.fill()
    c.set_source(ink.linear(x, top, x + w, top + h, [(0, (112, 130, 138)), (0.45, (62, 76, 86)), (1, (40, 50, 60))])); c.rectangle(x, top, w, h); c.fill()
    c.set_source_rgba(*rgb((226, 218, 196)), 0.82)                              # drawn-back curtains
    for a, b in ((x, x + w * 0.24), (x + w, x + w * 0.76)):
        c.move_to(a, top); c.line_to(b, top); c.curve_to(b, top + h * 0.5, a, top + h * 0.7, a, top + h * 0.92); c.close_path(); c.fill()
    c.set_source_rgb(*rgb(TRIM)); c.set_line_width(5)
    c.move_to(x, top + h / 2); c.line_to(x + w, top + h / 2); c.move_to(cx, top); c.line_to(cx, top + h); c.stroke()


def facade_sprite(seed=11):
    rgb = ink.colour; r = np.random.default_rng(seed); w, h = int(HOUSE_W * PPM), int(RIDGE_H * PPM)
    Y = lambda m: h - m * PPM
    X = lambda m: (m - LEFT) * PPM
    def draw(c):
        c.save(); c.move_to(0, h); c.line_to(0, Y(WALL_H)); c.line_to(w / 2, 6); c.line_to(w, Y(WALL_H)); c.line_to(w, h); c.close_path(); c.clip()
        _clap(c, 0, w, 0, h, r)
        c.set_source_rgb(*rgb((132, 116, 102))); c.rectangle(0, Y(BASE_H - 0.1), w, h); c.fill()
        c.set_source_rgba(0, 0, 0, 0.25); c.set_line_width(2)
        for k in range(3): c.move_to(0, Y(0.15 * k)); c.line_to(w, Y(0.15 * k)); c.stroke()
        c.set_source_rgb(*rgb(TRIM))
        for x in (0, w - 0.17 * PPM): c.rectangle(x, 0, 0.17 * PPM, h - (BASE_H - 0.1) * PPM); c.fill()
        c.rectangle(0, Y(WALL_H) - 8, w, 0.20 * PPM); c.fill()                   # gable base board
        c.restore()
        c.set_source_rgb(*rgb(TRIM)); c.set_line_width(0.24 * PPM)               # rake boards
        c.move_to(-6, Y(WALL_H) + 4); c.line_to(w / 2, 26); c.line_to(w + 6, Y(WALL_H) + 4); c.stroke()
        c.set_source_rgb(*rgb((70, 64, 62))); c.set_line_width(0.10 * PPM)
        c.move_to(-6, Y(WALL_H) - 16); c.line_to(w / 2, 4); c.line_to(w + 6, Y(WALL_H) - 16); c.stroke()
        for x in (-0.55, 0.55): _window(c, X(x), Y(7.35), 0.60 * PPM, 1.05 * PPM, shutters=False)
        for x in (-1.75, 0.15, 1.85): _window(c, X(x), Y(5.35), 0.80 * PPM, 1.55 * PPM)
        for x in (0.15, 1.85): _window(c, X(x), Y(2.95), 0.80 * PPM, 1.70 * PPM)
        dx, dw, dt, dh = X(DOOR_X), DOOR_W * PPM, Y(BASE_H + DOOR_H), DOOR_H * PPM      # door: pilasters, lintel, two leaves of panels
        c.set_source_rgb(*rgb(TRIM)); c.rectangle(dx - dw / 2 - 40, dt - 12, dw + 80, dh + 12); c.fill()
        c.rectangle(dx - dw / 2 - 56, dt - 62, dw + 112, 54); c.fill()
        c.set_source_rgba(0, 0, 0, 0.22); c.rectangle(dx - dw / 2 - 56, dt - 14, dw + 112, 6); c.fill()
        for sx in (-1, 1): c.rectangle(dx + sx * (dw / 2 + 20) - 8, dt + 10, 3, dh - 16); c.rectangle(dx + sx * (dw / 2 + 20) + 5, dt + 10, 3, dh - 16); c.fill()
        c.set_source(ink.linear(dx - dw / 2, dt, dx + dw / 2, dt + dh, [(0, (92, 58, 38)), (1, (62, 38, 26))])); c.rectangle(dx - dw / 2, dt, dw, dh); c.fill()
        for px, py, pw, ph in ((0.10, 0.06, 0.35, 0.40), (0.55, 0.06, 0.35, 0.40), (0.10, 0.54, 0.35, 0.38), (0.55, 0.54, 0.35, 0.38)):
            q = (dx - dw / 2 + px * dw, dt + py * dh, pw * dw, ph * dh)
            c.set_source_rgba(0, 0, 0, 0.28); c.rectangle(*q); c.fill()
            c.set_source_rgba(1, 0.8, 0.6, 0.20); c.set_line_width(3); c.rectangle(*q); c.stroke()
        c.set_source_rgb(*rgb((206, 166, 84))); c.arc(dx + dw * 0.42, dt + dh * 0.52, 9, 0, 2 * math.pi); c.fill()
        c.rectangle(dx + dw * 0.42 - 6, dt + dh * 0.56, 12, 20); c.fill()
    return _cut(_grain(ink.draw(w, h, draw, ss=2), 0.07, 70, seed), seed, edge=6)


def side_sprite(seed=13):
    """The left side wall: u = 0 at the back, u = 1 at the street. The side doorway shows a dark inner room."""
    rgb = ink.colour; r = np.random.default_rng(seed); w, h = int(DEPTH * PPM), int(WALL_H * PPM)
    Y = lambda m: h - m * PPM
    X = lambda z: (z - (FACADE_Z - DEPTH)) * PPM
    def draw(c):
        _clap(c, 0, w, 0, h, r)
        c.set_source_rgb(*rgb((132, 116, 102))); c.rectangle(0, Y(BASE_H - 0.1), w, h); c.fill()
        c.set_source_rgb(*rgb(TRIM)); c.rectangle(0, 0, w, 0.26 * PPM); c.fill()
        for x in (0, w - 0.17 * PPM): c.rectangle(x, 0, 0.17 * PPM, h - (BASE_H - 0.1) * PPM); c.fill()
        for z in (-1.4, -3.0, -5.9, -7.7): _window(c, X(FACADE_Z + z), Y(5.35), 0.75 * PPM, 1.45 * PPM)
        for z in (-1.4, -2.75, -6.2, -7.9): _window(c, X(FACADE_Z + z), Y(2.95), 0.75 * PPM, 1.60 * PPM)
        dx, dw, dt, dh = X(SIDE_Z), SIDE_W * PPM, Y(BASE_H + SIDE_H), SIDE_H * PPM
        c.set_source_rgb(*rgb(TRIM)); c.rectangle(dx - dw / 2 - 22, dt - 24, dw + 44, dh + 24); c.fill()
        c.set_source(ink.linear(dx, dt, dx, dt + dh, [(0, (26, 22, 20)), (1, (48, 38, 30))])); c.rectangle(dx - dw / 2, dt, dw, dh); c.fill()
    return _cut(_grain(ink.draw(w, h, draw, ss=1), 0.07, 70, seed), seed, edge=6)


def screen_sprite(seed=15):
    """The side door's screen leaf: wooden frame, mesh, a mid rail, a pull and a hook on the free edge."""
    rgb = ink.colour; k = 400; w, h = int(SIDE_W * k), int(SIDE_H * k)
    def draw(c):
        c.set_source_rgba(0.20, 0.24, 0.22, 0.80); c.rectangle(20, 20, w - 40, h - 40); c.fill()
        c.set_source_rgba(0.70, 0.74, 0.68, 0.35); c.set_line_width(1.2)
        for x in range(24, w - 20, 9): c.move_to(x, 20); c.line_to(x, h - 20)
        for y in range(24, h - 20, 9): c.move_to(20, y); c.line_to(w - 20, y)
        c.stroke()
        c.set_source_rgb(*rgb((86, 104, 84)))
        for q in ((0, 0, w, 62), (0, h - 120, w, 120), (0, 0, 54, h), (w - 54, 0, 54, h), (0, h * 0.52, w, 50)): c.rectangle(*q); c.fill()
        c.set_source_rgba(0, 0, 0, 0.25); c.set_line_width(3); c.rectangle(54, 62, w - 108, h * 0.52 - 62); c.stroke(); c.rectangle(54, h * 0.52 + 50, w - 108, h * 0.48 - 170); c.stroke()
        c.set_source_rgb(*rgb((210, 176, 96))); c.set_line_width(9); c.arc(w - 27, h * 0.47, 15, 0, 2 * math.pi); c.stroke()      # pull
        c.move_to(w - 27, h * 0.41); c.line_to(w - 27, h * 0.45); c.stroke()
    return _cut(ink.draw(w, h, draw, ss=2), seed, edge=4)


def roof_sprite(seed=17):
    """Left roof slope, seen only as a dark shingled edge above the side wall."""
    r = np.random.default_rng(seed); w, h = int(DEPTH * 100), int(4.2 * 100)
    def draw(c):
        c.set_source_rgb(*ink.colour((84, 78, 76))); c.paint()
        for y in range(0, h, 20):
            c.set_source_rgba(0, 0, 0, 0.35); c.rectangle(0, y, w, 3); c.fill()
            for x in np.arange(r.uniform(0, 20), w, 24): c.rectangle(x, y, 2, 20); c.fill()
    return _cut(_grain(ink.draw(w, h, draw, ss=1), 0.12, 30, seed), seed, edge=4)


def neighbour_sprite(tone, seed, w_m=6.4, h_m=8.2):
    k = 90; w, h = int(w_m * k), int(h_m * k)
    def draw(c):
        c.set_source_rgb(*ink.colour((98, 82, 74))); c.rectangle(w * 0.66, 0, w * 0.10, h * 0.3); c.fill()
        c.move_to(0, h); c.line_to(0, h * 0.34); c.line_to(w / 2, h * 0.05); c.line_to(w, h * 0.34); c.line_to(w, h); c.close_path()
        c.set_source_rgb(*ink.colour(tone)); c.fill_preserve(); c.save(); c.clip(); c.set_source_rgba(0, 0, 0, 0.16)
        for y in range(0, h, 12): c.rectangle(0, y, w, 2); c.fill()
        c.restore(); c.set_source_rgb(*ink.colour((74, 68, 66))); c.set_line_width(16)
        c.move_to(-4, h * 0.35); c.line_to(w / 2, h * 0.05); c.line_to(w + 4, h * 0.35); c.stroke()
        for y in (0.40, 0.68):
            for x in (0.2, 0.5, 0.8):
                c.set_source_rgb(*ink.colour((226, 220, 200))); c.rectangle(w * x - 34, h * y - 6, 68, h * 0.17 + 12); c.fill()
                c.set_source_rgb(*ink.colour((66, 78, 86))); c.rectangle(w * x - 27, h * y, 54, h * 0.17); c.fill()
                c.set_source_rgb(*ink.colour((226, 220, 200))); c.rectangle(w * x - 27, h * y + h * 0.083, 54, 4); c.rectangle(w * x - 2, h * y, 4, h * 0.17); c.fill()
    return _cut(_grain(ink.draw(w, h, draw, ss=1), 0.08, 40, seed), seed, edge=5)


def barn_sprite(seed=23):
    w, h = 560, 520
    def draw(c):
        c.move_to(0, h); c.line_to(0, h * 0.42); c.line_to(w / 2, h * 0.05); c.line_to(w, h * 0.42); c.line_to(w, h); c.close_path()
        c.set_source_rgb(*ink.colour((136, 104, 84))); c.fill_preserve(); c.save(); c.clip(); c.set_source_rgba(0, 0, 0, 0.20)
        for x in range(0, w, 22): c.rectangle(x, 0, 3, h); c.fill()
        c.restore(); c.set_source_rgb(*ink.colour((86, 64, 54))); c.rectangle(w * 0.30, h * 0.52, w * 0.40, h * 0.48); c.fill(); c.rectangle(w * 0.43, h * 0.24, w * 0.14, h * 0.15); c.fill()
    return _cut(_grain(ink.draw(w, h, draw, ss=1), 0.10, 30, seed), seed, edge=5)


def tree_sprite(seed=31, w=900, h=1200, tone=(96, 122, 72)):
    """A leafy summer tree from overlapping paper blobs."""
    r = np.random.default_rng(seed)
    blobs = [(w / 2 + r.normal(0, 0.18) * w, h * 0.34 + r.normal(0, 0.12) * h, r.uniform(0.09, 0.17) * w, r.uniform(0.78, 1.18)) for _ in range(46)]
    blobs.sort(key=lambda b: b[1])
    def draw(c):
        c.set_source_rgb(*ink.colour((96, 76, 58))); c.move_to(w * 0.46, h); c.curve_to(w * 0.48, h * 0.7, w * 0.47, h * 0.5, w * 0.40, h * 0.34)
        c.line_to(w * 0.60, h * 0.34); c.curve_to(w * 0.53, h * 0.5, w * 0.53, h * 0.7, w * 0.56, h); c.close_path(); c.fill()
        for x, y, q, k in blobs:
            x = min(max(x, q + 4), w - q - 4); y = max(y, q + 4)
            c.set_source_rgb(*[min(1, v * k) for v in ink.colour(tone)])
            for a in np.linspace(0, 2 * math.pi, 9)[:-1]: c.arc(x + 0.55 * q * math.cos(a), y + 0.55 * q * math.sin(a), q * 0.45, 0, 2 * math.pi); c.fill()
            c.arc(x, y, q * 0.7, 0, 2 * math.pi); c.fill()
    return _cut(ink.draw(w, h, draw, ss=1), seed, edge=4, white=(0.74, 0.78, 0.62))


def fence_sprite(w_m, seed=41, h_m=1.0):
    k = 220; w, h = int(w_m * k), int(h_m * k)
    def draw(c):
        c.set_source_rgb(*ink.colour((214, 208, 190)))
        for y in (0.30, 0.74): c.rectangle(0, h * y, w, 16); c.fill()
        c.set_source_rgb(*ink.colour((236, 231, 214)))
        for x in np.arange(6, w - 20, 34): c.move_to(x, h); c.line_to(x, 22); c.line_to(x + 10, 4); c.line_to(x + 20, 22); c.line_to(x + 20, h); c.close_path(); c.fill()
    return _cut(ink.draw(w, h, draw, ss=2), seed, edge=3, white=(0.70, 0.68, 0.60))


def steps_sprite(w_m, seed=43):
    k = 260; w, h = int(w_m * k), int(BASE_H / 3 * k)
    def draw(c):
        c.set_source(ink.linear(0, 0, 0, h, [(0, (188, 178, 156)), (0.16, (170, 160, 140)), (0.2, (126, 118, 104)), (1, (112, 104, 92))])); c.rectangle(0, 0, w, h); c.fill()
    return _grain(ink.draw(w, h, draw, ss=1), 0.08, 20, seed)


def _ground(w, h, col, seed, k=0.16, cell=40, lines=None):
    def draw(c):
        c.set_source_rgb(*ink.colour(col)); c.paint()
        if lines:
            c.set_source_rgba(0.2, 0.1, 0.06, 0.45); dx, dy = lines
            for j, y in enumerate(range(0, h, dy)):
                c.rectangle(0, y, w, 2); c.fill()
                for x in range((j % 2) * dx // 2, w, dx): c.rectangle(x, y, 2, dy); c.fill()
    s = ink.draw(w, h, draw, ss=1); return ink.opaque(_grain(s, k, cell, seed)[..., :3])


def sky_sprite(w=1600, h=1400, seed=5):
    """Hazy August morning: soft blue going to warm cream at the horizon, thin paper clouds."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, low = np.array([122, 156, 178], np.float32) / 255, np.array([228, 216, 190], np.float32) / 255
    col = np.broadcast_to(top + (low - top) * y ** 1.2, (h, w, 3)).copy()
    cl = cv2.resize(cv2.resize(ink.noise(w, h, 260, seed, octaves=4), (w, h // 4)), (w, h))
    m = np.clip(cl * 1.6 - 0.25, 0, 1)[..., None] * 0.55
    return ink.opaque(np.clip(col * (1 - m) + np.array([240, 234, 218], np.float32) / 255 * m, 0, 1))


def sprites():
    return dict(facade=facade_sprite(), side=side_sprite(), screen=screen_sprite(), roof=roof_sprite(),
                nb_l=neighbour_sprite((176, 158, 126), 21), nb_r=neighbour_sprite((150, 118, 100), 22), barn=barn_sprite(),
                tree_a=tree_sprite(31), tree_b=tree_sprite(33, tone=(112, 128, 72)), tree_c=tree_sprite(35, tone=(82, 108, 70)),
                fence_l=fence_sprite(4.2, 41), fence_r=fence_sprite(4.6, 42), steps=[steps_sprite(1.9 - 0.12 * k, 43 + k) for k in range(3)],
                yard=_ground(1400, 1000, (136, 140, 88), 51), walk=_ground(1600, 150, (158, 104, 82), 52, 0.12, 20, (40, 20)),
                street=_ground(1600, 700, (166, 146, 114), 53, 0.14, 60), sky=sky_sprite(), kerb=_ground(1600, 12, (150, 144, 132), 54, 0.1, 10))


def build(st, S=None, side_open=0.0, fence=True):
    """side_open: degrees the side door's screen leaf stands open (0 = shut)."""
    S = S or sprites(); cards = {}
    base = dict(bend=0.0, sink=0.0, foot=False, edge=MARGIN, back=MARGIN)
    ground = dict(base, foot_ao=0.0, shadow=False, layers=1, thick=0.01, tilt=90)
    cards["sky"] = st.card(S["sky"], 0.0, -30.0, 110.0, y=-30.0, lit=0.0, emit=1.0, fill=0.0, foot_ao=0.0, shadow=False, layers=1, sink=0.0, bend=0.03, foot=False)
    cards["yard"] = st.card(S["yard"], 0.0, 0.35, 44.0, y=0.0, **ground)
    cards["walk"] = st.card(S["walk"], 0.0, 2.35, 24.0, y=0.03, **ground)
    cards["street"] = st.card(S["street"], 0.0, 14.0, 28.0, y=0.0, **ground)
    cards["kerb"] = st.card(S["kerb"], 0.0, 2.36, 24.0, y=0.0, foot_ao=0.0, layers=1, thick=0.02, **base)
    std = dict(base, thick=0.03, layers=5, foot_ao=0.7)
    cards["barn"] = st.card(S["barn"], -6.6, -17.0, 6.0, y=0.0, **std)
    cards["nb_l"] = st.card(S["nb_l"], -11.2, -7.0, 7.2, y=0.0, yaw=6, **std)
    cards["nb_r"] = st.card(S["nb_r"], 8.0, -3.6, 7.0, y=0.0, yaw=-3, **std)
    cards["tree_a"] = st.card(S["tree_a"], -7.2, -12.0, 5.6, y=0.0, **std)
    cards["tree_b"] = st.card(S["tree_b"], 4.8, -9.5, 7.5, y=0.0, **std)
    cards["tree_c"] = st.card(S["tree_c"], -8.0, -5.2, 4.6, y=0.0, **std)
    pad = lambda s, m: m * s.shape[1] / (s.shape[1] - 24)
    side = st.card(S["side"], 0.0, 0.0, pad(S["side"], DEPTH), y=0.0, yaw=-90, **std)
    cards["side"] = side.move_to(0.5, 1.0, (LEFT + 0.04, -0.07, FACADE_Z - DEPTH / 2)) or side
    roof = st.card(S["roof"], 0.0, 0.0, pad(S["roof"], DEPTH), y=0.0, yaw=-90, tilt=math.degrees(math.atan2(HOUSE_W / 2, RIDGE_H - WALL_H)), **dict(std, foot_ao=0.0))
    cards["roof"] = roof.move_to(0.5, 1.0, (LEFT - 0.12, WALL_H - 0.10, FACADE_Z - DEPTH / 2)) or roof
    cards["facade"] = st.card(S["facade"], 0.0, FACADE_Z, pad(S["facade"], HOUSE_W), y=-0.07, **std)
    leaf = st.card(S["screen"], 0.0, 0.0, pad(S["screen"], SIDE_W), y=0.0, yaw=-90 - side_open, **dict(base, thick=0.03, layers=4, foot_ao=0.0))
    cards["screen"] = leaf.move_to(0.0, 1.0, (LEFT - 0.03, BASE_H - 0.02, SIDE_Z - SIDE_W / 2)) or leaf
    for k in range(3):                                                          # front steps and side steps: stacked slabs
        d = 0.34 * (3 - k); y = BASE_H / 3 * k; sp = S["steps"][k]
        for x, z, yaw in ((DOOR_X, FACADE_Z + d, 0), (LEFT - d, SIDE_Z, -90)):
            cards[f"step{k}{yaw}"] = st.card(sp, x, z, 1.9 - 0.12 * k, y=y, yaw=yaw, **dict(base, thick=0.02, layers=3, foot_ao=0.5))
            top = st.card(sp[:14], 0.0, 0.0, 1.9 - 0.12 * k, y=0.0, yaw=yaw, tilt=90, **dict(base, thick=0.01, layers=2, foot_ao=0.0))
            q = 0.34; n = max(1, int(round(q / top.size[1])))
            top.move_to(0.5, 1.0, (x, y + BASE_H / 3, z)); cards[f"tread{k}{yaw}"] = top
            for j in range(1, n + 1):
                extra = st.card(sp[:14], 0.0, 0.0, 1.9 - 0.12 * k, y=0.0, yaw=yaw, tilt=90, **dict(base, thick=0.01, layers=2, foot_ao=0.0, shadow=False))
                off = j * top.size[1]
                extra.move_to(0.5, 1.0, (x + (off if yaw else 0.0), y + BASE_H / 3, z - (0.0 if yaw else off)))
    if fence:
        cards["fence_l"] = st.card(S["fence_l"], -5.35, FENCE_Z, 4.2, y=0.0, **dict(std, thick=0.02))
        cards["fence_r"] = st.card(S["fence_r"], 1.70, FENCE_Z, 4.6, y=0.0, **dict(std, thick=0.02))
    return cards


def torch(k=1.0, aim=None):
    """A warm patch of low sun; on by day it only lifts the thing the shot is about."""
    tgt = np.array([-1.2, 2.2, FACADE_Z]) if aim is None else np.asarray(aim, np.float64)
    return R.Torch(tgt + np.array([-3.5, 4.5, 9.0]), tgt, cone=22.0, color=(1.0, 0.88, 0.66), intensity=0.9 * k, size=0.8, rng=40.0)


def light(st):
    """Morning sun from the front left, so the street front and the side wall are both lit; soft sky fill."""
    st.moon_box = (-14.0, 12.0, -1.0, 12.0, -20.0, 9.0)
    st.moon_dir = _n((-0.62, 0.62, 0.52)); st.moon_col = np.array((1.0, 0.88, 0.68)) * 0.78; st.moon_soft = 0.12
    st.fill_dir = _n((0.30, 0.45, 0.84)); st.fill_col = np.array((0.13, 0.14, 0.16)); st.fill_ground = 0.5; st.fill_mesh = 0.8
    st.amb_sky = np.array((0.26, 0.28, 0.32)); st.amb_ground = np.array((0.17, 0.15, 0.12))
    st.haze_col = np.array((0.62, 0.60, 0.54)); st.haze_k = 0.008
    st.mist_k = 0.0; st.beam = 0.0; st.exposure = 1.05


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Ground": "y 0, flat",
    "House front": f"z {FACADE_Z:g}, x {-HOUSE_W / 2:g} to {HOUSE_W / 2:g}; walls {WALL_H:g} m high, ridge {RIDGE_H:g} m",
    "Front door": f"middle x {DOOR_X:g}, {DOOR_W:g} x {DOOR_H:g} m, its sill at y {BASE_H:g}; three steps in front of it",
    "Left side wall": f"x {LEFT:g}, z {FACADE_Z:g} back to {FACADE_Z - DEPTH:g}",
    "Side door": f"middle z {SIDE_Z:g}, {SIDE_W:g} x {SIDE_H:g} m, its sill at y {BASE_H:g}; the hinge of `cards['screen']` is at z {SIDE_Z - SIDE_W / 2:.2f}",
    "Fence": f"z {FENCE_Z:g}; the sidewalk and the street are in front of it",
}


CAMERAS = {
    "169": {"wide": dict(eye=(-3.2, 1.8, 10.5), target=(-1.0, 3.2, -3.0), fov=46.0)},
    "916": {
        "hook": dict(a=dict(eye=(-4.6, 1.75, 8.6), target=(-1.25, 4.6, -3.0), fov=60.0),
                     b=dict(eye=(-4.0, 1.75, 7.4), target=(-1.25, 4.4, -3.0), fov=60.0)),
        "wide": dict(a=dict(eye=(-2.4, 1.7, 11.5), target=(-0.6, 4.3, -3.0), fov=58.0),
                     b=dict(eye=(-1.6, 1.7, 9.8), target=(-0.4, 4.2, -3.0), fov=58.0)),
        "door": dict(a=dict(eye=(-2.5, 1.75, 4.2), target=(DOOR_X, 1.95, FACADE_Z), fov=50.0),
                     b=dict(eye=(-2.2, 1.75, 2.6), target=(DOOR_X, 1.85, FACADE_Z), fov=50.0)),
        "side": dict(a=dict(eye=(-6.2, 1.75, -2.2), target=(LEFT, 1.75, SIDE_Z), fov=56.0),
                     b=dict(eye=(-5.5, 1.70, -3.2), target=(LEFT, 1.65, SIDE_Z), fov=54.0)),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def _ends(name, st):
    return R.preset(CAMERAS, st, name)


def camera(name, st, u=0.0, **kw):
    a, b = _ends(name, st); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = _ends(name, st); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=os.path.splitext(os.path.abspath(__file__))[0] + ".png"):
    S = sprites(); cells = []
    with gpu_lock("set-preview"):
        for size, so, names in (((1080, 1920), 0, (("hook", 0.0), ("wide", 0.0), ("door", 1.0))), ((1080, 1920), 28, (("side", 0.0),)), ((1920, 1080), 0, (("wide", 0.0),))):
            st = R.Stage(size=size, scale=1.0); light(st); build(st, S, side_open=so)
            for n, u in names:
                aim = (LEFT, 1.7, SIDE_Z) if n == "side" else (DOOR_X, 1.7, FACADE_Z) if n == "door" else None
                fr = st.render(0, 0.0, camera(n, st, u), torch(aim=aim))
                w = int(round(fr.shape[1] * 720 / fr.shape[0]))
                cells.append(cv2.resize(fr, (w, 720), interpolation=cv2.INTER_AREA)[..., ::-1].copy())
            st.ctx.release()
    cv2.imwrite(path, np.hstack(cells)); print("wrote", path)


if __name__ == "__main__":
    preview()
