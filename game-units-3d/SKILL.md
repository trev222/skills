---
name: game-units-3d
description: Make game-ready 3D soldiers, robots and other armoured or uniformed characters, and the guns they hold, from nothing. An image model draws the design, code builds a plain rigged model to the design's measurements (about 10,000 triangles on a 65-joint humanoid skeleton), an image model paints over photographs of it, and scripts add shine, glow and two cheaper versions for distance. Use this whenever the user wants to make a 3D character, soldier, trooper, robot, enemy, NPC, army, unit class or faction for a game, a gun or rifle model for first or third person, more classes on a body they already have, or lower-detail versions of a painted unit, or asks for characters "like those" made this way, even if they name no tool. It needs the repaint-3d skill for the painting. Not for repainting a model that already exists (repaint-3d alone does that), bare organic creatures, vehicles and buildings, or animation.
---

# Game units: soldiers, robots and their guns, built in code and painted by an image model

Image models draw superb soldiers and poor 3D. Code builds exact 3D and poor surfaces. So:

1. An image model **draws** the unit: a concept, then the same unit from four sides (the **turnaround**).
2. **Code builds a plain, untextured model** to the turnaround's measurements, on a ready-made skeleton.
3. The model is photographed from fixed sides and an image model **paints over the photographs**. The paint is
   wrapped back on. Shape, skeleton and skin weights don't change.
4. Scripts add shine, glow and two cheaper versions for distance.
5. Guns: traced on a picture of the gun, and painted from that same picture.

Rivets, straps, seams, stitching, camouflage, mud and wear are all paint. No 3D program, no AI 3D generator.

`examples/guard.jpg` shows a whole run: design, plain build, painted, a second class. Below, `$U` is this folder.

## Before you start

- `zsh` and `uv`. The `py` wrappers fetch Python and its packages on first use. Run every Python tool through them.
- **The `repaint-3d` skill**, beside this one or in `~/.claude/skills` (or `REPAINT_SKILL=<its folder>`), in a version
  that has `scripts/finish.py`. **Read its SKILL.md**: it does the photographing and wrapping, and explains its output.
- **The painter**: an image model that edits a picture it is given. `REPAINT_PAINTER` chooses it: `handoff` (default:
  nothing is sent anywhere, the script says which picture it needs and stops), `codex`, or an adapter of yours.
  Anything but a local one is an **outside service** that gets the designs, sheets and prompts. Tell the person before
  the first picture unless they have chosen already, and put nothing personal in a prompt.
- **A work folder in the project**, never inside this skill. Each unit has a folder there, named after it.
- **Exit code 3 always means "your turn"**: fill in a prompt, or supply a picture. Then run the same command again.
  Nothing already made is made again; to have a picture redone, move it away.

## Ask first

What the game is and how close the camera gets; how many units are on screen; the engine; the sides and what tells them
apart; whether there is a look to match; who the painter may be. **The person chooses the design**: draw several, put
them on one board, ask, repeat. Everything after the turnaround follows from it, so this is where rounds are cheap.

## One unit, start to finish

```sh
export REPAINT_PAINTER=codex        # or leave it out
A=art/guard; B=tools/units; R=units/guard                       # any folders of the project

# 1. the design: copy a template, fill in its <<EDIT>> parts, draw
cp $U/assets/prompts/concept_prompt.txt $A/concept.txt          # then turnaround_prompt.txt, with the chosen concept attached
zsh $U/scripts/draw.sh $A/concept.png $A/concept.txt
zsh $U/scripts/draw.sh $A/turnaround.png $A/turnaround.txt $A/concept.png
mkdir -p $R && $U/scripts/py $U/scripts/board.py $R/design.png $A/concept.png $A/turnaround.png

# 2. the plain model: write $B/guard.py (start from examples/guard.py), build and check until it matches
$U/scripts/py $B/guard.py try/guard.glb
$U/scripts/py $U/scripts/faults.py try/guard.glb --picture try/faults.png
$U/scripts/py $U/scripts/outline.py try/guard.glb $A/turnaround.png try/over.png --tall 1.80

# 3 and 4. photographs, three paintings, the wrap, the finish, the lower levels: run it until it says "unit done"
zsh $U/scripts/unit.sh $B/guard.py $R game/models
```

`unit.sh` stops for the body and head prompts, then for the one from above. It leaves `guard.glb`, `guard_lod1.glb` and
`guard_lod2.glb` in `game/models`, and `check.png` (before and after) in the unit's folder.

