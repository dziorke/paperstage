# Recipes

Four things that films need again and again. [AGENTS.md](../AGENTS.md) explains how a film is put together, the [reference](reference.md)
every function. I ran the code on this page and looked at the pictures.

The examples continue this beginning. In a film all of it stands inside `with lock.gpu_lock(NAME):`, and what is called `turned`, `opened` or
`faded` here is a part of your `picture(f)`.

```python
from math import pi, radians, sin
import numpy as np
from paperstage import lock, paper, stage

FPS = 30
desk = stage.load_set("investigator_desk")
st = stage.Stage(size=(1080, 1920))
desk.light(st); board = desk.build(st)["board"]
st.exposure = 1.8; st.moon_col = st.moon_col * 3; st.amb_sky = st.amb_sky * 2.5
fixed = list(st.cards)                                          # the furniture, always there
camera = desk.camera("push_board", st, 0.5)


def about(point, turn):
    """Turns around a point of the stage instead of around (0, 0, 0)."""
    return stage.translate(point) @ turn @ stage.translate([-v for v in point])


def draw(f, cards):
    st.cards[:] = fixed + cards
    st.moon_dirty = True                                        # something moved: draw its shadow again
    return st.render(f, f / FPS, camera, desk.lamp()).copy()
```

Always start from the resting place, `rest = card.model.copy()`, and calculate the place in every frame anew. `card.model = turn @ card.model` in
`picture` would turn a little further with every call, and the stills would not match the film.

## Turn a card over

The back of a card is plain paper. For a printed back take two cards of the same size in the same place and change them in the middle of the
turn, when you see only the edge.

```python
WIDTH, TURNS = 0.55, 1.0                                        # metres; the second at which it starts to turn
side = lambda sprite, name: desk.pin_to_board(st, board, sprite, 0.5, 0.25, WIDTH, pin=False, name=name)
front = side(paper.document("FRONT", w=700, h=500), "front")
back = side(paper.document("BACK", w=700, h=500, seed=5), "back")
rest, middle = front.model.copy(), front.point(0.5, 0.5, 0)


def turned(f):
    u = stage.ease((f / FPS - TURNS) / 0.6)                     # 0 = front, 1 = back, 0.6 s
    card, angle = (front, pi * u) if u < 0.5 else (back, pi * u - pi)
    off_the_board = stage.translate((0, 0, 0.6 * WIDTH * sin(pi * u)))          # or half of it turns through the board
    card.model = off_the_board @ about(middle, stage.rot_y(angle)) @ rest
    return draw(f, [card])
```

If the card has a pin, show the pin only while `u` is 0 or 1.

## Hinge a door

A door is a card that turns around its own edge. This one hangs on its left edge and opens towards the viewer; what it hides is a second card
behind it.

```python
OPENS = 1.0
behind = desk.pin_to_board(st, board, paper.document("INSIDE", w=600, h=800), 0.5, 0.12, 0.45, pin=False, name="inside", role="hidden")
door = desk.pin_to_board(st, board, paper.document("DOOR", w=600, h=800, seed=7), 0.5, 0.11, 0.48, pin=False, lift=0.02, name="door")
closed, hinge = door.model.copy(), door.point(0, 1, 0)          # (0, 1) = the lower left corner; (1, 1) for a hinge on the right


def opened(f):
    u = stage.ease((f / FPS - OPENS) / 0.8)
    door.model = about(hinge, stage.rot_y(radians(-75 * u))) @ closed               # hinge on the right: +75
    return draw(f, [behind, door])
```

The other sign opens it to the back, away from the viewer. A hole in a wall is a part of the sprite without colour: `wall[y0:y1, x0:x1] = 0`, in px of the
sprite. Put the room behind it as a card of its own, larger than the hole, or you see the end of it from the side. The side door of
`clapboard_house_day` is a ready one: `build(st, side_open=40)`.

## Fade between two states

For something that appears, vanishes or changes without moving. Draw both states and mix the two pictures; outside the fade one is enough.

```python
FADES = 1.0
day_1 = desk.pin_to_board(st, board, paper.tag("MONDAY", 120), 0.5, 0.3, 0.60, pin=False, name="monday")
day_2 = desk.pin_to_board(st, board, paper.tag("SUNDAY", 120), 0.5, 0.3, 0.60, pin=False, name="sunday")


def faded(f):
    u = stage.ease((f / FPS - FADES) / 0.5)
    if u <= 0: return draw(f, [day_1])
    if u >= 1: return draw(f, [day_2])
    a, b = draw(f, [day_1]), draw(f, [day_2])                   # both from the same camera
    return np.clip(a * (1 - u) + b * u + 0.5, 0, 255).astype(np.uint8)
```

These frames take twice as long. `python -m paperstage.stills film.py --at` lists only the state that was drawn last. Titles and stickers go on
the mixed picture. Two stages can be mixed in the same way.

## Leave out parts of a set

`build` returns the cards of the set by name; the [reference](reference.md#the-sets) lists them. Take away what you do not need.

```python
place = stage.load_set("snow_slope_night")
bare = stage.Stage(size=(1080, 1920), ctx=st.ctx)               # a second stage shares the first one's ctx
place.light(bare); cards = place.build(bare)
for name in ("ridge_l", "ridge_r"): bare.cards.remove(cards[name])


def left_out(f):
    return bare.render(f, f / FPS, place.camera("wide", bare), place.torch()).copy()
```

Then look at the picture: a part often hides the end of the one behind it. On the slope the sky now meets the snow directly. Whatever is
taken away casts no shadow any more either. Some sets have a switch for it: `build(st, sofa=False)` or `plant=False` in `living_room_1987`,
`car=False` in `gas_station_1934`, `bus=False` in `shop_street_dusk`, `fence=False` in `clapboard_house_day`, `burning=False` in
`forest_edge_night`. The entries `shops` and `flames` are lists of cards. The antenna on the television is not a card: it is in `st.meshes`.
