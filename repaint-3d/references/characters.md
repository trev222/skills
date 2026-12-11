# Characters: the run folder, the checks, and what goes wrong

Contents: the run folder · three kinds of run · check the shape first · a skirt · check it moving ·
the neck and collar · the sheet from above · what the wrap does for you · reading the wrap's lines · limits.

## The run folder

`run.sh <model.glb> <run folder> <design picture | ->` keeps everything in the run folder. With
the folder named `guard`:

| File | What it is |
| --- | --- |
| `guard_body.png`, `guard_head.png` | The sheets: the model from the front, left, back and right (1536 x 1024), and its head from the same four sides, large (1024 x 1024). Each has a `.json` (the views) and a `_mask.png`. |
| `body_prompt.md`, `head_prompt.md` | The prompts. Written from the templates if missing. |
| `guard_body_painted.png`, `guard_head_painted.png` | The paintings. Kept if present. |
| `out.glb`, `check.png` | The result, and a before/after picture. `out_skin.png` is its colour picture, `out_seen.png` shows what no view saw. |

Optional files you add:

| File | What it does |
| --- | --- |
| `sheet_flags` | Flags for `sheets.py`. Default `--clay`: a grey mannequin under the model's own head. `--flat`: the model as painted, unlit, for a one-change edit. An empty file: the model in its own colours, lit, for a build in flat part colours (give the prompt a colour key, see SKILL.md "Writing the prompts"). |
| `src.glb` | A mended copy of the model, used in its place (see "Check the shape first"). |
| `wrap_flags` | More flags for `wrap.py`, e.g. `--hands 0.12`, `--size 1024`, `--parts` for a model built in plain coloured parts (`references/finishing.md`). |
| `neck_prompt.md` | Adds a third painting of the neck and collar (see below). |
| `top` | An empty file. Adds a painting from straight above, for everything that faces up (see "The sheet from above"). |
| `key.json` | What each plain colour of a model built in flat colours is made of. Writes `finished.glb`: hard edges back, shine, glow (`finishing.md`). |
| `finish_flags` | Flags for `finish.py`, e.g. `--lift 1.3` (with a `key.json`). |
| `within` | An empty file. Keeps each part's paint off its neighbours, on clean hard-edged models (`finishing.md`). |
| `head_back` | Two numbers for `neck.py`, run after the wrap: metres to set the head back, and the share to thin the neck by (`0.035 0.3`). |

## Three kinds of run

**Dress a bare body** (the default). The body sheet shows a grey mannequin with the model's own
head, which tells the painter where the clothes go. The head sheet is painted "better, not
elsewhere". A skin-coloured bare body is a poor thing to send a painter; the mannequin is why
`--clay` exists.

**Change one thing on a painted model.** Put `--flat` in `sheet_flags`. The sheets are then the
model's own colours with no light, and the prompts come from the `change_*` templates ("Make ONE
change, in all four views: ..."). With no design picture to follow, pass `-` in its place.
A one-change edit stays aligned far better than a fresh painting, so use it for small faults too:
attach the painting, name the one change.

**Paint only one of the two sheets.** Copy the painting you want to keep into the run folder under
its expected name before running. It must have been painted over this same shape (the same model,
or a copy whose shape is unchanged): then the views are the same and it fits. This is how another
people gets a new face on the human's clothes (`peoples.md`).

## Check the shape first

Paint cannot fix shape, and neither can lighting. Before painting:

- Look at the sheets for **white showing inside the figure**. That is a gap in the model.
- Look at the model in clay beside one that looks right:
  `py shots.py look.png model.glb good.glb --clay`, and `--clay --spread` for arms out.

Faults met so far, and the tool written for each. Each copies a model unchanged if it has no such
fault, and each was written for one particular model, so read its header before relying on it:

| Fault | Tool |
| --- | --- |
| The nose is a separate little wedge standing off a flat face like a plank | `mend.py <in> <out>` builds a shaped nose on the wedge's own tip and width |
| Underarm skin weighted to the spine: with the arms up, the sleeve opens into a flap | `mend.py` (the same run) hands that skin to the upper arm |
| A palm made of two solids pushed through each other | `hands.py <in> <out>`, after `mend.py` |
| The head hangs forward of the shoulders; the neck is too deep from the side | `neck.py <in> <out> <metres> [share]`, **after** the wrap (`head_back`) |
| A forehead that stands straight up and juts under sleek hair; tall ears built flat | `headshape.py` (see `peoples.md`) |

