# Props: things with no skeleton

A statue, a chest, a lectern, a weapon. The piece is photographed whole in its own plain colours,
painted, and written out as one glb with the paint and a picture of how much each spot shines.

```sh
zsh $SKILL/scripts/prop.sh <piece.glb | parts.json> <run folder> <design picture | -> [<out.glb>]
```

## What goes in

- **Any plain glb** with no skeleton, +y up, front towards +z. `propfromglb.py` reads it into
  parts, one per mesh primitive, each with one plain colour and how metal and how rough it is,
  taken from its material. It prints the parts it found.
- **Or a parts json** written by the project itself, for a piece built in code. The format is at
  the top of `propfromglb.py`. This is the better input when you have it: parts keep the clean
  colours the code gave them (grey steel, yellow gold, blue cloth), and that is what lets the
  prompt say "paint each part in the colour it has". Gold edges then stay on the yellow lines.

A glb that already has a painted picture is only **averaged**: each part becomes one plain colour.
The painter then sees a one-colour figure and has only the design picture and your words to go by.
If the piece has several materials, give each a distinct plain colour first and it paints better.

## What comes out of each run

| File | What it is |
| --- | --- |
| `<name>.json` | The parts. |
| `<name>_all.png` | Front, left, back and right at one scale (1536 x 1024). |
| `<name>_front.png` | The front alone, large (1024 x 1536; 1536 x 1024 for a piece wider than tall). |
| `front_prompt.md`, `all_prompt.md` | The prompts, from the templates. Fill in the `<<EDIT>>` parts. |
| `<name>_front_painted.png`, `<name>_all_painted.png` | The paintings. |
| `out.glb`, `check.png` | One mesh, one material, the colour picture and the shine picture. `out_paint.png` is the colour picture, `out_seen.png` what the views saw. |

The front is painted first, large, to match the design picture's own framing. The four sides are
painted second with the painted front attached ("match it exactly"), which keeps the sides in the
front's style. Say in the second prompt what differs on the sides and back (an emblem on the
front only, plain back panels).

Optional files you add to the run folder:

| File | What it does |
| --- | --- |
| `top` | An empty file. One more painting, from straight above: a chest's lid, a table, a vehicle's roof. Without it those faces take the paint of their edges, in streaks. Fill in `top_prompt.md` when it asks. |
| `key.json`, `finish_flags` | What each plain colour is made of: lights that glow, worn edges, the hard edges back. Writes `finished.glb` (`finishing.md`). The plain colours are the parts' own. |
| `wrap_flags` | See below. |

## Things to know

- **Look for white inside the figure on the sheets** before painting: it is a gap in the model
  that will show the wall through it. Close it in the model.
- **Hidden faces.** A piece built from parts pushed into one another is mostly faces nobody can
  see. The wrap gives full room in the picture to faces the front and side views show, half to
  those only the back shows, a third to those only seen from above, and almost none to the rest.
- **The shine picture** is glTF's metal-rough (green roughness, blue metalness), taken from each
  part's material. In one game engine, painted steel at full metalness went dark and bronze, and
  half the metalness looked right. Check it under the game's light.
- **The front is +z.** If the piece's real front is another side, the sheet's labels are wrong:
  turn the model, or say in the prompt which panel is which.
- A part drawn from both sides (cloth, a plume) is lit on whichever side faces the view.
- After changing the shape, run again. The paintings can be kept if the outline did not move
  (`fit.py` says); otherwise move them away.
- `wrap_flags`: `--size 1024` for a smaller picture; `--unseen ff00ff` shows what no view saw.
- `prop.py sheets ... --rows 2` lays the four views two above and two below. A piece wider than
  it is tall (a shoulder piece, a low chest) then comes out up to twice as large on the sheet.
  Say so in the prompt: "in the top row the FRONT and then the LEFT SIDE view, in the bottom row
  the BACK and then the RIGHT SIDE view".

Fit has been 0.94 for a large front and 0.88 for the four sides.

## Limits

- No skeleton comes through: a rigged model given to `prop.sh` is read in its rest pose and
  written without bones. Use `run.sh` for characters.
- The result is one mesh on one material. Separate parts, names and node structure are not kept.
- Undersides and faces no view sees take the nearest painted colour of the same material. What faces up
  needs `top`.
- Four views share a 1536-pixel sheet. A thing 1 m across has plenty; a 10 m building has about 40 pixels to the
  metre, which is a blur beside a player. Paint large things in pieces (a door, a bay, a turret), and a room's
  inside with `room.sh` (`rooms.md`).
- A picture already on the piece is not kept or shown to the painter (see above).
