r"""Set: investigator's desk.

Contains: a dark plank floor, a dark wall, a wooden desk (top + front panel) with a worn leather blotter, a framed cork
evidence board on the wall behind it, a paper desk lamp at the front-left corner that is the only practical light
(a warm spot over the desk and up onto the board), a faint cool window light and camera presets for 16:9 and 9:16.
No story props: the shot script adds them with the two helpers below.

    DK = R.load_set("investigator_desk")
    st = R.Stage(); DK.light(st); cards = DK.build(st)
    DK.pin_to_board(st, cards["board"], photo, u=0.3, v=0.25, width=0.22)        # top-centre pinned at board (u, v)
    DK.lay_on_desk(st, folder, x=-0.2, z=-0.1, width=0.40, yaw=8)                 # flat on the desk, centre at (x, z)
    DK.string_between(st, pin_a, pin_b)                                           # red string between two pins
    cam = DK.move("push_board", st, dur=7.0)(t);  torch = DK.lamp()               # presets: wide, push_board, top_down, rack

Preview:  python -m paperstage.sets.investigator_desk   -> investigator_desk.png next to this file
"""
import math, os
import numpy as np, cv2

from .. import ink, paper, stage as R
from ..lock import gpu_lock

NAME = "investigator_desk"
TAGS = ["interior", "desk", "evidence board", "cork", "lamp", "night", "office", "investigation", "paper props"]

# layout (metres; the camera looks toward -z)
DESK_Y = 0.75                       # mid-plane of the desk top
DESK_THICK = 0.03
DESK_TOP = DESK_Y + DESK_THICK / 2  # the surface paper props lie on
DESK_W, DESK_D, DESK_FRONT = 1.8, 0.9, 0.30          # desk spans x -0.9..0.9, z 0.30 (front) .. -0.60 (back)
BOARD_Z, BOARD_Y, BOARD_W, BOARD_H = -0.93, 0.98, 1.6, 1.0   # board front-ish plane, bottom edge, size
BOARD_CORK = (0.045, 0.07, 0.955, 0.93)              # u0, v0, u1, v1 of the cork inside the frame (pin area)
WALL_Z = -0.97
LAMP_X, LAMP_Z = -0.72, 0.10                          # foot of the lamp card on the desk (front-left corner)
# the light is cheated up and in from the shade mouth (sprite uv ~.735, .32 = (-0.43, 1.12, 0.06)): a bulb only 0.35 m
# over the desk makes a 1/d^2 hotspot right under the shade instead of a pool on the blotter
LAMP_POS = np.array([-0.34, 1.42, 0.10])
LAMP_AIM = np.array([0.0, DESK_TOP, -0.20])           # a pool on the desk centre; the cone's edge climbs onto the lower board
DESK_FREE = dict(x=(-0.55, 0.85), z=(-0.55, 0.25))   # desk area clear of the lamp, for lay_on_desk()


# ------------------------------------------------------------------ sprites
MARGIN = (0.34, 0.30, 0.25)         # paper_cut margin tone: a dim card edge, so pieces don't read as wireframe in the dark


