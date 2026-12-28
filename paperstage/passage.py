"""Passages: a cut between two sets that hides in the picture, so the camera never seems to stop.

`transition` pushes through an opening (a door, a slit, a window) or lets a near card wipe the frame; with `portal=` the
destination is rendered live inside the opening. It measures the result and refuses a cut that would show.
"""
import contextlib, math, time
from copy import copy
import numpy as np, cv2, moderngl

from .stage import (CLIP, FULL_VS, V, Stage, look_at, normalize, setu, smoother)


class Shot:
    """One side of a transition(). build(st) fills a fresh Stage (set + props + lights); cam(t) -> Camera;
    torch(t) -> Torch; dur = last time rendered (s). For shot B, start = the cut instant in B's own time (its first
    frame is one frame later). For shot A, cut = the time of A's last frame (behind_foreground needs it;
    through_opening finds it from the cover and only needs A's camera to keep its cut speed around there)."""
    def __init__(self, build, cam, torch, dur, start=0.0, cut=None, name="shot"):
        self.build, self.cam, self.torch, self.dur = build, cam, torch, dur
        self.start, self.cut, self.name = start, cut, name


def cam_basis(cam):
    """(right, up, forward) unit vectors of a Camera."""
    f = normalize(cam.target - cam.eye); r = normalize(np.cross(f, cam.up)); u = np.cross(r, f)
    return r, u, f


def cam_motion(cam_fn, t, side, h=1 / 240):
    """Camera velocity at t in its own frame (right, up, forward; units/s) and the view's turn rate (deg/s).
    side -1 = measured from the time before t (end of a shot), +1 = after t (start of a shot)."""
    t0, t1 = (t - h, t) if side < 0 else (t, t + h)
    c0, c1 = cam_fn(t0), cam_fn(t1)
    r, u, f = cam_basis(cam_fn(t))
    v = (c1.eye - c0.eye) / h
    f0, f1 = normalize(c0.target - c0.eye), normalize(c1.target - c1.eye)
    turn = math.degrees(math.acos(float(np.clip(np.dot(f0, f1), -1, 1)))) / h
    return np.array([np.dot(v, r), np.dot(v, u), np.dot(v, f)]), turn


def frame_extent(st, cam, d):
    """World (width, height) the frame covers at distance d along the view."""
    th = math.tan(math.radians(cam.fov) / 2) * d
    return 2 * th * st.PW / st.PH, 2 * th


def cover_fraction(st, frame, dark=48, max_depth=3.5, d=None):
    """Share of the frame hidden by cover = pixels both near (closer than max_depth) and dark (luma < dark, 0..255).
    Call right after st.render() of that frame (it reads the stage's depth unless d = st.read_depth() is given)."""
    if d is None: d = st.read_depth()
    y = frame[..., 0] * 0.2126 + frame[..., 1] * 0.7152 + frame[..., 2] * 0.0722
    return float(np.mean((d < max_depth) & (y < dark)))


def _paper_grain(w, h, seed):
    r = np.random.default_rng(seed)
    return 1 + 0.07 * cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 3)


def dark_gap_sprite(w_m, h_m, hole_w, hole_h, px_per_m=420, seed=3, col=(14, 16, 19)):
    """Default cover for through_opening: a dark paper sheet w_m x h_m (world units) with a ragged lens-shaped slit
    hole_w x hole_h in the middle (a door crack, a flap, the gap between two trunks).
    Returns (premultiplied RGBA sprite, (u, v) of the slit centre, slit area in world units^2)."""
    W, H = max(8, int(w_m * px_per_m)), max(8, int(h_m * px_per_m))
    r = np.random.default_rng(seed)
    hw, hh = hole_w * px_per_m / 2, hole_h * px_per_m / 2
    ys = np.linspace(-hh, hh, 48)
    prof = np.sqrt(np.clip(1 - (ys / hh) ** 2, 0, 1)) ** 0.6
    jit = cv2.GaussianBlur(r.normal(0, 1, (48, 2)).astype(np.float32), (0, 0), 1.2) * hw * 0.22
    left = np.c_[W / 2 - hw * prof + jit[:, 0] * prof, H / 2 + ys]
    right = np.c_[W / 2 + hw * prof + jit[:, 1] * prof, H / 2 + ys][::-1]
    m = np.ones((H, W), np.uint8)
    cv2.fillPoly(m, [np.vstack([left, right]).astype(np.int32)], 0)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8)
    g = _paper_grain(W, H, seed)
    out = np.zeros((H, W, 4), np.float32)
    for i in range(3): out[..., i] = col[i] / 255 * g * a
    out[..., 3] = a
    return out, (0.5, 0.5), float((1 - m).sum()) / px_per_m ** 2


def tongue_cut(H, W, cx, y_top, length, w_top, w_bot, gap, seed=11, ragged=0.25, bulge=0.12):
    """Two long, slightly bowed slits joined at the bottom by a short rounded tear: a tongue-shaped flap hanging
    from a hinge line at y_top (sprite px). Returns float masks (H, W): (gap = the cut itself, flap = the tongue
    inside it, hinge = ((x_left, x_right), y_top)). ragged = edge jitter in units of the gap width."""
    r = np.random.default_rng(seed)
    n = 40
    t = np.linspace(0, 1, n)
    bow = np.sin(np.pi * t) * w_top * 0.06
    def side(s):
        x = cx + s * (w_top + (w_bot - w_top) * t) / 2 + s * bow
        return np.c_[x, y_top + t * length]
    a = np.linspace(np.pi, 0, 16)[1:-1]                                         # the rounded bottom, left to right
    bot = np.c_[cx + np.cos(a) * w_bot / 2, y_top + length + np.sin(a) * w_bot * bulge * 2]
    line = np.vstack([side(-1), bot, side(1)[::-1]])
    jit = cv2.GaussianBlur(r.normal(0, 1, (len(line), 2)).astype(np.float32), (0, 0), 1.2) * gap * ragged * 2
    line = line + jit * np.r_[np.linspace(0, 1, 4), np.ones(len(line) - 8), np.linspace(1, 0, 4)][:, None]
    gm = np.zeros((H, W), np.uint8)
    for k in range(len(line) - 1):
        tip = min(k, len(line) - 2 - k) / 5.0                                    # the slits taper to points at the top
        th = max(1, int(round(gap * min(1.0, 0.25 + tip))))
        cv2.line(gm, tuple(np.round(line[k]).astype(int)), tuple(np.round(line[k + 1]).astype(int)), 255, th, cv2.LINE_AA)
    fm = np.zeros((H, W), np.uint8)
    cv2.fillPoly(fm, [np.round(line).astype(np.int32)], 255)
    g = gm.astype(np.float32) / 255
    f = np.clip(fm.astype(np.float32) / 255 - g, 0, 1)
    return g, f, ((float(line[0, 0]), float(line[-1, 0])), float(y_top))


