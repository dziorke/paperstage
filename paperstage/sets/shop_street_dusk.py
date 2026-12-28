r"""Set: a 1960s Brazilian shopping street at dusk.

Contains: a cobbled street (paralelepípedos) seen from the near sidewalk, a wave-pattern Portuguese-tile sidewalk,
a row of four two-storey shopfronts across the street with generic signs only (no real business names):
FARMÁCIA, ROUPAS (clothes: a display window with coats on hangers, glow mask), BAR (lit doorway),
RÁDIO · TV; balconies and shutters upstairs, some lit windows; a 1960s town bus parked on the right, towards the far kerb (`BUS_XZ`, optional,
`bus=True`, generic livery, no company name); a street lamp on the near sidewalk (glow); a green hill (morro)
with scattered house lights behind the roofs; a dusk sky. Warm low dusk light with window glow. No figures and
no story props: the film script adds anything else.

    SS = R.load_set("shop_street_dusk")
    SS.light(st); cards = SS.build(st)
    cam = SS.move("push_window", st, dur=4.0)(t); torch = SS.torch()

Preview:  python -m paperstage.sets.shop_street_dusk   -> shop_street_dusk.png next to this file
"""
import math
import sys

import cv2
import numpy as np

from . import picture, put_words, with_signs
from .. import ink, paper, stage as R

NAME = "shop_street_dusk"
TAGS = ["city", "town", "street", "brazil", "1960s", "shops", "shopfront", "shop window", "clothes",
        "bar", "bus", "cobbles", "street lamp", "hill", "dusk", "evening", "outdoor"]

NEAR_KERB = 3.0                    # z of the near kerb (the camera stands on the sidewalk in front of it)
FAR_KERB = -1.6                    # z of the far kerb
FACADE_Z = -3.0                    # shop fronts
SHOP_W = 3.3
SHOP_XS = (-4.95, -1.65, 1.65, 4.95)
SHOPS = ("FARMÁCIA", "ROUPAS", "BAR", "RÁDIO · TV")
WINDOW_SHOP = 1                    # the window with the coats
BUS_XZ = (3.6, -0.55)
LAMP_XZ = (2.9, 3.35)


