# paperstage

*Your AI agent builds, films and cuts the paper film. You decide what it tells.*

**Make your coding agent film your story.** You say what it is about, the mood and the length. Your agent (Claude Code, Codex, Cursor
or another one that can edit files and run commands) plans the shots, writes the script, puts paper cards on a small lit 3D stage,
adds voice, captions and sound, renders the film, looks at its own frames and corrects them until you like it. You get a finished MP4,
upright or wide, and every card, word and second stays editable.

![Four frames of the first film: a paper gnome photo, a report and a note appear on an evidence board](docs/media/first_film.jpg)

It is for people who tell stories, explain things or need a short video for their channel, and who like to give directions without having to
know an editing program or Python. An example of how it goes:

> **You:** A 20-second Short about a garden gnome that disappeared. Funny, but filmed like a crime story.
>
> **Agent:** Plan: 1080x1920, the investigator's desk at night, 50 words. 0:00 title and the photo of the gnome, 0:04 the garden report,
> 0:09 a note "seen last: by the birdbath", 0:13 red strings, 0:17 the stamp STILL MISSING. The captions follow your voice. The story
> is invented, so I draw the gnome myself. Shall I start?
>
> **You:** Yes. ... Nice, but at 0:05 the note covers the photo.
>
> **Agent:** At 0:05 only 61 % of the photo could be seen. I moved the note 12 cm down and looked at the frames from 0:04 to 0:10: photo and
> report are free now. The new version is `out/gnome_v2.mp4`, version 1 is still there.

The agent sees single frames. It cannot hear, and it cannot feel whether a movement is right. You watch and decide, so expect a few rounds.

## Contents

