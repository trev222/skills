# Guns

A gun is a model of its own, put on the hand sockets. **No image model paints it**: its paint is taken straight from one
picture of it, so a good picture is most of the work.

Contents: the picture · laying it level · the trace · top and back · paint · the light version · no picture · in the game.

Read `examples/rifle.py` beside this, with its picture `rifle_level.png`. Run every gun tool with `scripts/guns/py`.

## The picture

`assets/prompts/gun_prompt.txt` with the unit's concept attached: **the unit, full figure, holding the gun at its side, the
gun's whole flat side to the camera**, muzzle down, nothing covering it but the one hand on the grip.

- Name every part **in order from the butt to the muzzle**, and say how each points. "ONE pistol grip, and directly ahead of
  it ONE trigger guard": else grip, trigger and cell come back muddled.
- If there is concept art of the gun, the words must match it.
- Filters often refuse a gun alone or a close view of one in a hand. A full figure holding it nearly always passes. If it is
  refused, don't reword it to get past: see "No picture".
- Draw two takes and choose. Look for a truly level, square side view. One drawn a little from in front shows the muzzle's
  ring as an oval; hide that bit (`g.hide`).

## Laying it level

```sh
$G/py $G/gun.py level holding.png rifle_level.png --box x0,y0,x1,y1 --turn left [--flip] [--fine 0.5]
```

It must end up **muzzle right, top up**. `--turn left` for a gun pointing down. If the grip is then on top, add `--flip`. `--fine`
takes out a slant: the barrel's edge should run along one row. It is enlarged three times, and all numbers from
here on are pixels of that picture.

## The trace

`gun.py grid` enlarges a part with its pixels marked. Read off corners, and write them down part by part before writing
code. Then, in this order:

1. **Scale and origin.** `S` is pixels a metre: the gun's length in pixels over the length it should have. The origin is the
   grip, on the barrel's row.
2. **The big bodies as rounded lofts** (`loft_x` from a top curve, a bottom curve and half widths). `p` 2 is an oval, 4 nearly
   a box; 3 to 3.4 looks machined. A gun of boxes looks like one.
3. **Plates**, 1 to 2 mm proud of the body: the same loft grown 2 to 3 px, cut to the plate's outline with `^` (intersection).
4. **Slots and holes are holes** (`-`), with something dark or lit behind them.
5. Barrel (`turned`), with a real bore. It must be narrower than the body it comes out of, across as well as down.
6. Underneath: strip, guard, trigger, grip (`loft_y`), magazine or cell.
7. `g.add(shape, material, name, smooth)`. `group='cell'` makes a node of its own, for what a reload takes out.

Run `gun.py full` and look at `<out>_trace.png`: your outline in red, picture you missed in blue, places where the picture can't
be used in yellow. Then `look.py`, from several sides.

## The top and the back

**No picture shows them, and a first-person player sees little else.** Build them: a ribbed spine, flush screws, a lit charge
strip, a rear sight with a notch and dots, a front post, a pad with its own edges. `paint='swatch'`: they take their material's
patch. Judge it from where the player's eye is, at the hip and aimed.

## Paint

- `g.swatch`: for each material a clean rectangle of it in the picture. Used wherever the picture can't give paint.
- `g.hide`: outlines of what is not the gun (the hand, the forearm).
- `ground`: a few points of the backdrop all round, so its colour is known.
- `fold`: how far an edge's paint is carried over onto a top or an end. 15 by default; 6 for a broad top, or it streaks.
- `lift`: 1.6 for a dark gun seen close, 1.0 for a pale one.
- A light: a material with a glow colour (`material('leaf', 0.35, 0, (0.4, 0.95, 0.36))`) and `glow=` on the piece.
- Both sides get the same paint, the left one mirrored. Lettering reads backwards on one side: leave it off.

20 seconds, 15,000 to 47,000 triangles, one 2048 picture, 1.5 to 3 MB.

## The light version

For guns in soldiers' hands: 900 to 2,300 triangles that look the same from two metres on. `light()` is a second, thin shape
written by hand in the same pixels with `lowkit` (`prism`, `loft`, `tube`, `drop`); `gun.py light` casts rays from it onto the
full gun and bakes colour, shine, glow and a normal map.

- Share the outlines: both shapes are built from the same lists at the top of the file.
- `only=(...)`: which of the full gun's pieces this shape stands for. Name the ones that sit on it too (screws, plates, frames).
- `out` and `deep`: how far outside and inside the thin shape to look, in pixels. Raised things need more `out`; slots need `deep`.
- Never thin the full gun edge by edge: hard edges turn to shards.
- The normal map is made for how three.js works out its directions. If dents look like bumps elsewhere, flip its green channel.

## No picture

When no picture can be had: shape it as above from the words or a side drawing of your own, make each material with
`pieces.patch()`, and put on spot by spot what a picture would have given with `pieces.worn()`: edges rubbed and chipped,
blotches of colour, stencils that read the right way round on each side. It costs an evening where a picture costs a minute.

## In the game

- In metres, the muzzle towards +z, +y up, the origin at the grip. `g.socket()` writes `grip`, `off_hand`, `muzzle`, `sight` into the file.
- The hands are the hard part. Check them from both sides and behind: aiming, carrying, kneeling, running. A fist closed on air
  doesn't show on the gun alone.
- First person: if the stock fills the view when aiming, bring the gun nearer until it is behind the eye. A hot or lit part near
  the hand lights the arm: keep its light small.
