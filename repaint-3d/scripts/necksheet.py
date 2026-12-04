# python necksheet.py <painted.glb> <out stem> [--pitch 25] [--under 45] [--down 0.17] [--half 0.14]
# A third sheet for the painter: the neck and collar, large, photographed off the PAINTED model.
#   <stem>_neck.png  1536 x 1024: top row the neck from the front, left and right; bottom row from
#                    the back, and (wide) from below and in front, looking up under the chin
# plus <stem>_neck.json (the views, and the part of the model the sheet is for) and <stem>_neck_mask.png.
#
# Why: the collar and neck lie between the two sheets. The head sheet stops under the jaw, so
# everything from there to the chest was painted off the whole-body sheet, where a millimetre is
# half a pixel: collar edges came out ragged, with smears up the sides of the neck. And the
# underside of the chin faces down, so no level view saw it; it was filled from whatever lay
# nearest, a dark jaw line, and showed as a blot.
#
# Two kinds of view, because the two faults face opposite ways. A collar lies on the slope from
# neck to shoulder, which faces UP: the four views round the neck look DOWN on it by `pitch`
# degrees. The underside of the chin faces DOWN: one view looks up at it by `under` degrees.
# (The first try looked up in all four views to get the chin. The collar was then edge-on: the
# painter drew it as a thin line, most of it counted as unseen, and it came back in pieces.)
#
# The sheet is taken with no light at all, the colour picture as it stands, because it is a
# touch-up: the painter cleans what is there, and the colours must come back unchanged to meet the
# paint round them. wrap.py takes it for the part of the model named in the json (`window`: from
# `down` below the neck joint up to the jaw, `half` either side of the middle), fading out at its
# edges; above it the head sheet paints, round it the body sheet.
import sys, math
import numpy as np
from core import Model, View, render_sheet, save, save_views

args = sys.argv[1:]
opt = {args[i][2:]: float(args[i + 1]) for i in range(len(args) - 1) if args[i].startswith('--')}
path, stem = [a for i, a in enumerate(args) if not a.startswith('--') and not (i and args[i - 1].startswith('--'))][:2]
pitch = math.radians(opt.get('pitch', 25)); under = math.radians(opt.get('under', 45))
down = opt.get('down', 0.17); half = opt.get('half', 0.14)
m = Model(path)
J = {k.lower(): v for k, v in m.joints().items()}
head_y = float(next(v for k, v in J.items() if k.endswith('head'))[1])
neck_y = float(next((v for k, v in J.items() if k.startswith('neck')), [0, head_y - 0.11])[1])
ylo, yhi = neck_y - down, head_y
part = m.pos[(m.pos[:, 1] > ylo - 0.015) & (m.pos[:, 1] < yhi + 0.015) & (np.abs(m.pos[:, 0]) < half + 0.02)]
c = (part.min(0) + part.max(0)) / 2
cp, sp = math.cos(pitch), math.sin(pitch)
cell = 512
dirs = [('front', (0, -sp, -cp), (0, 0, cell, cell)), ('left', (-cp, -sp, 0), (cell, 0, cell, cell)), ('right', (cp, -sp, 0), (2 * cell, 0, cell, cell)),
        ('back', (0, -sp, cp), (0, cell, cell, cell)), ('under', (0, math.sin(under), -math.cos(under)), (cell, cell, 2 * cell, cell))]
ext = 0.0
for _, f, _ in dirs:                                         # the scale at which the part fits every cell
    v = View('t', f, c, 1.0, (0, 0, 0, 0))
    x, y, _ = v.project(part)
    ext = max(ext, np.abs(x).max(), np.abs(y).max())
s = (cell / 2 - 14) / ext
views = [View('neck_' + name, f, c, s, box) for name, f, box in dirs]
W, H = 3 * cell, 2 * cell
sheet, mask = render_sheet(m, views, W, H, flat=True)
save(sheet, stem + '_neck.png'); save(np.repeat(mask[..., None], 3, 2), stem + '_neck_mask.png')
save_views(views, W, H, stem + '_neck.json', window=dict(y=[ylo, yhi], half=half, fade=0.025))
print(f'neck sheet: y {ylo:.3f} to {yhi:.3f}, {half * 100:.0f} cm either side, looking down {math.degrees(pitch):.0f} degrees (and up {math.degrees(under):.0f} under the chin), {s:.0f} px/m')
