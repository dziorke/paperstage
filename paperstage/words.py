"""When is each word of the script spoken?

    python -m paperstage.words narration.mp3 script.txt timing.json

The script is known, so the recogniser only has to say *where* the words are:

1. **Listen.** PocketSphinx writes down what it hears, with rough times. It mishears names and rare words.
2. **Match.** The heard words are lined up with the script by a scored global alignment (`match`). Stretches
   where several neighbouring words agree are trusted.
3. **Cut.** The recording is cut in pauses that lie inside trusted stretches, so a mistake cannot spread further
   than one piece and a long recording needs no more memory than a short one.
4. **Fit.** In each piece the recogniser is told the exact words and returns their borders in 10 ms steps.

Words missing from the pronouncing dictionary (names, places) get a pronunciation from simple spelling rules
(`sound_out`); pass `sounds={"zorvath": "Z AO R V AE TH"}` to correct one.

The result is one entry per script word (split at spaces), in order: {"w", "t" seconds, "f" frame, "line"}.
"""
import argparse
from dataclasses import dataclass, field
import difflib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from . import settings

RATE = 16_000
STEP = 0.01                       # the recogniser's frame, s
FPS = 30
TRUSTED_RUN = 3                   # neighbouring words that must agree before a pause among them is used as a cut
MIN_PIECE = 6.0                   # s
PAUSE = 0.14                      # s of quiet that counts as a pause


@dataclass
class Word:
    text: str                     # as written, with punctuation
    line: int
    parts: list = field(default_factory=list)      # what is said, in dictionary spelling
    start: float = -1.0
    end: float = -1.0

    @property
    def plain(self):
        return " ".join(self.parts)


