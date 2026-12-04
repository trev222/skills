# python sheets.py <glb> <out stem> [--clay]: the two sheets the painter paints over.
#   <stem>_body.png  1536 x 1024: front, left side, back, right side, full figure, one scale
#   <stem>_head.png  1024 x 1024: the head from the front, left, back and right, large
# plus <stem>_body.json / _head.json (the views, for wrapping the paint back on).
# --clay: a grey mannequin below the neck (a bare body painted with clothes).
# --flat: no light at all, the colour picture as it is (for a "change only this" edit of a painted model).
import sys
import numpy as np
from core import Model, View, render_sheet, save, save_views

path, stem = sys.argv[1], sys.argv[2]
clay = '--clay' in sys.argv
flat = '--flat' in sys.argv
m = Model(path)
J = m.joints()
lo, hi = m.pos.min(0), m.pos.max(0)
names = {k.lower(): k for k in J}
head_j = J[next(names[k] for k in names if k.endswith('head'))]
neck_y = float(head_j[1])
print('bbox', lo.round(3), hi.round(3), 'head joint', head_j.round(3))

DIRS = [('front', (0, 0, -1)), ('left', (-1, 0, 0)), ('back', (0, 0, 1)), ('right', (1, 0, 0))]

# body sheet: widths shared out by what each view needs, one scale for all
W, H = 1536, 1024
wide, deep, tall = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
pad = 26
s = min((W - 8 * pad) / (2 * wide + 2 * deep), (H - 2 * 40) / tall)
cw = [wide * s + 2 * pad, deep * s + 2 * pad, wide * s + 2 * pad, deep * s + 2 * pad]
x0 = (W - sum(cw)) / 2
c = (lo + hi) / 2
views = []
for (name, f), w in zip(DIRS, cw):
    views.append(View(name, f, c, s, (round(x0), 0, round(w), H)))
    x0 += w
kw = dict(clay=(0.74, 0.74, 0.76), clay_below=neck_y - 0.02) if clay else {}
kw['flat'] = flat
sheet, mask = render_sheet(m, views, W, H, **kw)
save(sheet, stem + '_body.png'); save(np.repeat(mask[..., None], 3, 2), stem + '_body_mask.png')
save_views(views, W, H, stem + '_body.json')
print('body scale', round(s), 'px/m, figure', round(tall * s), 'px tall')

# head sheet: everything above the collar, 2 x 2
hv = m.pos[m.pos[:, 1] > neck_y - 0.06]
hlo, hhi = hv.min(0), hv.max(0)
hc = (hlo + hhi) / 2
W2 = H2 = 1024
cell = 512
ext = max(hhi[0] - hlo[0], hhi[1] - hlo[1], hhi[2] - hlo[2])
s2 = (cell - 2 * 40) / ext
hviews = [View('head_' + name, f, hc, s2, (i % 2 * cell, i // 2 * cell, cell, cell)) for i, (name, f) in enumerate(DIRS)]
sheet, mask = render_sheet(m, hviews, W2, H2, flat=flat)
save(sheet, stem + '_head.png'); save(np.repeat(mask[..., None], 3, 2), stem + '_head_mask.png')
save_views(hviews, W2, H2, stem + '_head.json')
print('head scale', round(s2), 'px/m')
