r"""Set: a 1987 living room at night, lit by a console TV.

Contains: wood-panelled wall, brown shag carpet, a floor-standing wooden console TV on legs (no brand, a generic VHF
channel dial 2-13) with a paper CRT screen card in front of its bezel, a VCR on top with a glowing clock display
(`vcr_time`), rabbit-ear antenna, a side table with a glowing table lamp, a potted plant, a framed landscape print and
the back of a velour sofa in the left foreground. The TV is the practical light: `tv_light(k)` = a cool spot from the
screen into the room; the table lamp is a warm glow plus the stage's low directional slot.

The screen is swappable: `crt(content)` wraps any premultiplied RGBA picture (a channel card, a figure, static) in the
CRT look (rounded glass, scanlines, vignette); pass it to build(st, S, screen=...). screen=None shows static snow,
screen="off" a dark glass. cards["screen"] is the screen card, SCREEN_C its world centre.

    LR = R.load_set("living_room_1987")
    S = LR.sprites(vcr_time="9:14"); LR.light(st)
    cards = LR.build(st, S, screen=LR.crt(my_picture))
    cam = LR.move("push_tv", st, dur=4.0)(t);  torch = LR.tv_light()       # presets: wide, push_tv, screen, lateral

Preview:  python -m paperstage.sets.living_room_1987   -> living_room_1987.png next to this file
"""
import math
import sys

import cv2
import numpy as np

from . import picture, put_words, with_signs
from .. import ink, paper, stage as R

NAME = "living_room_1987"
TAGS = ["interior", "night", "living room", "home", "1980s", "1987", "tv", "television", "crt", "vcr", "antenna",
        "sofa", "lamp", "carpet", "wood panelling", "broadcast", "paper"]

# layout (metres; the camera looks toward -z). The TV sprite is drawn at 1 px = 1 mm (1000 x 900 px).
WALL_Z = -1.05
TV_Z = -0.55                        # front face of the TV cabinet
TV_W, TV_H, TV_D = 1.00, 0.90, 0.48
SCREEN_PX = (80, 85, 660, 515)      # screen opening in the TV sprite (x0, y0, x1, y1)
SCREEN_W = (SCREEN_PX[2] - SCREEN_PX[0]) / 1000.0
SCREEN_C = np.array([((SCREEN_PX[0] + SCREEN_PX[2]) / 2 - 500) / 1000.0,
                     TV_H - (SCREEN_PX[1] + SCREEN_PX[3]) / 2 / 1000.0, TV_Z + 0.014])
LEG_H = 0.12
TABLE_X, LAMP_X = 1.05, 1.05
PLANT_X = -0.95
SOFA_X, SOFA_Z = -1.35, 1.25
MARGIN = (0.30, 0.25, 0.20)         # dim warm card edge


