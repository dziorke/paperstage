"""Join one-wav-per-line takes into one narration and check that the joins are continuous.
Each line: trim edge silence, match its speech level to the median of all lines (at most 6 dB), short fades,
then `gap` seconds of silence between lines.
usage: python line_join.py lines.json out.wav [gap=0.7] [report.txt]
lines.json: [{"n": 1, "text": "...", "wav": "path"}, ...] in script order (written by make.py)."""
import json, sys, numpy as np, soundfile as sf

MAX_GAIN_DB, FLOOR_DB = 6.0, -45.0


def db(v):
    return 20 * np.log10(np.maximum(v, 1e-9))


def frames_rms(x, hop):
    n = len(x) // hop
    return np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))


def pitch(x, sr):
    """Median fundamental in Hz over the voiced 40 ms frames (autocorrelation, 60-400 Hz)."""
    size, hop = int(0.04 * sr), int(0.02 * sr)
    lo, hi = int(sr / 400), int(sr / 60)
    found = []
    for s in range(0, len(x) - size, hop):
        f = x[s:s + size] - np.mean(x[s:s + size])
        if db(np.sqrt(np.mean(f ** 2))) < -35: continue
        spec = np.fft.rfft(f, 2 * size)
        ac = np.fft.irfft(spec * np.conj(spec))[:size]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.45 * ac[0]: found.append(sr / lag)
    return float(np.median(found)) if found else 0.0


def main():
    listing, out = sys.argv[1], sys.argv[2]
    gap = float(sys.argv[3]) if len(sys.argv) > 3 else 0.7
    report = sys.argv[4] if len(sys.argv) > 4 else None
    with open(listing, encoding="utf-8") as f: items = json.load(f)

    rate, takes = None, []
    for it in items:
        x, sr = sf.read(it["wav"], dtype="float32")
        if x.ndim > 1: x = x.mean(axis=1)
        if rate is None: rate = sr
        if sr != rate: sys.exit(f"line {it['n']}: sample rate {sr}, expected {rate}")
        hop = int(0.01 * sr)
        active = np.nonzero(db(frames_rms(x, hop)) > FLOOR_DB)[0]
        if not len(active): sys.exit(f"line {it['n']} is silent: {it['wav']} (--redo {it['n']})")
        x = x[max(0, active[0] * hop - int(0.03 * sr)):min(len(x), (active[-1] + 1) * hop + int(0.08 * sr))]
        r = frames_rms(x, hop)
        level = db(np.sqrt(np.mean(r[db(r) > FLOOR_DB] ** 2)))
        takes.append({"n": it["n"], "text": it["text"], "x": x, "level": float(level), "hz": pitch(x, sr)})

    target = float(np.median([t["level"] for t in takes]))
    mid_hz = float(np.median([t["hz"] for t in takes if t["hz"]] or [0]))
    parts, rows, flagged = [], [], []
    for i, t in enumerate(takes):
        x = t["x"].copy()
        gain = float(np.clip(target - t["level"], -MAX_GAIN_DB, MAX_GAIN_DB))
        g = 10 ** (gain / 20)
        g = min(g, 0.98 / max(float(np.max(np.abs(x))), 1e-9))
        x *= g
        fi, fo = int(0.01 * rate), int(0.02 * rate)
        x[:fi] *= np.linspace(0, 1, fi)[:len(x[:fi])]
        x[-fo:] *= np.linspace(1, 0, fo)[-len(x[-fo:]):]
        if i: parts.append(np.zeros(int(gap * rate), dtype="float32"))
        parts.append(x)
        semi = 12 * np.log2(t["hz"] / mid_hz) if t["hz"] and mid_hz else 0.0
        after = t["level"] + float(db(g))
        notes = []
        if abs(semi) > 3: notes.append("pitch jump")
        if abs(after - target) > 1.5: notes.append("level jump")
        if notes: flagged.append(t["n"])
        rows.append(f"{t['n']:4d} {len(x) / rate:6.2f}s  level {t['level']:6.1f} -> {after:6.1f} dB  "
                    f"pitch {t['hz']:5.0f} Hz ({semi:+4.1f} st)  {', '.join(notes):22s} {t['text'][:60]}")
    y = np.concatenate(parts)
    sf.write(out, y, rate, subtype="FLOAT")
    head = (f"{len(takes)} lines, {len(y) / rate:.1f} s, median level {target:.1f} dB, median pitch {mid_hz:.0f} Hz, "
            f"flagged: {','.join(map(str, flagged)) or 'none'}")
    if report:
        with open(report, "w", encoding="utf-8") as f: f.write("\n".join([head] + rows) + "\n")
    print(head)


if __name__ == "__main__":
    main()
