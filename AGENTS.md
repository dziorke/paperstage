# Making films with paperstage: instructions for agents

You write a film as a Python script. paperstage renders it to an MP4 with captions and sound. The person watches it and tells you
what to change. You can look at frames, so look at them. You cannot hear and you cannot see movement, only single pictures.

If you were asked to change paperstage itself, not to make a film, only "Changing paperstage" at the end matters.

## Setup, once

1. Python 3.13, a virtual environment, the package and ffmpeg: see [README](README.md#installation). It takes about 350 MB, so ask
   before you install.
2. `python -m paperstage.doctor` says whether films can be made here, and lists the sets with their cameras, the settings and the
   missing recordings. `--json` is for programs.
3. Make a folder for the films outside this repository. Settings, if you need any, go into a file `paperstage.toml` there:

   ```toml
   sounds = "D:/sounds"     # the recordings of paperstage/SOUNDS.md; a film works without them
   ```

Use the full path of the environment's Python, and run every command below in the films folder.

## The loop

1. **Ask**, in one message and only for what is not clear yet: the topic, for whom, the mood, the length, upright (1080x1920) or wide
   (1920x1080), who speaks (a recording of the person, their own speech program, or captions without a voice), which pictures and
   music they have the rights to, and whether the story is true or invented.
2. **Plan.** Show the narration, word for word, and a shot list: time, set and camera, what lands on the stage, title, sound. Reckon with
   150 to 160 spoken words a minute, 2.6 a second. Start with the object, the name or the reversal, not with a greeting; the first frame
   already shows it. Bring something new every 2 to 4 seconds. The reasons, and how weak some of them are, are in
   [opening and retention](docs/research/opening-and-retention.md) and [pace and voice](docs/research/pace-and-voice.md).
   **Wait until the person agrees.**
3. **Write** `<film>_v1.py`. The shape is below; every function with its arguments, units and defaults is in
   [docs/reference.md](docs/reference.md), with the measurements, cameras and parts of every set. Look there, not into the source. How to turn a card
   over, hinge a door, fade between two states and leave out parts of a set is in [docs/recipes.md](docs/recipes.md).
4. **Stills first**: `python -m paperstage.stills <film>_v1.py` puts 12 frames into `out/stills/<film>_v1.png` within seconds.
   `--time 0:04-0:08` shows a part, `--at 0:05` one frame with a list of what is on screen, spoken and sounding there.
5. **Look at the pictures**, really open them, and repair. What to look for is in the next section. Repeat 4 and 5 until nothing is left.
6. **Render**: `python <film>_v1.py`, in the background if it takes long, one at a time.
7. **Check**: `python -m paperstage.checks out/<film>_v1.mp4` finds empty, frozen and single wrong frames and wrong loudness. It takes the
   loudness that the film was made for from the file, so it needs no number; which one to choose is in [How loud](#how-loud). Then look
   at frames of the finished file too: `python -m paperstage.stills out/<film>_v1.mp4` writes `out/stills/<film>_v1_video.png`, next to the
   stills of the script.
8. **Hand over**: the path of the MP4, its length and loudness, and two or three times where the person should look or listen, with a
   question for each. Say what you could not judge: the voice, the music, the feeling of the movement.
9. **Fix by time.** For "at 0:05 the note covers the photo", first look: `python -m paperstage.stills <film>_v1.py --at 0:05`. It names
   the cards, their places and what hides them. Take the remark literally and change only what it is about. Copy the script to
   `<film>_v2.py`, change `NAME` too, look at that place again, render, check, and say what is different.

## What to look for in the frames

- **Faces and text are free.** No card, title, stamp or string lies over a face or over words that matter.
- **Captions** do not lie on cards with text or on the title. Move them with `captions.ass(..., y=...)`.
- **Nothing floats.** What stands has a shadow at its foot; what hangs has a pin; what lies is flat on the desk. Nothing is cut off by
  the edge of the picture unless it is meant.
- **The title can be read on a phone.** Look at a small picture: `--at 0:02 --width 270`. The main thing must be clear in it.
- **It is bright enough.** The night sets are dark. Phones are watched in daylight; raise `st.exposure`.
- **No empty seconds.** Between two neighbouring frames of the contact sheet something has changed: a card, the camera, the place.
- **The first frame** already tells what it is about. The last one is not black and shows the point of the story.

The lines marked `LOOK` that `--at` prints are measured: covered cards, overlaps, things too close to the edge. They miss what is ugly, and
a stamp over a photo can be meant. Say so in the script: `st.card(..., role="background")` for a card that other things may lie over,
`role="hidden"` for one that is covered on purpose (`pin_to_board` and `lay_on_desk` take it too). It is still listed, but no longer warned about.
Your eyes decide, then the person's.

## Rules

- **Never overwrite a version the person has seen.** New version, new name, in the file name and in `NAME`.
- **True stories need sources.** Collect them first and give the person the list. Invent no facts, no quotes, no documents and no
  dates. What is not known is said as not known. Do not accuse living people. `paper.document` draws grey bars instead of text
  on purpose. An invented story is called invented.
- **Pictures, voices and music need rights.** Ask where a file comes from. Take nothing from a search engine; use the person's own files,
  public domain or a licence that allows it, and note source and licence for the description of the film. You can draw a lot yourself.
- **No cloned voice of a real person without that person's consent.** A public recording is not consent.
- **Do not start the next big step on your own**: a new film, downloads, installations, publishing. A fix that was asked for needs no second
  question.
- **Report honestly.** Do not claim a render, a look or a check that you did not do. Never write that it sounds good.

## The shape of a script

This one runs as it is. It needs no voice and no recordings.

```python
from paperstage import captions, film, ink, lock, overlay, paper, props, sound, stage

NAME, SIZE, FPS, SECONDS = "lost_kite_v1", (1080, 1920), 30, 5
WORDS = [("A", 0.3), ("kite", 0.5), ("flew", 0.9), ("away.", 1.2), ("Nobody", 2.4), ("held", 2.9), ("the", 3.2), ("string.", 3.4)]


def kite(c):                                                    # your own picture: painted with cairo, 400 x 400
    c.set_source(ink.linear(0, 0, 0, 400, [(0, (120, 170, 210)), (1, (200, 220, 225))])); c.paint()
    c.set_source_rgb(*ink.colour((200, 40, 40)))
    c.move_to(200, 50); c.line_to(300, 170); c.line_to(200, 340); c.line_to(100, 170); c.close_path(); c.fill()


with lock.gpu_lock(NAME):                                       # one render at a time on this computer
    desk = stage.load_set("investigator_desk")
    st = stage.Stage(size=SIZE)
    desk.light(st); board = desk.build(st)["board"]
    st.exposure = 1.8; st.moon_col = st.moon_col * 3; st.amb_sky = st.amb_sky * 2.5      # brighter than the set's night
    fixed = list(st.cards)                                      # the furniture; it is there from the first frame
    pin = lambda name, sprite, *place, **kw: desk.pin_to_board(st, board, sprite, *place, name=name, pin=False, **kw)
    story = [(pin("photo", paper.photo_print(ink.draw(400, 400, kite, ss=2), "THE KITE", w=520), 0.29, 0.12, 0.50, roll=-4), -1.0),
             (pin("note", props.note_card(["no wind", "that day"], w=700, size=58, holes=False, filler=1), 0.70, 0.40, 0.50, roll=3), 2.4),
             (pin("tag", paper.tag("STILL OUT THERE?", 64), 0.50, 0.80, 0.70, roll=-2), 3.6)]
    rest = [card.model.copy() for card, _ in story]             # where each card ends up; the number is when it lands, in s;
                                                                # -1 = it is there from the first frame
    camera = stage.Move(dict(eye=(0.10, 1.45, 1.80), target=(0.0, 1.32, desk.BOARD_Z), fov=60.0),      # your own move; or a
                        dict(eye=(0.0, 1.45, 1.35), target=(0.0, 1.32, desk.BOARD_Z), fov=60.0), SECONDS)     # preset: desk.move(...)
    title = overlay.Title(["THE LOST", "KITE"], y=200, size=120, every=0)          # every=2: letter by letter

    def picture(f):                                             # frame number -> finished picture; depends on f alone
        st.cards[:] = fixed
        for (card, lands), model in zip(story, rest):
            off = 1 - stage.ease((f - lands * FPS) / 10 + 1)    # 1 = still away, 0 = landed, 10 frames in between
            if off < 1:
                card.model = stage.translate((0, 0.35 * off, 0.8 * off)) @ model
                st.cards.append(card)
        st.moon_dirty = True                                    # cards have moved: draw their shadows again
        return title.draw(st.render(f, f / FPS, camera(f / FPS), desk.lamp()).copy(), f)

    text = captions.ass([w for w, _ in WORDS], [t for _, t in WORDS], size=SIZE, y=1400)
    rustle = [{"type": "brush", "frame": round(lands * FPS), "material": "paper"} for _, lands in story if lands > 0]
    print(film.make(f"out/{NAME}.mp4", SECONDS * FPS, picture, fps=FPS, captions=text, events=rustle,
                    layers=sound.generated_layers, loudness=-26))         # quiet, because there is no voice: only rustles
```

**With a voice**, the script `script.txt` has one line per sentence, exactly as spoken. Run
`python -m paperstage.words vo.mp3 script.txt timing.json` (English only), then replace the hand-set words and leave out `loudness`:

```python
import json
words, times = captions.excerpt(open("script.txt", encoding="utf-8").read(), json.load(open("timing.json", encoding="utf-8")))
text = captions.ass(words, times, size=SIZE)
film.make(f"out/{NAME}.mp4", frames, picture, captions=text, voice="vo.mp3", events=rustle, layers=sound.generated_layers)
```

Take the times for cards from `times` as well, so a card lands on its word: `times[words.index("string.")]`. The film should last until about
0.5 s after `vo_end` in `timing.json`.

### How loud

| The film has | `loudness=` in `film.make` |
|---|---|
| a voice, or music as the main thing | leave it out: -14 LUFS, the level of the large platforms |
| captions only, with rustles, room tone or quiet sounds of your own | -26 to -24; at -14 the noise in them would be pulled up |

`film.make` writes the number into the MP4 and `paperstage.checks` compares with it. `--lufs -14` checks against another one, and is only needed
for files that were not made here (they count as -14).

### Captions without a voice

You set the times by hand, so the reader needs the time that the speaker would have taken. My rule of thumb, not measured: 0.3 to 0.4 s a word, a
little more for long words and numbers, about 0.5 s of nothing new after a sentence, and `hold=1.1` so that the last words stay. No group should be
gone in under a second. Read it aloud once at that speed; if you stumble, it is too fast.

Two to four words are shown together. A group ends after four words, at the end of a sentence, or at a comma or colon from the second word on; the last
word of a sentence is not left alone (five words become three and two). To keep words together yourself, give the number of words in every
group: `captions.ass(words, times, size=SIZE, counts=[3, 2, 4])`. The numbers must add up to all words. A single word in a group of its own is a
good last beat, if it is meant.

### Sounds of your own

`layers=` takes a function that returns two float32 arrays of shape `(n, 2)`: stereo, 48000 Hz, `n = round(frames * 48000 / fps)`, 1.0 = full scale.
The first is the bed (it goes down under the voice), the second the foley (it does not). Start from the package's own:

```python
import numpy as np
def layers(frames, fps, events):
    bed, foley = sound.generated_layers(frames, fps, events)                    # room tone at -58 dB, rustles at about -30 dB
    n = 4800; foley[96000:96000 + n] += 0.1 * (np.sin(0.0144 * np.arange(n)) * np.linspace(1, 0, n) ** 3)[:, None]     # a knock at 0:02
    return bed, foley                                                           # film.make(..., layers=layers)
```

What counts is the distance between them, because the whole mix is set to `loudness` afterwards. A quiet bed such as wind or sea is
right at about -40 dB, short sounds at -30 to -20 dB. `--at` lists the levels of both around that time.

**Several places.** Every stage after the first shares its graphics context, and `picture` chooses:

```python
a = stage.Stage(size=SIZE)
b = stage.Stage(size=SIZE, ctx=a.ctx)                           # without ctx= the first stage stops working
def picture(f):
    t = f / FPS
    if t < 3.0: return a.render(f, t, camera_a(t), desk.lamp()).copy()
    return b.render(f, t, camera_b(t - 3.0), house.torch()).copy()                      # a plain cut at 0:03
```

**Music** goes in with `music="track.wav"`. [AICompose](https://github.com/dziorke/aicompose) lets an agent write one of exactly the
film's length; its own AGENTS.md explains how. Ask first, it is a separate installation. The place for the music under the voice is
`music_lufs` (default -28; -24 is louder).

## Common mistakes

- **`picture(f)` that remembers.** Stills and `--at` jump to any frame. Calculate everything from `f`; add nothing up from frame to frame.
- **`.copy()` forgotten.** `st.render` returns a read-only picture; titles are drawn onto a copy.
- **Metres and pixels mixed up.** Cards on the stage are placed in metres. Titles, stickers and captions are placed in px of the picture. `u, v` on the
  board run from 0 to 1, v downwards, and mean the top middle of the paper.
- **Papers on the board at the same depth.** Overlapping ones flicker. Give the upper one `lift=0.01`.
- **A shadow that stays behind**, or none: `st.moon_dirty = True` after cards have moved, come or gone.
- **Text that is not ASCII looks broken** in the output of a tool. `--json` writes it as plain ASCII, the text list as UTF-8.
- **`film.make` without `layers=`** when events are given needs the recordings. Without them take `layers=sound.generated_layers`.
- **Sprites too small.** A card that fills the width of the picture needs a sprite about 1000 px wide, or its print is soft.
- **A card cut out of a photo with a white rectangle around it.** `ink.load` keeps the transparency of a PNG; `paper.cut_out` adds the white
  scissor edge around it. A photo without transparency goes into `paper.photo_print`.
- **Fire that stands still.** In `forest_edge_night` the light needs the time: `place.fire(f / 30)`. The television in `living_room_1987`
  flickers with `tv_light(t=f / 30)`; a picture on its screen goes in with `build(st, screen=place.crt(sprite))`.
- **A camera of the other shape.** Some sets have more cameras for upright than for wide pictures; `doctor` lists them. Your own is
  `stage.Move(dict(eye=, target=, fov=), dict(...), seconds)`.
- **Everything arrives in the first second**, and then nothing. Spread the arrivals along the words.
- **A title over the captions, or both at once in full sentences.** The title is two to four words; the voice says the rest.
- **The spoken text changed after the timing.** Run `paperstage.words` again.

## What you cannot do here

Film people or make anybody talk: there are paper figures and photos. Hear: ask the person about voice, music and balance. Judge a movement: you
see single frames, so ask. Word times in other languages than English: set them by hand. Speech: paperstage brings no voice; `paperstage.voice.make` drives a
speech program that the person has ([README](README.md#narration-paperstagevoicemake)).

## Changing paperstage

The same script must give the same picture as before, unless a changed look was asked for: compare frames before and after. Run
`python tests/test_tools.py`, `tests/test_portal.py` and `tests/test_music.py`. After a change to a function that films call, or to a set, run
`python docs/make_reference.py`. A new set needs a docstring, `build`, `light`, a `CAMERAS` table with `camera` and `move`, a `MEASURES` table, and its lamp:
[how to add one](README.md#adding-your-own-set). No films, recordings, voices or models in this repository.
