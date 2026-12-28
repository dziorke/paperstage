r"""Set: a small 1930s filling station at night.

Contains: a dusk-to-night city sky, a far row of low brick buildings with a few lit windows, a small stucco filling
station (`STATION_X`, `FACADE_Z`) with a generic roof sign ("FILLING STATION", "GAS · OIL", no brand), a lit office
window and door, a closed service-bay door; a concrete apron with a pump island and two visible-glass gasoline
pumps (`PUMPS`; lit globes reading "GAS", amber fuel in the glass cylinders, hoses), a gooseneck lamp post, a
kerb and the street in front; a generic early-1930s sedan in paper (`CAR`, side view, front to the left, NO badge,
NO plate). No figures and no story props: the film script adds anything else.

    GS = R.load_set("gas_station_1934")
    GS.light(st); cards = GS.build(st, GS.sprites())
    cam = GS.move("push_pump", st, dur=4.0)(t); torch = GS.torch()
    GS.pump_point(cards, 0)        # world point at the glass cylinder of pump 0

Preview:  python -m paperstage.sets.gas_station_1934   -> gas_station_1934.png next to this file
"""
import math
import sys

import cv2
import numpy as np

from . import picture, with_signs
from .. import ink, paper, stage as R

NAME = "gas_station_1934"
TAGS = ["gas station", "filling station", "petrol", "pump", "visible pump", "1930s", "sedan", "car", "night",
        "city", "street", "outdoor", "lamp"]

FACADE_Z = -4.0                  # station front wall
STATION_X, STATION_W, STATION_H = 0.8, 7.0, 5.4
PUMPS = ((-1.9, -1.3), (-0.9, -1.3))     # (x, z) of the two pumps (card foot)
PUMP_W, PUMP_H = 0.62, 3.05
LAMP_XZ = (-3.5, -1.5)
CAR = (2.05, -0.55)              # car card foot (x, z); the car is 4.6 m long, front to the left
CAR_L, CAR_H = 4.6, 1.85
PPM = 150


def _glow_of(spr, w, rects_or_circles):
    """Glow mask padded like the cut_out sprite. Items: ('r', x, y, a, b) or ('c', x, y, rad)."""
    pad = (spr.shape[1] - w) // 2
    g = np.zeros(spr.shape[:2], np.float32)
    for it in rects_or_circles:
        if it[0] == "r":
            _, x, y, a, b = it[:5]
            g[int(pad + y):int(pad + y + b), int(pad + x):int(pad + x + a)] = it[5] if len(it) > 5 else 1.0
        else:
            _, x, y, rad = it
            cv2.circle(g, (int(pad + x), int(pad + y)), int(rad), 1.0, -1, cv2.LINE_AA)
    return cv2.GaussianBlur(g, (0, 0), 1.5), pad