# ------------------------------------------------------------------ sprites
def sky_sprite(w=2400, h=1500):
    """Dusk: deep violet-blue overhead to a warm salmon band low down."""
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top = np.array([44, 44, 92], np.float32) / 255
    mid = np.array([120, 96, 140], np.float32) / 255
    low = np.array([238, 156, 112], np.float32) / 255
    col = top + (mid - top) * np.clip(y / 0.6, 0, 1) ** 1.3
    col = col + (low - col) * np.clip((y - 0.6) / 0.4, 0, 1) ** 1.2
    col = np.broadcast_to(col, (h, w, 3)).copy()
    streak = cv2.resize(ink.noise(w, h // 8, 260, 5, octaves=3), (w, h), interpolation=cv2.INTER_CUBIC)
    col *= (1 + 0.07 * streak * np.exp(-((y[..., 0] - 0.55) / 0.15) ** 2))[..., None]
    return ink.opaque(np.clip(col, 0, 1))


def morro_sprite(w=3600, h=1100, seed=3):
    """A green hill behind the roofs with scattered small houses' lit windows. Returns (sprite, glow mask)."""
    r = np.random.default_rng(seed)
    xs = np.linspace(0, w, 140)
    top = h * (0.70 - 0.55 * np.exp(-((xs / w - 0.42) / 0.26) ** 2) - 0.25 * np.exp(-((xs / w - 0.85) / 0.12) ** 2)
               + 0.012 * np.sin(xs / w * 41))
    lights = []
    for _ in range(70):
        x = r.uniform(0.04, 0.96) * w; ytop = np.interp(x, xs, top)
        y = r.uniform(ytop + 40, h - 30)
        lights.append((x, y, r.uniform(5, 9)))
    def draw(c):
        c.move_to(0, h)
        for x, y in zip(xs, top): c.line_to(x, y)
        c.line_to(w, h); c.close_path(); c.set_source_rgb(*ink.colour((44, 84, 58))); c.fill()
        for x, y, s in lights:                                              # tiny house blocks, some lit
            c.rectangle(x - s * 2.2, y - s * 1.6, s * 4.4, s * 3.2); c.set_source_rgb(*ink.colour((150, 140, 128))); c.fill()
        for x, y, s in lights[::2]:
            c.rectangle(x - s * 0.7, y - s * 0.6, s * 1.4, s * 1.2); c.set_source_rgb(*ink.colour((240, 200, 130))); c.fill()
    spr = paper.cut_out(ink.draw(w, h, draw, ss=2), edge=10, seed=seed)
    pad = (spr.shape[1] - w) // 2
    glow = np.zeros(spr.shape[:2], np.float32)
    for x, y, s in lights[::2]:
        cv2.rectangle(glow, (int(pad + x - s * 0.7), int(pad + y - s * 0.6)), (int(pad + x + s * 0.7), int(pad + y + s * 0.6)), 1.0, -1)
    return spr, cv2.GaussianBlur(glow, (0, 0), 1.5)


def cobble_sprite(w_m=20.0, d_m=4.6, ppm=110, seed=11):
    """Granite sett paving seen from above: grey-brown blocks in rows, dark joints, worn tones."""
    w, h = int(w_m * ppm), int(d_m * ppm)
    r = np.random.default_rng(seed)
    col = np.ones((h, w, 3), np.float32) * np.array([96, 90, 84], np.float32) / 255
    bw, bh = int(0.16 * ppm), int(0.11 * ppm)
    for j, y in enumerate(range(0, h, bh)):
        off = (j % 2) * bw // 2
        for x in range(-off, w, bw):
            t = r.uniform(0.80, 1.18)
            col[y + 2:y + bh - 1, max(0, x + 2):max(0, x + bw - 1)] *= t
            col[y:y + 2, max(0, x):x + bw] *= 0.55; col[y:y + bh, max(0, x):max(0, x + 2)] *= 0.55
    col *= (1 + 0.08 * ink.noise(w, h, 90, seed, octaves=3))[..., None]
    return ink.opaque(np.clip(col, 0, 1))


def calcada_sprite(w_m=20.0, d_m=1.8, ppm=120, seed=13):
    """Portuguese-tile sidewalk from above: cream with black waves (the classic calçada pattern), kerb on the far edge."""
    w, h = int(w_m * ppm), int(d_m * ppm)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    wave = np.sin(xx / ppm * 2.4 + 0.0) * 0.18 * ppm
    band = ((yy + wave) / (0.36 * ppm)) % 1.0
    dark = (band < 0.45).astype(np.float32)
    col = (np.array([214, 206, 188], np.float32) * (1 - dark[..., None]) + np.array([46, 44, 44], np.float32) * dark[..., None]) / 255
    col *= (1 + 0.06 * ink.noise(w, h, 30, seed, octaves=2))[..., None]
    col[: int(0.14 * ppm)] = np.array([150, 146, 138], np.float32) / 255              # kerb stone (far edge, v=0)
    col[int(0.14 * ppm): int(0.14 * ppm) + 3] *= 0.6
    return ink.opaque(np.clip(col, 0, 1))


def shop_sprite(i, ppm=150):
    """One two-storey shop (front view): ground-floor front with awning + painted sign, upper floor with two shuttered
    windows and a small iron balcony. Returns (sprite, glow mask)."""
    r = np.random.default_rng(100 + i)
    w, h = int(SHOP_W * ppm), int(6.4 * ppm)
    wall = ((214, 196, 158), (190, 206, 196), (222, 182, 150), (200, 196, 210))[i]
    trim = ((120, 70, 50), (60, 90, 84), (110, 64, 46), (70, 70, 110))[i]
    gf = h * 0.56                                       # ground-floor top (the sign band sits on it)
    win = (w * 0.10, gf + h * 0.07, w * 0.52, h * 0.30) # shop window
    door = (w * 0.68, gf + h * 0.05, w * 0.22, h * 0.39 - 6)
    ups = [(w * 0.14, h * 0.20, w * 0.24, h * 0.22), (w * 0.60, h * 0.20, w * 0.24, h * 0.22)]
    lit_up = (i in (0, 2), i in (1, 3))
    glows, signs = [], []
    def draw(c):
        c.rectangle(0, h * 0.06, w, h - h * 0.06); c.set_source_rgb(*ink.colour(wall)); c.fill()
        c.rectangle(0, h * 0.04, w, h * 0.05); c.set_source_rgb(*ink.colour(tuple(int(v * 0.8) for v in wall))); c.fill()  # cornice
        c.set_line_width(2)
        for _ in range(10):                                                  # weathering streaks
            x = r.uniform(0, w); y = r.uniform(h * 0.1, h * 0.9)
            c.move_to(x, y); c.line_to(x + r.uniform(-6, 6), y + r.uniform(20, 70))
            c.set_source_rgba(0.25, 0.2, 0.15, 0.18); c.stroke()
        # upstairs windows, shutters, balcony
        for k, (x, y, ww, hh) in enumerate(ups):
            lit = lit_up[k]
            c.rectangle(x, y, ww, hh); c.set_source_rgb(*ink.colour((236, 190, 116) if lit else (44, 50, 60))); c.fill()
            if lit: glows.append((x, y, ww, hh))
            c.rectangle(x - ww * 0.32, y, ww * 0.30, hh); c.rectangle(x + ww * 1.02, y, ww * 0.30, hh)
            c.set_source_rgb(*ink.colour(trim)); c.fill()
            c.set_line_width(4); c.set_source_rgb(*ink.colour((40, 40, 42)))
            c.rectangle(x - 10, y + hh * 0.62, ww + 20, hh * 0.38); c.stroke()
            for bx in np.linspace(x - 10, x + ww + 10, 7): c.move_to(bx, y + hh * 0.62); c.line_to(bx, y + hh); c.stroke()
        # sign band
        c.rectangle(w * 0.04, gf - h * 0.07, w * 0.92, h * 0.07); c.set_source_rgb(*ink.colour(trim)); c.fill()
        signs.append((SHOPS[i], w / 2, gf - h * 0.035, h * 0.048, (244, 236, 214), w * 0.86))
        # awning (striped)
        for k in range(8):
            c.rectangle(w * 0.04 + k * w * 0.115, gf, w * 0.115, h * 0.045)
            c.set_source_rgb(*ink.colour(trim if k % 2 else (236, 228, 210))); c.fill()
        # shop window + door
        x, y, ww, hh = win
        c.rectangle(x, y, ww, hh); c.set_source_rgb(*ink.colour((232, 200, 140))); c.fill(); glows.append(win)
        if i == WINDOW_SHOP:                                                # coats on hangers
            c.set_source_rgb(*ink.colour((60, 50, 40))); c.set_line_width(4)
            c.move_to(x + 10, y + hh * 0.12); c.line_to(x + ww - 10, y + hh * 0.12); c.stroke()
            for k in range(4):
                cx = x + ww * (0.16 + 0.225 * k); top = y + hh * 0.14
                tone = ((176, 150, 104), (92, 98, 84), (170, 146, 100), (60, 64, 70))[k]
                half = [(0.02, 0.01), (0.075, 0.05), (0.108, 0.46), (0.078, 0.47), (0.064, 0.20), (0.092, 0.80)]     # collar, shoulder, sleeve, hem
                for q, (dx, dy) in enumerate([(-a, b) for a, b in half] + half[::-1]):
                    (c.line_to if q else c.move_to)(cx + ww * dx, top + hh * dy)
                c.close_path()
                c.set_source_rgb(*ink.colour(tone)); c.fill()
                c.move_to(cx, top + hh * 0.02); c.line_to(cx, top + hh * 0.78); c.set_source_rgba(0, 0, 0, 0.35)
                c.set_line_width(2); c.stroke(); c.set_line_width(4)
        elif i == 0:                                                        # bottles on shelves
            for s in range(3):
                yy = y + hh * (0.32 + 0.28 * s); c.rectangle(x + 6, yy, ww - 12, 5); c.set_source_rgb(*ink.colour((90, 70, 50))); c.fill()
                for bx in np.arange(x + 16, x + ww - 16, 22):
                    c.rectangle(bx, yy - 26, 12, 26); c.set_source_rgb(*ink.colour((60, 110, 90) if (bx // 22) % 2 else (130, 80, 50))); c.fill()
        elif i == 3:                                                        # radio and TV sets
            for k in range(3):
                bx = x + ww * (0.08 + 0.31 * k); c.rectangle(bx, y + hh * 0.42, ww * 0.26, hh * 0.40)
                c.set_source_rgb(*ink.colour((70, 56, 44))); c.fill()
                c.rectangle(bx + ww * 0.03, y + hh * 0.47, ww * 0.17, hh * 0.24); c.set_source_rgb(*ink.colour((120, 140, 140))); c.fill()
        else:                                                               # bar counter
            c.rectangle(x, y + hh * 0.60, ww, hh * 0.40); c.set_source_rgb(*ink.colour((96, 60, 40))); c.fill()
        c.set_line_width(5); c.set_source_rgb(*ink.colour(trim)); c.rectangle(x, y, ww, hh); c.stroke()
        c.move_to(x + ww / 2, y); c.line_to(x + ww / 2, y + hh); c.stroke()
        x, y, ww, hh = door
        bar_open = i == 2
        c.rectangle(x, y, ww, hh); c.set_source_rgb(*ink.colour((226, 180, 110) if bar_open else trim)); c.fill()
        if bar_open: glows.append(door)
        else:
            c.set_source_rgb(*ink.colour(tuple(int(v * 0.7) for v in trim))); c.set_line_width(3)
            for yy in np.arange(y + 12, y + hh, 14): c.move_to(x, yy); c.line_to(x + ww, yy); c.stroke()  # roller shutter
        c.rectangle(0, h - 10, w, 10); c.set_source_rgb(*ink.colour((120, 112, 100))); c.fill()                 # plinth
    spr = paper.cut_out(with_signs(ink.draw(w, h, draw, ss=2), signs), edge=6, seed=100 + i)
    pad = (spr.shape[1] - w) // 2
    glow = np.zeros(spr.shape[:2], np.float32)
    for x, y, ww, hh in glows:
        glow[int(pad + y):int(pad + y + hh), int(pad + x):int(pad + x + ww)] = 1.0
    # glow only where the warm backing shows, so the goods in the window stay readable as silhouettes
    rgb = spr[..., :3].astype(np.float32)
    back = np.array([232, 200, 140], np.float32) / 255; lit = np.array([236, 190, 116], np.float32) / 255
    door = np.array([226, 180, 110], np.float32) / 255
    near = np.minimum.reduce([np.abs(rgb - c).sum(-1) for c in (back, lit, door)]) < 0.10
    glow *= near.astype(np.float32)
    return spr, cv2.GaussianBlur(glow, (0, 0), 1.5)


def bus_sprite(ppm=150, seed=21):
    """A 1960s town bus, side view: rounded front, two-tone livery, a row of windows, no company name."""
    w, h = int(8.0 * ppm), int(3.0 * ppm)
    def draw(c):
        body_top, body_bot = h * 0.12, h * 0.84
        c.move_to(w * 0.03, body_bot); c.line_to(w * 0.03, body_top + 40)
        c.curve_to(w * 0.03, body_top, w * 0.06, body_top, w * 0.10, body_top)
        c.line_to(w * 0.97, body_top); c.line_to(w * 0.97, body_bot); c.close_path()
        c.set_source_rgb(*ink.colour((220, 214, 196))); c.fill()
        c.rectangle(w * 0.03, h * 0.54, w * 0.94, body_bot - h * 0.54); c.set_source_rgb(*ink.colour((168, 52, 44))); c.fill()
        c.rectangle(w * 0.03, h * 0.50, w * 0.94, 10); c.set_source_rgb(*ink.colour((90, 90, 92))); c.fill()
        for k in range(8):
            x = w * (0.13 + 0.105 * k); c.rectangle(x, h * 0.20, w * 0.085, h * 0.26)
            c.set_source_rgb(*ink.colour((60, 72, 84))); c.fill()
        c.rectangle(w * 0.045, h * 0.20, w * 0.06, h * 0.26); c.fill()                       # windscreen side
        c.rectangle(w * 0.10, h * 0.20, w * 0.022, h * 0.62); c.set_source_rgb(*ink.colour((70, 70, 72))); c.fill()  # door
        for x in (w * 0.20, w * 0.80):
            c.arc(x, body_bot, h * 0.13, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((30, 30, 32))); c.fill()
            c.arc(x, body_bot, h * 0.06, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((150, 150, 150))); c.fill()
    return paper.cut_out(put_words(ink.draw(w, h, draw, ss=2), "CENTRO", w * 0.50, h * 0.67, h * 0.09, (240, 232, 210)), edge=6, seed=seed)


def lamp_sprite(h_m=5.2, ppm=150, seed=61):
    """A concrete/iron street lamp with a curved arm and a hanging shade. Returns (sprite, glow mask)."""
    w, h = int(1.6 * ppm), int(h_m * ppm)
    px = w * 0.25; gx, gy = w * 0.78, h * 0.09
    def draw(c):
        c.set_source_rgb(*ink.colour((70, 72, 74)))
        c.move_to(px - 7, h * 0.05); c.line_to(px + 7, h * 0.05); c.line_to(px + 14, h); c.line_to(px - 14, h); c.close_path(); c.fill()
        c.set_line_width(9); c.move_to(px, h * 0.06); c.curve_to(px, h * 0.0, gx, h * 0.0, gx, gy - 24); c.stroke()
        c.move_to(gx - 40, gy); c.line_to(gx + 40, gy); c.line_to(gx + 18, gy - 26); c.line_to(gx - 18, gy - 26); c.close_path(); c.fill()
        c.save(); c.translate(gx, gy + 8); c.scale(1.0, 0.6); c.arc(0, 0, 30, 0, 2 * math.pi); c.restore()
        c.set_source_rgb(*ink.colour((240, 224, 180))); c.fill()
    spr = paper.cut_out(ink.draw(w, h, draw, ss=2), edge=5, seed=seed)
    pad = (spr.shape[1] - w) // 2
    glow = np.zeros(spr.shape[:2], np.float32)
    cv2.ellipse(glow, (int(pad + gx), int(pad + gy + 8)), (30, 18), 0, 0, 360, 1.0, -1)
    return spr, cv2.GaussianBlur(glow, (0, 0), 2)


def sprites():
    morro, morro_glow = morro_sprite()
    lamp, lamp_glow = lamp_sprite()
    return dict(sky=sky_sprite(), morro=morro, morro_glow=morro_glow, cobbles=cobble_sprite(), calcada=calcada_sprite(),
                far_walk=calcada_sprite(d_m=1.4, seed=17), shops=[shop_sprite(i) for i in range(4)], bus=bus_sprite(),
                lamp=lamp, lamp_glow=lamp_glow)


# ------------------------------------------------------------------ build + light
def build(st, S=None, bus=True):
    """Sky, morro, back roofs, shops, far sidewalk, cobbles, near sidewalk, bus, lamp. Returns the cards."""
    S = S or sprites()
    flat = dict(bend=0.0, sink=0.0, foot=False, foot_ao=0.0, shadow=False, layers=2, thick=0.01)
    out = {}
    out["sky"] = st.card(S["sky"], 0.0, -16.0, 44.0, y=-6.0, sink=0.0, bend=0.05, lit=0.0, emit=1.0, shadow=False,
                         foot=False, layers=1, foot_ao=0.0, fill=0.0)
    out["morro"] = st.card(S["morro"], 1.0, -12.0, 46.0, y=-1.0, sink=0.0, bend=0.04, thick=0.01, layers=2, shadow=False,
                           foot=False, foot_ao=0.0, glow=S["morro_glow"], glow_col=(1.5, 1.1, 0.6))
    out["back"] = st.card(ink.opaque(np.full((64, 64, 3), (0.30, 0.28, 0.30), np.float32)), 0.0, FACADE_Z - 0.6, 20.0,
                          y=0.0, tilt=90, **{**flat, "layers": 1})          # ground behind the facades
    out["shops"] = []
    for i, x in enumerate(SHOP_XS):
        spr, glow = S["shops"][i]
        out["shops"].append(st.card(spr, x, FACADE_Z - 0.06 * (i % 2), SHOP_W, sink=0.0, bend=0.0, thick=0.02, layers=6,
                                    glow=glow, glow_col=(0.85, 0.60, 0.32)))
    out["far_walk"] = st.card(S["far_walk"], 0.0, FAR_KERB, 20.0, y=0.10, tilt=90, **flat)
    out["far_curb"] = st.card(ink.opaque(np.full((8, 1280, 3), (0.52, 0.50, 0.47), np.float32)), 0.0, FAR_KERB, 20.0,
                              y=0.0, **{**flat, "layers": 2})
    out["cobbles"] = st.card(S["cobbles"], 0.0, NEAR_KERB, 20.0, y=0.0, tilt=90, **flat)
    out["near_walk"] = st.card(S["calcada"], 0.0, NEAR_KERB + 1.8, 20.0, y=0.10, tilt=90, **flat)
    if bus:
        bx, bz = BUS_XZ
        out["bus"] = st.card(S["bus"], bx, bz, 8.0 * 0.62, sink=0.0, bend=0.0, thick=0.05, layers=6, foot_ao=0.8)
    lx, lz = LAMP_XZ
    out["lamp"] = st.card(S["lamp"], lx, lz, 1.6 * 0.70, y=0.10, sink=0.0, bend=0.0, thick=0.02, layers=5,
                          glow=S["lamp_glow"], glow_col=(1.8, 1.5, 0.9))
    return out


def window_point(cards):
    """World point at the middle of the window with the coats (for a push or a prop overlay)."""
    c = cards["shops"][WINDOW_SHOP]
    return c.point(0.36, 0.73, 0.0)


def torch(k=1.0):
    """A warm key from camera right, low (dusk sun bouncing down the street)."""
    return R.Torch(np.array((3.0, 3.0, 7.0)), np.array((-0.5, 1.5, -3.0)), cone=50, color=(1.0, 0.86, 0.70),
                   intensity=4.5 * k, size=0.8, rng=30)


def light(st):
    """Dusk: a low warm key from the west down the street, violet sky ambient, a little haze."""
    st.moon_dir = st_normalize((0.70, 0.30, 0.65)); st.moon_col = np.array((1.0, 0.72, 0.50)) * 0.55
    st.moon_box = (-10.0, 10.0, -0.5, 8.0, -6.0, 7.0); st.moon_soft = 0.25
    st.fill_dir = st_normalize((0.1, 0.45, 0.89)); st.fill_col = np.array((0.18, 0.16, 0.24))
    st.fill_ground = 0.5; st.fill_mesh = 1.0
    st.amb_sky = np.array((0.18, 0.16, 0.26)); st.amb_ground = np.array((0.11, 0.10, 0.09))
    st.haze_col = np.array((0.60, 0.48, 0.52)); st.haze_k = 0.010
    st.mist_k = 0.03; st.mist_depth = (6.0, 14.0); st.mist_speed = 0.05; st.mist_tint = (0.80, 0.70, 0.72)
    st.exposure = 1.0; st.beam = 0.0


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Street": f"y 0, z {FAR_KERB:g} to {NEAR_KERB:g}",
    "Sidewalks": f"y 0.1; the near one from z {NEAR_KERB:g} towards the camera, the far one z {FACADE_Z:g} to {FAR_KERB:g}",
    "Shop fronts": f"z {FACADE_Z:g}, each {SHOP_W:g} m wide, middles at x {', '.join(f'{x:g}' for x in SHOP_XS)}; the clothes shop is the one at x {SHOP_XS[WINDOW_SHOP]:g}",
    "Bus": f"middle x {BUS_XZ[0]:g}, z {BUS_XZ[1]:g}",
    "Street lamp": f"x {LAMP_XZ[0]:g}, z {LAMP_XZ[1]:g}",
}


# ------------------------------------------------------------------ camera presets
CAMERAS = {
    "169": {
        "wide": dict(eye=(0.0, 1.6, 7.6), target=(0.0, 2.0, -3.0), fov=48.0),
    },
    "916": {
        "wide": dict(eye=(0.3, 1.7, 5.6), target=(-0.5, 2.7, -3.0), fov=64.0),
        "push_window": dict(a=dict(eye=(-0.6, 1.6, 5.8), target=(-1.8, 1.9, -3.0)),
                            b=dict(eye=(-1.9, 1.45, 1.4), target=(-2.1, 1.5, -3.0)), fov=56.0),
        "lateral": dict(a=dict(eye=(-2.2, 1.5, 6.4), target=(-2.6, 2.1, -3.0)),
                        b=dict(eye=(1.6, 1.5, 6.4), target=(1.2, 2.1, -3.0)), fov=60.0),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    a, b = R.preset(CAMERAS, st, name); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = R.preset(CAMERAS, st, name); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=None):
    """Some of the cameras side by side, as a PNG file next to this one."""
    picture(sys.modules[__name__], (("916", "wide", 0), ("916", "push_window", 1), ("916", "lateral", 0), ("916", "lateral", 1), ("169", "wide", 0)), torch(), path)


if __name__ == "__main__":
    preview()
