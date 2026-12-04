# Hair and beards: a shape built from the painter's drawings

Contents: what you need · the folders · running it · wording a style · flags · colour ·
beards · many styles at once · what goes wrong · a hairline too far back · long ears kept
clear · limits.

Hair stands off the head, so paint alone cannot make it. Here the painter designs the hair and
its shape is built from what it drew: the style is drawn on eight views of a bald head, space
round the head is cut into 3 mm cubes, and a cube is hair where the views that can see it agree.
A second painting, made over photographs of the built shape, gives it clean paint.

## What you need

- **A bald, painted character** (`out.glb` of a `run.sh` run, made bald: see "Making a head bald"
  in `peoples.md`). Hair is built on whatever shape it is given, so finish the head first.
- **The style in words**, and design pictures if there are any.

## The folders

```
<hair folder>/
  hair_prompt.md, hair2_prompt.md     the two prompts, for every style (written from the templates if missing)
  tint          optional: one colour for all styles, six hex digits
  paint_flags   optional: flags for hairpaint.py (--streaks 0.10)
  finish_flags  optional: flags for headshape.py, run on each finished file
  <style>/
    style.txt   the style in words, no colour
    card*.png   optional: one or two design pictures (front, back), taken in name order
    frame       optional: flags for hairsheet.py
    build_flags optional: flags for hair.py
    tint        optional: this style's colour
```

Results in `<style>/`: `w_hair.png` (the eight photographs), `w_hair_painted.png` (first drawing),
`built.glb` and `built_check.png` (the shape), `w_hair2.png` and `w_hair2_painted.png` (second
painting), `out.glb` (the character wearing the hair as a second part), `check.png`.

A design picture may show another character: the prompt says to take the cut only. If it shows a
whole figure, crop it to head and chest first, or the hair is a speck.

## Running it

```sh
zsh $SKILL/scripts/hair.sh <bald.glb> <hair folder> <style>           # the whole chain
zsh $SKILL/scripts/hair.sh <bald.glb> <hair folder> <style> draw      # stop after the first drawing
zsh $SKILL/scripts/hair.sh <bald.glb> <hair folder> <style> build     # build the shape from the drawing that is there
zsh $SKILL/scripts/hairbatch.sh [draw|build] <bald.glb> <hair folder> <style> <style> ...
```

After the shape is built, `hair.py` prints how much of each drawing's hair the shape covers:
0.85 to 1.0 is usual. **A view at 0.00, or most views under 0.6, is the alarm.** Then look at
`built_check.png`: each drawing with what was read as hair in green and the built shape's outline
in pink.

After any change to a shape, move `w_hair2_painted.png` away: it was painted over the old shape.

## Wording a style

`style.txt` is dropped into both prompts. What has worked:

- Describe the cut from the front, the sides and the back, and where it ends ("to the shoulder
  blades", "a medium oval bun low at the nape, plain to see from the back and the sides").
- **Thin things must be asked for thick.** Slim braids down the chest were not built at all until
  asked for "as thick as two thumbs"; plaits "as thick as a wrist".
- Several plaits in a row: "close together and touching". Gaps between them build as holes.
- A forked beard: "one mass, split only in its last six centimetres".
- Say what is **not** there ("unbraided, no crown braid"; "no moustache").
- Shaved parts: "plain bare skin".
- Bands and ties: "of the hair's own colour", because the whole hair takes one tint.
- No colour words: the colour comes from the tint.

`frame` sets how far down the panels reach. The less they hold, the larger the head is drawn:
`--drop 0.40 --half 0.24` (the default) holds hair to the shoulder blades; `--drop 0.21 --half
0.17` suits a bun or a crop.

## Flags for `hair.py` (in `build_flags`)

| Flag | For |
| --- | --- |
| `--mirror 1` | A style that is the same on both sides. One of a pair of slim front locks often vanishes otherwise. |
| `--allow 2 --tol 4` | Braids down the chest, a thin chin braid that came out in bits. |
| `--proud 0.002` | A slim tail lying on the back that came out in pieces (hair within 5 mm of the body is otherwise taken as paint on it). |
| `--round 0.008 --tris 3200` | A big wild style (a mane, two high tails) that came out as flat planes or a veil. Loses slim locks, and keeps the largest piece only: not with a beard that does not join the hair. |
| `--beard 0.10 --topsay 0` | Any style with a beard or moustache (see below). |
| `--shift 1` | Hair hanging beside small dark details of the clothes (a tunic's lacing) that got joined on. |
| `--tris 2400` | How many triangles the hair is thinned to. |

## Colour

Every style is **painted in one dark colour** (the templates say dark chocolate brown) because
that is how hair is found in the drawings. The real colour is a tint, applied at the end with the
painted lights and darks kept: put six hex digits in `tint` (pale blond `e9dcae`, silver `c9ccd2`,
copper `b5562a`, charcoal `3b3330`).

- If the clothes are brown too, change the colour the prompts ask for to one that stands apart
  from them (deep navy), and tint afterwards. It must be a dark colour.
- True black hides the painted locks; use a charcoal.
- Very saturated bright tints can glare under a game's light. Look in the game before settling.
- Lighter streaks: ask for "broad ribbons of a clearly lighter tone along some locks" in the
  second prompt and put `--streaks 0.10` in `paint_flags`.
- Eyebrows are not hair here and keep their painted colour.

## Beards

A beard is built as part of the hair. Copy `assets/prompts/beard_hair_prompt.md` and
`beard_hair2_prompt.md` into the hair folder as `hair_prompt.md` and `hair2_prompt.md`, start
from a head painted bald **and clean-shaven**, and give every bearded style
`--beard 0.10 --topsay 0` in `build_flags`. That flag:

- lets a patch of hair below the nose count even if it joins no other hair (a goatee);
- hangs the beard on the head bone further down in front of the neck, so it turns with the head;
- keeps the nose in sight: nothing is built in front of the face from just under the nose's tip
  up to the brows (painters draw a moustache hard up under a slightly shorter nose);
- with `--topsay 0`, stops the view from above having a say below the head.

A thick short beard leaves a dark gap at the mouth (the hair is a shell, open inside). Ask for a
short beard "painted flat on the skin, with no thickness of its own", or for no moustache.

For a head with long ears, tusks or other marks, add a line to both prompts that they "stay as
they are and in plain sight".

## One style, many outfits: `wearhair.py`

A finished style can be worn by the same body in other clothes, with no new painting:

```sh
py wearhair.py <bald character.glb> <style>/out.glb <the style's bald.glb> <out.glb>
```

- `<the style's bald.glb>` is the bald character the style was built on (`hair.sh`'s first argument).
- `<bald character.glb>` is who is to wear it: bald, with the same head and skeleton. The tool
  checks this and stops with "not the same head" otherwise.

Both halves of a style go across: the hair part (its picture, and its skin weights, so long hair
still goes with the neck and back), and the hair painted on the skin (hairline, scalp under the
hair). The second is found as the difference between the style's skin picture and its bald
character's, and is added at the same place on the new character's head. The two pictures are
laid out differently, so places are matched in space.

To make an outfit bald without a new painting: take the hair off the shape the outfit was painted
over, and wrap the outfit's own body painting with the bald head painting made earlier, each with
its own views file:

```sh
py bald.py <outfit run>/src.glb <outfit run>/bald_src.glb
py wrap.py <outfit run>/bald_src.glb <outfit run>/bald.glb <outfit run>/<name>_body.json:<outfit run>/<name>_body_painted.png \
           <bald run>/<bald>_head.json:<bald run>/<bald>_head_painted.png:8 --smooth
```

For another colour, make the style again with `hairpaint.py ... --tint <hex>` (seconds, no
painting) and wear that. The tint is the hair's middle tone, and its lights come out paler: a
saturated tint (`d2a85a`) came out yellow, `b8935a` a natural dark blond, `a04e2a` auburn,
`2b2522` black, `c9ccd2` silver, `8a5a36` light brown.

Then a hat, if any, with `wear.py`: the hair is tucked under it (`hats.md`).

So a cast is cheap: 9 women were put together from 9 outfits, 8 styles, 7 colours and 5 hats with
no painting at all, about half a minute each.

## Many styles at once

Do them in three stages, looking between each, so no second painting is spent on a bad shape:

1. `hairbatch.sh draw ...` for all styles; look at every first drawing.
2. `hairbatch.sh build ...`; read the coverage lines, look at `built_check.png`, and photograph
   doubtful shapes: `py hairsheet.py <style>/built.glb <style>/w --again <style>/w_hair.json built`.
3. `hairbatch.sh ...` for the full run.

Two or three batches can run side by side.

## What goes wrong

| What you see | Why, and what to do |
| --- | --- |
| Nothing built, or a view covering 0.00 | Hair the same brightness as the clothes, or a view read as showing no hair. Check `built_check.png`; choose a painting colour that stands apart from the clothes. |
| The hair cut flat like a veil, or faceted planes | A ragged big shape thinned too hard: `--round 0.006` to `0.008`, `--tris 3200` to `3600`. |
| A hole over the crown with bald skin in it | Should not happen (hair is at least 9 mm thick over the skull wherever most views draw it: `--cap`). Check the first drawing shows hair on top in the view from above. |
| One of a pair of locks missing | `--mirror 1`. |
| A braid that vanished or came out short | Ask for it thicker; `--allow 2 --tol 4`. |
| Clothes' details joined to the hair | `--shift 1`. |
| Hair-coloured marks on the clothes by the collar | Should not happen (hair is painted on skin only). If it does, the bald character's skin there is not skin-coloured. |
| The painter did not keep to the one colour | It usually still builds. The design picture's colour leaked: say "whatever colour the design shows" (the templates do). |
| The first drawing's face is a bit larger than the photograph's | Expected. Only the hair is taken from the first drawing. |
| A tall forehead and bare temples: the hair starts too far back | The shape was built behind the drawn hairline. `hairline.py` (below) paints the missing scalp from another style's hairline. |
| Hair-coloured flecks on long ears, or a wedge of hair in an ear's hollow with the rim and lobe standing out of it | Paint that landed on the ear, and the hair's surface lying on the ear's face. `ears.py` (below). |

## A hairline that sits too far back: `hairline.py`

Hair swept flat over the scalp has no thickness for `hair.py` to build, and the first drawing's
head is not drawn exactly on ours. Sometimes the shape then starts well behind the hairline that
was drawn: a tall forehead, bare temples, a head that looks shaved at the sides. The second
painting cannot mend it (it is told to keep the shape it is shown). Look at the style with its
hair part taken off to be sure: the scalp's paint stops where the shape does.

```sh
py hairline.py style.glb donor_style.glb bald.glb mended.glb
```

`donor_style.glb` is another finished style on the same bald character whose hairline is right
and whose hair is up or short (its edge at the nape is then a hairline too). Its hairline is read
as a height for every direction round the head, the same on both sides, and all the scalp above
that line which this style left bare is painted in this style's own hair: each spot takes the
colour of the nearest of its hair part. Ears stay bare. No painting is spent, and a tinted style
keeps its tint: run it on the tint.

Flat paint there reads as hair pulled tight to the head, which is right for hair worn up. It will
not do for a fringe or loose hair at the face: those need the shape, so build the style again.
For a bare corner beside a parting or a bare temple under full hair it has also looked right: the
patch is small and the shape above shades it.

**Which styles need it: `hairlook.py`.** After a batch of styles, measure them all at once:

```sh
py hairlook.py bald.glb donor_style.glb style1.glb style2.glb ...
```

For each style it prints the square centimetres of scalp, above the donor's hairline, that are
neither painted as hair nor under the hair's shape: all of it, then front, temples and back.
Nothing is written. Of fifteen styles on one head: eleven had under 5 (nothing to see), three had
6 to 17 (a bare temple, a tall corner of the forehead: mended, and better for it), one had 127 (the
one that looked shaved at the sides). Take close pictures of any over 5 from the front and from 40
degrees either side before mending: a side parting counts for a few and needs nothing.

The donor's hairline is read as `hairline.py` reads it, which needs a donor worn up or cut short.
If it prints `NOTE: the donor itself has ... cm2 of scalp that counts as bare`, the hairline was
read too low: the donor's hair hangs and is painted on the neck and shoulders, or its paint
touches long brows or ears. Add `--crown 1`: the hairline is then read from the crown down, to
where the paint that comes down from the top of the head stops. It reads the temples higher than
they are, so its numbers are lower (the shaved-looking style 56, the three mild ones 1 to 3):
look at anything over 1, and read the front and temples numbers, not the back. Sixteen styles on
four other heads (long-eared elves with hanging hair, a pale blonde, a dwarf, an orc) all came to
under 1 this way, and close pictures agreed: nothing to mend.

## Long ears kept clear of the hair: `ears.py`

A long ear stands in front of the hair and is always in sight. A finished style leaves two kinds
of mark on it, and both are worse where the ears were turned after the hair was built
(`headshape.py --spin`), because the hair was built round the ear's old place:

- **Paint.** Flecks and patches of hair colour on the ear's own skin: the second painting shows
  hair just behind the ear's edge and a pixel or two of it lands on the ear, and skin no view
  shows keeps the hair colour `hair.py` gave it.
- **Shape.** Where hair lies right behind an ear, its surface runs almost along the ear's face
  and its coarse triangles poke through: a wedge of hair in the hollow of the ear, with the rim
  and the lobe standing out of it as two prongs.

```sh
py ears.py style.glb bald.glb mended.glb
py ears.py style.glb bald.glb mended.glb --skin 0.001    # where bare skin shows in front of the ear without it
```

No painting is spent. The ears' paint is put back to the bald character's. Then each ear is looked
at from the side its outer face looks to, and the hair in front of that face is taken patch by
patch: a patch that lies close on the face (six tenths of it within `--deep`, 15 mm) is pushed
straight back to just behind the ear, all of it; a patch that is mostly thicker hair is left, all
of it (a thick lock over the ear, or the mass by the temple that only overlaps the ear from that
side). The triangles of a patch are cut small first (`--edge`, 12 mm), so that only the hair at
the ear moves: this adds triangles to the hair, 0 to 850 a style on twenty styles, about 330 on
average. The hair's picture, weights and the rest of its shape stay. It can be run twice: the
second time moves nothing.

**`--skin 0.001` for an ear whose root lies behind the cheek** (the elf ranger man's). Seen from
the side such an ear's face looks to, its root is behind the cheek's skin. Hair
lying on that skin is not on the ear, and pushed behind the ear it goes under the skin: a ragged
patch of bare skin in front of the ear, worse than the fault. With `--skin`, the ear's face counts
only where it is in sight past the head's skin, and pushed hair stops a millimetre above the skin.
Try without it first, look at the ear from 60 degrees to the front, and add it if bare skin shows
there. The line printed for each ear ends with how much of the pushed hair still stands in front:
with `--skin`, 0.1 to 0.3 cm2 has stayed at the ear's front edge, which does not show.

A small island of hair left hanging by pushed corners alone (the tip of a spike whose foot went
behind the ear, standing through the ear as a thorn) is folded away onto them: `--stray`, the most
surface of its own such an island may have, 4 cm2.

To have `hair.sh` do it as its last step, put a file `ears_flags` in the hair folder (flags for
`ears.py`; it may be empty).

What was learned on the way:
- Moving only the corners of the hair's big triangles dents the hair three centimetres from the
  ear and opens holes onto bare skin. Cut them small first.
- Trimming a thick mass where it thins out over the ear leaves its edge as ragged steps, worse
  than the overlap was. Whole patches, moved or left.
- Seen from the front, the sides and the back, the hair keeps its shape. Close up, a few
  millimetre-sized bits can remain by an eyebrow blade, and a strip of bare skin can show in front
  of the ear where hair went under the skin (`--skin` is for that).
- Look from the front too, not only from the ear's side: a spike of hair through the ear shows as
  a sliver from the side and as a thorn from the front.

Not for ears a style is meant to hide: a short human ear under hair keeps its hair colour for a
reason (where its tip pokes through, it does not show). Ears that are one skin with the head are
not found, and nothing is done.

## Limits

- The shape is the largest one the drawings agree on: rounded and full, a blunt lower edge, no
  hollow between hanging hair and neck. Thin curls come out crude; crests and topknots come out
  as lumps, not spikes.
- Long hair is one piece hung on head and spine. Raised arms pass through locks that hang in
  front of the shoulders.
- Each result is the whole character again with the hair as a second part (2.5 to 3 MB). To let
  one body wear any hair, the hair part and its patch of scalp paint want splitting off. Not built.
- Ties, rings and bands take the hair's tint: no metal.