# ------------------------------------------------------------------ sprites
def sky_sprite(w=2600, h=1700, seed=5):
    """City night sky: deep blue overhead, a dull warm city glow near the horizon, a few stars."""
    r = np.random.default_rng(seed)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, low = np.array([10, 12, 30], np.float32) / 255, np.array([70, 58, 70], np.float32) / 255
    col = np.broadcast_to(top + (low - top) * y ** 2.2, (h, w, 3)).copy()
    cl = ink.noise(w, h, 300, seed, octaves=4)
    cl = cv2.resize(cv2.resize(cl, (w, h // 5)), (w, h))
    col *= (1 + 0.16 * np.clip(cl, -1, 1))[..., None]
    stars = np.zeros((h, w), np.float32)
    for _ in range(120):
        x, yy = int(r.integers(0, w)), int(r.integers(0, int(h * 0.45)))
        cv2.circle(stars, (x, yy), 1, float(r.uniform(0.2, 0.6)), -1, cv2.LINE_AA)
    col += cv2.GaussianBlur(stars, (0, 0), 0.8)[..., None] * np.array([0.9, 0.95, 1.1], np.float32)
    return ink.opaque(np.clip(col, 0, 1))


def city_sprite(w=3600, h=900, seed=13):
    """A far row of low brick and stone buildings, water tanks, a few lit windows (glow mask returned too)."""
    r = np.random.default_rng(seed)
    lit = []
    def draw(c):
        x = 0.0
        while x < w:
            bw = r.uniform(140, 330); bh = h * r.uniform(0.35, 0.92)
            tone = (int(r.uniform(38, 56)), int(r.uniform(34, 44)), int(r.uniform(40, 52)))
            c.rectangle(x, h - bh, bw + 1, bh); c.set_source_rgb(*ink.colour(tone)); c.fill()
            c.rectangle(x - 3, h - bh - 8, bw + 7, 10); c.set_source_rgb(*ink.colour((30, 28, 34))); c.fill()   # cornice
            if r.random() < 0.25:                                                                       # water tank
                tx = x + bw * r.uniform(0.25, 0.6)
                c.rectangle(tx, h - bh - 70, 46, 52); c.set_source_rgb(*ink.colour((32, 28, 30))); c.fill()
                c.move_to(tx - 4, h - bh - 70); c.line_to(tx + 23, h - bh - 92); c.line_to(tx + 50, h - bh - 70); c.fill()
            for wy in np.arange(h - bh + 30, h - 40, 52):
                for wx in np.arange(x + 16, x + bw - 26, 38):
                    on = r.random() < 0.12
                    c.rectangle(wx, wy, 16, 24)
                    c.set_source_rgb(*ink.colour((226, 180, 110) if on else (24, 24, 32))); c.fill()
                    if on: lit.append(("r", wx, wy, 16, 24))
            x += bw
    spr = paper.cut_out(ink.draw(w, h, draw, ss=2), edge=8, seed=seed, white=(0.30, 0.28, 0.32))
    glow, _ = _glow_of(spr, w, lit)
    return spr, glow


def station_sprite(seed=7):
    """The station front: stucco office with a lit window and door, a closed service bay, a roof sign."""
    r = np.random.default_rng(seed)
    w, h = int(STATION_W * PPM), int(STATION_H * PPM)
    lit, signs = [], []
    g = h                                     # ground line
    roof = g - 3.6 * PPM
    def draw(c):
        # roof sign board on two posts
        sx0, sx1, sy0, sy1 = w * 0.08, w * 0.70, h * 0.02, roof - 0.55 * PPM
        for px in (sx0 + 40, sx1 - 40):
            c.rectangle(px - 6, sy1, 12, roof - sy1); c.set_source_rgb(*ink.colour((40, 40, 44))); c.fill()
        c.rectangle(sx0, sy0, sx1 - sx0, sy1 - sy0); c.set_source_rgb(*ink.colour((232, 226, 206))); c.fill()
        c.set_line_width(8); c.set_source_rgb(*ink.colour((150, 40, 36))); c.rectangle(sx0 + 8, sy0 + 8, sx1 - sx0 - 16, sy1 - sy0 - 16); c.stroke()
        signs.append(("FILLING STATION", (sx0 + sx1) / 2, (sy0 + sy1) / 2, (sy1 - sy0) * 0.52, (150, 40, 36), (sx1 - sx0) * 0.84))
        # walls: office (left 62 %) and service bay (right)
        bay = w * 0.64
        c.rectangle(0, roof, w, g - roof); c.set_source_rgb(*ink.colour((214, 204, 180))); c.fill()
        c.rectangle(0, roof - 0.18 * PPM, w, 0.30 * PPM); c.set_source_rgb(*ink.colour((118, 46, 40))); c.fill()  # fascia
        signs.append(("GAS  ·  OIL  ·  TIRES", w * 0.32, roof - 0.03 * PPM, 0.20 * PPM, (236, 228, 208)))
        c.rectangle(0, g - 0.30 * PPM, w, 0.30 * PPM); c.set_source_rgb(*ink.colour((150, 140, 124))); c.fill()   # base
        # office window with shelves of oil cans
        wx, wy, ww, wh = w * 0.07, g - 2.55 * PPM, w * 0.30, 1.55 * PPM
        c.rectangle(wx, wy, ww, wh); c.set_source_rgb(*ink.colour((238, 200, 128))); c.fill()
        lit.append(("r", wx, wy, ww, wh * 0.62))
        for k, sy in enumerate((wy + wh * 0.62, wy + wh * 0.88)):
            c.rectangle(wx, sy, ww, 5); c.set_source_rgb(*ink.colour((90, 62, 40))); c.fill()
            cx = wx + 8
            while cx < wx + ww - 22:
                ch = r.uniform(22, 34)
                c.rectangle(cx, sy - ch, 18, ch); c.set_source_rgb(*ink.colour(((150, 40, 36), (60, 80, 70), (200, 170, 70))[int(r.integers(0, 3))])); c.fill()
                cx += r.uniform(22, 30)
        c.set_line_width(6); c.set_source_rgb(*ink.colour((236, 232, 220))); c.rectangle(wx, wy, ww, wh); c.stroke()
        c.set_line_width(4)
        for f in (1 / 3, 2 / 3): c.move_to(wx + ww * f, wy); c.line_to(wx + ww * f, wy + wh); c.stroke()
        # office door, glass upper half lit
        dx, dy, dw, dh = w * 0.43, g - 2.30 * PPM, 0.95 * PPM, 2.30 * PPM
        c.rectangle(dx, dy, dw, dh); c.set_source_rgb(*ink.colour((70, 52, 40))); c.fill()
        c.rectangle(dx + 10, dy + 12, dw - 20, dh * 0.45); c.set_source_rgb(*ink.colour((232, 192, 120))); c.fill()
        lit.append(("r", dx + 10, dy + 12, dw - 20, dh * 0.45))
        c.arc(dx + dw * 0.82, dy + dh * 0.58, 5, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((200, 190, 160))); c.fill()
        # service bay: a closed panelled door
        c.rectangle(bay, g - 3.0 * PPM, w - bay - 0.2 * PPM, 3.0 * PPM - 0.30 * PPM); c.set_source_rgb(*ink.colour((96, 100, 94))); c.fill()
        c.set_line_width(3); c.set_source_rgba(0.1, 0.1, 0.1, 0.55)
        for yy in np.arange(g - 3.0 * PPM + 30, g - 0.4 * PPM, 0.55 * PPM):
            c.move_to(bay + 6, yy); c.line_to(w - 0.2 * PPM - 6, yy); c.stroke()
        for xx in np.linspace(bay + 0.1 * PPM, w - 0.3 * PPM, 5):
            c.move_to(xx, g - 3.0 * PPM + 6); c.line_to(xx, g - 0.34 * PPM); c.stroke()
        # stucco grime
        for _ in range(60):
            c.arc(r.uniform(0, w), r.uniform(roof, g), r.uniform(4, 16), 0, 2 * math.pi)
            c.set_source_rgba(0.35, 0.30, 0.25, r.uniform(0.03, 0.08)); c.fill()
        # a wall lamp over the door
        c.rectangle(dx + dw / 2 - 18, dy - 0.42 * PPM, 36, 22); c.set_source_rgb(*ink.colour((40, 40, 40))); c.fill()
        c.arc(dx + dw / 2, dy - 0.42 * PPM + 30, 11, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((250, 226, 170))); c.fill()
        lit.append(("c", dx + dw / 2, dy - 0.42 * PPM + 30, 13))
    spr = paper.cut_out(with_signs(ink.draw(w, h, draw, ss=2), signs), edge=6, seed=seed, white=(0.62, 0.60, 0.58))
    glow, _ = _glow_of(spr, w, lit)
    return spr, glow


def pump_sprite(seed=21, body=(156, 36, 34)):
    """A visible-register gasoline pump: pedestal, tall column, a glass cylinder with amber fuel and gallon marks,
    a round globe reading GAS on top, a hose with a nozzle on the side."""
    ppm = 300
    w, h = int(PUMP_W * ppm), int(PUMP_H * ppm)
    lit, signs = [], []
    def draw(c):
        cx = w / 2
        # globe
        gy, gr = h * 0.075, w * 0.27
        c.arc(cx, gy, gr, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((246, 238, 218))); c.fill()
        c.rectangle(cx - gr, gy - gr * 0.26, gr * 2, gr * 0.52); c.set_source_rgb(*ink.colour((170, 40, 36))); c.fill()
        signs.append(("GAS", cx, gy, gr * 0.42, (246, 238, 218)))
        lit.append(("c", cx, gy, gr)); lit.append(("r", cx - gr, gy - gr * 0.26, gr * 2, gr * 0.52, 0.10))
        c.rectangle(cx - gr * 0.5, gy + gr - 4, gr, 18); c.set_source_rgb(*ink.colour((60, 60, 60))); c.fill()
        # glass cylinder with amber fuel
        x0, x1, y0, y1 = cx - w * 0.22, cx + w * 0.22, gy + gr + 14, h * 0.42
        c.rectangle(x0 - 6, y0 - 8, x1 - x0 + 12, 12); c.set_source_rgb(*ink.colour((80, 80, 82))); c.fill()
        c.rectangle(x0, y0, x1 - x0, y1 - y0); c.set_source_rgb(*ink.colour((214, 224, 226))); c.fill()
        fy = y0 + (y1 - y0) * 0.28
        c.rectangle(x0, fy, x1 - x0, y1 - fy); c.set_source_rgb(*ink.colour((222, 150, 60))); c.fill()
        lit.append(("r", x0, fy, x1 - x0, y1 - fy, 0.35))
        c.set_line_width(2); c.set_source_rgba(0.2, 0.15, 0.1, 0.7)
        for k, yy in enumerate(np.linspace(y0 + 10, y1 - 6, 11)):
            c.move_to(x0 + 4, yy); c.line_to(x0 + (24 if k % 2 == 0 else 14), yy); c.stroke()
        c.set_line_width(3); c.set_source_rgb(*ink.colour((70, 70, 72)))
        for xx in (x0, x1): c.move_to(xx, y0); c.line_to(xx, y1); c.stroke()
        c.rectangle(x0 - 6, y1, x1 - x0 + 12, 12); c.set_source_rgb(*ink.colour((80, 80, 82))); c.fill()
        # column and pedestal
        c.move_to(cx - w * 0.20, y1 + 12); c.line_to(cx + w * 0.20, y1 + 12); c.line_to(cx + w * 0.26, h * 0.90)
        c.line_to(cx - w * 0.26, h * 0.90); c.close_path(); c.set_source_rgb(*ink.colour(body)); c.fill()
        c.rectangle(cx - w * 0.36, h * 0.90, w * 0.72, h * 0.10); c.set_source_rgb(*ink.colour(tuple(int(v * 0.7) for v in body))); c.fill()
        c.rectangle(cx - w * 0.09, h * 0.50, w * 0.18, h * 0.06); c.set_source_rgb(*ink.colour((230, 222, 200))); c.fill()  # plate
        # hand crank + hose
        c.set_line_width(6); c.set_source_rgb(*ink.colour((50, 50, 52)))
        c.move_to(cx + w * 0.20, h * 0.47); c.line_to(cx + w * 0.38, h * 0.44); c.stroke()
        c.set_line_width(9); c.set_source_rgb(*ink.colour((30, 30, 32)))
        c.move_to(cx - w * 0.20, h * 0.46)
        c.curve_to(cx - w * 0.48, h * 0.58, cx - w * 0.44, h * 0.82, cx - w * 0.36, h * 0.66); c.stroke()
        c.rectangle(cx - w * 0.40, h * 0.60, 12, h * 0.07); c.set_source_rgb(*ink.colour((110, 110, 112))); c.fill()
    spr = paper.cut_out(with_signs(ink.draw(w, h, draw, ss=2), signs), edge=4, seed=seed, white=(0.70, 0.62, 0.58))
    glow, _ = _glow_of(spr, w, lit)
    return spr, glow


def lamp_sprite(seed=25):
    """A gooseneck lamp post with an enamel shade and a bare bulb (glow mask returned)."""
    ppm = 200
    w, h = int(1.6 * ppm), int(4.6 * ppm)
    lit = []
    def draw(c):
        c.rectangle(w * 0.14, h * 0.08, 14, h * 0.92); c.set_source_rgb(*ink.colour((44, 46, 50))); c.fill()
        c.rectangle(w * 0.10, h * 0.96, 30, h * 0.04); c.set_source_rgb(*ink.colour((36, 38, 40))); c.fill()
        c.set_line_width(12); c.set_source_rgb(*ink.colour((44, 46, 50)))
        c.move_to(w * 0.14 + 7, h * 0.09); c.curve_to(w * 0.20, h * 0.01, w * 0.62, h * 0.01, w * 0.70, h * 0.07); c.stroke()
        c.move_to(w * 0.52, h * 0.07); c.line_to(w * 0.88, h * 0.07); c.line_to(w * 0.80, h * 0.10); c.line_to(w * 0.60, h * 0.10)
        c.close_path(); c.set_source_rgb(*ink.colour((40, 70, 60))); c.fill()
        c.arc(w * 0.70, h * 0.108, 15, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((255, 236, 190))); c.fill()
        lit.append(("c", w * 0.70, h * 0.108, 20))
    spr = paper.cut_out(ink.draw(w, h, draw, ss=2), edge=4, seed=seed, white=(0.40, 0.40, 0.42))
    glow, _ = _glow_of(spr, w, lit)
    return spr, glow


def car_sprite(seed=31, body=(34, 46, 52), ppm=200):
    """A generic early-1930s four-door sedan, side view, front to the LEFT: separate fenders, running board,
    long hood with louvres, upright grille, round headlamp, boxy cabin, spare wheel at the back. No badge, no plate."""
    w, h = int(CAR_L * ppm), int(CAR_H * ppm)
    m = lambda v: v * ppm
    hi = tuple(min(255, int(v * 1.9) + 20) for v in body)
    def wheel(c, x):
        y = h - m(0.36)
        c.arc(x, y, m(0.36), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((20, 20, 22))); c.fill()
        c.arc(x, y, m(0.25), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((170, 164, 150))); c.fill()
        c.set_line_width(1.6); c.set_source_rgba(0.25, 0.25, 0.25, 0.9)
        for k in range(16):
            a = k * math.pi / 8
            c.move_to(x, y); c.line_to(x + math.cos(a) * m(0.24), y + math.sin(a) * m(0.24)); c.stroke()
        c.arc(x, y, m(0.07), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((210, 206, 196))); c.fill()
    def draw(c):
        fx, rx = m(0.95), m(3.55)                                       # wheel centres
        # spare wheel at the back
        c.arc(m(4.30), h - m(0.78), m(0.32), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((22, 22, 24))); c.fill()
        # cabin
        c.move_to(m(1.85), h - m(0.70)); c.line_to(m(1.95), h - m(1.70)); c.curve_to(m(2.0), h - m(1.82), m(2.2), h - m(1.84), m(2.5), h - m(1.84))
        c.line_to(m(3.85), h - m(1.84)); c.curve_to(m(4.15), h - m(1.82), m(4.22), h - m(1.60), m(4.25), h - m(1.30))
        c.line_to(m(4.30), h - m(0.70)); c.close_path(); c.set_source_rgb(*ink.colour(body)); c.fill()
        # side windows (dark glass, a faint reflection), door lines
        for x0, x1 in ((2.08, 2.92), (3.02, 3.86)):
            c.rectangle(m(x0), h - m(1.70), m(x1 - x0), m(0.52)); c.set_source_rgb(*ink.colour((18, 22, 30))); c.fill()
            c.move_to(m(x0 + 0.08), h - m(1.22)); c.line_to(m(x0 + 0.30), h - m(1.66)); c.line_to(m(x0 + 0.40), h - m(1.66))
            c.line_to(m(x0 + 0.18), h - m(1.22)); c.close_path(); c.set_source_rgba(0.55, 0.62, 0.75, 0.18); c.fill()
        c.set_line_width(2.5); c.set_source_rgba(0, 0, 0, 0.55)
        for x in (2.0, 2.97, 3.92): c.move_to(m(x), h - m(1.72)); c.line_to(m(x), h - m(0.72)); c.stroke()
        c.set_source_rgb(*ink.colour(hi)); c.set_line_width(3)
        c.move_to(m(1.90), h - m(1.10)); c.line_to(m(4.26), h - m(1.10)); c.stroke()                # belt line
        # hood + cowl
        c.move_to(m(0.30), h - m(0.70)); c.line_to(m(0.32), h - m(1.20)); c.line_to(m(1.95), h - m(1.26))
        c.line_to(m(1.95), h - m(0.70)); c.close_path(); c.set_source_rgb(*ink.colour(body)); c.fill()
        c.set_line_width(2.2); c.set_source_rgba(0, 0, 0, 0.6)
        for x in np.arange(1.05, 1.75, 0.08): c.move_to(m(x), h - m(1.12)); c.line_to(m(x), h - m(0.86)); c.stroke()
        # windshield post
        c.set_line_width(6); c.set_source_rgb(*ink.colour(tuple(int(v * 0.8) for v in body)))
        c.move_to(m(1.92), h - m(1.26)); c.line_to(m(2.00), h - m(1.80)); c.stroke()
        # grille
        c.rectangle(m(0.20), h - m(1.22), m(0.14), m(0.58)); c.set_source_rgb(*ink.colour((178, 176, 168))); c.fill()
        # fenders (front sweeps back into the running board, rear arc)
        c.move_to(m(0.12), h - m(0.40)); c.curve_to(m(0.25), h - m(1.00), m(1.55), h - m(1.00), m(1.75), h - m(0.50))
        c.line_to(m(2.05), h - m(0.42)); c.line_to(m(3.05), h - m(0.42)); c.curve_to(m(3.10), h - m(0.95), m(4.10), h - m(0.98), m(4.22), h - m(0.40))
        c.line_to(m(3.05), h - m(0.36)); c.line_to(m(1.70), h - m(0.36)); c.close_path()
        c.set_source_rgb(*ink.colour(tuple(int(v * 0.85) for v in body))); c.fill()
        c.rectangle(m(1.62), h - m(0.44), m(1.50), m(0.07)); c.set_source_rgb(*ink.colour((70, 70, 70))); c.fill()   # running board
        # headlamp + bumper
        c.arc(m(0.36), h - m(1.12), m(0.13), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((196, 194, 186))); c.fill()
        c.arc(m(0.36), h - m(1.12), m(0.09), 0, 2 * math.pi); c.set_source_rgb(*ink.colour((60, 62, 66))); c.fill()
        c.rectangle(m(0.02), h - m(0.58), m(0.16), m(0.10)); c.set_source_rgb(*ink.colour((170, 168, 160))); c.fill()
        c.rectangle(m(4.38), h - m(0.56), m(0.18), m(0.09)); c.set_source_rgb(*ink.colour((170, 168, 160))); c.fill()
        wheel(c, fx); wheel(c, rx)
        # paper highlight edges so the dark body reads at night
        c.set_line_width(2.5); c.set_source_rgba(*ink.colour(hi), 0.7)
        c.move_to(m(1.95), h - m(1.70)); c.curve_to(m(2.0), h - m(1.82), m(2.2), h - m(1.84), m(2.5), h - m(1.84))
        c.line_to(m(3.85), h - m(1.84)); c.curve_to(m(4.15), h - m(1.82), m(4.22), h - m(1.60), m(4.25), h - m(1.30)); c.stroke()
        c.move_to(m(0.32), h - m(1.20)); c.line_to(m(1.95), h - m(1.26)); c.stroke()
    return paper.cut_out(ink.draw(w, h, draw, ss=2), edge=5, seed=seed, white=(0.52, 0.56, 0.58))


def ground_sprite(w_m=30.0, d_m=12.0, ppm=60, seed=61):
    """From above, far edge at the top: concrete apron (expansion joints, oil stains by the pumps), kerb, street."""
    w, h = int(w_m * ppm), int(d_m * ppm)
    col = np.ones((h, w, 3), np.float32) * np.array([118, 114, 106], np.float32) / 255
    col *= (1 + 0.10 * ink.noise(w, h, 40, seed, octaves=4))[..., None]
    kerb = int(7.2 * ppm)                                     # apron ends 7.2 m in front of the facade
    col[kerb:] = np.array([40, 40, 44], np.float32) / 255 * (1 + 0.12 * ink.noise(w, h - kerb, 30, seed + 1, octaves=3))[..., None]
    col[kerb - 4:kerb + 8] = np.array([150, 146, 138], np.float32) / 255
    for x in range(0, w, int(3.0 * ppm)): col[:kerb - 4, x:x + 2] *= 0.75
    for y in range(int(1.0 * ppm), kerb - 4, int(3.0 * ppm)): col[y:y + 2, :] *= 0.75
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for (px, pz) in PUMPS:                                   # oil stains in front of the pumps
        cx, cy = (px + w_m / 2) * ppm, (pz - FACADE_Z + 0.7) * ppm
        d = np.sqrt(((xx - cx) / (0.6 * ppm)) ** 2 + ((yy - cy) / (0.35 * ppm)) ** 2)
        col *= (1 - 0.35 * np.clip(1.1 - d, 0, 1))[..., None]
    return ink.opaque(np.clip(col, 0, 1))


def island_sprite():
    w, h = 300, 90
    col = np.ones((h, w, 3), np.float32) * np.array([164, 160, 150], np.float32) / 255
    col[:6] *= 1.1; col[-6:] *= 0.7
    return ink.opaque(np.clip(col, 0, 1))


def sprites():
    sky = sky_sprite(); city, city_glow = city_sprite(); station, station_glow = station_sprite()
    pump, pump_glow = pump_sprite(); lamp, lamp_glow = lamp_sprite()
    return dict(sky=sky, city=city, city_glow=city_glow, station=station, station_glow=station_glow,
                pump=pump, pump_glow=pump_glow, lamp=lamp, lamp_glow=lamp_glow, car=car_sprite(),
                ground=ground_sprite(), island=island_sprite())


# ------------------------------------------------------------------ build + light
def build(st, S=None, car=True):
    """Sky, far buildings, ground, station, island, pumps, lamp post, car. Returns the cards."""
    S = S or sprites()
    flat = dict(bend=0.0, sink=0.0, foot=False, foot_ao=0.0, shadow=False, layers=2, thick=0.01)
    warm = (1.30, 0.85, 0.45)
    out = {}
    out["sky"] = st.card(S["sky"], 0.0, -24.0, 100.0, y=-22.0, sink=0.0, bend=0.05, lit=0.0, emit=1.0, shadow=False,
                         foot=False, layers=1, foot_ao=0.0, fill=0.0)
    out["city"] = st.card(S["city"], 0.0, -13.0, 40.0, sink=0.0, bend=0.03, thick=0.01, layers=2, shadow=False,
                          foot=False, foot_ao=0.0, glow=S["city_glow"], glow_col=warm)
    out["back"] = st.card(ink.opaque(np.full((64, 64, 3), (0.16, 0.16, 0.17), np.float32)), 0.0, FACADE_Z - 0.2, 40.0,
                          y=0.0, tilt=90, **{**flat, "layers": 1})
    out["station"] = st.card(S["station"], STATION_X, FACADE_Z, STATION_W, sink=0.0, bend=0.0, thick=0.03, layers=6,
                             foot_ao=0.8, glow=S["station_glow"], glow_col=(0.75, 0.50, 0.26))
    out["ground"] = st.card(S["ground"], 0.0, FACADE_Z + 12.0, 30.0, y=0.0, tilt=90, **flat)
    out["island"] = st.card(S["island"], -1.4, PUMPS[0][1] + 0.45, 2.6, y=0.0, tilt=90, **{**flat, "thick": 0.06, "layers": 3})
    for k, (px, pz) in enumerate(PUMPS):
        out[f"pump{k}"] = st.card(S["pump"], px, pz, PUMP_W, y=0.06, sink=0.0, bend=0.0, thick=0.04, layers=6,
                                  foot_ao=0.7, glow=S["pump_glow"], glow_col=(0.50, 0.40, 0.28))
    out["lamp"] = st.card(S["lamp"], LAMP_XZ[0] + 0.4, LAMP_XZ[1], 1.6, sink=0.0, bend=0.0, thick=0.02, layers=4,
                          foot_ao=0.5, glow=S["lamp_glow"], glow_col=(1.5, 1.2, 0.8))
    if car:
        out["car"] = st.card(S["car"], CAR[0], CAR[1], CAR_L, sink=0.0, bend=0.0, thick=0.05, layers=6, foot_ao=0.9)
    return out


def pump_point(cards, k=0):
    """World point at the glass cylinder of pump k."""
    return cards[f"pump{k}"].point(0.5, 0.30, 1.0)


def torch(k=1.0):
    """The lamp post's bulb: a warm pool on the island, the pumps and the car's flank."""
    bulb = np.array((LAMP_XZ[0] + 0.4 - 0.8 + 1.6 * 0.70, 4.1, LAMP_XZ[1] + 0.3))
    return R.Torch(bulb, np.array((0.2, 0.6, -0.8)), cone=58, color=(1.0, 0.82, 0.58), intensity=5.0 * k,
                   size=0.5, rng=14)


def light(st):
    """City night: faint cool sky light, warm accents from the station, globes and the lamp (torch())."""
    st.moon_dir = st_normalize((0.45, 0.60, 0.66)); st.moon_col = np.array((0.42, 0.48, 0.70)) * 0.40
    st.moon_box = (-14.0, 14.0, -0.5, 10.0, -14.0, 8.0); st.moon_soft = 0.14
    st.fill_dir = st_normalize((-0.25, 0.40, 0.88)); st.fill_col = np.array((0.070, 0.070, 0.100))
    st.fill_ground = 0.3; st.fill_mesh = 0.8
    st.amb_sky = np.array((0.050, 0.052, 0.080)); st.amb_ground = np.array((0.034, 0.030, 0.030))
    st.haze_col = np.array((0.050, 0.044, 0.056)); st.haze_k = 0.03
    st.mist_k = 0.06; st.mist_depth = (8.0, 18.0); st.mist_speed = 0.10; st.mist_tint = (0.50, 0.46, 0.52)
    st.exposure = 1.35; st.beam = 0.0


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Ground": "y 0, flat",
    "Station front": f"z {FACADE_Z:g}, x {STATION_X - STATION_W / 2:g} to {STATION_X + STATION_W / 2:g}, {STATION_H:g} m high",
    "Pumps": f"x {PUMPS[0][0]:g} and {PUMPS[1][0]:g}, z {PUMPS[0][1]:g}, {PUMP_W:g} m wide",
    "Car": f"middle x {CAR[0]:g}, z {CAR[1]:g}, {CAR_L:g} m long, {CAR_H:g} m high; the ground in front of it is free",
    "Lamp post": f"x {LAMP_XZ[0]:g}, z {LAMP_XZ[1]:g}",
}


# ------------------------------------------------------------------ camera presets
CAMERAS = {
    "169": {
        "wide": dict(eye=(0.4, 1.6, 9.0), target=(0.6, 2.0, FACADE_Z), fov=50.0),
    },
    "916": {
        "wide": dict(a=dict(eye=(0.6, 1.6, 9.5), target=(0.5, 2.4, FACADE_Z)),
                     b=dict(eye=(0.3, 1.6, 8.0), target=(0.3, 2.4, FACADE_Z)), fov=62.0),
        # slow push to the pumps and the car's front 
        "push_pump": dict(a=dict(eye=(0.9, 1.6, 6.0), target=(-0.6, 1.9, -1.3)),
                          b=dict(eye=(0.2, 1.7, 3.6), target=(-0.8, 2.0, -1.3)), fov=54.0),
        # low along the car's flank toward the pumps (no plate in view: side view only)
        "car": dict(a=dict(eye=(4.6, 1.1, 3.6), target=(1.2, 1.2, -0.8)),
                    b=dict(eye=(4.0, 1.1, 2.8), target=(0.8, 1.3, -0.8)), fov=56.0),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    a, b = R.preset(CAMERAS, st, name); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = R.preset(CAMERAS, st, name); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=None):
    """Some of the cameras side by side, as a PNG file next to this one."""
    picture(sys.modules[__name__], (("916", "wide", 0), ("916", "wide", 1), ("916", "push_pump", 1), ("916", "car", 0), ("169", "wide", 0)), torch(), path)


if __name__ == "__main__":
    preview()