# ------------------------------------------------------------------ helpers
def _wood(w, h, seed, base=(92, 58, 34), grain=0.16):
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    warp = ink.noise(w, h, max(8, h // 6), seed) * 9.0
    rings = np.sin(yy * h * 0.11 + warp + ink.noise(w, h, 40, seed + 1) * 3.0)
    tone = 1 + grain * rings * 0.5 + 0.10 * ink.noise(w, h, max(8, w // 10), seed + 2)
    return np.array(base, np.float32)[None, None] / 255 * tone[..., None]


def _vwood(w, h, seed, base=(92, 58, 34), grain=0.16):
    """Wood with vertical grain."""
    return np.ascontiguousarray(np.swapaxes(_wood(h, w, seed, base, grain), 0, 1))


def _cut(spr, seed, edge=6):
    return paper.cut_out(spr, edge=edge, seed=seed, white=MARGIN)


# ------------------------------------------------------------------ sprites
def wall_sprite(w=2800, h=1300, seed=31):
    """1980s wall: vertical wood panelling (grooves every ~20 cm) up to 2.3 m, a beige textured band above."""
    col = _vwood(w, h, seed, base=(86, 56, 34), grain=0.12)
    xx = np.arange(w)
    for x in range(0, w, 50):                                       # panel grooves
        col[:, x:x + 3] *= 0.45; col[:, x + 3:x + 5] *= 1.12
    col *= (1 + 0.05 * np.sin(xx / 50 * 2 * np.pi * 0.5))[None, :, None]
    top = int(h * 0.28)
    band = np.array((120, 106, 84), np.float32)[None, None] / 255 * (1 + 0.06 * ink.noise(w, top, 30, seed + 5))[..., None]
    col[:top] = band
    col[top - 10:top] = _wood(w, 10, seed + 7, base=(70, 44, 26))   # trim
    col[top:top + 4] *= 0.55
    col[-30:] = _wood(w, 30, seed + 9, base=(60, 38, 22)); col[-30:-26] *= 1.3   # skirting
    return ink.opaque(col)


def floor_sprite(w=1600, h=1600, seed=41):
    """Brown-orange shag carpet seen from above."""
    r = np.random.default_rng(seed)
    n = ink.noise(w, h, 18, seed, octaves=4)
    fib = cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2)
    col = np.array((96, 62, 34), np.float32)[None, None] / 255 * (1 + 0.12 * n + 0.18 * fib)[..., None]
    return ink.opaque(col)


def tv_sprite(seed=51):
    """The console TV front (1000 x 900 px = 1.0 x 0.9 m): walnut cabinet on four tapered legs, a dark bezel round the
    screen opening (the screen card covers it), a silver control strip (a generic VHF dial 2-13, a fine-tune knob, a
    power button, no brand), a speaker grille along the bottom."""
    w, h = 1000, 900
    body = int(h - LEG_H * 1000)
    wood = _wood(w, body, seed, base=(88, 54, 30), grain=0.18)
    signs = []
    def draw(c):
        c.set_source_rgb(*ink.colour((54, 34, 20)))                       # legs
        for x0, x1 in ((70, 110), (890, 930)):
            c.move_to(x0, body); c.line_to(x1, body); c.line_to(x1 - 8, h); c.line_to(x0 + 10, h); c.close_path(); c.fill()
        ink.round_rect(c, 40, 48, 670, 510, 26); c.set_source_rgb(*ink.colour((34, 33, 34))); c.fill()     # bezel
        ink.round_rect(c, 54, 62, 642, 482, 22); c.set_source(ink.linear(0, 62, 0, 544, [(0, (58, 57, 58)), (1, (26, 26, 27))])); c.fill()
        x0, y0, x1, y1 = SCREEN_PX
        ink.round_rect(c, x0, y0, x1 - x0, y1 - y0, 34); c.set_source_rgb(0.04, 0.045, 0.05); c.fill()
        ink.round_rect(c, 728, 48, 232, 510, 14)                            # control strip
        c.set_source(ink.linear(728, 0, 960, 0, [(0, (150, 148, 140)), (0.5, (196, 192, 182)), (1, (128, 126, 120))])); c.fill()
        cx, cy = 844, 190
        c.arc(cx, cy, 86, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((44, 42, 40))); c.fill()
        for i, ch in enumerate(range(2, 14)):                        # channel numbers round the dial
            a = math.radians(-120 + i * 240 / 11)
            signs.append((str(ch), cx + 64 * math.sin(a), cy - 64 * math.cos(a), 19, (230, 226, 214)))
        c.arc(cx, cy, 40, 0, 2 * math.pi); c.set_source(ink.linear(0, cy - 40, 0, cy + 40, [(0, (110, 106, 100)), (1, (40, 38, 36))])); c.fill()
        c.set_line_width(6); c.set_source_rgb(*ink.colour((220, 214, 200)))
        c.move_to(cx, cy); c.line_to(cx + 34 * math.sin(math.radians(-55)), cy - 34 * math.cos(math.radians(-55))); c.stroke()
        c.arc(cx, 345, 36, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((50, 48, 46))); c.fill()       # fine tune
        c.arc(cx, 345, 18, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((96, 92, 86))); c.fill()
        ink.round_rect(c, 800, 440, 88, 40, 8); c.set_source_rgb(*ink.colour((40, 38, 36))); c.fill()          # power button
        c.set_source_rgb(*ink.colour((70, 68, 64)))
        for k in range(6): c.rectangle(770, 505 + k * 7, 148, 3); c.fill()
        ink.round_rect(c, 40, 590, 920, 170, 10); c.set_source_rgb(*ink.colour((52, 40, 30))); c.fill()        # grille
        c.set_source_rgb(*ink.colour((96, 64, 38)))
        for x in range(58, 950, 26): c.rectangle(x, 594, 9, 162); c.fill()
    deco = with_signs(ink.draw(w, h, draw, ss=2), signs)
    base = np.zeros((h, w, 4), np.float32); base[:body, :, :3] = wood; base[:body, :, 3] = 1
    base[:10, :, :3] *= 1.35; base[body - 8:body, :, :3] *= 0.6
    a = deco[..., 3:4]; out = deco + base * (1 - a)
    return _cut(out, seed)


def wood_panel_sprite(w, h, seed, base=(80, 50, 28)):
    return _cut(ink.opaque(_wood(w, h, seed, base=base)), seed, edge=4)


def vcr_sprite(time_text="12:00", seed=61):
    """A silver-black VCR front (440 x 95 px = 0.44 x 0.095 m): a cassette slot, buttons, a red LED clock (no brand).
    Returns (sprite, glow mask of the digits)."""
    w, h = 440, 95
    def body(c):
        ink.round_rect(c, 0, 0, w, h, 6); c.set_source(ink.linear(0, 0, 0, h, [(0, (70, 70, 72)), (1, (30, 30, 32))])); c.fill()
        c.rectangle(30, 22, 210, 26); c.set_source_rgb(*ink.colour((14, 14, 15))); c.fill()          # cassette door
        c.rectangle(30, 22, 210, 3); c.set_source_rgb(*ink.colour((110, 110, 112))); c.fill()
        c.rectangle(268, 22, 110, 34); c.set_source_rgb(*ink.colour((18, 8, 8))); c.fill()           # display window
        c.set_source_rgb(*ink.colour((150, 150, 152)))
        for k in range(6): ink.round_rect(c, 34 + k * 36, 62, 28, 14, 3); c.fill()
    b = ink.draw(w, h, body, ss=2); d = put_words(np.zeros((h, w, 4), np.float32), time_text, 323, 39, 30, (255, 56, 31), font="type")
    spr = d + b * (1 - d[..., 3:4])
    out = _cut(spr, seed, edge=4); pad = (out.shape[0] - h) // 2
    glow = cv2.GaussianBlur(np.pad(d[..., 3], pad), (0, 0), 2.0)
    return out, glow


def table_sprite(seed=71):
    """A small round-top side table from the front (500 x 600 px = 0.5 x 0.6 m)."""
    w, h = 500, 600
    def draw(c):
        c.set_source(ink.linear(0, 0, w, 0, [(0, (70, 44, 26)), (0.5, (104, 68, 40)), (1, (60, 38, 22))]))
        c.rectangle(10, 0, w - 20, 40); c.fill()
        for x0 in (50, 420):
            c.move_to(x0, 40); c.line_to(x0 + 30, 40); c.line_to(x0 + 22, h); c.line_to(x0 + 8, h); c.close_path(); c.fill()
        c.rectangle(60, 330, 380, 22); c.fill()
    return _cut(ink.draw(w, h, draw, ss=2), seed)


def lamp_sprite(seed=72):
    """A table lamp: ginger-jar base, pleated cream shade (600 x 900 px). Returns (sprite, glow mask of the shade)."""
    w, h = 600, 900
    def base(c):
        c.set_source(ink.linear(150, 0, 450, 0, [(0, (110, 60, 36)), (0.45, (186, 110, 64)), (1, (90, 48, 30))]))
        c.move_to(250, 470); c.curve_to(120, 520, 140, 820, 240, 880); c.line_to(360, 880)
        c.curve_to(460, 820, 480, 520, 350, 470); c.close_path(); c.fill()
        c.set_source_rgb(*ink.colour((60, 40, 26))); c.rectangle(285, 420, 30, 60); c.fill()
    def shade(c):
        c.move_to(170, 60); c.line_to(430, 60); c.line_to(560, 430); c.line_to(40, 430); c.close_path()
        c.set_source(ink.linear(0, 60, 0, 430, [(0, (236, 214, 170)), (1, (250, 226, 180))])); c.fill()
        c.set_source_rgba(0.55, 0.42, 0.28, 0.35); c.set_line_width(3)
        for k in range(1, 12):
            u = k / 12; c.move_to(170 + 260 * u, 60); c.line_to(40 + 520 * u, 430); c.stroke()
    b = ink.draw(w, h, base, ss=2); s = ink.draw(w, h, shade, ss=2)
    spr = s + b * (1 - s[..., 3:4])
    out = _cut(spr, seed); pad = (out.shape[0] - h) // 2
    glow = cv2.GaussianBlur(np.pad(s[..., 3], pad), (0, 0), 6) * 0.9
    return out, glow


def plant_sprite(seed=73):
    """A rubber plant in a woven basket pot (700 x 1100 px)."""
    r = np.random.default_rng(seed)
    w, h = 700, 1100
    def draw(c):
        c.set_source_rgb(*ink.colour((52, 70, 40))); c.set_line_width(10)
        leaves = []
        for k in range(14):
            y = 820 - k * 52 + r.uniform(-20, 20); side = -1 if k % 2 else 1
            x = 350 + side * r.uniform(20, 70)
            c.move_to(350, min(860, y + 60)); c.line_to(x, y); c.stroke()
            leaves.append((x, y, side))
        for x, y, side in leaves:
            c.save(); c.translate(x, y); c.rotate(side * r.uniform(0.6, 1.2) - 0.2)
            c.scale(1.0, 0.42); c.arc(side * 90, 0, 100, 0, 2 * math.pi); c.restore()
            g = r.uniform(0.8, 1.15)
            c.set_source_rgb(*ink.colour((int(40 * g), int(78 * g), int(42 * g)))); c.fill()
        c.set_source(ink.linear(200, 0, 500, 0, [(0, (110, 84, 50)), (0.5, (150, 116, 70)), (1, (100, 74, 44))]))
        c.move_to(200, 860); c.line_to(500, 860); c.line_to(470, h - 4); c.line_to(230, h - 4); c.close_path(); c.fill()
        c.set_source_rgba(0.25, 0.18, 0.10, 0.6); c.set_line_width(3)
        for yy in range(875, h, 22): c.move_to(205, yy); c.line_to(495, yy); c.stroke()
    return _cut(ink.draw(w, h, draw, ss=2), seed)


def frame_sprite(seed=74):
    """A framed landscape print: hills and a lake at dusk (700 x 520 px)."""
    w, h = 700, 520
    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source_rgb(*ink.colour((150, 116, 60))); c.fill()
        c.rectangle(34, 34, w - 68, h - 68); c.set_source(ink.linear(0, 34, 0, h - 34, [(0, (120, 130, 150)), (0.55, (210, 170, 130)), (1, (90, 96, 90))])); c.fill()
        c.move_to(34, 300); c.curve_to(200, 200, 330, 320, 460, 240); c.curve_to(560, 190, 620, 250, w - 34, 230)
        c.line_to(w - 34, h - 34); c.line_to(34, h - 34); c.close_path(); c.set_source_rgb(*ink.colour((70, 84, 70))); c.fill()
        c.rectangle(34, 360, w - 68, 60); c.set_source_rgb(*ink.colour((140, 150, 160))); c.fill()
    return _cut(ink.draw(w, h, draw, ss=2), seed)


def sofa_sprite(seed=75):
    """The back of a brown velour sofa with a rolled arm, seen from behind (1800 x 900 px)."""
    w, h = 1800, 900
    def draw(c):
        c.set_source(ink.linear(0, 0, 0, h, [(0, (112, 76, 52)), (0.25, (86, 56, 38)), (1, (48, 32, 22))]))
        ink.round_rect(c, 160, 40, w - 320, h - 40, 90); c.fill()
        for x0 in (0, w - 300):
            ink.round_rect(c, x0, 220, 300, h - 220, 120); c.fill()
        c.set_source_rgba(0.12, 0.07, 0.04, 0.5); c.set_line_width(5)
        for x in range(420, w - 380, 280): c.move_to(x, 90); c.line_to(x, h - 60); c.stroke()
    spr = ink.draw(w, h, draw, ss=2)
    n = 1 + 0.08 * ink.noise(w, h, 30, seed)
    spr[..., :3] *= n[..., None]
    return _cut(spr, seed)


def static_rgb(w=870, h=645, seed=0, k=1.0):
    """TV snow: grey noise with faint horizontal bands (an opaque (h, w, 3) picture)."""
    r = np.random.default_rng(seed)
    n = r.random((h // 2, w // 2)).astype(np.float32)
    n = cv2.resize(n, (w, h), interpolation=cv2.INTER_NEAREST)
    band = 0.12 * np.sin(np.linspace(0, 9, h, dtype=np.float32) + seed)[:, None]
    g = np.clip(0.25 + 0.6 * n * k + band, 0, 1)
    return np.repeat(g[..., None], 3, axis=2) * np.array((0.92, 0.96, 1.0), np.float32)


def crt(content=None, w=870, h=645, seed=0, scan=0.22, vignette=0.55, tint=(0.94, 0.98, 1.06)):
    """Wrap a picture in the CRT screen look. content: premultiplied RGBA (any size, letterboxed to 4:3 over black),
    an (h, w, 3) RGB array, None (= static snow) or "off" (dark glass with a faint reflection). Returns the screen
    sprite (opaque inside a rounded rectangle)."""
    if content is None:
        img = static_rgb(w, h, seed)
    elif isinstance(content, str) and content == "off":
        img = np.zeros((h, w, 3), np.float32) + 0.035
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        img += 0.05 * np.exp(-(((xx - w * 0.32) / (w * 0.25)) ** 2 + ((yy - h * 0.28) / (h * 0.2)) ** 2))[..., None]
    else:
        c = np.asarray(content, np.float32)
        if c.shape[2] == 4: c = c[..., :3]                               # premultiplied over black
        s = min(w / c.shape[1], h / c.shape[0])
        cw, ch = int(round(c.shape[1] * s)), int(round(c.shape[0] * s))
        img = np.zeros((h, w, 3), np.float32)
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        img[y0:y0 + ch, x0:x0 + cw] = cv2.resize(c, (cw, ch), interpolation=cv2.INTER_AREA)
    img = img * np.array(tint, np.float32)
    lines = 1 - scan * (np.arange(h) % 4 >= 2).astype(np.float32)
    img = img * lines[:, None, None]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = ((xx / w - 0.5) * 2) ** 2 * 0.6 + ((yy / h - 0.5) * 2) ** 2 * 0.6
    img = img * np.clip(1 - vignette * d ** 1.5, 0, 1)[..., None]
    img = img + 0.05 * np.exp(-(((xx - w * 0.30) / (w * 0.16)) ** 2 + ((yy - h * 0.22) / (h * 0.10)) ** 2))[..., None]
    def mask(c):
        ink.round_rect(c, 0, 0, w, h, 46); c.set_source_rgb(1, 1, 1); c.fill()
    m = ink.draw(w, h, mask, ss=2)[..., 3]
    out = np.zeros((h, w, 4), np.float32); out[..., :3] = np.clip(img, 0, 1) * m[..., None]; out[..., 3] = m
    return out


def sprites(vcr_time="12:00"):
    vcr, vcr_glow = vcr_sprite(vcr_time); lamp, lamp_glow = lamp_sprite()
    return dict(wall=wall_sprite(), floor=floor_sprite(), tv=tv_sprite(),
                tv_top=wood_panel_sprite(1000, 480, 52), tv_side=wood_panel_sprite(480, 780, 53, base=(70, 44, 24)),
                vcr=vcr, vcr_glow=vcr_glow, vcr_top=wood_panel_sprite(440, 300, 62, base=(36, 36, 38)),
                table=table_sprite(), lamp=lamp, lamp_glow=lamp_glow, plant=plant_sprite(), frame=frame_sprite(),
                sofa=sofa_sprite())


# ------------------------------------------------------------------ build + light
def _pad_w(spr, width, pad=12):
    """cut_out pads `pad` px a side: the card width that makes the drawn part span `width`."""
    w = spr.shape[1]; return width * w / (w - 2 * pad)


def build(st, S=None, screen=None, screen_k=1.0, sofa=True, plant=True):
    """Room, TV (+ screen card), VCR, antenna, side table + lamp, plant, print, sofa. screen: a crt() sprite, None
    (static) or "off". screen_k = screen brightness. Returns the set's cards (cards['screen'] = the screen)."""
    S = S or sprites()
    M = MARGIN
    interior = dict(bend=0.0, sink=0.0, foot=False, foot_ao=0.0, edge=M, back=M)
    cards = {}
    cards["floor"] = st.card(S["floor"], 0.0, 2.8, 7.5, y=0.0, tilt=90, thick=0.01, layers=2, shadow=False, **interior)
    h, w = S["wall"].shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) * 7.0 / w                  # lamplight on the wall
    halo = np.exp(-((xx - 3.5 - LAMP_X) / 0.75) ** 2 - ((h * 7.0 / w - yy - 1.05) / 0.75) ** 2)
    cards["wall"] = st.card(S["wall"], 0.0, WALL_Z, 7.0, y=0.0, thick=0.01, layers=2, shadow=False, trans=0.0,
                            glow=halo * S["wall"][..., :3].mean(2) * 3.0, glow_col=(0.34, 0.19, 0.08), **interior)
    tv = st.card(S["tv"], 0.0, TV_Z, _pad_w(S["tv"], TV_W, 12), y=0.0, thick=0.02, trans=0.0, **interior)
    tv.move_to(0.5, 1.0, (0.0, 0.0, TV_Z)); cards["tv"] = tv
    top = st.card(S["tv_top"], 0.0, 0.0, TV_W, y=0.0, tilt=90, thick=0.02, layers=6, trans=0.0, **interior)
    cards["tv_top"] = top.move_to(0.5, 0.5, (0.0, TV_H + 0.008, TV_Z - TV_D / 2))
    for sx in (-1, 1):
        sd = st.card(S["tv_side"], 0.0, 0.0, TV_D, y=0.0, yaw=90 * sx, thick=0.02, trans=0.0, **interior)
        cards[f"tv_side{sx}"] = sd.move_to(0.5, 0.5, (sx * (TV_W / 2 - 0.012), LEG_H + (TV_H - LEG_H) / 2, TV_Z - TV_D / 2))
    if screen is None or isinstance(screen, str): screen = crt(screen)
    sc = st.card(screen, 0.0, 0.0, SCREEN_W, y=0.0, thick=0.004, layers=2, lit=0.0, emit=0.55 * screen_k - 0.45,
                 shadow=False, **interior)
    cards["screen"] = sc.move_to(0.5, 0.5, SCREEN_C)
    # VCR on the cabinet, left of the antenna
    vx, vz = -0.18, TV_Z - 0.10
    vcr = st.card(S["vcr"], 0.0, 0.0, _pad_w(S["vcr"], 0.44, 10), y=0.0, thick=0.01, layers=3, trans=0.0,
                  glow=S["vcr_glow"], glow_col=(2.2, 0.35, 0.18), **interior)
    cards["vcr"] = vcr.move_to(0.5, 0.5, (vx, TV_H + 0.016 + 0.0475, vz))
    vt = st.card(S["vcr_top"], 0.0, 0.0, 0.44, y=0.0, tilt=90, thick=0.006, layers=2, trans=0.0, **interior)
    cards["vcr_top"] = vt.move_to(0.5, 0.5, (vx, TV_H + 0.016 + 0.095, vz - 0.15))
    # rabbit ears
    b = np.array([0.28, TV_H + 0.03, TV_Z - 0.22])
    st.sphere(b, 0.035, (0.10, 0.10, 0.11), gloss=0.5)
    for ang in (-28, 34):
        a = math.radians(ang); L_ = 0.62
        tip = b + np.array([math.sin(a) * L_, math.cos(a) * L_ * 0.95, -0.06])
        st.tube(np.array([b + (0, 0.02, 0), tip]), radius=0.004, color=(0.72, 0.72, 0.74), sides=6, gloss=0.8)
        st.sphere(tip, 0.008, (0.72, 0.72, 0.74), gloss=0.8)
    # side table + lamp on the right, plant on the left, a print on the wall
    cards["table"] = st.card(S["table"], TABLE_X, WALL_Z + 0.35, _pad_w(S["table"], 0.50), y=0.0, thick=0.012, trans=0.0, **interior)
    cards["lamp"] = st.card(S["lamp"], LAMP_X, WALL_Z + 0.33, _pad_w(S["lamp"], 0.40), y=0.585, thick=0.006,
                            glow=S["lamp_glow"], glow_col=(1.5, 1.0, 0.55), fill=0.6, **interior)
    if plant:
        cards["plant"] = st.card(S["plant"], PLANT_X, WALL_Z + 0.40, _pad_w(S["plant"], 0.62), y=0.0, thick=0.006, yaw=8, **interior)
    pr = st.card(S["frame"], 0.0, 0.0, 0.62, y=0.0, thick=0.012, layers=4, trans=0.0, **interior)
    cards["frame"] = pr.move_to(0.5, 0.5, (1.05, 1.62, WALL_Z + 0.015))
    if sofa:
        cards["sofa"] = st.card(S["sofa"], SOFA_X, SOFA_Z, _pad_w(S["sofa"], 1.9), y=0.0, thick=0.03, yaw=-8,
                                trans=0.0, **interior)
    return cards


def tv_light(k=1.0, t=None):
    """The TV screen as the film's torch: a broad cool spot from just in front of the glass into the room. t: optional
    time for a slight picture flicker (None for stills)."""
    f = 1.0 if t is None else 1.0 + 0.05 * math.sin(t * 2 * math.pi * 1.7) + 0.03 * math.sin(t * 2 * math.pi * 5.3)
    pos = SCREEN_C + np.array([0.0, 0.0, 0.10])
    return R.Torch(pos, pos + np.array([0.15, -0.10, 2.0]), cone=62.0, color=(0.62, 0.74, 1.0),
                   intensity=1.1 * k * f, size=0.20, rng=9.0)


def light(st):
    """Night room: the TV (passed per frame as the torch) is the key; the directional slot is the warm table lamp from
    the right, kept low; a very low warm ambient fills the shadows."""
    st.moon_dir = st_normalize((0.75, 0.55, 0.35)); st.moon_col = np.array((0.95, 0.62, 0.34)) * 0.30
    st.moon_box = (-2.5, 2.5, -0.05, 2.8, -1.3, 1.8); st.moon_soft = 0.05
    st.fill_dir = st_normalize((0.10, 0.35, 0.93)); st.fill_col = np.array((0.095, 0.100, 0.125))
    st.fill_ground = 0.0; st.fill_mesh = 0.6
    st.amb_sky = np.array((0.050, 0.046, 0.052)); st.amb_ground = np.array((0.040, 0.032, 0.028))
    st.haze_col = np.array((0.010, 0.010, 0.012)); st.haze_k = 0.01
    st.mist_k = 0.0; st.beam = 0.0; st.exposure = 1.75


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Floor and wall": f"y 0; wall at z {WALL_Z:g}",
    "Television": f"front z {TV_Z:g}, x {-TV_W / 2:g} to {TV_W / 2:g}, top at y {TV_H:g}",
    "Its screen": f"middle ({SCREEN_C[0]:.2f}, {SCREEN_C[1]:.2f}, {SCREEN_C[2]:.2f}), {SCREEN_W:.2f} x {(SCREEN_PX[3] - SCREEN_PX[1]) / 1000:.2f} m",
    "Side table with the lamp": f"middle x {TABLE_X:g}, z {WALL_Z + 0.35:.2f}",
    "Plant": f"x {PLANT_X:g}, z {WALL_Z + 0.40:.2f}",
    "Sofa": f"middle x {SOFA_X:g}, z {SOFA_Z:g}; free floor between it and the television",
}


# ------------------------------------------------------------------ camera presets
SC = tuple(float(v) for v in SCREEN_C)
CAMERAS = {
    "169": {
        "wide": dict(eye=(0.30, 1.20, 3.0), target=(0.0, 0.85, -0.6), fov=40.0),
        "push_tv": dict(a=dict(eye=(0.20, 1.10, 2.6), target=(0.0, 0.75, TV_Z), fov=40.0),
                        b=dict(eye=(SC[0], SC[1] + 0.02, 0.45), target=(SC[0], SC[1], TV_Z), fov=40.0)),
    },
    "916": {
        "wide": dict(eye=(0.30, 1.25, 3.2), target=(0.0, 0.88, -0.6), fov=58.0),
        "push_tv": dict(a=dict(eye=(0.15, 1.05, 2.4), target=(SC[0] * 0.6, 0.78, TV_Z), fov=55.0),
                        b=dict(eye=(SC[0], SC[1] + 0.03, 0.85), target=(SC[0], SC[1], TV_Z), fov=55.0)),
        "screen": dict(a=dict(eye=(SC[0], SC[1] + 0.02, TV_Z + 1.30), target=(SC[0], SC[1] - 0.02, TV_Z), fov=50.0),
                       b=dict(eye=(SC[0], SC[1] + 0.02, TV_Z + 1.12), target=(SC[0], SC[1] - 0.02, TV_Z), fov=50.0)),
        "lateral": dict(a=dict(eye=(-0.75, 1.10, 1.9), target=(-0.20, 0.80, TV_Z), fov=55.0),
                        b=dict(eye=(0.55, 1.10, 1.9), target=(0.05, 0.80, TV_Z), fov=55.0)),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    a, b = R.preset(CAMERAS, st, name); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = R.preset(CAMERAS, st, name); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=None):
    """Some of the cameras side by side, as a PNG file next to this one."""
    picture(sys.modules[__name__], (("916", "wide", 0), ("916", "push_tv", 1), ("916", "screen", 0), ("916", "lateral", 1), ("169", "wide", 0)), tv_light(), path)


if __name__ == "__main__":
    preview()