def _wood(w, h, seed, base=(58, 38, 26), grain=0.16, plank=None):
    r = np.random.default_rng(seed)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    warp = ink.noise(w, h, max(8, h // 6), seed) * 9.0
    rings = np.sin(yy * h * 0.11 + warp + ink.noise(w, h, 40, seed + 1) * 3.0)
    tone = 1 + grain * rings * 0.5 + 0.10 * ink.noise(w, h, max(8, w // 10), seed + 2)
    col = np.array(base, np.float32)[None, None] / 255 * tone[..., None]
    if plank:                                                        # plank joints across the grain direction
        for k in range(1, int(1 / plank)):
            y = int(k * plank * h); col[max(0, y - 2):y + 2] *= 0.45
            col[:y] *= 1 + 0.04 * r.normal()
    return col


def desk_sprite(w=2000, h=1000, seed=21):
    """Desk top seen from above (sprite top = the back edge): dark walnut, a worn green leather blotter."""
    col = _wood(w, h, seed, base=(64, 42, 28))
    x0, y0, x1, y1 = int(w * 0.24), int(h * 0.20), int(w * 0.80), int(h * 0.86)
    bl = np.array((34, 48, 40), np.float32) / 255 * (1 + 0.10 * ink.noise(x1 - x0, y1 - y0, 60, seed + 4))[..., None]
    yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0].astype(np.float32)
    edge = np.minimum(np.minimum(xx, x1 - x0 - 1 - xx), np.minimum(yy, y1 - y0 - 1 - yy))
    bl *= np.clip(0.75 + edge / 60, 0.75, 1.0)[..., None]             # worn rim
    col[y0:y1, x0:x1] = bl
    col[y0 - 6:y0, x0:x1] *= 0.6; col[y1:y1 + 6, x0:x1] *= 0.6          # leather corners' shadow lines
    r = np.random.default_rng(seed + 7)
    for _ in range(40):                                              # scratches
        x, y = r.uniform(0, w), r.uniform(0, h); a = r.uniform(-0.4, 0.4); L_ = r.uniform(20, 120)
        cv2.line(col, (int(x), int(y)), (int(x + L_ * math.cos(a)), int(y + L_ * math.sin(a))),
                 tuple(float(v) for v in col[int(y) % h, int(x) % w] * 1.35), 1, cv2.LINE_AA)
    cv2.circle(col, (int(w * 0.88), int(h * 0.30)), 52, (0.16, 0.10, 0.07), 3, cv2.LINE_AA)   # an old cup ring
    return paper.cut_out(ink.opaque(col), edge=6, seed=seed, white=MARGIN)


def apron_sprite(w=1800, h=740, seed=22):
    """Front panel of the desk with one drawer outline."""
    col = np.ascontiguousarray(np.swapaxes(_wood(h, w, seed, base=(44, 29, 20), grain=0.10), 0, 1)) * 0.9  # vertical grain
    cv2.rectangle(col, (int(w * 0.36), int(h * 0.08)), (int(w * 0.64), int(h * 0.26)), (0.09, 0.06, 0.04), 4, cv2.LINE_AA)
    cv2.rectangle(col, (int(w * 0.48), int(h * 0.155)), (int(w * 0.52), int(h * 0.175)), (0.45, 0.36, 0.20), -1, cv2.LINE_AA)
    col[:int(h * 0.04)] *= 1.25                                       # lip under the top
    return paper.cut_out(ink.opaque(col), edge=6, seed=seed, white=MARGIN)


def board_sprite(w=1600, h=1000, seed=11):
    """Cork board in a wooden frame, with old pin holes."""
    r = np.random.default_rng(seed)
    n = ink.noise(w, h, 24, seed, octaves=4)
    speck = (r.random((h, w)) < 0.06).astype(np.float32) * r.uniform(-1, 1, (h, w)).astype(np.float32)
    speck = cv2.GaussianBlur(speck, (0, 0), 1.0) * 2.5
    col = np.array((150, 108, 66), np.float32)[None, None] / 255 * (1 + 0.10 * n + 0.22 * speck)[..., None]
    for _ in range(140):                                             # holes left by earlier pins
        cv2.circle(col, (int(r.uniform(60, w - 60)), int(r.uniform(60, h - 60))), int(r.choice([2, 2, 3])), (0.18, 0.12, 0.07), -1, cv2.LINE_AA)
    fw = int(min(w, h) * 0.05)
    wood = _wood(w, h, seed + 3, base=(70, 46, 28), grain=0.14)
    m = np.zeros((h, w), np.float32); m[:fw] = m[-fw:] = 1; m[:, :fw] = m[:, -fw:] = 1
    col = col * (1 - m[..., None]) + wood * m[..., None]
    for i in range(6):                                               # bevel: light top/left, dark bottom/right, cork shadow
        col[fw + i, fw:w - fw] *= 0.55 + 0.07 * i; col[fw:h - fw, fw + i] *= 0.55 + 0.07 * i
    col[:3] *= 1.3; col[:, :3] *= 1.2; col[-4:] *= 0.6; col[:, -4:] *= 0.7
    return paper.cut_out(ink.opaque(col), edge=7, seed=seed, white=MARGIN)


def wall_sprite(w=2800, h=1280, seed=31):
    """Dark wall: faded striped wallpaper over a wooden wainscot (bottom 28 %)."""
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    stripes = 1 + 0.06 * (np.sin(xx * w / 46 * 2 * np.pi) > 0.6)
    col = np.array((52, 56, 54), np.float32)[None, None] / 255 * (stripes * (1 + 0.08 * ink.noise(w, h, 80, seed)))[..., None]
    yw = int(h * 0.72)
    col[yw:] = _wood(w, h - yw, seed + 1, base=(40, 27, 19), grain=0.08)
    col[yw - 8:yw] *= 0.5; col[yw:yw + 5] *= 1.25                     # rail
    return ink.opaque(col)


def floor_sprite(w=1600, h=1600, seed=41):
    """Dark floor boards (seen from above)."""
    col = np.ascontiguousarray(np.swapaxes(_wood(h, w, seed, base=(36, 26, 20), grain=0.12, plank=1 / 14), 0, 1))
    return ink.opaque(col)


def lamp_sprite(w=900, h=1000):
    """Paper desk lamp seen from the side: round foot at the left, a jointed arm, a cone shade at the upper right
    whose mouth points right-down (toward the board behind, in the set). Returns (sprite, glow mask of the mouth)."""
    def draw(c):
        c.set_source(ink.linear(0, 0, w, h, [(0, (58, 66, 60)), (1, (26, 30, 28))]))
        c.save(); c.translate(250, h - 45); c.scale(1.0, 0.28); c.arc(0, 0, 170, math.pi, 2 * math.pi); c.restore()
        c.line_to(420, h - 10); c.line_to(80, h - 10); c.close_path(); c.fill()                       # foot
        c.set_line_width(26); c.set_line_cap(1)
        c.move_to(250, h - 80); c.line_to(330, 430); c.line_to(560, 250); c.stroke()                  # arm
        c.arc(330, 430, 26, 0, 2 * math.pi); c.fill()                                                # joint
        c.save(); c.translate(600, 230); c.rotate(math.radians(-38))                                 # shade, mouth right-down
        c.move_to(-60, -70); c.line_to(60, -70); c.line_to(200, 110); c.line_to(-200, 110); c.close_path()
        c.set_source(ink.linear(0, -70, 0, 110, [(0, (70, 84, 72)), (1, (34, 44, 38))])); c.fill()
        c.save(); c.scale(1.0, 0.16); c.arc(0, 110 / 0.16, 200, 0, 2 * math.pi); c.restore()
        c.set_source_rgb(*ink.colour((255, 228, 170))); c.fill()                                              # lit rim of the mouth
        c.restore()
    spr = ink.draw(w, h, draw, ss=2)
    rim = (spr[..., 0] > 0.8 * spr[..., 3]) & (spr[..., 3] > 0.5)
    out = paper.cut_out(spr, edge=8, seed=5, white=MARGIN)
    pad = (out.shape[0] - h) // 2
    glow = cv2.GaussianBlur(np.pad(rim.astype(np.float32), pad), (0, 0), 3)
    return out, glow


def sprites():
    lamp, lamp_glow = lamp_sprite()
    return dict(desk=desk_sprite(), apron=apron_sprite(), board=board_sprite(), wall=wall_sprite(), floor=floor_sprite(),
                lamp=lamp, lamp_glow=lamp_glow)


# ------------------------------------------------------------------ build + light
def build(st, S=None):
    """Floor, wall, desk (top + front panel), cork board, lamp. Returns the set's cards; pin into cards['board']."""
    S = S or sprites()
    interior = dict(bend=0.0, sink=0.0, foot=False, foot_ao=0.0, edge=MARGIN, back=MARGIN)   # dim cut edges: no wireframe glint
    floor = st.card(S["floor"], 0.0, 2.6, 7.0, y=0.0, tilt=90, thick=0.01, layers=2, shadow=False, **interior)
    wall = st.card(S["wall"], 0.0, WALL_Z, 7.0, y=0.0, thick=0.01, layers=2, shadow=False, trans=0.0, **interior)
    apron = st.card(S["apron"], 0.0, DESK_FRONT - 0.01, DESK_W * 0.985, y=0.0, thick=0.02, trans=0.0, **interior)
    dw = S["desk"].shape[1]; dw = DESK_W * dw / (dw - 24)            # paper_cut pads 12 px a side: the drawn top spans DESK_W
    desk = st.card(S["desk"], 0.0, DESK_FRONT, dw, y=DESK_Y, tilt=90, thick=DESK_THICK, layers=8, trans=0.0, **interior)
    board = st.card(S["board"], 0.0, BOARD_Z, BOARD_W, y=BOARD_Y, thick=0.025, layers=6, trans=0.0, **interior)
    lamp = st.card(S["lamp"], LAMP_X + 0.20, LAMP_Z, 0.46, y=DESK_TOP, thick=0.006, glow=S["lamp_glow"],
                   glow_col=(1.5, 1.05, 0.58), fill=0.6, **interior)
    return dict(floor=floor, wall=wall, apron=apron, desk=desk, board=board, lamp=lamp)


def lamp(k=1.0, t=None):
    """The desk lamp as the shot's torch (the set's one practical light). k = brightness; t = optional time for a
    barely-there mains flicker (keep None for stills)."""
    f = 1.0 if t is None else 1.0 + 0.012 * math.sin(t * 2 * math.pi * 3.1) + 0.008 * math.sin(t * 2 * math.pi * 7.7)
    return R.Torch(LAMP_POS, LAMP_AIM, cone=36.0, color=(1.0, 0.78, 0.52), intensity=1.30 * k * f, size=0.05, rng=6.0)


def light(st):
    """Dark room rig: everything but the lamp (passed per frame as the torch, see lamp()) stays low. A faint cool
    window light from the upper right (the moon slot) keeps the board's top and the wall from going black, a
    very low warm ambient fills the shadows. No mist, no beam, no snow."""
    st.moon_dir = st_normalize((0.55, 0.60, 0.58)); st.moon_col = np.array((0.30, 0.38, 0.55)) * 0.26
    st.moon_box = (-2.0, 2.0, -0.05, 2.8, -1.2, 1.4); st.moon_soft = 0.03
    st.fill_dir = st_normalize((0.10, 0.35, 0.93)); st.fill_col = np.array((0.030, 0.030, 0.036))
    st.fill_ground = 0.0; st.fill_mesh = 0.6
    st.amb_sky = np.array((0.016, 0.014, 0.013)); st.amb_ground = np.array((0.012, 0.010, 0.008))
    st.haze_col = np.array((0.010, 0.009, 0.008)); st.haze_k = 0.01
    st.mist_k = 0.0; st.beam = 0.0; st.exposure = 1.45


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# ------------------------------------------------------------------ helpers for the story's props
def board_point(board, u, v, lift=0.0):
    """World point on the board's cork face at sprite (u, v), lifted `lift` toward the room."""
    return board.point(u, v, 1.0) + np.array([0.0, 0.0, lift])


def pin_to_board(st, board, sprite, u, v, width, roll=0.0, pin=True, pin_col=(0.74, 0.07, 0.07), lift=0.004, anchor=(0.5, 0.06), **kw):
    """Pin a paper item (photo, typed report, map) to the board: its anchor point (default top-centre, just below the
    edge) sits on board point (u, v). roll tips it (deg). Returns the card; card.pin = the pin head (for strings)."""
    kw = {"bend": 0.0, "sink": 0.0, "foot": False, "foot_ao": 0.0, "thick": 0.004, "layers": 4, **kw}
    c = st.card(sprite, 0.0, 0.0, width, y=0.0, roll=roll, **kw)
    p = board_point(board, u, v, lift + c.thick * 0.5)
    c.move_to(anchor[0], anchor[1], p)
    c.pin = p + np.array([0.0, 0.0, c.thick * 0.5 + 0.006])
    if pin: st.sphere(c.pin, 0.008, pin_col, gloss=0.8)
    return c


def pin(st, board, u, v, color=(0.74, 0.07, 0.07)):
    """A bare pin in the cork (a string anchor). Returns the head position."""
    p = board_point(board, u, v, 0.008); st.sphere(p, 0.008, color, gloss=0.8); return p


def string_between(st, a, b, sag=0.006, color=(0.62, 0.05, 0.06), radius=0.0018):
    """Red string between two pin heads, nearly taut."""
    return st.tube(R.catenary(a, b, sag, n=24), radius=radius, color=color, sides=6)


def lay_on_desk(st, sprite, x, z, width, yaw=0.0, lift=0.0, **kw):
    """Lay a paper item flat on the desk, centre at (x, z), turned yaw (deg). lift stacks it (m above the top)."""
    kw = {"bend": 0.0, "sink": 0.0, "foot": False, "foot_ao": 0.0, "thick": 0.004, "layers": 4, **kw}
    c = st.card(sprite, 0.0, 0.0, width, y=0.0, yaw=yaw, tilt=90, **kw)
    return c.move_to(0.5, 0.5, (x, DESK_TOP + 0.0015 + lift + c.thick * 0.5, z))


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Evidence board": f"x {-BOARD_W / 2:g} to {BOARD_W / 2:g}, y {BOARD_Y:g} to {BOARD_Y + BOARD_H:.2f}, z {BOARD_Z:g}",
    "Cork inside the frame, for papers": f"u {BOARD_CORK[0]:g} to {BOARD_CORK[2]:g}, v {BOARD_CORK[1]:g} to {BOARD_CORK[3]:g}; {(BOARD_CORK[2] - BOARD_CORK[0]) * BOARD_W:.2f} x {(BOARD_CORK[3] - BOARD_CORK[1]) * BOARD_H:.2f} m",
    "A paper 0.50 m wide on the board": f"covers {0.5 / BOARD_W:.2f} of u; 0.50 m of height are {0.5 / BOARD_H:.2f} of v",
    "Desk top": f"y {DESK_TOP:g}, x {-DESK_W / 2:g} to {DESK_W / 2:g}, z {DESK_FRONT - DESK_D:.2f} to {DESK_FRONT:.2f} (front edge)",
    "Free desk beside the lamp, for lay_on_desk": f"x {DESK_FREE['x'][0]:g} to {DESK_FREE['x'][1]:g}, z {DESK_FREE['z'][0]:g} to {DESK_FREE['z'][1]:g}",
    "Floor and wall": f"y 0; wall at z {WALL_Z:g}",
}


# ------------------------------------------------------------------ camera presets
# Static presets: eye, target, fov (+ focus, aperture, max_coc). Moves: "a" = start, "b" = end (see move()).
CAMERAS = {
    "169": {
        "wide": dict(eye=(0.25, 1.45, 2.6), target=(0.0, 1.12, -0.6), fov=38.0),
        "push_board": dict(a=dict(eye=(0.05, 1.32, 1.75), target=(0.0, 1.30, BOARD_Z), fov=38.0),
                           b=dict(eye=(0.0, 1.46, 0.35), target=(0.0, 1.46, BOARD_Z), fov=38.0)),
        "top_down": dict(a=dict(eye=(0.0, 2.10, 0.12), target=(0.0, DESK_TOP, -0.12), fov=38.0),
                         b=dict(eye=(0.05, 1.85, 0.06), target=(0.05, DESK_TOP, -0.13), fov=38.0)),
        "rack": dict(a=dict(eye=(0.40, 1.20, 0.95), target=(-0.05, 1.12, BOARD_Z), fov=44.0, focus=1.25, aperture=22.0, max_coc=26.0),
                     b=dict(eye=(0.34, 1.21, 0.86), target=(-0.05, 1.14, BOARD_Z), fov=44.0, focus=1.95)),
    },
    "916": {
        "wide": dict(eye=(0.15, 1.60, 3.3), target=(0.0, 1.20, -0.6), fov=60.0),
        "push_board": dict(a=dict(eye=(0.0, 1.40, 2.30), target=(0.0, 1.32, BOARD_Z), fov=62.0),
                           b=dict(eye=(0.0, 1.48, 0.75), target=(0.0, 1.48, BOARD_Z), fov=62.0)),
        "top_down": dict(a=dict(eye=(0.0, 2.05, 0.05), target=(0.0, DESK_TOP, -0.14), fov=50.0),
                         b=dict(eye=(0.04, 1.85, 0.00), target=(0.04, DESK_TOP, -0.15), fov=50.0)),
        "rack": dict(a=dict(eye=(0.30, 1.30, 1.25), target=(-0.02, 1.15, BOARD_Z), fov=62.0, focus=1.60, aperture=22.0, max_coc=26.0),
                     b=dict(eye=(0.26, 1.31, 1.15), target=(-0.02, 1.17, BOARD_Z), fov=62.0, focus=2.15)),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    """A preset as one Camera; for a move, u = 0..1 along it. kw overrides (eye, target, fov, focus, ...)."""
    a, b = R.preset(CAMERAS, st, name)
    return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    """A move preset as t -> Camera over dur seconds (ease 0 = constant speed, e.g. into a transition)."""
    a, b = R.preset(CAMERAS, st, name)
    return R.Move(a, b, dur, ease=ease, clamp=clamp)


# ------------------------------------------------------------------ preview
def preview(path=os.path.splitext(os.path.abspath(__file__))[0] + ".png"):
    """16:9 'wide', 16:9 'top_down', 9:16 'push_board' (start) stills of the bare set, side by side."""
    S = sprites()
    shots = []
    with gpu_lock("set-preview"):
        for size, names in (((1920, 1080), ("wide", "top_down")), ((1080, 1920), ("push_board",))):
            st = R.Stage(size=size, scale=1.0); light(st); build(st, S)
            for n in names:
                shots.append((f"{aspect_key(st)} {n}", st.render(0, 0.0, camera(n, st), lamp())))
            st.ctx.release()
    H = 1080
    cells = []
    for label, fr in shots:
        w = int(round(fr.shape[1] * H / fr.shape[0]))
        c = cv2.resize(fr, (w, H), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
        cv2.putText(c, label, (16, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (255, 255, 255), 2, cv2.LINE_AA)
        cells.append(c)
    img = np.hstack(cells)
    img = cv2.resize(img, (img.shape[1] // 2, H // 2), interpolation=cv2.INTER_AREA)
    cv2.imwrite(path, img); print("wrote", path)


if __name__ == "__main__":
    preview()
