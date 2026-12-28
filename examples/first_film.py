"""Your first film: eight seconds about a garden gnome that left home (everything in it is made up).

    python first_film.py            writes out/first_film.mp4 (and out/first_film_sheet.png) in the current folder
    python first_film.py --stills   only four still frames, out/first_film_sheet.png
    python -m paperstage.stills first_film.py --at 0:05     one frame, and what is on screen, spoken and sounding there
    python first_film.py --music track.wav     with your own music under it, at -14 LUFS

It needs no voice, no recordings and nothing to download: the captions have hand-set times, and the few paper sounds
are made by the package itself. It uses a ready-made set, cards, pins, a title, a stamp, captions and the encoder.
"""
import math
import sys
from pathlib import Path

from paperstage import captions, checks, film, ink, lock, overlay, paper, props, sound, stage

SIZE, FPS, FRAMES = (1080, 1920), 30, 240
OUT = Path("out")

# (word, second at which it is "spoken"): with a narration these times come from paperstage.words
WORDS = [("A", 0.6), ("garden", 0.75), ("gnome", 1.15), ("has", 1.55), ("left", 1.8), ("home.", 2.1),
         ("Nobody", 2.9), ("saw", 3.35), ("it", 3.6), ("go.", 3.75),
         ("Only", 4.6), ("one", 4.95), ("clue:", 5.2), ("its", 5.75), ("suitcase", 6.0), ("is", 6.55), ("gone", 6.7), ("too.", 6.95)]

# frame at which each thing arrives
PHOTO, REPORT, NOTE, STRING, STAMP = 14, 62, 128, 160, 200
SHOWN = (40, 100, 172, FRAMES - 1)          # the frames of the contact sheet


def gnome(w=500, h=560):
    """A sprite of your own is just a paint function on a cairo canvas."""
    def draw(c):
        c.set_source(ink.linear(0, 0, 0, h, [(0, (156, 190, 204)), (1, (206, 214, 186))])); c.paint()
        c.set_source_rgb(*ink.colour((110, 140, 76))); c.rectangle(0, h * 0.82, w, h); c.fill()          # lawn
        x = w / 2
        c.set_source_rgb(*ink.colour((52, 88, 140)))                                                    # coat
        c.move_to(x - 70, h * 0.56); c.line_to(x + 70, h * 0.56); c.line_to(x + 130, h * 0.88); c.line_to(x - 130, h * 0.88); c.fill()
        c.set_source_rgb(*ink.colour((74, 50, 36)))                                                     # boots
        for dx in (-65, 65): c.arc(x + dx, h * 0.89, 36, math.pi, 2 * math.pi); c.fill()
        c.set_source_rgb(*ink.colour((232, 182, 148))); c.arc(x, h * 0.45, 78, 0, 2 * math.pi); c.fill()  # face
        c.set_source_rgb(*ink.colour((238, 234, 224)))                                                  # beard
        c.move_to(x - 82, h * 0.47); c.curve_to(x - 90, h * 0.66, x - 30, h * 0.74, x, h * 0.78)
        c.curve_to(x + 30, h * 0.74, x + 90, h * 0.66, x + 82, h * 0.47); c.curve_to(x + 30, h * 0.53, x - 30, h * 0.53, x - 82, h * 0.47); c.fill()
        c.set_source_rgb(*ink.colour((214, 146, 120))); c.arc(x, h * 0.475, 22, 0, 2 * math.pi); c.fill()  # nose
        c.set_source_rgb(*ink.colour((40, 34, 32)))
        for dx in (-30, 30): c.arc(x + dx, h * 0.43, 8, 0, 2 * math.pi); c.fill()
        c.set_source(ink.linear(x - 90, 0, x + 90, 0, [(0, (196, 44, 36)), (1, (138, 24, 26))]))        # hat
        c.move_to(x - 96, h * 0.39); c.curve_to(x - 60, h * 0.22, x - 20, h * 0.08, x + 46, h * 0.05)
        c.curve_to(x + 30, h * 0.14, x + 76, h * 0.28, x + 96, h * 0.39); c.curve_to(x + 30, h * 0.35, x - 30, h * 0.35, x - 96, h * 0.39); c.fill()
    return ink.draw(w, h, draw, ss=2)


