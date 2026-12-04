# python tusks.py <in.glb> <out.glb> --sheet <head views.json> <head painting.png> [--rise 0.020] [--thick 0.0052] [--apart 0.74] [--half 0.029]
#
# Gives a painted head two tusks, rising from the lower lip near the corners of the mouth. Run it
# AFTER the paint is wrapped on (and before people.py): tusks are too small for the painter to hit,
# so they are never painted. They take their colour from a small ivory strip written into an
# empty spot of the model's picture, darker at the root and pale at the tip.
#
# Where the mouth is comes from the head's own painting (--sheet, its front view): the darkest
# line across the middle of the lower face is the line between the lips, and its width is the
# mouth's. Each tusk stands at `apart` of the way from the middle to a corner of the mouth, its
# root sunk a few millimetres into the lip, and rises `rise` metres, bulging forward a little.
# --half: half the mouth's width in metres, given outright, for a mouth whose line turns down
# towards its corners (the orc man's): the finder follows one row and stops where the line leaves
# it, which put his tusks side by side under his nose. Each tusk then stands on the line where it
# runs at the tusk's own place, not at the height of its middle.
# Tusks hang on the head bone. No other step repaints them: their corners share one line of the
# picture, which the hair steps (that work spot by spot over the picture) pass over.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from core import Model, raster, load_views

argv = sys.argv[1:]
i = argv.index('--sheet'); sheet_json, sheet_png = argv[i + 1], argv[i + 2]
rest = argv[:i] + argv[i + 3:]
opt = {rest[k][2:]: float(rest[k + 1]) for k in range(len(rest) - 1) if rest[k].startswith('--')}
src, dst = [a for k, a in enumerate(rest) if not a.startswith('--') and not (k and rest[k - 1].startswith('--'))][:2]
RISE, THICK, APART = opt.get('rise', 0.020), opt.get('thick', 0.0052), opt.get('apart', 0.74)
HALF = opt.get('half')

m = Model(src)
g = m.glb; jn = g.json
names = [jn['nodes'][n].get('name', '').lower() for n in jn['skins'][0]['joints']]
head = next(v for k, v in m.joints().items() if k.lower().endswith('head'))
head_i = next(k for k, n in enumerate(names) if n.endswith('head'))

