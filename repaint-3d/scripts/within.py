# python within.py <plain.glb> <views.json> <painted.png> <out.png> [--key key.json] [--reach 3.5]
# A sheet's paint kept to the part it belongs to. The painter is a few pixels off the model's lines, so a wrap lays
# one part's colour on its neighbour: a red shoulder plate's edge on the chest, an eye's glow on the brim over it,
# one plate's bright rim across the next. Here every pixel within `reach` of the line between two parts takes the
# paint of its own part's inside instead.
#   For models built in plain parts with clean edges (a robot, a machine), not for skin and cloth.
#   A part is a separate solid, cut where its plain colour changes. Lights (with --key: what glows) are left as painted.
#   The thin bright lines painters draw along an edge are lost this way: finish.py's `wear` draws them again, better.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from core import Model, raster, load_views
import key as K

a = sys.argv[1:]
opt = {a[i][2:]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith('--')}
plain, views, painted, out = [x for i, x in enumerate(a) if not x.startswith('--') and not (i and a[i - 1].startswith('--'))]
reach = float(opt.get('reach', 3.5))
m = Model(plain)
entries, which = K.read(opt.get('key'), m)
if 'key' not in opt:                                          # (with no key, the colours themselves cut the solids)
    _, which = np.unique(K.flat_colours(m), axis=0, return_inverse=True)
    which = which.reshape(-1)
part = K.solids(m, which)
lit = {int(p) for p in np.unique(part) if 'key' in opt and entries[which[np.argmax(part == p)]]['glow'] > 0}
vs, W, H = load_views(views)
im = np.array(Image.open(painted).convert('RGB').resize((W, H), Image.LANCZOS))
moved = 0
for v in vs:
    if abs(v.fwd[1]) > 0.9:
        continue                                              # (the sheet from above was painted over its own picture: nothing to mend)
    x0, y0, w, h = v.cell
    px, py, pz = v.project(m.pos)
    t, _, _ = raster(np.stack([px, py], -1)[m.tri], pz[m.tri], w, h)
    ids = np.where(t >= 0, part[np.maximum(t, 0)], -1)
    cell = im[y0:y0 + h, x0:x0 + w]
    white = cell.min(2) > 236
    new = cell.copy()
    for k, sl in enumerate(ndimage.find_objects(ids + 1)):
        if sl is None or k in lit:
            continue
        sl = tuple(slice(max(s.start - 1, 0), s.stop + 1) for s in sl)
        own = ids[sl] == k
        d = ndimage.distance_transform_edt(np.pad(own, 1))[1:-1, 1:-1]
        good = own & (d > min(reach, d.max() * 0.45)) & ~white[sl]
        if good.sum() < 6:
            continue
        _, (iy, ix) = ndimage.distance_transform_edt(~good, return_indices=True)
        bad = own & ~good
        new[sl][bad] = cell[sl][iy[bad], ix[bad]]
        moved += int(bad.sum())
    im[y0:y0 + h, x0:x0 + w] = new
Image.fromarray(im).save(out)
print(f"{out.rsplit('/', 1)[-1]}: {moved} pixels take their own part's paint ({part.max() + 1} parts)")