def build():
    """The stage with everything on it, and picture(f): frame number -> finished uint8 RGB frame."""
    desk = stage.load_set("investigator_desk")
    st = stage.Stage(size=SIZE, scale=1.0)
    desk.light(st)
    st.moon_col = st.moon_col * 3.0; st.amb_sky = st.amb_sky * 2.5; st.exposure = 1.75     # brighter than the set's night
    board = desk.build(st)["board"]
    desk.lay_on_desk(st, props.case_folder(label="GNOME"), -0.05, -0.14, 0.50, yaw=7, name="folder")
    fixed = list(st.cards)                                       # these are there from the first frame

    def pin_up(name, sprite, u, v, width, roll, lands):
        """Pin a paper to the board; returns what is needed to let it fly in at frame `lands`."""
        card = desk.pin_to_board(st, board, sprite, u, v, width, roll=roll, name=name)
        return card, st.meshes.pop(), card.model.copy(), lands   # the pin head appears once the paper has landed

    photo = pin_up("photo", paper.photo_print(gnome(), "THE GNOME", w=520), 0.29, 0.10, 0.50, -4, PHOTO)
    report = pin_up("report", paper.document("GARDEN REPORT", "tuesday, early", w=600, h=760, seed=3), 0.72, 0.13, 0.46, 3, REPORT)
    note = pin_up("note", props.note_card(["seen last:", "by the birdbath"], w=700, size=58, holes=False, filler=1), 0.45, 0.66, 0.60, -2, NOTE)
    strings = [desk.string_between(st, a[0].pin, b[0].pin, sag=0.02, radius=0.004) for a, b in ((photo, note), (note, report))]
    st.meshes.clear()

    camera = stage.Move(dict(eye=(0.10, 1.48, 1.80), target=(0.0, 1.32, desk.BOARD_Z), fov=60.0, focus=2.75),
                        dict(eye=(-0.03, 1.48, 1.30), target=(0.0, 1.32, desk.BOARD_Z), fov=60.0, focus=2.25), FRAMES / FPS)
    title = overlay.Title(["THE MISSING", "GARDEN GNOME"], y=190, size=108, seed=11, every=1)
    stamp = overlay.Sticker(paper.rubber_stamp("STILL MISSING", 96), 570, 845, start=STAMP, angle=-8, name="stamp")
    problems = checks.layout({"title": title.box, "stamp": stamp.box}, SIZE)
    if problems: print("layout:", *problems, sep="\n  ")

    def picture(f):
        st.cards[:] = fixed
        st.meshes.clear()
        for card, pin, rest, lands in (photo, report, note):
            u = (f - lands + 10) / 10                            # 10 frames in flight
            if u <= 0: continue
            off = 1 - stage.ease(u)
            card.model = stage.translate((0.0, 0.35 * off, 0.8 * off)) @ rest
            st.cards.append(card)
            if u >= 1: st.meshes.append(pin)
        st.meshes.extend(s for i, s in enumerate(strings) if f >= STRING + 8 * i)
        st.moon_dirty = True                                     # things move: redo the window light's shadows
        frame = st.render(f, f / FPS, camera(f / FPS), desk.lamp(t=f / FPS)).copy()
        return stamp.draw(title.draw(frame, f), f)

    return st, picture


def main():
    music = sys.argv[sys.argv.index("--music") + 1] if "--music" in sys.argv else None
    OUT.mkdir(exist_ok=True)
    text = captions.ass([w for w, _ in WORDS], [t for _, t in WORDS], size=SIZE, y=1350,
                        counts=[4, 2, 4, 3, 4, 1])           # words shown together; "too." stands alone on purpose
    with lock.gpu_lock("first_film"):                            # one render at a time on this computer
        st, picture = build()
        print("rendering on", st.ctx.info["GL_RENDERER"])
        if "--stills" in sys.argv:
            shots = {f: picture(f) for f in SHOWN}
        else:
            events = [{"type": "brush", "frame": f, "material": "paper"} for f in (PHOTO, REPORT, NOTE, STRING, STAMP)]
            lufs, peak = film.make(OUT / "first_film.mp4", FRAMES, picture, fps=FPS, captions=text, events=events,
                                   layers=sound.generated_layers, loudness=-14 if music else -26, music=music)
            print(f"wrote {OUT / 'first_film.mp4'}  ({lufs:.1f} LUFS, {peak:.1f} dBTP)")
            shots = list(film.read_frames(OUT / "first_film.mp4"))
    film.contact_sheet([shots[f] for f in SHOWN], OUT / "first_film_sheet.png", cols=4, width=405)
    print(f"wrote {OUT / 'first_film_sheet.png'}")


if __name__ == "__main__":
    main()
