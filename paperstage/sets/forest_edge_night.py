r"""Set: the edge of a snowy forest at night, with a campfire.

Contains: nearly flat snow (footprints optional), a dark cloudy paper sky, three paper tree lines that
fade into mist, one big paper cedar in front, two smaller spruces, a small campfire at the cedar's foot (a flame
shader on two cards, a paper log-and-stone base, a flickering point light), the cold night rig and camera presets for 16:9 and 9:16. No story props: the film script adds them.

    FE = R.load_set("forest_edge_night")
    FE.light(st); cards = FE.build(st)                            # burning=False: no flames, a cold fire ring
    cam = FE.move("approach", st, dur=7.0)(t);  torch = FE.fire(t)
    opening=FE.cedar_gap                                          # a cover for passage.transition in the cedar's boughs

Preview:  python -m paperstage.sets.forest_edge_night   -> forest_edge_night.png next to this file
"""
import math
import sys

import cv2
import numpy as np

from . import picture
from .. import ink, paper, passage, stage as R

NAME = "forest_edge_night"
TAGS = ["snow", "night", "forest", "tree line", "cedar", "campfire", "fire", "mist", "outdoor", "cold"]

EXTENT = (-13, 11, -12, 4.5)         # snow floor x0, x1, z0, z1 (camera looks toward -z)
SLOPE = 0.03                        # nearly flat: the edge of a clearing
CEDAR = (0.55, -2.4)                # the big cedar's trunk (x, z)
CEDAR_W = 2.7                       # card width (m); height follows the sprite (~4.6 m)
FIRE = (-0.15, -1.55)               # campfire centre (x, z), in front-left of the cedar
STAGE_CENTRE = (0.0, -1.2)          # free snow between the fire and the camera for story props


