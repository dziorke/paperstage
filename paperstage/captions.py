"""Captions for people who watch without sound: two to four words at a time, the spoken one in yellow.

    python -m paperstage.captions script.txt timing.json captions.ass [--size 1080x1920] [--y 1180] [--letters 86]

The script gives the words as they are written, words.py's timing.json gives one time per word. The result is an ASS
subtitle file; film.Encoder burns it into the picture, `burn` puts it on a finished video.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from . import settings
from .lettering import FONT_DIR, FONTS

SPOKEN, OTHER = (242, 216, 43), (255, 255, 255)
HOLD = 0.8                           # s the last word stays
# without this, ffmpeg writes the old TV colours without saying so, and players show an HD video slightly off
HD_COLOUR = ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
             "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709")

HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
YCbCr Matrix: None

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Anton,{size:.0f},&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,0,0,0,0,100,100,1,0,1,{outline:.1f},{shadow:.1f},5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _clock(t):
    cs = round(max(0.0, t) * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _colour(rgb):
    return r"{\c&H%02X%02X%02X&}" % tuple(reversed(rgb))


def groups(tokens, longest=4):
    """Word numbers in groups of two to four; a group ends at punctuation, and always at the end of a sentence. A sentence
    does not leave its last word alone: five words become three and two."""
    ends = [bool(re.search(r"[.?!][\"'\u201d\u2019)]*$", t)) for t in tokens]
    if ends: ends[-1] = True
    out, group = [], []
    for i, token in enumerate(tokens):
        group.append(i)
        full = len(group) >= longest or (len(group) == longest - 1 >= 2 and ends[i:i + 3] == [False, False, True])
        if full or ends[i] or (len(group) >= 2 and re.search(r"[,:;]$", token)):
            out.append(group); group = []
    return out + [group] if group else out


def ass(tokens, times, size=(1080, 1920), y=None, letters=None, hold=HOLD, counts=None):
    """The subtitle file as text. tokens: words as shown; times: their starts in s on the video's clock.
    y: middle of the line, px; letters: font size, px. Defaults sit below the middle of the frame. counts: how many words
    are shown together, e.g. [3, 2, 4]; by default two to four, by the punctuation."""
    if len(tokens) != len(times): raise ValueError(f"{len(tokens)} words but {len(times)} times: run paperstage.words again")
    w, h = size; short = min(w, h)
    y = round(h * (0.615 if h > w else 0.86)) if y is None else y
    letters = short * 0.080 if letters is None else letters
    out = [HEAD.format(w=w, h=h, size=letters, outline=letters * 0.08, shadow=letters * 0.035)]
    if counts is None: blocks = groups(tokens)
    else:
        if sum(counts) != len(tokens) or min(counts, default=1) < 1: raise ValueError(f"counts {list(counts)} make {sum(counts)} words, there are {len(tokens)}")
        ends = [sum(counts[:k + 1]) for k in range(len(counts))]; blocks = [list(range(b - n, b)) for b, n in zip(ends, counts)]
    for n, block in enumerate(blocks):
        last = times[block[-1]] + hold
        until = min(last, times[blocks[n + 1][0]]) if n + 1 < len(blocks) else last
        for k, i in enumerate(block):
            a, b = times[i], times[block[k + 1]] if k + 1 < len(block) else until
            if round(b * 100) <= round(a * 100): continue
            shown = " ".join(_colour(SPOKEN if j == i else OTHER) + re.sub(r"[{}\\]", "", tokens[j]).upper() for j in block)
            out.append(f"Dialogue: 0,{_clock(a)},{_clock(b)},Cap,,0,0,0,,{{\\pos({w // 2},{y})}}{shown}\n")
    return "".join(out)


def excerpt(script, timing, first=0, last=None):
    """Tokens and times (s, counted from the recording's start) of script lines first..last (from 0, last included)."""
    lines = [line.split() for line in script.splitlines() if line.strip()]
    tokens = [(n, w) for n, line in enumerate(lines) for w in line]
    if len(tokens) != len(timing["words"]):
        raise ValueError(f"the script has {len(tokens)} words, the timing {len(timing['words'])}: run paperstage.words again")
    last = len(lines) - 1 if last is None else last
    kept = [(w, e["t"]) for (n, w), e in zip(tokens, timing["words"]) if first <= n <= last]
    return [w for w, _ in kept], [t for _, t in kept]


def prepare(text, folder):
    """Put the subtitles and their font into `folder`; returns the ffmpeg filter to use with cwd=folder (relative
    names keep Windows drive letters out of the filter's own syntax)."""
    folder = Path(folder); (folder / "font").mkdir(exist_ok=True)
    shutil.copy(FONT_DIR / FONTS["anton"], folder / "font" / "Anton.ttf")
    (folder / "captions.ass").write_text(text, encoding="utf-8")
    return "ass=captions.ass:fontsdir=font"


def burn(video, text, output, crf=17):
    """Captions onto a finished video; the sound is copied."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([settings.ffmpeg(), "-v", "error", "-nostdin", "-y", "-i", str(Path(video).resolve()), "-vf", f"format=rgb24,{prepare(text, tmp)},{HD_COLOUR}",
                        "-c:v", "libx264", "-crf", str(crf), "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
                        str(Path(output).resolve())], cwd=tmp, check=True)


def main():
    ap = argparse.ArgumentParser(description="Word-by-word captions from a script and its timing.json.")
    ap.add_argument("script"); ap.add_argument("timing"); ap.add_argument("out", nargs="?", default="captions.ass")
    ap.add_argument("--size", default="1080x1920"); ap.add_argument("--y", type=int); ap.add_argument("--letters", type=float)
    a = ap.parse_args()
    tokens, times = excerpt(Path(a.script).read_text(encoding="utf-8-sig"), json.loads(Path(a.timing).read_text(encoding="utf-8")))
    Path(a.out).write_text(ass(tokens, times, tuple(int(v) for v in a.size.split("x")), a.y, a.letters), encoding="utf-8")
    print(f"{a.out}: {len(tokens)} words")


if __name__ == "__main__":
    main()
