# python elfhead.py <in.glb> <out.glb> --sheet <head views.json> <head painting.png> [--ear 0.105] [--brow 0.09]
#        [--out 0.36] [--up 0.52] [--back 0.78] [--thin 0.68]
#
# Gives a head the two elf marks that paint cannot: very long ears, and eyebrows that sweep out past
# the side of the face. Both are shape. The face itself (cheekbones, eyes, mouth) is left to the
# painter, who paints the head afterwards.
#
# Ears: each ear is its own small solid on the side of the head. Its lower third stays (the lobe and
# the hole, where it joins the head); from there up it is drawn out, back and up and a little
# outwards, by `ear` metres at the top, and narrowed to a point.
# Brows: a thin tapering blade from the outer part of each painted eyebrow, `brow` metres long, out
# and up and back. Where the eyebrow is comes from the head's own painting (the first dark band
# down the forehead of the front view), so the blade starts on the paint. Blades hang on the head
# bone and take a brow-coloured spot of the picture until the head is painted again.
#
# Other peoples' ears: --out, --up and --back are the way the ear is drawn out (sideways, upwards,
# backwards; only their proportions count) and --thin how much it narrows to the tip. An orc's
# shorter ear that stands out sideways: --ear 0.045 --out 0.75 --up 0.45 --back 0.5 --thin 0.55.
# --brow 0 adds no blades, and then --sheet is not needed.
#
# Run it twice with the same sheet: on the model the paint is wrapped onto (src.glb), and on its
# painted copy, for the photographs. The two get the same shape.
import sys, math
import numpy as np
from PIL import Image
from core import Model, raster, load_views

argv = sys.argv[1:]
sheet_json = sheet_png = None; rest = argv
if '--sheet' in argv:
    i = argv.index('--sheet'); sheet_json, sheet_png = argv[i + 1], argv[i + 2]
    rest = argv[:i] + argv[i + 3:]
opt = {rest[k][2:]: float(rest[k + 1]) for k in range(len(rest) - 1) if rest[k].startswith('--')}
src, dst = [a for k, a in enumerate(rest) if not a.startswith('--') and not (k and rest[k - 1].startswith('--'))][:2]
EAR, BROW = opt.get('ear', 0.105), opt.get('brow', 0.09)
OUT, RISE, BACK, THIN = opt.get('out', 0.36), opt.get('up', 0.52), opt.get('back', 0.78), opt.get('thin', 0.68)

m = Model(src)
g = m.glb; jn = g.json
names = [jn['nodes'][n].get('name', '').lower() for n in jn['skins'][0]['joints']]
head = next(v for k, v in m.joints().items() if k.lower().endswith('head'))
head_i = next(k for k, n in enumerate(names) if n.endswith('head'))
lab, body = m.pieces()
pl = lab[m.weld]
pos = m.pos.copy()

# ---- ears: drawn out to a point ----
said = []
for piece in np.unique(pl):
    s = pl == piece
    c = pos[s].mean(0)
    if piece == body or s.sum() > 600 or abs(c[0]) < 0.035 or not (head[1] - 0.03 < c[1] < head[1] + 0.07):
        continue
    side = 1.0 if c[0] > 0 else -1.0
    p = pos[s]
    lo, hi = p[:, 1].min(), p[:, 1].max()
    y0 = lo + 0.30 * (hi - lo)
    u = np.clip((p[:, 1] - y0) / (hi - y0), 0, 1)
    d = np.array([side * OUT, RISE, -BACK]); d /= np.linalg.norm(d)
    a0 = p[u > 0].mean(0)                                      # the ear's own middle line runs through here, along d
    q = p - a0
    along = (q @ d)[:, None] * d
    thin = (1 - THIN * u ** 1.3)[:, None]                      # narrower towards the tip
    pos[s] = a0 + along + (q - along) * thin + (u ** 1.5 * EAR)[:, None] * d
    said.append(f"ear {'left' if side > 0 else 'right'}: {(hi - lo) * 100:.1f} cm -> {np.ptp(pos[s] @ d) * 100:.1f} cm long")

# ---- brows: where the painted eyebrows are, in the front view of the head's painting ----
if BROW <= 0:                                                  # ears only
    off = 0
    for p in [p for me in jn['meshes'] for p in me['primitives']]:
        n = jn['accessors'][p['attributes']['POSITION']]['count']
        g.put(p['attributes']['POSITION'], pos[off:off + n].astype(np.float32)); off += n
    g.save(dst)
    print('\n'.join(said))
    sys.exit()
