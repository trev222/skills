---
name: repaint-3d
description: Texture a 3D model by painting over photographs of it. Renders a glb (a rigged character, a hairstyle or beard, a prop with no skeleton, or the inside of a room) from fixed sides, has an image model paint over those renders, and wraps the paint back on as the model's colour texture, keeping the shape, skeleton and animations. Use this whenever the user wants to texture, paint, repaint, reskin, dress or re-clothe a glb/gltf model, give a character a new outfit, face, hair, beard or hat, make another people (elf, dwarf, orc) on the same body, turn a plain-coloured or code-built model or room into a painted asset, or asks for "AI textures on a 3D model", even if they never say "repaint". Not for making 3D shapes from pictures, tileable material textures, or 2D art on its own.
---

# Repaint: texture a 3D model by painting over photographs of it

Image models are poor at making 3D and very good at painting 2D. So the 3D stays ours and the
image model only paints:

1. **Photograph** the model from fixed sides onto one sheet.
2. **Paint** over that sheet with an image model (the "painter"), guided by words and a design picture.
3. **Wrap** the painted sheet back onto the model as its colour picture.

Our code took the photographs, so it knows which point of the model every pixel shows, and the
paint goes back exactly where it belongs. Shape, skeleton and skin weights are carried over
untouched, so every animation still plays.

Everything is in this folder: `scripts/` (the tools), `assets/prompts/` (prompt templates),
`references/` (read when the task needs them). Below, `$SKILL` is this folder.

## What it does, and what it does not

