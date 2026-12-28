"""Checks on a finished video, and on a layout before it is rendered.

    python -m paperstage.checks out.mp4                  # exits 1 if something is wrong

A person still has to look at the frames; this finds what is easy to miss while looking: a black frame, one wrong frame
between two good ones, a picture that stands still, letters past the edge, a title under the captions, sound that is
too quiet, too loud or shorter than the picture.
"""
import argparse
import re
import sys

import cv2
import numpy as np

from . import film

WIDTH = 270                          # videos are checked at this width
DARK, FLAT = 6.0, 2.0                # mean and spread (0..255) below which a frame counts as empty
STILL_S, STILL = 4.0, 0.35           # s; mean change per second below which the picture stands still
FLASH = 18.0                         # mean difference of one frame to both neighbours


# ---------------------------------------------------------------- frames
def empty(frame):
    """Why a frame shows nothing, or None."""
    if frame.mean() < DARK: return "black"
    if frame.std() < FLAT: return "one flat colour"
    return None


def look(frames, fps=30):
    """Problems in a sequence of frames: [(frame number, text)]."""
    found, before, second, since = [], [], [], 0
    n = 0
    for n, frame in enumerate(frames, 1):
        f = n - 1; why = empty(frame)
        if why: found.append((f, f"empty frame ({why})"))
        soft = cv2.GaussianBlur(frame, (0, 0), 2.5).astype(np.float32)               # film grain is not movement
        before = (before + [soft])[-3:]
        if len(before) == 3:
            a, b, c = before; step = min(np.abs(b - a).mean(), np.abs(b - c).mean())
            if step > FLASH and np.abs(c - a).mean() < step / 3: found.append((f - 1, "one frame differs from both neighbours"))
        if f % fps == 0:
            if second and np.abs(soft - second[-1]).mean() >= STILL:
                if f - fps - since >= STILL_S * fps: found.append((since, f"picture stands still until frame {f - fps}"))
                since = f
            second = [soft]
    if n and (n - 1) - since >= STILL_S * fps and since + fps < n: found.append((since, "picture stands still to the end"))
    if not n: found.append((0, "no frames"))
    return sorted(found)


def hanging_edges(frame, top, bottom, background, share=0.30):
    """Straight bright edges between rows top and bottom with plain background right below and something else right
    above: the foot of a cut-out that hangs in the air. Returns [(row, length px)]."""
    h, w = frame.shape[:2]; top, bottom = max(0, int(top)), min(h, int(bottom))
    bright = (frame[top:bottom].min(2) > 190).astype(np.uint8)
    if not bright.size: return []
    bright = cv2.dilate(bright, np.ones((3, 1), np.uint8)); plain = lambda part: (np.abs(part.reshape(-1, 3).astype(np.float32) - background).max(1) < 22).mean()
    out = []
    for y, row in enumerate(bright, top):
        turns = np.flatnonzero(np.diff(np.r_[0, row, 0])); runs = turns[1::2] - turns[::2]
        if not len(runs) or runs.max() < share * w: continue
        k = int(runs.argmax()); x0, x1 = turns[2 * k], turns[2 * k + 1]
        below, above = frame[y + 8:y + 18, x0:x1], frame[max(0, y - 22):max(0, y - 10), x0:x1]
        if below.size and above.size and plain(below) > 0.6 and plain(above) < 0.4: out.append((y, int(runs[k])))
    return out


# ---------------------------------------------------------------- layout
def outside(box, size, margin=0.03):
    """Is a box (x0, y0, x1, y1) nearer than `margin` (share of the width) to the frame's edge, or past it?"""
    m = margin * size[0]
    return box[0] < m or box[1] < m or box[2] > size[0] - m or box[3] > size[1] - m


def overlap(a, b):
    """Shared area of two boxes, px."""
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def layout(boxes, size, margin=0.03):
    """Problems in {name: box} for things that are on screen together (overlay.Title and Sticker have a .box)."""
    names = list(boxes)
    out = [f"{n} is too close to the edge or past it" for n in names if outside(boxes[n], size, margin)]
    return out + [f"{a} and {b} overlap" for i, a in enumerate(names) for b in names[i + 1:] if overlap(boxes[a], boxes[b]) > 0]


# ---------------------------------------------------------------- file
def video(path, loudness=None):
    """All checks on a file: (problems, facts). loudness: the wanted LUFS; without it the target that film.make wrote
    into the file, and for other files -14."""
    import av
    from .sound import TARGET_I, TARGET_NOTE, measure
    with av.open(str(path)) as source:
        own = re.search(re.escape(TARGET_NOTE) + r" (-?[\d.]+) LUFS", source.metadata.get("comment", ""))
        wanted, why = (loudness, "as asked") if loudness is not None else (float(own[1]), "the film's own target") if own else (TARGET_I, "the default")
        track = source.streams.video[0]; fps = round(float(track.average_rate)); size = (track.codec_context.width, track.codec_context.height)
        length = float(track.duration * track.time_base) if track.duration else 0.0
        heard = float(source.streams.audio[0].duration * source.streams.audio[0].time_base) if source.streams.audio else None
    problems = [f"frame {f}: {what}" for f, what in look(film.read_frames(path, WIDTH), fps)]
    facts = dict(size=size, fps=fps, seconds=round(length, 2))
    if heard is None: problems.append("no sound track")
    else:
        lufs, peak = measure(path); facts.update(lufs=lufs, wanted_lufs=wanted, true_peak=peak)
        if abs(heard - length) > 0.1: problems.append(f"sound runs {heard:.2f} s, picture {length:.2f} s")
        if abs(lufs - wanted) > 1.5: problems.append(f"loudness {lufs} LUFS, wanted {wanted:g} ({why})")
        if peak >= -1.0: problems.append(f"true peak {peak} dBTP, wanted below -1")
    return problems, facts


def main():
    ap = argparse.ArgumentParser(description="Look for empty, frozen or single wrong frames and for sound out of range.")
    ap.add_argument("video", nargs="+"); ap.add_argument("--lufs", type=float, help="wanted loudness (default: the target the film was made with, for other files -14)")
    a = ap.parse_args(); bad = 0
    for path in a.video:
        problems, facts = video(path, a.lufs); bad += bool(problems)
        print(f"{path}: {'ok' if not problems else str(len(problems)) + ' problem(s)'} {facts}")
        for p in problems: print("  " + p)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
