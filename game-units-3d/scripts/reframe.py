"""py reframe.py <old sheet.json> <new sheet.json> <painting> <out>: a painting moved onto a new framing.

A painting fits the sheet it was painted on, and sheets.py lays a sheet out from the model's bounding
box: a change that moves the box (shorter boots, a flatter pack) moves the figures on the sheet by a
few pixels, and the old painting no longer sits on them (fit.py says so: `best ... at shift +6,+0`).
Where the change itself is small, the painting can be kept: this moves it, view by view, onto the new
framing (orthographic views at one scale, so each view only slides).

The old sheet's json is the one sheets.py wrote for the build the painting was made on. unit.sh writes
it anew on every run, so keep a copy, or make it again from that build: repaint-3d's `py sheets.py <old plain.glb> <stem> --flat`.
"""
import json, os, sys
import numpy as np
from PIL import Image
import repaint
from core import View
from scipy import ndimage
old_j, new_j, src, dst = sys.argv[1:5]
oj, nj = json.load(open(old_j)), json.load(open(new_j))
pic = np.asarray(Image.open(src).convert('RGB').resize((oj['W'], oj['H']), Image.LANCZOS), float)
out = np.full((nj['H'], nj['W'], 3), 255.0)
for ov_, nv_ in zip(oj['views'], nj['views']):
    assert ov_['name'] == nv_['name']
    ov, nv = View.from_json(ov_) if hasattr(View, 'from_json') else View(**{k: ov_[k] for k in ('name', 'fwd', 'center', 's', 'cell')}), \
             View.from_json(nv_) if hasattr(View, 'from_json') else View(**{k: nv_[k] for k in ('name', 'fwd', 'center', 's', 'cell')})
    x0, y0, w, h = nv.cell
    ys, xs = np.mgrid[0:h, 0:w].astype(float)
    # the world point on the new view's plane through its centre, then where the old view drew it
    P = nv.center + ((xs - w / 2) / nv.s)[..., None] * nv.right - ((ys - h / 2) / nv.s)[..., None] * nv.up
    d = P - ov.center
    ox = ov.cell[0] + ov.cell[2] / 2 + (d @ ov.right) * ov.s
    oy = ov.cell[1] + ov.cell[3] / 2 - (d @ ov.up) * ov.s
    inside = (ox >= ov.cell[0]) & (ox < ov.cell[0] + ov.cell[2] - 1) & (oy >= ov.cell[1]) & (oy < ov.cell[1] + ov.cell[3] - 1)
    for c in range(3):
        v = ndimage.map_coordinates(pic[..., c], [oy, ox], order=1, mode='nearest')
        out[y0:y0 + h, x0:x0 + w, c] = np.where(inside, v, 255)
os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
Image.fromarray(out.clip(0, 255).astype(np.uint8)).save(dst)
