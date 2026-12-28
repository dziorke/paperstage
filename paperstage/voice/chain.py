"""Narration mastering: blends restored highs into the dry voice, trims pauses, sets pace and loudness (PyAV)."""

import argparse
from fractions import Fraction
import gc
import json
from pathlib import Path
import re
from uuid import uuid4
import wave

import av
import numpy as np

from .pauses import trim_pauses

RATE = 44_100
TARGET_LUFS = -16
LOUDNORM = f"I={TARGET_LUFS}:TP=-1.5:print_format=json"

BROADCAST_EQ = (
    ("highpass", "f=65"),
    ("equalizer", "f=390:t=q:w=0.95:g=-2.6"),
    ("equalizer", "f=3850:t=q:w=0.8:g=3.0"),
)
LIGHT_COMPRESSION = ("acompressor", "threshold=0.11:ratio=1.8:attack=16:release=110:knee=2.8")


def pcm16(x):
    return np.clip(np.floor(x * 32768), -32768, 32767).astype("<i2")


def filter_audio(x, *filters, rate=RATE):
    """Run the local FFmpeg audio filters bundled with PyAV."""
    graph = av.filter.Graph()
    graph.threads = 6
    time_base = Fraction(1, rate)
    source = graph.add_abuffer(sample_rate=rate, layout="mono", format="flt", time_base=time_base)
    effects = [graph.add(name, args) for name, args in filters]
    graph.link_nodes(source, *effects, graph.add("aformat", "sample_fmts=flt"), graph.add("abuffersink"))
    graph.configure()

    def drain():
        while True:
            try:
                yield graph.pull().to_ndarray().ravel()
            except (av.error.BlockingIOError, av.error.EOFError):
                return

    chunks = []
    for start in range(0, x.size, 4096):
        samples = np.ascontiguousarray(x[None, start:start + 4096], dtype=np.float32)
        frame = av.AudioFrame.from_ndarray(samples, format="flt", layout="mono")
        frame.pts = start
        frame.time_base = time_base
        frame.sample_rate = rate
        graph.push(frame)
        chunks.extend(drain())
    graph.push(None)
    chunks.extend(drain())
    return np.concatenate(chunks)


def rms_envelope(x, floor, ceiling):
    block_size = RATE // 100
    blocks = np.pad(x, (0, -len(x) % block_size)).reshape(-1, block_size)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1))
    centers = (np.arange(rms.size) + 0.5) * block_size
    return np.interp(np.arange(len(x)), centers, np.clip(rms, floor, ceiling))


def high_difference(dry, restored):
    fft_size = 1 << (len(dry) - 1).bit_length()
    frequencies = np.fft.rfftfreq(fft_size, 1 / RATE)
    transition = np.clip((frequencies - 6800) / 1300, 0, 1)
    weight = 0.5 - 0.5 * np.cos(np.pi * transition)
    return np.fft.irfft(np.fft.rfft(restored - dry, fft_size) * weight)[:len(dry)]


def restored_air(dry, restored):
    """Replace the top end across a 6.8-8.1 kHz raised-cosine crossover."""
    floor, ceiling = 0.00125, 0.008
    envelope = rms_envelope(dry, floor, ceiling)
    envelope -= floor
    envelope /= ceiling - floor
    result = dry.copy()
    # Bound FFT memory for long reads. Context keeps block edges out of the mix.
    block, context = 1 << 22, 4096
    for start in range(0, len(dry), block):
        end = min(start + block, len(dry))
        a, b = max(0, start - context), min(len(dry), end + context)
        difference = high_difference(dry[a:b], restored[a:b])
        result[start:end] += difference[start - a:end - a] * envelope[start:end]
    return result


def shape_voice(dry, restored):
    return filter_audio(
        restored_air(dry, restored), *BROADCAST_EQ,
        ("equalizer", "f=155:t=q:w=0.85:g=3.0"),
        ("equalizer", "f=4400:t=q:w=0.7:g=2.5"),
        ("highshelf", "f=9500:t=q:w=0.7:g=1.5"), LIGHT_COMPRESSION,
    )


def loudnorm(x, options, rate=RATE):
    with av.logging.Capture() as logs:
        y = filter_audio(x, ("loudnorm", options), ("aresample", str(rate)), rate=rate)
        gc.collect()  # FFmpeg writes the measurements when it frees the filter graph.
    log = "".join(message for _, _, message in logs)
    return y, json.loads(re.search(r"\{[^}]*\}", log).group())


def normalize_voice(x, options=LOUDNORM, *, rate=RATE, tolerance=0.15):
    y, stats = loudnorm(x, options, rate)
    error = TARGET_LUFS - float(stats["output_i"])
    measured = (
        f":measured_I={stats['input_i']}:measured_TP={stats['input_tp']}"
        f":measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}"
    )
    # High transients make the one-pass recipe fall short of its LUFS target.
    offset = 0.0
    for _ in range(4):
        if abs(error) <= tolerance:
            return y, float(stats["output_i"])
        offset += 2 * error
        y, stats = loudnorm(x, f"{options}{measured}:linear=false:offset={offset:.3f}", rate)
        error = TARGET_LUFS - float(stats["output_i"])
    if abs(error) > tolerance:
        raise RuntimeError(f"Loudness match failed: {stats['output_i']} LUFS")
    return y, float(stats["output_i"])


