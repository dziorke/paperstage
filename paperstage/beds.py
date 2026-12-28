"""Build a full-timeline ambience bed per set from layered field recordings.

Short layers wrap under a four-second equal-power crossfade, at independent
offsets and periods. Slow gain changes and sparse details vary the combined bed.
The set and timeline length seed the render. The recordings are not part of the package: SOUNDS.md
lists them with sources and licences; the setting `sounds` names the folder that holds them (settings.py).
"""
from functools import lru_cache
import subprocess
import zlib

import numpy as np

from . import settings

RATE = 48_000
BED_LEVELS = {
    "snow_slope_night": -37,
    "tent_interior_night": -41,
    "forest_edge_night": -40,
    "investigator_desk": -44,
    "snow_ravine": -40,
    "taiga_valley_day": -42,
    "search_day": -41,
    "ravine_day": -42,
    "city_street_night": -43,
    "office_newsroom": -46,
    "interior_house_night": -46,
    "sea_coast": -40,
}

# key -> (file in the sounds folder, clean region [a, b] in seconds)
SOURCES = {
    "cornfield": ("amb/s1097_wind_cornfield/s1097_wind_cornfield.mp3", 2, 202),
    "forest": ("amb/s0904_wind_in_trees/s0904_wind_in_trees.ogg", 42, 138),       # birds outside this region
    "squeaks": ("amb/s1051_wind_tree_squeaks/s1051_wind_tree_squeaks.ogg", 1, 151),
    "storm_trees": ("amb/s1450_strong_wind_trees/s1450_strong_wind_trees.ogg", 1, 117),
    "village": ("amb/s0625_wind_village/s0625_wind_village.ogg", 1, 89),
    "tent_old": ("amb/fs527434_windy_tent/fs527434_windy_tent.ogg", 1, 85),
    "tent_wind": ("amb/fs779150_wind_in_tent/fs779150_wind_in_tent.ogg", 10, 195),   # much louder after 195 s
    "from_inside": ("amb/s1714_wind_from_inside/s1714_wind_from_inside.ogg", 1, 88),  # a click at 91 s
    "house": ("amb/s2458_house_atmosphere/s2458_house_atmosphere.ogg", 1, 105),
    "stream": ("amb/s2754_mountain_stream/s2754_mountain_stream.ogg", 2, 320),
    "brook": ("amb/s0823_small_stream/s0823_small_stream.ogg", 1, 95),
    "flag": ("amb/s1632_flag_in_wind/s1632_flag_in_wind.ogg", 2, 121),
    "crow_pair": ("amb/s0956_crows/s0956_crows.ogg", 0, 4.3),
    "crow": ("amb/s3464_carrion_crow/s3464_carrion_crow.ogg", 0, 7.2),
    "steps": ("amb/s2890_snow_steps/s2890_snow_steps.ogg", 1, 54),
}

# set -> layers: (source or chain of sources, dB relative to the first layer, high-pass Hz, low-pass Hz)
# Source chains extend a layer's wrap period by crossfading between recordings.
LAYERS = {
    "tent_interior_night": ((("tent_wind", "tent_old"), 0, 50, 7000), ("from_inside", -6, 25, 1200)),
    "forest_edge_night": ((("forest", "squeaks"), 0, 90, 8000), ("storm_trees", -7, 60, 2500)),
    "snow_ravine": (("stream", 0, 70, 1800), ("brook", -7, 150, 2600), ("from_inside", -5, 25, 600)),
    "taiga_valley_day": ((("forest", "village", "squeaks"), 0, 180, 7000), ("from_inside", -9, 30, 900)),
    # the house recording's 400-900 Hz band switches on and off in the source, hence the low cut-off
    "investigator_desk": ((("from_inside", "house", "village"), 0, 35, 450),),
    "ravine_day": (("stream", 0, 90, 5000), ("brook", -5, 180, 6000), ("village", -5, 100, 2500)),
    "snow_slope_night": ((("cornfield", "village"), 0, 110, 5000),
                         ("from_inside", -2, 30, 2000), ("storm_trees", -11, 120, 900)),
    "search_day": ((("cornfield", "village"), 0, 200, 6000),
                   ("from_inside", -5, 40, 2500), ("storm_trees", -11, 200, 1500)),
    "city_street_night": ((("village", "cornfield"), 0, 80, 1300), ("from_inside", -8, 35, 550)),
    "office_newsroom": ((("house", "from_inside"), 0, 40, 425),
                        ("house", -12, 280, 700)),
    "interior_house_night": (("house", 0, 45, 600), (("from_inside", "village"), -10, 30, 370)),
    "sea_coast": ((("stream", "brook"), 0, 80, 1400), (("cornfield", "village"), -5, 45, 2800)),
}

