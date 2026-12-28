# Reference

Every function that a film script calls, with its defaults. This page is made from the source code by
`python docs/make_reference.py`; do not edit it by hand. How a film is put together is in [AGENTS.md](../AGENTS.md).

- A **sprite** is a picture with transparency: a float32 array (height, width, 4), 0 to 1, colours multiplied by alpha.
- A **frame** is a finished picture: a uint8 array (height, width, 3), RGB. Time in films is counted in frames from 0; second = f / fps.
- `**kw` of a function that puts up a card takes every option of `Card`.

## Stage, cards, light and camera: `stage`

The camera looks towards -z, y is up, the floor is y = 0.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `load_set(name)` | name: text | the set's module | A set from paperstage/sets by name: a module with build(st), light(st), camera(), move() and its lamp |
| `set_names()` |  | list of names | The names that load_set knows |
| `Stage(size=None, scale=None, msaa=4, moon_res=4096, torch_res=2048, mist_res=None, ctx=None)` | size, mist_res: (w, h) px; moon_res, torch_res: px | the object | size: design (w, h), (1080, 1920) for upright videos; default is the setting `frame`, else 1920x1080. scale: pixels per design unit, default is the setting `scale`, else 1 (2 = 4K). A film with several stages needs ctx=first_stage.ctx for all others: only one context can draw at a time |
| `st.card(sprite, x, z, width, **kw)` | sprite: sprite; x, z, width: metres | the Card | Stands a sprite on the stage, the middle of its bottom edge at (x, z); kw is every option of Card, such as y, yaw, tilt=90 (lying flat), roll, name. The height follows from the sprite. st.cards lists what is drawn: take a card out and it is gone |
| `Card(sprite, x, z, width, y=None, yaw=0.0, tilt=0.0, roll=0.0, bend=0.03, curl=0.0, sink=0.02, thick=0.008, layers=6, back=(0.86, 0.84, 0.79), edge=(0.95, 0.94, 0.9), emit=0.0, trans=0.15, lit=1.0, foot_ao=1.0, shadow=True, foot=True, aniso=8.0, fill=1.0, glow=None, glow_col=(0.0, 0.0, 0.0), additive=False, name=None, role=None)` | sprite: sprite; x, z, width, y, sink, thick: metres; yaw, tilt, roll: degrees; back, edge: (r, g, b) 0-1; glow_col: (r, g, b) linear light, 1 = full; name: text | the object | A paper card from a premultiplied RGBA sprite. (x, z) is the middle of its bottom edge; it stands on the snow, sunk by `sink`. width in world units (height follows the sprite). yaw turns it (deg, + faces right), tilt leans the top back (deg), roll tips it sideways, bend bows the sides back, curl bows the top back. layers x thick = the paper body (a white edge between the printed front and the plain back) |
| `card.point(u, v, front=1.0)` | u, v: 0 to 1; front: 1 front, -1 back | (x, y, z) in metres | World position of sprite point (u, v) (0..1, v = 0 at the top), on the front (+1) or back (-1) face |
| `card.move_to(u, v, p)` | u, v: 0 to 1; p: (x, y, z) in metres | the card | Shift the card so sprite point (u, v) (mid-thickness) sits at world point p |
| `st.tube(pts, radius=0.006, color=(0.7, 0.06, 0.07), sides=8, gloss=0.15)` | pts: points in metres; radius: metres; color: (r, g, b) 0-1 | the mesh | A string or wire along points, e.g. from catenary() |
| `st.sphere(c, r, color=(0.78, 0.1, 0.1), gloss=0.9)` | c: (x, y, z) in metres; r: metres; color: (r, g, b) 0-1 | the mesh | A ball, e.g. the head of a pin, with its centre at c |
| `st.add_snow(**kw)` |  | the ground; its height(x, z) gives metres | Covers the ground with snow; takes every argument of Snow. Cards made afterwards stand on it |
| `Snow(extent=(-10, 10, -10.5, 4.5), res=(4096, 3072), slope=0.12, cm=1 / 125, exaggerate=1.6, lug=0.0, ripple=0.8, broad=1.0, prints=(), mesh_step=4)` | extent: (x0, x1, z0, z1) in metres; res: (w, h) px; slope: metres per metre; cm: metres | the object | Snow floor: a heightfield (R = height, G = compaction) computed once on the GPU (HEIGHT_FS), over extent (x0, x1, z0, z1), plus a broad slope rising away from the camera (y = slope * -z). prints: dicts {x, z, dir: (dx, dz) toe direction, side: +1/-1, pressure: -1 light .. 1 heavy, scale} |
| `st.shader_card(source, res, x, z, width, uniforms=None, speed=1.0, t0=0.0, aspect=None, **kw)` | res: (w, h) px; x, z, width: metres | the Card | A paper card whose print is a live shader (a fragment shader source), redrawn every frame. res = texture (w, h); the card's aspect (w / h) follows it unless aspect is given (the texture then stretches, e.g. a flame made wider than tall). t0 offsets the shader's clock (several cards of one shader then move apart). Defaults: unlit, no shadow, no foot |
| `st.render(f, t, cam, torch, read=True, clip_plane=(0, 0, 0, 0))` | f: frame number; t: seconds; cam: Camera; torch: Torch | a frame; copy() it before you draw on it | The finished picture of frame f at time t. The shadows of the distant light are kept between frames: after moving, adding or removing a card set st.moon_dirty = True |
| `st.read_depth()` |  | metres per pixel | Distance from the camera per output pixel of the last render (PH, PW), rows top-first; 1e4 = nothing |
| `Camera(eye, target, fov=38.0, focus=None, aperture=14.0, max_coc=20.0, near=0.05, far=60.0, up=(0, 1, 0))` | eye, target: (x, y, z) in metres; fov: degrees, vertical; focus, near, far: metres; max_coc: px; up: direction | the object | Where the picture is taken from: eye looks at target. focus: distance that is sharp (default the target); aperture: how fast the rest blurs, 0 = all sharp; max_coc: largest blur |
| `Move(a, b, dur, ease=0.5, clamp=True)` | a, b: dict; dur: seconds; ease: 0 to 1 | the object | A camera move between two presets: start dict and end dict with eye, target, fov and optional focus / aperture / max_coc. u(t) = mix of linear and smoothstep by `ease` (0 = constant speed, for transitions) |
| `Path(keys, ease=0.65)` | keys: list of (seconds, value); ease: 0 to 1 | the object | Keyframed value (float or vec3): Catmull-Rom through the keys. ease = how much of a slow-in/slow-out is applied over the whole path (0 = linear speed, 1 = full smoothstep); a mix keeps it moving from frame 0 |
| `Hermite(keys)` | keys: list of (seconds, value, speed) | the object | Keyframed value with exact velocities: keys (t, value, velocity), cubic Hermite between them. For camera moves that must leave or enter a cut at a given speed (see transition()) |
| `Torch(pos, aim, cone=13.0, color=(1.0, 0.74, 0.46), intensity=18.0, size=0.1, rng=25.0, point=False)` | pos, aim: (x, y, z) in metres; cone: degrees, half angle; color: (r, g, b) linear light, 1 = full; size, rng: metres | the object | Spot light: position, aim point, cone half-angle (deg), colour * intensity (falls off as 1/d^2). point=True: an open flame / bare bulb instead. It lights evenly all around, and its shadows are cast inside a wide 150 deg frustum around the aim (aim it at what should get shadows; outside it, no shadows) |
| `catenary(p0, p1, sag, n=48)` | p0, p1: (x, y, z) in metres; sag: metres | points for tube() | A hanging string between two 3D points; sag in world units at the middle |
| `ease(x)` | x: 0 to 1 | 0 to 1 | Slow start and slow end: 0 to 1 becomes 0 to 1; values outside are cut |
| `smoother(x)` | x: 0 to 1 | 0 to 1 | Like ease, with a softer start and end |
| `translate(p)` | p: (x, y, z) in metres | 4x4 matrix | Moves by p: card.model = translate((0, 0.3, 0)) @ card.model lifts a card by 30 cm |
| `rot_x(a)` | a: radians | 4x4 matrix | Rotation about the x axis (tips forwards and back) |
| `rot_y(a)` | a: radians | 4x4 matrix | Rotation about the upright axis |
| `rot_z(a)` | a: radians | 4x4 matrix | Rotation in the plane of the picture, counter-clockwise |

