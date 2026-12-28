"""Drawn props: silhouettes, cards, documents and small objects. Sprites, generic shapes only: people have no faces, and
writing that nobody is meant to read is scribble, never invented words.

    hiker_standing(seed, pose="walk"|"stand"|"hold")   a figure, feet at the sprite's bottom edge; returns (sprite, info)
    hooded_bust(seed)          head and shoulders for a print
    polaroid_person(name)      a print of that silhouette with a typed name
    diary_page(quote)          lined page with the quote written out and marked; returns (sprite, info)
    index_card(lines), note_card(lines), quote_card(lines, who), kraft_tag(words), chapter_card(num, title), case_folder(label)
"""
import math
import numpy as np, cv2

from . import ink, paper
from .lettering import font, text

SIL = (38, 42, 52)            # silhouette ink (blue-charcoal paper)
KRAFT = (190, 158, 110)
CARD = (238, 234, 222)


def hooded_bust(w=300, h=420, seed=0):
    """Head-and-shoulders of a hiker in a parka with the hood up, as one dark silhouette (no face features):
    the hood dome runs straight into broad sloping shoulders, so it never reads as a dot over a half-disc.
    seed varies the turn of the head, the hood peak, the parka tone and the backdrop a little."""
    r = np.random.default_rng(seed + 101)
    turn = r.uniform(-14, 14); peak = r.uniform(0, 10); sh = r.uniform(-6, 8)
    tone = r.uniform(0.9, 1.15); bg = r.uniform(-10, 10)
    def draw(c):
        c.rectangle(0, 0, w, h)
        c.set_source(ink.linear(0, 0, 0, h, [(0, (190 + bg, 198 + bg, 210 + bg)), (1, (146 + bg, 156 + bg, 172 + bg))])); c.fill()
        cx = w / 2
        hx = cx + turn                                           # hood centre (the head turned a little)
        def path():
            c.move_to(cx - 150, h + 2)
            c.curve_to(cx - 150, 340, cx - 138, 296 + sh, cx - 98, 284 + sh)        # left shoulder
            c.curve_to(cx - 78, 278 + sh, hx - 66, 266, hx - 70, 238)               # into the hood (no neck gap)
            c.curve_to(hx - 84, 168, hx - 60, 96 - peak, hx, 88 - peak)           # hood dome, slightly peaked
            c.curve_to(hx + 60, 96 - peak, hx + 84, 168, hx + 70, 238)
            c.curve_to(hx + 66, 266, cx + 78, 278 - sh, cx + 98, 284 - sh)
            c.curve_to(cx + 138, 296 - sh, cx + 150, 340, cx + 150, h + 2)            # right shoulder
            c.close_path()
        path()
        k = tone
        c.set_source(ink.linear(0, 90, 0, h, [(0, (50 * k, 54 * k, 64 * k)), (1, (34 * k, 37 * k, 46 * k))])); c.fill()
        # fur ruff: a soft lighter fringe just inside the front of the hood (texture, not a face)
        c.save(); path(); c.clip()
        rr = np.random.default_rng(seed + 7)
        c.set_line_width(4)
        for i in range(70):
            a = math.pi * (0.10 + 0.80 * i / 69)
            x0 = hx - 50 * math.cos(a); y0 = 176 - 66 * math.sin(a)
            L = rr.uniform(8, 16)
            c.move_to(x0, y0); c.line_to(x0 + L * math.cos(a) * 0.6, y0 + L * 0.9)
            c.set_source_rgba(0.62, 0.64, 0.68, rr.uniform(0.18, 0.40)); c.stroke()
        # the shadowed hood opening, darker than the parka
        c.save(); c.translate(hx, 186); c.scale(1.0, 1.28); c.arc(0, 0, 40, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(0.06, 0.06, 0.08, 0.85); c.fill()
        # zipper and a shoulder seam
        c.set_source_rgba(0.70, 0.72, 0.78, 0.45); c.set_line_width(3)
        c.move_to(cx + turn * 0.3, 296); c.line_to(cx + turn * 0.15 + 2, h); c.stroke()
        c.set_line_width(2)
        for y in range(304, h, 14):
            x = cx + turn * 0.3 - (y - 296) / (h - 296) * turn * 0.15
            c.move_to(x - 4, y); c.line_to(x + 4, y); c.stroke()
        c.set_source_rgba(0, 0, 0, 0.35); c.set_line_width(3)
        c.move_to(cx - 112, 300 + sh); c.curve_to(cx - 96, 330, cx - 92, 380, cx - 94, h); c.stroke()
        c.move_to(cx + 112, 300 - sh); c.curve_to(cx + 96, 330, cx + 92, 380, cx + 94, h); c.stroke()
        c.restore()
    return ink.draw(w, h, draw, ss=2)


def case_folder(w=620, h=440, label=None):
    """A case folder with tie strings and a stamped label box (generic, no real document); label is typed into the box."""
    def draw(c):
        ink.round_rect(c, 0, 20, w, h - 20, 8); c.set_source(ink.linear(0, 0, w, h, [(0, (198, 172, 120)), (1, (168, 142, 96))])); c.fill()
        ink.round_rect(c, 40, 0, 200, 50, 6); c.fill()
        c.rectangle(w / 2 - 170, 110, 340, 120); c.set_source_rgba(0.1, 0.1, 0.12, 0.85); c.set_line_width(4); c.stroke()
        c.set_source_rgb(*ink.colour((40, 36, 30))); c.set_line_width(5)
        c.move_to(w / 2, h - 10); c.line_to(w / 2, h + 40); c.stroke()
    s = ink.draw(w, h + 40, draw, ss=2)
    if label: t = ink.trim(text(label, "type", 56, color=(40, 36, 30))); ink.over(s, t, (w - t.shape[1]) // 2, 170 - t.shape[0] // 2)
    return s


def _tone(seed, base=SIL, spread=10):
    r = np.random.default_rng(seed)
    return tuple(int(np.clip(v + r.integers(-spread, spread + 1), 0, 255)) for v in base)


# ------------------------------------------------------------------ people
def hiker_standing(seed=0, pose="walk", skis=True, flag=None, h=640, poles=True):
    """A hiker in a parka with the hood up, backpack, as one dark paper silhouette; feet on the sprite's bottom edge.
    pose "walk": profile walking right on skis with a pole planted ahead (a row of these reads as 'heading off');
    "stand": frontal, arms down, skis held upright at the side; "hold": frontal, both hands forward at chest height
    (something can be put in them: hands_uv in the returned info). flag: text of a small paper pennant on a pole held
    upright beside the figure (stand/hold only). Returns (sprite, info) with info["feet_u"], info["hands_uv"]."""
    r = np.random.default_rng(seed)
    k = h / 640.0
    tall = r.uniform(0.94, 1.0); bulk = r.uniform(0.92, 1.08)
    col = ink.colour(_tone(seed)); pack_col = ink.colour(_tone(seed + 50, (30, 33, 40), 6))
    walk = pose == "walk"
    w = int((760 if walk else 330) * k) if (skis or poles or flag) else int(300 * k)
    if flag and not walk: w = int(430 * k)
    gy = h - 6 * k
    cx = (w * 0.46) if walk else (150 * k)
    top = gy - 600 * k * tall
    info = {}

    def body(c):
        hw = 62 * k * bulk                                   # half width at the shoulders
        sy = top + 118 * k                                   # shoulder line
        hy = top + 330 * k                                   # hem of the parka
        # hood: a narrower dome sitting into sloped shoulders; the parka narrows to the waist, flares to the hem
        hr = hw * 0.62
        c.move_to(cx - hw, sy + 26 * k)
        c.curve_to(cx - hw, sy + 4 * k, cx - hr * 1.15, sy - 4 * k, cx - hr, sy - 14 * k)
        c.curve_to(cx - hr * 1.05, top + 20 * k, cx - hr * 0.4, top, cx + 2 * k, top)
        c.curve_to(cx + hr * 0.5, top, cx + hr * 1.08, top + 22 * k, cx + hr, sy - 14 * k)
        c.curve_to(cx + hr * 1.15, sy - 4 * k, cx + hw, sy + 4 * k, cx + hw, sy + 26 * k)
        c.curve_to(cx + hw * 0.86, sy + 120 * k, cx + hw * 0.86, sy + 150 * k, cx + hw * 1.02, hy)
        c.line_to(cx - hw * 1.02, hy)
        c.curve_to(cx - hw * 0.86, sy + 150 * k, cx - hw * 0.86, sy + 120 * k, cx - hw, sy + 26 * k)
        c.close_path(); c.set_source_rgb(*col); c.fill()
        return hw, sy, hy

    def draw(c):
        hw, sy, hy = None, None, None
        if walk:
            # skis under the feet, tips up at the front (right)
            if skis:
                for dx, dy in ((-8 * k, 0), (10 * k, -5 * k)):
                    c.move_to(cx - 330 * k + dx, gy + dy); c.line_to(cx + 300 * k + dx, gy + dy)
                    c.curve_to(cx + 330 * k + dx, gy + dy, cx + 345 * k + dx, gy - 16 * k + dy, cx + 352 * k + dx, gy - 26 * k + dy)
                    c.set_line_width(7 * k); c.set_source_rgb(*col); c.stroke()
            # legs: back leg trailing, front leg stepping
            for (x0, x1) in ((cx - 30 * k, cx - 95 * k), (cx + 20 * k, cx + 70 * k)):
                c.move_to(x0 - 26 * k, top + 320 * k); c.line_to(x0 + 26 * k, top + 320 * k)
                c.line_to(x1 + 18 * k, gy - 6 * k); c.line_to(x1 - 22 * k, gy - 6 * k); c.close_path()
                c.set_source_rgb(*col); c.fill()
            # backpack behind (left)
            ink.round_rect(c, cx - 118 * k * bulk, top + 108 * k, 92 * k, 190 * k, 22 * k); c.set_source_rgb(*pack_col); c.fill()
            hw, sy, hy = body(c)
            if poles:                                        # front arm + planted pole, back pole trailing
                c.set_line_width(5 * k); c.set_source_rgb(*col)
                c.move_to(cx + 40 * k, sy + 70 * k); c.line_to(cx + 175 * k, gy - 2 * k); c.stroke()
                c.move_to(cx - 30 * k, sy + 80 * k); c.line_to(cx - 210 * k, gy - 2 * k); c.stroke()
                c.set_line_width(26 * k); c.set_line_cap(1)
                c.move_to(cx + 20 * k, sy + 40 * k); c.line_to(cx + 52 * k, sy + 150 * k); c.stroke()
        else:
            # legs straight, slightly apart
            for x0 in (cx - 34 * k, cx + 34 * k):
                c.move_to(x0 - 26 * k, top + 320 * k); c.line_to(x0 + 26 * k, top + 320 * k)
                c.line_to(x0 + 22 * k, gy); c.line_to(x0 - 24 * k, gy); c.close_path()
                c.set_source_rgb(*col); c.fill()
            if skis:                                         # a pair of skis held upright on his right (viewer's left)
                for dx in (-118 * k, -100 * k):
                    x = cx + dx
                    c.move_to(x - 6 * k, gy); c.line_to(x - 6 * k, top + 20 * k)
                    c.curve_to(x - 6 * k, top - 10 * k, x + 6 * k, top - 10 * k, x + 6 * k, top + 20 * k)
                    c.line_to(x + 6 * k, gy); c.close_path(); c.set_source_rgb(*ink.colour(_tone(seed + 7, (52, 44, 36), 6))); c.fill()
            hw, sy, hy = body(c)
            c.set_line_width(24 * k); c.set_line_cap(1); c.set_source_rgb(*col)
            if pose == "hold":                               # forearms forward: hands meet below the chest
                for s in (-1, 1):
                    c.move_to(cx + s * hw * 0.95, sy + 30 * k); c.line_to(cx + s * 40 * k, sy + 150 * k); c.stroke()
                info["hands_uv"] = (cx / w, (sy + 160 * k) / h)
            else:                                            # arms hang clear of the waist (reads as arms, not a sack)
                c.set_line_width(22 * k)
                for s in (-1, 1):
                    c.move_to(cx + s * hw * 0.98, sy + 30 * k); c.curve_to(cx + s * hw * 1.18, sy + 90 * k, cx + s * hw * 1.24, sy + 150 * k,
                                                                         cx + s * hw * 1.22, sy + 196 * k); c.stroke()
                info["hands_uv"] = ((cx + hw * 1.22) / w, (sy + 200 * k) / h)
            if flag:                                         # a pole on his left (viewer's right) with a paper pennant
                px = cx + hw * 1.3 + 6 * k
                c.set_line_width(5 * k); c.set_source_rgb(*ink.colour((60, 50, 40)))
                c.move_to(px, gy); c.line_to(px, top - 6 * k); c.stroke()
        return hw

    s = ink.draw(w, h, draw, ss=2)
    if flag and not walk:
        t = text(flag, "type", 30 * k, color=(30, 28, 26), pad=3, tracking=2)
        th, tw = t.shape[:2]
        fw, fh = tw + int(30 * k), th + int(16 * k)
        def pennant(c):
            c.move_to(0, 0); c.line_to(fw, 3 * k); c.line_to(fw - 10 * k, fh / 2); c.line_to(fw, fh - 3 * k); c.line_to(0, fh)
            c.close_path(); c.set_source_rgb(*ink.colour(CARD)); c.fill()
        p = ink.draw(fw, fh, pennant, ss=2)
        ink.over(p, t, int(10 * k), int(8 * k))
        px = int(cx + 62 * k * bulk * 1.3 + 6 * k)
        if px + fw > w: p = cv2.resize(p, (w - px - 1, int(fh * (w - px - 1) / fw))); fw, fh = p.shape[1], p.shape[0]
        ink.over(s, p, px + 2, int(top - 6 * k))
    info["feet_u"] = cx / w
    return s, info


def _scribble(c, x0, y, x1, r, k=1.0, col=(0.16, 0.18, 0.34, 0.85)):
    """A line of 'handwriting' that is not words: loops along a baseline."""
    c.set_source_rgba(*col); c.set_line_width(1.8 * k)
    x = x0; c.move_to(x, y)
    while x < x1:
        step = r.uniform(5, 11) * k
        c.curve_to(x + step * 0.3, y - r.uniform(4, 13) * k, x + step * 0.7, y + r.uniform(-1, 4) * k, x + step, y + r.uniform(-1.5, 1.5) * k)
        x += step
        if r.random() < 0.13: x += r.uniform(6, 12) * k; c.move_to(x, y)
    c.stroke()


def diary_page(quote, w=900, h=1180, seed=4, before=4, after=3, highlight=True, size=64):
    """A lined notebook page: `before` lines of scribble, the quote written out in the hand font (wrapped), a yellow
    marker stripe behind it if highlight, then `after` scribble lines. Returns (sprite, info) with info["quote_box"]
    = (u0, v0, u1, v1) of the highlighted block on the sprite (for a camera to aim at)."""
    r = np.random.default_rng(seed)
    gap = int(size * 1.25); m = int(w * 0.11)
    words = quote.split(); lines, cur = [], ""
    f = font("hand", size)
    for wd in words:
        t = (cur + " " + wd).strip()
        if f.getlength(t) > w - m - 40 and cur: lines.append(cur); cur = wd
        else: cur = t
    if cur: lines.append(cur)
    y_q = int(h * 0.12) + before * gap

    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source(ink.linear(0, 0, w, h, [(0, (240, 236, 222)), (1, (222, 214, 192))])); c.fill()
        c.set_source_rgba(0.35, 0.5, 0.75, 0.35); c.set_line_width(1.5)
        for y in range(int(h * 0.12), h - 20, gap): c.move_to(0, y); c.line_to(w, y); c.stroke()
        c.set_source_rgba(0.8, 0.25, 0.25, 0.45); c.move_to(m - 10, 0); c.line_to(m - 10, h); c.stroke()
        for i in range(before):
            _scribble(c, m, int(h * 0.12) + i * gap - 6, w - r.uniform(40, 160), r, k=size / 40)
        y = y_q + (len(lines) + 0) * gap
        for i in range(after):
            _scribble(c, m, y + i * gap - 6, w - r.uniform(60, 260), r, k=size / 40)
        if highlight:
            for i, ln in enumerate(lines):
                yy = y_q + i * gap
                c.rectangle(m - 6, yy - size * 0.86, f.getlength(ln) + 18, size * 0.82)
                c.set_source_rgba(0.98, 0.86, 0.22, 0.55); c.fill()
    s = ink.draw(w, h, draw, ss=1)
    for i, ln in enumerate(lines):
        t = text(ln, "hand", size, color=(32, 38, 84), pad=2)
        ink.over(s, t, m, y_q + i * gap - t.shape[0] + int(size * 0.28))
    tw = max(f.getlength(ln) for ln in lines) + 18
    info = {"quote_box": ((m - 6) / w, (y_q - size) / h, (m + tw) / w, (y_q + (len(lines) - 1) * gap + size * 0.2) / h)}
    return s, info


def polaroid_person(name=None, seed=0, w=420):
    """A polaroid of a hooded silhouette (hooded_bust) with a typed name under it."""
    return paper.photo_print(hooded_bust(seed=seed), label=name, w=w, seed=seed, label_size=int(w * 0.075))


def index_card(lines, w=720, size=40, seed=2, red_rule=True):
    """A white index card with typed lines (first line on the red rule)."""
    gap = int(size * 1.45); h = int(gap * (len(lines) + 1.4))
    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source(ink.linear(0, 0, w, h, [(0, CARD), (1, (222, 216, 200))])); c.fill()
        c.set_source_rgba(0.35, 0.5, 0.75, 0.3); c.set_line_width(1.4)
        for i in range(1, len(lines) + 2): c.move_to(0, int(gap * 0.4) + i * gap); c.line_to(w, int(gap * 0.4) + i * gap); c.stroke()
        if red_rule: c.set_source_rgba(0.8, 0.2, 0.2, 0.55); c.move_to(0, int(gap * 0.4) + gap); c.line_to(w, int(gap * 0.4) + gap); c.stroke()
    s = ink.draw(w, h, draw, ss=1)
    for i, ln in enumerate(lines):
        t = text(ln, "type", size, color=(28, 26, 24), pad=2, tracking=1)
        if t.shape[1] > w - 40: t = cv2.resize(t, (w - 40, int(t.shape[0] * (w - 40) / t.shape[1])), interpolation=cv2.INTER_AREA)
        ink.over(s, t, 24, int(gap * 0.4) + (i + 1) * gap - t.shape[0] + int(size * 0.25))
    return s


def kraft_tag(words, size=40, seed=1):
    """A brown shipping tag (clipped corners, reinforced hole, a loop of string) with typed text."""
    t = text(words, "type", size, color=(26, 22, 18), pad=3, tracking=2)
    th, tw = t.shape[:2]
    w, h = tw + int(size * 2.6), th + int(size * 0.9)
    def draw(c):
        cc = h * 0.28
        c.move_to(cc, 0); c.line_to(w, 0); c.line_to(w, h); c.line_to(cc, h); c.line_to(0, h - cc); c.line_to(0, cc); c.close_path()
        c.set_source(ink.linear(0, 0, w, h, [(0, KRAFT), (1, (168, 136, 92))])); c.fill()
        c.arc(h * 0.42, h / 2, h * 0.17, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((214, 196, 160))); c.fill()
        c.arc(h * 0.42, h / 2, h * 0.08, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((40, 32, 24))); c.fill()
    s = ink.draw(w, h, draw, ss=2)
    return ink.over(s, t, int(size * 1.9), (h - th) // 2)


def polaroid_blank(w=420, seed=0):
    """An empty polaroid frame: white border, a blank pale window, no caption."""
    r = np.random.default_rng(seed)
    ih = 96; iw = 96
    g = np.linspace(0.74, 0.62, ih, dtype=np.float32)[:, None] * np.ones((1, iw), np.float32)
    g = g + cv2.GaussianBlur(r.normal(0, 1, (ih, iw)).astype(np.float32), (0, 0), 2.0) * 0.03
    inner = np.ones((ih, iw, 4), np.float32); inner[..., 0] = g * 0.98; inner[..., 1] = g; inner[..., 2] = g * 0.95
    return paper.photo_print(inner, label=None, w=w, seed=seed)


def polaroid_slot(w=420):
    """A missing print: a dashed chalk outline in polaroid proportions (transparent inside)."""
    ih = int(w * 0.80); h = int(ih + w * 0.07 + w * 0.18)
    def draw(c):
        ink.round_rect(c, w * 0.04, w * 0.04, w * 0.92, h - w * 0.08, w * 0.03)
        c.set_source_rgba(0.93, 0.91, 0.84, 0.10); c.fill_preserve()
        c.set_source_rgba(0.98, 0.95, 0.86, 1.0); c.set_line_width(max(4.0, w * 0.022)); c.set_dash([w * 0.045, w * 0.03]); c.stroke()
    return ink.draw(w, h, draw, ss=1)


def chapter_card(num="1", title="THE LETTER", w=1100):
    """Chapter title card: a red numeral block, a dot, the title in condensed caps. Paper version of the chapter card."""
    h = int(w * 0.34)
    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source(ink.linear(0, 0, w, h, [(0, (240, 236, 222)), (1, (220, 212, 194))])); c.fill()
        bw = h * 0.92
        c.rectangle(0, 0, bw, h); c.set_source(ink.linear(0, 0, bw, h, [(0, (178, 34, 34)), (1, (140, 24, 26))])); c.fill()
        c.set_source_rgba(0.1, 0.1, 0.1, 0.55); c.rectangle(bw + 28, h * 0.80, w - bw - 56, 5); c.fill()
        c.set_source_rgba(0.4, 0.34, 0.2, 0.18); c.set_line_width(6); c.rectangle(3, 3, w - 6, h - 6); c.stroke()
    s = ink.draw(w, h, draw, ss=1)
    n = text(num, "anton", int(h * 0.82), color=(242, 236, 220), pad=0)
    ink.over(s, n, int((h * 0.92 - n.shape[1]) / 2), int((h - n.shape[0]) / 2))
    t = text(title, "anton", int(h * 0.56), color=(28, 26, 24), pad=0, tracking=int(h * 0.03))
    k = min(1.0, (w - h * 0.92 - 70) / t.shape[1])
    if k < 1.0: t = cv2.resize(t, (int(t.shape[1] * k), int(t.shape[0] * k)), interpolation=cv2.INTER_AREA)
    ink.over(s, t, int(h * 0.92 + 40), int(h * 0.76 - t.shape[0]))
    return s


def paper_radio(w=900, seed=2):
    """A little tin radio seen from the front (grille, dial with ticks and a red needle, two knobs) with a telescopic
    antenna sticking up out of the top left. Lay it flat; the antenna points away from the viewer."""
    h = int(w * 0.80); r = np.random.default_rng(seed)
    def draw(c):
        bx0, by0, bx1, by1 = w * 0.04, h * 0.24, w * 0.96, h * 0.97
        # antenna (three telescoping sections, ball tip)
        c.set_line_cap(1); c.set_source_rgb(*ink.colour((176, 178, 174)))
        pts = [(w * 0.78, by0 + 4), (w * 0.60, h * 0.13), (w * 0.44, h * 0.045)]
        for k, wd in enumerate((11, 8, 5)):
            c.set_line_width(wd); c.move_to(*(pts[k - 1] if k else (w * 0.84, by0 + 4))); c.line_to(*pts[k]); c.stroke()
        c.arc(pts[-1][0], pts[-1][1], 9, 0, 2 * math.pi); c.fill()
        # body
        ink.round_rect(c, bx0, by0, bx1 - bx0, by1 - by0, w * 0.035)
        c.set_source(ink.linear(0, by0, 0, by1, [(0, (118, 128, 116)), (1, (78, 88, 80))])); c.fill_preserve()
        c.set_source_rgba(0.06, 0.07, 0.06, 0.9); c.set_line_width(7); c.stroke()
        ink.round_rect(c, bx0 + w * 0.03, by0 + w * 0.03, bx1 - bx0 - w * 0.06, by1 - by0 - w * 0.06, w * 0.02)
        c.set_source_rgba(1, 1, 1, 0.08); c.set_line_width(3); c.stroke()
        # speaker grille: circle with slits
        gx, gy, gr = w * 0.29, (by0 + by1) / 2, (by1 - by0) * 0.36
        c.arc(gx, gy, gr, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((48, 54, 50))); c.fill()
        c.save(); c.arc(gx, gy, gr - 8, 0, 2 * math.pi); c.clip()
        c.set_source_rgb(*ink.colour((140, 148, 136))); c.set_line_width(6)
        for yy in np.arange(gy - gr, gy + gr, 17): c.move_to(gx - gr, yy); c.line_to(gx + gr, yy); c.stroke()
        c.restore()
        # dial window
        dx0, dy0, dx1, dy1 = w * 0.55, by0 + (by1 - by0) * 0.12, w * 0.91, by0 + (by1 - by0) * 0.50
        ink.round_rect(c, dx0, dy0, dx1 - dx0, dy1 - dy0, 10); c.set_source(ink.linear(0, dy0, 0, dy1, [(0, (226, 214, 176)), (1, (190, 176, 134))])); c.fill_preserve()
        c.set_source_rgb(*ink.colour((30, 30, 28))); c.set_line_width(6); c.stroke()
        c.set_source_rgba(0.1, 0.09, 0.07, 0.9)
        n = 24
        for i in range(n + 1):
            x = dx0 + 18 + (dx1 - dx0 - 36) * i / n; long = i % 4 == 0
            c.set_line_width(3 if long else 1.6); c.move_to(x, dy1 - 10); c.line_to(x, dy1 - (44 if long else 28)); c.stroke()
        c.set_source_rgb(*ink.colour((196, 36, 30))); c.set_line_width(4)
        nx = dx0 + (dx1 - dx0) * 0.62; c.move_to(nx, dy0 + 8); c.line_to(nx, dy1 - 8); c.stroke()
        # knobs
        for kx, kr in ((w * 0.64, (by1 - by0) * 0.15), (w * 0.82, (by1 - by0) * 0.15)):
            ky = by0 + (by1 - by0) * 0.74
            c.arc(kx, ky, kr * 1.12, 0, 2 * math.pi); c.set_source_rgba(0, 0, 0, 0.45); c.fill()
            c.arc(kx, ky, kr, 0, 2 * math.pi)
            c.set_source(ink.linear(kx - kr, ky - kr, kx + kr, ky + kr, [(0, (214, 190, 120)), (1, (122, 98, 52))])); c.fill()
            c.set_source_rgb(*ink.colour((60, 46, 24))); c.set_line_width(5); c.move_to(kx, ky); c.line_to(kx + kr * 0.7, ky - kr * 0.55); c.stroke()
    return ink.draw(w, h, draw, ss=1)


def paper_camera(w=620, seed=1):
    """A small rangefinder camera from the front: black leatherette body, silver top plate with two windows and a
    shutter button, a big lens with rings."""
    h = int(w * 0.66)
    def draw(c):
        x0, y0, x1, y1 = w * 0.03, h * 0.10, w * 0.97, h * 0.96
        ink.round_rect(c, x0, y0, x1 - x0, y1 - y0, w * 0.04); c.set_source(ink.linear(0, y0, 0, y1, [(0, (50, 50, 54)), (1, (20, 20, 22))])); c.fill()
        c.save(); ink.round_rect(c, x0, y0, x1 - x0, y1 - y0, w * 0.04); c.clip()
        c.rectangle(x0, y0, x1 - x0, (y1 - y0) * 0.30); c.set_source(ink.linear(0, y0, 0, y0 + (y1 - y0) * 0.3, [(0, (214, 214, 208)), (1, (150, 150, 146))])); c.fill()
        c.restore()
        top = y0 + (y1 - y0) * 0.30
        c.set_source_rgba(0, 0, 0, 0.55); c.set_line_width(4); c.move_to(x0 + 6, top); c.line_to(x1 - 6, top); c.stroke()
        for wx, ww in ((w * 0.14, w * 0.10), (w * 0.27, w * 0.07)):      # viewfinder + rangefinder windows
            ink.round_rect(c, wx, y0 + (y1 - y0) * 0.07, ww, (y1 - y0) * 0.16, 5); c.set_source_rgb(*ink.colour((46, 58, 70))); c.fill()
        c.arc(w * 0.80, y0 + (y1 - y0) * 0.13, w * 0.035, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((120, 120, 116))); c.fill()
        lx, ly, lr = w * 0.5, y0 + (y1 - y0) * 0.66, (y1 - y0) * 0.34
        for k, (rad, col) in enumerate(((1.0, (150, 150, 146)), (0.90, (26, 26, 28)), (0.78, (88, 88, 90)), (0.66, (18, 18, 20)))):
            c.arc(lx, ly, lr * rad, 0, 2 * math.pi); c.set_source_rgb(*ink.colour(col)); c.fill()
        c.arc(lx, ly, lr * 0.52, 0, 2 * math.pi)
        c.set_source(ink.linear(lx - lr * 0.5, ly - lr * 0.5, lx + lr * 0.5, ly + lr * 0.5, [(0, (92, 120, 150)), (0.5, (24, 36, 54)), (1, (58, 78, 100))])); c.fill()
        c.arc(lx - lr * 0.18, ly - lr * 0.2, lr * 0.11, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.55); c.fill()
        for sx in (x0 + 14, x1 - 14):                                       # strap lugs
            c.arc(sx, y0 + (y1 - y0) * 0.55, 8, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((170, 170, 166))); c.fill()
    return ink.draw(w, h, draw, ss=1)


def question_paper(w=360, seed=5):
    """A red paper scrap with a big cream "?" cut on it."""
    h = int(w * 1.15)
    s = paper.sheet(w, h, (172, 30, 34), seed, tear=2.5)
    t = ink.trim(text("?", "anton", int(h * 0.82), color=(242, 234, 214)))
    ink.over(s, t, int((s.shape[1] - t.shape[1]) / 2), int((s.shape[0] - t.shape[0]) / 2))
    return s


def _ribbon(c, cx, y0, y1, wd, base, stripes, notch=0.0):
    x0, x1 = cx - wd / 2, cx + wd / 2
    c.move_to(x0, y0); c.line_to(cx, y0 + notch) if notch else None; c.line_to(x1, y0); c.line_to(x1, y1); c.line_to(x0, y1); c.close_path()
    c.save(); c.clip(); c.set_source_rgb(*ink.colour(base)); c.paint()
    for f0, f1, col in stripes:
        c.rectangle(x0 + wd * f0, y0, wd * (f1 - f0), y1 - y0); c.set_source_rgb(*ink.colour(col)); c.fill()
    c.set_source(ink.linear(x0, 0, x1, 0, [(0, (0, 0, 0), 0.28), (0.25, (0, 0, 0), 0.0), (0.75, (255, 255, 255), 0.0), (1, (0, 0, 0), 0.3)]))
    c.paint(); c.restore()


def medal_star(w=300):
    """A plain brass five-point star medal on a red ribbon (generic: no emblem, no state symbol). Tall sprite."""
    h = int(w * 2.05)
    def draw(c):
        cx = w / 2
        _ribbon(c, cx, 0, w * 0.86, w * 0.56, (168, 28, 30), [(0.07, 0.13, (236, 226, 196)), (0.87, 0.93, (236, 226, 196))], notch=w * 0.10)
        c.arc(cx, w * 0.92, w * 0.065, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((182, 150, 70))); c.set_line_width(6); c.stroke()
        sc, R = h - w * 0.52, w * 0.46
        ctr = (cx, sc); r_in = R * 0.42
        ptsO = [(cx + R * math.sin(math.radians(72 * i)), sc - R * math.cos(math.radians(72 * i))) for i in range(5)]
        ptsI = [(cx + r_in * math.sin(math.radians(72 * i + 36)), sc - r_in * math.cos(math.radians(72 * i + 36))) for i in range(5)]
        c.set_source_rgba(0, 0, 0, 0.35)
        c.move_to(ptsO[0][0] + 5, ptsO[0][1] + 7)
        for i in range(5): c.line_to(ptsI[i][0] + 5, ptsI[i][1] + 7); c.line_to(ptsO[(i + 1) % 5][0] + 5, ptsO[(i + 1) % 5][1] + 7)
        c.close_path(); c.fill()
        for i in range(5):                                                  # ten facets, light/dark alternating
            a, b, d = ptsO[i], ptsI[i], ptsO[(i + 1) % 5]
            for tri, col in (((a, b, ctr), (232, 196, 96)), ((b, d, ctr), (160, 124, 52))):
                c.move_to(*tri[0]); c.line_to(*tri[1]); c.line_to(*tri[2]); c.close_path(); c.set_source_rgb(*ink.colour(col)); c.fill()
        c.arc(cx, sc, R * 0.22, 0, 2 * math.pi); c.set_source(ink.linear(cx - R * .2, sc - R * .2, cx + R * .2, sc + R * .2, [(0, (240, 214, 130)), (1, (150, 112, 44))])); c.fill()
        c.arc(cx, sc, R * 0.22, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((120, 90, 34))); c.set_line_width(4); c.stroke()
    return ink.draw(w, h, draw, ss=1)


def medal_round(w=300):
    """A plain silver round medal (pearled rim, ring, empty field) on a grey-blue ribbon. Tall sprite."""
    h = int(w * 1.9)
    def draw(c):
        cx = w / 2
        _ribbon(c, cx, 0, w * 0.82, w * 0.56, (86, 100, 124), [(0.06, 0.12, (224, 218, 196)), (0.44, 0.56, (176, 40, 36)), (0.88, 0.94, (224, 218, 196))], notch=w * 0.10)
        c.arc(cx, w * 0.88, w * 0.06, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((170, 172, 176))); c.set_line_width(6); c.stroke()
        R = w * 0.40; cy = h - R - w * 0.06
        c.arc(cx + 5, cy + 7, R, 0, 2 * math.pi); c.set_source_rgba(0, 0, 0, 0.35); c.fill()
        c.arc(cx, cy, R, 0, 2 * math.pi); c.set_source(ink.linear(cx - R, cy - R, cx + R, cy + R, [(0, (226, 228, 232)), (1, (104, 108, 116))])); c.fill()
        for k in range(36):
            a = k * math.pi / 18
            c.arc(cx + R * 0.90 * math.cos(a), cy + R * 0.90 * math.sin(a), R * 0.035, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((196, 198, 202))); c.fill()
        c.arc(cx, cy, R * 0.80, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((90, 94, 102))); c.set_line_width(4); c.stroke()
        c.arc(cx, cy, R * 0.72, 0, 2 * math.pi); c.set_source(ink.linear(cx - R, cy - R, cx + R, cy + R, [(0, (186, 190, 196)), (1, (150, 154, 162))])); c.fill()
        c.arc(cx, cy, R * 0.72, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((110, 114, 122))); c.set_line_width(3); c.stroke()
    return ink.draw(w, h, draw, ss=1)


def speech_bubble(lines=("WHO IS", "THERE?"), w=760, size=None):
    """A comic speech bubble on a cut card: cream bubble, dark outline, tail down-left, marker caps."""
    size = size or int(w * 0.17); gap = int(size * 1.12)
    h = int(gap * len(lines) + w * 0.30)
    def draw(c):
        bh = h - w * 0.13
        ink.round_rect(c, 8, 8, w - 16, bh, min(bh, w) * 0.42)
        c.set_source_rgb(*ink.colour((246, 242, 230))); c.fill_preserve(); c.set_source_rgb(*ink.colour((30, 28, 26))); c.set_line_width(9); c.stroke()
        c.move_to(w * 0.20, bh); c.line_to(w * 0.12, h - 10); c.line_to(w * 0.36, bh - 2); c.close_path()
        c.set_source_rgb(*ink.colour((246, 242, 230))); c.fill_preserve(); c.set_source_rgb(*ink.colour((30, 28, 26))); c.stroke()
        c.set_source_rgb(*ink.colour((246, 242, 230))); c.rectangle(w * 0.205, bh - 10, w * 0.15, 14); c.fill()
    s = ink.draw(w, h, draw, ss=1)
    bh = h - w * 0.13
    y = (bh - gap * len(lines)) / 2 + 10
    for i, ln in enumerate(lines):
        t = text(ln, "marker", size, color=(28, 26, 24), pad=0, tracking=2)
        ink.over(s, t, int((w - t.shape[1]) / 2), int(y + i * gap))
    return s


def music_note(kind="crotchet", w=240, seed=1):
    """A single paper-cut music note (black on a cut white margin): crotchet, quaver or beamed pair."""
    h = int(w * 1.3)
    def draw(c):
        c.set_source_rgb(0.05, 0.05, 0.06)
        def head(x, y):
            c.save(); c.translate(x, y); c.rotate(math.radians(-20)); c.scale(1.0, 0.72); c.arc(0, 0, w * 0.17, 0, 2 * math.pi); c.restore(); c.fill()
        c.set_line_width(w * 0.045)
        if kind == "pair":
            hx0, hx1, hy = w * 0.26, w * 0.74, h * 0.80
            head(hx0, hy); head(hx1, hy - h * 0.04)
            sx0, sx1 = hx0 + w * 0.15, hx1 + w * 0.15
            c.move_to(sx0, hy); c.line_to(sx0, h * 0.20); c.stroke(); c.move_to(sx1, hy - h * 0.04); c.line_to(sx1, h * 0.14); c.stroke()
            c.move_to(sx0 - 2, h * 0.20); c.line_to(sx1 + 2, h * 0.14); c.line_to(sx1 + 2, h * 0.27); c.line_to(sx0 - 2, h * 0.33); c.close_path(); c.fill()
        else:
            hx, hy = w * 0.36, h * 0.80; head(hx, hy); sx = hx + w * 0.15
            c.move_to(sx, hy); c.line_to(sx, h * 0.14); c.stroke()
            if kind == "quaver":
                c.move_to(sx, h * 0.14); c.curve_to(sx + w * 0.30, h * 0.26, sx + w * 0.34, h * 0.40, sx + w * 0.16, h * 0.52)
                c.curve_to(sx + w * 0.30, h * 0.40, sx + w * 0.20, h * 0.30, sx, h * 0.26); c.close_path(); c.fill()
    spr = ink.draw(w, h, draw, ss=2)
    return paper.cut_out(spr, edge=7, seed=seed, white=(0.86, 0.84, 0.78))


def quote_card(lines, attribution, w=900, size=58, seed=2):
    """A cream quote card, italic serif quote, a typed attribution line under it."""
    gap = int(size * 1.35); h = int(gap * len(lines) + size * 3.6)
    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source(ink.linear(0, 0, w, h, [(0, (246, 240, 222)), (1, (226, 216, 190))])); c.fill()
        c.set_source_rgba(0.4, 0.34, 0.2, 0.15); c.set_line_width(5); c.rectangle(3, 3, w - 6, h - 6); c.stroke()
        c.set_source_rgba(0.62, 0.14, 0.14, 0.85); c.rectangle(34, 34, 8, h - 68); c.fill()
    s = ink.draw(w, h, draw, ss=1)
    for i, ln in enumerate(lines):
        t = text(ln, "serif_i", size, color=(30, 26, 22), pad=0)
        ink.over(s, t, 78, int(size * 0.9 + i * gap))
    a = text(attribution, "type", int(size * 0.56), color=(86, 40, 34), pad=0, tracking=3)
    ink.over(s, a, 78, int(h - size * 1.45))
    return s


def note_card(lines, w=760, size=46, seed=3, holes=True, filler=3):
    """A typed report sheet, carbon-blue type, two punched holes at the left, `filler` lines of unreadable scribble."""
    r = np.random.default_rng(seed)
    gap = int(size * 1.5); h = int(gap * (len(lines) + filler) + size * 2.6)
    def draw(c):
        c.rectangle(0, 0, w, h); c.set_source(ink.linear(0, 0, w, h, [(0, (238, 234, 222)), (1, (218, 212, 194))])); c.fill()
        c.set_source_rgba(0.4, 0.34, 0.2, 0.14); c.set_line_width(5); c.rectangle(3, 3, w - 6, h - 6); c.stroke()
        if holes:
            for yy in (h * 0.28, h * 0.72):
                c.arc(34, yy, 13, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((34, 30, 26))); c.fill()
        c.set_source_rgba(0.16, 0.22, 0.48, 0.55); c.set_line_width(2.5)
        c.move_to(86, size * 1.9); c.line_to(w - 40, size * 1.9); c.stroke()
        for i in range(filler):
            _scribble(c, 90, int(size * 2.2 + (len(lines) + i) * gap) + 6, w - r.uniform(70, 260), r, k=size / 40, col=(0.16, 0.22, 0.48, 0.55))
    s = ink.draw(w, h, draw, ss=1)
    for i, ln in enumerate(lines):
        t = text(ln, "type", size, color=(30, 44, 112), pad=2, tracking=2)
        if t.shape[1] > w - 130: t = cv2.resize(t, (w - 130, int(t.shape[0] * (w - 130) / t.shape[1])), interpolation=cv2.INTER_AREA)
        ink.over(s, t, 90, int(size * 1.7 + i * gap - t.shape[0] + size * 0.3))
    return s
