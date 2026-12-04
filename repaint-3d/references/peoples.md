# Another people on the same body, and making a head bald

Contents: the rule about order · the tools one by one · making a head bald · a new face on the
same clothes · ears, tusks, skin colour, build · what went wrong.

One painted human can become an elf, a dwarf or an orc without being painted from scratch: the
marks that are **shape** (ears, tusks, build) are made by small tools, the **face** is one head
painting, and the clothes are the human's paintings reused. These tools were written for one
skeleton (joints named `head`, `neck_01`, `spine_01..03`, `pelvis`, `clavicle_l`, `upperarm_l`,
`lowerarm_l`, `hand_l`, `thigh_l`, `calf_l`, `foot_l`, ...). Read a tool's header before using it
on another.

## The rule about order

A painting only fits the shape it was painted over. So:

1. Shape that the painter must **see** (long ears, eyebrow blades) is made **before** the
   photographs, on the shape the paint will be wrapped onto and on the painted copy that is
   photographed. Both get the same change.
2. The paint is wrapped onto that same shape.
3. Shape that moves corners but leaves the picture alone comes **after** the wrap: tusks
   (`tusks.py`), a head stood back (`neck.py`), a new build (`people.py`), a forehead or ears put
   right late (`headshape.py`). The paint rides along.
4. Hair is built last, on the finished shape.

## The tools one by one

`run.sh` is these steps in a fixed order. When a job needs another order, or a painting from an
earlier run with its own views file, call them yourself (`py` is `$SKILL/scripts/py`, and each
tool is in `$SKILL/scripts/`):

```sh
py sheets.py <model.glb> <stem> [--clay | --flat]      # <stem>_body.png/.json/_mask.png and <stem>_head.*
zsh paint.sh <out.png> <prompt.md> <image>...          # one painting
py fit.py <views.json> <mask.png> <painted.png>        # how well it sits
py wrap.py <model.glb> <out.glb> <body.json>:<body_painted.png> <head.json>:<head_painted.png>:8 \
           [<neck.json>:<neck_painted.png>:8] --smooth [--hands 0.12]
```

