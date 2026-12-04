# Hats and helmets: a piece built round the head

A hat stands off the head, so paint cannot make it, and a hat painted onto one outfit could not be
worn with another. Here a hat is a piece of its own: its shape is built in code round the head,
it is painted alone like a prop, and it is then put on any character.

## The chain

```sh
zsh $SKILL/scripts/hat.sh <character.glb> <run folder> <kind> <design picture | -> [<out.glb>]
```

1. `hat.py` measures the head and builds the hat in plain colours (`<name>.json`, prop.py's parts).
2. `prop.py sheets` photographs the hat alone from four sides (`<name>_all.png`).
3. The painter paints over that one sheet, told by `hat_prompt.md` (written from the template on
   the first run; fill in its `<<EDIT>>` parts and run again). One painting a hat.
4. `prop.py wrap` makes `hat.glb`, the painted hat alone (a 512 picture).
5. `wear.py` puts it on the character: `out.glb`.

Hat paintings have fitted at 0.97 to 0.99: a hat alone on white is an easy outline to keep.

## The kinds

| Kind | What it is | Rim |
| --- | --- | --- |
| `helmet` | a round iron cap with a band round its rim | just above the brows, lower at the back |
| `helm` | a taller iron helmet, a little pointed, with a wider band | the same |
| `cap` | a cloth band with a soft puffed crown (a baker's) | higher on the forehead, nearly level |
| `beret` | a narrow band and a wide flat crown, hanging to the wearer's right | high on the forehead |
| `scarf` | a cloth tied over the head down to the nape, two ends hanging behind | mid forehead, down to the nape |
| `kettle` | a round iron crown with a brim all round, sloping down and out (a knight's kettle hat) | above the brows, nearly level |
| `hood` | a raised cloth hood: over the top, down the sides and back to the base of the neck, open round the face | top of the forehead in front, the neck behind |

Each kind is a few lines in `hat.py` (`KINDS` for its rim, clearance and plain colours; `build`
for its rings). A new kind is added there. Each part has its own plain colour, which is what lets
the prompt say "paint each part in the colour it has".

## How it fits

- The head is every corner that goes mostly with the joint whose name ends in `head`: hair, ears
  and a bun included. The nose's tip is found, the brow line is 5.5 cm above it, and the rim is
  set from the brow line.
- In every direction the hat starts as wide as the head is anywhere above the rim, plus a
  clearance. Then every face is tried against the head, and where hair comes through it or nearer
  than 4 mm, that face's corners move outward. Low-poly faces cut corners that a rule about
  outlines cannot see; without this step tufts of hair showed through the helmets.
- So a head with a quiff gets a helmet that stands off the forehead, and a head with a bun gets a
  longer hat. To get a close, round helmet, start from a head with short or flat hair, or from
  one whose hair is a part of its own (next section).

## Over hair that is a part of its own

A character who wears hair as a separate part (`hair.sh`, or `wearhair.py`: the part whose material
is named `hair`) gets the hat built round the **bare head**, so a helmet sits close and round
whatever the hair is. `wear.py` then puts the hair under it:

- hair the hat covers wholly is left out of the file (it cannot be seen);
- hair partly covered is cut along the rim's line, and the cut's corners lie just inside the rim,
  so the hair comes out from under the hat along a clean edge;
- below the rim the hair may reach no further than the rim does, plus 6 mm for every centimetre
  lower: it widens downward from under the hat.

Put the hair on first, then the hat. "Covered" means the line from the middle of the head out
through a corner meets the hat's crown or band (a scarf's hanging ends cover nothing).

What it looked like before each of those rules: with hair only pulled in, the triangles across
the rim stood out as a ragged saw edge; with the cut but full width below, hair stood out past
the rim as a shelf; and a corner above the rim's height but far out (the line to it passes under
the rim) was left as a thorn beside the hat. A bun or knot that sits below the rim stays, and can
swallow a scarf's hanging ends: choose a style that suits the hat.

## Try the shape first

```sh
py hat.py <character.glb> try.json --kind helm
py wear.py <character.glb> try.json worn.glb            # no --paint: the hat in its plain colours
```

Look at `worn.glb` in the project's viewer, close, from the front and from behind, before a
painting is spent on it.

## The prompt

The template says the hat is alone with no head in it, that it is hollow ("where its inside shows
below its rim, paint that plain and dark"), and to paint each part in the colour it has. What you
add: one line per part (material, wear, details and exactly where they sit) and what the back and
sides have. Attach a crop of the design showing the hat worn, and say "paint the hat only: no
head, no face, no hair".

Three things that went wrong, and what put them right:

- **A brim painted black.** Told only that "where its inside shows below its brim, paint that
  dark", the painter painted the whole brim dark. A level view shows a sloping brim's UPPER side:
  say what that is made of. Put right with one "change only this" painting of the first one.
- **A hood's lining on its back.** The front view sees the inside of a hood through the opening
  for the face, and that paint went onto the outside of the back as a blue patch. Put
  `--size 512 --outside 1` in the run folder's `wrap_flags`: each face then takes paint only from
  the side it looks out of. Any hat with an opening that shows its inside needs it.
- **A painting that slipped.** `fit.py` printed `overlap 0.93  best 0.98 at shift +0,-4` for every
  view: the whole painting sat 4 pixels low. Move the picture by that shift (4 rows up) and wrap
  again; a second painting would likely slip the same way.

## On someone else

```sh
py wear.py <other character.glb> <run folder>/<name>.json <worn.glb> --paint <run folder>/hat.glb
```

The hat is built again round that head with the same kind and numbers, and each corner of the
painted hat moves to where the new one has it; the picture and its layout are kept. One painting
serves every head. Wear a hat on a character that has none: a second hat is added, not swapped.

## Limits

- The hat goes with the head joint only: nothing hangs or swings. A scarf's ends are stiff.
- Hair built into the head's own shape is covered, never tucked: the hat is built round it. Only
  hair that is a part of its own goes under the hat (above).
- Tucked hair keeps its old shading: a few faces just under the rim can catch the light oddly.
- The top of a flat crown is seen by no view and takes the nearest painted colour: plain.
- Steel is given half metalness in the plain parts (full metalness went dark in one game).
- A hood turns with the head and ends at the base of the neck: it does not join a cloak, and when
  the head turns it cuts into the shoulders a little.
- No plumes, nasal bars, visors or chin straps yet: each is a new kind to write.
