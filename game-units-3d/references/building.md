# The plain model

Contents: conventions · the base body · clothes · measuring · plates with `Band` · pieces that stand on it · materials ·
joints · a robot · a design that is all detail · triangles · checks.

Read `examples/guard.py` beside this: it has each of these in it, and it built clean. A build script is any Python file
that says `from kit import ...`, builds a `Unit` and ends with `save`. Run it with `$U/scripts/py`.

## Conventions

Metres. +y up, the figure faces +z, **its own left is +x**. Soles at 0. The rest pose is an A pose with the arms 60 to 73
degrees down (`a_pose`): plates are fitted to arms that hang, and the painter sees every side of them. A front view has
its left on the picture's right.

**Build what changes the outline, stands clear, or lights. Paint the rest.** A seam, a rivet, a pocket, a buckle's tongue,
a patch and a crease are paint. A pouch, a strap that stands off, a brim and a lamp are shape.

## The base body

`Body('Regular_Male', a_pose(64, 3, shoulders=12))`. Three are here (`Regular_Male`, `Regular_Female`, `Superhero_Male`), on
one skeleton: 65 joints with the Unreal mannequin's names (`pelvis`, `spine_01..03`, `clavicle_l`, `upperarm_l`,
`thigh_l`, `calf_l`, `foot_l`, `ball_l`, fingers). Unreal, Godot and Unity retargeting tools know them. More builds are in
Quaternius's free pack; `UNIT_BODIES` points at a folder of them.

Their shoulders are higher and broader than most soldier designs: `shoulders=10` or so lets them down.

## Clothes

The body itself, let out:

- `inflate({'thigh_*': 0.018, 'upperarm_*': 0.013, ...})`: metres outwards along the surface, joint by joint.
- `taut('pelvis thigh_* ...', 30)`: cloth lies across hollows. Takes the muscles and the cleft out of a bare body.
- `swell('thigh_l', 'calf_l', [0.2, 0.74, 1.0], [0, 0.04, 0.006], 'thigh_l')`: sleeves and trousers that blouse.
- `cut(mask)`: drop what is hidden for good: the head in a closed helmet, the toes in boots. Never leave a body inside
  sealed kit. Cut by height and place, not by joint: cutting by joint leaves a ragged edge.
- `thinned(below=0.16)` at the end: the hands are two fifths of the base body's triangles, and no one sees them.

## Measuring

Lay the base body over the turnaround first, before building anything:

```sh
$U/scripts/py $U/scripts/outline.py try/guard.glb art/turnaround.png try/over.png --tall 1.80
```

`over_front.png`, `over_left.png`... have a grid in centimetres above the soles and from the middle. **Read every number off
it and write them down as a list** (top and bottom of each plate, its width, what it stops at) before writing code. Judged by
eye, one helmet was wrong three times running. Run it again after every change: the red outline should lie on the sheet's.

Sizes for a soldier of 1.80 m that looked right: helmet 23 to 25 cm high and 19 to 20 wide; chest plate 1.5 cm off the
chest; shoulder plates 1.4 cm off the arm; sole 29 to 32 cm long and 11 to 12.5 wide; pack no wider than the ribs.

An overlap of 0.85 to 0.90 is usual with cloth drawn baggier than it is built. What matters is where the printed
differences are: 1 to 2 cm on plates and head gear, 3 to 4 on cloth. The hands will differ; the design's are drawn loosely.

## Plates with `Band`

`Band(surface, A, B, rows, half-angles, reference, cols)` sends rays at the body along the line A to B, all round or over an
arc, and stands a strip a clearance off what it meets. Hollows are bridged, so it reads as a plate. One call makes a chest
plate, a belt (`half=180`), a shoulder cap, a shin guard, a strap. Because it measures, the same script on another body
gives the same kit in that body's build.

- `surface` is `body.region('spine_*', 'clavicle_*')`: leave the arms out of it, or a chest plate reaches for them.
- The rows' half-angles shape it: narrow at the neck, wide at the ribs.
- `shape(clearance, thickness)`; the clearance may be a function of (along, across): a crease, a dome, a lip.
- `points()` and then `patch()` when an edge has to be bent by hand (the guard's pointed chest plate).
- **The rim must reach in to about 4 mm off the limb**, or a slot of air shows behind the plate from a crouch.

## Pieces that stand on it

Boxes, cylinders, hulls, lathes, tubes, flat bars along a path. `surf.out(c, d, clear)` finds the spot where something stands.

- Three axes given to `place` must be right-handed (`z = x × y`), or the piece is inside out. `faults.py` finds it.
- A box on a curved plate touches it along one edge. Sink it a few millimetres (`sink=`). Keep `stood` and call
  `hanging()` at the end, as the guard does: it names each corner that stands on air.
- `lathe`'s profile goes from the bottom up.
- Give every piece a **name**. Checks, paint repairs, classes and prompts all use it.

## Materials

`define(name, 'rrggbb', rough, metal, glow, wear)`. The colour does three jobs: the painter is told by it what each part is,
keeps near its tone, and the finish looks up shine and glow by it. So: near the tone it will be painted; plainly
different from what it touches; never white (that is the sheet's background). One to a material, up to about 25.

## Joints

- A plate goes on **one joint** where it can. Shared half and half, a rigid plate crumples when the limb moves.
- A shoulder cap on cloth: half collar bone, half upper arm. On a robot: all upper arm.
- A knee pad: its top on the thigh, its foot on the shin, shading over across the knee.
- What lies on cloth (a collar, a strap, a belt): `body.skin(points, ['spine_03', 'clavicle_l'])`, the weights of the
  nearest body, only from those joints.
- Boots: the toes bend, the shaft goes with the shin.
- `socket(name, joint, position, forward)`: where a game puts the gun, the eyes, a flame. At least `hand_l`, `hand_r`, `eyes`.

## A robot, or anything with no body under it

Use `Body(...)` for its skeleton alone and don't add its triangles. Build from lofted ovals (`grid` over rings), lathes, plates,
rods and tubes, **each rigid on one joint**. A piston or cable that crosses a joint has one end on each side: weight its
corners so. Leave real gaps (a spine you can see past, a hollow under the ribs): they are what says "not a man". Give
every open shell an inside. Put a ball or a cylinder in each joint so that no pose opens a hole.

## A design that is all surface detail

Build a **smooth solid with the turnaround's outline** and let the painter copy the detail onto it. A figure assembled from
hundreds of rods and boxes is painted, faithfully, as hundreds of rods and boxes.

## Triangles

Around 10,000 for the full body is plenty; 12,000 where a pack or a cloak needs them. `UNITS_TALLY=1` prints where they went.
Crowds cost by the body (draw calls and joints), not by the triangle: see `painting.md`, "In the engine".

## Checks before any painting

1. `faults.py`: no see-through surface, no floating piece.
2. No `hangs in the air` lines.
3. `outline.py`: front, sides and back.
4. Clay from a quarter in front, a quarter behind and above, beside the concept. **A match from four flat sides can still be a
   box in the round**:
   `SK=<repaint-3d>/scripts; $SK/py $SK/shots.py try/clay.png try/guard.glb --clay` (and `--head`, `--spread`).
5. Show it to the person. A change of shape now costs a minute; after the paintings it costs the paintings.
