"""Music under the voice: a test tone as "music", a noise burst as "voice". Needs ffmpeg, no GPU, no recordings.

    python tests/test_music.py
"""
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from paperstage import sound

FPS, FRAMES, RATE = 30, 180, sound.RATE


def band(x, hz):
    """Level of the tone at hz in a mono stretch."""
    t = np.arange(len(x)) / RATE
    return abs(np.mean(x * np.exp(-2j * np.pi * hz * t)))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sound._ffmpeg("-f", "lavfi", "-i", f"color=black:s=320x240:r={FPS}", "-frames:v", FRAMES, tmp / "picture.mp4")
        t = np.arange(4 * RATE) / RATE                       # shorter than the film: silence must follow
        sf.write(tmp / "music.wav", 0.5 * np.sin(2 * np.pi * 1000 * t), RATE)
        voice = np.zeros(6 * RATE)
        voice[2 * RATE:3 * RATE] = 0.2 * np.random.default_rng(1).standard_normal(RATE)     # "speech" in second 2..3
        sf.write(tmp / "voice.wav", voice, RATE)

        for name, spoken in (("plain", None), ("voiced", tmp / "voice.wav")):
            out = tmp / f"{name}.mp4"
            lufs, peak = sound.mux(tmp / "picture.mp4", out, FRAMES, FPS, [], spoken,
                                   layer_renderer=sound.generated_layers, music=tmp / "music.wav")
            sound._ffmpeg("-i", out, "-vn", "-ac", 1, "-ar", RATE, tmp / f"{name}.wav")
            x = sf.read(tmp / f"{name}.wav")[0]
            before, during, after = (band(x[int(a * RATE):int((a + 0.5) * RATE)], 1000) for a in (1.0, 2.3, 5.0))
            print(f"{name}: {lufs} LUFS, {peak} dBTP, tone {before:.4f} / {during:.4f} / {after:.6f}")
            assert abs(len(x) / RATE - FRAMES / FPS) < 0.1, "length"
            assert after < 0.02 * before, "music shorter than the film must end in silence"
            if spoken:
                assert during < 0.7 * before, "music must go down under the voice"
            else:
                assert during > 0.8 * before, "without a voice the music keeps its level"
    print("ok")


if __name__ == "__main__":
    main()
