"""Narration from a script with a local speech model, one command.

    python -m paperstage.voice.make <story_dir> --config voice.json [--seed 7] [--tempo 1.2] [--redo 12,47]

Reads  <story_dir>/script.txt   one narration line per line (exactly what is aligned against the voice)
       <story_dir>/voice.txt    optional: the same lines with [style cues]; falls back to script.txt
Writes <story_dir>/vo.mp3, and work files in <story_dir>/vo_work/

Steps: speech model with a reference voice -> VoiceFixer for the highs -> chain.py (blend, EQ, pauses, pace, -16 LUFS).
No model or voice comes with the package. voice.json names what you have:

    {"cli": "path/to/audiocpp_cli", "family": "model family for the cli", "model": "model.gguf", "model_sha256": "...",
     "reference": "path/without/extension", "restorer_python": "python with voicefixer"}

The reference is <name>.wav plus its transcript <name>.txt; use only a voice you have the right to use.
model_sha256 is optional and catches a damaged download.

Per-line mode (default over 20 lines): every line is its own take, cached in vo_work/lines/ by a hash of text and
recipe, so a re-run only makes what is missing or changed. A line that fails is tried again with the next seed.
line_join.py joins them and writes vo_work/lines_report.txt; make odd lines again with --redo <line numbers>.

The process is pinned to 6 cores (--affinity, Windows only); children inherit it. It holds the package's lock.
"""
import argparse, ctypes, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

from .. import settings
from ..lock import gpu_lock

HERE = Path(__file__).parent
CONFIG = {}
KEYS = ("cli", "family", "model", "reference", "restorer_python")
STYLE = "[energetic documentary narrator, upbeat pace]"
TEMPERATURE, TOP_P = "0.85", "0.92"
PER_LINE_OVER = 20      # scripts longer than this are generated line by line
TRIES = 5               # seeds tried per line
PACE = {"keep": 0.15, "keep_long": 0.42, "tempo": 1.20}          # about 155 words a minute


def run(cmd, **kw):
    t = time.time(); print(">", " ".join(str(c) for c in cmd)[:160], flush=True)
    r = subprocess.run(cmd, **kw)
    if r.returncode: sys.exit(f"step failed ({r.returncode}): {cmd[0]}")
    print(f"  {time.time() - t:.0f}s", flush=True)