# set -> details: (kind, mean gap s, peak 100 ms window in dB relative to the bed, low-pass Hz)
DETAILS = {
    "snow_slope_night": (("gust", 34, 3.0, 2500),),
    "tent_interior_night": (("flap", 19, 4.0, 4500),),
    "taiga_valley_day": (("crow", 24, 3.0, 3200),),
    "search_day": (("steps", 21, 3.0, 3200), ("crow", 33, 2.0, 2800)),
    "ravine_day": (("crow", 38, 2.0, 2800), ("steps", 40, 0.0, 2500)),
    "forest_edge_night": (("wood_flex", 30, 1.0, 2200), ("gust_trees", 36, 3.0, 3500)),
    "snow_ravine": (("wood_flex", 55, -1.0, 1200),),
    "investigator_desk": (("wood_flex", 45, -2.0, 1300),),
    "city_street_night": (("gust", 33, -2.0, 1100),),
    "interior_house_night": (("wood_flex", 36, -3.0, 1350),),
    "sea_coast": (("gust", 24, 0.0, 2100),),
}

# the recordings a detail is cut from
DETAIL_SOURCES = {"gust": ["village"], "gust_trees": ["storm_trees"], "flap": ["flag"], "steps": ["steps"],
                  "wood_flex": ["squeaks"], "crow": ["crow", "crow_pair"]}

# birds in the source, taken out wherever it plays (several of these beds are at night)
CLEAN = {
    "village": ["bandreject=f=3600:width_type=h:w=900"] * 2 + ["bandreject=f=7200:width_type=h:w=1200"] * 2,
    "forest": ["lowpass=f=3200:poles=2"] * 3,
}

XFADE = 4.0                 # s, a layer wrapping round
STEP_LIMIT = 1.8            # dB between neighbouring 100 ms windows of a bed (the step check allows 3)

