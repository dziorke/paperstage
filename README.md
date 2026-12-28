# paperstage

Narrated videos made of paper, rendered with Python: cut-out cards standing on a lit 3D stage, with soft shadows, depth
of field, word-by-word captions and a mixed soundtrack.

![Four frames of the first film: a paper gnome photo, a report and a note appear on an evidence board](docs/media/first_film.jpg)

Four frames of the eight-second example that you can render yourself ([First film](#first-film)).

## What it is

- **A stage.** Any picture becomes a paper card with thickness and a white edge. Cards stand in real depth, lit by a sun
  or moon and one lamp, filmed by a moving camera. Optional snow ground with footprints, and drifting mist.
- **Paper things.** Torn sheets, tags, cut-letter titles, photo prints, documents, pins, tape, pen marks and drawn props.
- **Two ready-made sets.** A clapboard house on a summer morning and an investigator's desk.
- **Narration tools.** Word times from a recording and its script, captions, and a wrapper around a local speech model.
- **Sound and checks.** Ambience, foley and your music under the voice, mixed to -14 LUFS, and checks for black, frozen
  or single wrong frames. No recordings or music are included; for music see [Music for your videos](#music-for-your-videos).

It is a Python library, not an editor: you describe a film in a script and run it.

## What you need

| | |
|---|---|
| System | Windows. Tried on Windows 11 only. |
| Graphics | OpenGL 3.3. Tried with an NVIDIA RTX 3080 only. |
| Python | 3.13 or newer, from https://www.python.org/downloads/ |
| ffmpeg | `ffmpeg` and `ffprobe` on the PATH: https://ffmpeg.org/download.html, or `winget install Gyan.FFmpeg` |
| Git | to fetch the code: https://git-scm.com/download/win |
| Disk | about 350 MB for the Python environment, about 4 MB for this code and its fonts |

## Install

In PowerShell, in the folder where you keep your projects:

1. Check the two programs. Each command should print a version.

   ```powershell
   py -3.13 --version
   ffmpeg -version
   ```

2. Get the code:

   ```powershell
   git clone https://github.com/dziorke/paperstage.git
   ```

## First film

Start in an empty folder next to `paperstage`. These commands make a private Python environment there, install the
package into it and render the example.

```powershell
mkdir my-first-film
cd my-first-film
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install ..\paperstage
.venv\Scripts\python ..\paperstage\examples\first_film.py
```

The result is `out\first_film.mp4`: eight seconds, 1080x1920, about a garden gnome that left home (invented). Next to it,
`out\first_film_sheet.png` shows four of its frames. The film needs no voice and no downloaded sounds: the captions have
hand-set times, and the paper rustles and room tone are made by the package. It is deliberately quiet (-26 LUFS).

To look at four frames without encoding a video, add `--stills`.

Check the file:

```powershell
.venv\Scripts\python -m paperstage.checks out\first_film.mp4 --lufs -26
```

In the rest of this page, `python` means the Python of that environment (`.venv\Scripts\python`).

## Music for your videos

Any music file that ffmpeg reads and that you have the right to use will do:

```python
film.make("out.mp4", frames, picture, voice="vo.mp3", music="track.wav")
```

or, to hear it under the example:

```powershell
.venv\Scripts\python ..\paperstage\examples\first_film.py --music track.wav
```

The track starts with the film. It is cut at the end of the film (a shorter one is followed by silence) and faded out
over the last second of the film. Its own loudness is measured and set to `music_lufs` (default -28) in the mix, and it
goes down further while the voice speaks. After that the whole mix is brought to `loudness` (default -14), so
`music_lufs` sets the balance, not the final level: raise it (-24) for louder music, lower it (-32) for quieter.

If you have no track, I recommend [AICompose](https://github.com/dziorke/aicompose): your AI agent writes a song as a
Python script of exactly the film's length, and you get WAV, MP3, stems and MIDI. Install it as its own page says, then
ask for example:

> Read AGENTS.md and set yourself up. Then write a quiet, curious track of exactly 8 seconds for a video with narration.

The length is set in the song script: seconds = bars x 4 x 60 / tempo + tail (in 4/4). Four bars at 120 BPM with `tail=0`
are 8 seconds: `Song("gnome_v1", tempo=120, sections=[("a", 0, 4)], tail=0)`. Give `out\gnome_v1.wav` to `music=`. The
separate stems (`stems\gnome_v1\`) are there if you want to mix it differently. paperstage does not depend on AICompose.

## Commands

### Word times: `paperstage.words`

The script is a text file with one narration line per line, exactly as spoken.

```powershell
python -m paperstage.words vo.mp3 script.txt timing.json
python -m paperstage.words vo.mp3 script.txt timing.json --fps 30 --sounds names.json
```

| Argument | Meaning |
|---|---|
| `audio` | the recording (anything ffmpeg reads) |
| `script` | the text of the recording |
| `out` | result file, default `timing.json` |
| `--fps` | frame rate used for the frame numbers, default 30 |
| `--sounds` | pronunciations for names it gets wrong, e.g. `{"zorvath": "Z AO R V AE TH"}` (ARPABET) |

The result holds one entry per script word: the word, its start in seconds (`t`) and in frames (`f`), and its line.
It uses PocketSphinx with its English model, so it is for English.

### Captions: `paperstage.captions`

Two to four words at a time, the spoken one in yellow. Writes an ASS subtitle file.

```powershell
python -m paperstage.captions script.txt timing.json captions.ass
python -m paperstage.captions script.txt timing.json captions.ass --size 1920x1080 --y 930 --letters 80
```

| Setting | Meaning |
|---|---|
| `--size` | frame size, default `1080x1920` |
| `--y` | middle of the caption line in px, default below the middle of the frame |
| `--letters` | font size in px, default 8 % of the shorter side |

`film.make(..., captions=text)` burns them in while encoding. For a finished video use `captions.burn(video, text, output)`.

### Checks: `paperstage.checks`

```powershell
python -m paperstage.checks out.mp4
python -m paperstage.checks one.mp4 two.mp4 --lufs -16
```

Reports empty frames, a single wrong frame, a picture that stands still for over 4 s, no sound track, sound of a
different length than the picture, loudness more than 1.5 LU from the target (`--lufs`, default -14) and a true peak of
-1 dBTP or more. It exits with code 1 if anything is wrong. It does not replace watching the film.

### Sound for cut clips: `paperstage.sound`

Joins parts of rendered clips under one continuous narration and mixes their sound events. It needs the recordings
(see below).

```powershell
python -m paperstage.sound edit.json out.mp4
```

```json
{"fps": 30, "voice": "vo.mp3", "voice_frame": 0,
 "clips": [{"path": "desk.mp4", "first": 0, "frames": 90,
            "sound_events": [{"type": "bed", "frame": 0, "set": "investigator_desk"},
                             {"type": "brush", "frame": 40, "material": "paper"}]}]}
```

`voice_frame` is where in the narration the excerpt starts. Optional `"music": "track.wav"` and `"music_lufs": -28` add
a music track as described [above](#music-for-your-videos). Paths are relative to the JSON file. Ambience names are
listed in `paperstage/beds.py` (`BED_LEVELS`); brush materials are `paper` and `cloth`.

### Narration: `paperstage.voice.make`

Runs a speech model you provide, restores the highs, shortens pauses, sets the pace and writes `vo.mp3`.

```powershell
python -m paperstage.voice.make story_folder --config voice.json
python -m paperstage.voice.make story_folder --config voice.json --redo 12,47
```

The story folder holds `script.txt`, and optionally `voice.txt`: the same lines with style cues in `[brackets]`.
`voice.json` names your own tools:

```json
{"cli": "C:/tools/audiocpp_cli.exe",
 "family": "the model family name your tool expects",
 "model": "C:/models/model.gguf",
 "model_sha256": "optional, catches a damaged download",
 "reference": "C:/voices/narrator",
 "restorer_python": "C:/tools/voicefixer-venv/Scripts/python.exe"}
```

`reference` is a path without extension: `narrator.wav` plus its transcript `narrator.txt`.

| Setting | Meaning | Default |
|---|---|---|
| `--config` | the JSON file above | `voice.json` |
| `--seed` | seed of the first attempt | 7 |
| `--tempo` | speed-up of the finished read | 1.2 |
| `--keep` | longest pause inside a sentence, s, before the speed-up | 0.15 |
| `--keep-long` | pause between sentences, s, before the speed-up | 0.42 |
| `--per-line` / `--single` | one take per line, or the whole script at once | per line above 20 lines |
| `--redo` | line numbers to generate again | none |
| `--from-step` | 2 reuses the raw take, 3 also the restored one | 1 |
| `--keep-timing` | with `--from-step 3`: reuse the earlier pause cuts | off |
| `--threads` | CPU threads | 6 |
| `--affinity` | CPU core mask, 0 = no pinning | `0x3F` |
| `--verify-model` | hash the model file again | off |

Its two helper steps can also be run alone:

```powershell
# join one WAV per line; lines.json is [{"n": 1, "text": "...", "wav": "path"}, ...]
python ..\paperstage\paperstage\voice\line_join.py lines.json raw.wav 0.42 report.txt
# master a take: raw, restored, trimmed (output), result, keep, keep_long, tempo
python -m paperstage.voice.chain raw.wav restored.wav trim.wav vo.mp3 0.15 0.42 1.2
```

`chain` also takes `--timing-trim` and `--timing-voice`, two earlier files whose pause cuts and length it must reproduce.

### Set previews and tests

```powershell
python -m paperstage.sets.clapboard_house_day
python -m paperstage.sets.investigator_desk
python ..\paperstage\tests\test_portal.py
python ..\paperstage\tests\test_music.py
```

A preview is written next to the set's file, so install with `pip install -e` if you want to find it in your checkout.

## Settings

Environment variables, set before starting Python (`$env:FRAME = "1080x1920"`):

| Variable | Meaning | Default |
|---|---|---|
| `FRAME` | design size of the stage | `1920x1080` |
| `SCALE` | pixels per design unit, 2 = twice the resolution | 1 |
| `PAPERSTAGE_SOUNDS` | folder with the recordings | `sounds` in the current folder |
| `PAPERSTAGE_LOCK` | lock file that makes renders take turns | `paperstage.lock` in the temp folder |
| `FFMPEG` | ffmpeg used by the sound mix | `ffmpeg` |

`FFMPEG` does not cover every step: the encoder, captions and word times call `ffmpeg` from the PATH.

## Writing a film

The pattern is always the same: build a stage, write `picture(frame_number)`, hand it to the encoder.
`examples/first_film.py` is a complete one.

```python
from paperstage import film, lock, overlay, paper, stage

with lock.gpu_lock():
    desk = stage.load_set("investigator_desk")
    st = stage.Stage(size=(1080, 1920))
    desk.light(st)
    board = desk.build(st)["board"]
    desk.pin_to_board(st, board, paper.document("REPORT", w=600, h=760), 0.5, 0.2, 0.5)
    camera = desk.move("push_board", st, dur=4.0)
    title = overlay.Title("A SHORT ONE", y=190)

    def picture(f):
        frame = st.render(f, f / 30, camera(f / 30), desk.lamp()).copy()
        return title.draw(frame, f)

    film.make("out.mp4", 120, picture, sound=False)
```

The pieces you use most:

| Call | What it does |
|---|---|
| `Stage(size=, scale=)` | a new stage |
| `st.card(sprite, x, z, width, y=, yaw=, tilt=, roll=, bend=)` | stands a picture on the stage; units are metres, the camera looks towards -z |
| `st.tube(points, radius, color)`, `st.sphere(centre, r, color)` | strings and pin heads |
| `st.add_snow(prints=[...], slope=)` | snow ground with footprints |
| `st.render(f, t, camera, torch)` | one finished frame, uint8 RGB |
| `stage.Camera(eye, target, fov=, focus=, aperture=)`, `stage.Move(a, b, seconds)` | a fixed or a moving camera |
| `stage.Torch(position, aim, cone=, color=, intensity=)` | the lamp |
| `film.make(path, frames, picture, captions=, events=, voice=, voice_start=, music=, music_lufs=, loudness=, layers=)` | render, caption, mix; `fps=30`, `crf=18` |
| `film.contact_sheet(frames, path, cols=)` | frames side by side in one image |
| `overlay.Title`, `overlay.Sticker` | titles and tags on top of the picture |

`film.make` mixes recorded ambience and foley by default. Without the recordings pass `layers=sound.generated_layers`,
or `sound=False`.

Set cameras: the desk has `wide`, `push_board`, `top_down` and `rack`; the house has `wide`, and in upright format also
`hook`, `door` and `side`.

Cuts that hide inside the picture (through an opening, or behind something near the camera) are in
`paperstage/passage.py`; the docstring of `transition` explains the rules it enforces.

## How it works

| Module | Does |
|---|---|
| `ink` | sprites: drawing with cairo and basic array operations |
| `lettering`, `fonts/` | text |
| `paper`, `props` | paper things and drawn objects |
| `stage` | the lit 3D stage (moderngl shaders): cards, shadows, depth of field, mist, snow |
| `grade` | vignette, film grain, paper fibre, dust |
| `sets/` | ready-made places |
| `passage` | hidden cuts and portals between sets |
| `overlay`, `captions` | things on top of the picture |
| `film` | the encoder and contact sheets |
| `checks` | picture and sound checks |
| `words` | word times |
| `sound`, `beds`, `foley` | mix, ambience, recorded hits |
| `voice/` | narration |
| `lock` | one heavy job at a time |

A frame goes like this: shadow maps for the two lights, the cards and meshes into a multisampled picture with a depth
buffer, depth of field, mist, a filmic tone curve, then the paper finish.

## Adding your own set

A set is a module in `paperstage/sets/`, loaded with `stage.load_set("name")`. The two shipped sets provide `sprites()`,
`build(st, S)`, `light(st)`, a `CAMERAS` table with `camera()` and `move()`, and a lamp. A small one, saved as
`paperstage/sets/green_hill.py`:

```python
import numpy as np

from .. import ink, stage as R


def _flat(rgb):
    return ink.opaque(np.full((400, 400, 3), ink.colour(rgb), np.float32))


def sprites():
    def hill(c):
        c.set_source_rgb(*ink.colour((84, 112, 74)))
        c.move_to(0, 300); c.curve_to(200, 0, 600, 0, 800, 300); c.close_path(); c.fill()
    return dict(sky=_flat((140, 172, 196)), ground=_flat((132, 128, 86)), hill=ink.draw(800, 300, hill, ss=2))


def build(st, S=None):
    S = S or sprites()
    flat = dict(shadow=False, foot=False, sink=0.0, bend=0.0)
    st.card(S["sky"], 0.0, -20.0, 60.0, y=-20.0, lit=0.0, emit=0.4, **flat)
    st.card(S["ground"], 0.0, 9.0, 30.0, y=0.0, tilt=90, **flat)
    st.card(S["hill"], 0.0, -3.0, 4.5, y=0.0)


def light(st):
    st.moon_dir = R.normalize((-0.6, 0.6, 0.5)); st.moon_col = np.array((1.0, 0.9, 0.7)) * 0.8
    st.moon_box = (-8.0, 8.0, -1.0, 6.0, -8.0, 6.0)
    st.amb_sky = np.array((0.26, 0.28, 0.32)); st.amb_ground = np.array((0.17, 0.15, 0.12))
    st.haze_k = 0.0; st.beam = 0.0; st.exposure = 1.1
```

Render it with `R.Camera((0, 1.6, 8), (0, 1.8, -3), fov=50)` and `R.Torch((-3, 4, 6), (0, 1, -3), cone=25, intensity=0.5)`.

## Common problems

| You see | Cause and fix |
|---|---|
| `FileNotFoundError` when encoding or timing words | `ffmpeg` is not on the PATH; open a new terminal after installing it |
| `No module named paperstage` | you are using another Python; call `.venv\Scripts\python` |
| `waiting for ...paperstage.lock` | another render is running; a lock left by a dead process is taken over |
| `cannot decode amb/...` or `sound pool ... is empty` | the recordings are missing: set `PAPERSTAGE_SOUNDS`, or use `layers=sound.generated_layers` |
| `the script has N words, the timing M` | the script changed after timing: run `paperstage.words` again |
| `only N% of the script was heard` | wrong recording or wrong script |
| an OpenGL or context error at start | the machine offers no OpenGL 3.3, for example over some remote desktops; update the graphics driver |

## Not included, and where to get it

- **Music.** None is included. Use your own, or have one written with [AICompose](https://github.com/dziorke/aicompose)
  ([how](#music-for-your-videos)).
- **Sounds.** No recordings are in the package. `paperstage/SOUNDS.md` lists each file with its source page and licence
  (CC0 or public domain when fetched in December 2026). Check the page again before you publish.
- **A speech model.** None is included, and you need one only for narration. The wrapper was written for the
  command-line tool `audiocpp_cli`; [the research note on voices](docs/research/pace-and-voice.md) says which model
  family we looked at. Read the model's licence yourself before you earn money with it.
- **A reference voice.** Use only a voice you have the right to clone. A public recording is not consent. The donations
  folder of [Kyutai's tts-voices](https://huggingface.co/kyutai/tts-voices) holds volunteers' recordings under CC0.
- **VoiceFixer**, which restores the high frequencies: `pip install voicefixer` in an environment of its own, and point
  `restorer_python` at that Python.

## What is tested, and what is not

Tried on one computer (Windows 11, RTX 3080): the stage, the two sets from some of their cameras, word times, captions,
the sound mix with recordings, picture checks, a cut behind a foreground object, the portal test, joining and mastering
of existing recordings, the example film with and without a music file, the two Python examples on this page, and
`paperstage.sound` with an edit file and music (without sound events).

**Not tested:**

- The install steps on this page, followed from scratch.
- Music made with AICompose: the mix was tested with test tones only.
- `voice.make` with a real speech model and restorer.
- A cut through an opening (`transition(via="through_opening")`).
- `paperstage.sound` with an edit file that has sound events.
- Linux, macOS, AMD and Intel graphics.

Word times were compared with an earlier tool on two recordings: 94.5 % of words agreed within 2 frames.

## Research

Notes from working out how to make such videos, with the strength of the evidence marked:

- [Overview and main findings](docs/research/README.md)
- [Topics and titles](docs/research/topics-and-titles.md)
- [Opening and retention](docs/research/opening-and-retention.md)
- [Thumbnails](docs/research/thumbnails.md)
- [Pace and voice](docs/research/pace-and-voice.md)
- [Sound](docs/research/sound.md)

## How it was made

I made this with Claude, Anthropic's AI model: Claude wrote the code, I directed the work and judged the results.

## Licences

- Code: [GPL-3.0-or-later](LICENSE).
- Research texts in `docs/research/`: [CC BY-SA 4.0](docs/research/LICENSE-DOCS.md).
- Fonts: each under its own licence (SIL Open Font License 1.1 or Apache 2.0), with the text next to the font. See
  [the list](paperstage/fonts/SOURCES.md).