def duration(path):
    r = subprocess.run([settings.ffmpeg("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    try: return float(r.stdout.strip())
    except ValueError: return 0.0


def read_config(path):
    """voice.json as a dict, relative paths resolved against its folder; stops with a list of everything that is missing."""
    path = Path(path)
    if not path.is_file():
        raise SystemExit(f"there is no {path.resolve()}\n  Next: write it as shown in the README, section \"Narration\". You bring the speech program, its model,\n"
                         "  a reference voice and VoiceFixer yourself; or record vo.mp3 and go on with python -m paperstage.words.")
    data = json.loads(path.read_text(encoding="utf-8-sig")); lost = [k for k in KEYS if not data.get(k)]
    if lost: raise SystemExit(f"{path}: these entries are missing: {', '.join(lost)}")
    for k in ("model", "reference"): data[k] = str(path.resolve().parent / data[k])
    for k in ("cli", "restorer_python"): data[k] = shutil.which(data[k]) or str(path.resolve().parent / data[k])
    files = [data["cli"], data["model"], data["reference"] + ".wav", data["reference"] + ".txt", data["restorer_python"]]
    lost = [f for f in files if not os.path.isfile(f)]
    if lost: raise SystemExit(f"{path}: these files do not exist:\n  " + "\n  ".join(lost))
    return data


def model_sha():
    return CONFIG.get("model_sha256", "").lower()


def check_model(force=False):
    """Stop early on a damaged model file. The verified hash is remembered with the file's size and time;
    force=True hashes anyway."""
    want, st = model_sha(), os.stat(CONFIG["model"])
    if not want: return
    note = Path(CONFIG["model"] + ".checked"); key = [st.st_size, st.st_mtime_ns, want]
    if not force:
        try:
            if json.loads(note.read_text()) == key: return
        except (OSError, ValueError): pass
    print("checking the model's SHA-256 ...", flush=True)
    with open(CONFIG["model"], "rb") as f: got = hashlib.file_digest(f, "sha256").hexdigest()
    if got != want:
        note.unlink(missing_ok=True); sys.exit(f"model file is damaged (sha256 {got[:8]}..., expected {want[:8]}...): {CONFIG['model']}")
    note.write_text(json.dumps(key)); print("model ok", flush=True)


def pin(mask):
    if os.name != "nt" or not mask: return
    k = ctypes.WinDLL("kernel32", use_last_error=True); k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    if not k.SetProcessAffinityMask(k.GetCurrentProcess(), mask): print(f"warning: could not pin to cores {mask:#x}", flush=True)


# ---------- takes ----------

def speak_cmd(a, ref, ref_text, seed):
    return [CONFIG["cli"], "--task", "tts", "--family", CONFIG["family"], "--backend", "cpu", "--mode", "offline", "--model", CONFIG["model"],
            "--voice-ref", ref + ".wav", "--request-option", f"reference_text={ref_text}",
            "--seed", str(seed), "--max-tokens", "2600", "--threads", str(a.threads),
            "--session-option", CONFIG["family"] + ".context_length=4096", "--request-option", f"top_p={TOP_P}",
            "--request-option", f"temperature={TEMPERATURE}"]


def plausible(wav, text):
    """Catch empty, cut-off and runaway takes by length (raw speech is about 0.35 s a word)."""
    words = len(re.sub(r"\[[^\]]*\]", " ", text).split())
    return os.path.exists(wav) and 0.18 * words + 0.2 <= duration(wav) <= 0.9 * words + 5


def store(job, wav, seed):
    os.replace(wav, job["wav"])
    with open(job["meta"], "w", encoding="utf-8") as f: json.dump({"seed": seed, "text": job["text"]}, f)
    job["done"] = True
    print(f"  line {job['n']}: ok (seed {seed}, {duration(job['wav']):.1f} s)", flush=True)


def one_line(a, ref, ref_text, job, first_seed):
    part = job["wav"][:-4] + ".part.wav"
    for seed in range(first_seed, first_seed + TRIES):
        if os.path.exists(part): os.remove(part)
        r = subprocess.run(speak_cmd(a, ref, ref_text, seed) + ["--text", job["text"], "--out", part])
        if r.returncode == 0 and plausible(part, job["text"]):
            store(job, part, seed); return seed
        print(f"  line {job['n']}: seed {seed} failed (exit {r.returncode}), trying the next one", flush=True)
    check_model(force=True)
    sys.exit(f"line {job['n']} failed with seeds {first_seed}-{first_seed + TRIES - 1}: {job['text']}")


def harvest(jobs, outdir, seed):
    """Move finished batch outputs into the cache; a take with an implausible length gets another seed."""
    if not os.path.isdir(outdir): return
    for name in sorted(os.listdir(outdir)):
        m = re.fullmatch(r"\d+_([0-9a-f]+)\.wav", name)
        job = jobs.get(m.group(1)) if m else None
        if not job or job["done"]: continue
        path = os.path.join(outdir, name)
        if plausible(path, job["text"]): store(job, path, seed)
        else: job["first"] = max(job["first"], seed + 1)


def make_lines(a, lines, ref, ref_text, linedir):
    """One wav per line in linedir; returns [{n, text, wav}] in script order."""
    os.makedirs(linedir, exist_ok=True)
    recipe = [os.path.basename(ref), ref_text, a.seed, TEMPERATURE, TOP_P, model_sha()]
    redo = {int(v) for v in a.redo.split(",") if v.strip()}
    jobs, order = {}, []
    for n, line in enumerate(lines, 1):
        text = line if line.startswith("[") else f"{STYLE} {line}"
        key = hashlib.sha256(json.dumps([text] + recipe).encode()).hexdigest()[:20]
        job = jobs.setdefault(key, {"n": n, "key": key, "text": text, "first": a.seed, "redo": False,
                                    "wav": os.path.join(linedir, key + ".wav"), "meta": os.path.join(linedir, key + ".json")})
        job["redo"] |= n in redo
        job["done"] = os.path.exists(job["wav"]) and os.path.exists(job["meta"])
        order.append((n, line, job))

    batch = os.path.join(linedir, "_batch"); indir, outdir = os.path.join(batch, "in"), os.path.join(batch, "out")
    harvest(jobs, outdir, a.seed)                          # left over from an interrupted run
    for job in jobs.values():
        if not job["redo"]: continue
        try:
            with open(job["meta"], encoding="utf-8") as f: job["first"] = json.load(f)["seed"] + 1
        except (OSError, ValueError, KeyError): job["first"] = a.seed + 1
        job["done"] = False
    print(f"{len(lines)} lines, {sum(not j['done'] for j in jobs.values())} to generate", flush=True)

    use_batch = True                                       # one model load for many lines
    while True:
        todo = [j for j in jobs.values() if not j["done"] and j["first"] == a.seed]
        if not use_batch or len(todo) < 2: break
        shutil.rmtree(batch, ignore_errors=True); os.makedirs(indir); os.makedirs(outdir)
        for j in todo:
            with open(os.path.join(indir, f"{j['n']:04d}_{j['key']}.txt"), "w", encoding="utf-8") as f: f.write(j["text"])
        t = time.time()
        r = subprocess.run(speak_cmd(a, ref, ref_text, a.seed) + ["--batch-text-dir", indir, "--out-dir", outdir])
        made = [n for n in os.listdir(outdir) if n.endswith(".wav")]
        harvest(jobs, outdir, a.seed)
        print(f"  batch: exit {r.returncode}, {len(made)}/{len(todo)} takes, {time.time() - t:.0f}s", flush=True)
        if r.returncode == 0: break
        bad = next((j for j in todo if not j["done"] and j["first"] == a.seed), None)
        if bad is None: break
        # a failed request ends the whole batch: redo that line on its own, then batch the rest again
        used = one_line(a, ref, ref_text, bad, a.seed + 1 if made else a.seed)
        if not made and used == a.seed:
            print("batch mode does not work with this build, going line by line", flush=True); use_batch = False
    for job in jobs.values():
        if not job["done"]: one_line(a, ref, ref_text, job, job["first"])
    shutil.rmtree(batch, ignore_errors=True)
    return [{"n": n, "text": line, "wav": job["wav"]} for n, line, job in order]


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description="Narration from a script with a local speech model.")
    ap.add_argument("story"); ap.add_argument("--config", default="voice.json"); ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--tempo", type=float, default=PACE["tempo"], help="speed-up of the finished read (default %(default)s)")
    ap.add_argument("--keep", type=float, default=PACE["keep"], help="longest pause inside a sentence, s, before the speed-up")
    ap.add_argument("--keep-long", type=float, default=PACE["keep_long"], help="pause kept between sentences, s, before the speed-up")
    ap.add_argument("--from-step", type=int, default=1, help="2 = reuse 1_raw.wav; 3 = also reuse 2_restored.wav")
    ap.add_argument("--keep-timing", action="store_true", help="reuse the pause cuts of the existing vo_work/3_trim.wav")
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--affinity", type=lambda v: int(v, 0), default=0x3F, help="CPU core mask (0x3F = cores 0-5, 0 = no pinning)")
    ap.add_argument("--per-line", dest="per_line", action="store_true", default=None, help=f"one take per line (default over {PER_LINE_OVER} lines)")
    ap.add_argument("--single", dest="per_line", action="store_false", help="the whole script in one take")
    ap.add_argument("--redo", default="", help="per-line mode: line numbers to make again with the next seed, e.g. 12,47")
    ap.add_argument("--verify-model", action="store_true", help="hash the model file again even if it looks unchanged")
    a = ap.parse_args()
    if a.keep_timing and a.from_step < 3: ap.error("--keep-timing requires --from-step 3")
    CONFIG.update(read_config(a.config))
    pin(a.affinity)
    with gpu_lock("voice"): build(a)


def build(a):
    d = os.path.abspath(a.story); w = os.path.join(d, "vo_work"); os.makedirs(w, exist_ok=True)
    raw, vf, trim = (os.path.join(w, n) for n in ("1_raw.wav", "2_restored.wav", "3_trim.wav"))
    if a.from_step <= 1:
        src = os.path.join(d, "voice.txt")
        if not os.path.exists(src):
            src = os.path.join(d, "script.txt")
        with open(src, encoding="utf-8-sig") as f:
            lines = [line.strip() for line in f if line.strip()]
        ref = CONFIG["reference"]
        with open(ref + ".txt", encoding="utf-8") as f:
            ref_text = f.read().strip()
        per_line = len(lines) > PER_LINE_OVER if a.per_line is None else a.per_line
        check_model(force=a.verify_model)
        if per_line:
            items = make_lines(a, lines, ref, ref_text, os.path.join(w, "lines"))
            listing = os.path.join(w, "lines.json")
            with open(listing, "w", encoding="utf-8") as f: json.dump(items, f, indent=1)
            run([sys.executable, "-I", str(HERE / "line_join.py"), listing, raw, str(a.keep_long), os.path.join(w, "lines_report.txt")])
        else:
            text = " ".join(lines)
            if not text.startswith("["): text = f"{STYLE} {text}"
            if os.path.exists(raw): os.remove(raw)
            try: run(speak_cmd(a, ref, ref_text, a.seed) + ["--text", text, "--out", raw])
            except SystemExit:
                check_model(force=True); raise
    if a.from_step <= 2: run([CONFIG["restorer_python"], "-I", "-c", "import sys; from voicefixer import VoiceFixer; VoiceFixer().restore(input=sys.argv[1], output=sys.argv[2], cuda=False, mode=0)", raw, vf],
        env={**os.environ, "OMP_NUM_THREADS": str(a.threads)})
    out = os.path.join(d, "vo.mp3")
    cmd = [sys.executable, "-m", "paperstage.voice.chain", raw, vf, trim, out,
           str(a.keep), str(a.keep_long), str(a.tempo)]
    if a.keep_timing:
        cmd += ["--timing-trim", trim, "--timing-voice", out]
    run(cmd, env={**os.environ, "OMP_NUM_THREADS": str(a.threads), "PYTHONPATH": str(HERE.parents[1])})
    print(f"voice ready: {out}")


if __name__ == "__main__":
    main()