views, W, H = load_views(sheet_json)
v = next(v for v in views if v.name.endswith('front'))
img = np.asarray(Image.open(sheet_png).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
x0, y0c, w, h = v.cell
cell = img[y0c:y0c + h, x0:x0 + w]
dark = cell @ np.array([0.3, 0.59, 0.11]) < 0.38
px = lambda x: w / 2 + (x - v.center[0]) * v.s                 # world x, y -> pixel of the front view
py = lambda y: h / 2 - (y - v.center[1]) * v.s
cols = slice(int(px(-0.062)), int(px(0.062)))
r_top, r_bot = int(py(head[1] + 0.105)), int(py(head[1] + 0.02))
count = dark[:, cols].sum(1)
r0 = next(r for r in range(r_top, r_bot) if count[r] >= 6)     # the first dark band down the forehead: the eyebrows
r1 = next((r for r in range(r0, r_bot) if count[r] < 3), r_bot)
band = np.zeros_like(dark); band[r0:r1, cols] = dark[r0:r1, cols]
X, Y, Z = v.project(pos)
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


new_pts, new_tri, new_uv = [], [], []
for side in (-1.0, 1.0):
    ys, xs = np.nonzero(band)
    mine = (xs - w / 2) * side > 2
    if mine.sum() < 12:
        continue
    xs, ys = xs[mine], ys[mine]
    out = np.abs(xs - w / 2)
    k = np.argsort(out)[int(0.72 * len(out))]                  # a spot on the eyebrow, most of the way out along it
    sx, sy = int(xs[k]), int(np.median(ys[np.abs(xs - xs[k]) <= 2]))
    S = np.array([v.center[0] + (sx + 0.5 - w / 2) / v.s, v.center[1] + (h / 2 - sy - 0.5) / v.s, v.center[2] - zb[sy, sx] - 0.003])
    t = tri[sy, sx]
    uv = (m.uv[m.tri[t]] * bary[sy, sx][:, None]).sum(0)       # that spot of the picture: brow-coloured, for the blade
    T = S + BROW * np.array([side * 0.80, 0.40, -0.45]) / np.linalg.norm([0.80, 0.40, -0.45])
    C1 = S + np.array([side * 0.030, 0.004, -0.010])           # first along the eyebrow's own line, then away from the head
    rings = []
    for tt in (0.0, 0.15, 0.32, 0.5, 0.68, 0.84, 0.95):
        p = (1 - tt) ** 2 * S + 2 * tt * (1 - tt) * C1 + tt ** 2 * T
        tan = 2 * (1 - tt) * (C1 - S) + 2 * tt * (T - C1); tan /= np.linalg.norm(tan)
        n1 = np.array([0.0, 1.0, 0.0]) - tan * tan[1]; n1 /= np.linalg.norm(n1)      # across the blade: mostly up
        n2 = np.cross(tan, n1)
        hh, ht = 0.0048 * (1 - tt) ** 0.7 + 0.0006, 0.0022 * (1 - tt) + 0.0008
        rings.append([p + n1 * hh, p + n2 * ht, p - n1 * hh, p - n2 * ht])
    pts, tris = solid(rings, S - (C1 - S) / np.linalg.norm(C1 - S) * 0.004, T)
    new_tri.append(tris + sum(len(p) for p in new_pts)); new_pts.append(pts); new_uv.append(np.repeat(uv[None], len(pts), 0))
    said.append(f"brow {'left' if side > 0 else 'right'}: a blade of {BROW * 100:.0f} cm from x {S[0]:+.3f}, {S[1] - head[1]:+.3f} above the head joint")

# ---- written: the ears' new places, and the blades added to the first part ----
prims = [p for me in jn['meshes'] for p in me['primitives']]
off = 0
for p in prims:
    at = p['attributes']; n = jn['accessors'][at['POSITION']]['count']
    g.put(at['POSITION'], pos[off:off + n].astype(np.float32)); off += n
if new_pts:
    pts = np.concatenate(new_pts); tris = np.concatenate(new_tri); uvs = np.concatenate(new_uv)
    nrm = np.cross(pts[tris[:, 1]] - pts[tris[:, 0]], pts[tris[:, 2]] - pts[tris[:, 0]])
    vn = np.zeros_like(pts)
    for c in range(3):
        np.add.at(vn, tris[:, c], nrm)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    pr = prims[0]
    attrs = {}
    n_old = jn['accessors'][pr['attributes']['POSITION']]['count']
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
for s in said:
    print(s)
