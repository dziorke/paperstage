"""48 kHz stereo sound for diorama shots and chapters.

A shot's clip JSON can carry `sound_events` alongside `fps` and `frames`.
Frames are zero-based, relative to the start of the clip. For example:

    {"fps": 30, "frames": 180, "sound_events": [
        {"type": "bed", "frame": 0, "set": "investigator_desk"},
        {"type": "brush", "frame": 94, "material": "paper"}
    ]}

Bed changes use an equal-power crossfade at the given frame. A bed event can
set `fade` to [seconds before the frame, seconds after]. Bed names are
snow_slope_night, tent_interior_night, forest_edge_night, investigator_desk,
snow_ravine, taiga_valley_day, search_day, ravine_day, city_street_night,
office_newsroom, interior_house_night and sea_coast. A null set switches to silence. Brushes
use paper or cloth and accept an optional gain_db. Air events contain
`speed`, a list of metres per second sampled once per frame from `frame`;
an air event with `gust` set to true is wind, not a camera move.

For camera-driven events, pass `sound={"beds": (set_a, set_b)}` to
`passage.transition`. The existing `enter(cam)` marks entry in A. Supply
`opening_b(cam)` (signed metres, negative before the opening) if entry can
occur in B. For an interior passage use `(set_a, inside_set, set_b)` and
`opening_b` for the exit. Set `brush` to paper for a paper opening (default
cloth). Save `rep["sound_events"]` in the clip JSON, offsetting `frame` by
any frames already written before transition().

Call `mux(video, output, frames, fps, sound_events, voice=..., voice_start=...)`
for one shot or an assembled chapter. `voice_start` is in seconds into the
narration file. For a chapter, shift clip events onto the chapter's frame
clock. Keep the same bed across cuts in one set to preserve its phase.
For a contiguous narration excerpt, run `python -m paperstage.sound edit.json out.mp4`.
The edit lists `fps`, `voice`, `voice_frame`, and `clips`, each with `path`,
source `first` frame, number of `frames` to use, and optional `sound_events`
on the source clip's frame clock. Paths are relative to the edit JSON.
FFmpeg must be on PATH or named in the settings. Recorded beds span the full timeline.
See SOUNDS.md for the ambience and foley recordings and their licences.
"""

import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

from . import beds as recorded_beds, settings

RATE = recorded_beds.RATE
BED_LEVELS = recorded_beds.BED_LEVELS
AMBIENCE_PREVIEW_SECONDS = 19
TARGET_I = -14
TARGET_TP = -1.0
MUSIC_LUFS = -28      # level of a music file in the mix, before the whole film is brought to its target
MUSIC_DUCK = "sidechaincompress=threshold=0.03:ratio=4:attack=20:release=500"
VOICE_FILTER = ("highpass=f=80,acompressor=threshold=0.1:ratio=2.5:attack=10:release=100:knee=2:makeup=2.3,"
                "alimiter=limit=0.47:attack=5:release=60:level=false:latency=true")
BED_DUCK = "sidechaincompress=threshold=0.055:ratio=2.2:attack=20:release=550"
INDOORS = ("tent_interior_night", "investigator_desk", "office_newsroom", "interior_house_night")


def _gain(db):
    return 10 ** (db / 20)


def _rms_at(data, db):
    return data * (_gain(db) / np.sqrt(np.mean(data ** 2)))


def _noise(rng, n, low, high, width=0.25, tilt=0.6):
    """Filter on a circular time base so the noise wraps without a seam."""
    mono = rng.standard_normal((n, 1), dtype=np.float32)
    sides = rng.standard_normal((n, 2), dtype=np.float32)
    freq = np.fft.rfftfreq(n, 1 / RATE)
    response = (freq / np.hypot(freq, low)) ** 3
    response *= (1 + (freq / high) ** 6) ** -0.5
    response *= (1 + freq / low) ** -tilt
    return np.fft.irfft(np.fft.rfft(mono + width * sides, axis=0) * response[:, None],
                        n=n, axis=0).astype(np.float32)