`wrap.py` takes any number of `views.json:painting[:weight]` pairs. Each painting comes with the
views file it was painted over, so a body painting from an earlier run still fits as long as the
body under it has not changed shape. (Copying a painting into a new `run.sh` folder only works if
the model's whole outline box is unchanged, because `sheets.py` lays the views out from that box.
Taller ears or removed hair change it. Then use the earlier run's own `.json`, as here.)

## Making a head bald

Hair is built on a bald head (`hair.md`). Two cases:

**The hair is separate pieces set on the skull.** `bald.py` takes them off: a piece counts as
hair if it is not the body and its top stands more than 8 cm over the head joint (`--above`).
`--min 600` takes off only big pieces, for a head with other tall pieces such as long ears.

**The hair is the skull's own surface.** `baldskull.py <in.glb> <bald guide.glb> <hair mask.png>
<out.glb>` draws every hair corner in onto the skull of a bald guide model of the same character
on the same skeleton. It needs that guide and a mask picture, in the model's own layout, that is
red where the colour picture is hair.

Either way, what was under the hair is now hair-coloured paint on a bald head, and the painter
takes it off. With `S` the shape the first paintings were made over (the model, or the run's
`src.glb`), and `first/` the first run's folder:

```sh
py bald.py S.glb bald/src.glb                              # the shape to wrap onto, without hair pieces
py bald.py first/unmoved.glb bald/photo.glb                # its painted copy, to photograph
py sheets.py bald/photo.glb bald/bald --flat
# bald/head_prompt.md from assets/prompts/change_head_prompt.md: "remove ALL of the hair ..."
zsh paint.sh bald/bald_head_painted.png bald/head_prompt.md bald/bald_head.png
py fit.py bald/bald_head.json bald/bald_head_mask.png bald/bald_head_painted.png
py wrap.py bald/src.glb bald/out.glb first/first_body.json:first/first_body_painted.png \
           bald/bald_head.json:bald/bald_head_painted.png:8 --smooth
```

`first/unmoved.glb` is the first run's `out.glb` if that run had no `head_back`. If it had, its
`out.glb` has the head moved since the paintings were made: wrap the first paintings onto `S`
again without `neck.py` to get a copy to photograph, and run `neck.py` on `bald/out.glb` at the
end with the same numbers. The bald painting has come back in place (0.98 to 0.99) with the face
untouched.

## A new face on the same clothes

The same pattern, with the people's own drawing as the face to follow:

1. Shape marks the painter must see (ears, blades) on `src.glb` and on the copy to photograph.
2. `sheets.py --flat`; paint the head with `change_head_prompt.md`, the drawing attached as "the
   face to paint: follow its features and colours, in the positions of image 1". Paint it bald
   (and clean-shaven, if beards are coming). Tell an orc's painter to paint no tusks.
3. `skintone.py` on **copies** of the human's body and neck paintings, so hands and neck match
   the new face (next section).
4. `wrap.py` with the recoloured body painting and its own views file, and the new head painting.
5. `tusks.py`, `neck.py`, `people.py`, in that order, as needed.
6. Hair (`hair.sh`), on the result.

## Ears, tusks, skin colour, build

**`elfhead.py <in> <out> --sheet <head.json> <head_painted.png> [--ear 0.105] [--brow 0.09]`**
Each ear (a small solid of its own) is drawn out to a point, and a thin tapering blade is added
from the outer part of each painted eyebrow (it finds the eyebrows in the head's painting).
`--out`, `--up`, `--back` set the way the ear is drawn out, `--thin` how much it narrows. An
orc's shorter ear that stands out sideways: `--ear 0.045 --out 0.75 --up 0.45 --back 0.5 --thin
0.55 --brow 0` (`--brow 0` adds no blades and needs no `--sheet`). Run it twice with the same
flags: on the shape to wrap onto, and on the painted copy to photograph. Tell the painter the
blades are the eyebrows, to be painted dark to their tips.

**`skintone.py <model.glb> <views.json> <painting.png> <out.png> --like <head_painted.png>`**
(or `--to RRGGBB`). Changes the colour of bare skin in a painting and nothing else: green hands
and neck for an orc, or a human-coloured neck brought to a ruddier painted face. Skin is found by
place (hands, neck, head, top of the chest: `--parts`) and by colour learnt from the hands. The
model and views must be the ones that painting was made over.

**`tusks.py <in> <out> --sheet <head.json> <head_painted.png> [--rise 0.020] [--thick 0.0052]
[--apart 0.74] [--half 0.029]`** After the wrap. Two tusks at the corners of the mouth, coloured
from a small ivory strip written into the picture, so no painting has to hit them. The mouth is
found in the head's painting; `--half` gives its half-width outright for a mouth drawn turned
down at the corners (the finder follows one row and stops early).

**`people.py <in> <out> <people>`** After the wrap, before hair. Another people's build: bone
lengths and girths changed by a short table (`dwarf`, `orc` for women; `dwarf_man`, `orc_man`),
the paint untouched. Add a row for a people of your own. Numbers measured off real models gave a
dwarf who read as a short human; limbs, head and shoulders had to be pushed further.

**`headshape.py <in> <out> [--slope 0.012 --even 10] [--spin 60 --out 0.008]`** A finished head's
shape put right with no repainting: `--slope` leans back a forehead that stands straight up and
juts out under sleek hair; `--spin` turns tall ears that were built flat and facing the front, so
they show from the side. Best run **before** anything is photographed. If the paintings already
exist, run it last instead, on each finished file (put the flags in the hair folder's
`finish_flags` and `hair.sh` does it), and keep the bald character's old shape for building hair
on. A reshaped file is marked and refused a second time.

## What went wrong

- **Tusks beside the nose, or side by side under it.** The mouth was looked for in the wrong
  place, or its line turned down and the finder stopped after a centimetre: `--half`, `--apart`.
- **A pink line round a green neck** where skin meets collar: those pixels are a blend of skin
  and cloth. `skintone.py` gives them the change in part.
- **A step in tone at the jaw**: the new face is another tone than the old neck. `skintone.py
  --like` the new head painting.
- **Full hair swallowed the ears and eyebrow blades.** Say in both hair prompts that they stay
  in plain sight.
- **The face is only painted.** A strong jaw or cheekbone in paint is still the human's shape
  under it.