Save a mended copy as `src.glb` in the run folder. A mend made **after** a painting means the
painting no longer fits that part: either mend first, or run the mender last, on the finished
file, as `neck.py` does (it moves corners and joints and leaves the picture alone).

`--hands 0.12` in `wrap_flags` is for hands rebuilt after the painting was made: on the hand's own
pieces every spot becomes skin, pulled most of the way to the hand's middle tone.

To see how a part is put together, colour each separate solid differently (`Model.pieces()` in
`core.py`) before deciding what to change.

### Shape against the design

When the design picture has a turnaround, lay the model's outline over it at one scale (by height,
soles on one line), with a 10 cm grid, before painting. A painting can only follow the outline it
is given, so a shape that differs from the design comes out as paint where it should not be.
What this has shown, on armoured soldiers:

- **Armour sits close.** The design's chest plate stood 1.5 cm off the chest and its shoulder
  guards 1.4 cm off the upper arm. A plate 4 cm off looks right on its own and wrong beside the
  design: the soldier becomes a barrel with shoulder pads.
- **Sizes from the concept, shapes from the turnaround.** A drawn turnaround makes the head and
  helmet too big. People notice head and helmet size more than anything else.
- **Measure boots along the foot**, not off the front view: a design's feet point outward and
  look wider than they are.

### What no sheet shows

The sheets draw both sides of every surface and look from four level sides, so these never show
on them. Look for them in the project's viewer, or with a script that looks from many sides with
back faces hidden:

- **A see-through surface**: a single sheet seen from its back. A game that draws front faces only
  shows the sky through it. A shell with air under it (a hood, a brim) needs an inside.
- **A floating piece**: one that comes within a few millimetres of nothing, or a box whose base
  stands off whatever it sits on.
- **A slot of air behind a thick plate**, seen crouching and from behind: its rim must reach in to
  the limb (about 4 mm off it). A knee pad must bend with the knee: top on the thigh, foot on the
  shin.
- **What faces up**: a helmet's crown, the top of a pack, a flat-topped head. The wrap fills them from
  their edges, which on a flat top drags the edge colours across it in streaks. "The sheet from above"
  puts it right.

### Two things that change the head's painting

- **A small separate solid on the middle line of a head** (within about 3 cm, 40 corners or
  fewer) is taken for a nose, and its paint is toned to the skin beside it. The wrap says so
  (`nose painted as the face looks there`); on a helmet or a mask, that line means a plate needs
  more corners or another place.
- **Keep the head sheet's band clear.** The head sheet frames everything a little below the head
  joint. A shoulder guard, a collar or a pack lid reaching up into that band widens the close-up
  to its own width and can halve the helmet's detail. `sheets.py` prints `head scale`: watch it
  fall when such a piece is added.

## A skirt: `skirt.py`

For a tunic, coat, apron or robe that hangs below the hips. The shape comes first, the paint after:

```sh
py skirt.py <model.glb> <run folder>/src.glb [--top 0.06] [--to 0.5] [--clear 0.010] [--flare 0.020] [--bell 0.03]
                                             [--open 0.30] [--openback 0.18]
zsh run.sh <model.glb> <run folder> <design picture>        # src.glb is used in the model's place
```

