# More classes on one body

`class.sh <build.py> <unit folder> <regular's unit folder> [<out folder>] -- <build args>`

The regular has to be painted (its `out.glb` is there). Then a class costs **one painting**: its kit, photographed large on the painted body.

## The rule

The build must make **the regular's own pieces first, unchanged, and the kit's after them**, from one script. `examples/guard.py`
does it with one `if kind == 'engineer':` at the end. Every triangle of the body is then found again on the painted
regular and takes its colour, spot for spot, so the classes match for certain.

That means a class may add and cover, not change. Another helmet goes **over** the regular's or is a unit of its own.
A piece that must go (a canteen where the medic has a bag) is best left off the regular and made a kit piece for both.

## Steps

1. Draw the class: `assets/prompts/class_prompt.txt` with the regular's concept attached. "EXACTLY the same body."
2. Put the kit in the script. Run `faults.py`. Hold it against the concept.
3. `board.py <unit folder>/design.png <class concept> <turnaround>`.
4. `class.sh`. It stops once for `kit_prompt.md`: look at `kit.png` first, then one line for each piece of the kit.
5. `check.png` has the regular above and the class below.

A class of the same army should read at 50 metres by outline: a pack, a collar, a cloak, two panels of another colour. A
second bright colour weakens the army's own.

For classes that share only the style and not the body (a heavy in other armour), run `unit.sh` for each: three paintings.

## Changing one part of a painted unit

The same chain mends one part of a unit the person has approved (new legs, other knees) without repainting the rest. Build the new
pieces last; the "regular" is the same script with them left out (an environment switch), and the old painted `out.glb` goes in
its folder. Three catches:

- **Cut body triangles off after any thinning of the whole body.** Cut before it, the thinning makes other triangles anew, they
  are not found on the painted regular, and they lose their paint.
- **The kit's bounding box sets the sheet.** Once the kit is painted, leave its pieces as they are: one taken out moves the box,
  and the painting slides. A piece the painter spoilt is given the regular's paint back instead.
- **Gold rims and other fine lines on the kit:** an empty file `no_within` in the unit folder wraps the kit as painted. `within.py`
  otherwise chops lines that lie a pixel or two off a plate's edge into dashes.
