# python topsheet.py <painted.glb> <out stem>: one more sheet for the painter, the whole thing from straight above.
#   <stem>_top.png       the painted model with no light, seen from above: its back towards the top of the
#                        picture, its front (toes) towards the bottom, its own left on the picture's right.
#                        1536 x 1024 or 1024 x 1536, whichever shows it larger.
#   <stem>_top.json      the view, for wrapping the paint back on
#   <stem>_top_mask.png  where the model is in the picture
#
# Why: the other sheets look at the model level, from four sides, so nothing that faces up is seen by any
# of them: the crown of a helmet, a flat-topped head, the lid of a pack, the tops of shoulders, pouches and
# boots, a chest's lid. The wrap fills such spots from whatever lies nearest, which on a flat top is the
# paint of its four edges dragged across it in streaks.
#
# So, as with the neck sheet: the model is wrapped with the sheets it has, photographed again from above
# with no light at all (its colour picture as it stands), the painter cleans up what faces up, and the wrap
# is done once more with all of them (run.sh, prop.sh). A spot takes its paint from the view that faces it
# most squarely, so this one paints what faces up and little else: at a quarter of a level view's say
# (`...:0.25`) it has a spot to itself within about 35 degrees of straight up and next to nothing past 45.
#
# The view belongs to the painting made on it: the photograph is taken only when a new painting is needed.
import math
import sys
import numpy as np
from core import Model, View, render_sheet, save, save_views

EDGE = 16
path, stem = sys.argv[1:3]
m = Model(path)
lo, hi = m.pos.min(0), m.pos.max(0)
wide, deep = hi[0] - lo[0], hi[2] - lo[2]
s, W, H = max((min((W - 2 * EDGE) / wide, (H - 2 * EDGE) / deep), W, H) for W, H in ((1536, 1024), (1024, 1536)))
tilt = math.radians(89.9)                   # (a view cannot look straight down: its sideways is worked out from up)
view = View('top', (0.0, -math.sin(tilt), -math.cos(tilt)), (lo + hi) / 2, s, (0, 0, W, H))
sheet, mask = render_sheet(m, [view], W, H, flat=True)
save(sheet, stem + '_top.png')
save(np.repeat(mask[..., None], 3, 2), stem + '_top_mask.png')
save_views([view], W, H, stem + '_top.json')
print(f'top sheet {W} x {H}: {wide:.2f} m across, {deep:.2f} m front to back, {s:.0f} px/m')