`--top` is where it begins, in metres above the hip joints (the belt's lower edge). `--to` is where
the hem is: the share of the way from hip joint to knee (0.5 the middle of the thigh, 1.0 the knee),
and past 1 the share of the way on from knee to ankle (1.6 a robe to below the middle of the shins,
1.9 the lowest it goes). `--bell` is how much a long one widens all round by the ankle.
The mannequin on the body sheet then wears a grey skirt, and the painter paints the cloth on it.

- **Try the shape before painting.** `skirt.py` works on a painted model too. Hang a trial skirt on
  one, look at it in the project's viewer standing, walking and sitting, and settle the numbers. A
  painting made over one skirt does not fit another.
- **In the prompt**, say the mannequin "wears a short grey skirt that hangs from the waist to the
  middle of the thighs (the skirt is part of the model)" (or "a long grey skirt ... to a little below
  the middle of the shins"), that the skirt "keeps exactly the outline
  it has in image 1", what is on its front, sides and back, and that the belt sits "exactly where
  the skirt begins, so that it covers the line where the skirt joins the body". Change the template's
  "no flared skirt" line to match.
- **How it moves.** It follows the thighs: lifted with a striding leg, and round the thighs when the
  figure sits. It cannot drape, so sitting it stays a tube round the upper legs instead of lying on
  the lap. That is why it flares at the sides only.
- **Below the knee** (`--to` past 1) it follows the shins as well, changing over across the knee.
  Seated, a long one lies over the lap and hangs down in front of the shins; walking, each side goes
  with its own leg and no leg comes through. It is still not cloth: a foot lifted behind takes that
  side of the hem back with it. The legs under a long one are seen by no view and take the colour
  of the nearest painted part of the body.
- **It goes all the way round** unless told otherwise. A bib apron's skirt can be painted as a
  wrap-round one, or its back as the garment under it ("on the BACK the skirt is the green tunic").
- **Open at the back, or at the front.** `--openback 0.18` leaves a gap down the back (metres wide
  at the hem): an apron tied behind, with the seat and legs showing in the gap. `--open 0.30`
  leaves one down the front, a third as wide under the belt as at the hem: a coat worn open, the
  legs striding through it. The band under the belt stays whole. A coat's gap has to be wide to
  show the legs (20 cm showed only the dark inside between them; 30 cm shows both). In the prompt
  say which side is open and that "its opening stays open exactly as image 1 shows it: do not paint
  cloth across the opening", and say what shows in it (trousers, boots). The inside of the cloth
  takes its outside's paint; whatever the painter puts on the inside is not used.
- **What is drawn hanging on it** (a sash's tail, a purse, a dagger, tools in a pocket) is painted
  flat on the skirt, "well inside the skirt's outline, like an emblem". At the very side of a skirt
  such a thing smears: keep it towards the front.
- The material must be double-sided for the inside to show (`skirt.py` says if it is not).
- `wrap.py` knows the skirt by a mark on its corners (`_GARMENT`): the hidden thigh under it stays
  the trousers' colour, and the skirt's middle, which stretches when the legs part, is still painted.

Skirted bodies have fitted at 0.91 to 0.97 front and back and 0.85 to 0.95 at the sides, with `--to`
from 0.45 to 0.9 (22 paintings) and from 1.35 to 1.85 (12, six of them with an opening). The sides come out lower because the painter draws
hoods, capes and pouches past the outline there; that paint is not used.
For gloves or anything else painted on the hands, leave `--hands` out of `wrap_flags`.

## A cape: `cape.py`

A cape or cloak down the back is a piece of its own too, hung before the photographs like a skirt:

```sh
py skirt.py model.glb run/src.glb --to 0.5             # the skirt first, if the outfit has one
py cape.py run/src.glb run/src.glb --to 1.8 --neck 0.15 --width 1.25 --flare 0.13
zsh run.sh run/src.glb run design.png
```

- `--to`: the hem, as for a skirt (1.0 the knee, 1.5 mid shin, 1.9 the ankle).
- `--neck`: 0 is a cape pinned at the two shoulders, its top edge straight across (the collar and
  the top of the back show above it); 1 is a cloak whose top edge goes up round the base of the neck.
- `--width`: its width at the top, as a share of the distance between the shoulder joints
  (1.15 to 1.25 reaches the outside of the shoulders). `--flare`: metres wider on each side at the hem.
- It is one flat sheet standing 2 cm behind everything above it (arms and skirt included), so it
  clears the seat. Below the hips it follows the legs as a long skirt's back does.

Built so far: to the ankle, mid shin and the knee, on a man and a woman. Standing, walking and
sitting it holds; as hung, it cannot billow, and a hand swinging back passes through it.

### A cape that flows: `capebones.py`

As `cape.py` hangs it, a cape goes with the trunk and the legs: safe, and stiff. To let it trail
behind a walker, swing and settle, give it joints of its own once the character is finished:

```sh
py capebones.py character.glb character.glb            # [--chains 5] [--links 5]
```

- The cape is found by its shape (the marked sheet that reaches above the middle of the trunk)
  and its grid of rows and columns is read back from how its triangles join.
- It gets a grid of joints: 5 chains down it (its edges, its middle, one between each) of 5 links
  under a fixed top row, all children of the upper back's joint, named `cape_<chain>_<link>`.
  Each of the cape's corners goes with the four joints round it. The new joints come last, so
  hair, hats and pieces put on before or after keep their own.
- The file says where they are: `scenes[0].extras.cape` (three.js: `gltf.scene.userData.cape`) =
  `{ anchor, chains: [[names, top first], ...], legs: [[thigh, calf, foot], ...] }`.
- A player that does nothing with them shows the cape in its shape, rigid with the upper back.

**What the player does**, every frame, after the animation. Each joint below the top row is a
point with a place now and a place a step ago, kept in the world's space, so that the wearer's own
movement through the world is what makes it trail:

1. *Where it would hang.* The top row follows the upper back's joint. Each point's resting place
   is its place in the file, measured from its chain's top joint and turned only as the whole
   model is turned: the cape hangs upright from wherever the shoulders are, however the back bends.
2. *Step* (60 a second, up to 4 a frame). Each point keeps 0.9 of its last step's movement and is
   drawn towards its resting place by a share of the gap: 0.14 just below the shoulders, falling
   to 0.012 at the hem. Loose at the hem is what makes it trail and sway; firm at the top keeps it
   on the back.
3. *Hold it together* (twice a step). Each link keeps its length from the one above. Neighbouring
   chains stay between 0.7 and 1.08 of their resting distance apart. No point comes more than
   1.5 cm forward of its resting place (the body is there). A point inside a leg (a fat line from
   hip to knee, 0.21 of its length thick, and knee to foot, 0.17) or inside the bars from hip to
   hip, knee to knee and foot to foot (what a robe spans) is put back out BEHIND it. No point goes
   under the ground.
4. *The joints.* Each joint is put at its point, and turned from the way the cape ran on from it
   at rest to the way it runs now, so the light on the cape turns with it.

For life, add a small wave to the resting places while the wearer moves: side to side, up to
3.5 cm at the hem at a walk, running down the cape. A walk played on the spot (a viewer) has no
movement through the world to trail from: push the points back as air at walking pace would
(each step, `wind x (1 - 0.9) / 60` metres).

Seen so: walking, the hem trails and ripples and no leg comes through; standing, it settles into
the shape it was built in; seated, it hangs behind and pools on the ground. It is 25 points and
springs, not cloth: it cannot fold over itself, a hand still passes through it, and a quiver or a
shield on the back does not hold it down.

In the prompt, say that the cape is part of the model and what each view shows of it, or the
painter treats the dark area beside the legs as background: "The cape is one flat sheet: the BACK
view shows its outside, the FRONT view shows its inside as the darker grey areas beside the body,
and each SIDE view shows it edge-on as a thin upright strip behind the body." Then one line for
its outside, and one for the inside and the strip. Only the BACK view's paint reaches the cape
(the sheet has one face, and it looks backward), so the inside shows the outside's paint whatever
is painted there in the front view. A ragged or pointed hem cannot be shape: ask for the points
painted inside the straight edge, with a darker colour between them.

## Check it moving

A painting made on a figure standing with its arms down hides things. Look at every result with
the arms out (`shots.py --spread`) and, in the project's viewer, with arms up, walking, sitting.

- **Colour jumping between parts** (sleeve colour on the ribs): handled by the wrap, see below.
- **A flap or a wing when the arm lifts**: skin tied to the wrong bone. That is weights, not
  paint. Render in clay with `--spread`, front, back and three-quarter, beside a model that is
  right. The back view is where wings show.
- **A band that tears at the elbow**: a painted band sits on a joint's bend. Move it with a
  one-change edit.
- Find out **why** a thing stretches before repainting round it. A cuff was once moved to hide a
  weights fault, and had to be moved back when the weights were mended.

## The neck and collar: a third sheet

The head sheet stops under the jaw, so the collar and neck are painted off the whole-body sheet,
where a millimetre is half a pixel. Close up, the collar's edge is ragged and the underside of
the chin (which no level view sees) is a dark blot.

Copy `assets/prompts/neck_prompt.md` into the run folder, fill in its `<<EDIT>>` part (the collar
and whatever else lies round the neck), and run again. `run.sh` then wraps the first two
paintings, photographs the neck and collar large off that result with no light (four views
looking down on the collar, one looking up under the chin), has it cleaned up, and wraps all
three. It is a touch-up: the painter keeps every colour and redraws ragged edges as clean lines.
Worth having for anyone seen close.

Still there afterwards: a few soft teeth where a collar band passes over the top of each shoulder,
and "dark under the chin" in a lit viewer is the light on a surface that faces down, not paint.

## The sheet from above: `top`

Put an empty file `top` in the run folder and run again. `run.sh` wraps the paintings it has, photographs
the result from straight above with no light, writes `top_prompt.md` (fill in what is where, and what faces
up), has the streaks cleaned up, and wraps everything together. One more painting. Worth having for
anything with a helmet, a hat built into the model, a pack, flat shoulders or boots, and for any figure
that players look down on. `prop.sh` takes the same file: a chest's lid, a table.

- It paints what faces up and little else: it has a spot to itself within about 35 degrees of straight up.
- It belongs to the paintings it was made on. If the body is painted again, move `*_top_painted.png` away too.
- A round crown needs its own line in the prompt: "one continuous clean surface: no star, no blur, no pinched
  point in the middle".
- On the head it only fills in, as the body sheet does there: the head sheet's side views paint a crown even
  where they see it at a slant. For a helmet built of plates, put `--tophead 8` in `wrap_flags`: above the neck
  it then paints as a head view does, and each spot of the crown goes to the view facing it most squarely. A
  crown's strips seen from the side only past a plate's rim came out in brown blotches without it. Not for hair.

## What the wrap does for you

`wrap.py` makes a new layout for the picture (the head gets 1.8 times the body's detail), finds
every spot of it in every view, and takes the paint from the view that faces it most squarely.
Things it already handles, so you do not have to:

- Paint seen edge-on is not trusted; such spots are filled from spots seen squarely.
- Where one part passes in front of another (a hand over a thigh), paint beside that edge is
  dropped, and paint a little past a nearer part's outline is not put on the part behind.
- "Nearest painted spot" is measured with the limbs spread, so an arm's unseen strip is filled
  from the arm, not from the ribs beside it. Bands carry on round a limb at their own height.
- Skin that stretches a lot between standing and spread (the armpit) is filled from the body.
- A set-in nose is painted and shaded with the face around it.
- `--smooth` (always used) smooths the normals and shares corners.

### Reading the wrap's lines

| Line | What it means | Usual |
| --- | --- | --- |
| `front paints N spots` | How much of the picture each view painted. | A view at 0, or far below its opposite, was not used: check its painting. |
| `front vs the rest: colour ratio [r g b]` | That view's tone against the other views, where both paint the same spot. | 0.93 to 1.04. Far from 1 means the painter changed tone from view to view: a seam will show. |
| `seen squarely / glimpsed / unseen` | Shares of the picture painted with trust, painted in part, and filled from neighbours. | Unseen 0.11 to 0.17 on a standing figure. Much more means a sheet did not fit. A figure built in plates, straps and cloth that lie over each other has about 0.5: what they cover counts too. |
| `pulled-out skin filled from the body` | Armpit skin that stretches when the arm lifts, filled from the body. | Any number; it is only said. |
| `nose shine toned ...`, `hands evened ...` | A set-in nose's highlight toned down; `--hands` at work. | Only said. |

Flags: `--size 2048` (the picture's size), `--head 1.8`, `--hands 0.12`, `--behind 10`,
`--parts` (a model in plain coloured parts: `references/finishing.md`),
`--unseen ff00ff` (show filled spots in that colour, to see what no view saw).

## Limits

- Only what lies on the body is painted. A tunic stops at the hips unless it is given a skirt (`skirt.py`,
  to the knee at most). Pouches, cloaks, hats and long robes are pieces that are not built.
- Inner legs, under the arms, palms and the top of the head are seen by no view (11 to 17 percent
  of the surface). They take the nearest painted colour: clean, but plain. On a flat top (a
  helmet's crown, a pack) that shows as streaks, which a sheet from above mends.
- The body is painted at about 500 pixels a metre, the head at about 1,700, the neck and collar
  at about 1,300 with a neck sheet. Fine at game size; soft on the body in a close-up.
- The picture is 2048 x 2048 and a result about 2 to 4 MB. Shrink it before it ships on a phone.
- The layout is made afresh on each run, so two outfits on one body do not share a layout and
  cannot yet be swapped by swapping the picture alone.
- All of a character's parts are merged onto its first material.