# ---------------------------------------------------------------- the script
_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def say_number(n):
    """English words for 0 <= n < 1,000,000 (scripts normally spell numbers out; this catches the stray digit)."""
    if n < 20: return [_ONES[n]]
    if n < 100: return [_TENS[n // 10 - 2]] + ([_ONES[n % 10]] if n % 10 else [])
    if n < 1000: return [_ONES[n // 100], "hundred"] + (say_number(n % 100) if n % 100 else [])
    return say_number(n // 1000) + ["thousand"] + (say_number(n % 1000) if n % 1000 else [])


def spoken_parts(token):
    token = token.lower().replace("\u2019", "'").replace("&", " and ").replace("%", " percent")
    parts = []
    for piece in re.findall(r"[a-z']+|\d[\d,]*", token):
        if piece[0].isdigit():
            digits = piece.replace(",", "")
            parts += say_number(int(digits)) if len(digits) < 7 else [_ONES[int(d)] for d in digits]
        elif piece.strip("'"):
            parts.append(piece.strip("'"))
    return parts


def read_script(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines, [Word(token, i, spoken_parts(token)) for i, line in enumerate(lines) for token in line.split()]


# ---------------------------------------------------------------- pronunciation of unknown words
_SPELLING = [                     # longest first; '^' = at the start, '$' = at the end
    ("^kn", "N"), ("^wr", "R"), ("^ph", "F"), ("^mc", "M AH K"), ("ough$", "OW"), ("tion", "SH AH N"), ("sion", "ZH AH N"),
    ("ture", "CH ER"), ("igh", "AY"), ("eigh", "EY"), ("tch", "CH"), ("sch", "S K"), ("dge", "JH"), ("ch", "CH"), ("sh", "SH"),
    ("th", "TH"), ("ph", "F"), ("ck", "K"), ("qu", "K W"), ("ng", "NG"), ("wh", "W"), ("ee", "IY"), ("ea", "IY"), ("oo", "UW"),
    ("ou", "AW"), ("ow", "OW"), ("oi", "OY"), ("oy", "OY"), ("ai", "EY"), ("ay", "EY"), ("au", "AO"), ("aw", "AO"),
    ("ey$", "IY"), ("ie$", "IY"), ("er", "ER"), ("ir", "ER"), ("ur", "ER"), ("ar", "AA R"), ("or", "AO R"),
    ("le$", "AH L"), ("y$", "IY"), ("e$", ""), ("a", "AE"), ("e", "EH"), ("i", "IH"), ("o", "AA"), ("u", "AH"), ("y", "IH"),
    ("b", "B"), ("c", "K"), ("d", "D"), ("f", "F"), ("g", "G"), ("h", "HH"), ("j", "JH"), ("k", "K"), ("l", "L"), ("m", "M"),
    ("n", "N"), ("p", "P"), ("q", "K"), ("r", "R"), ("s", "S"), ("t", "T"), ("v", "V"), ("w", "W"), ("x", "K S"), ("z", "Z"),
]


def sound_out(word):
    """A rough pronunciation from the spelling. Good enough to find where a known word starts and ends."""
    word = re.sub(r"(.)\1", r"\1", re.sub(r"[^a-z]", "", word.lower()).replace("ee", "E").replace("oo", "O"))
    word = word.replace("E", "ee").replace("O", "oo")
    out, i = [], 0
    while i < len(word):
        for pattern, phones in _SPELLING:
            body = pattern.strip("^$")
            if not word.startswith(body, i): continue
            if pattern[0] == "^" and i: continue
            if pattern[-1] == "$" and i + len(body) != len(word): continue
            out += phones.split(); i += len(body); break
        else:
            i += 1
    return " ".join(out) or "AH"


# ---------------------------------------------------------------- the recogniser
class Ear:
    """PocketSphinx with its bundled English model."""

    def __init__(self, sounds=None):
        from pocketsphinx import Decoder
        self.listen_with = lambda: Decoder(samprate=RATE, loglevel="FATAL")
        # wide beams: the words are certain, only their borders are searched
        self.fitter = Decoder(samprate=RATE, loglevel="FATAL", lm=None, beam=1e-80, wbeam=1e-60, pbeam=1e-80)
        self.sounds = {k.lower(): v for k, v in (sounds or {}).items()}
        self.guessed = {}

    def know(self, word):
        """Make sure the fitter can pronounce `word`."""
        if word in self.sounds:
            self.fitter.add_word(word, self.sounds.pop(word), True)
        elif self.fitter.lookup_word(word) is None:
            phones = self.guess(word)
            self.fitter.add_word(word, phones, True); self.guessed[word] = phones

    def guess(self, word):
        """Pronunciation of an unknown word: a known word with an ending, two known words in one, else by spelling."""
        look = self.fitter.lookup_word
        if word.endswith("'s"):
            stem = look(word[:-2]) or self.guess(word[:-2]); last = stem.split()[-1]
            return stem + (" IH Z" if last in ("S", "Z", "SH", "CH", "JH", "ZH") else " S" if last in ("P", "T", "K", "F", "TH") else " Z")
        if word.endswith("ed") and len(word) > 4:
            stem = look(word[:-2]) or look(word[:-1])
            if stem:
                last = stem.split()[-1]
                return stem + (" IH D" if last in ("T", "D") else " T" if last in ("P", "K", "F", "S", "SH", "CH", "TH") else " D")
        for prefix, phones in (("un", "AH N"), ("re", "R IY"), ("mis", "M IH S"), ("non", "N AA N")):
            rest = look(word[len(prefix):]) if word.startswith(prefix) and len(word) - len(prefix) >= 4 else None
            if rest: return f"{phones} {rest}"
        halves = [(min(i, len(word) - i), look(word[:i]), look(word[i:])) for i in range(3, len(word) - 2)]
        halves = [h for h in halves if h[1] and h[2]]
        if halves:
            _, a, b = max(halves, key=lambda h: h[0]); return f"{a} {b}"
        return sound_out(word)

    @staticmethod
    def _run(decoder, samples):
        decoder.start_utt()
        decoder.process_raw((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes(), full_utt=True)
        decoder.end_utt()
        return [(re.sub(r"\(\d+\)$", "", s.word), s.start_frame * STEP, (s.end_frame + 1) * STEP) for s in decoder.seg() or ()]

    def listen(self, samples):
        return [s for s in self._run(self.listen_with(), samples) if s[0][0] not in "<["]

    def fit(self, samples, parts):
        """[(start, end)] for every part, or None when the audio cannot be read as these words."""
        for p in parts: self.know(p)
        self.fitter.set_align_text(" ".join(parts))
        try:
            found = [s for s in self._run(self.fitter, samples) if s[0][0] not in "<["]
        except RuntimeError:
            return None
        return [(a, b) for _, a, b in found] if len(found) == len(parts) else None


# ---------------------------------------------------------------- matching heard words to the script
def match(script, heard):
    """Global alignment of two word lists. Returns, per script word, the index of the heard word or -1.
    Equal words score high, similar spellings a little, gaps cost less than a wrong pair."""
    n, m, gap = len(script), len(heard), -0.6
    cache = {}

    def score(a, b):
        if a == b: return 2.0
        if (a, b) not in cache:
            r = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
            cache[a, b] = 1.0 * r if r > 0.6 else -1.5
        return cache[a, b]

    best = np.zeros((n + 1, m + 1)); best[:, 0] = gap * np.arange(n + 1); best[0] = gap * np.arange(m + 1)
    move = np.zeros((n + 1, m + 1), np.int8); move[1:, 0] = 1; move[0, 1:] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            options = (best[i - 1, j - 1] + score(script[i - 1], heard[j - 1]), best[i - 1, j] + gap, best[i, j - 1] + gap)
            k = int(np.argmax(options)); best[i, j], move[i, j] = options[k], k
    out, i, j = [-1] * n, n, m
    while i or j:
        k = move[i, j]
        if k == 0: i -= 1; j -= 1; out[i] = j
        elif k == 1: i -= 1
        else: j -= 1
    return out


def loudness(samples):
    """RMS in dB per 10 ms."""
    k = round(RATE * STEP); m = len(samples) // k
    return 10 * np.log10(np.mean(samples[:m * k].reshape(m, k).astype(np.float64) ** 2, axis=1) + 1e-10)


def pauses(samples, shortest=PAUSE):
    """[(start, end)] of quiet stretches: more than 28 dB under the speech level."""
    db = loudness(samples); quiet = np.r_[False, db < np.percentile(db, 90) - 28, False]
    edges = np.flatnonzero(np.diff(quiet.astype(int)))
    return [(a * STEP, b * STEP) for a, b in zip(edges[::2], edges[1::2]) if (b - a) * STEP >= shortest]


def cut_points(parts, heard, silent):
    """[(index of the first part after the cut, time)]: pauses both sides agree on."""
    where = match(parts, [h[0] for h in heard])
    same = [j >= 0 and parts[i] == heard[j][0] for i, j in enumerate(where)]
    out, last = [], 0.0
    for i in range(TRUSTED_RUN, len(parts) - TRUSTED_RUN + 1):
        if not all(same[i - TRUSTED_RUN:i + TRUSTED_RUN]) or where[i] != where[i - 1] + 1: continue
        a, b = heard[where[i - 1]][2], heard[where[i]][1]              # the gap between the two heard words
        inside = [(s, e) for s, e in silent if s < b + 0.05 and e > a - 0.05]
        if not inside: continue
        s, e = max(inside, key=lambda p: p[1] - p[0]); t = (s + e) / 2
        if t - last >= MIN_PIECE: out.append((i, t)); last = t
    return out


# ---------------------------------------------------------------- everything together
def read_audio(path):
    """A recording as the samples that timing() wants; anything ffmpeg reads."""
    if not Path(path).is_file(): raise FileNotFoundError(f"there is no recording {Path(path).resolve()}")
    raw = subprocess.run([settings.ffmpeg(), "-v", "error", "-nostdin", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4")


def time_words(samples, text, sounds=None):
    """Returns (lines, words with start/end, notes). Raises ValueError when the recording is not this script."""
    lines, words = read_script(text)
    said = [(w, p) for w in words for p in w.parts]
    parts = [p for _, p in said]
    if not parts: raise ValueError("the script has no words")
    ear, silent = Ear(sounds), pauses(samples)
    heard = ear.listen(samples)
    where = match(parts, [h[0] for h in heard])
    agree = sum(j >= 0 and parts[i] == heard[j][0] for i, j in enumerate(where)) / len(parts)
    if agree < 0.25: raise ValueError(f"only {agree:.0%} of the script was heard: is this the right recording, in English, and the script exactly as spoken?")
    cuts = [(0, 0.0)] + cut_points(parts, heard, silent) + [(len(parts), len(samples) / RATE)]
    spans, failed = [None] * len(parts), []
    k = 0
    while k + 1 < len(cuts):
        (i0, t0), (i1, t1) = cuts[k], cuts[k + 1]
        found = ear.fit(samples[round(t0 * RATE):round(t1 * RATE)], parts[i0:i1])
        if found is None and k + 2 < len(cuts):
            del cuts[k + 1]; continue                                  # a bad cut: try again with the next piece added
        if found is None: failed.append((round(t0, 2), round(t1, 2))); found = _fall_back(i0, i1, t0, t1, where, heard)
        else: found = [(a + t0, b + t0) for a, b in found]
        spans[i0:i1] = found; k += 1
    spans = settle(samples, spans, silent)
    for (w, _), (a, b) in zip(said, spans):
        if w.start < 0: w.start = a
        w.end = b
    last = 0.0
    for w in words:                                                    # a token without sound (a lone dash) shares the last time
        if w.start < 0: w.start = w.end = last
        last = w.end
    return lines, words, {"heard": round(agree, 3), "pieces": len(cuts) - 1, "unfitted": failed, "guessed": ear.guessed}


def _fall_back(i0, i1, t0, t1, where, heard):
    """Times from the first pass, evenly filled between the words that were heard."""
    known = [(i, heard[where[i]][1]) for i in range(i0, i1) if where[i] >= 0]
    xs, ts = [i0 - 1e-6] + [i for i, _ in known] + [i1], [t0] + [t for _, t in known] + [t1]
    at = np.interp(np.arange(i0, i1 + 1), xs, np.maximum.accumulate(ts))
    return list(zip(at[:-1], at[1:]))


def settle(samples, spans, silent):
    """A word after a pause starts when the sound does, not somewhere in the quiet before it."""
    out = []
    for a, b in spans:
        for s, e in silent:
            if s - 0.02 <= a < e and e < b: a = e
        out.append((a, b))
    return out


def timing(samples, text, fps=FPS, sounds=None):
    """The contents of timing.json."""
    lines, words, notes = time_words(samples, text, sounds)
    entries = [{"w": re.sub(r"[^a-z0-9'\- ]", "", w.text.lower().replace("\u2019", "'")).strip("'-"), "t": round(w.start, 2),
                "f": round(w.start * fps), "line": w.line} for w in words]
    return {"words": entries, "vo_end": round(words[-1].end, 2), "fps": fps, "lines": lines, "notes": notes}


def main():
    ap = argparse.ArgumentParser(description="Word times for a narration whose script is known.")
    ap.add_argument("audio"); ap.add_argument("script"); ap.add_argument("out", nargs="?", default="timing.json")
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--sounds", help='JSON file with pronunciations, {"word": "ARPABET PHONES"}')
    a = ap.parse_args()
    sounds = json.loads(Path(a.sounds).read_text(encoding="utf-8")) if a.sounds else None
    result = timing(read_audio(a.audio), Path(a.script).read_text(encoding="utf-8-sig"), a.fps, sounds)
    Path(a.out).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{a.out}: {len(result['words'])} words, voice ends at {result['vo_end']} s; {result['notes']}")


if __name__ == "__main__":
    main()
