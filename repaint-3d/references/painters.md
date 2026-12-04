# The painter: where the paintings come from

Only one script talks to a painter: `scripts/paint.sh`. Every chain (`run.sh`, `hair.sh`,
`prop.sh`) calls it as

```sh
zsh paint.sh <out.png> <prompt.md> <image>...
```

and uses whatever picture ends up at `<out.png>`. The images are listed in the order the prompt
numbers them; image 1 is always the sheet to paint over. Nothing else in the skill cares who or
what made the picture.

## What a painter must be able to do

- **Take pictures in.** The sheet, usually one or two design pictures, and the written prompt.
- **Keep every figure in place.** The painting must sit on the photograph: same position, size,
  outline and pose. Good painters stay within a pixel or two.
- **Keep the views agreeing.** One sheet holds the same thing from several sides; the face,
  cloth and hair must be the same thing in each.
- **Return the sheet's own shape.** Sheets are 1536 x 1024, 1024 x 1024 or 1024 x 1536. Another
  size with the same proportions is fine (it is resized); other proportions are refused by
  `sizes.py`, because the painter has cropped or squeezed the picture.
- **Paint flat colour when asked**: no cast shadows, no dark side.

What does not work: a model that makes pictures from words alone (it never sees the sheet), and
a maker of tileable material textures (a different job).

## The three ways

### 1. Hand-off (the default)

With `REPAINT_PAINTER` unset or `handoff`, `paint.sh` sends nothing anywhere. It prints

```
PAINTING NEEDED: /…/runs/guard/guard_body_painted.png
  prompt:  /…/runs/guard/body_prompt.md
  image 1: /…/runs/guard/guard_body.png
  image 2: /…/designs/guard-turnaround.png
```

and exits with code 3. Get the picture made however you can, save it at the first path, and run
the same command again. Ways to get it made:

- **Your own image tool**, if you have one that accepts input pictures: read the prompt file,
  attach the images in the order listed, generate, and save (or copy) the result to the path.
- **Another agent or model** you can call.
- **A model running on this machine.**
- **The person**, in any app: give them the prompt file and the images, and the path to save at.

The prompt files are painter-neutral: they describe the picture and nothing about tools or file
names. If your painter is itself an agent, tell it in your own words to use its image tool (not
to draw with code) and where to save.

### 2. Codex (`REPAINT_PAINTER=codex`)

`scripts/painters/codex.sh` runs the Codex CLI, which paints with its built-in image tool. It is
the painter everything here was developed with. It needs the Codex CLI signed in (the one inside
the ChatGPT desktop app, or `codex` on the PATH; set `CODEX` for another). About two minutes a
painting; three or four can run side by side. If a painting fails, the message names a log file:
read it. The commonest cause is an image the prompt mentions that was not attached, which makes
Codex ask for it and save nothing.

### 3. An adapter of your own

Set `REPAINT_PAINTER` to a name (`scripts/painters/<name>.sh`) or to the path of any program. It
is called with the same arguments as `paint.sh`, must save the picture at `<out.png>` and exit 0.
A skeleton:

```sh
#!/bin/zsh
# painters/mine.sh <out.png> <prompt.md> <image>...
# SENDS THE IMAGES AND THE PROMPT TO <which service>.
out=$1; prompt=$2; shift 2          # "$@" is now the images, in the prompt's order
# Here: give the prompt's text and the images to the model's image-EDIT call, ask for a picture
# the size of the first image, and write what comes back to $out. `my-image-tool` stands for
# whatever does that on this machine (a CLI, a curl call, a small Python script).
my-image-tool edit --prompt-file $prompt --images "$@" --output $out || exit 1
```

Keep keys and tokens in the environment, never in the adapter file. An adapter that talks to a
service is where project pictures leave the machine: say so at its top, as `codex.sh` does.

## Trying a painter you have not used before

Do this before spending many paintings on it:

1. Paint **one head sheet** (it is small and unforgiving) and read `fit.py`'s numbers. Heads have
   come out at 0.96 to 0.99 overlap, bodies at 0.93 to 0.97. Under about 0.90, look at why.
2. Look at the painting beside the sheet. Signs of a painter that will not do: figures moved,
   resized or re-posed; one view dropped or added; a different face in each view; a dark side
   and cast shadows however flat you ask; text or labels added.
3. If the person is choosing between painters, paint the same sheet with each and show the
   results side by side.

One step is different on purpose: the **first hair drawing**. There the painter is asked to add
something that stands off the model, and good painters redraw the face a little while doing it.
That is expected, and only the hair is taken from that drawing (see `hair.md`).

## What leaves the machine

With any painter that is not local: every sheet (a render of the model), every design picture
attached, and the prompt text. So:

- Tell the person which painter you will use before the first painting, unless they chose it.
- Send only the project's own renders and designs. A design picture from someone else's game or
  artist gets their work copied into this one.
- Put no names, addresses or other personal details in prompts or file names.
