# Shoulder guards and mantles: a piece built round the shoulders

A shoulder plate stands off the arm and a mantle's edge hangs free, so paint cannot make either:
painted onto the body they are flat pictures of armour. Here each is a piece of its own, like a
hat: its shape is built in code round the wearer's shoulders, it is painted alone like a prop, and
it is then put on any character.

## The chain

```sh
zsh $SKILL/scripts/shoulder.sh <character.glb> <run folder> <kind> <design picture | -> [<out.glb>] [<side>]
```

1. `shoulder.py` measures the body and builds the piece in plain colours (`<name>.json`).
2. `prop.py sheets --rows 2` photographs the piece alone from four sides, two above and two below
   (`<name>_all.png`). A piece this wide and low comes out up to twice as large as in a row of four.
3. The painter paints over that one sheet, told by `shoulder_prompt.md` (written from the template
   on the first run; fill in its `<<EDIT>>` parts and run again). One painting a piece.
4. `prop.py wrap --size 512 --outside 1` makes `piece.glb`, the painted piece alone.
5. `wear.py` puts it on the character: `out.glb`.

The design picture is the piece cut out of the character's drawing. A guard is always built and
painted on the LEFT shoulder: if the drawing shows it on the right, flip the cut-out.

## The kinds

| Kind | What it is | Worn |
| --- | --- | --- |
| `plates` | a knight's: a round cap over the shoulder and three plates down the upper arm, each tucked under the one above | one shoulder or both |
| `battlements` | a champion's: a bigger cap with a ring of wall teeth standing on it, a wide flaring tier with teeth of its own, one plate below | one shoulder or both |
| `leaves` | a ranger's: a small cap and three rows of pointed leaves, each row over the next | one shoulder or both |
| `feathers` | two rows of pointed feathers hanging from the neck out over the shoulders | round both |
| `mantle` | a smooth short cape with a point in front and behind and a horn standing on each shoulder | round both |

Each kind is a dozen lines in `shoulder.py`: rows of corners, each row given by where it lies and
how far it stands off. A new kind is added there. Try a shape before painting it:

```sh
py shoulder.py character.glb try.json --kind plates
py wear.py character.glb try.json try.glb                 # plain colours, on both shoulders
```

## How it fits

- A line is laid inside the body: for a guard the upper arm's own, from the shoulder joint down;
  for a mantle the line from one shoulder joint to the other and on down each upper arm.
- Every corner is sent out from the nearest point of that line until it leaves the skin, and
  stops a clearance beyond it (6 mm unless `--clear` says), plus what its row stands off. So the
  piece takes the wearer's own build: the same plates are 20 cm wide on a man and 15 on a slim woman.
- A cape or skirt worn as a sheet counts as skin where it lies within 4 cm of it, so a guard sits
  over a cape. Hair, hats and carried things are ignored: only the body's first part is measured.
- Then every face is tried at its middle and along its edges, and where the body comes nearer
  than the clearance, that face's corners move out.
- Along each row the distance out is evened a little, never inward: the body's own facets
  otherwise show in the piece's edge as steps.
- Wall teeth and horns are not laid on the body: they stand straight up from the row they are on.

## How it moves

- **A guard is armour.** Its cap goes with the joint above the upper arm (the collar bone's), the
  plates below with the upper arm, each rigid. When the arm rises the plates slide up under the
  cap, as real ones do.
- **A mantle is cloth.** Each corner goes with the body's skin under it, so it lifts over a
  raised arm.
- Nothing is needed from the game: the pieces are ordinary skinned parts.

## On someone else, and which shoulder

```sh
py wear.py other.glb run/<name>.json worn.glb --paint run/piece.glb [--side both|l|r]
```

The piece is built again round that body and keeps its paint. `--side` is for a guard: both
shoulders (the default), the left or the right. The right one is the left one's mirror image,
fitted to the right arm, so one painting serves both. Put it on last but for carried things:
outfit, hair, hat, shoulder piece, then `hold.py`.

## The prompt

Say what the four views show: for a guard, "the LEFT SIDE view shows its outside straight on, and
the RIGHT SIDE view looks into it from the body's side"; for a mantle, "the FRONT and BACK views
show it at its full width, the two SIDE views show it end-on". Then one line per part, with every
band or rivet placed ("along its lower edge, a gold band a finger wide"). Say that the points
along a row are the leaves' or feathers' tips, that "white gaps inside a figure stay white", and
end with what to leave out (no strap, no brooch, no emblem): the design picture shows the whole
shoulder and the painter adds what it sees there.

`--outside 1` matters: the view from the body's side sees the piece's hollow inside, and without
it that dark paint lands on the outside.

## What came back

Five pieces, one painting each, none repeated. Fit: plates 0.98 to 0.99, the mantle 0.96 to 0.99,
battlements 0.95 to 0.98, feathers 0.95 to 0.98, leaves 0.93 to 0.98. A piece alone on white is
an easy outline to keep, and the painter kept gold bands on the edges and rivets in rows without
being shown where. The same five then went on a man and a woman each with no further painting.

## Limits

- The shapes are plain: a few dozen faces. Leaves and feathers are rows with pointed edges, not
  separate blades; a guard's teeth are flat walls.
- With the arms straight up, a guard's plates stand beside the head and can cut into a wide hat's
  brim. A mantle bunches at the neck.
- The top of a piece is seen by no view (the four are level), and takes the nearest paint.
- A guard's inside is the same picture as its outside.
- Long hair is not moved: it lies under a mantle and can come through a guard. Give the wearer
  hair that is short or up.
- The flat painting of the same piece is still on the body underneath, and shows in gaps.