def knife_cut(H, W, cx, y_top, length, w_top, gap, seed=11, wobble=0.15, tip_dx=0.0):
    """Two straight knife cuts that start w_top apart at y_top (sprite px) and meet in a point length below: a
    pointed V tongue hanging from a hinge line at y_top (no rounded tear). The blade wobbles a little (wobble x gap)
    and each cut starts thin where the knife went in. tip_dx shifts the point sideways (a cut made at a slant).
    Returns float masks (H, W): (gap = the cuts, flap = the tongue between them, hinge = ((x_left, x_right), y_top))."""
    r = np.random.default_rng(seed)
    n = 48
    tip = np.array([cx + tip_dx, y_top + length])
    gm = np.zeros((H, W), np.uint8)
    sides = []
    for s in (-1, 1):
        p0 = np.array([cx + s * w_top / 2, y_top])
        t = np.linspace(0, 1, n)[:, None]
        line = p0 + (tip - p0) * t
        nrm = np.array([-(tip - p0)[1], (tip - p0)[0]]); nrm = nrm / np.linalg.norm(nrm)
        jit = cv2.GaussianBlur(r.normal(0, 1, (n, 1)).astype(np.float32), (0, 0), 2.0)[:, 0] * gap * wobble * 2
        line = line + nrm * (jit * np.sin(np.pi * t[:, 0]))[:, None]                # the ends stay on their points
        sides.append(line)
        for k in range(n - 1):
            th = max(1, int(round(gap * min(1.0, 0.35 + k / 6.0))))                 # thin where the blade went in
            cv2.line(gm, tuple(np.round(line[k] * 16).astype(int)), tuple(np.round(line[k + 1] * 16).astype(int)), 255, th,
                     cv2.LINE_AA, shift=4)
    poly = np.vstack([sides[0], sides[1][::-1]])
    fm = np.zeros((H, W), np.uint8)
    cv2.fillPoly(fm, [np.round(poly * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    g = gm.astype(np.float32) / 255
    f = np.clip(fm.astype(np.float32) / 255 - g, 0, 1)
    return g, f, ((float(sides[0][0, 0]), float(sides[1][0, 0])), float(y_top))


def cut_edges(hole, rim_px=3.0, glow_px=14.0):
    """For a sheet with a cut (hole = float mask, 1 = cut away): (rim, glow) float masks on the remaining paper:
    rim = the thin white paper core showing along the cut edge, glow = a soft falloff away from the edge
    (warm light leaking round the cut; pass as a Card glow mask)."""
    keep = (hole < 0.5).astype(np.uint8)
    d = cv2.distanceTransform(keep, cv2.DIST_L2, 3)
    rim = np.clip(1.0 - (d - rim_px) / 1.5, 0, 1) * keep
    glow = np.exp(-d / max(glow_px, 1e-3)) * keep
    return rim.astype(np.float32), glow.astype(np.float32)


def dark_trunk_sprite(w_m, h_m, px_per_m=300, seed=5, col=(24, 20, 18)):
    """A dark round trunk w_m wide x h_m tall (also the default cover for behind_foreground): furrowed bark (long
    vertical fissures between flat plates, a few cross cracks) wrapped round a cylinder, so the furrows crowd
    together towards both edges, lit from the front-left with a dark core shadow on the right and a thin rim on
    the left edge. Ragged bark silhouette. Premultiplied RGBA."""
    W, H = max(8, int(w_m * px_per_m)), max(8, int(h_m * px_per_m))
    r = np.random.default_rng(seed)
    ys = np.linspace(0, H, 48)
    e = np.abs(cv2.GaussianBlur(r.normal(0, 1, (48, 2)).astype(np.float32), (0, 0), 1.2)) * W * 0.018
    poly = np.vstack([np.c_[e[:, 0], ys], np.c_[W - 1 - e[:, 1], ys][::-1]])
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [poly.astype(np.int32)], 1)
    a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8)
    # bark laid out flat round the half circumference, then sampled through the cylinder: x = sin(angle)
    Wt = max(16, int(W * np.pi / 2))
    def streaks(sx, sy, s):
        n = cv2.GaussianBlur(r.normal(0, 1, (H, Wt)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy)
        return n / (n.std() + 1e-6) * s
    ridge = np.abs(streaks(W * 0.010, H * 0.06, 1.0) + streaks(W * 0.004, H * 0.02, 0.35))
    fissure = 0.35 + 0.65 * np.clip((ridge - 0.10) / 0.55, 0, 1) ** 0.8          # dark furrows between bark plates
    plates = 1 + 0.18 * streaks(W * 0.02, H * 0.012, 1.0)                         # plate-to-plate tone
    cracks = 1 - 0.45 * (np.abs(streaks(W * 0.03, 1.2, 1.0)) < 0.05) * (ridge > 0.5)  # short cross cracks on the plates
    fine = 1 + 0.10 * streaks(1.0, 2.5, 1.0)
    flat = fissure * plates * cracks * fine
    x = np.linspace(-0.999, 0.999, W, dtype=np.float32)
    ang = np.arcsin(x)                                                            # -pi/2 .. pi/2 across the trunk
    src = np.clip((ang / np.pi + 0.5) * (Wt - 1), 0, Wt - 1).astype(np.float32)
    bark = cv2.remap(flat, np.repeat(src[None, :], H, 0), np.repeat(np.arange(H, dtype=np.float32)[:, None], W, 1),
                     cv2.INTER_LINEAR)
    nz, nx = np.cos(ang), np.sin(ang)
    lx, lz = -0.45, 0.89
    lam = np.clip(nx * lx + nz * lz, 0, 1)
    shade = (0.16 + 0.95 * lam ** 1.2) * (0.55 + 0.45 * nz ** 0.5)              # core shadow + edge falloff
    rim = 0.35 * np.exp(-((x + 0.985) / 0.02) ** 2)                               # a thin lit rim on the left edge
    tone = (shade + rim)[None, :] * bark * _paper_grain(W, H, seed)
    out = np.zeros((H, W, 4), np.float32)
    for i in range(3): out[..., i] = np.clip(col[i] / 255 * 1.5 * tone, 0, 1) * a
    out[..., 3] = a
    return out


def face_card(st, sprite, cam, d, width, uv=(0.5, 0.5), upright=False, **kw):
    """A card square to the camera, d ahead of it, with sprite point uv on the line of sight.
    upright: keep it vertical (a trunk) instead of also tilting it to face a camera that looks up or down."""
    fdir = normalize(cam.target - cam.eye)
    yaw = math.degrees(math.atan2(-fdir[0], -fdir[2]))
    tilt = 0.0 if upright else math.degrees(math.asin(float(np.clip(-fdir[1], -1, 1))))
    kw = {"bend": 0.0, "shadow": False, "foot": False, "foot_ao": 0.0, "sink": 0.0, "lit": 0.35, "fill": 0.0, **kw}
    c = st.card(sprite, 0.0, 0.0, width, y=0.0, yaw=yaw, tilt=tilt, **kw)
    return c.move_to(uv[0], uv[1], cam.eye + fdir * d)


def _place_foreground(st, cam, vel, d, cover, fps, thr, foreground, plate_frames=3):
    """A near upright unlit card d ahead of the camera, centred on the line of sight, wide enough that it hides >= thr
    of the frame for `cover` frames of the camera's sideways speed vel[0] and the WHOLE frame for plate_frames + 1
    frames each side of the cut; from the ground to above the frame top. (It is the plate: unlit, so it looks the
    same in shot B's light.)"""
    gw, gh = frame_extent(st, cam, d)
    lat = abs(float(vel[0]))
    w = gw * (1 - 2 * (1 - thr)) + max(cover - 1, 1) * lat / fps
    w = max(w, gw * 1.04 + 2 * (plate_frames + 1) * lat / fps)
    fdir = normalize(cam.target - cam.eye); p = cam.eye + fdir * d
    ground = st.snow.height(p[0], p[2]) if st.snow is not None else 0.0
    h = (p[1] + gh * 0.5 + 0.2) - ground + 0.1
    c = face_card(st, (foreground or dark_trunk_sprite)(w, h), cam, d, w, upright=True, lit=0.0)
    foot = c.point(0.5, 1.0, 0.0)                                               # drop its foot to the ground, same line of sight
    return c.move_to(0.5, 1.0, (foot[0], ground - 0.1, foot[2]))


def opening_distance(st, cam, speed, area, n_b, fps=30, thr=0.92):
    """How far ahead of B's first camera a cover with a gap of `area` (world units^2) on the line of sight must sit
    so that it hides >= thr of the frame for n_b frames at `speed` and then opens up (for set-built B covers)."""
    gw, gh = frame_extent(st, cam, 1.0)                                         # frame size per unit of distance
    d_end = math.sqrt(area / ((1 - thr) * gw * gh))                             # where the gap uncovers (1 - thr) of the frame
    return d_end + speed * (n_b + 0.5) / fps


_PLATE_KEYS = ("size", "model", "base", "bend", "curl", "thick", "layers", "back", "edge", "emit", "trans", "lit", "foot_ao",
               "fill", "glow_col", "additive", "gain", "haze")


def _snapshot_card(c):
    """Everything needed to rebuild card c in another Stage (its textures live in c's GL context, read them back)."""
    if getattr(c, "shader", None) is not None:
        raise ValueError("transition: a shader card cannot be part of the plate (its print is not reproducible)")
    w, h = c.tex.size
    s = {k: (getattr(c, k).copy() if isinstance(getattr(c, k), np.ndarray) else getattr(c, k)) for k in _PLATE_KEYS}
    s["img"] = np.frombuffer(c.tex.read(), np.uint8).reshape(h, w, 4).astype(np.float32) / 255
    s["glow"] = None
    if c.glow is not None:
        gw, gh = c.glow.size
        s["glow"] = np.frombuffer(c.glow.read(), np.float32).reshape(gh, gw).copy()
    s["aniso"] = c.tex.anisotropy
    s["rest"] = np.array(getattr(c, "rest", c.model), float).copy()
    return s


def _clone_plate(st, snaps, M, haze, gain):
    """Rebuild snapshotted plate cards in Stage st, moved by the rigid transform M (A's world -> B's world, so they
    sit exactly where they were in A's view), with A's haze and A's exposure (gain = A.exposure / B.exposure)."""
    out = []
    for s in snaps:
        c = st.card(s["img"], 0.0, 0.0, s["size"][0], y=0.0, sink=0.0, bend=s["bend"], curl=s["curl"], thick=s["thick"],
                    layers=s["layers"], back=s["back"], edge=s["edge"], emit=s["emit"], trans=s["trans"], lit=s["lit"],
                    foot_ao=s["foot_ao"], shadow=False, foot=False, aniso=s["aniso"], fill=s["fill"], glow=s["glow"],
                    glow_col=s["glow_col"], additive=s["additive"])
        c.size = s["size"]; c.model = M @ s["model"]; c.rest = M @ s["rest"]
        c.base = (M @ np.append(s["base"], 1.0))[:3]
        c.gain = s["gain"] * gain; c.haze = s["haze"] if s["haze"] is not None else haze
        out.append(c)
    return out


def _shell_mask(st, shell, f, t, cam, torch):
    """Screen mask of the outer shell: the pixels covered by the `shell` cards (solid silhouette cards, no openings,
    which the caller keeps off the stage's own card list), seen by the same camera."""
    saved = (st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty)
    st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty = list(shell), [], None, [], False
    try:
        st.render(f, t, cam, torch, read=False)
        return st.read_depth() < 1e3
    finally:
        st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty = saved


def _plate_cover(st, plate, f, t, cam, torch, d_full, want_mask=False):
    """Share of the frame showing the plate: render only the plate cards (same camera), and count the pixels where
    the full render's depth is the plate's depth. Call right after st.render() of that frame.
    want_mask=True returns (share, boolean mask of those pixels)."""
    saved = (st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty)
    st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty = list(plate), [], None, [], False
    try:
        st.render(f, t, cam, torch, read=False)
        dp = st.read_depth()
    finally:
        st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty = saved
    m = (dp < 1e3) & (np.abs(d_full - dp) <= 0.01 * dp + 1e-3)
    return (float(np.mean(m)), m) if want_mask else float(np.mean(m))


def _depth_without(st, plate, f, t, cam, torch):
    """Depth of the frame as it would be with the plate cards removed (the same camera, other cards as they were left by
    the last full render). A plate pixel is visible iff the full depth is the plate's and this one is farther."""
    keep = {id(c) for c in plate}
    saved = (st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty)
    st.cards, st.pre_render, st.moon_dirty = [c for c in st.cards if id(c) not in keep], [], False
    try:
        st.render(f, t, cam, torch, read=False)
        return st.read_depth()
    finally:
        st.cards, st.meshes, st.snow_obj, st.pre_render, st.moon_dirty = saved


def _frame_diff(x, y):
    """(mean abs difference 0..255, p99 of the 8x8-block mean abs difference) between two frames."""
    d = np.abs(x.astype(np.float32) - y.astype(np.float32)).mean(axis=2)
    h, w = d.shape
    blk = cv2.resize(d, (max(1, w // 8), max(1, h // 8)), interpolation=cv2.INTER_AREA)
    return float(d.mean()), float(np.percentile(blk, 99))


def _transform_camera(cam, matrix):
    transformed = copy(cam)
    rotation, offset = matrix[:3, :3], matrix[:3, 3]
    transformed.eye = rotation @ cam.eye + offset
    transformed.target = rotation @ cam.target + offset
    transformed.up = rotation @ cam.up
    return transformed


def _level_camera_basis(cam):
    """Local right, up and back axes for the authored aim with a level horizon."""
    back = normalize(cam.eye - cam.target)
    right = np.cross((0, 1, 0), back)
    if np.linalg.norm(right) < 1e-8:
        right = np.cross(cam.up, back)  # a vertical view has no horizon
        if np.linalg.norm(right) < 1e-8:
            right = np.cross((1, 0, 0), back)
    right = normalize(right)
    return np.column_stack((right, np.cross(back, right), back))


def _blend_camera_basis(start, end, amount):
    if amount <= 0:
        return start
    if amount >= 1:
        return end
    rotation, _ = cv2.Rodrigues(start.T @ end)
    return start @ cv2.Rodrigues(rotation * amount)[0]


def _portal_orientation(cam, opening):
    """Signed horizon roll and angle from the opening normal in degrees."""
    right, up, forward = cam_basis(cam)
    level = _level_camera_basis(cam)
    roll = math.degrees(math.atan2(float(right @ level[:, 1]), float(right @ level[:, 0])))
    if abs(forward[1]) > 1 - 1e-12:
        roll = None
    normal = opening[:3, 2]
    face = math.degrees(math.atan2(np.linalg.norm(np.cross(forward, normal)), -float(forward @ normal)))
    return (None if roll is None else round(roll, 3), round(face, 3))


class Portal:
    """A planar opening and a rigid map between sets. Both poses use local XY for the opening,
    +Z on the approach side and -Z towards the destination. The polygon is a simple XY ring in metres."""
    def __init__(self, polygon, entry, exit):
        self.polygon = np.ascontiguousarray(polygon, np.float32)
        if (self.polygon.ndim != 2 or self.polygon.shape[1] != 2 or len(self.polygon) < 3
                or not np.isfinite(self.polygon).all() or cv2.contourArea(self.polygon) == 0):
            raise ValueError("portal: expected a polygon with area in local XY")
        for pose in (entry, exit):
            pose = np.asarray(pose, np.float64)
            if (pose.shape != (4, 4) or not np.isfinite(pose).all() or not np.allclose(pose[3], (0, 0, 0, 1))
                    or not np.allclose(pose[:3, :3].T @ pose[:3, :3], np.eye(3))
                    or not np.isclose(np.linalg.det(pose[:3, :3]), 1)):
                raise ValueError("portal: entry and exit must be rigid 4x4 poses")
        self.entry = np.asarray(entry, np.float64)
        self.exit = np.asarray(exit, np.float64)
        self.entry_inv = np.linalg.inv(self.entry)
        self.matrix = self.exit @ self.entry_inv
        self.vertices = np.c_[self.polygon, np.zeros(len(self.polygon)), np.ones(len(self.polygon))] @ self.entry.T
        inward = -self.exit[:3, 2]
        self.clip = np.r_[inward, -np.dot(inward, self.exit[:3, 3])]

    def camera(self, cam):
        return _transform_camera(cam, self.matrix)

    def distance(self, eye):
        """Signed metres past the entry plane."""
        return float(-self.entry_inv[2] @ np.r_[eye, 1.0])


def portal(A_opening, B_exit):
    """Link A_opening=(local XY polygon, entry pose) to the matching B_exit pose."""
    polygon, entry = A_opening
    return Portal(polygon, entry, B_exit)


PORTAL_MASK_VS = V + CLIP + r"""
in vec3 in_pos;
uniform mat4 uVP;
out float vClip;
void main() {
    vec4 p = vec4(in_pos, 1.);
    gl_Position = uVP * p;
    vClip = dot(uClipPlane, p);
}"""

PORTAL_MASK_FS = V + r"""
in float vClip;
out float mask;
void main() {
    if (vClip < 0.) discard;
    mask = 1.;
}"""

PORTAL_COMPOSITE_FS = V + r"""
uniform sampler2D uA, uB;
uniform sampler2DMS uMask;
uniform int uSamples;
out vec4 o;
void main() {
    ivec2 px = ivec2(gl_FragCoord.xy);
    ivec2 maskPx = ivec2(px.x, textureSize(uMask).y - 1 - px.y);
    float coverage = 0.;
    for (int i = 0; i < uSamples; ++i) coverage += texelFetch(uMask, maskPx, i).r;
    coverage /= float(uSamples);
    o = vec4(mix(texelFetch(uA, px, 0).rgb, texelFetch(uB, px, 0).rgb, coverage), coverage);
}"""


class _PortalPass:
    def __init__(self, stage, link):
        self.stage, self.link = stage, link
        ctx = stage.ctx
        size = stage.fb_out.size
        self.mask = ctx.texture(size, 1, samples=stage.msaa)
        self.clear = ctx.framebuffer([self.mask])
        self.mask_fb = ctx.framebuffer([self.mask], stage.ms_z)
        self.out = ctx.texture(size, 4)
        self.fb = ctx.framebuffer([self.out])
        self.vertices = ctx.buffer(np.ascontiguousarray(link.vertices[:, :3], np.float32).tobytes())
        self.mask_program = ctx.program(vertex_shader=PORTAL_MASK_VS, fragment_shader=PORTAL_MASK_FS)
        self.mask_vao = ctx.vertex_array(self.mask_program, [(self.vertices, "3f", "in_pos")])
        self.comp_program = ctx.program(vertex_shader=FULL_VS, fragment_shader=PORTAL_COMPOSITE_FS)
        self.comp_vao = ctx.vertex_array(self.comp_program, [(stage.tri, "2f", "in_pos")])

    def composite(self, cam, clip, destination):
        stage = self.stage
        ctx = stage.ctx
        self.clear.clear(0, 0, 0, 0)
        self.mask_fb.use()
        self.mask_fb.depth_mask = False
        ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
        # Invert coverage per triangle. Fan overlaps cancel for a concave opening by the even-odd rule.
        ctx.blend_func = moderngl.ONE_MINUS_DST_COLOR, moderngl.ZERO
        setu(self.mask_program, uVP=stage.view_proj(cam), uClipPlane=clip)
        self.mask_vao.render(moderngl.TRIANGLE_FAN)
        ctx.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.fb.use()
        stage.outc.use(0)
        destination.use(1)
        self.mask.use(2)
        setu(self.comp_program, uA=0, uB=1, uMask=2, uSamples=stage.msaa)
        self.comp_vao.render(moderngl.TRIANGLES)
        return self.fb, self.out


def _portal_transition(a, b, opening, onwards, fps, size, write, diff_tol, check, log):
    """Render a one-way chain with one camera path, transformed cumulatively at each opening."""
    started = time.perf_counter()
    shots = [a, b, *(shot for _, shot in onwards)]
    stages = [Stage(size=size)]
    ctx = stages[0].ctx
    try:
        for _ in shots[1:]:
            stages.append(Stage(size=size, ctx=ctx))
        for shot, stage in zip(shots, stages):
            shot.build(stage)
        links = [opening, *(link for link, _ in onwards)]
        links = [link() if callable(link) else link for link in links]
        passes = [_PortalPass(stage, link) for stage, link in zip(stages, links)]
        transforms = [np.eye(4)]
        starts = [0]
        for i, link in enumerate(links):
            source = shots[i]
            transform = transforms[i]
            first = starts[i]
            start = 0 if i == 0 else source.start
            limit = first + int(math.floor((source.dur - start) * fps + 1e-8))
            for f in range(first, limit + 1):
                eye = transform[:3, :3] @ a.cam(f / fps).eye + transform[:3, 3]
                distance = link.distance(eye)
                if distance >= 0:
                    if f == first:
                        raise ValueError(f"portal: {source.name} camera must start on the approach side")
                    weight = -previous_distance / (distance - previous_distance)
                    crossing = previous_eye + weight * (eye - previous_eye)
                    xy = tuple((link.entry_inv @ np.r_[crossing, 1])[:2])
                    if cv2.pointPolygonTest(link.polygon, xy, False) < 0:
                        raise ValueError(f"portal: {source.name} camera crossed outside the opening at frame {f}")
                    starts.append(f)
                    transforms.append(link.matrix @ transform)
                    break
                previous_eye, previous_distance = eye, distance
            else:
                raise ValueError(f"portal: {source.name} camera did not reach the opening by {source.dur:g}s")
        end = starts[-1] + int(math.floor((shots[-1].dur - shots[-1].start) * fps + 1e-8))
        if end < starts[-1]:
            raise ValueError("portal: destination duration must include the first frame")

        align = []
        for first, cut in zip(starts, starts[1:]):
            last = max(first + 1, cut - max(1, round(fps * 0.07)))
            duration = min(max(1, round(fps * 1.1)), max(1, (cut - first) // 2))
            align.append((max(first, last - duration), last))

        def camera(i, f):
            cam = _transform_camera(a.cam(f / fps), transforms[i])
            basis = _level_camera_basis(cam)
            if i:
                # Carry the previous opening's orientation through the cut, then return to the shot's aim.
                recovery = smoother((f - starts[i]) / max(1, fps * 0.65))
                basis = _blend_camera_basis(links[i - 1].exit[:3, :3], basis, recovery)
            if i < len(links):
                begin, last = align[i]
                basis = _blend_camera_basis(basis, links[i].entry[:3, :3], smoother((f - begin) / (last - begin)))
            length = np.linalg.norm(cam.target - cam.eye)
            cam.target = cam.eye - basis[:, 2] * length
            cam.up = basis[:, 1]
            return cam

        no_clip = (0, 0, 0, 0)
        target_query = ctx.query(time=True)
        mask_query = ctx.query(time=True)
        samples = []

        def clock(i, f):
            return f / fps if i == 0 else shots[i].start + (f - starts[i]) / fps

        def draw(i, f, cam, clip, measure=False):
            shot, stage = shots[i], stages[i]
            t = clock(i, f)
            through = i < len(links)
            if through:
                # Keep the aperture rasterized until the eye reaches its plane.
                dst_cam = links[i].camera(cam)
                cam = copy(cam)
                cam.near = min(cam.near, max(0.0001, -links[i].distance(cam.eye) * 0.25))
                with target_query if measure else contextlib.nullcontext():
                    _, dst = draw(i + 1, f, dst_cam, links[i].clip)
            stage.render(f, t, cam, shot.torch(t), read=False, clip_plane=clip)
            if through:
                with mask_query if measure else contextlib.nullcontext():
                    return passes[i].composite(cam, clip, dst)
            return stage.fb_out, stage.outc

        def rgb(fb):
            w, h = fb.size
            return np.frombuffer(fb.read(components=3, alignment=1), np.uint8).reshape(h, w, 3)

        fails, cuts, frames = [], [], []
        i = 0
        previous = earlier = ref_last = None
        start_orientation = _portal_orientation(camera(0, 0), links[0].entry)
        for f in range(end + 1):
            crossing = i + 1 < len(starts) and f == starts[i + 1]
            if crossing:
                i += 1
            cam = camera(i, f)
            through = i < len(links)
            ref_first = rgb(draw(i, f, cam, links[i - 1].clip)[0]) if crossing else None
            fb, _ = draw(i, f, cam, no_clip, measure=through)
            frame = rgb(fb)
            if through:
                samples.append((target_query.elapsed / 1e6, mask_query.elapsed / 1e6))
            if crossing:
                actual = _frame_diff(previous, frame)
                neighbour = _frame_diff(ref_last, ref_first)
                last_match = _frame_diff(previous, ref_last)
                first_match = _frame_diff(frame, ref_first)
                entry_cam = _transform_camera(cam, np.linalg.inv(links[i - 1].matrix))
                cross_roll, cross_face = _portal_orientation(entry_cam, links[i - 1].entry)
                start_roll, start_face = start_orientation
                cut = dict(cut_index=f, cut_diff=round(actual[0], 3), cut_diff_p99=round(actual[1], 3),
                           nb_diff=round(neighbour[0], 3), nb_diff_p99=round(neighbour[1], 3),
                           last_match=tuple(round(x, 3) for x in last_match),
                           first_match=tuple(round(x, 3) for x in first_match), align_frames=align[i - 1],
                           start_roll=start_roll, cross_roll=cross_roll,
                           start_face_angle=start_face, cross_face_angle=cross_face)
                if earlier is not None:
                    cut["adjacent_before"] = tuple(round(x, 3) for x in _frame_diff(earlier, previous))
                cuts.append(cut)
                log(f"[portal] {shots[i - 1].name} -> {shots[i].name} at f{f}: "
                    f"cut mean/p99 {actual[0]:.3f}/{actual[1]:.3f}, virtual neighbour {neighbour[0]:.3f}/{neighbour[1]:.3f}, "
                    f"same-pose differences A {last_match[0]:.3f}/{last_match[1]:.3f}, B {first_match[0]:.3f}/{first_match[1]:.3f}")
                log(f"[portal] alignment f{align[i - 1][0]}–{align[i - 1][1]}: roll {start_roll} -> {cross_roll} deg "
                    f"(entry-side horizon), aim off-normal {start_face:.3f} -> {cross_face:.3f} deg")
                if through:
                    start_orientation = _portal_orientation(cam, links[i].entry)
                if (actual[0] > diff_tol * neighbour[0] + 0.02 or actual[1] > diff_tol * neighbour[1] + 0.2
                        or max(last_match[0], first_match[0]) > 0.02 or max(last_match[1], first_match[1]) > 0.2):
                    fails.append(f"frame {f}: the portal and direct view differ around the cut")
            elif cuts and cuts[-1]["cut_index"] == f - 1:
                cuts[-1]["adjacent_after"] = tuple(round(x, 3) for x in _frame_diff(previous, frame))
            if through and f + 1 == starts[i + 1]:
                dst_fb = passes[i + 1].fb if i + 1 < len(passes) else stages[i + 1].fb_out
                ref_last = rgb(dst_fb)
            t = clock(i, f)
            frames.append((shots[i].name, round(t, 4)))
            if write:
                write(frame, {"shot": chr(ord("A") + i), "name": shots[i].name, "t": t, "frame": f, "crossing": crossing})
            earlier, previous = previous, frame
        target_ms, mask_ms = map(float, np.mean(samples, axis=0))
        report = dict(via="portal", frames=frames, cuts=cuts, fails=fails,
                      portal_ms=round(target_ms + mask_ms, 3), portal_target_ms=round(target_ms, 3),
                      portal_composite_ms=round(mask_ms, 3), portal_frames=len(samples),
                      ms_per_frame=round((time.perf_counter() - started) * 1000 / len(frames), 1))
        report.update(cuts[0])
        log(f"[portal] GPU pass over {len(samples)} approach frames: {report['portal_ms']:.3f} ms/frame "
            f"(destination {target_ms:.3f}, mask + composite {mask_ms:.3f}); all-in {report['ms_per_frame']:.1f} ms/frame")
        if check and fails:
            raise ValueError("transition: " + "; ".join(fails))
        return report
    finally:
        ctx.release()


def transition(a, b, via="through_opening", cover=12, fps=30, size=None, write=None, plate=None, plate_anim=None,
               foreground=None, fg_dist=0.35, dark=48, max_depth=3.5, thr=0.92, plate_frames=3, plate_thr=0.995,
               tol=0.02, turn_tol=1.0, diff_tol=1.0, peak=0.97, cover_range=(10, 20), check=True, log=print,
               enter=None, shell=None, leak_tol=24, leak_from=0.1, sound=None, opening_b=None, portal=None, onwards=()):
    """The standard cut between two diorama shots: hidden inside a shared PLATE, the camera never stops.

    The cut is invisible only if nothing in the picture changes across it. So for plate_frames frames on each side
    of the cut the whole frame (>= plate_thr) shows the plate: the same unlit cards, carried from A's stage into
    B's at the same place in the camera's view (rigid transform A camera -> B camera), with A's haze and exposure.
    B then reveals its own scene through the plate (an opening in it that the camera flies through, a flap that
    swings away, the plate sliding off-frame): everything B shows comes in from behind the plate.

    plate(st) -> [Card]: called after a.build in A's stage; the plate cards (lit=0: no scene light on them; plain
      cards, no shader cards). Each card's model at that moment is kept as card.rest.
    plate_anim(cards, T, cam): optional, run before every frame of both shots with the plate cards (A's, then their
      copies in B, same order), T = one continuous clock (A's t, then a_cut + time since b.start) and the frame's
      camera. Animate in the card's own frame (card.model = card.rest @ local; emit, glow_col) and from T or the
      camera's distance to a card, so the same call gives the same picture on both sides of the cut.
    via="through_opening": A pushes into an opening of its scene until the plate fills the frame (A ends after
      plate_frames full-plate frames and ceil(cover/2) covered frames); plate is required.
      The opening must read as closed from outside: enter(cam) -> signed metres the camera
      is past the outer wall's plane (< 0 outside) and shell = [Card] (the tent's SOLID silhouette, no opening, kept
      off the stage's card list) are required. While enter < -leak_from (default 0.1 m, so the opening has not yet
      filled the frame) the plate (the inside) may be visible only inside the shell's outline: plate pixels (nearest
      surface) outside it are leaks (the inside poking out above or beside the cloth); more than leak_tol of them
      (edge rounding) on a frame FAILs. The report gives cross_frame, leak_px, leak_frames.
      (The reveal through the slit is not faded: the lit inside shows from the first frame.)
    via="behind_foreground": a lateral move. Unless plate is given, the plate is an unlit upright card
      (foreground(w_m, h_m) -> sprite, default dark_trunk_sprite) fg_dist ahead of A's camera at a.cut, wide enough
      to hide the whole frame for plate_frames + 1 frames each side; A ends at a.cut.

    Rules (check=True raises ValueError; the report has them all):
    - plate: >= plate_thr of the frame on the last plate_frames frames of A and the first plate_frames of B;
    - motion: camera velocity in its own frame matches (|vA - vB| <= tol * |vA|), view turn rates within turn_tol
      deg/s, and the lens is the same (fov, focus, aperture, max_coc at a.cam(a_cut) and b.cam(b.start));
    - peak motion: A's speed at the cut >= peak x its fastest, and B keeps >= peak x that speed through its covered
      frames (cut on the move, not while slowing);
    - frame difference: mean and p99 (8x8 blocks) |last A - first B| <= diff_tol x the same between the last A frame
      and A's own next frame (rendered for the check, not written: the same instant as B's first frame), plus 8-bit
      rounding slack (0.02 / 0.2); the report also gives |B first - A next| (what changed at the cut; ~0 = invisible);
    - cover: cover_range frames covered (dark near cover, cover_fraction >= thr, or the plate) with the cut inside.
    No fade, no crossfade, no stop. write(frame, info) gets every frame in order. Returns a report dict.
    When sound is supplied, the report also contains JSON-ready sound_events (see sound.py).

    With portal=R.portal(...) or a zero-argument factory evaluated after the builds, the GPU renders
    the destination's finished view inside the depth-tested opening. Pass onwards=((portal, Shot), ...)
    for additional openings. a.cam(t) describes the continuous path in A's coordinates for the whole
    clip. The camera starts level with its authored aim and eases to the opening's roll and normal in
    the final part of each approach. The rigid maps carry that orientation through each crossing,
    then the camera eases back to its authored aim with a level horizon. Each destination clock reads
    shot.start on its first direct frame and runs backwards into its approach frames. Each shot's dur
    is the latest local time to cross its opening, or the end of the clip for the last destination.
    The portal report and write metadata describe crossings rather than plate cover."""
    if portal is not None:
        if via not in ("through_opening", "portal") or sound is not None:
            raise ValueError("transition: portal expects a through_opening picture transition")
        return _portal_transition(a, b, portal, onwards, fps, size, write, diff_tol, check, log)
    if via == "portal" or onwards:
        raise ValueError("transition: supply a portal opening")
    assert via in ("through_opening", "behind_foreground"), via
    if via == "through_opening" and plate is None:
        raise ValueError("transition: through_opening needs plate(st) -> the cards that fill the frame at the cut")
    if via == "through_opening" and (enter is None or shell is None):
        raise ValueError("transition: through_opening needs enter(cam) -> signed metres past the outer wall, and shell -> the outer cloth cards")
    rep = {"via": via, "frames": [], "cover": [], "plate": []}
    eyes_a, eyes_b, entry, passage_b = [], [], [], []
    leak_n, leak_frames = 0, 0
    n_a = int(math.ceil(cover / 2)); n_b = cover - n_a
    T0 = time.perf_counter()
    fails = []
    def rule(ok, msg):
        if not ok: fails.append(msg); log("[transition] FAIL " + msg)
        return ok

    # ---- shot A, up to the cut
    st = Stage(size=size)
    a.build(st)
    if via == "behind_foreground":
        assert a.cut is not None, "behind_foreground needs a.cut"
        va0, _ = cam_motion(a.cam, a.cut, -1)
    if plate is not None: pl = list(plate(st))
    else: pl = [_place_foreground(st, a.cam(a.cut), va0, fg_dist, cover, fps, thr, foreground, plate_frames)]
    for c in pl:
        if c.lit > 0 and not c.additive:
            raise ValueError(f"transition: plate cards must be unlit (lit=0), got lit={c.lit}: their light would change at the cut")
        if not hasattr(c, "rest"): c.rest = np.array(c.model, float).copy()
        c.gain0 = c.gain
    run = prun = 0; f = 0; keep = []
    while True:
        t = f / fps
        if t > a.dur + 1e-9:
            raise ValueError(f"transition: shot {a.name} never got {plate_frames} full-plate + {n_a} covered frames in a row")
        cam, tor = a.cam(t), a.torch(t)
        if plate_anim: plate_anim(pl, t, cam)
        fr = st.render(f, t, cam, tor)
        d = st.read_depth()
        cf = cover_fraction(st, fr, dark, max_depth, d=d)
        pc, pm = _plate_cover(st, pl, f, t, cam, tor, d, want_mask=True)
        cc = max(cf, pc)
        distance = enter(cam) if enter is not None else None
        if sound is not None:
            eyes_a.append(cam.eye.copy())
            if distance is not None: entry.append(distance)
        if distance is not None:
            if distance < -leak_from:                                           # outside: the inside must not poke out of the cloth
                nl = 0
                if pm.any():
                    d_o = _depth_without(st, pl, f, t, cam, tor)                # visible plate = the plate is the nearest surface
                    vis = pm & (d_o > d + np.maximum(1e-3, 0.002 * d))
                    if vis.any():
                        sh = cv2.dilate(_shell_mask(st, shell, f, t, cam, tor).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
                        nl = int((vis & ~sh).sum())
                if nl > leak_tol: leak_frames += 1
                if nl > leak_n: leak_n, rep["leak_worst"] = nl, f
            if distance >= 0 and "cross_frame" not in rep:
                rep["cross_frame"], rep["cross_t"] = f, round(t, 4)
        run = run + 1 if cc >= thr else 0
        prun = prun + 1 if pc >= plate_thr else 0
        rep["frames"].append(("A", round(t, 4))); rep["cover"].append(round(cc, 3)); rep["plate"].append(round(pc, 4))
        if write: write(fr, {"shot": "A", "t": t, "cover": cc, "plate": pc})
        keep = (keep + [fr])[-3:]
        if via == "through_opening" and run >= n_a and prun >= plate_frames: break
        if via == "behind_foreground" and t >= a.cut - 1e-9: break
        f += 1
    rep["a_cut"] = a_cut = t; rep["cut_index"] = ci = f
    # A's own next frame (rendered, never written): the fair neighbour of the cut frame, same instant as B's first
    tg = t + 1 / fps; cg = a.cam(tg)
    if plate_anim: plate_anim(pl, tg, cg)
    ghost = st.render(f + 1, tg, cg, a.torch(tg))
    if plate_anim: plate_anim(pl, t, a.cam(t))                                   # back to the cut frame's state
    snaps = [_snapshot_card(c) for c in pl]
    a_haze, a_exp, a_beam, a_cam = (st.haze_col.copy(), st.haze_k), st.exposure, st.beam, a.cam(a_cut)
    st.ctx.release()
    # ---- motion and lens across the cut
    va, wa = cam_motion(a.cam, a_cut, -1); vb, wb = cam_motion(b.cam, b.start, +1)
    sp = float(np.linalg.norm(va))
    err = float(np.linalg.norm(va - vb) / max(sp, 1e-6))
    rep.update(vel_a=va.round(4).tolist(), vel_b=vb.round(4).tolist(), turn_a=round(wa, 2), turn_b=round(wb, 2), vel_err=round(err, 4))
    log(f"[transition] cut velocity (right, up, fwd) A {va.round(3)} B {vb.round(3)} m/s (diff {err:.1%}), turn {wa:.2f} / {wb:.2f} deg/s")
    rule(err <= tol and abs(wa - wb) <= turn_tol, f"camera motion differs across the cut (diff {err:.1%}, turn {wa:.1f} vs {wb:.1f} deg/s)")
    cb0 = b.cam(b.start)
    if sound is not None: eyes_b.append(cb0.eye.copy())
    lens = {k: (round(float(getattr(a_cam, k)), 4), round(float(getattr(cb0, k)), 4)) for k in ("fov", "focus", "aperture", "max_coc")}
    rep["lens"] = lens
    rule(all(abs(x - y) <= 0.002 * max(1.0, abs(x)) for x, y in lens.values()), f"lens differs across the cut (A, B): {lens}")
    sa = [float(np.linalg.norm(cam_motion(a.cam, k / fps, -1)[0])) for k in range(1, ci + 1)]
    sb = [float(np.linalg.norm(cam_motion(b.cam, b.start + k / fps, -1)[0])) for k in range(1, n_b + plate_frames + 2)]
    rep.update(speed_cut=round(sp, 4), speed_a_max=round(max(sa + [sp]), 4), speed_b_min=round(min(sb), 4))
    rule(sp >= peak * max(sa + [sp]) and min(sb) >= peak * sp,
         f"the cut is not on peak motion (A {sp:.3f} of max {max(sa + [sp]):.3f} m/s, B drops to {min(sb):.3f})")
    # ---- shot B, from the cut on
    st = Stage(size=size)
    b.build(st)
    M = np.linalg.inv(look_at(cb0.eye, cb0.target)) @ look_at(a_cam.eye, a_cam.target)
    gain = a_exp / st.exposure
    bp = _clone_plate(st, snaps, M, a_haze, gain)
    rep["plate_gain"] = round(gain, 4)
    if abs(st.beam - a_beam) > 1e-6:
        log(f"[transition] warning: beam glow differs (A {a_beam}, B {st.beam}); the torch beam may cross the plate differently")
    k = 1; measure = True
    while True:
        t = b.start + k / fps
        if t > b.dur + 1e-9: break
        cam, tor = b.cam(t), b.torch(t)
        if plate_anim: plate_anim(bp, a_cut + k / fps, cam)
        fr = st.render(ci + k, t, cam, tor)
        d = st.read_depth()
        cf = cover_fraction(st, fr, dark, max_depth, d=d)
        pc = _plate_cover(st, bp, ci + k, t, cam, tor, d) if measure else 0.0
        if k > max(plate_frames, n_b) + 1 and (pc < 0.01 or k > 3 * cover): measure = False
        cc = max(cf, pc)
        if sound is not None:
            eyes_b.append(cam.eye.copy())
            if opening_b is not None: passage_b.append(opening_b(cam))
        rep["frames"].append(("B", round(t, 4))); rep["cover"].append(round(cc, 3)); rep["plate"].append(round(pc, 4))
        if write: write(fr, {"shot": "B", "t": t, "cover": cc, "plate": pc})
        if k <= 2: keep.append(fr)
        k += 1
    st.ctx.release()
    # ---- checks
    pcs = np.array(rep["plate"])
    pa, pb = pcs[ci + 1 - plate_frames:ci + 1], pcs[ci + 1:ci + 1 + plate_frames]
    rep.update(plate_a=pa.round(4).tolist(), plate_b=pb.round(4).tolist())
    rule(len(pb) == plate_frames and pa.min() >= plate_thr and pb.min() >= plate_thr,
         f"the plate must fill >= {plate_thr:.1%} of the last {plate_frames} A and first {plate_frames} B frames (A {pa.round(4).tolist()}, B {pb.round(4).tolist()})")
    if len(keep) >= 5:
        a2, a1, a0, b0, b1 = keep[:5]                                             # A[-3], A[-2], A[-1], B[1], B[2]
        cut_d, nb, nb1, nbb, gd = (_frame_diff(a0, b0), _frame_diff(a0, ghost), _frame_diff(a1, a0), _frame_diff(b0, b1),
                                   _frame_diff(ghost, b0))
        rep.update(cut_diff=round(cut_d[0], 3), cut_diff_p99=round(cut_d[1], 3), nb_diff=round(nb[0], 3), nb_diff_p99=round(nb[1], 3),
                   nb_diff_prev=round(nb1[0], 3), nb_diff_prev_p99=round(nb1[1], 3), nb_diff_b=round(nbb[0], 3), nb_diff_b_p99=round(nbb[1], 3),
                   ghost_diff=round(gd[0], 3), ghost_diff_p99=round(gd[1], 3))
        log(f"[transition] frame difference (mean / p99 of 8x8 blocks, 0..255): cut A[-1]->B[1] {cut_d[0]:.2f} / {cut_d[1]:.2f}, "
            f"A neighbour A[-1]->A[+1] {nb[0]:.2f} / {nb[1]:.2f} (earlier pair {nb1[0]:.2f} / {nb1[1]:.2f}, B pair {nbb[0]:.2f} / {nbb[1]:.2f}); "
            f"B[1] vs A[+1] (what A would have shown) {gd[0]:.2f} / {gd[1]:.2f}")
        rule(cut_d[0] <= diff_tol * nb[0] + 0.02 and cut_d[1] <= diff_tol * nb[1] + 0.2,
             f"the cut frame changes more than a neighbouring A frame (cut {cut_d[0]:.2f} / {cut_d[1]:.2f} vs {nb[0]:.2f} / {nb[1]:.2f})")
    cov = np.array(rep["cover"]) >= thr
    lo = ci
    while lo > 0 and cov[lo - 1]: lo -= 1
    hi = ci + 1
    while hi < len(cov) and cov[hi]: hi += 1
    rep.update(cover_a=int(ci + 1 - lo), cover_b=int(hi - ci - 1), cover_total=int(hi - lo), cover_span=(int(lo), int(hi - 1)))
    rep["ms_per_frame"] = round((time.perf_counter() - T0) * 1000 / len(cov), 1)
    log(f"[transition] {via}: cut after frame {ci}, covered {rep['cover_a']} (A) + {rep['cover_b']} (B) = {rep['cover_total']} frames")
    rule(bool(cov[ci] and ci + 1 < len(cov) and cov[ci + 1]), "the frames on both sides of the cut must be covered")
    lo_n, hi_n = cover_range
    rule(lo_n <= rep["cover_total"] <= hi_n, f"{rep['cover_total']} covered frames, the rule is {lo_n}..{hi_n}")
    if enter is not None:
        rep["leak_px"], rep["leak_frames"] = leak_n, leak_frames
        log(f"[transition] closed tent from outside: crossing at frame {rep.get('cross_frame')}, cut at frame {ci}; worst leak of the inside "
            f"outside the cloth {leak_n} px (frame {rep.get('leak_worst')}, limit {leak_tol}), {leak_frames} frames over the limit")
        rule(leak_frames == 0, f"the inside shows outside the tent cloth on {leak_frames} approach frames (worst {leak_n} px at frame {rep.get('leak_worst')})")
    rep["fails"] = fails
    if check and fails: raise ValueError("transition: " + "; ".join(fails))
    if sound is not None:
        from .sound import transition_events
        rep["sound_events"] = transition_events(fps, sound["beds"], eyes_a, eyes_b, entry, passage_b,
                                                brush=sound.get("brush", "cloth"), cover_span=rep["cover_span"])
    return rep
