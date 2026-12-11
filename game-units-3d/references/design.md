# The design pictures

Contents: the concept · exploring · classes · the turnaround · the board · drawing them.

Every template is there filled in as well, as it was sent for the example guard: `examples/prompts/`. Copy the way it
says things, not the design.

## The concept

`assets/prompts/concept_prompt.txt`. Full figure, three-quarter front, the whole body in frame, plain place, no text.

- **One long body paragraph, from head to foot, in plain nouns**, with sizes given against the body ("a small close
  helmet", "a pack no wider than the ribs"). It is the design. Keep it in a file.
- Say what each thing is made of and what is soft under the hard.
- Three or four muted colours by name and one bright one, and the only things that may have it.
- Say what it must not become. Without it image models drift to bulky superhero armour, big heads and huge shoulders.
- The gun low and across the body, muzzle down, so that chest and belt show.

## Exploring

Draw six to ten at once. Share the body paragraph **word for word** and change one short slot: the head, the colours or
the kit. Prompts written freely drift apart, and then nobody can say what they liked. Put them on one board with letters
and ask which, and what to change. Ten rounds are worth it: one army's regular took ten, and nothing was redone later.

From words alone, each variant is free of the last one. With a picture attached, everything comes back like that
picture: do that only once something has been chosen.

## Classes

`class_prompt.txt`, with the approved concept attached. "Keep its design exactly", then only what changes, thing by
thing with its place and size, then "EXACTLY the same body: same height, same build". Without that line a heavy comes
back 20 cm taller with other armour, and can't share the body.

Tell classes apart by what is seen at 50 metres: a pack's outline, a cloak, a raised collar, two panels in another
colour. Not by badges.

## The turnaround

`turnaround_prompt.txt`, with the concept attached. **The picture that matters most**: the model is measured from it and
the painter copies it. Four views in a row, the same size, soles on one line, flat, an A pose, **hands empty**, plain
white. For a class, attach its concept and the regular's turnaround.

Check it against the concept before measuring:

- It often draws the **head and helmet bigger**. Take sizes from the concept, shapes from the turnaround.
- **One-sided things change sides** between the views. Decide which side each is on and write it down.
- The left view must face the picture's left edge (else `outline.py --swap`).
- Feet point outwards and look wider than they are: measure boots along the foot, in the side view.
- Draw it again rather than correct it in your head. It costs a minute.

## The board

`board.py` puts concept and turnaround in one picture, `design.png`, in the unit's folder. `unit.sh` gives it to the
painter. With it paintings have fitted at 0.94 to 0.97 with the backs as designed; with the concept alone, 0.92 to 0.94
and guessed backs.

## Drawing them

```sh
zsh $U/scripts/draw.sh <out.png> <prompt.txt> [<picture to go by>...]
```

Pictures are attached in the order the prompt numbers them. Four at a time is fine; about a minute each with Codex.
Keep each prompt beside its picture: you will want to change one line of it.

If a painter's filter refuses a picture, **don't reword or resend it to get past**. Take another route (a gun drawn in
a soldier's hand instead of alone, `guns.md`) or tell the person.