def read_mono(path, rate=RATE):
    with av.open(str(path)) as source:
        track = source.streams.audio[0]
        track.codec_context.thread_count = 1
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=rate)
        chunks = [out.to_ndarray().ravel() for frame in source.decode(track) for out in resampler.resample(frame)]
        chunks.extend(out.to_ndarray().ravel() for out in resampler.resample(None))
        return np.concatenate(chunks)


def silence_log(samples):
    with av.logging.Capture() as logs:
        filter_audio(samples, ("silencedetect", "n=-35dB:d=0.25"))
    return "".join(message for _, name, message in logs if name == "silencedetect")


def trim_voice(samples, keep, keep_long, reference=None):
    peak = np.max(np.abs(samples))
    if peak >= 1:
        samples = samples * (0.98 / peak)
    log = silence_log(samples if reference is None else reference)
    return trim_pauses(samples, RATE, log, keep, keep_long)


def write_wav(path, samples, rate=RATE):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(pcm16(samples).tobytes())


def write_mp3(path, samples):
    with av.open(str(path), "w") as out:
        track = out.add_stream("libmp3lame", rate=RATE)
        track.codec_context.layout = "mono"
        track.codec_context.bit_rate = 192_000
        for start in range(0, samples.size, 8192):
            data = samples[None, start:start + 8192].astype(np.float32)
            frame = av.AudioFrame.from_ndarray(data, format="fltp", layout="mono")
            frame.sample_rate = RATE
            frame.pts = start
            frame.time_base = Fraction(1, RATE)
            out.mux(track.encode(frame))
        out.mux(track.encode(None))


def condition_voice(raw, restored, trim_path, output, keep, keep_long, tempo, timing_trim=None, timing_voice=None):
    av.logging.set_level(av.logging.INFO)
    av.logging.set_libav_level(av.logging.INFO)
    dry, fixed = read_mono(raw), read_mono(restored)
    if abs(dry.size - fixed.size) > 2:
        raise ValueError(f"raw and restored takes differ in length: {dry.size} vs {fixed.size} samples at {RATE} Hz")
    fixed = np.pad(fixed[:dry.size], (0, max(0, dry.size - fixed.size)))
    shaped = shape_voice(dry, fixed)
    if timing_trim is not None:
        # For a picture locked to the previous VO, reuse its verified pause edits.
        legacy = read_mono(timing_trim)
        legacy_trim, _ = trim_voice(fixed, keep, keep_long)
        if legacy.shape != legacy_trim.shape or not np.array_equal(pcm16(legacy), pcm16(legacy_trim)):
            raise ValueError(f"Pause edits do not reproduce {timing_trim}")
        del legacy, legacy_trim
    trimmed, gaps = trim_voice(shaped, keep, keep_long, reference=fixed if timing_trim is not None else None)
    print(f"Pause trim: {len(dry)} -> {len(trimmed)} samples at {RATE} Hz, {gaps} detected gaps", flush=True)
    del dry, fixed, shaped
    staged = filter_audio(pcm16(trimmed).astype(np.float32) / 32768, ("atempo", str(tempo)), ("deesser", "i=0.4"))
    wav_output = Path(output).suffix.lower() == ".wav"
    options = LOUDNORM if wav_output else LOUDNORM.replace("TP=-1.5", "TP=-1.7")
    voice, lufs = normalize_voice(staged, options)
    if timing_voice is not None:
        expected = read_mono(timing_voice).size
        difference = expected - voice.size
        # WSOLA can finish a few samples earlier or later with different tone.
        # Only reconcile a sub-frame difference in the quiet tail.
        tail = voice[-max(abs(difference), RATE // 100):]
        if difference and (abs(difference) >= RATE // 30 or np.max(np.abs(tail)) > 0.003):
            raise ValueError(f"Finished VO length changed: {expected} -> {voice.size} samples at {RATE} Hz")
        if difference:
            print(f"Matched the old VO length with a {difference:+d}-sample adjustment in the tail", flush=True)
            voice = np.pad(voice, (0, max(0, difference)))[:expected]
    print(f"Narration: {len(voice)} samples at {RATE} Hz, {lufs:.2f} LUFS before encoding", flush=True)
    output = Path(output)
    suffix = f".{uuid4().hex}.part"
    candidate = output.with_name(output.stem + suffix + output.suffix)
    trim_candidate = None
    try:
        if wav_output:
            write_wav(candidate, voice)
        else:
            write_mp3(candidate, voice)
        # A failed encoder leaves the previous deliverables available for a retry.
        if trim_path is not None and trim_path != timing_trim:
            trim = Path(trim_path)
            trim_candidate = trim.with_name(trim.stem + suffix + trim.suffix)
            write_wav(trim_candidate, trimmed)
            trim_candidate.replace(trim)
        candidate.replace(output)
    finally:
        candidate.unlink(missing_ok=True)
        if trim_candidate is not None:
            trim_candidate.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw")
    parser.add_argument("restored")
    parser.add_argument("trim")
    parser.add_argument("output")
    parser.add_argument("keep", type=float)
    parser.add_argument("keep_long", type=float)
    parser.add_argument("tempo", type=float)
    parser.add_argument("--timing-trim")
    parser.add_argument("--timing-voice")
    args = parser.parse_args()
    condition_voice(args.raw, args.restored, args.trim, args.output, args.keep,
                    args.keep_long, args.tempo, args.timing_trim, args.timing_voice)
