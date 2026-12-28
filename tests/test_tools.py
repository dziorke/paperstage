"""stills.py, doctor.py, settings.py and the errors, on a film of two sets with planted mistakes. Needs the GPU and ffmpeg.

    python tests/test_tools.py
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from paperstage import captions, checks, film, sound, stage, stills
from paperstage.lock import gpu_lock

FILM = '''
from paperstage import captions, film, lock, overlay, paper, sound, stage
SIZE, ROLE = (540, 960), None
def hum(frames, fps, events):
    bed, foley = sound.generated_layers(frames, fps, events); bed[:48000] += 0.1; return bed, foley
with lock.gpu_lock("test"):
    desk, house = stage.load_set("investigator_desk"), stage.load_set("clapboard_house_day")
    a = stage.Stage(size=SIZE); desk.light(a); board = desk.build(a)["board"]
    b = stage.Stage(size=SIZE, ctx=a.ctx); house.light(b); house.build(b)
    desk.pin_to_board(a, board, paper.document("REPORT"), 0.5, 0.2, 0.40, name="photo", role=ROLE)
    desk.pin_to_board(a, board, paper.document("NOTE"), 0.5, 0.25, 0.40, name="note", lift=0.03)
    title = overlay.Title("TOO LOW", y=590, size=60, width=480, every=0, frame_width=540)
    cam_a, cam_b = desk.move("push_board", a, dur=1.0), house.move("wide", b, dur=1.0)
    def picture(f):
        if f < 30: return a.render(f, f / 30, cam_a(f / 30), desk.lamp()).copy()
        return title.draw(b.render(f, f / 30, cam_b(f / 30 - 1), house.torch()).copy(), f)
    text = captions.ass(["One", "two.", "\u201cThree.\u201d"], [0.2, 0.6, 1.2], size=SIZE)
    film.make("out/two.mp4", 60, picture, captions=text, layers=hum, loudness=-24,
              events=[{"type": "brush", "frame": 20, "material": "paper"}])
    print("MADE")
'''


def run(folder, *args, **env):
    r = subprocess.run([sys.executable, *args], cwd=folder, capture_output=True, encoding="utf-8", env={**os.environ, **env})
    return r.returncode, r.stdout, r.stderr


def fails(call, *words):
    """The error must contain these words."""
    try: call()
    except (Exception, SystemExit) as e: assert all(w in str(e) for w in words), f"{e} lacks one of {words}"
    else: raise AssertionError(f"no error with {words}")


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp); (tmp / "two.py").write_text(FILM, encoding="utf-8")
        code, out, err = run(tmp, "-m", "paperstage.stills", "two.py", "--at", "0:00.7,0:01.5", "--json")
        assert code == 0, err
        first, second = json.loads(out)["frames"]
        rows = {r["name"]: r for r in first["on_screen"]}
        assert rows["photo"]["visible"] < 0.4 and rows["photo"]["hidden_by"] == ["note"], rows["photo"]
        assert rows["note"]["visible"] > 0.8, rows["note"]
        assert first["spoken"] == {"line": "ONE TWO.", "word": "TWO."} and first["sounding"][0] == "brush paper at 0:00.7", first
        own = first["sounding"][1]; assert own.startswith("own sounds from hum(): bed -21 dB, foley -") and "-24 LUFS" in own, own
        assert second["spoken"]["word"] == "\u201cTHREE.\u201d" and out.isascii(), out                # JSON is safe in any code page
        assert any(w.startswith("photo: only") for w in first["warnings"]), first["warnings"]
        (tmp / "meant.py").write_text(FILM.replace("ROLE = (540, 960), None", "ROLE = (540, 960), 'background'"), encoding="utf-8")
        code, out, err = run(tmp, "-m", "paperstage.stills", "meant.py", "--at", "0:00.7,0:01.5"); assert code == 0, err
        assert "LOOK     photo" not in out and "'photo'" not in out and "(background)" in out and "\u201cTHREE.\u201d" in out, out
        assert {r["kind"] for r in second["on_screen"]} == {"title", "captions"}, second             # the house is furniture
        assert any("captions" in w and "TOO LOW" in w for w in second["warnings"]), second["warnings"]
        assert not (tmp / "out" / "two.mp4").exists(), "stills must not write a film"
        print("stills: two sets, a hidden card, captions over the title")

        code, out, err = run(tmp, "two.py"); assert code == 0 and "MADE" in out, err
        same = list(film.read_frames(tmp / "out" / "two.mp4"))[45].astype(int)
        code, out, err = run(tmp, "-m", "paperstage.stills", "two.py", "--at", "0:01.5", "--out", "one.png"); assert code == 0, err
        import cv2
        still = cv2.imread(str(tmp / "one.png"))[..., ::-1].astype(int); assert still.shape == (960 + film.LABEL_PX, 540, 3), still.shape
        still = still[:960]                                                  # the strip with the time is below the frame
        assert np.abs(still - same)[:].mean() < 3, "the still must be the film's frame"
        code, out, err = run(tmp, "-m", "paperstage.stills", "out/two.mp4", "--time", "0:00-0:01", "--count", "3"); assert code == 0, err
        assert (tmp / "out" / "stills" / "two_video_part.png").is_file()
        assert {p.name for p in (tmp / "out" / "stills").iterdir()} == {"two_at.png", "meant_at.png", "two_video_part.png"}
        problems, facts = checks.video(tmp / "out" / "two.mp4"); assert facts["wanted_lufs"] == -24 and not any("loudness" in p for p in problems), problems
        assert any("as asked" in p for p in checks.video(tmp / "out" / "two.mp4", -14)[0]), "--lufs goes before the film's own target"
        captions.burn(tmp / "out" / "two.mp4", captions.ass(["x"], [0.1], size=(540, 960)), tmp / "burnt.mp4")
        assert checks.video(tmp / "burnt.mp4")[1]["wanted_lufs"] == -24, "a copy with captions keeps the target"
        print("stills: the same picture as the finished film, and frames of a finished film")

        (tmp / "paperstage.toml").write_text("sounds = 'my sounds'\nframe = '1080x1920'\n")
        ask = "from paperstage import settings, stage; print(settings.sounds().name, stage.frame_size(), settings.find('frame', '')[1])"
        code, out, err = run(tmp, "-c", ask); assert out.startswith("my sounds (1080, 1920)") and "paperstage.toml" in out, out + err
        code, out, err = run(tmp, "-c", ask, FRAME="1920x1080"); assert "(1920, 1080) FRAME" in out, out + err
        (tmp / "paperstage.toml").write_text("sound = 'x'\n")
        code, out, err = run(tmp, "-c", ask); assert code and "unknown setting 'sound'" in err, err
        (tmp / "paperstage.toml").unlink()
        code, out, err = run(tmp, "-m", "paperstage.doctor", "--json"); r = json.loads(out)
        assert r["films_work"] == (code == 0) and r["graphics"]["ok"] and set(r["sets"]) == set(stage.set_names()), r
        assert all(s["ok"] for s in r["sets"].values()), r["sets"]
        print("settings and doctor")

    sizes = lambda text, **kw: [len(g) for g in captions.groups(text.split(), **kw)]
    assert sizes("its suitcase is gone too.") == [3, 2] and sizes("a b c d.") == [4] and sizes("a b c d e f.") == [4, 2]
    assert sizes("a b c d e f g h i.") == [4, 3, 2] and sizes("No. Only one clue: this.") == [1, 3, 1] and sizes("a b c d e") == [3, 2] and sizes("") == []
    five = "a b c d e".split(); shown = lambda **kw: captions.ass(five, [0, 1, 2, 3, 4], **kw).count("Dialogue")
    assert shown() == shown(counts=[4, 1]) == 5
    fails(lambda: shown(counts=[4, 2]), "make 6 words, there are 5")
    good = np.zeros((48000, 2), np.float32)
    for bad, word in (((good[:, 0], good), "bed"), ((good, good[:-1]), "foley"), ((good, np.zeros((48000, 2), np.int16)), "float"), (good, "two arrays")):
        fails(lambda: sound.stems(lambda *a: bad, 30, 30, []), word)
    print("captions in groups, own layers are checked")

    fails(lambda: stage.load_set("moon"), "no set 'moon'", "investigator_desk")
    fails(lambda: stills.seconds("five"), "not a time")
    fails(lambda: sound.check(30, [{"type": "bed", "frame": 0, "set": "moon"}]), "no ambience 'moon'")
    fails(lambda: sound.check(30, [{"type": "brush", "frame": 30, "material": "paper"}]), "0 to 29")
    fails(lambda: sound.check(30, voice="nothing.mp3"), "voice", "nothing.mp3")
    old = os.environ.get("PAPERSTAGE_SOUNDS"); os.environ["PAPERSTAGE_SOUNDS"] = "no such folder"
    fails(lambda: sound.check(30, [{"type": "brush", "frame": 0, "material": "paper"}]), "generated_layers", "SOUNDS.md")
    if old is None: del os.environ["PAPERSTAGE_SOUNDS"]
    else: os.environ["PAPERSTAGE_SOUNDS"] = old
    with gpu_lock("test"):
        st = stage.Stage(size=(96, 54))
        fails(lambda: st.card(np.ones((4, 4, 4), np.float32), 0, 0, 1, role="back"), "background")
        fails(lambda: stage.load_set("clapboard_house_day").camera("door", st), "no camera 'door'", "only for the other shape")
    print("errors name the next step\nok")


if __name__ == "__main__":
    main()