@lru_cache(maxsize=len(BED_LEVELS))
def ambience(set_name):
    """Return a deterministic 19-second preview of this recorded ambience."""
    events = [{"type": "bed", "frame": 0, "set": set_name}]
    return recorded_beds.BedRender(AMBIENCE_PREVIEW_SECONDS, 1, events).ambience(set_name)


def transition_events(fps, beds, eyes_a, eyes_b, entry, opening_b, brush="cloth", cover_span=None):
    """Build clip events from the camera samples collected by transition()."""
    if len(beds) not in (2, 3):
        raise ValueError("a transition needs two beds or three beds for an interior passage")
    n_a = len(eyes_a)
    speed_a = np.linalg.norm(np.diff(eyes_a, axis=0), axis=1) * fps
    speed_b = np.linalg.norm(np.diff(eyes_b, axis=0), axis=1) * fps
    speed = np.r_[0, speed_a, speed_b]
    events = [{"type": "bed", "frame": 0, "set": beds[0]},
              {"type": "air", "frame": 0, "speed": speed.round(4).tolist()}]

    def crossing(distances, offset=0):
        return next((offset + f for f, d in enumerate(distances) if d >= 0), None)

    first = crossing(entry)
    second = crossing(opening_b, n_a)
    if not entry:
        if n_a < len(speed):
            events.append({"type": "bed", "frame": n_a, "set": beds[-1]})
        return events
    if len(beds) == 2:
        events_at = [(first if first is not None else second, beds[1], (0.30, 0.22))]
    else:
        lead = 0.66
        if second is not None and cover_span is not None:
            # Start hearing the destination while the shared plate still covers the picture.
            lead = float(np.clip((second - cover_span[1]) / fps + 0.06, lead, 0.85))
        events_at = [(first, beds[1], (0.30, 0.22)), (second, beds[2], (round(lead, 3), 0.38))]
    for frame, set_name, fade in events_at:
        if frame is not None:
            events.extend(({"type": "bed", "frame": frame, "set": set_name, "fade": fade},
                           {"type": "brush", "frame": frame, "material": brush}))
    return events


def _brush(material, seed):
    rng = np.random.default_rng(seed)
    low, high, level = {"cloth": (190, 2450, -28), "paper": (350, 4700, -30)}[material]
    pre, post = round(0.075 * RATE), round(0.205 * RATE)
    n = pre + post
    time = (np.arange(n) - pre) / RATE
    sound = _rms_at(_noise(rng, n, low, high, width=0.55), level)
    sound *= (np.exp(-(time / 0.047) ** 2) * np.hanning(n) ** 0.35)[:, None]
    for hit in (-0.028, 0.005, 0.035, 0.068):
        shift = hit + rng.uniform(-0.006, 0.006)
        start = pre + round(shift * RATE)
        length = round(RATE * rng.uniform(0.014, 0.033))
        grain = _rms_at(_noise(rng, length, low * 1.6, high * 1.1, width=0.55), level - 2)
        sound[start:start + length] += grain * np.hanning(length)[:, None]
    return sound, pre


