"""Shorten pauses without pops: find gaps (ffmpeg silencedetect), keep `keep` seconds of each gap
(half at each side) and join the two halves with an equal-power crossfade.
Two caps: gaps the model left long (>= long_gap s, i.e. between sentences) keep `keep_long` seconds,
shorter ones (inside sentences) keep `keep`.
usage: python -m paperstage.voice.pauses in.wav out.wav [keep=0.22] [thresh_db=-35] [min_gap=0.25] [keep_long=0.55] [long_gap=0.45]"""
import re
import subprocess
import sys

import numpy as np

from .. import settings


def trim_pauses(x, sr, log, keep=0.22, keep_long=0.55, long_gap=0.45):
    """Apply the pause caps to the gaps in an FFmpeg silencedetect log."""
    starts = [float(v) for v in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(v) for v in re.findall(r"silence_end: ([\d.]+)", log)]
    xf = int(0.025 * sr)
    out, pos = [], 0
    for s, e in zip(starts, ends):
        a, b = int(s * sr), int(e * sr)
        k = keep_long if (e - s) >= long_gap else keep
        if b - a <= int(k * sr) + xf:
            continue
        h = int(k * sr / 2)
        left_end, right_start = a + h, b - h
        out.append(x[pos:left_end - xf])
        t = np.linspace(0, np.pi / 2, xf)
        if x.ndim > 1:
            t = t[:, None]
        out.append(x[left_end - xf:left_end] * np.cos(t) + x[right_start:right_start + xf] * np.sin(t))
        pos = right_start + xf
    out.append(x[pos:])
    return np.concatenate(out), len(starts)


def main():
    import soundfile as sf

    src, dst = sys.argv[1], sys.argv[2]
    keep = float(sys.argv[3]) if len(sys.argv) > 3 else 0.22
    th = sys.argv[4] if len(sys.argv) > 4 else "-35"
    mg = sys.argv[5] if len(sys.argv) > 5 else "0.25"
    keep_long = float(sys.argv[6]) if len(sys.argv) > 6 else 0.55
    long_gap = float(sys.argv[7]) if len(sys.argv) > 7 else 0.45
    log = subprocess.run(
        [settings.ffmpeg(), "-i", src, "-af", f"silencedetect=n={th}dB:d={mg}", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    x, sr = sf.read(src, dtype="float32")
    y, gaps = trim_pauses(x, sr, log, keep, keep_long, long_gap)
    sf.write(dst, y, sr)
    print(f"{len(x)/sr:.2f}s -> {len(y)/sr:.2f}s, {gaps} gaps")


if __name__ == "__main__":
    main()