## The finished file: `film`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `make(path, frames, picture, *, fps=30, crf=18, captions=None, events=(), voice=None, voice_start=0.0, sound=True, layers=None, loudness=-14, music=None, music_lufs=-28)` | path, voice, music: file; frames: number of frames; picture: function: frame number -> frame; fps: frames per second; captions: text from captions.ass; events: list of dicts; voice_start: seconds; loudness, music_lufs: LUFS | (LUFS, true peak dBTP), or None without sound | Render frames 0..frames-1 with picture(f), burn captions, mix the sound. events: see sound.py; voice_start: where in the recording the video begins, s |
| `contact_sheet(frames, path, cols=3, width=640, labels=None)` | frames: list of frames; path: file; width: px; labels: list of texts | nothing | Frames side by side in one picture, each `width` px wide. labels: one text per frame, in a strip below it |
| `read_frames(path, width=None)` | path: file; width: px | frames, one after another | The frames of a video as uint8 RGB, one after another; width scales them down |

## On top of the picture: `overlay`

Places are px in the finished picture, (0, 0) is the top left corner.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `Title(lines, y, size=110, x=None, width=960, start=0, every=2, seed=0, accent=True, restless=6, frame_width=1080)` | lines: text or list of texts; y, size, x, width, frame_width: px; start: frame number; every: frames per letter; seed: whole number; restless: frames | the object | Ransom lettering on screen. lines: one or more strings, each shrunk to `width` px if needed. The letters land one after another from frame `start`, `every` frames apart (every=0: all there at once), and shift a hair every `restless` frames as in stop motion |
| `title.draw(frame, f)` | frame: frame; f: frame number | a frame | Draws the title onto frame number f, in place; returns the frame |
| `Sticker(sprite, x, y, start=0, end=None, scale=1.0, angle=0.0, pop=True, name=None)` | sprite: sprite; x, y: px; start, end: frame number; angle: degrees; name: text | the object | One sprite on the picture between two frames: lands at `start`, is gone from `end` on |
| `sticker.draw(frame, f)` | frame: frame; f: frame number | a frame | Draws it onto frame number f if it is there now, in place; returns the frame |
| `put(frame, sprite, x, y, scale=1.0, angle=0.0, alpha=1.0, anchor=(0.5, 0.5), shadow=0.35, drop=(5, 8), blur=6.0)` | frame: frame; sprite: sprite; x, y, blur: px; angle: degrees; alpha, shadow: 0 to 1; anchor: (u, v) 0 to 1; drop: (x, y) px | a frame | Lay a sprite on a uint8 or float RGB frame, in place, its anchor point at (x, y). angle in degrees, clockwise. shadow = darkness of the soft shadow, moved by drop px |
| `land(u, frames=5)` | u, frames: frames | a scale factor | Size of something slapped onto the picture, u frames after it appears: comes in large, dips a little, rests at 1 |

