# Things a character carries: a shield, a bow, a staff, a quiver

A thing in the hand stands off the body and has to stay rigid, so it is a piece of its own: built
in code, painted alone like a prop, and then given to any character.

## The chain

```sh
py held.py run/held_kite.json --kind kite                 # the shape, in plain colours
py prop.py sheets run/held_kite.json run/held_kite        # held_kite_all.png: front, left, back, right
# write run/held_prompt.md, then one painting of the _all sheet:
zsh paint.sh run/held_kite_all_painted.png run/held_prompt.md run/held_kite_all.png run/kite-ref.png
py fit.py run/held_kite_all.json run/held_kite_all_mask.png run/held_kite_all_painted.png
py prop.py wrap run/held_kite.json run/piece.glb run/held_kite_all.json:run/held_kite_all_painted.png --size 1024
py hold.py character.glb run/held_kite.json out.glb --paint run/piece.glb
```

One painting a piece. A shield's picture is 1024 across, a bow's or a staff's 512.

## The kinds (`held.py`)

| Kind | What it is | Size (for a figure 1.8 m tall) |
| --- | --- | --- |
| `kite` | a knight's shield: wide at the top, tapering to a point, bowed across | 49 x 99 cm |
| `tower` | a taller, straighter shield with a flat top and a short point | 47 x 118 cm |
| `longbow` | a plain long bow, strung | 155 cm |
| `recurve` | a shorter bow whose tips curl forward, strung | 134 cm |
| `staff` | a pole with three rings round a star at its head and a spike on top | 193 cm |
| `quiver` | a leather case with five arrows standing in its mouth, slung on the back | 64 cm with its arrows |

Each is a few lines in `held.py`; a new kind is added there. All are built in one frame: +y up
along the piece, +z its front, the origin where it is held (a shield's middle, a bow's handle, a
staff's foot, a quiver's middle). A shield is a closed solid (face, back, rim), so its two sides take different paint.

## How each is carried (`hold.py`)

- **A shield goes on the forearm** (the left): its point towards the hand, its face away from the
  body and a third of the way round to the front. It moves with the forearm, so it hangs right in
  every animation and needs nothing from the game.
- **A bow or a staff goes in the hand** (bow left, staff right) in a **carry pose**: the upper arm
  down, the forearm forward, the hand level with the palm turned in and the fingers closed. The
  piece is upright in that pose, a staff with its foot on the ground.
- **A quiver goes on the back**, leaning so that its mouth stands over one shoulder (the right
  unless `--hand l`). It is laid along the back's own slope, a finger clear of whatever the wearer
  has on there (a cape, a mantle, hair), and goes with the upper back's joint. Like a shield it
  needs nothing from the game.
- `hold.py` sizes the piece to the character (their height over 1.8) unless `--scale` says.
- One thing a run: for a bow and a quiver, run `hold.py` twice, each on the last one's output.
  Give the quiver after the cape and the shoulder piece, so it comes to lie outside them.

Try it first without `--paint`: the piece in its plain colours, to see how it sits.

## The carry pose needs a few lines in whatever plays the character

An animation knows nothing of the staff: left alone, the arm swings and the staff with it. So
`hold.py` writes the pose into the file (`scenes[0].extras.hold`, which three.js gives you as
`gltf.scene.userData.hold`), and the player puts that arm in the pose AFTER its animation, every
frame:

```ts
// hold = [{ hand, world: [[bone, [x, y, z, w]], ...], local: { bone: [x, y, z, w], ... } }]
model.getWorldQuaternion(modelTurn);
for (const [bone, q] of world) {            // upper arm, forearm, hand: parent first
  bone.parent.updateWorldMatrix(true, false);
  bone.quaternion.copy(bone.parent.getWorldQuaternion(tmp).invert()).multiply(modelTurn).multiply(q);
}
for (const [bone, q] of local) bone.quaternion.copy(q);   // the fingers
```

`world` turns are in the model's own space, so the arm comes out the same whatever the shoulder
and the trunk are doing, and the staff stays upright. A shield has no pose and needs none of this.

**Not rigid: keep some of the animation's swing.** Put on exactly like that, the arm is a statue's
while the rest of the body walks. Before replacing the bones, read how far forward the animation
has that upper arm (the angle, in the model's space, of the line from the shoulder joint to the
elbow joint: `atan2(z, -y)`), and keep half of it, 0.3 radians at most (a seated arm reaches far
forward):

```ts
upper.quaternion = inverse(parentWorld) * modelTurn * turnAboutX(-swing) * q     // the hand goes forward and back
hand.quaternion  = inverse(parentWorld) * modelTurn * turnAboutX(swing / 4) * q  // the thing leans with it
```

The forearm keeps its own turn, so it stays pointing forward. The lean of a quarter is about what
keeps a staff's foot where it stands while the hand moves. Standing, the swing is almost nothing.

## The prompt

Say what each view shows, as for a cape: for a shield, "the FRONT view shows its face, the BACK
view its back, and each SIDE view shows it edge-on as a narrow upright strip"; for a bow or a
staff, "it is a thin piece: in every view it is a narrow upright shape. Keep it that thin." Give
one line per part, and say that details which stand out of the design (thorns, teeth, spikes) are
"painted flat inside the outline". The reference is the piece cut out of the character's drawing,
with "paint the shield only: no hand, no arm, no figure".

## What came back

Five pieces were made this way. The two shields fitted at 0.94 to 0.99 and look as drawn (emblem,
riveted rim, planks and straps on the back). The long bow and the staff scored far lower on
`fit.py`'s overlap (0.26 to 0.85, and 0.55 to 0.62): on a shape six pixels wide, paint one pixel
off is a large share of it. Both still wrapped well: for a thin piece, look at the result, not
the number. One painting, the short bow's, was refused by the painter's own content filter; that
bow was first carried in its plain colours (`hold.py` without `--paint`). A refusal is the
painter's rule: do not reword the request to get round it.

A quiver was painted twice, for two designs (one plain stitched leather, one with a pale leaf on
its outer side), at 0.93 to 0.95: its arrows are thin, so the number runs a little under a
shield's. Its `+z` side is the one seen from behind the wearer: say "on the FRONT view only" for
an emblem that belongs there.

**A piece no painter will paint** can still be finished in code. Give its kind more parts in
`held.py`, each with a colour of its own (the short bow got pale limbs, a dark side towards the
archer, dark tips and a metal band at each end of the grip), then wrap the unpainted sheet itself:

```sh
py prop.py wrap run/held_recurve.json run/piece.glb run/held_recurve_all.json:run/held_recurve_all.png --size 512
```

The piece then carries its plain colours, softly shaded, as one picture: one part to draw instead
of one for every colour. Say plainly that it is not painted.

## Limits

- The carrying arm moves only as much as the player gives it (above): it does not rise in a
  cheer, and a staff is not lifted and set down with the steps.
- A shield goes wherever the forearm goes: seated with the forearms on the thighs it lies across
  the lap, and with the arms raised it is held overhead.
- The fingers are closed by a rule, not fitted to the grip: close up they are a rough fist.
- A shield's teeth, a bow's thorns and a staff's fine rings are paint or plain shapes.
- Only a quiver is slung: no bow on the back, no scabbard. Its strap is not built (paint it on
  the body); its arrows are fixed in it.