# ---- the mouth, in the front view of the head's painting ----
views, W, H = load_views(sheet_json)
v = next(v for v in views if v.name.endswith('front'))
img = np.asarray(Image.open(sheet_png).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
x0, y0c, w, h = v.cell
lum = img[y0c:y0c + h, x0:x0 + w] @ np.array([0.3, 0.59, 0.11])
px = lambda x: w / 2 + (x - v.center[0]) * v.s                 # world x, y -> pixel of the front view
py = lambda y: h / 2 - (y - v.center[1]) * v.s
mid = slice(int(px(head[0] - 0.010)), int(px(head[0] + 0.010)))
rows = np.arange(int(py(head[1] - 0.010)), int(py(head[1] - 0.045)))        # under the nose (which ends level with the head joint), above the chin
dark = ndimage.uniform_filter1d(lum[rows, mid].mean(1), 3)
r = int(rows[dark.argmin()])                                   # the line between the lips
cheek = np.median(lum[r, int(px(head[0] + 0.036)):int(px(head[0] + 0.046))])
line = lum[r - 1:r + 2].min(0) < 0.82 * cheek
cx = int(px(head[0]))
reach = lambda step: next((k for k in range(1, int(0.045 * v.s)) if not line[cx + step * k:cx + step * (k + 4)].any()), int(0.02 * v.s))
half = (reach(1) + reach(-1)) / 2 / v.s                        # half the mouth's width, in metres
if not 0.012 < half < 0.036:
    half = 0.024
if HALF:
    half = HALF
X, Y, Z = v.project(m.pos)
tri, bary, zb = raster(np.stack([X, Y], -1)[m.tri], Z[m.tri], w, h)


def solid(rings, first, last):
    """Corners and triangles of a closed solid lofted through rings of equal count, a point capping each end."""
    pts = [first] + [p for r in rings for p in r] + [last]
    n = len(rings[0]); tris = []
    at = lambda r, k: 1 + r * n + k % n
    for k in range(n):
        tris.append((0, at(0, k), at(0, k + 1)))
        tris.append((len(pts) - 1, at(len(rings) - 1, k + 1), at(len(rings) - 1, k)))
    for r in range(len(rings) - 1):
        for k in range(n):
            tris += [(at(r, k), at(r + 1, k), at(r + 1, k + 1)), (at(r, k), at(r + 1, k + 1), at(r, k + 1))]
    pts = np.array(pts); tris = np.array(tris)
    mid = pts[1:-1].mean(0)
    nrm = np.cross(pts[tris[:, 1]] - pts[tris[:, 0]], pts[tris[:, 2]] - pts[tris[:, 0]])
    flip = (nrm * (pts[tris].mean(1) - mid)).sum(1) < 0
    tris[flip] = tris[flip][:, ::-1]
    return pts, tris


# ---- an empty spot of the picture for the ivory strip ----
body_img = jn['textures'][jn['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
tex = np.asarray(g.image(body_img).convert('RGB'), np.float32) / 255
T = tex.shape[0]
used = raster(m.uv[m.tri] * T, np.zeros((len(m.tri), 3)), T, T)[0] >= 0
bw, bh = 20, 44
free = ndimage.maximum_filter(ndimage.binary_dilation(used, iterations=8), size=(bh, bw), mode='constant', cval=1) == 0
ys, xs = np.nonzero(free)
assert len(ys), 'no empty spot in the picture for the tusks\' colour'
k = np.argmin(np.hypot(ys - T / 2, xs - T / 2))                # as near the middle as there is room (edges blur first)
by, bx = int(ys[k]), int(xs[k])
ramp = np.linspace(0, 1, bh)[:, None, None]
root, tip = np.array([0.66, 0.59, 0.42]), np.array([0.97, 0.94, 0.85])
tex[by - bh // 2:by - bh // 2 + bh, bx - bw // 2:bx - bw // 2 + bw] = root * (1 - ramp ** 0.6) + tip * ramp ** 0.6
g.set_image(body_img, Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8)))

# ---- the two tusks ----
new_pts, new_tri, new_uv = [], [], []
said = []
for side in (-1.0, 1.0):
    sx = int(round(px(head[0] + side * APART * half))); sy = r + int(0.003 * v.s)     # just under the line: the lower lip
    if HALF:                                                    # (the line as it runs here, up to 8 mm lower than at the middle)
        sy = r - 3 + int(lum[r - 3:r + int(0.008 * v.s), sx - 1:sx + 2].mean(1).argmin()) + int(0.003 * v.s)
    S = np.array([v.center[0] + (sx + 0.5 - w / 2) / v.s, v.center[1] + (h / 2 - sy - 0.5) / v.s, v.center[2] - zb[sy, sx]])
    B = S + np.array([0, -0.002, -0.005])                      # the root, inside the lip
    C1 = S + np.array([side * 0.0015, RISE * 0.45, 0.0075])    # out of the lip, forward
    Tp = S + np.array([side * 0.0035, RISE, 0.0035])           # the tip, a touch outwards
    rings, vs = [], [0.0]
    for tt in (0.0, 0.28, 0.55, 0.80):
        p = (1 - tt) ** 2 * B + 2 * tt * (1 - tt) * C1 + tt ** 2 * Tp
        tan = 2 * (1 - tt) * (C1 - B) + 2 * tt * (Tp - C1); tan /= np.linalg.norm(tan)
        n1 = np.array([1.0, 0.0, 0.0]) - tan * tan[0]; n1 /= np.linalg.norm(n1)
        n2 = np.cross(tan, n1)
        rad = THICK * (1 - tt) ** 0.75 + 0.0007
        rings.append([p + rad * (np.cos(a) * n1 + np.sin(a) * n2) for a in np.linspace(0, 2 * np.pi, 6, endpoint=False)])
        vs += [tt] * 6
    pts, tris = solid(rings, B - np.array([0, 0.001, 0.002]), Tp)
    vs = np.array(vs + [1.0])
    uv = np.stack([np.full(len(pts), (bx + 0.5) / T), (by - bh // 2 + 5 + vs * (bh - 10)) / T], -1)
    new_tri.append(tris + sum(len(p) for p in new_pts)); new_pts.append(pts); new_uv.append(uv)
    said.append(f"tusk {'left' if side > 0 else 'right'}: {RISE * 1000:.0f} mm tall at x {S[0]:+.3f}, {S[1] - head[1]:+.3f} above the head joint")

pts = np.concatenate(new_pts); tris = np.concatenate(new_tri); uvs = np.concatenate(new_uv)
nrm = np.cross(pts[tris[:, 1]] - pts[tris[:, 0]], pts[tris[:, 2]] - pts[tris[:, 0]])
vn = np.zeros_like(pts)
for c in range(3):
    np.add.at(vn, tris[:, c], nrm)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
pr = jn['meshes'][0]['primitives'][0]
n_old = jn['accessors'][pr['attributes']['POSITION']]['count']
attrs = {}
for name, acc in pr['attributes'].items():
    old = g.acc(acc)
    if name == 'POSITION': new = pts
    elif name == 'NORMAL': new = vn
    elif name == 'TEXCOORD_0': new = uvs
    elif name == 'JOINTS_0':
        new = np.zeros((len(pts), old.shape[1])); new[:, 0] = head_i
    elif name == 'WEIGHTS_0':
        new = np.zeros((len(pts), old.shape[1])); new[:, 0] = 1 if old.dtype.kind == 'f' else np.iinfo(old.dtype).max
    else: new = np.repeat(old[0][None], len(pts), 0)
    attrs[name] = np.concatenate([old, new.astype(old.dtype)])
idx = g.acc(pr['indices']).reshape(-1, 3).astype(np.int64)
g.set_prim(pr, attrs, np.concatenate([idx, tris + n_old]).astype(np.uint32))
g.save(dst)
print(f'mouth: the line between the lips {head[1] - (v.center[1] + (h / 2 - r - 0.5) / v.s):+.3f} m below the head joint, {half * 200:.1f} cm wide; ivory strip at picture ({bx}, {by})')
for s in said:
    print(s)
