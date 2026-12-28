"""Recorded foley in pools, varied per hit so that repeats are not heard.

The recordings are not part of the package: see SOUNDS.md, and point PAPERSTAGE_SOUNDS at the folder that holds them.
One `Picker` serves one video:

  * pick   a recording is never reused while another of its pool is still unused, never twice in a row and
           never within NEAR_S seconds of its last use (where the pool is big enough)
  * vary   pitch +-1-3 semitones (big props lean down, small ones up), gain +-1.5 dB, tilt / high-pass / low-pass,
           start offset, pan and +-12 ms of timing
  * level  every hit is matched to the loudness of the synthesized sound it replaces (`ref`), so the mix levels,
           the duck and the loudness targets stay as they were
"""
from collections import Counter
from functools import lru_cache
import os
from pathlib import Path
import subprocess

import numpy as np

RATE = 48_000
ROOT = Path(os.environ.get("PAPERSTAGE_SOUNDS") or Path.cwd() / "sounds")
EXTS = (".ogg", ".flac", ".wav", ".mp3", ".oga", ".opus")
NEAR_S = 6.0
JITTER_S = 0.012

# pool -> (path patterns under ROOT, shortest usable active length in s, longest kept length in s)
POOLS = {
    # prop entries: friction, stretched to the card's travel time
    "friction": (("slide/cardShove*", "slide/cardSlide[347]*", "paper/bookFlip2*", "paper/cardTakeOut*",
                  "paper/cardOpenPackage2*", "paper/wz-*"), 0.07, 2.0),
    # a card coming to rest: a slap on top, a body below
    "card": (("settle/*", "touch/*", "slide/cardSlide[12568]*"), 0.0, 0.35),
    "body": (("soft/*", "tap/*"), 0.0, 0.25),
    "big_card": (("book/*", "settle/cardPlace*", "slide/cardSlide[1256]*"), 0.0, 0.35),
    "big_body": (("soft/*", "heavy/impactSoft_heavy*", "plank/impactWood_medium*"), 0.0, 0.4),
    # scene changes
    "paper": (("paper/*", "slide/cardShove*"), 0.0, 0.7),
    "cloth": (("cloth/cloth[1234]*", "cloth/dropLeather*", "cloth/wz-*"), 0.0, 0.7),
    # hits
    "pin_tick": (("click/*", "tick/*"), 0.0, 0.2),
    "pin_knock": (("tap/*", "plank/impactWood_medium*"), 0.0, 0.2),
    "stamp_thump": (("plank/*", "heavy/impactWood_heavy*"), 0.0, 0.4),
    "stamp_slap": (("settle/cardPlace*", "slide/cardShove*", "tap/wz-impact-medium-hard*"), 0.0, 0.2),
    "thud": (("heavy/*",), 0.0, 0.6),
    "thud_low": (("heavy/impactSoft_heavy*", "heavy/wz-*"), 0.0, 0.9),
    "book": (("book/*",), 0.0, 0.5),
    # camera
    "whoosh": (("whoosh/*",), 0.0, 1.4),
    "wind": (("wind/*",), 0.5, 120.0),
}


