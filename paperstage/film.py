"""From frames to a finished video file.

    def picture(f):                                      # frame number -> uint8 RGB
        frame = st.render(f, f / 30, cam(f / 30), torch).copy()
        return title.draw(frame, f)

    with lock.gpu_lock():
        film.make("out.mp4", 150, picture, captions=captions.ass(tokens, times), events=events, voice="vo.mp3")

ffmpeg must be on the PATH or named in the settings (settings.py).
"""
import contextlib
import os
from pathlib import Path
import subprocess
import tempfile

import cv2
import numpy as np

from . import captions as subtitles, settings

looker = None            # stills.py puts a function here: it gets make()'s arguments instead of a film being made

LABEL_PX = 34            # height of the strip with the label below a frame of a contact sheet


class Encoder:
    """Writes RGB frames to an H.264 file; `captions` (ASS text) are burned in on the way, so the picture is encoded once.
    A failed or unfinished video never replaces an older one of the same name."""

    def __init__(self, path, size, fps=30, crf=18, captions=None, threads=6):
        self.path, self.size = Path(path).resolve(), tuple(size); self.path.parent.mkdir(parents=True, exist_ok=True)
        self.part = self.path.with_name(self.path.stem + ".part" + self.path.suffix)
        self.tmp = tempfile.TemporaryDirectory()
        look = ["-vf", ",".join(["format=rgb24"] + ([subtitles.prepare(captions, self.tmp.name)] if captions else []) + [subtitles.HD_COLOUR])]
        self.log = open(Path(self.tmp.name) / "ffmpeg.log", "w+", encoding="utf-8", errors="replace")
        self.p = subprocess.Popen([settings.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % self.size, "-r", str(fps),
                                   "-i", "-", *look, "-an", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-threads", str(threads),
                                   "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(self.part)],
                                  stdin=subprocess.PIPE, stderr=self.log, cwd=self.tmp.name)

    def write(self, frame):
        if frame.shape != (self.size[1], self.size[0], 3) or frame.dtype != np.uint8:
            raise ValueError(f"expected uint8 RGB {self.size}, got {frame.dtype} {frame.shape}")
        try: self.p.stdin.write(np.ascontiguousarray(frame).data)
        except OSError: self.close()                     # ffmpeg died: close() says why
        return frame

    def close(self, keep=True):
        with contextlib.suppress(OSError): self.p.stdin.close()
        code = self.p.wait(); self.log.seek(0); said = self.log.read().strip(); self.log.close(); self.tmp.cleanup()
        if code or not keep:
            self.part.unlink(missing_ok=True)
            if keep: raise RuntimeError(f"ffmpeg stopped with {code}: {said}")
        else: os.replace(self.part, self.path)

    def __enter__(self): return self

    def __exit__(self, kind, *_): self.close(keep=kind is None)


def make(path, frames, picture, *, fps=30, crf=18, captions=None, events=(), voice=None, voice_start=0.0, sound=True,
         layers=None, loudness=-14, music=None, music_lufs=-28):
    """Render frames 0..frames-1 with picture(f), burn captions, mix the sound. events: see sound.py; voice_start: where in
    the recording the video begins, s. layers: what makes the sound stems, default sound.render_layers (needs the
    recordings), sound.generated_layers needs none, or your own function (see sound.stems); loudness: target in LUFS,
    also written into the file, where paperstage.checks finds it;
    music: an audio file mixed under the voice, set to music_lufs (see sound.mux).
    Returns (LUFS, true peak dBTP), or None without sound."""
    if looker is not None:
        return looker(path=path, frames=frames, picture=picture, fps=fps, captions=captions, events=list(events), voice=voice,
                      voice_start=voice_start, sound=sound, music=music, layers=layers, loudness=loudness)
    if frames < 1: raise ValueError(f"a film needs at least one frame, got {frames}")
    settings.ffmpeg()
    if sound:
        from . import sound as sounds
        sounds.check(frames, events, voice, music, recorded=layers in (None, sounds.render_layers))
    path = Path(path); first = picture(0); size = (first.shape[1], first.shape[0])
    silent = path.with_name(path.stem + ".silent.mp4") if sound else path
    with Encoder(silent, size, fps, crf, captions) as out:
        out.write(first)
        for f in range(1, frames): out.write(picture(f))
    if not sound: return None
    from .sound import mux
    try: return mux(silent, path, frames, fps, list(events), voice, voice_start, layer_renderer=layers, loudness=loudness,
                    music=music, music_lufs=music_lufs)
    finally: silent.unlink(missing_ok=True)


def contact_sheet(frames, path, cols=3, width=640, labels=None):
    """Frames side by side in one picture, each `width` px wide. labels: one text per frame, in a strip below it."""
    cells = []
    for i, frame in enumerate(frames):
        cell = cv2.resize(frame, (width, round(frame.shape[0] * width / frame.shape[1])), interpolation=cv2.INTER_AREA)
        if labels:
            strip = np.full((LABEL_PX, width, 3), 24, np.uint8)
            cv2.putText(strip, str(labels[i]), (10, LABEL_PX - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
            cell = np.vstack([cell, strip])
        cells.append(cell)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    grid = np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)])
    ok, data = cv2.imencode(Path(path).suffix or ".png", cv2.cvtColor(grid, cv2.COLOR_RGB2BGR))
    if not ok: raise RuntimeError(f"could not encode {path}")
    Path(path).write_bytes(data.tobytes())


def read_frames(path, width=None):
    """The frames of a video as uint8 RGB, one after another; width scales them down."""
    import av
    with av.open(str(path)) as source:
        track = source.streams.video[0]; track.thread_count = 6
        for frame in source.decode(track):
            size = {} if width is None else dict(width=width, height=round(frame.height * width / frame.width), interpolation="AREA")
            yield frame.to_ndarray(format="rgb24", **size)
