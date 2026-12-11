# Finishing: from the painting to the game

For a model built in **flat plain colours**, one colour to a material (a soldier in armour, a robot, a chest, a
machine, a room). The painting gives a colour picture and nothing else. `finish.py` puts back what the plain model knew.
For a model of skin and cloth alone there is nothing to put back: skip this file.

Contents: the key · switching it on · edges, lift, shine, glow, wear · paint kept to its own part · what no view saw ·
relief · what went wrong.

## The key: `key.json`

The plain colours already tell the painter what each part is. A key says what the same colours are made of:

```json
{"8f9a8f": {"name": "armour", "rough": 0.64, "metal": 0.06, "wear": 0.0025},
 "3a3d40": {"name": "gunmetal", "rough": 0.6, "metal": 0.5},
 "7cf5ff": {"name": "visor", "rough": 0.3, "glow": 0.8}}
```

| | |
| --- | --- |
| the colour | Six hex digits as the model's own picture has it (base-colour picture times factor). A colour the key lacks is taken as the nearest within 8 of 255, or else as matt and plain, and is printed. |
| `rough`, `metal` | 0 to 1. Left out: 0.8 and 0. |
| `glow` | How strongly it is lit, 0 to 1. It glows in its key colour, deepened, or in `"light": "rrggbb"`. |
| `wear` | Its sharp edges drawn as bright bare metal this wide, in metres: 0.002 to 0.005. |
| `shade` | How much of its paint's brightness it keeps. 0.5 for the inside of a hood, which a game never puts in its own shadow. |

Give every material its own colour, far enough apart to tell by eye (the painter has to), and near the tone it will be
painted. Two materials that share a colour share everything.

## Switching it on

Put `key.json` and, if wanted, `finish_flags` in the run folder. `run.sh`, `prop.sh` and `room.sh` then write
`finished.glb` beside `out.glb` and say so. For a character the sheets must show the plain colours, so `sheet_flags` is
there and **empty**. By hand:

```sh
py finish.py <plain.glb> <run>/out.glb <run>/finished.glb --key key.json --lift 1.3
```

Ship `finished.glb`; keep `out.glb`, which is what another wrap, `finish.py` and `topsheet.py` start from. Finishing a
finished file lifts it twice.

## What it does

- **Edges** (always). The wrap smooths every normal, which turns a bevelled plate into a pillow. Every triangle gets the
  plain model's own normals back. It prints the furthest match: 0.000 mm, or close to it.
- **`--lift`**. Painters paint dark things darker than a game's light can show. This brightens shadows and middle tones
  and leaves the lights alone. 1.55 was right for dark camouflage under an overcast sky, 1.3 for mixed cloth and
  armour, 1.15 for rusty steel. Choose it in the game's own light, not in `check.png`.
- **Shine**, from the key. Keep bare metal rough (0.5 to 0.7) and half metallic at most. Polished, it throws white spots
  into a game's bloom; painted steel at full metalness goes dark and brown.
- **Glow**, from the key: a separate glow picture, so only the lights are lit.
- **Wear**, from the key: bright metal along the sharp edges, worked out from the shape and so even on every plate,
  whichever view painted it. An edge counts when its two faces meet at more than 48 degrees, so a corner cut by a
  45-degree bevel has no worn edge: use it on hard corners, or let the painter paint the chips.
- `--size 1024`, `--webp`: a smaller file. WebP pictures need a loader that reads `EXT_texture_webp` (three.js does).

## Paint kept to its own part: `within`

A painter is a few pixels off the model's lines, so one part's colour lands on its neighbour: a red plate's edge on the
chest, a lamp's glow on the brim over it. An empty file `within` in the run folder has every pixel beside a line between
two parts take the paint of its own part's inside (`within.py`).

Use it on clean, hard-edged models. Leave it off for skin and cloth, and for a worn, dirty look, where the spill is not
seen and the painter's own chipped edges are worth more. It removes the thin bright lines painters draw along edges:
`wear` draws them again, better.

Where those lines are the design (gold rims round every plate of a helmet), it chops them into dashes and brown specks,
because the painter's rim lies a pixel or two off the plate's edge. Write `body` in the file: only the body sheet is
kept within its parts, and the head keeps its rims whole. (`head` does the opposite; an empty file does both.)

## What no view saw: `--parts`

What lies behind a canteen, a plate or an arm is seen by no camera and is filled from the nearest painted spot, which on
a model of many parts is often the wrong material: a grey smear on brown cloth. The side views are also kept off the
arms, because on a bare arm they blur the front view's paint; on an armoured arm that leaves the plate's outer face, the
one everybody sees, painted from its edges and streaked.

`--parts` in the run folder's `wrap_flags` turns both round. Hidden spots are filled from their own plain colour only,
and the side views paint the arms. Use it for a character in armour or a robot, **photographed in its plain colours**
(an empty `sheet_flags`). Leave it off for bare arms and plain sleeves, and for a model that already has its paint: it
goes by the flat colours. A painting that was wrapped without it can be wrapped again with it, at no cost.

## Relief read out of the paint: `relief.py`

```sh
py relief.py <run>/finished.glb <run>/relief.glb --look relief.png
```

Painted rivets, seams and chips are flat colour and stay flat under a moving light. This reads them back as a normal
picture. It was made for large hard things seen close (the inside of a ship's hold). A small figure does not need it,
and skin and cloth come out pitted. Last step, on a finished file. If rivets look sunk, the engine reads the green
channel the other way round.

## What went wrong

- **Everything black in the game, fine in the check picture**: metalness near 1 and nothing to reflect. Halve it.
- **Streaks down the outside of an armoured arm, or one material smeared on another where something covered it**: wrap
  again with `--parts`.
- **A lamp with no glow**: its colour was changed in the model and not in the key. Read the line `lights cover ...`.
- **A colour picture that looks washed out**: lifted twice, or lifted for one light and seen in another.
- **"the painted model is not this plain model"**: the plain model was changed after the photographs. Triangles are
  matched by where they are, so run the chain again: the wrap then starts from the new shape too.
