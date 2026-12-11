# Painting, finishing, lower levels, the engine

Contents: the three paintings · the prompts · reading the fit · brightness · lower levels · in the engine · a change after
painting.

`unit.sh` runs all of it. `repaint-3d` does the photographing, wrapping and finishing; its `references/characters.md` and
`finishing.md` explain each tool and every line they print.

## The three paintings

About two minutes each with Codex.

1. **Body**: four sides at one scale, 1536 x 1024. About 480 pixels a metre.
2. **Head**: the head and shoulders from the same four sides, 1024 x 1024, about twice as large.
3. **From above**: the model as painted so far, unlit, from straight above. The first two see nothing that faces up, so
   helmets, shoulders and packs come out in streaks. The painter cleans them.

Look at each sheet before filling in its prompt. Keep the top of a pack, collar or shoulder plate out of the head sheet's
band if you can: anything wide up there shrinks the helmet on it (`head scale` falls).

## The prompts

Written by `prompts.py` from the build: what each flat colour is, and which pieces are made of it. You fill in the
`<<EDIT>>` parts. Leave the rest as it stands; it is what keeps a painting in place. `examples/prompts/` has the guard's
four as they were sent (body, head, top, and the engineer's kit): that much detail is what it takes.

- **One line a part, from the top down: material, colour, wear, and the small things on it by name.** Raised borders,
  inset panels, chipped pale edges, rows of rivets, seams, vents, stitching, two or three tones of the metal. "Smooth,
  seamless, modern" comes back as plain grey boxes. A clean design needs as much said as a worn one.
- Say which marks are on one side only: "on the front of its LEFT thigh only".
- Never "pure white" for a part: the wrap takes white for background. Pearl, bone, chalk.
- Pockets, buckles, patches, laces: "painted flat".
- No weapon. The design board shows one; the template says not to paint it.
- If a filter blocks a sheet, don't reword it to get past. Take a hand-made painting, another painter, or tell the person.

## Reading the fit

`fit.py` prints, for each view, how much of the model's outline the painting covers. Body 0.94 or more, head 0.95, from above
0.97. **Lower means the painter moved a figure**: move that painting away and run again. `best ... at shift +6,+0` with a
much better number means a whole figure slid: `reframe.py`, or paint again.

`seen squarely 0.4 ... unseen 0.5` is normal here. A plate's back and everything under it counts as unseen.

Look at every round thing in the paintings. Painters fill round valves and badges with car makers' signs and letters they know.

## Brightness, shine, glow

`finish_flags` holds `--lift`: painters paint dark things darker than a game's light shows. 1.55 for dark camouflage under
grey sky, 1.3 for mixed cloth and plates, 1.15 for rusty steel, less for anything bright. Shine, glow and worn edges come from
each material's `define()`. Change them there and run `unit.sh` again: no painting is repeated.

On clean steel, add `wear=0.0025` to the plates and put an empty file `within` in the unit's folder: each part's paint is
kept off its neighbours and the bright edges are drawn from the shape. On a worn unit leave both off.

**Judge the finish in the game's own light**, in the darkest and the brightest place there is. Steel that looked right in a dim
viewer glared like chrome in full sun. Retune lift, roughness and metalness before repainting anything.

## Lower levels

`lod.py` (run by `unit.sh`) writes about 3,000 triangles with a 512 picture (past 22 m) and about 860 with a 256 picture (past
60 m), on the same skeleton, with no painting. One clip drives all three. Judge them at the size they are seen at. Other
sizes: `lod.py unit.glb --tris 3000,800 --size 512,256`.

## In the engine

- One skinned mesh, one opaque material: colour, roughness and metalness, glow. 1.5 to 2 MB for the full body.
- **The lower levels' pictures are WebP if the full body's are, otherwise JPEG.** For WebP put `--webp` in `finish_flags`.
- **The rest pose is an A pose.** Clips that set joint rotations outright play as they are. Additive clips and retargeting need
  to be told.
- Sockets are in the scene's extras: `{ joint, position, forward, up }`, in rest space. In three.js:
  `gltf.scene.userData`. Elsewhere read them at import.
- Steel needs something to reflect: give the scene an environment map, even a plain grey sky.
- Bloom: keep the threshold above what sunlit plates reach, so only the lights bloom.
- Many units: the cost is per body (a draw call and its joints), not per triangle. Draw them instanced, work out the joints of
  only those in view, and swap levels by distance.

## A change after painting

- **Colour, shine, glow**: `define()`, then `unit.sh`. Free.
- **A piece moved a little**: `carry.py` keeps its paint. Copy the plain build, its `_parts.npz` and `.json`, and the painted
  `out.glb` into `<unit>/carry` **before** changing the build; its header has the rest.
- **The overall size changed by millimetres**: the sheets' layout slides and every painting is a few pixels off. `reframe.py`.
- **One fault in a finished painting**: attach that painting alone, ask for the one change and nothing else. It stays aligned.
- **A changed shape**: paint that sheet again, and the one from above after it.
