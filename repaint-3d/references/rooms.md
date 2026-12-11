# Rooms: the inside of a thing

A cabin, a room, a ship's hold, a lorry's box: no level photograph can look inside it. `room.sh` lays the sides out flat,
like a cardboard box opened up, photographs them from above, has them painted, wraps the paint on and folds the box up
again. The shape that comes back is the one that went in.

```sh
zsh $SKILL/scripts/room.sh <room.glb | room.json> <run folder> <reference picture | -> [<out.glb>]
```

Three sheets, three paintings: the left and right walls, the floor and the ceiling, the front and the back. The first is
painted, then the others with it attached, so they match. Same rhythm as `run.sh`: fill in the prompts it writes, run the
same command again, until it says `done`.

## What goes in

- A plain glb with no skeleton, or a parts json (the format is at the top of `propfromglb.py`). +y up. Standing inside
  and looking towards +z, the wall ahead is `front`, the one behind `back`, `left` is at +x and `right` at -x.
- **Only what is seen from inside.** The outside is a model of its own (`prop.sh`), and so is loose furniture that stands
  clear of the walls and is seen from all sides.
- One plain colour to a material, as everywhere. With `key.json` in the run folder lamps glow and steel shines
  (`finishing.md`).

## Which side a thing is painted with

The shell is cut up by the way each face looks. A thing standing against a side goes with it whole: a locker with its
wall, a lamp with the ceiling, a table with the floor. It prints where each went. To change it, put a line in `room_flags`
in the run folder, by part name:

```
--side "bench*=floor, pipe*=ceiling"
```

`--sheets "left, right, floor, ceiling, front back"` gives a side a sheet to itself: larger, and more paintings. `--tops
1.2` is how high the flat tops of things against a wall (a bench, a worktop) are laid on the floor's sheet, which sees
them squarely; 0 turns it off.

## The prompts

- Say what each side **is** and what is on it, piece by piece, as for a prop. The template already says which side is where.
- A wall that says only "grey panels" comes back as grey panels. Name the seams, the rivets, the labels painted on as
  plain colour bars, the scuffs at boot height, the stains under the pipes.
- Things that run from side to side (a stripe round the room, a skirting board) must be given the same height and
  colour in every prompt that has a piece of them.
- No light in the paint. The room is lit by the game; a painted pool of light stays when the lamp is off.

## Checking

`check.png` shows it from four corners with the near walls and the ceiling taken off. Then look along the edges where two
sides meet, where the tone can step, and stand in it in the game at eye height. A made-up test cabin (4 x 5.2 m, three sheets) fitted at 0.99
on all three.

## Limits

- A thing's faces that look **sideways** from its wall (the ends of a locker) are seen by no sheet and take the nearest
  paint of their own colour, in streaks if they are broad. Leave such a thing out and paint it with `prop.sh`.
- Detail is the sheet's width over the room's: a 6 m wall across a 1536-pixel sheet has about 250 pixels a metre, and half that where
  two walls share the sheet's width. A hall or a whole building needs more: cut it into rooms or bays, paint one bay and use it again, or
  use tiling materials for the walls and paint only what is special.
- It is one room: straight or sloping sides that look inwards. An L-shaped room is two.