## Captions: `captions`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `ass(tokens, times, size=(1080, 1920), y=None, letters=None, hold=HOLD, counts=None)` | tokens: list of words; times: list of seconds; size: (w, h) px; y, letters: px; hold: seconds; counts: words in each group | text for film.make(captions=) | The subtitle file as text. tokens: words as shown; times: their starts in s on the video's clock. y: middle of the line, px; letters: font size, px. Defaults sit below the middle of the frame. counts: how many words are shown together, e.g. [3, 2, 4]; by default two to four, by the punctuation |
| `excerpt(script, timing, first=0, last=None)` | script: text; timing: the contents of timing.json | (words, their times in seconds) | Tokens and times (s, counted from the recording's start) of script lines first..last (from 0, last included) |
| `burn(video, text, output, crf=17)` | video, output: file | nothing | Captions onto a finished video; the sound is copied |

## Paper things: `paper`

All return sprites. A card on the stage is as wide as you say in metres; the px only decide how sharp it is.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `photo_print(picture, label=None, w=420, seed=0, label_size=None)` | picture: sprite; label: text; w, label_size: px; seed: whole number | a sprite | A square-ish instant print: picture (a sprite, filled to the window), white border, typed label below |
| `document(title=None, subtitle=None, w=760, h=1000, seed=0, rows=16, note=None)` | title, subtitle, note: text; w, h: px; seed: whole number | a sprite | A torn page: heading, double rule, then grey bars in place of text (nothing invented to read) |
| `cut_out(sprite, edge=8, seed=1, white=(0.93, 0.91, 0.86))` | sprite: sprite; edge: px; seed: whole number; white: (r, g, b) 0-1 | a sprite | The sprite as if cut from paper with scissors: a margin about `edge` px wide in the tone `white` (0..1). The canvas grows by edge + 6 px on every side |
| `sheet(w, h, color=CREAM, seed=0, tear=2.0)` | w, h, tear: px; color: (r, g, b) 0-255; seed: whole number | a sprite | A torn piece of paper about w x h px, on a slightly larger canvas |
| `print_on(base, sprite, x, y)` | base, sprite: sprite; x, y: px | the sheet | Print a sprite onto a sheet, in place: it never reaches past the paper. Returns the sheet |
| `tag(words, size=56, color=YELLOW, ink_color=BLACK, font='cond', weight=500, seed=None)` | words: text; size: px; color, ink_color: (r, g, b) 0-255; seed: whole number | a sprite | A torn strip with one line of text |
| `dark_tag(words, size=56, **kw)` | words: text; size: px | a sprite | The same strip in black with white letters |
| `ransom(line, size=120, seed=0, accent=False)` | line: text; size: px; seed: whole number | a sprite | A whole line of cut letters as one sprite (for a card in the set; for the screen see overlay.Title) |
| `rubber_stamp(words, size=80, color=(160, 28, 32), seed=0)` | words: text; size: px; color: (r, g, b) 0-255; seed: whole number | a sprite | Capitals in a double frame with patchy ink |
| `pin(d=56, color=(196, 30, 34))` | d: px; color: (r, g, b) 0-255 | a sprite | The head of a push pin from the front |
| `tape(w=150, h=44, seed=0, color=(226, 214, 172))` | w, h: px; seed: whole number; color: (r, g, b) 0-255 | a sprite | See-through tape with toothed ends |
| `pen_stroke(points, width=9, color=(226, 70, 44), seed=0, upto=1.0)` | points: points in px; width: px; color: (r, g, b) 0-255; seed: whole number; upto: 0 to 1 | (sprite, x, y) | A felt-pen line through points (px), drawn up to the share `upto` of its length. Returns (sprite, x, y): lay the sprite with its top-left corner at (x, y) |
| `pen_ring(cx, cy, rx, ry, **kw)` | cx, cy, rx, ry: px | (sprite, x, y) | A hand-drawn ring round something; its ends overlap |

## Drawn props: `props`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `hooded_bust(w=300, h=420, seed=0)` | w, h: px; seed: whole number | a sprite | Head-and-shoulders of a hiker in a parka with the hood up, as one dark silhouette (no face features): the hood dome runs straight into broad sloping shoulders, so it never reads as a dot over a half-disc. seed varies the turn of the head, the hood peak, the parka tone and the backdrop a little |
| `case_folder(w=620, h=440, label=None)` | w, h: px; label: text | a sprite | A case folder with tie strings and a stamped label box (generic, no real document); label is typed into the box |
| `hiker_standing(seed=0, pose='walk', skis=True, flag=None, h=640, poles=True)` | seed: whole number; h: px | (sprite, info) | A hiker in a parka with the hood up, backpack, as one dark paper silhouette; feet on the sprite's bottom edge. pose "walk": profile walking right on skis with a pole planted ahead (a row of these reads as 'heading off'); "stand": frontal, arms down, skis held upright at the side; "hold": frontal, both hands forward at chest height (something can be put in them: hands_uv in the returned info) |
| `diary_page(quote, w=900, h=1180, seed=4, before=4, after=3, highlight=True, size=64)` | quote: text; w, h, size: px; seed: whole number | (sprite, info) | A lined notebook page: `before` lines of scribble, the quote written out in the hand font (wrapped), a yellow marker stripe behind it if highlight, then `after` scribble lines. Returns (sprite, info) with info["quote_box"] = (u0, v0, u1, v1) of the highlighted block on the sprite (for a camera to aim at) |
| `polaroid_person(name=None, seed=0, w=420)` | name: text; seed: whole number; w: px | a sprite | A polaroid of a hooded silhouette (hooded_bust) with a typed name under it |
| `index_card(lines, w=720, size=40, seed=2, red_rule=True)` | lines: list of texts; w, size: px; seed: whole number | a sprite | A white index card with typed lines (first line on the red rule) |
| `kraft_tag(words, size=40, seed=1)` | words: text; size: px; seed: whole number | a sprite | A brown shipping tag (clipped corners, reinforced hole, a loop of string) with typed text |
| `polaroid_blank(w=420, seed=0)` | w: px; seed: whole number | a sprite | An empty polaroid frame: white border, a blank pale window, no caption |
| `polaroid_slot(w=420)` | w: px | a sprite | A missing print: a dashed chalk outline in polaroid proportions (transparent inside) |
| `chapter_card(num='1', title='THE LETTER', w=1100)` | title: text; w: px | a sprite | Chapter title card: a red numeral block, a dot, the title in condensed caps. Paper version of the chapter card |
| `paper_radio(w=900, seed=2)` | w: px; seed: whole number | a sprite | A little tin radio seen from the front (grille, dial with ticks and a red needle, two knobs) with a telescopic antenna sticking up out of the top left. Lay it flat; the antenna points away from the viewer |
| `paper_camera(w=620, seed=1)` | w: px; seed: whole number | a sprite | A small rangefinder camera from the front: black leatherette body, silver top plate with two windows and a shutter button, a big lens with rings |
| `question_paper(w=360, seed=5)` | w: px; seed: whole number | a sprite | A red paper scrap with a big cream "?" cut on it |
| `medal_star(w=300)` | w: px | a sprite | A plain brass five-point star medal on a red ribbon (generic: no emblem, no state symbol). Tall sprite |
| `medal_round(w=300)` | w: px | a sprite | A plain silver round medal (pearled rim, ring, empty field) on a grey-blue ribbon. Tall sprite |
| `speech_bubble(lines=('WHO IS', 'THERE?'), w=760, size=None)` | lines: list of texts; w, size: px | a sprite | A comic speech bubble on a cut card: cream bubble, dark outline, tail down-left, marker caps |
| `music_note(kind='crotchet', w=240, seed=1)` | w: px; seed: whole number | a sprite | A single paper-cut music note (black on a cut white margin): crotchet, quaver or beamed pair |
| `quote_card(lines, attribution, w=900, size=58, seed=2)` | lines: list of texts; attribution: text; w, size: px; seed: whole number | a sprite | A cream quote card, italic serif quote, a typed attribution line under it |
| `note_card(lines, w=760, size=46, seed=3, holes=True, filler=3)` | lines: list of texts; w, size: px; seed: whole number | a sprite | A typed report sheet, carbon-blue type, two punched holes at the left, `filler` lines of unreadable scribble |

## Drawing your own sprites: `ink`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `draw(w, h, paint, ss=1)` | w, h: px | a sprite | A w x h sprite painted by paint(context) in w x h units. ss = supersampling per side |
| `load(path)` | path: file | a sprite | An image file as a sprite |
| `colour(rgb)` | rgb: (r, g, b) 0-255 | three numbers 0-1 for cairo | 0..255 triple -> three floats for cairo |
| `linear(x0, y0, x1, y1, stops)` | x0, y0, x1, y1: px | a cairo pattern | Gradient along a line. stops: (offset 0..1, rgb) or (offset, rgb, alpha) |
| `radial(cx, cy, r0, r1, stops)` | cx, cy, r0, r1: px | a cairo pattern | Gradient from a circle of radius r0 out to r1; stops as in linear |
| `round_rect(c, x, y, w, h, r)` | c: cairo context; x, y, w, h, r: px | nothing | Adds the path; fill or stroke it yourself |
| `opaque(rgb)` | rgb: (h, w, 3) array, 0-1 | a sprite | (h, w, 3) colour 0..1 -> sprite without transparency |
| `over(dst, src, x, y)` | dst, src: sprite; x, y: px | a sprite | Lay src on dst with its top-left corner at (x, y), in place, cut off at dst's border. Returns dst |
| `turn(sprite, degrees, scale=1.0)` | sprite: sprite; degrees: degrees | a sprite | The sprite rotated clockwise about its middle, on a canvas just large enough |
| `fit(sprite, width)` | sprite: sprite; width: px | a sprite | The sprite scaled to `width` px |
| `trim(sprite, margin=0)` | sprite: sprite; margin: px | a sprite | Cut off fully transparent borders |
| `noise(w, h, cell, seed, octaves=3)` | w, h, cell: px; seed: whole number | (h, w) array, about -1 to 1 | Smooth noise, about -1..1; cell = size of the coarsest blobs in px |
| `to_bytes(sprite, background=(0, 0, 0))` | sprite: sprite; background: (r, g, b) 0-255 | a frame | Sprite on a plain background as uint8 RGB (for saving a look at it) |

## Text: `lettering`

Fonts: `anton` poster capitals, `cond` condensed, `slab` fat serif, `type` typewriter, `hand` handwriting, `marker` felt pen, `serif_i` italic serif.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `text(line, name, size, color=(20, 20, 20), pad=0, tracking=0, weight=None)` | line, name: text; size, pad, tracking: px; color: (r, g, b) 0-255 | a sprite | One line of text as a sprite. Its height is the font's line box plus pad on both sides, whatever the letters, so lines set below each other keep their baselines. tracking = extra px between letters |
| `font(name, size, weight=None)` | name: text; size: px | font | A font from FONTS; size in px, weight only for cond and hand |

## Sound: `sound`

`events` for `film.make` are dicts, each with a `frame` from 0:

- `{"type": "brush", "frame": 40, "material": "paper"}`: a rustle when a card lands; `paper` or `cloth`, optional `gain_db`
- `{"type": "bed", "frame": 0, "set": "investigator_desk"}`: ambience from here on, needs the recordings; names: `BED_LEVELS` in `paperstage/beds.py`; `None` = silence
- `{"type": "air", "frame": 0, "speed": [0.1, 0.2]}`: the camera moving through air, metres per second for each frame, needs the recordings

| Call | Units | Returns | What it is |
|---|---|---|---|
| `generated_layers(frames, fps, events, seed=7)` | frames: number of frames; fps: frames per second; events: list of dicts; seed: whole number | stems for film.make(layers=) | Stand-in stems that need no recordings: a very quiet made-up room tone and a made-up rustle for every "brush" event (other events are ignored). For the example and for drafts; the recorded beds and foley of render_layers sound far better. Use it as the layer_renderer of mux() |
| `render_layers(frames, fps, events, seed=7, picker=None, *, recordings=None)` | frames: number of frames; fps: frames per second; events: list of dicts; seed: whole number | stems for film.make(layers=) | Return (bed plus air, brushes plus whooshes) as two equal-length stereo float32 stems |
| `stems(layers, frames, fps, events)` | frames: number of frames; fps: frames per second; events: list of dicts | (bed, foley) | What a function for film.make(layers=) gives, checked: (bed, foley), two float arrays of shape (n, 2) with n = round(frames * 48000 / fps) samples, 1.0 = full scale. The bed goes down under the voice, the foley does not |
| `check(frames, events=(), voice=None, music=None, recorded=True)` | frames: number of frames; events: list of dicts; voice, music: file | nothing | Stops with an explanation if a mix cannot work, before a long render. recorded: the stems come from render_layers, which needs the recordings of the events |
| `measure(path)` | path: file | (LUFS, true peak dBTP) | Return integrated LUFS and true peak dBTP from FFmpeg ebur128 |

## Word times: `words`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `read_audio(path)` | path: file | audio, 16 kHz mono | A recording as the samples that timing() wants; anything ffmpeg reads |
| `timing(samples, text, fps=FPS, sounds=None)` | samples: audio, 16 kHz mono; text: text; fps: frames per second | the contents of timing.json | The contents of timing.json |

## Checks: `checks`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `layout(boxes, size, margin=0.03)` | boxes: dict of (x0, y0, x1, y1) px; size: (w, h) px; margin: share of the width | list of problems | Problems in {name: box} for things that are on screen together (overlay.Title and Sticker have a .box) |
| `video(path, loudness=None)` | path: file; loudness: LUFS | (problems, facts) | All checks on a file: (problems, facts). loudness: the wanted LUFS; without it the target that film.make wrote into the file, and for other files -14 |

## Hidden cuts: `passage`

A plain cut needs none of this. The rules of a hidden one are in the docstring of `transition` in `paperstage/passage.py`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `Shot(build, cam, torch, dur, start=0.0, cut=None, name='shot')` | cam: Camera; torch: Torch; dur, start, cut: seconds; name: text | the object | One side of a transition(). build(st) fills a fresh Stage (set + props + lights); cam(t) -> Camera; torch(t) -> Torch; dur = last time rendered (s). For shot B, start = the cut instant in B's own time (its first frame is one frame later). For shot A, cut = the time of A's last frame (behind_foreground needs it; through_opening finds it from the cover and only needs A's camera to keep its cut speed around there) |
| `transition(a, b, via='through_opening', cover=12, fps=30, size=None, write=None, plate=None, plate_anim=None, foreground=None, fg_dist=0.35, dark=48, max_depth=3.5, thr=0.92, plate_frames=3, plate_thr=0.995, tol=0.02, turn_tol=1.0, diff_tol=1.0, peak=0.97, cover_range=(10, 20), check=True, log=print, enter=None, shell=None, leak_tol=24, leak_from=0.1, sound=None, opening_b=None, portal=None, onwards=())` | a, b: Shot; cover: frames; fps: frames per second; size: (w, h) px; fg_dist: metres | report | The standard cut between two diorama shots: hidden inside a shared PLATE, the camera never stops |
| `portal(A_opening, B_exit)` |  | a Portal for transition(portal=) | Link A_opening=(local XY polygon, entry pose) to the matching B_exit pose |

## One render at a time: `lock`

| Call | Units | Returns | What it is |
|---|---|---|---|
| `gpu_lock(name='render')` | name: text | for a `with` block | Hold the lock for the length of a `with` block; waits while someone else has it |

## The sets

`place = stage.load_set("name")` gives a module; `place.light(st)` and `cards = place.build(st)` put it on a stage. Each has
`camera(name, st, u=0.0, **kw)`, a preset as a fixed `Camera` (u = 0 to 1 along a move; kw changes eye, target, fov, focus ...),
and `move(name, st, dur, ease=0.5, clamp=True)`, the move as a function: seconds -> `Camera`. `python -m paperstage.sets.<name>` draws a picture of it.

The measurements are metres: x to the right, y up, z towards the camera. "Shows there" is width x height of the picture at the point the camera
looks at. Any other camera is `stage.Move(dict(eye=, target=, fov=), dict(...), seconds)`. The parts are the names in the dict that `build` returns;
`st.cards.remove(cards["name"])` leaves one out ([recipe](recipes.md#leave-out-parts-of-a-set)). `{k}` in a name stands for a number; `print(list(cards))` shows them all.

### `clapboard_house_day`

A narrow New England clapboard town house on a summer morning, 1890s. Contains: a two-and-a-half-storey gable-front house in drab clapboard with cream trim and dark shutters (`FACADE_Z`), a panelled front door up three steps (`DOOR_X`), the long left side wall running back with a side door (`SIDE_Z`), whose wooden screen leaf can stand ajar (`build(side_open=deg)`), a picket fence with a gate gap, a brick sidewalk and a dirt street, two neighbour houses, a small barn behind, trees, a pale morning sky. No people, no story props, no text.

Cameras: upright `hook`, `wide`, `door`, `side`; wide `wide`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `build(st, S=None, side_open=0.0, fence=True)` | st: stage; side_open: degrees | dict of the set's cards | side_open: degrees the side door's screen leaf stands open (0 = shut) |
| `torch(k=1.0, aim=None)` | aim: (x, y, z) in metres | a Torch | A warm patch of low sun; on by day it only lifts the thing the shot is about |
| `light(st)` | st: stage | nothing | Morning sun from the front left, so the street front and the side wall are both lit; soft sky fill |

| Measurement | |
|---|---|
| Ground | y 0, flat |
| House front | z -2, x -3 to 3; walls 5.9 m high, ridge 8.7 m |
| Front door | middle x -1.75, 1.05 x 2.25 m, its sill at y 0.55; three steps in front of it |
| Left side wall | x -3, z -2 back to -11 |
| Side door | middle z -6.2, 0.95 x 2.1 m, its sill at y 0.55; the hinge of `cards['screen']` is at z -6.67 |
| Fence | z -0.35; the sidewalk and the street are in front of it |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `hook`, upright | (-4.60, 1.75, 8.60) to (-4.00, 1.75, 7.40) | (-1.25, 4.60, -3.00) to (-1.25, 4.40, -3.00) | 60 | 8.1 x 14.3 to 7.2 x 12.8 |
| `wide`, upright | (-2.40, 1.70, 11.50) to (-1.60, 1.70, 9.80) | (-0.60, 4.30, -3.00) to (-0.40, 4.20, -3.00) | 58 | 9.3 x 16.5 to 8.2 x 14.5 |
| `door`, upright | (-2.50, 1.75, 4.20) to (-2.20, 1.75, 2.60) | (-1.75, 1.95, -2.00) to (-1.75, 1.85, -2.00) | 50 | 3.3 x 5.8 to 2.4 x 4.3 |
| `side`, upright | (-6.20, 1.75, -2.20) to (-5.50, 1.70, -3.20) | (-3.00, 1.75, -6.20) to (-3.00, 1.65, -6.20) | 56 to 54 | 3.1 x 5.4 to 2.2 x 4.0 |
| `wide`, wide | (-3.20, 1.80, 10.50) | (-1.00, 3.20, -3.00) | 46 | 20.8 x 11.7 |

Parts: `sky`, `yard`, `walk`, `street`, `kerb`, `barn`, `nb_l`, `nb_r`, `tree_a`, `tree_b`, `tree_c`, `side`, `roof`, `facade`, `screen`, `step{k}{yaw}`, `tread{k}{yaw}`, `fence_l`, `fence_r`.

### `forest_edge_night`

The edge of a snowy forest at night, with a campfire. Contains: nearly flat snow (footprints optional), a dark cloudy paper sky, three paper tree lines that fade into mist, one big paper cedar in front, two smaller spruces, a small campfire at the cedar's foot (a flame shader on two cards, a paper log-and-stone base, a flickering point light), the cold night rig and camera presets for 16:9 and 9:16. No story props: the film script adds them.

Cameras: upright `wide`, `approach`, `low_up_trunk`, `emerge`; wide `wide`, `approach`, `low_up_trunk`, `emerge`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `cedar_gap(w_m, h_m, hole_w, hole_h, px_per_m=420, seed=7)` | w_m, h_m, hole_w, hole_h: metres; px_per_m: px per metre; seed: whole number | a cover for transition(opening=) | through_opening cover for this set (pass as opening=FE.cedar_gap): the dark slit sheet of passage.dark_gap_sprite dressed as the cedar's shadowed boughs (dark green-black, bough strokes, a few snow flecks), so shot B seems to fly out from between the cedar's branches. Same return as dark_gap_sprite |
| `build(st, S=None, prints=(), res=(5504, 4096), burning=True, fire_width=1.0)` | st: stage; res: (w, h) px | dict of the set's cards | Snow floor, sky, tree lines, the cedar, two spruces, the campfire (burning=False leaves only a cold fire ring; fire_width scales the flames). Returns the set's cards (cards['flames'] = the flame shader cards when burning=True, cards['flame'] the middle one) |
| `fire(t=0.0, k=1.0)` | t: seconds | a Torch | The campfire as the film's torch: an all-round point light just above the logs, flickering (two slow sines + a fast one; t in seconds). It lights the snow all round and the cedar's trunk; its shadow frustum is aimed forward-down, so props between the fire and the camera throw shadows toward the lens |
| `light(st)` | st: stage | nothing | Cold overcast night: a weak high moon behind-right (soft, cool), a little cool fill so the cards facing the camera still read, blue ambient, haze, and mist that lies between the tree lines. The fire is the torch |

| Measurement | |
|---|---|
| Ground | snow, about y = 0.03 * -z; `st.snow.height(x, z)` gives it exactly, and a card without `y=` stands on it |
| Snow floor | x -13 to 11, z -12 to 4.5 |
| Place for story things | around x 0, z -1.2 and nearer to the camera |
| Campfire | x -0.15, z -1.55 |
| Cedar | trunk at x 0.55, z -2.4, 2.7 m wide |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (-0.40, 1.35, 5.40) | (0.30, 1.45, -2.40) | 64 | 5.5 x 9.8 |
| `approach`, upright | (-0.20, 1.25, 6.00) to (0.10, 1.00, 1.20) | (0.45, 1.45, -2.40) to (0.50, 1.75, -2.40) | 64 | 5.9 x 10.5 to 2.6 x 4.6 |
| `low_up_trunk`, upright | (0.05, 0.25, -0.75) to (0.10, 0.32, -1.00) | (0.50, 1.50, -2.45) to (0.52, 1.65, -2.45) | 56 | 1.3 x 2.3 to 1.2 x 2.1 |
| `emerge`, upright | (1.30, 1.25, 2.60) to (0.81, 1.15, 1.09) | (-0.10, 0.95, -1.70) | 64 | 3.2 x 5.7 to 2.1 x 3.7 |
| `wide`, wide | (-0.60, 1.15, 4.40) | (0.30, 1.15, -2.40) | 40 | 8.9 x 5.0 |
| `approach`, wide | (-0.35, 1.05, 5.20) to (0.10, 0.95, 0.30) | (0.45, 1.25, -2.40) to (0.50, 1.50, -2.40) | 40 | 9.9 x 5.6 to 3.6 x 2.0 |
| `low_up_trunk`, wide | (0.02, 0.36, -0.95) to (0.10, 0.42, -1.25) | (0.50, 2.60, -2.45) to (0.52, 3.60, -2.45) | 46 | 4.1 x 2.3 to 5.2 x 2.9 |
| `emerge`, wide | (1.45, 1.10, 1.90) to (0.86, 0.99, 0.53) | (-0.10, 0.80, -1.70) | 40 | 5.1 x 2.9 to 3.2 x 1.8 |

Parts: `sky`, `sky_top`, `line_far`, `line_mid`, `line_near`, `spruce_a`, `spruce_b`, `cedar`, `firebase`, `flames`, `flame`.

### `gas_station_1934`

A small 1930s filling station at night. Contains: a dusk-to-night city sky, a far row of low brick buildings with a few lit windows, a small stucco filling station (`STATION_X`, `FACADE_Z`) with a generic roof sign ("FILLING STATION", "GAS · OIL", no brand), a lit office window and door, a closed service-bay door; a concrete apron with a pump island and two visible-glass gasoline pumps (`PUMPS`; lit globes reading "GAS", amber fuel in the glass cylinders, hoses), a gooseneck lamp post, a kerb and the street in front; a generic early-1930s sedan in paper (`CAR`, side view, front to the left, NO badge, NO plate). No figures and no story props: the film script adds anything else.

Cameras: upright `wide`, `push_pump`, `car`; wide `wide`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `build(st, S=None, car=True)` | st: stage | dict of the set's cards | Sky, far buildings, ground, station, island, pumps, lamp post, car. Returns the cards |
| `pump_point(cards, k=0)` |  | (x, y, z) in metres | World point at the glass cylinder of pump k |
| `torch(k=1.0)` |  | a Torch | The lamp post's bulb: a warm pool on the island, the pumps and the car's flank |
| `light(st)` | st: stage | nothing | City night: faint cool sky light, warm accents from the station, globes and the lamp (torch()) |

| Measurement | |
|---|---|
| Ground | y 0, flat |
| Station front | z -4, x -2.7 to 4.3, 5.4 m high |
| Pumps | x -1.9 and -0.9, z -1.3, 0.62 m wide |
| Car | middle x 2.05, z -0.55, 4.6 m long, 1.85 m high; the ground in front of it is free |
| Lamp post | x -3.5, z -1.5 |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (0.60, 1.60, 9.50) to (0.30, 1.60, 8.00) | (0.50, 2.40, -4.00) to (0.30, 2.40, -4.00) | 62 | 9.1 x 16.3 to 8.1 x 14.5 |
| `push_pump`, upright | (0.90, 1.60, 6.00) to (0.20, 1.70, 3.60) | (-0.60, 1.90, -1.30) to (-0.80, 2.00, -1.30) | 54 | 4.3 x 7.6 to 2.9 x 5.1 |
| `car`, upright | (4.60, 1.10, 3.60) to (4.00, 1.10, 2.80) | (1.20, 1.20, -0.80) to (0.80, 1.30, -0.80) | 56 | 3.3 x 5.9 to 2.9 x 5.1 |
| `wide`, wide | (0.40, 1.60, 9.00) | (0.60, 2.00, -4.00) | 50 | 21.6 x 12.1 |

Parts: `sky`, `city`, `back`, `station`, `ground`, `island`, `pump{k}`, `lamp`, `car`.

### `investigator_desk`

Investigator's desk. Contains: a dark plank floor, a dark wall, a wooden desk (top + front panel) with a worn leather blotter, a framed cork evidence board on the wall behind it, a paper desk lamp at the front-left corner that is the only practical light (a warm spot over the desk and up onto the board), a faint cool window light and camera presets for 16:9 and 9:16. No story props: the shot script adds them with the two helpers below.

Cameras: upright `wide`, `push_board`, `top_down`, `rack`; wide `wide`, `push_board`, `top_down`, `rack`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `build(st, S=None)` | st: stage | dict of the set's cards | Floor, wall, desk (top + front panel), cork board, lamp. Returns the set's cards; pin into cards['board'] |
| `lamp(k=1.0, t=None)` | t: seconds | a Torch | The desk lamp as the shot's torch (the set's one practical light). k = brightness; t = optional time for a barely-there mains flicker (keep None for stills) |
| `light(st)` | st: stage | nothing | Dark room rig: everything but the lamp (passed per frame as the torch, see lamp()) stays low. A faint cool window light from the upper right (the moon slot) keeps the board's top and the wall from going black, a very low warm ambient fills the shadows. No mist, no beam, no snow |
| `board_point(board, u, v, lift=0.0)` | board: card; u, v: 0 to 1; lift: metres | (x, y, z) in metres | World point on the board's cork face at sprite (u, v), lifted `lift` toward the room |
| `pin_to_board(st, board, sprite, u, v, width, roll=0.0, pin=True, pin_col=(0.74, 0.07, 0.07), lift=0.004, anchor=(0.5, 0.06), **kw)` | st: stage; board: card; sprite: sprite; u, v: 0 to 1; width, lift: metres; roll: degrees; pin_col: (r, g, b) 0-1; anchor: (u, v) 0 to 1 | the card; card.pin is the head of its pin | Pin a paper item (photo, typed report, map) to the board: its anchor point (default top-centre, just below the edge) sits on board point (u, v). roll tips it (deg). Returns the card; card.pin = the pin head (for strings) |
| `pin(st, board, u, v, color=(0.74, 0.07, 0.07))` | st: stage; board: card; u, v: 0 to 1; color: (r, g, b) 0-1 | (x, y, z) in metres | A bare pin in the cork (a string anchor). Returns the head position |
| `string_between(st, a, b, sag=0.006, color=(0.62, 0.05, 0.06), radius=0.0018)` | st: stage; a, b: (x, y, z) in metres; sag, radius: metres; color: (r, g, b) 0-1 | the mesh | Red string between two pin heads, nearly taut |
| `lay_on_desk(st, sprite, x, z, width, yaw=0.0, lift=0.0, **kw)` | st: stage; sprite: sprite; x, z, width, lift: metres; yaw: degrees | the card | Lay a paper item flat on the desk, centre at (x, z), turned yaw (deg). lift stacks it (m above the top) |

| Measurement | |
|---|---|
| Evidence board | x -0.8 to 0.8, y 0.98 to 1.98, z -0.93 |
| Cork inside the frame, for papers | u 0.045 to 0.955, v 0.07 to 0.93; 1.46 x 0.86 m |
| A paper 0.50 m wide on the board | covers 0.31 of u; 0.50 m of height are 0.50 of v |
| Desk top | y 0.765, x -0.9 to 0.9, z -0.60 to 0.30 (front edge) |
| Free desk beside the lamp, for lay_on_desk | x -0.55 to 0.85, z -0.55 to 0.25 |
| Floor and wall | y 0; wall at z -0.97 |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (0.15, 1.60, 3.30) | (0.00, 1.20, -0.60) | 60 | 2.5 x 4.5 |
| `push_board`, upright | (0.00, 1.40, 2.30) to (0.00, 1.48, 0.75) | (0.00, 1.32, -0.93) to (0.00, 1.48, -0.93) | 62 | 2.2 x 3.9 to 1.1 x 2.0 |
| `top_down`, upright | (0.00, 2.05, 0.05) to (0.04, 1.85, 0.00) | (0.00, 0.77, -0.14) to (0.04, 0.77, -0.15) | 50 | 0.7 x 1.2 to 0.6 x 1.0 |
| `rack`, upright | (0.30, 1.30, 1.25) to (0.26, 1.31, 1.15) | (-0.02, 1.15, -0.93) to (-0.02, 1.17, -0.93) | 62 | 1.5 x 2.7 to 1.4 x 2.5 |
| `wide`, wide | (0.25, 1.45, 2.60) | (0.00, 1.12, -0.60) | 38 | 4.0 x 2.2 |
| `push_board`, wide | (0.05, 1.32, 1.75) to (0.00, 1.46, 0.35) | (0.00, 1.30, -0.93) to (0.00, 1.46, -0.93) | 38 | 3.3 x 1.8 to 1.6 x 0.9 |
| `top_down`, wide | (0.00, 2.10, 0.12) to (0.05, 1.85, 0.06) | (0.00, 0.77, -0.12) to (0.05, 0.77, -0.13) | 38 | 1.7 x 0.9 to 1.3 x 0.8 |
| `rack`, wide | (0.40, 1.20, 0.95) to (0.34, 1.21, 0.86) | (-0.05, 1.12, -0.93) to (-0.05, 1.14, -0.93) | 44 | 2.8 x 1.6 to 2.6 x 1.5 |

Parts: `floor`, `wall`, `apron`, `desk`, `board`, `lamp`.

### `living_room_1987`

A 1987 living room at night, lit by a console TV. Contains: wood-panelled wall, brown shag carpet, a floor-standing wooden console TV on legs (no brand, a generic VHF channel dial 2-13) with a paper CRT screen card in front of its bezel, a VCR on top with a glowing clock display (`vcr_time`), rabbit-ear antenna, a side table with a glowing table lamp, a potted plant, a framed landscape print and the back of a velour sofa in the left foreground. The TV is the practical light: `tv_light(k)` = a cool spot from the screen into the room; the table lamp is a warm glow plus the stage's low directional slot.

Cameras: upright `wide`, `push_tv`, `screen`, `lateral`; wide `wide`, `push_tv`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `crt(content=None, w=870, h=645, seed=0, scan=0.22, vignette=0.55, tint=(0.94, 0.98, 1.06))` | content: sprite, None or "off"; w, h: px; seed: whole number; tint: (r, g, b), 1 = unchanged | a sprite for build(screen=) | Wrap a picture in the CRT screen look. content: premultiplied RGBA (any size, letterboxed to 4:3 over black), an (h, w, 3) RGB array, None (= static snow) or "off" (dark glass with a faint reflection). Returns the screen sprite (opaque inside a rounded rectangle) |
| `build(st, S=None, screen=None, screen_k=1.0, sofa=True, plant=True)` | st: stage; screen: sprite of crt(), None or "off" | dict of the set's cards | Room, TV (+ screen card), VCR, antenna, side table + lamp, plant, print, sofa. screen: a crt() sprite, None (static) or "off". screen_k = screen brightness. Returns the set's cards (cards['screen'] = the screen) |
| `tv_light(k=1.0, t=None)` | t: seconds | a Torch | The TV screen as the film's torch: a broad cool spot from just in front of the glass into the room. t: optional time for a slight picture flicker (None for stills) |
| `light(st)` | st: stage | nothing | Night room: the TV (passed per frame as the torch) is the key; the directional slot is the warm table lamp from the right, kept low; a very low warm ambient fills the shadows |

| Measurement | |
|---|---|
| Floor and wall | y 0; wall at z -1.05 |
| Television | front z -0.55, x -0.5 to 0.5, top at y 0.9 |
| Its screen | middle (-0.13, 0.60, -0.54), 0.58 x 0.43 m |
| Side table with the lamp | middle x 1.05, z -0.70 |
| Plant | x -0.95, z -0.65 |
| Sofa | middle x -1.35, z 1.25; free floor between it and the television |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (0.30, 1.25, 3.20) | (0.00, 0.88, -0.60) | 58 | 2.4 x 4.2 |
| `push_tv`, upright | (0.15, 1.05, 2.40) to (-0.13, 0.63, 0.85) | (-0.08, 0.78, -0.55) to (-0.13, 0.60, -0.55) | 55 | 1.7 x 3.1 to 0.8 x 1.5 |
| `screen`, upright | (-0.13, 0.62, 0.75) to (-0.13, 0.62, 0.57) | (-0.13, 0.58, -0.55) | 50 | 0.7 x 1.2 to 0.6 x 1.0 |
| `lateral`, upright | (-0.75, 1.10, 1.90) to (0.55, 1.10, 1.90) | (-0.20, 0.80, -0.55) to (0.05, 0.80, -0.55) | 55 | 1.5 x 2.6 |
| `wide`, wide | (0.30, 1.20, 3.00) | (0.00, 0.85, -0.60) | 40 | 4.7 x 2.6 |
| `push_tv`, wide | (0.20, 1.10, 2.60) to (-0.13, 0.62, 0.45) | (0.00, 0.75, -0.55) to (-0.13, 0.60, -0.55) | 40 | 4.1 x 2.3 to 1.3 x 0.7 |

Parts: `floor`, `wall`, `tv`, `tv_top`, `tv_side{sx}`, `screen`, `vcr`, `vcr_top`, `table`, `lamp`, `plant`, `frame`, `sofa`.

### `shop_street_dusk`

A 1960s Brazilian shopping street at dusk. Contains: a cobbled street (paralelepípedos) seen from the near sidewalk, a wave-pattern Portuguese-tile sidewalk, a row of four two-storey shopfronts across the street with generic signs only (no real business names): FARMÁCIA, ROUPAS (clothes: a display window with coats on hangers, glow mask), BAR (lit doorway), RÁDIO · TV; balconies and shutters upstairs, some lit windows; a 1960s town bus parked on the right, towards the far kerb (`BUS_XZ`, optional, `bus=True`, generic livery, no company name); a street lamp on the near sidewalk (glow); a green hill (morro) with scattered house lights behind the roofs; a dusk sky. Warm low dusk light with window glow. No figures and no story props: the film script adds anything else.

Cameras: upright `wide`, `push_window`, `lateral`; wide `wide`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `build(st, S=None, bus=True)` | st: stage | dict of the set's cards | Sky, morro, back roofs, shops, far sidewalk, cobbles, near sidewalk, bus, lamp. Returns the cards |
| `window_point(cards)` |  | (x, y, z) in metres | World point at the middle of the window with the coats (for a push or a prop overlay) |
| `torch(k=1.0)` |  | a Torch | A warm key from camera right, low (dusk sun bouncing down the street) |
| `light(st)` | st: stage | nothing | Dusk: a low warm key from the west down the street, violet sky ambient, a little haze |

| Measurement | |
|---|---|
| Street | y 0, z -1.6 to 3 |
| Sidewalks | y 0.1; the near one from z 3 towards the camera, the far one z -3 to -1.6 |
| Shop fronts | z -3, each 3.3 m wide, middles at x -4.95, -1.65, 1.65, 4.95; the clothes shop is the one at x -1.65 |
| Bus | middle x 3.6, z -0.55 |
| Street lamp | x 2.9, z 3.35 |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (0.30, 1.70, 5.60) | (-0.50, 2.70, -3.00) | 64 | 6.1 x 10.9 |
| `push_window`, upright | (-0.60, 1.60, 5.80) to (-1.90, 1.45, 1.40) | (-1.80, 1.90, -3.00) to (-2.10, 1.50, -3.00) | 56 | 5.3 x 9.5 to 2.6 x 4.7 |
| `lateral`, upright | (-2.20, 1.50, 6.40) to (1.60, 1.50, 6.40) | (-2.60, 2.10, -3.00) to (1.20, 2.10, -3.00) | 60 | 6.1 x 10.9 |
| `wide`, wide | (0.00, 1.60, 7.60) | (0.00, 2.00, -3.00) | 48 | 16.8 x 9.4 |

Parts: `sky`, `morro`, `back`, `shops`, `far_walk`, `far_curb`, `cobbles`, `near_walk`, `bus`, `lamp`.

### `snow_slope_night`

A snow slope at night, two mountain ridges behind it. Contains: a snow slope with optional footprints, a starry paper sky, a cut-paper moon, two jagged paper mountain ridges (RIDGES), mist, the night light rig (low moon behind-left, cool moonlit fill, ambient, haze) and camera presets for 16:9 and 9:16. No story props (tents, people, tags): the film script adds those.

Cameras: upright `wide`, `high`, `low`; wide `wide`, `high`, `low`.

| Call | Units | Returns | What it is |
|---|---|---|---|
| `prints_along(trail_x, z0, z1, lanes=((-0.2, 0.47), (0.0, 0.44), (0.21, 0.5)), seed=12, pressure=(0.95, -1.15))` | trail_x: function: z -> x, metres; z0, z1: metres; lanes: list of (offset, stride) in metres; seed: whole number | list for build(prints=) | Lanes of alternating left/right prints along x = trail_x(z), from z0 (far) to z1 (near). lanes: (offset from the trail, stride). pressure: (a, b) -> a + b * u over the trail (u = 0 far .. 1 near) |
| `build(st, S=None, prints=(), res=(5504, 4096), lug=0.0, exaggerate=2.2, moon_x=None)` | st: stage; res: (w, h) px; moon_x: metres | dict of the set's cards | Snow floor (with the given prints), sky, moon, two ridges. Returns the set's cards. moon_x: where the moon sprite hangs (default per aspect, MOON_X); the moonlight direction does not change |
| `torch(k=1.0, aim=None)` | aim: (x, y, z) in metres | a Torch | A flashlight from the front right on the middle of the slope, or on aim; k = strength, 0 leaves only the moon |
| `light(st)` | st: stage | nothing | The night rig: low moon behind-left (long shadows toward the camera, grazing light on the prints), a cool moonlit fill from the front so props facing the camera still read (cards take it fully, the snow a little), blue ambient, haze, mist in front of the ridges. torch() is extra |

| Measurement | |
|---|---|
| Ground | snow rising to the back, about y = 0.12 * -z; `st.snow.height(x, z)` gives it exactly, and a card without `y=` stands on it |
| Snow floor | x -9 to 12.5, z -11 to 4.5 |
| Place for the main thing | x 0.35, z -3 |
| Mountain ridges | z -9.9 and -9 |
| Moon | x -2.2 upright, -3.4 wide |

| Camera | From | Looks at | fov | Shows there, m |
|---|---|---|---|---|
| `wide`, upright | (-0.45, 1.55, 5.00) | (0.15, 0.55, -2.80) | 66 | 5.8 x 10.2 |
| `high`, upright | (0.30, 1.95, 2.60) | (0.37, 0.55, -3.00) | 66 | 4.2 x 7.5 |
| `low`, upright | (-0.20, 0.55, 2.60) | (0.35, 0.75, -3.00) | 68 | 4.3 x 7.6 |
| `wide`, wide | (-0.70, 1.15, 4.60) | (0.10, 0.50, -2.80) | 38 | 9.1 x 5.1 |
| `high`, wide | (0.30, 1.60, 2.20) | (0.37, 0.60, -3.00) | 38 | 6.5 x 3.6 |
| `low`, wide | (-0.40, 0.45, 2.20) | (0.35, 0.55, -3.00) | 40 | 6.8 x 3.8 |

Parts: `sky`, `moon`, `ridge_l`, `ridge_r`.