@lru_cache(maxsize=12)
def _load(key, high=None, low=None):
    """The source's clean region as stereo float32 at 48 kHz, band-limited."""
    path, a, b = SOURCES[key]
    filters = ([f"highpass=f={high}:poles=2"] if high else []) + ([f"lowpass=f={low}:poles=2"] if low else [])
    filters += CLEAN.get(key, [])
    if not (settings.sounds() / path).is_file():
        raise settings.no_recording(path)
    command = [settings.ffmpeg(), "-v", "error", "-i", str(settings.sounds() / path), "-vn"]
    if filters:
        command += ["-af", ",".join(filters)]
    command += ["-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"cannot decode {path}: {result.stderr.decode(errors='replace')}")
    data = np.frombuffer(result.stdout, "<f4").reshape(-1, 2)
    data = data[round(a * RATE):None if b is None else round(b * RATE)].copy()
    if np.array_equal(data[:RATE, 0], data[:RATE, 1]) and key not in ("crow", "crow_pair", "steps") and b is not None:
        data = _widen(data[:, 0], zlib.crc32(key.encode()))
    return data


def _widen(mono, seed):
    """Mono wind to a narrow stereo: each side is the signal plus its own few quiet, very short reflections."""
    rng = np.random.default_rng(seed)
    sides = []
    for _ in range(2):
        side = mono.copy()
        for delay, gain in zip(rng.integers(round(0.003 * RATE), round(0.022 * RATE), 6), rng.uniform(-0.45, 0.45, 6)):
            side[delay:] += np.float32(gain) * mono[:-delay]
        sides.append(side)
    return np.stack(sides, axis=1)


def _wrapped(data, n, offset):
    """n samples of `data` from `offset`, wrapping with an equal-power crossfade; also returns the period in samples."""
    x = min(round(XFADE * RATE), len(data) // 4)
    period = len(data) - x
    loop = data[:period].copy()
    u = (np.arange(x, dtype=np.float32) / x)[:, None]
    loop[:x] = data[:x] * np.sin(u * np.pi / 2) + data[period:] * np.cos(u * np.pi / 2)
    return loop[(offset + np.arange(n)) % period], period


def _level(data, strength=0.7):
    """Pull a layer's slow level (3 s) toward its own median, so a lull or a surge never takes the bed with it."""
    hop = RATE // 2
    m = max(1, len(data) // hop)
    power = np.mean(data[:m * hop].reshape(m, hop, 2).astype(np.float64) ** 2, axis=(1, 2)) if len(data) >= hop else np.ones(1)
    power = np.convolve(np.pad(power, 3, mode="edge"), np.ones(7) / 7, mode="same")[3:-3]
    db = 10 * np.log10(power + 1e-12)
    gain = np.clip((np.median(db) - db) * strength, -10, 9)
    at = (np.arange(len(gain)) + 0.5) * hop
    data *= (10 ** (np.interp(np.arange(len(data)), at, gain) / 20)).astype(np.float32)[:, None]
    data /= np.float32(np.sqrt(np.mean(data.astype(np.float64) ** 2)) + 1e-12)
    return data


def _chain(keys, high, low):
    """The sources one after another, each levelled, joined by equal-power crossfades; also returns where the joins start."""
    out, joints = None, []
    for key in keys:
        part = _level(_load(key, high, low).copy())
        if out is None:
            out = part
            continue
        x = min(round(XFADE * RATE), len(out) // 4, len(part) // 4)
        u = (np.arange(x, dtype=np.float32) / x)[:, None]
        joint = out[-x:] * np.cos(u * np.pi / 2) + part[:x] * np.sin(u * np.pi / 2)
        joints.append(len(out) - x)
        out = np.concatenate((out[:-x], joint, part[x:]))
    return out, joints


def _drift(n, rng, depth=2.0):
    """A slow random gain curve: a new level within +-depth dB every 7 to 17 s, cosine between them."""
    times, levels = [0.0], [rng.uniform(-depth, depth)]
    while times[-1] < n / RATE:
        times.append(times[-1] + rng.uniform(7, 17))
        levels.append(rng.uniform(-depth, depth))
    t = np.arange(0, n, RATE // 100) / RATE
    i = np.clip(np.searchsorted(times, t, side="right") - 1, 0, len(times) - 2)
    u = (t - np.take(times, i)) / np.diff(times)[i]
    db = np.take(levels, i) + np.diff(levels)[i] * (0.5 - 0.5 * np.cos(np.pi * u))
    return (10 ** (np.interp(np.arange(n), t * RATE, db) / 20)).astype(np.float32)[:, None]


def _limit_steps(bed, limit=STEP_LIMIT, floor=-120.0):
    """Attenuate just enough that neighbouring 100 ms windows never differ by more than `limit` dB. Windows quieter than
    `floor` dB count as being at it, so the silent end of a fade does not drag the rest down."""
    k = RATE // 10
    m = len(bed) // k
    if m < 2:
        return bed
    for _ in range(3):
        db = 10 * np.log10(np.mean(bed[:m * k].reshape(m, k, 2).astype(np.float64) ** 2, axis=(1, 2)) + 1e-12)
        db = np.maximum(db, floor)
        target = db.copy()
        for i in range(1, m):
            target[i] = min(target[i], target[i - 1] + limit)
        for i in range(m - 2, -1, -1):
            target[i] = min(target[i], target[i + 1] + limit)
        if np.all(db - target < 0.2):
            break
        at = (np.arange(m) + 0.5) * k
        bed *= (10 ** (np.interp(np.arange(len(bed)), at, target - db) / 20)).astype(np.float32)[:, None]
    return bed


def smooth_changes(bed, fps, events):
    """A step limit across every change of set, on the finished bed stem (in place). Two beds can meet at different
    points of their drift; a fade to or from silence is already steep at its quiet end, and a recording's own variation
    on top of that would cross the step check's 3 dB."""
    k = RATE // 10
    changes = sorted((e for e in events if e["type"] == "bed"), key=lambda e: e["frame"])
    last = changes[0]["set"] if changes else None
    for event in changes[1:]:
        if event["set"] != last:
            before, after = event.get("fade", (0.25, 0.25))
            at = event["frame"] / fps
            start = max(0, round((at - before - 1.5) * RATE)) // k * k
            silent = last is None or event["set"] is None
            _limit_steps(bed[start:round((at + after + 1.5) * RATE)], *((2.6, -52.0) if silent else ()))
        last = event["set"]


def _envelope(data, rise, fall):
    """Raised-cosine fade in over `rise` s and out over `fall` s."""
    data = data.copy()
    a, b = min(len(data) // 2, round(rise * RATE)), min(len(data) // 2, round(fall * RATE))
    data[:a] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a, dtype=np.float32)))[:, None]
    data[len(data) - b:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, b, dtype=np.float32)))[:, None]
    return data


def _detail(kind, low, rng):
    """One detail as a stereo clip."""
    def cut(key, seconds, high=None):
        data = _load(key, high, low)
        length = min(len(data), round(seconds * RATE))
        at = int(rng.integers(0, len(data) - length + 1))
        return data[at:at + length]

    if kind == "gust":
        return _envelope(cut("village", rng.uniform(7, 11), 120), 3.0, 4.0)
    if kind == "gust_trees":
        return _envelope(cut("storm_trees", rng.uniform(7, 11), 90), 3.0, 4.0)
    if kind == "flap":
        return _envelope(cut("flag", rng.uniform(1.6, 3.5), 90), 0.4, 0.9)
    if kind == "steps":
        return _envelope(cut("steps", rng.uniform(2.6, 4.8), 100), 0.8, 1.0)
    if kind == "wood_flex":
        return _envelope(cut("squeaks", rng.uniform(1.2, 2.4), 110), 0.25, 0.6)
    if kind == "crow":
        data = _load(("crow", "crow_pair")[int(rng.integers(0, 2))], 250, low)
        return _envelope(data[:round(rng.uniform(2.2, 4.3) * RATE)], 0.05, 0.6)
    raise ValueError(f"unknown detail: {kind}")


def missing(set_name):
    """The recordings an ambience needs that are not in the sounds folder."""
    if set_name not in LAYERS:
        raise ValueError(f"there is no ambience {set_name!r}; there are {', '.join(LAYERS)}")
    need = [k for keys, *_ in LAYERS[set_name] for k in ((keys,) if isinstance(keys, str) else keys)]
    for kind, *_ in DETAILS.get(set_name, ()):
        need += DETAIL_SOURCES[kind]
    return [SOURCES[k][0] for k in dict.fromkeys(need) if not (settings.sounds() / SOURCES[k][0]).is_file()]


class BedRender:
    """Recorded beds and detail positions for one video timeline."""

    def __init__(self, frames, fps, events):
        self.n = round(frames * RATE / fps)
        self.log = []
        self.periods = {}
        self._beds = {}
        self._active = {}
        self._layers = LAYERS
        self._details = DETAILS
        changes = [event for event in events if event["type"] == "bed"]
        changes = list({event["frame"]: event for event in changes}.values())
        last, start = None, 0.0
        for event in sorted(changes, key=lambda event: event["frame"]):
            if event["set"] != last:
                if last is not None:
                    self._active.setdefault(last, []).append((start, event["frame"] / fps))
                last, start = event["set"], event["frame"] / fps
        if last is not None:
            self._active.setdefault(last, []).append((start, frames / fps))

    def _add_details(self, bed, set_name, db, rng):
        for kind, gap, over, low in self._details.get(set_name, ()):
            t = rng.uniform(2, gap * 0.6)
            for start, end in self._active.get(set_name, ()):
                t = max(t, start + 1.5) if t < end else t
                while start <= t < end - 4:
                    clip = _detail(kind, low, rng)
                    if t + len(clip) / RATE > end:
                        break
                    k = RATE // 10
                    m = max(1, len(clip) // k)
                    peak = max(float(np.sqrt(np.mean(clip[i * k:(i + 1) * k].astype(np.float64) ** 2))) for i in range(m))
                    gain = 10 ** ((db + over + rng.uniform(-2, 1)) / 20) / (peak + 1e-9)
                    pan = rng.uniform(0.55, 1.0, 2) if kind in ("crow", "steps", "wood_flex") else np.ones(2)
                    i = round(t * RATE)
                    j = min(len(bed), i + len(clip))
                    bed[i:j] += clip[:j - i] * np.float32(gain) * (pan / pan.max()).astype(np.float32)
                    self.log.append((round(float(t), 2), set_name, kind, round((j - i) / RATE, 2)))
                    t += len(clip) / RATE + rng.uniform(0.6 * gap, 1.4 * gap)
                if t < end:                                   # no room left in this stretch: wait for the next one
                    t = end + 1.5

    def ambience(self, set_name):
        """Return a read-only stereo float32 bed as long as the video."""
        if set_name not in self._beds:
            bed = self._build(set_name)
            bed.setflags(write=False)
            self._beds[set_name] = bed
        return self._beds[set_name]

    def _build(self, set_name):
        n = self.n
        rng = np.random.default_rng(zlib.crc32(f"{set_name}:{n}".encode()))
        db = BED_LEVELS[set_name]
        bed = np.zeros((n, 2), np.float32)
        if not n:
            return bed
        for keys, rel, high, low in self._layers[set_name]:
            keys = (keys,) if isinstance(keys, str) else keys
            data, joints = _chain(keys, high, low)
            offset = int(rng.integers(0, len(data)))
            layer, period = _wrapped(data, n, offset)
            self.periods[(set_name, "+".join(keys))] = (period / RATE, [((at - offset) % period) / RATE for at in [0] + joints])
            bed += _level(layer) * _drift(n, rng) * np.float32(10 ** (rel / 20))
        bed *= np.float32(10 ** (db / 20) / (np.sqrt(np.mean(bed.astype(np.float64) ** 2)) + 1e-12))
        _limit_steps(bed)
        self._add_details(bed, set_name, db, rng)
        return bed