| It does | How |
| --- | --- |
| Dress a bare rigged character, or repaint its face | `run.sh` |
| Change one thing on a painted character (remove a pouch, make it bald) | `run.sh` with `sheet_flags` |
| A skirt for a tunic, coat, apron or robe that hangs below the hips, short or long | `skirt.py`, then `run.sh` |
| A cape or cloak down the back, and bones of its own so that it flows | `cape.py`, then `run.sh`; `capebones.py` when it is finished |
| A hat or helmet, fitted to the head, as a piece any character can wear | `hat.sh` |
| Shoulder plates or a mantle, fitted to the shoulders, as a piece any character can wear | `shoulder.sh` |
| Mix and match with no new painting: a finished hair style on another outfit, a hat over it | `wearhair.py`, `wear.py` |
| A shield, a bow, a staff or a quiver, carried by any character | `held.py`, then `hold.py` |
| Hair and beards as built shapes on a bald head | `hair.sh` |
| Another people on the same body (long ears, tusks, a dwarf's build) | `references/peoples.md` |
| Paint a prop with no skeleton (statue, chest, weapon) | `prop.sh` |
| Paint the inside of a room, a cabin or a ship's hold | `room.sh` |
| Clean paint on everything that faces up (a helmet's crown, a pack's lid, a chest's lid) | an empty file `top` in the run folder |
| A model built in flat colours made ready for a game: hard edges back, shine, glowing lights, worn edges | `key.json` in the run folder, `finish.py` |

Paint cannot fix shape. Only what lies on the surface can be painted: a skirt, a pouch, a hat or
anything else that stands off the body needs a piece of its own, and comes out as a smear if it is
painted across the outline. Two kinds of piece have a tool: a skirt, short or down to the ankles (`skirt.py`: the
shape is made first and the painter paints on it), and a hat (`hat.sh`: built round the head, painted on its own, worn by anyone). It does not make 3D from a picture and does not make tileable textures. (To build armoured
soldiers and robots in code first, with their guns, see the `game-units-3d` skill if it is installed.)

## Before you start

1. **On the machine:** `zsh` and `uv`. The wrappers `scripts/py` and `scripts/pyh` fetch Python 3.12
   with numpy, pillow, scipy and xatlas on first use. Call every Python tool through them:
   `$SKILL/scripts/py $SKILL/scripts/<tool>.py ...`.
2. **A work folder in the project you are working on**, never inside this skill. Each character or
   prop gets a "run folder" there; the tools make it and keep every sheet, prompt and painting in
   it. The run folder's name becomes the name in its files (`runs/guard` gives `guard_body.png`).
3. **Check the model:** `$SKILL/scripts/py $SKILL/scripts/check.py model.glb`. It ends with
   CHARACTER, PROP or NOT YET and says what to put right. A character must be a plain glb (not
   Draco-packed) in metres, +y up, facing +z, with one skin, a base-colour picture, and a joint
   whose name ends in `head`. Limb joints named `upperarm_l`, `lowerarm_l`, `hand_l`, `thigh_l`,
   `calf_l`, `foot_l` (and `_r`) switch on the care round arms and legs.
4. **Choose the painter** (next section).

## The painter

The painter is any model that **edits a picture it is given**: it takes the sheet, a design picture
and the prompt, and returns the sheet painted, with every figure still in place. A model that only
makes pictures from words cannot do this. Set `REPAINT_PAINTER` to choose:

| `REPAINT_PAINTER` | What happens |
| --- | --- |
| `handoff` (default) | Nothing is sent anywhere. The tool prints `PAINTING NEEDED` with the prompt file, the images to attach in order, and the path to save at, then stops with exit code 3. Make the picture with whatever you have (your own image tool, another model, a local model, a person), save it there at the sheet's own size (the prompt states it), run the same command again. |
| `codex` | The Codex CLI's image tool does it (`scripts/painters/codex.sh`). About two minutes a painting. The tested one. |
| a name or a path | Your own adapter: `scripts/painters/<name>.sh`, or any program, called as `<out.png> <prompt.md> <image>...`. |

`references/painters.md` has what a painter must be able to do, how to write an adapter, and how
to try a new one before trusting it.

A painter other than a local one is an **outside service**: the sheets, the design pictures and
the prompts are sent to it. Tell the person which painter you are about to use before the first
painting unless they have already chosen. Put nothing personal in a prompt. Send only the
project's own renders and designs: the painter copies what it is shown, so a picture from someone
else's game or artist gets their work recreated in this one.

## A character: `run.sh`

```sh
zsh $SKILL/scripts/run.sh <model.glb> <run folder> <design picture | -> [<out.glb>]
```

Run it, do what it asks, run the same command again, until it says `done`:

1. First run: it photographs the model (`<name>_body.png`, `<name>_head.png`) and writes
   `body_prompt.md` and `head_prompt.md` from the templates. **Look at the two sheets**, then
   replace each `<<EDIT ...>>` part with what to paint (see "Writing the prompts").
2. Next run: the two paintings are made, or asked of you (`PAINTING NEEDED`).
3. Then it prints how well each painting fits, wraps them on, and writes `out.glb` and `check.png`
   (before above, after below, turned round) in the run folder.

A painting already in the run folder is kept. To have one made again, move it away and run again.
For a "change only this" edit of a model that is already painted, a head that needs standing back,
a third sheet for the neck and collar, and the faults of shape to look for first, read
`references/characters.md`.

## Hair and beards: `hair.sh`

```sh
zsh $SKILL/scripts/hair.sh <bald painted.glb> <hair folder> <style> [draw|build]
```

Needs a bald, painted character and `<hair folder>/<style>/style.txt` (the style in words), with
`card*.png` design pictures beside it if there are any. The painter draws the style on eight views
of the head, the hair's shape is built from where the eight drawings agree, and a second painting
cleans its paint. Two paintings a style. Result: `<hair folder>/<style>/out.glb`, the character
wearing the hair as a second part. Read `references/hair.md` before the first style: how to get a
bald head, how to word a style, the flags, beards, tints, and what goes wrong.

A finished style is a piece: `wearhair.py` puts it on the same body in any other outfit, with no
new painting, and `wear.py` then tucks it under a hat (`references/hair.md`, "One style, many
outfits").

## A hat: `hat.sh`

```sh
zsh $SKILL/scripts/hat.sh <character.glb> <run folder> <kind> <design picture | -> [<out.glb>]
```

`<kind>` is `helmet`, `helm`, `kettle`, `cap`, `beret`, `scarf` or `hood`. The hat is built in code round that
character's head (hair, ears and a bun included, so nothing comes through it), photographed alone
in plain colours, painted in ONE painting, and put on the character as a second part that turns
with the head. The same painted hat then goes on anyone: `wear.py` builds it again round the new
head and keeps the paint. Read `references/hats.md` first: trying a shape before painting it,
the prompt, and how to add a kind.

## Shoulder plates and mantles: `shoulder.sh`

```sh
zsh $SKILL/scripts/shoulder.sh <character.glb> <run folder> <kind> <design picture | -> [<out.glb>] [<side>]
```

`<kind>` is `plates`, `battlements` or `leaves` (a guard on one shoulder or both) or `feathers` or
`mantle` (round both shoulders). Built round that character's own shoulders, photographed alone,
painted in ONE painting, and put on as a part that moves with the arm. `wear.py` then puts the
same painted piece on anyone, on either shoulder. Read `references/shoulders.md` first.

## A prop: `prop.sh`

```sh
zsh $SKILL/scripts/prop.sh <piece.glb> <run folder> <design picture | -> [<out.glb>]
```

Same rhythm as a character: sheets and prompt templates on the first run, then the large front is
painted, then the four sides to match it, then the wrap. The result has the paint and a picture of
how much each spot shines. `references/props.md` has the details and the limits.

## The inside of a room: `room.sh`

```sh
zsh $SKILL/scripts/room.sh <room.glb> <run folder> <reference picture | -> [<out.glb>]
```

No level photograph looks into a room, so its walls, floor and ceiling are laid out flat, painted in
three paintings and folded back. Give it only what is seen from inside. `references/rooms.md` first.

## Finishing a model built in flat colours

A model made in code, one plain colour to a material, knows what is steel, what is a lamp and where its edges are
sharp; the painting loses all of it. With a `key.json` in the run folder (what each colour is made of) every chain
also writes `finished.glb`, which has it back, and that is the file to ship. `references/finishing.md`.

## Exit code 3: your turn

Every chain stops with exit code 3 when it needs something only you can give, and says what:

- `PROMPTS NEEDED`: fill in the `<<EDIT ...>>` parts of the prompt files it names.
- `PAINTING NEEDED`: supply the painting at the path it names (hand-off painter).

Then run the same command again. Nothing already made is redone.

## Writing the prompts

The templates carry the parts that keep a painting in place; leave those as they are. What you
write is what to paint. What has mattered:

- **One line per garment or part, from the top down, and say where each one ends on the body**
  ("short sleeves to the middle of the upper arm, each ending in a tan cuff band").
- **Name what must be left out** because it stands off the body (a pouch, a flared skirt, a
  cloak), or the painter adds it from the design picture and it smears.
- **Loose cloth in the design ends where it leaves the body.** A tunic that flares to mid-thigh is
  either given a skirt piece first (`skirt.py`, see `references/characters.md`) or painted only as
  far as the hips ("it ends tight round the hips in a band, no skirt below that"). Tell the person
  which. Other things that hang free (a pouch, a cloak) are pieces to be made, or are left off.
- **Ask for a colour texture, not a lit render.** The templates say so; do not ask for dramatic
  light, shine or shadows in your own lines.
- For a head: features are painted "better, not elsewhere".
- **To change one thing in a finished painting**, attach that painting alone and ask for the one
  change and nothing else. It stays aligned. Do not repaint from scratch for a small fault.
- Thin things (a slim braid, a cord) get lost. Ask for them thick ("as thick as a wrist").
- **A design picture with a turnaround beats a design picture alone.** Put the concept beside a
  four-view turnaround of the same figure (front, left, back, right) standing in the model's own
  rest pose; the painter then knows the back and sides. Bodies fitted 0.94 to 0.97 with one,
  0.92 to 0.94 with the concept alone. An image model can draw the turnaround from the concept, but
  it draws heads and helmets too big: take sizes from the concept, shapes from the turnaround.
- **A colour key, when the model is photographed in its own colours.** Built from code, a model can
  give each kind of part a flat colour of its own (plates, webbing, cloth, straps, lights). Then
  put an empty `sheet_flags` in the run folder (the sheets show those colours instead of the grey
  mannequin), say in the prompt what each colour is ("light grey = hard armour plates; olive =
  webbing, pouches and the pack; grey-green = the cloth uniform; bright cyan = lights that glow"),
  and in each part's line name its flat colour as well as what to paint on it. With `--parts` in the run
  folder's `wrap_flags` the wrap goes by those colours too: cleaner armoured arms, and nothing
  smeared where one part covers another (`references/finishing.md`).
- **Name the fine detail on every part, even for a plain look.** A brief for "smooth alloy" came
  back as plain grey boxes; name the panel lines, rivets, seams, vents and wear you want.

## Check before you call it done

1. **The fit numbers** `fit.py` prints. Bodies have come out at 0.93 to 0.97 overlap, heads at
   0.96 to 0.99, props at 0.88 to 0.94. Much lower means the painter moved something: paint again.
2. **Look at each painted sheet** beside its photograph before trusting the wrap. Look hard at
   round parts: a painter has put a car maker's badge on one.
3. **Look at `check.png`**, and make more (the picture to write comes first):
   `$SKILL/scripts/py $SKILL/scripts/shots.py <out.png> <model.glb>... [--head] [--spread] [--flat] [--clay]`.
   `--head` is the face close; `--spread` is arms out and legs apart, where paint spilled
   between arm and ribs shows. The lines `wrap.py` prints are explained in
   `references/characters.md` ("Reading the wrap's lines").
4. **Look at it in the project's own viewer**, lit as the game lights it, and moving: arms up,
   walking, sitting, crouching, and from behind and above. `shots.py` shows the paint, not the
   final look: steel that looked right in a viewer glared like chrome in a game's sunlight. The
   sheets never show a surface seen from its back (see-through in a game that draws fronts only)
   or a piece floating off the body: `references/characters.md`, "Check the shape first".

When something looks wrong, find out whether it is **paint, light or shape** before changing
anything: `shots.py --flat` shows the paint with no light, `shots.py --clay` shows the shape with
no paint. Repainting round a fault of shape wastes paintings.

## Telling the person

Show the check picture, give the overlap numbers `fit.py` printed in a line, and say plainly what
is still wrong or was left out. A result that "looks about right" in the check picture can still fail in the game's
light or in motion, so say which of the four checks above you actually did.

## Read more

| File | When |
| --- | --- |
| `references/painters.md` | Choosing, adding or trying a painter; the hand-off in detail |
| `references/characters.md` | Run-folder options, one-change edits, shape faults and their menders, shape against the design, what no sheet shows, the neck sheet, what the wrap does, limits |
| `references/hair.md` | Any hair or beard work |
| `references/peoples.md` | Ears, tusks, skin colour, another build; making a head bald |
| `references/hats.md` | Hats and helmets: the kinds, trying a shape, painting, wearing |
| `references/props.md` | Props: input, sheets, shine, limits |
| `references/rooms.md` | Rooms and cabins: what goes in, which side a thing is painted with, limits |
| `references/finishing.md` | Models built in flat colours: the key, edges, shine, glow, wear, paint kept to its part, relief |
| `references/shoulders.md` | Shoulder guards and mantles: the kinds, how they fit and move, which shoulder, the prompt |
| `references/held.md` | Shields, bows, staffs and quivers: the kinds, how each is carried, the carry pose the game must apply |

Each tool also explains itself in the comment at its top, including every flag.
