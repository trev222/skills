# Mistakes already made

From two armies, their classes and about a dozen guns. Look here before hunting for a cause.

| What was seen | Why | What fixed it |
| --- | --- | --- |
| A helmet "still much bigger than the reference" | Sized from the turnaround, shaped by eye | Size from the concept; the outline laid over a centimetre grid |
| A barrel with shoulder pads | Every plate 3 to 4 cm off the body | Plates 1 to 1.5 cm off |
| Feet too big | Measured on the front view, where toes turn out | Measure along the foot, side view |
| Matches from four sides, a box in the round | Only the flat views were checked | Clay from a quarter in front, behind and above |
| A bare body's muscles and cleft under "trousers" | The body only let out | `taut()` before fitting anything |
| The chin through the faceplate, a ragged neck | Cut by joint | Cut by height and place, and look from the side |
| Helmet tops and packs in streaks | No level view sees what faces up | The third painting, from above |
| Bands across the arm plates; a grey smear behind a canteen | The wrap treats arms as bare ones, and fills hidden places from whatever is nearest | `--parts` in `wrap_flags` (`unit.sh` puts it there) |
| A hood or a flap not there from behind | One sheet, and games draw fronts only | `faults.py`; an inside to every open shell |
| A box inside out | Its three axes were left-handed | `faults.py`; `z = x × y` |
| A box floating off the arm | Placed above a curved plate, touching nothing | `hanging()`, `faults.py`, a few mm of sink |
| A clean finish with "less detail" than the worn one | The prompt said smooth and seamless | Detail named for each part, several tones, small accents |
| Pillow-soft plates after painting | The wrap smooths normals | `finish.py` puts the built edges back (`unit.sh` runs it) |
| White bars across steel | Too polished, too metallic | Roughness 0.6 or more, metalness under 0.55 |
| Everything metal black in the game | Nothing to reflect | An environment map; less metalness |
| A shoulder's red on the chest, an eye's glow on the brim | The painter is a few pixels off | `within` |
| A helmet's painted gold rims broken into dashes and brown specks | `within` chops rim lines that lie a pixel off the edges | `body` written in the `within` file: the head sheet is left as painted |
| A car maker's badge on a round valve | Painters fill round things with what they know | Look at every round thing, badge and sign |
| A crumpled shoulder plate when the arm lifts | Shared half and half between two joints | One joint |
| A thigh pouch through the hand, a pack through the cloak | Only seen standing | Pose it: run, crouch, aim, arms up; look from behind |
| Far soldiers made of shards | A hard-edged model thinned edge by edge | `lod.py` (hulls), and a hand-made shape for guns |
| A white part came out transparent or patchy | White is the sheet's background | Bone, pearl, chalk |
| The medic's badge on the wrong arm | "Right" meant the picture's right | "Its own RIGHT", and where that is in each view |

## Guns

| What was seen | Why | What fixed it |
| --- | --- | --- |
| Grip, trigger and cell muddled in the picture | The prompt and the concept disagreed | Every part named in order from the butt, matching the concept |
| A dull block of a gun | Built of boxes | Rounded lofts for the bodies, plates 1 to 2 mm proud, slots that are holes |
| Streaks along a broad top | The side's paint folded too far over the edge | `fold=6` on big bodies: the material's own patch takes over |
| Plain from where the player looks | No picture shows the top and the back | Ribs, screws, a charge strip, a sight with a notch, built by hand |
| Black blotches on the light version | A ray started inside a raised plate | A larger `out`, the piece's own name in `only` |
| Lettering backwards on one side | The two sides of a round tube shared their paint | `turn=2` on that `tube`, or no lettering |
| A fist closed on air | The gun was only ever looked at by itself | In the hands: aim, carry, kneel, run, from both sides and behind |