- [Start with an agent](#start-with-an-agent)
- [What people can use it for](#what-people-can-use-it-for)
- [Compared with prompt-to-video generators](#compared-with-prompt-to-video-generators)
- [What it needs](#what-it-needs) and [installation](#installation)
- [First film](#first-film) and [writing a film by hand](#writing-a-film-by-hand)
- [The sets](#the-sets)
- [Music for your videos](#music-for-your-videos)
- [Commands](#commands) and [settings](#settings)
- [How it works](#how-it-works) and [adding your own set](#adding-your-own-set)
- [Common problems](#common-problems)
- [Your film and the rights](#your-film-and-the-rights)
- [Not included, and where to get it](#not-included-and-where-to-get-it)
- [What is tested, and what is not](#what-is-tested-and-what-is-not)
- [Research](#research), [how it was made](#how-it-was-made), [licences](#licences)

More: [instructions for agents](AGENTS.md), [all functions and the measurements of the sets](docs/reference.md), [recipes](docs/recipes.md).

## Start with an agent

1. Get this repository: `git clone https://github.com/dziorke/paperstage.git`
2. Open the folder `paperstage` in your agent and write:

   > Read AGENTS.md, set yourself up and tell me what works here. Then I want a film: ...

That is all. The agent installs the Python packages (about 350 MB, it should ask you first) and runs `python -m paperstage.doctor`, which
checks the graphics card, ffmpeg, the fonts, the sets and the sounds. A film works without any recording: captions
instead of a voice, and paper rustles made by the package.

Agents that read `AGENTS.md` or `CLAUDE.md` by themselves find the instructions without being told; for others the sentence above is enough.

**From any folder in Claude Code:** after the installation run

```
python -m paperstage.install_skill
```

This puts the skill `make-paper-video` into `~/.claude/skills`, with the place of this repository written into it. From then on a
request such as "make me a 30-second paper film about our bakery" is enough. `--to my-project/.claude/skills` installs it for one project only.

Good requests name the topic, the mood, the length, upright or wide, and who speaks. Bring your own photos if you have the rights to
them. Good corrections name a time: "at 0:05 the note covers the photo".

## What people can use it for

**Stories and mysteries.** An evidence board, documents, photos and strings, a house in the morning light.

> A 40-second Short about the lighthouse in our town that was moved 200 metres. True story; my sources are in sources.txt.

**Explaining something.** Cards that arrive exactly on the word that names them.

> Explain in 30 seconds why bread rises. Three cards, one for each step, friendly, no crime look.

**Your shop, club or game.** Your own pictures as paper cards, always in the same look.

> A 15-second announcement for our chess evening on Friday, with the photo in club.jpg.

## Compared with prompt-to-video generators

| | paperstage with an agent | A generator that turns a prompt into video |
|---|---|---|
| Changes | one card, one word or one second; the rest stays as it is | often a new generation, or an edit of the finished clip |
| Text in the picture | exact, letter by letter | better than it used to be, still worth checking |
| The look | the same set, light and cards in every film | can drift from clip to clip |
| What you see | paper: cards, photos, drawn things and silhouettes | filmed-looking people, places and action |
| Length | as long as your script | usually short clips that you join |
| Your own pictures | shown as they are | usually as a starting point for new ones |
| Time | seconds for stills, then several rounds until it is good | often a result within minutes |
| Where it runs | on your computer; the agent itself is usually an online service | usually online |
| Quality | depends on your agent and on your eyes | depends on the model |

If you want people who walk and talk, use a generator or a camera. This is for films made of paper that you want to shape, keep and make
more of.

## What it needs

| | |
|---|---|
| System | Windows. Tried on Windows 11 only. |
| Graphics | OpenGL 3.3. Tried with an NVIDIA RTX 3080 only. |
| An agent | one that can edit files and run commands and, best, look at pictures; or some knowledge of Python |
| Python | 3.13 or newer, from https://www.python.org/downloads/ |
| ffmpeg | `ffmpeg` and `ffprobe` on the PATH: https://ffmpeg.org/download.html, or `winget install Gyan.FFmpeg` |
| Git | to fetch the code: https://git-scm.com/download/win |
| Disk | about 350 MB for the Python environment, about 4 MB for this code and its fonts |

## Installation

Your agent can do this for you. In PowerShell, in the folder where you keep your projects:

```powershell
winget install Gyan.FFmpeg
git clone https://github.com/dziorke/paperstage.git
cd paperstage
py -3.13 -m venv .venv
.venv\Scripts\activate
python -m pip install -e .
python -m paperstage.doctor
```

Open a new terminal after installing ffmpeg. `-e` keeps the package in this folder, where the agent's instructions and the skill are.
`doctor` ends with an error if films cannot be made yet, and says what to do.

## First film

Make a folder for your films next to `paperstage` and render the example from there, with the environment still active:

```powershell
mkdir ..\my-films
cd ..\my-films
python ..\paperstage\examples\first_film.py
```

The result is `out\first_film.mp4`: eight seconds, 1080x1920, about a garden gnome that left home (invented). Next to it,
`out\first_film_sheet.png` shows four of its frames. The film needs no voice and no downloaded sounds: the captions have
hand-set times, and the paper rustles and room tone are made by the package. It is deliberately quiet (-26 LUFS).

Look at it without rendering, and check the finished file:

```powershell
python -m paperstage.stills ..\paperstage\examples\first_film.py --at 0:05
python -m paperstage.checks out\first_film.mp4
```

The first command writes the frame to `out\stills\first_film_at.png` and prints what is there:

```
0:05.0 (frame 150)
  card     photo  x 105-481, y 522-960, 8% of the picture, 100% of it visible
  ...
  captions ONLY ONE CLUE:  x 392-686, y 1333-1381
  spoken   ONE
  sound    brush paper at 0:05.3
```

## Writing a film by hand

A film is a normal Python file, kept outside this repository. This is what your agent does, and you can do it yourself or change what it
wrote. The pattern is always the same: build a stage, write `picture(frame_number)`, hand it to the encoder.
`examples/first_film.py` is a complete one, [AGENTS.md](AGENTS.md#the-shape-of-a-script) has a shorter one with cards that fly in.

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
| `Stage(size=, scale=, ctx=)` | a new stage; every further stage in a film needs `ctx=first_stage.ctx` |
| `st.card(sprite, x, z, width, y=, yaw=, tilt=, roll=, bend=, name=)` | stands a picture on the stage; units are metres, the camera looks towards -z |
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

All functions with their arguments, units and defaults are in the [reference](docs/reference.md).
How to turn a card over, hinge a door, fade between two states and leave out parts of a set: [recipes](docs/recipes.md).

## The sets

![Seven sets: a desk at night, a living room with a television, a wooden house, a shopping street, a filling station, a snow slope, a campfire at the edge of a forest](docs/media/sets.jpg)

A set is a ready place with its light and its cameras. Load it by name:

```python
house = stage.load_set("clapboard_house_day")
house.light(st)
cards = house.build(st)
camera = house.move("hook", st, dur=4.0)            # or house.camera("wide", st) for a fixed one
frame = st.render(f, f / 30, camera(f / 30), house.torch())
```

| Set | Place | Upright cameras | Wide cameras | Its lamp |
|---|---|---|---|---|
| `investigator_desk` | a desk at night with a cork board | `wide`, `push_board`, `top_down`, `rack` | the same | `lamp()` |
| `living_room_1987` | a living room at night, lit by a television; your picture can be on its screen | `wide`, `push_tv`, `screen`, `lateral` | `wide`, `push_tv` | `tv_light()` |
| `clapboard_house_day` | a wooden town house on a summer morning | `hook`, `wide`, `door`, `side` | `wide` | `torch()` |
| `shop_street_dusk` | a Brazilian shopping street of the 1960s with a bus | `wide`, `push_window`, `lateral` | `wide` | `torch()` |
| `gas_station_1934` | a small filling station at night with an old car | `wide`, `push_pump`, `car` | `wide` | `torch()` |
| `snow_slope_night` | snow and mountains in the moonlight, with footprints if you like | `wide`, `high`, `low` | the same | `torch()`, a flashlight; `torch(0)` = moon only |
| `forest_edge_night` | a campfire under a big tree | `wide`, `approach`, `low_up_trunk`, `emerge` | the same | `fire(t)`, flickers with the time |

A camera is a start and an end; `move` goes from one to the other, `camera(name, st, u=0.5)` stands still on the way. Your own is
`stage.Move(dict(eye=, target=, fov=), dict(...), seconds)`. `python -m paperstage.sets.<name>` draws a picture of a set next to its file.

## Music for your videos

Any music file that ffmpeg reads and that you have the right to use will do:

```python
film.make("out.mp4", frames, picture, voice="vo.mp3", music="track.wav")
```

or, to hear it under the example:

```powershell
python ..\paperstage\examples\first_film.py --music track.wav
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

### What works here: `paperstage.doctor`

```powershell
python -m paperstage.doctor
python -m paperstage.doctor --voice voice.json --json
```

Draws a tiny test picture and checks ffmpeg, the fonts, the sets with their cameras, the recordings, the word timing and the settings.
`--voice` also checks the files named in a [narration config](#narration-paperstagevoicemake). It exits with code 1 if films cannot be made.

### Looking without rendering: `paperstage.stills`

```powershell
python -m paperstage.stills my_film.py
python -m paperstage.stills my_film.py --time 0:04-0:08 --count 9
python -m paperstage.stills my_film.py --at 0:05,0:07.5
python -m paperstage.stills out\my_film.mp4 --at 0:05
```

Puts frames of a film side by side in one picture, captions included, with the time below each. It runs the script up to `film.make` and draws only the frames you
ask for.

| Argument | Meaning |
|---|---|
| `film` | the script, or a finished video |
| `--at` | one or more times; for a script it also lists cards, titles, captions, the spoken word, the sound and what covers what |
| `--time` | a part of the film, `0:04-0:08` |
| `--count` | number of frames without `--at`, default 12 |
| `--out`, `--width` | the picture to write (default in `out\stills`: `my_film.png`, with `_at` or `_part` for these options, and `_video` for a finished video), and the width of each frame in px |
| `--json` | the list as JSON, in plain ASCII |

Give your cards names (`st.card(..., name="photo")`), or the list shows the line of the script that made them. `role="background"`
or `role="hidden"` says that a card may be covered, and it is not warned about. Words after `--` go
to the script.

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

Two to four words at a time, the spoken one in yellow. Writes an ASS subtitle file. In a script, `captions.ass(..., counts=[3, 2, 4])` sets the
groups by hand.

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
different length than the picture, loudness more than 1.5 LU from the target and a true peak of
-1 dBTP or more. The target is the one the film was made with, which `film.make` writes into the file; `--lufs` sets another, and files from
elsewhere are compared with -14. It exits with code 1 if anything is wrong. It does not replace watching the film.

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

### The skill, set pictures and tests

```powershell
python -m paperstage.install_skill
python -m paperstage.sets.clapboard_house_day
python tests\test_tools.py
python tests\test_portal.py
python tests\test_music.py
```

A set picture is written next to the set's file. Run the tests in this repository.

## Settings

Settings are in a text file `paperstage.toml`, in the folder of the film or in this repository. You need only the lines that you want to
change:

```toml
sounds = "D:/sounds"
ffmpeg = "D:/tools/ffmpeg/bin/ffmpeg.exe"
```

| Setting | Variable | Default | Meaning |
|---|---|---|---|
| `sounds` | `PAPERSTAGE_SOUNDS` | `sounds` in the current folder | folder with the recordings |
| `ffmpeg` | `FFMPEG` | `ffmpeg` from the PATH | the ffmpeg program; `ffprobe` is expected next to it |
| `lock` | `PAPERSTAGE_LOCK` | `paperstage.lock` in the temp folder | lock file that makes renders take turns |
| `frame` | `FRAME` | `1920x1080` | size of a `Stage` that is made without `size=` |
| `scale` | `SCALE` | `1` | pixels per design unit of a `Stage` without `scale=`, 2 = twice the resolution |

An environment variable wins over the files, and the file of the film over the one in this repository. Folders in a file are relative to it.
`python -m paperstage.doctor` shows which value is used and where it comes from.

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
| `stills`, `doctor` | looking at a film without rendering it, checking the computer |
| `checks` | picture and sound checks |
| `words` | word times |
| `sound`, `beds`, `foley` | mix, ambience, recorded hits |
| `voice/` | narration |
| `lock`, `settings` | one heavy job at a time; the settings file and the errors for missing things |

A frame goes like this: shadow maps for the two lights, the cards and meshes into a multisampled picture with a depth
buffer, depth of field, mist, a filmic tone curve, then the paper finish.

## Adding your own set

A set is a module in `paperstage/sets/`, loaded with `stage.load_set("name")`. The shipped sets provide `sprites()`,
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
| `ffmpeg was not found` | open a new terminal after installing it, or name it in `paperstage.toml` |
| `No module named paperstage` | you are using another Python; activate the environment or call `.venv\Scripts\python` |
| `waiting for ...paperstage.lock` | another render is running; a lock left by a dead process is taken over |
| `missing recording: ...` | use `layers=sound.generated_layers`, or download the recordings and set `sounds` in `paperstage.toml` |
| `--at` or stills differ from the film | `picture(f)` adds something up from frame to frame; calculate everything from `f` |
| `the script has N words, the timing M` | the script changed after timing: run `paperstage.words` again |
| `only N% of the script was heard` | wrong recording or wrong script |
| an OpenGL or context error at start | the machine offers no OpenGL 3.3, for example over some remote desktops; update the graphics driver |

## Your film and the rights

I am not a lawyer and this is no legal advice.

- **The program does not limit your film.** The GPL covers the program, not the films you make with it. The fonts may be used in films.
- **Everything you put in has its own terms**: photos, recordings, music, a voice. Keep a list of sources while you work; the agent should ask
  you where a file comes from.
- **A voice belongs to a person.** Clone one only with that person's consent.
- **True stories** need sources, and living people need fairness. The agent is told to invent no facts, quotes or documents.
- **Platforms ask about AI.** Rules on labelling differ and change; look at the current ones before you publish.

## Not included, and where to get it

- **Music.** None is included. Use your own, or have one written with [AICompose](https://github.com/dziorke/aicompose)
  ([how](#music-for-your-videos)).
- **Sounds.** No recordings are in the package. `paperstage/SOUNDS.md` lists each file with its source page and licence
  (CC0 or public domain when fetched in December 2026). Check the page again before you publish.
- **A speech model.** None is included, and you need one only for narration. The wrapper was written for the
  command-line tool `audiocpp_cli`; [the research note on voices](docs/research/pace-and-voice.md) says which model
  family we looked at. Read the model's licence yourself before you earn money with it. Example: the voices in my own films come
  from [Fish Audio Drama 3](https://huggingface.co/fishaudio/drama-3). Its community licence (as I read it in December 2026)
  allows commercial use below a yearly income limit and asks products that use the model to show "Built with Fish Audio".
- **A reference voice.** Use only a voice you have the right to clone. A public recording is not consent. The donations
  folder of [Kyutai's tts-voices](https://huggingface.co/kyutai/tts-voices) holds volunteers' recordings under CC0.
- **VoiceFixer**, which restores the high frequencies: `pip install voicefixer` in an environment of its own, and point
  `restorer_python` at that Python.

## What is tested, and what is not

Tried on one computer (Windows 11, RTX 3080): the stage, the seven sets from all their cameras (still frames), word times, captions,
the sound mix with recordings, picture checks, a cut behind a foreground object, the portal test, joining and mastering
of existing recordings, the example film with and without a music file, the two Python examples on this page, and
`paperstage.sound` with an edit file and music (without sound events).

**Not tested:**

- The install steps on this page, followed from scratch.
- Music made with AICompose: the mix was tested with test tones only.
- `voice.make` with a real speech model and restorer. It needs a speech program, its model, a reference voice with its transcript, and VoiceFixer.
- A cut through an opening (`transition(via="through_opening")`).
- `paperstage.sound` with an edit file that has sound events.
- Linux, macOS, AMD and Intel graphics.

Word times were compared with an earlier tool on two recordings of 50 seconds: 93.7 % of 256 words agreed within 2 frames, the worst was
18 frames apart. Which of the two was right I did not check there by ear.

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