# ------------------------------------------------------------------ sprites
def sky_sprite(w=4800, h=1300, seed=8):
    """Overcast night: dark blue-grey cloud bands, a few stars in the gaps, a faint glow low on the horizon."""
    r = np.random.default_rng(seed)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    top, low = np.array([6, 8, 14], np.float32) / 255, np.array([30, 36, 50], np.float32) / 255
    col = np.broadcast_to(top + (low - top) * y ** 1.4, (h, w, 3)).copy()
    cl = ink.noise(w, h, 220, seed, octaves=4)
    cl = cv2.resize(cv2.resize(cl, (w, h // 3)), (w, h))                   # stretched: cloud bands
    col *= (1 + 0.35 * np.clip(cl, -1, 1))[..., None]
    stars = np.zeros((h, w), np.float32)
    for _ in range(390):
        x, yy = int(r.integers(0, w)), int(r.integers(0, int(h * 0.5)))
        if cl[yy, x] < -0.2: cv2.circle(stars, (x, yy), int(r.choice([1, 1, 2])), float(r.uniform(0.3, 0.9)), -1, cv2.LINE_AA)
    col += cv2.GaussianBlur(stars, (0, 0), 0.8)[..., None] * 1.3
    return ink.opaque(col)


def _conifer(c, cx, by, h, w, r, tiers=9, trunk=0.05):
    """Path of a jagged cut-paper conifer: apex at (cx, by - h), tiers of drooping branch tips, a short trunk."""
    pl, pr = [], []
    for k in range(1, tiers + 1):
        f = k / tiers; y = by - h + h * 0.88 * f; dy = h * 0.88 / tiers
        half = w / 2 * f ** 0.85
        pl += [(cx - half * 0.5, y - dy * 0.55), (cx - half * r.uniform(0.85, 1.1), y + dy * r.uniform(0.0, 0.25))]
        pr += [(cx + half * 0.5, y - dy * 0.55), (cx + half * r.uniform(0.85, 1.1), y + dy * r.uniform(0.0, 0.25))]
    c.move_to(cx, by - h)
    for p in pr: c.line_to(*p)
    c.line_to(cx + w * trunk, by - h * 0.10); c.line_to(cx + w * trunk, by); c.line_to(cx - w * trunk, by)
    c.line_to(cx - w * trunk, by - h * 0.10)
    for p in pl[::-1]: c.line_to(*p)
    c.close_path()


def treeline_sprite(w=3600, h=900, seed=3, tone=(40, 48, 62), snow=0.35, dense=1.0):
    """A strip of conifers on a ground band, cut from one sheet. tone = the paper colour; snow = streaks on tiers."""
    r = np.random.default_rng(seed)
    def draw(c):
        c.rectangle(0, h * 0.86, w, h * 0.14); c.set_source_rgb(*ink.colour(tone)); c.fill()
        x = r.uniform(0, 40)
        while x < w:
            th = h * r.uniform(0.45, 0.95); tw = th * r.uniform(0.28, 0.42)
            _conifer(c, x, h * 0.90, th, tw, r, tiers=int(r.integers(7, 11)))
            c.set_source_rgb(*ink.colour(tuple(int(v * r.uniform(0.85, 1.1)) for v in tone))); c.fill()
            if snow > 0:
                c.set_line_width(max(2, h * 0.004))
                for k in range(int(r.integers(3, 7))):
                    yy = h * 0.90 - th * r.uniform(0.15, 0.8); half = tw * 0.5 * (1 - (h * 0.90 - yy) / th) * 0.8
                    c.move_to(x - half * r.uniform(0.3, 0.9), yy); c.line_to(x + half * r.uniform(0.3, 0.9), yy + r.uniform(-4, 6))
                    c.set_source_rgba(0.80, 0.84, 0.92, snow * r.uniform(0.5, 1.0)); c.stroke()
            x += tw * r.uniform(0.35, 0.8) / dense
    margin = tuple(min(1.0, v / 255 * 1.45) for v in tone)                  # dim card edge: no white wireframe at night
    return paper.cut_out(ink.draw(w, h, draw, ss=2), edge=12, seed=seed, white=margin)


def cedar_sprite(w=1100, h=1900, seed=5):
    """The big Siberian cedar: a thick grey-brown trunk bare up to ~30 %, then a broad, uneven crown of drooping
    bough clusters with snow on their tops. In colour (cut_out), so the fire's orange reads on the bark."""
    r = np.random.default_rng(seed)
    cx = w * 0.5
    # the trunk: dark_trunk_sprite's furrowed bark wrapped round a cylinder (furrows crowd to the edges, core
    # shadow on the right, rim on the left), then each row squeezed to the trunk's taper, with a flare at the root
    vv = (np.arange(h, dtype=np.float32) + 0.5) / h
    hw = np.interp(vv, [0.0, 0.04, 0.30, 0.60, 1.0], [0.0, 0.020, 0.040, 0.060, 0.0775]) * w
    hw *= 1 + 0.30 * np.clip((vv - 0.88) / 0.12, 0, 1) ** 2
    tw = int(2 * hw.max()) + 2
    bark = passage.dark_trunk_sprite(tw, h, px_per_m=1, seed=seed + 11, col=(70, 58, 49))
    xs = np.arange(w, dtype=np.float32)[None, :]
    mx = (xs - (cx - hw[:, None])) / np.maximum(2 * hw[:, None], 1) * (tw - 1)
    mx = np.where((vv[:, None] >= 0.04) & (np.abs(xs - cx) <= hw[:, None]), mx, -10).astype(np.float32)
    my = np.repeat(np.arange(h, dtype=np.float32)[:, None], w, 1)
    trunk = cv2.remap(bark, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    def draw(c):
        for i in range(85):                                                   # bough clusters, top to bottom
            f = i / 84; y = h * (0.03 + 0.66 * f ** 0.9)
            prof = math.sin(math.pi * min(0.86, 0.18 + f * 0.95)) ** 0.7
            side = -1 if i % 2 else 1
            bx = cx + side * w * 0.42 * prof * r.uniform(0.15, 1.0)
            L_ = w * r.uniform(0.10, 0.22) * (0.6 + prof); dro = L_ * r.uniform(0.15, 0.4)
            c.move_to(bx - L_ / 2, y + dro * 0.6)
            n = 14
            for k in range(n + 1):                                             # needle-spiky top edge
                t = k / n; xx = bx - L_ / 2 + L_ * t; yy = y - math.sin(math.pi * t) * L_ * 0.16 + dro * (t - 0.5) ** 2 * 2
                c.line_to(xx, yy - (6 if k % 2 else 0) * r.uniform(0.5, 1.5))
            for k in range(n, -1, -1):                                         # ragged hanging underside
                t = k / n; xx = bx - L_ / 2 + L_ * t; yy = y + L_ * 0.10 + dro * (t - 0.5) ** 2 * 2 + (14 if k % 2 else 0) * r.uniform(0.5, 1.5)
                c.line_to(xx, yy)
            c.close_path()
            g = r.uniform(0.85, 1.15)
            c.set_source_rgb(*ink.colour((int(30 * g), int(44 * g), int(36 * g)))); c.fill()
            c.set_line_width(5)                                                # snow on the bough
            c.move_to(bx - L_ * 0.35, y - L_ * 0.10); c.curve_to(bx - L_ * 0.1, y - L_ * 0.17, bx + L_ * 0.1, y - L_ * 0.17, bx + L_ * 0.35, y - L_ * 0.08)
            c.set_source_rgba(0.82, 0.86, 0.93, r.uniform(0.35, 0.8)); c.stroke()
    crown = ink.draw(w, h, draw, ss=1)
    spr = trunk * (1 - crown[..., 3:4]) + crown                               # boughs over the trunk (premultiplied)
    return paper.cut_out(spr, edge=10, seed=seed, white=(0.50, 0.47, 0.43))


def spruce_sprite(w=520, h=1100, seed=6):
    r = np.random.default_rng(seed)
    def draw(c):
        _conifer(c, w / 2, h - 4, h * 0.97, w * 0.92, r, tiers=12, trunk=0.04)
        c.set_source(ink.linear(0, 0, w, 0, [(0, (34, 44, 46)), (1, (22, 30, 32))])); c.fill()
    return paper.cut_out(ink.draw(w, h, draw, ss=2), edge=9, seed=seed, white=(0.30, 0.36, 0.38))


FIRE_LOGS = [  # (x0, y0, x1, y1, radius) in sprite fractions: a low star pile of logs whose inner ends meet at the
    # centre; listed back to front. The inner (x1, y1) end is charred and glows.
    (0.92, 0.50, 0.56, 0.60, 0.050),   # back right, long, nearly level
    (0.06, 0.52, 0.45, 0.62, 0.048),   # back left
    (0.16, 0.84, 0.46, 0.66, 0.056),   # front left, coming toward the camera
    (0.86, 0.86, 0.55, 0.67, 0.054),   # front right
    (0.50, 0.94, 0.51, 0.70, 0.050),   # front centre, pointing straight at the camera (mostly its cut end)
]


def firebase_sprite(w=1000, h=300, seed=9):
    """Paper campfire base seen from the front, low and wide: a dark melt patch, a bed of glowing embers, five logs
    laid in a star whose charred inner ends meet under the flames (cut ends with rings toward the camera), and a
    ring of flat stones. Returns (sprite, glow mask of the embers and the charred ends)."""
    r = np.random.default_rng(seed)
    def logs(c, glow_only=False):
        for x0, y0, x1, y1, rad in FIRE_LOGS:
            x0, y0, x1, y1, rr = x0 * w, y0 * h, x1 * w, y1 * h, rad * w
            a = math.atan2(y1 - y0, x1 - x0); ln = math.hypot(x1 - x0, y1 - y0)
            fore = max(0.0, (y0 - y1) / h * 2.2)                               # 0 = sideways log, ~1 = toward camera
            c.save(); c.translate(x0, y0); c.rotate(a)
            if glow_only:                                                      # log body hides embers; the charred end glows
                ink.round_rect(c, 0, -rr, ln, 2 * rr, rr * 0.5); c.set_source_rgb(0, 0, 0); c.fill()
                c.rectangle(ln * 0.70, -rr * 0.8, ln * 0.32, rr * 1.6)
                c.set_source(ink.linear(ln * 0.70, 0, ln, 0, [(0, (0, 0, 0)), (1, (80, 80, 80))])); c.fill()
                c.rectangle(ln * 0.08, -rr, ln * 0.62, rr * 0.38)                # firelight catching the bark's top edge
                c.set_source(ink.linear(ln * 0.08, 0, ln * 0.70, 0, [(0, (10, 10, 10)), (1, (62, 62, 62))])); c.fill()
                c.restore(); continue
            ink.round_rect(c, 0, -rr, ln, 2 * rr, rr * 0.5)
            c.set_source(ink.linear(0, -rr, 0, rr, [(0, (104, 78, 54)), (0.45, (70, 50, 34)), (1, (30, 22, 16))])); c.fill()
            c.set_line_width(2.5)
            for k in range(5):                                                 # bark lines along the log
                yy = -rr * 0.7 + rr * 1.4 * (k + r.uniform(0.2, 0.8)) / 5
                c.move_to(ln * r.uniform(0.02, 0.15), yy); c.line_to(ln * r.uniform(0.55, 0.7), yy + r.uniform(-3, 3))
                c.set_source_rgba(0.10, 0.07, 0.05, 0.6); c.stroke()
            c.rectangle(ln * 0.66, -rr, ln * 0.36, 2 * rr)                     # charred inner end
            c.set_source(ink.linear(ln * 0.66, 0, ln, 0, [(0, (40, 28, 20), 0.0), (0.4, (24, 16, 12)), (1, (16, 10, 8))])); c.fill()
            for k in range(6):                                                 # ember cracks on the char
                xx = ln * r.uniform(0.74, 0.97); c.move_to(xx, -rr * r.uniform(0.2, 0.8)); c.line_to(xx + r.uniform(-8, 8), rr * r.uniform(0.0, 0.7))
                c.set_line_width(r.uniform(2, 4)); c.set_source_rgb(*ink.colour((230, 104, 36))); c.stroke()
            if fore < 0.35:
                c.restore(); continue
            c.save(); c.scale(0.55 + 0.25 * (1 - fore), 1.0)                   # the cut end toward the camera
            c.arc(0, 0, rr * 1.02, 0, 2 * math.pi); c.set_source_rgb(*ink.colour((160, 126, 88))); c.fill()
            c.set_line_width(2)
            for q in (0.75, 0.5, 0.25):
                c.arc(0, 0, rr * q, 0, 2 * math.pi); c.set_source_rgba(0.42, 0.30, 0.20, 0.7); c.stroke()
            c.restore(); c.restore()
    def embers(c):
        c.save(); c.translate(w * 0.505, h * 0.66); c.scale(1.0, 0.30); c.arc(0, 0, w * 0.13, 0, 2 * math.pi); c.restore()
    def draw(c):
        c.save(); c.translate(w / 2, h * 0.80); c.scale(1.0, 0.20); c.arc(0, 0, w * 0.49, 0, 2 * math.pi); c.restore()
        c.set_source_rgba(0.09, 0.08, 0.08, 0.9); c.fill()                     # melt patch, wet dark ground
        embers(c); c.set_source(ink.linear(0, h * 0.58, 0, h * 0.74, [(0, (250, 150, 60)), (1, (150, 40, 12))])); c.fill()
        for _ in range(40):                                                    # ash flecks on the ember bed
            c.arc(w * (0.505 + r.uniform(-0.11, 0.11)), h * (0.66 + r.uniform(-0.03, 0.03)), r.uniform(2, 5), 0, 2 * math.pi)
            c.set_source_rgba(0.25, 0.20, 0.18, 0.8); c.fill()
        logs(c)
        for k in range(13):                                                    # flat stones in front
            a = math.pi * (0.04 + 0.92 * k / 12); x = w / 2 - math.cos(a) * w * 0.46; y = h * 0.84 + math.sin(a) * h * 0.07
            c.save(); c.translate(x, y); c.scale(1.0, 0.55); c.arc(0, 0, r.uniform(20, 32), 0, 2 * math.pi); c.restore()
            g = int(r.uniform(62, 100)); c.set_source_rgb(*ink.colour((g, g, g + 6))); c.fill()
    def draw_glow(c):
        embers(c); c.set_source_rgb(1, 1, 1); c.fill(); logs(c, glow_only=True)
    spr = ink.draw(w, h, draw, ss=2)
    out = paper.cut_out(spr, edge=7, seed=seed)
    g = ink.draw(w, h, draw_glow, ss=2)[..., 0]                                # white = glows, black logs mask it
    pad = (out.shape[0] - h) // 2
    glow = cv2.GaussianBlur(np.pad(g, pad), (0, 0), 4) * 0.9
    return out, glow


def cedar_gap(w_m, h_m, hole_w, hole_h, px_per_m=420, seed=7):
    """through_opening cover for this set (pass as opening=FE.cedar_gap): the dark slit sheet of
    passage.dark_gap_sprite dressed as the cedar's shadowed boughs (dark green-black, bough strokes, a few snow
    flecks), so shot B seems to fly out from between the cedar's branches. Same return as dark_gap_sprite."""
    spr, uv, area = passage.dark_gap_sprite(w_m, h_m, hole_w, hole_h, px_per_m=px_per_m, seed=seed, col=(12, 17, 14))
    H, W = spr.shape[:2]; r = np.random.default_rng(seed)
    tint = np.zeros((H, W, 3), np.float32)
    for _ in range(int(W * H / 9000) + 20):                                   # drooping bough strokes
        x, y = r.uniform(0, W), r.uniform(0, H); L_ = r.uniform(0.15, 0.45) * px_per_m
        pts = np.array([[x + L_ * t, y + L_ * 0.25 * t * t] for t in np.linspace(-0.5, 0.5, 8)], np.int32)
        cv2.polylines(tint, [pts], False, tuple(float(v) for v in np.array((22, 32, 25)) / 255 * r.uniform(0.8, 1.3)), int(r.integers(3, 9)), cv2.LINE_AA)
    for _ in range(int(W * H / 40000) + 5):                                   # snow flecks catching a little light
        cv2.circle(tint, (int(r.uniform(0, W)), int(r.uniform(0, H))), int(r.integers(1, 3)), (0.20, 0.22, 0.26), -1, cv2.LINE_AA)
    a = spr[..., 3:4]
    spr[..., :3] = np.maximum(spr[..., :3], tint * a)
    return spr, uv, area


def sprites():
    return dict(sky=sky_sprite(),
                line_far=treeline_sprite(w=5400, seed=3, tone=(70, 80, 98), snow=0.25, dense=1.3),
                line_mid=treeline_sprite(w=5400, seed=4, tone=(48, 56, 70), snow=0.35),
                line_near=treeline_sprite(w=5000, h=1000, seed=5, tone=(30, 36, 44), snow=0.45, dense=0.8),
                cedar=cedar_sprite(), spruce_a=spruce_sprite(seed=6), spruce_b=spruce_sprite(w=600, h=1300, seed=12),
                firebase=firebase_sprite())                                   # (sprite, ember glow mask)


# ------------------------------------------------------------------ build + light
FLAME_GLSL = r"""#version 330
// Paper flames: seven leaf-shaped tongues that sway, each cut three times (red, orange, yellow), and a few sparks.
uniform float uTime; uniform vec2 uResolution; uniform float uSeed;
out vec4 fragColor;
const int N = 7;
float leaf(vec2 p, float k){                       // how far inside the nearest tongue p is (px-like units); k = size of the layer
    float best = -1.;
    for (int i = 0; i < N; i++){
        float n = float(i), ph = n * 2.4 + uSeed, mid = 1. - abs(n - 3.) / 3.;
        float tall = k * (.34 + .40 * mid) * (1. + .20 * sin(uTime * (6.1 + n * .7) + ph) + .10 * sin(uTime * (11.3 - n * .5) + ph * 2.));
        float wide = k * (.15 + .07 * mid);
        float s = p.y / tall; if (s > 1.) continue;
        float cx = (n - 3.) * .27 + .035 * sin(uTime * 2.1 + ph) + .10 * s * s * sin(uTime * 4.3 - s * 3.2 + ph) - (n - 3.) * .05 * s;
        float half_ = wide * (1. + .9 * s) * sqrt(max(1. - s, 0.)) * (1. - .45 * s);
        best = max(best, half_ - abs(p.x - cx));
    }
    return best;
}
void main(){
    vec2 uv = gl_FragCoord.xy / uResolution;
    vec2 p = vec2((uv.x - .5) * 2.3, 1. - uv.y);    // the card is 2.3 times as wide as high; row 0 of the texture is its top
    p.x += .012 * sin(p.y * 24. - uTime * 9. + uSeed);
    float e = .012, red = smoothstep(-e, e, leaf(p, 1.)), orange = smoothstep(-e, e, leaf(p, .74)), yellow = smoothstep(-e, e, leaf(p, .46));
    vec3 col = mix(mix(vec3(.74, .13, .02), vec3(1., .40, .06), orange), vec3(1., .74, .28), yellow);
    float a = red * smoothstep(0., .05, p.y);
    for (int i = 0; i < 4; i++){                   // sparks rise, sway and go out
        float n = float(i), life = fract(uTime * (.45 + .09 * n) + n * .37 + uSeed * .13);
        vec2 at = vec2((n - 1.5) * .22 + .07 * sin(life * 7. + n * 3. + uSeed), .45 + .52 * life);
        float s = smoothstep(.013, .006, length(p - at)) * (1. - life);
        col = mix(col, vec3(1., .55, .16), s * (1. - a)); a = max(a, s);
    }
    fragColor = vec4(col * a, a);
}"""
FLAMES = [  # (dx, dz, width, y, t0, seed): a wide back fire and a narrower front one, clocks apart (parallax + depth)
    (0.00, -0.03, 0.74, 0.035, 0.0, 0.0),
    (0.02, 0.04, 0.54, 0.025, 1.37, 5.3),
]
FLAME_RES, FLAME_ASPECT = (512, 256), 2.3       # texture; card w/h: the fire is far wider than tall


def build(st, S=None, prints=(), res=(5504, 4096), burning=True, fire_width=1.0):
    """Snow floor, sky, tree lines, the cedar, two spruces, the campfire (burning=False leaves only a cold fire ring;
    fire_width scales the flames). Returns the set's cards (cards['flames'] = the flame shader cards when burning=True,
    cards['flame'] the middle one)."""
    S = S or sprites()
    st.add_snow(extent=EXTENT, res=res, slope=SLOPE, prints=prints, exaggerate=1.8)
    out = {}
    out["sky"] = st.card(S["sky"], 0.0, -11.6, 48.0, bend=0.10, sink=0.3, lit=0.0, emit=1.0, shadow=False, foot=False, layers=1, foot_ao=0.0, fill=0.0)
    out["sky_top"] = st.card(S["sky"][::-1].copy(), 0.0, -11.4, 108.0, y=11.0, tilt=-78, bend=0.0, sink=0.0, lit=0.0,   # overhead,
                             emit=1.0, shadow=False, foot=False, layers=1, foot_ao=0.0, fill=0.0)               # for up-shots
    out["line_far"] = st.card(S["line_far"], 0.5, -10.8, 33.0, sink=0.3, bend=0.05, trans=0.0, lit=0.6, fill=0.4)
    out["line_mid"] = st.card(S["line_mid"], -1.0, -8.6, 25.5, sink=0.3, bend=0.05, yaw=3, trans=0.0, lit=0.7, fill=0.5)
    out["line_near"] = st.card(S["line_near"], 1.2, -6.4, 21.7, sink=0.3, bend=0.04, yaw=-4, trans=0.0, lit=0.85, fill=0.6)
    out["spruce_a"] = st.card(S["spruce_a"], -2.7, -4.3, 1.3, sink=0.08, bend=0.05, yaw=8)
    out["spruce_b"] = st.card(S["spruce_b"], 3.1, -4.9, 1.6, sink=0.08, bend=0.05, yaw=-10)
    ced = S["cedar"]; ch, cw = ced.shape[:2]                                 # firelight warming the lower trunk
    vv, uu = np.mgrid[0:ch, 0:cw].astype(np.float32); vv /= ch; uu = uu / cw - 0.5
    warm = ced[..., 3] * np.clip((vv - 0.55) / 0.45, 0, 1) ** 1.6 * np.exp(-(uu / 0.10) ** 2)
    out["cedar"] = st.card(ced, CEDAR[0], CEDAR[1], CEDAR_W, sink=0.10, bend=0.10, yaw=-4, thick=0.014, layers=8, trans=0.05,
                           glow=warm if burning else None, glow_col=(0.085, 0.030, 0.008))
    base, embers = S["firebase"]
    out["firebase"] = st.card(base, FIRE[0], FIRE[1] + 0.07, 0.74, sink=0.03, bend=0.10, thick=0.012, foot_ao=0.8,
                              glow=embers if burning else None, glow_col=(1.9, 0.62, 0.16))
    if burning:
        out["flames"] = [st.shader_card(FLAME_GLSL, FLAME_RES, FIRE[0] + dx, FIRE[1] + dz, wd * fire_width, t0=t0,
                                        aspect=FLAME_ASPECT, uniforms=(lambda f, t, s=sd: {"uSeed": s}),
                                        sink=-y, emit=1.15, bend=0.08, additive=True)
                         for dx, dz, wd, y, t0, sd in FLAMES]
        out["flame"] = out["flames"][0]
    return out


def fire(t=0.0, k=1.0):
    """The campfire as the film's torch: an all-round point light just above the logs, flickering (two slow
    sines + a fast one; t in seconds). It lights the snow all round and the cedar's trunk; its shadow frustum is
    aimed forward-down, so props between the fire and the camera throw shadows toward the lens."""
    fl = 1.0 + 0.10 * math.sin(t * 7.3) + 0.06 * math.sin(t * 13.1 + 1.3) + 0.04 * math.sin(t * 31.0 + 0.4)
    pos = np.array([FIRE[0] + 0.02 * math.sin(t * 5.1), 0.46, FIRE[1] + 0.02])
    return R.Torch(pos, pos + np.array([0.0, -0.30, 1.0]), color=(1.0, 0.36, 0.09), intensity=0.40 * k * fl, size=0.16,
                   rng=12.0, point=True)


def light(st):
    """Cold overcast night: a weak high moon behind-right (soft, cool), a little cool fill so the cards facing the
    camera still read, blue ambient, haze, and mist that lies between the tree lines. The fire is the torch."""
    st.moon_dir = st_normalize((0.45, 0.62, -0.64)); st.moon_col = np.array((0.36, 0.44, 0.70)) * 0.30
    st.moon_box = (-5.5, 5.5, -0.5, 5.5, -7.0, 4.5); st.moon_soft = 0.08
    st.fill_dir = st_normalize((-0.25, 0.40, 0.88)); st.fill_col = np.array((0.060, 0.075, 0.130))
    st.fill_ground = 0.25; st.fill_mesh = 0.8
    st.amb_sky = np.array((0.026, 0.034, 0.064)); st.amb_ground = np.array((0.024, 0.026, 0.036))
    st.haze_col = np.array((0.022, 0.028, 0.048)); st.haze_k = 0.05
    st.mist_k = 0.22; st.mist_depth = (4.0, 10.5); st.mist_speed = 0.30; st.mist_tint = (0.38, 0.45, 0.62)
    st.exposure = 1.25; st.beam = 0.0


def st_normalize(a):
    a = np.asarray(a, np.float64); return a / np.linalg.norm(a)


# where things are, in metres; docs/make_reference.py writes it into the reference
MEASURES = {
    "Ground": f"snow, about y = {SLOPE:g} * -z; `st.snow.height(x, z)` gives it exactly, and a card without `y=` stands on it",
    "Snow floor": f"x {EXTENT[0]:g} to {EXTENT[1]:g}, z {EXTENT[2]:g} to {EXTENT[3]:g}",
    "Place for story things": f"around x {STAGE_CENTRE[0]:g}, z {STAGE_CENTRE[1]:g} and nearer to the camera",
    "Campfire": f"x {FIRE[0]:g}, z {FIRE[1]:g}",
    "Cedar": f"trunk at x {CEDAR[0]:g}, z {CEDAR[1]:g}, {CEDAR_W:g} m wide",
}


# ------------------------------------------------------------------ camera presets
# Static presets: eye, target, fov. Moves: "a" = start, "b" = end (see move()).
CAMERAS = {
    "169": {
        "wide": dict(eye=(-0.6, 1.15, 4.4), target=(0.3, 1.15, -2.4), fov=40.0),
        "approach": dict(a=dict(eye=(-0.35, 1.05, 5.2), target=(0.45, 1.25, CEDAR[1])),
                         b=dict(eye=(0.10, 0.95, 0.30), target=(0.50, 1.50, CEDAR[1])), fov=40.0),
        "low_up_trunk": dict(a=dict(eye=(0.02, 0.36, -0.95), target=(0.50, 2.6, CEDAR[1] - 0.05)),
                             b=dict(eye=(0.10, 0.42, -1.25), target=(0.52, 3.6, CEDAR[1] - 0.05)), fov=46.0),
        "emerge": dict(a=dict(eye=(1.45, 1.10, 1.90), target=(-0.10, 0.80, -1.70)),        # transition B: out of the boughs
                       b=dict(eye=(0.86, 0.99, 0.53), target=(-0.10, 0.80, -1.70)), fov=40.0),
    },
    "916": {
        "wide": dict(eye=(-0.4, 1.35, 5.4), target=(0.3, 1.45, -2.4), fov=64.0),
        "approach": dict(a=dict(eye=(-0.20, 1.25, 6.0), target=(0.45, 1.45, CEDAR[1])),
                         b=dict(eye=(0.10, 1.00, 1.20), target=(0.50, 1.75, CEDAR[1])), fov=64.0),
        # tall frame: keep its top ray under the crown top (~70 deg up), above that is past the sky card (black)
        "low_up_trunk": dict(a=dict(eye=(0.05, 0.25, -0.75), target=(0.50, 1.50, CEDAR[1] - 0.05)),
                             b=dict(eye=(0.10, 0.32, -1.00), target=(0.52, 1.65, CEDAR[1] - 0.05)), fov=56.0),
        "emerge": dict(a=dict(eye=(1.30, 1.25, 2.60), target=(-0.10, 0.95, -1.70)),
                       b=dict(eye=(0.81, 1.145, 1.095), target=(-0.10, 0.95, -1.70)), fov=64.0),
    },
}


def aspect_key(st): return "916" if st.H > st.W else "169"


def camera(name, st, u=0.0, **kw):
    a, b = R.preset(CAMERAS, st, name); return R.Move({**a, **kw}, {**b, **kw}, 1.0, ease=0.0).at(u)


def move(name, st, dur, ease=0.5, clamp=True):
    a, b = R.preset(CAMERAS, st, name); return R.Move(a, b, dur, ease=ease, clamp=clamp)


def preview(path=None):
    """Some of the cameras side by side, as a PNG file next to this one."""
    picture(sys.modules[__name__], (("169", "wide", 0), ("169", "low_up_trunk", 0), ("169", "approach", 1), ("916", "wide", 0), ("916", "approach", 1)), fire(0.4), path, t=0.4)


if __name__ == "__main__":
    preview()