def _render_beds(n, fps, events, recordings):
    bed = np.zeros((n, 2), np.float32)
    indoor = np.zeros(n, np.float32)
    changes = {event["frame"]: event for event in events if event["type"] == "bed"}

    def samples(set_name, start, end):
        if set_name is None:
            return 0.0
        return recordings.ambience(set_name)[start:end]

    active = changes.pop(0, {}).get("set")
    cursor = 0
    for frame, event in sorted(changes.items()):
        incoming = event["set"]
        if incoming == active:
            continue
        before, after = event.get("fade", (0.25, 0.25))
        if min(before, after) < 0 or before + after <= 0:
            raise ValueError("a bed crossfade needs a positive duration")
        begin = round((frame / fps - before) * RATE)
        finish = max(begin + 1, round((frame / fps + after) * RATE))
        lo, hi = max(0, begin), min(n, finish)
        if hi > cursor:
            bed[cursor:hi] = samples(active, cursor, hi)
            indoor[cursor:hi] = active in INDOORS
        u = (np.arange(lo, hi, dtype=np.float32) - begin) / (finish - begin)
        angle = (np.pi / 2) * u * u * (3 - 2 * u)
        out_gain, in_gain = np.cos(angle), np.sin(angle)
        # Fade the running mix so overlapping moves retain a tail and unit total power.
        bed[lo:hi] *= out_gain[:, None]
        bed[lo:hi] += samples(incoming, lo, hi) * in_gain[:, None]
        indoor[lo:hi] *= out_gain ** 2
        if incoming in INDOORS:
            indoor[lo:hi] += in_gain ** 2
        active, cursor = incoming, hi
    bed[cursor:] = samples(active, cursor, n)
    indoor[cursor:] = active in INDOORS
    return bed, indoor