@lru_cache(maxsize=None)
def load(path):
    """Mono float32 at 48 kHz, peak 1, leading and trailing silence cut."""
    command = [os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-i", str(path),
               "-f", "f32le", "-ac", "1", "-ar", str(RATE), "-"]
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise RuntimeError(f"cannot decode {path}: {result.stderr.decode(errors='replace')}")
    data = np.frombuffer(result.stdout, "<f4")
    peak = float(np.abs(data).max()) if len(data) else 0.0
    if not peak:
        raise RuntimeError(f"silent sound in the pool: {path}")
    first = np.flatnonzero(np.abs(data) > 0.05 * peak)[0]
    last = np.flatnonzero(np.abs(data) > 0.02 * peak)[-1]
    data = (data[max(0, first - RATE // 200):last + RATE // 33] / peak).astype(np.float32)
    data.setflags(write=False)
    return data


@lru_cache(maxsize=None)
def files(pool):
    patterns, shortest, _ = POOLS[pool]
    found = sorted({p for pattern in patterns for p in ROOT.glob(pattern) if p.suffix.lower() in EXTS})
    return tuple(p for p in found if len(load(p)) >= shortest * RATE)


def _windows(data, window):
    """(mean power of every `window`-long stretch, window length in samples)."""
    mono = data.mean(axis=1) if data.ndim == 2 else data
    k = min(len(mono), round(window * RATE))
    power = np.cumsum(np.r_[0.0, mono.astype(np.float64) ** 2])
    return (power[k:] - power[:-k]) / k, k


def level(data, window=0.03):
    """RMS of the loudest `window`, the measure used to match a recording to the sound it replaces."""
    return float(np.sqrt(max(1e-20, _windows(data, window)[0].max())))


def loudest(data, window=0.03):
    """Sample index of the middle of the loudest `window`: the point that is laid on the picture's event."""
    power, k = _windows(data, window)
    return int(np.argmax(power)) + k // 2


def match(data, ref, db=0.0):
    """`data` at the loudness of `ref` (+db); its peak never passes ref's peak by more than 3 dB."""
    gain = level(ref) / level(data) * 10 ** (db / 20)
    limit = np.abs(ref).max() * 10 ** ((3 + max(db, 0)) / 20)
    gain = min(gain, limit / max(1e-9, np.abs(data).max()))
    return (data * gain).astype(np.float32)


def pitch(data, semitones):
    ratio = 2 ** (semitones / 12)
    return np.interp(np.arange(0, len(data) - 1, ratio), np.arange(len(data)), data).astype(np.float32)


def shape(data, highpass, lowpass, tilt_db):
    """Gentle high-pass, low-pass and a tilt around 1 kHz."""
    n = len(data) + 2048
    freq = np.fft.rfftfreq(n, 1 / RATE)
    response = (freq / np.hypot(freq, highpass)) ** 2 * (1 + (freq / lowpass) ** 4) ** -0.5
    response *= 10 ** (tilt_db * np.clip(np.log2(np.maximum(freq, 20) / 1000) / 3, -1, 1) / 20)
    return np.fft.irfft(np.fft.rfft(data, n) * response, n)[:len(data)].astype(np.float32)


def fade(data, head=0.002, tail=0.012):
    data = data.copy()
    for seconds, ramp_end in ((head, False), (tail, True)):
        k = min(len(data) // 2, round(seconds * RATE))
        if k:
            ramp = np.linspace(0, 1, k, dtype=np.float32)
            if ramp_end:
                data[-k:] *= ramp[::-1]
            else:
                data[:k] *= ramp
    return data


def stretch(data, n, rng, grain=0.05):
    """`data` read once from start to end over `n` samples (overlap-add of jittered grains: pitch stays)."""
    size = min(round(grain * RATE), len(data))
    hop = max(1, size // 4)
    window = np.hanning(size + 2)[1:-1].astype(np.float32)
    out, weight = np.zeros(n + size, np.float32), np.zeros(n + size, np.float32)
    room = len(data) - size
    for at in range(0, n, hop):
        read = int(np.clip(at / n * room + rng.integers(-size // 3, size // 3 + 1), 0, room))
        out[at:at + size] += data[read:read + size] * window
        weight[at:at + size] += window
    return (out / np.maximum(weight, 0.3))[:n]


def stereo(data, rng, spread=0.12):
    """A little off centre with a short decorrelated copy, so two hits do not sit on the same spot."""
    pan = rng.uniform(-spread, spread)
    delay = int(rng.integers(5, 25))
    side = np.r_[np.zeros(delay, np.float32), data[:-delay]] if len(data) > delay else np.zeros_like(data)
    return np.stack((data * (1 - pan) + 0.10 * side, data * (1 + pan) - 0.10 * side), axis=1).astype(np.float32)


class Picker:
    """Chooses recordings for one timeline and remembers what was used when."""

    def __init__(self, *seed):
        self.rng = np.random.default_rng(list(seed))
        self.uses = Counter()            # path -> times used
        self.times = {}                  # path -> [timeline seconds]
        self.last = {}                   # pool -> path
        self.log = []                    # (timeline s, pool, file, semitones)

    def available(self, *pools):
        return all(files(pool) for pool in pools)

    def pick(self, pool, at):
        options = list(files(pool))
        if not options:
            raise FileNotFoundError(f"sound pool {pool!r} is empty under {ROOT}")
        if len(options) > 1:
            options = [p for p in options if p != self.last.get(pool)]
        apart = [p for p in options if all(abs(at - t) >= NEAR_S for t in self.times.get(p, ()))]
        options = apart or options
        fewest = min(self.uses[p] for p in options)
        options = [p for p in options if self.uses[p] == fewest]
        chosen = options[int(self.rng.integers(len(options)))]
        self.uses[chosen] += 1
        self.times.setdefault(chosen, []).append(at)
        self.last[pool] = chosen
        return chosen

    def take(self, pool, at, size=0.5, detune=True):
        """One varied mono hit from `pool`. `size` 0..1 is how big the thing on screen is."""
        rng = self.rng
        path = self.pick(pool, at)
        data = load(path)
        longest = POOLS[pool][2]
        offset = int(rng.uniform(0, min(0.008, len(data) / RATE / 10)) * RATE)
        data = data[offset:offset + round(longest * RATE)]
        semitones = 0.0
        if detune:
            semitones = float(rng.uniform(1, 3)) * (1 if rng.random() < 0.75 - 0.5 * size else -1)
            data = pitch(data, semitones)
        data = shape(data, rng.uniform(35, 140), rng.uniform(6500, 16000), rng.uniform(-3, 3))
        self.log.append((round(float(at), 3), pool, f"{path.parent.name}/{path.name}", round(semitones, 2)))
        return fade(data, tail=min(0.03, len(data) / RATE / 4))

    def jitter(self):
        return int(self.rng.uniform(-JITTER_S, JITTER_S) * RATE)

    def gain(self, spread=1.5):
        return float(self.rng.uniform(-spread, spread))

    def brush(self, material, ref, at):
        """A recorded paper / cloth movement at the loudness of the synthesized `ref` brush.
        Returns (stereo sound, samples that come before its loudest point)."""
        data = self.take(material, at)
        peak = loudest(data)
        cut = max(0, peak - round(0.2 * RATE))              # a long lead-in would start well before the cut
        return match(stereo(fade(data[cut:]), self.rng), ref, self.gain()), peak - cut

    def whoosh(self, at, level_db, strength):
        """A recorded fly-by for a camera move. Returns (stereo sound, samples that come before its peak)."""
        data = self.take("whoosh", at, strength)
        data = data * (10 ** ((level_db + self.gain()) / 20) / level(data))
        return stereo(data.astype(np.float32), self.rng, spread=0.25), loudest(data)

    def gust(self, n, at):
        """`n` samples of stereo wind from a random place in one of the long recordings, at unit RMS."""
        rng = self.rng
        path = self.pick("wind", at)
        data = load(path)
        semitones = float(rng.uniform(1, 3) * rng.choice((-1, 1)))
        need = int(n * 2 ** (semitones / 12)) + 2
        start = int(rng.integers(max(1, len(data) - need)))
        data = pitch(np.resize(data[start:start + need], need), semitones)
        data = shape(np.resize(data, n), rng.uniform(70, 130), rng.uniform(4000, 9000), rng.uniform(-2, 2))
        other = np.roll(data, int(rng.uniform(0.2, 0.5) * RATE))          # a second, later copy widens the image
        out = np.stack((data + 0.35 * other, data - 0.35 * other), axis=1).astype(np.float32)
        self.log.append((round(float(at), 3), "wind", f"{path.parent.name}/{path.name}", round(semitones, 2)))
        return out / max(1e-9, float(np.sqrt(np.mean(out ** 2))))

    def layered(self, at, size, *layers):
        """Sum of one hit from each (pool, dB relative to the first, delay s)."""
        parts = []
        for pool, db, delay in layers:
            data = self.take(pool, at, size)
            if parts:
                data = data * (level(parts[0][0]) / level(data) * 10 ** ((db + self.gain()) / 20))
            parts.append((data.astype(np.float32), round(max(0.0, delay) * RATE)))
        out = np.zeros(max(len(d) + a for d, a in parts), np.float32)
        for data, start in parts:
            out[start:start + len(data)] += data
        return out

    def hit(self, kind, ref, at, size=0.5, duration=0.0):
        """Stereo recording(s) for one foley event, at the loudness of the synthesized `ref` it replaces."""
        rng = self.rng
        big = size > 0.55
        if kind == "slide":
            n = max(1, round(duration * RATE))
            p = (np.arange(n) + 0.5) / n
            source = self.take("friction", at, size)
            data = stretch(source, n, rng) * (4 * p * (1 - p)) ** rng.uniform(0.65, 0.95)
        elif kind == "settle":
            data = self.layered(at, size, ("big_card" if big else "card", 0, 0),
                                ("big_body" if big else "body", -5 + 6 * (size - 0.5), rng.uniform(0, 0.012)))
        elif kind == "pin":
            data = self.layered(at, size, ("pin_knock", 0, 0), ("pin_tick", -6, rng.uniform(0, 0.008)))
        elif kind == "stamp":
            data = self.layered(at, size, ("stamp_thump", 0, 0), ("stamp_slap", -7, rng.uniform(0.002, 0.018)))
        elif kind == "thud":
            data = self.layered(at, 0.9, ("thud", 0, 0), ("thud_low", -3, rng.uniform(0, 0.015)))
        elif kind == "book":
            data = self.layered(at, 0.8, ("book", 0, 0), ("big_body", -4, rng.uniform(0, 0.015)))
        else:
            raise ValueError(f"no sound pool for {kind}")
        trim = self.gain() if kind in ("slide", "stamp", "thud", "book") else self.gain() + 5 * (size - 0.5)
        return match(stereo(fade(data.astype(np.float32)), rng), ref, trim)