| Step | Read | What decides the result |
| --- | --- | --- |
| Design | `references/design.md` | A style named exactly, one bright colour a side, a turnaround you have checked against the concept |
| Plain model | `references/building.md` | Measured off the turnaround, not judged by eye. Small head, close armour. Paint can't mend a shape |
| Painting | `references/painting.md` | Every part named in the prompt with its small details. Fit numbers read. Judged in the game's own light |
| More classes | `references/classes.md` | One body for all, only the kit painted: one painting a class |
| Guns | `references/guns.md` | One good picture of the gun in the unit's hand. No painting at all after that |
| When something looks wrong | `references/mistakes.md` | What was seen, why, and what fixed it |

Show the person the clay model beside the design **before** the paintings. Then pose it (arms up, crouch, aim, run) and
look from behind and above before you call it finished.

## More classes, cheaply

```sh
zsh $U/scripts/class.sh $B/guard.py units/engineer units/guard game/models -- engineer
```

The build is the regular's own pieces, then the kit's. Every spot of the body keeps the regular's paint, and only the
kit is photographed, large, and painted.

## A gun

```sh
G=$U/scripts/guns
zsh $U/scripts/draw.sh $A/holding.png $A/holding.txt $A/concept.png            # gun_prompt.txt: the unit, full figure, gun flat side to us
$G/py $G/gun.py level $A/holding.png $B/rifle_level.png --box 80,588,256,1222 --turn left      # --flip too, if the grip comes out on top
$G/py $G/gun.py grid $B/rifle_level.png try/grid.png 0 0 660 528                # read corners off it, write $B/rifle.py (start from examples/rifle.py)
$G/py $G/gun.py full $B/rifle.py game/models/rifle.glb                          # for a first-person player
$G/py $G/gun.py light $B/rifle.py game/models/rifle.glb game/models/rifle_light.glb      # for soldiers to carry
$G/py $G/look.py game/models/rifle.glb try/rifle.png
```

## What makes them look right

- **Realistic paint on simple shapes**: "grounded cinematic production concept art, painterly realism with crisp
  hard-surface detail". Other styles work the same way if the concept, the prompts and the finish all say the same thing.
- **A muted palette and one bright colour a side**, used only for what glows or is marked. It says whose side a unit is
  on at 100 metres.
- **Hard plates over something soft or thin**: armour over baggy cloth, or shells over an open steel frame.
- **Layers at the joints**: overlapping shoulder plates, a scarf or collar under the helmet, a crowded belt, a knee pad
  over a shin guard.
- **Small heads, close armour.** Head gear about 0.13 of the height; a chest plate 1.5 cm off the chest, not 4. Bigger
  reads as a toy, and it is the first thing people notice.
- **Something on every plate**: bolts, a raised border, a chipped pale edge, a seam. A clean design needs as much as a
  worn one.
- **Classes told apart by kit, not by size.**
- **Nothing polished.** Roughness 0.6 to 0.95, metalness under 0.55 even for steel.

Make the project its own designs. The example guard is there to learn from and to test the chain with, not to ship, and
no other game's soldiers are to be copied: the painter recreates what it is shown.

## What is in here

| | |
| --- | --- |
| `scripts/kit.py` | The building kit. **Read its header and the docstrings of `Body`, `Band` and `Unit`** |
| `scripts/unit.sh`, `class.sh` | The chains: a unit; another class on its body |
| `scripts/faults.py`, `outline.py` | See-through surfaces and floating pieces; the build laid over the turnaround with a centimetre grid |
| `scripts/draw.sh`, `board.py`, `prompts.py` | A design picture; pictures side by side; the painting prompts, written from the build |
| `scripts/lod.py` | The two lower levels. Works on any finished unit by itself |
| `scripts/carry.py`, `reframe.py` | Keeping a painting after a small change of shape |
| `scripts/guns/` | The gun kit, its baking, the light versions |
| `examples/` | `guard.py` (a regular and an engineer), `rifle.py` with its picture, `prompts/`: every prompt they were made with |
| `assets/prompts/` | Templates: concept, class, turnaround, holding a gun, body, head, kit |
| `assets/bases/` | Three base bodies on one skeleton, CC0 (see `LICENSE.txt` there) |

## Telling the person

Show the result beside its design at one scale, from in front, behind and above. Give the fit numbers in a line. Say
what you checked and what you didn't (the game's own light, moving, the hands on the gun), what each picture was sent
to, and what is still wrong.