def render_layers(frames, fps, events, seed=7, picker=None, *, recordings=None):
    """Return (bed plus air, brushes plus whooshes) as two equal-length stereo float32 stems.

    Brushes, camera whooshes and gusts (air events with "gust": true) are recordings chosen and varied by
    `picker` (foley.Picker); pass one in to share it with foley mixed on top of these stems.
    `recordings` can supply a BedRender for this timeline."""
    if frames <= 0 or fps <= 0:
        raise ValueError("a sound timeline needs positive frames and fps")
    if any(not 0 <= event["frame"] < frames for event in events):
        raise ValueError("sound event frame falls outside the timeline")
    n = round(frames * RATE / fps)
    if recordings is None:
        recordings = recorded_beds.BedRender(frames, fps, events)
    bed, indoor = _render_beds(n, fps, events, recordings)
    foley = np.zeros_like(bed)
    if not picker:
        from .foley import Picker
        picker = Picker(seed, frames)

    def lay(sound, at):
        """Add `sound` to the foley stem starting at sample `at`."""
        left, right = max(0, at), min(n, at + len(sound))
        if right > left:
            foley[left:right] += sound[left - at:right - at]

    for i, event in enumerate(events):
        start = round(event["frame"] * RATE / fps)
        kind = event["type"]
        if kind == "brush":
            ref = _brush(event["material"], seed + i)[0]          # the old synthesized brush only sets the loudness
            sound, pre = picker.brush(event["material"], ref, start / RATE)
            lay(sound * _gain(event.get("gain_db", 0)), start - pre + picker.jitter())
        elif kind == "air" and event["speed"]:
            speeds = event["speed"]
            end = min(n, round((event["frame"] + len(speeds)) * RATE / fps))
            t = np.arange(end - start, dtype=np.float32) * (fps / RATE)
            envelope = np.clip(np.interp(t, np.arange(len(speeds)), speeds) / 1.3, 0, 1) ** 1.7
            rng = np.random.default_rng(seed + i)
            tune = 2 ** picker.rng.uniform(-0.4, 0.4)             # no two moves have the same colour
            gust = event.get("gust")
            open_air = picker.gust(len(t), start / RATE) if gust else _noise(rng, len(t), 120 * tune, 1320 * tune)
            open_air = _rms_at(open_air, -36)
            close_air = _rms_at(_noise(rng, len(t), 85 * tune, 390 * tune), -45)
            cover = np.clip(indoor[start:end, None], 0, 1)
            bed[start:end] += envelope[:, None] * (open_air * np.sqrt(1 - cover) + close_air * np.sqrt(cover))
            fastest = max(speeds)
            if not gust and fastest >= 0.3:
                top = np.flatnonzero(np.asarray(speeds) >= 0.98 * fastest)
                peak = start + round(int(top[len(top) // 2]) * RATE / fps)
                if peak < n:
                    strength = min(fastest / 1.3, 1)
                    indoors = float(np.clip(indoor[peak], 0, 1))
                    sound, pre = picker.whoosh(peak / RATE, -34 + 20 * np.log10(strength) - 4 * indoors, strength)
                    lay(sound, peak - pre + picker.jitter())
        elif kind not in ("air", "bed"):
            raise ValueError(f"unknown sound event: {kind}")
    fade = min(round(0.025 * RATE), n // 2)
    if fade:
        ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
        for data in (bed, foley):
            data[:fade] *= ramp
            data[-fade:] *= ramp[::-1]
    recorded_beds.smooth_changes(bed, fps, events)
    return bed, foley


TARGET_NOTE = "paperstage loudness target"          # in the film's comment; checks.py reads it


def generated_layers(frames, fps, events, seed=7):
    """Stand-in stems that need no recordings: a very quiet made-up room tone and a made-up rustle for every "brush"
    event (other events are ignored). For the example and for drafts; the recorded beds and foley of render_layers sound
    far better. Use it as the layer_renderer of mux()."""
    n = round(frames * RATE / fps)
    bed = _rms_at(_noise(np.random.default_rng(seed), n, 60, 420), -58)
    foley = np.zeros_like(bed)
    for i, event in enumerate(events):
        if event["type"] != "brush":
            continue
        rustle, pre = _brush(event["material"], seed + i)
        at = round(event["frame"] * RATE / fps) - pre
        left, right = max(0, at), min(n, at + len(rustle))
        if right > left:
            foley[left:right] += rustle[left - at:right - at] * _gain(event.get("gain_db", 0))
    fade = min(round(0.025 * RATE), n // 2)
    if fade:
        ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
        bed[:fade] *= ramp
        bed[-fade:] *= ramp[::-1]
    return bed, foley


def stems(layers, frames, fps, events):
    """What a function for film.make(layers=) gives, checked: (bed, foley), two float arrays of shape (n, 2) with
    n = round(frames * 48000 / fps) samples, 1.0 = full scale. The bed goes down under the voice, the foley does not."""
    out = layers(frames, fps, events); n = round(frames * RATE / fps); name = getattr(layers, "__name__", "layers")
    if not isinstance(out, (tuple, list)) or len(out) != 2:
        raise ValueError(f"{name}() must return two arrays, (bed, foley)")
    for what, data in zip(("bed", "foley"), out):
        if getattr(data, "shape", None) != (n, 2) or data.dtype.kind != "f":
            raise ValueError(f"{name}(): the {what} must be a float array of shape ({n}, 2), stereo at {RATE} Hz; "
                             f"it is {getattr(data, 'dtype', type(data).__name__)} {getattr(data, 'shape', '')}")
        if not np.isfinite(data).all(): raise ValueError(f"{name}(): the {what} holds values that are not numbers")
    return out


def _ffmpeg(*args, level="error"):
    command = [settings.ffmpeg(), "-hide_banner", "-nostdin", "-loglevel", level,
               "-y", *map(str, args)]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"FFmpeg failed ({result.returncode}):\n{result.stderr}")
    return result.stderr


def measure(path):
    """Return integrated LUFS and true peak dBTP from FFmpeg ebur128."""
    report = _ffmpeg("-i", path, "-vn", "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-",
                     level="info")
    summary = report.rsplit("Summary:", 1)[-1]
    integrated = re.search(r"I:\s*([\d.\-]+) LUFS", summary)
    peak = re.search(r"Peak:\s*([\d.\-]+|-inf) dBFS", summary)
    if not integrated or not peak:
        raise RuntimeError(f"could not read ebur128 summary:\n{summary}")
    return float(integrated[1]), float(peak[1])


def check(frames, events=(), voice=None, music=None, recorded=True):
    """Stops with an explanation if a mix cannot work, before a long render. recorded: the stems come from render_layers,
    which needs the recordings of the events."""
    for what, path in (("voice", voice), ("music", music)):
        if path is not None and not Path(path).is_file():
            raise FileNotFoundError(f"{what}: there is no file {Path(path).resolve()}")
    for e in events:
        if e.get("type") not in ("bed", "brush", "air"):
            raise ValueError(f"unknown sound event {e}: \"type\" must be bed, brush or air")
        if not 0 <= e.get("frame", -1) < frames:
            raise ValueError(f"sound event {e} needs a \"frame\" from 0 to {frames - 1}")
        if e["type"] == "brush" and e.get("material") not in ("paper", "cloth"):
            raise ValueError(f"sound event {e}: \"material\" must be paper or cloth")
        if e["type"] == "bed" and e.get("set") is not None:
            lost = recorded_beds.missing(e["set"])
            if recorded and lost:
                raise settings.no_recording(", ".join(lost) + f" (for the ambience {e['set']})")
    if recorded:
        from .foley import POOLS
        for pool in {e["material"] for e in events if e["type"] == "brush"}:
            if not any(True for pattern in POOLS[pool][0] for _ in settings.sounds().glob(pattern)):
                raise settings.no_recording(f"the pool {pool!r} ({', '.join(POOLS[pool][0])}) is empty")


def mux(video, output, frames, fps, events, voice=None, voice_start=0, *, layer_renderer=None, loudness=TARGET_I,
        music=None, music_lufs=MUSIC_LUFS):
    """Mix, master and mux onto a video. Return the delivered AAC's ebur128 readings. loudness: target in LUFS.

    music: a file with a music track, heard from the first frame; it is cut to the film (or followed by silence if
    shorter), faded out over the last second of the film, set to music_lufs and lowered further while the voice
    speaks."""
    output = Path(output)
    if layer_renderer is None:
        layer_renderer = render_layers
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        tmp = Path(tmp)
        bed, foley = stems(layer_renderer, frames, fps, events)
        n = len(bed)
        audio = ["-f", "f32le", "-ar", RATE, "-ac", 2]
        bed.astype("<f4", copy=False).tofile(tmp / "bed.raw")
        foley.astype("<f4", copy=False).tofile(tmp / "foley.raw")
        inputs = [*audio, "-i", tmp / "bed.raw", *audio, "-i", tmp / "foley.raw"]
        graph, parts, sources = [], ["[0:a]", "[1:a]"], 2
        if voice is not None:
            inputs += ["-ss", f"{voice_start:.9f}", "-i", voice]
            copies = "[sc][vo]" if music is None else "[sc][sc2][vo]"
            graph += [f"[2:a]aresample={RATE},aformat=channel_layouts=stereo,{VOICE_FILTER},"
                      f"apad=whole_len={n},atrim=end_sample={n},asplit={copies.count('[')}{copies}",
                      f"[0:a][sc]{BED_DUCK}[duck]"]
            parts, sources = ["[duck]", "[1:a]", "[vo]"], 3
        if music is not None:
            # the track's own loudness does not matter: it is measured and moved to music_lufs
            level = measure(music)[0]
            gain = music_lufs - level if level > -69 else 0.0       # -70 is what ebur128 says for silence
            seconds = n / RATE
            inputs += ["-i", music]
            track = (f"[{sources}:a]aresample={RATE},aformat=channel_layouts=stereo,volume={gain:.2f}dB,"
                     f"apad=whole_len={n},atrim=end_sample={n},"
                     f"afade=t=out:st={max(0, seconds - 1):.3f}:d={min(1, seconds):.3f}")
            if voice is None:
                graph.append(track + "[mu]")
            else:
                graph += [track + "[raw]", f"[raw][sc2]{MUSIC_DUCK}[mu]"]
            parts.append("[mu]")
        mix = ";".join([*graph, "".join(parts) + f"amix=inputs={len(parts)}:normalize=0"])
        premix = tmp / "premix.wav"
        _ffmpeg(*inputs, "-filter_complex", mix + "[mix]", "-map", "[mix]", "-c:a", "pcm_f32le", premix)

        # Leave encoder headroom and measure the decoded AAC before publishing it.
        norm = f"loudnorm=I={loudness}:TP=-1.3:LRA=11"
        analysis = _ffmpeg("-i", premix, "-af", norm + ":print_format=json", "-f", "null", "-", level="info")
        stats = json.loads(analysis[analysis.rfind("{"):analysis.rfind("}") + 1])
        if stats["input_i"] == "-inf":
            norm = "anull"
        else:
            for key, name in (("i", "I"), ("tp", "TP"), ("lra", "LRA"), ("thresh", "thresh")):
                norm += f":measured_{name}={stats['input_' + key]}"
            norm += f":offset={stats['target_offset']}:linear=true"
        trim = 0
        for _ in range(3):
            _ffmpeg("-i", video, "-i", premix, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-af", f"{norm},aresample={RATE},aformat=channel_layouts=stereo,"
                           f"atrim=end_sample={n},volume={trim:.3f}dB",
                    "-c:a", "aac", "-b:a", "192k", "-metadata", f"comment={TARGET_NOTE} {loudness:g} LUFS",
                    "-movflags", "+faststart", output)
            integrated, true_peak = measure(output)
            if true_peak < TARGET_TP:  # ebur128 rounds true peak to a tenth of a decibel
                return integrated, true_peak
            trim -= true_peak - TARGET_TP + 0.15
        raise RuntimeError(f"AAC true peak stayed above {TARGET_TP} dBTP ({true_peak} dBTP)")


def mix_excerpt(edit_path, output):
    """Cut a continuous VO excerpt to its existing clips and apply their sound events."""
    edit_path = Path(edit_path)
    edit = json.loads(edit_path.read_text(encoding="utf-8"))
    fps = edit["fps"]
    cursor, events, inputs, filters = 0, [], [], []
    for i, clip in enumerate(edit["clips"]):
        first = clip["first"]
        end = first + clip["frames"]
        inputs += ["-i", (edit_path.parent / clip["path"]).resolve()]
        filters.append(f"[{i}:v]trim=start_frame={first}:end_frame={end},setpts=PTS-STARTPTS[v{i}]")
        for event in sorted(clip.get("sound_events", []), key=lambda e: e["frame"]):
            frame = event["frame"]
            if event["type"] == "air":
                lo, hi = max(first, frame), min(end, frame + len(event["speed"]))
                if lo < hi:
                    events.append({**event, "frame": cursor + lo - first, "speed": event["speed"][lo-frame:hi-frame]})
            elif first <= frame < end or (event["type"] == "bed" and frame < first):
                events.append({**event, "frame": cursor + max(0, frame - first)})
        cursor += clip["frames"]
    labels = "".join(f"[v{i}]" for i in range(len(filters)))
    filters.append(f"{labels}concat=n={len(filters)}:v=1:a=0[v]")
    with tempfile.TemporaryDirectory(dir=Path(output).parent) as tmp:
        video = Path(tmp) / "picture.mp4"
        _ffmpeg(*inputs, "-filter_complex", ";".join(filters), "-map", "[v]", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", 18, "-pix_fmt", "yuv420p", video)
        voice = (edit_path.parent / edit["voice"]).resolve()
        music = (edit_path.parent / edit["music"]).resolve() if edit.get("music") else None
        return mux(video, output, cursor, fps, events, voice, edit["voice_frame"] / fps,
                   music=music, music_lufs=edit.get("music_lufs", MUSIC_LUFS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mix a narration excerpt from diorama shot clips.")
    parser.add_argument("edit")
    parser.add_argument("output")
    args = parser.parse_args()
    lufs, peak = mix_excerpt(args.edit, args.output)
    print(f"{args.output}: {lufs:.1f} LUFS integrated, {peak:.1f} dBTP (FFmpeg ebur128)")
