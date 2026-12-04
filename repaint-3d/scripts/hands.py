# python hands.py <in.glb> <out.glb>: gives each hand one clean palm.
#
# For a hand whose palm is two solids pushed through each other. human_man's was a shell from the
# wrist to the knuckles and a separate slab across the base of the fingers. The slab stood 1.7 cm
# proud of the shell on the palm side ("the inner of the palm is jutting out"), and where the two
# crossed on the back of the hand they met along a notched line that no paint hides: the painter
# shaded the two differently, so the back of the hand came out in two tones with a stepped edge.
#
# Here both are taken out and one palm is built in their place, in the hand's own directions
# (along it, across it, through it): rounded sections from just inside the sleeve's end to just past
# the fingers' roots, widening and thinning as a hand does, the knuckle end leaning towards the
# palm at the little finger. The ball of the thumb is a second small solid from the thumb's first
# joint to the thumb, on the thumb's first bone, so it moves with the thumb. Fingers and thumb are
# left as they were; their roots are buried in the new palm.
#
# A piece counts as "palm" if it hangs on this hand's bones and is wider than 60% of the knuckle
# row. A model with no such pieces is copied unchanged. Run it after mend.py (it reads the nose and
# weights as mend.py left them), before the photographs.
import sys, math
import numpy as np
from core import Model

src, dst = sys.argv[1], sys.argv[2]
m = Model(src)
g = m.glb; jn = g.json
names = [jn['nodes'][n].get('name', '').lower() for n in jn['skins'][0]['joints']]
J = {k.lower(): v for k, v in m.joints().items()}
prims = [p for me in jn['meshes'] for p in me['primitives']]
assert len(prims) == 1, 'one primitive expected'
pr = prims[0]
jo = g.acc(pr['attributes']['JOINTS_0']).astype(int)
we = g.acc(pr['attributes']['WEIGHTS_0']).astype(np.float64)
we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
lab, body = m.pieces()
pl = lab[m.weld]                                             # each corner's piece
FING = ('thumb', 'index', 'middle', 'ring', 'pinky')

# palm sections for a hand 12.5 cm from wrist joint to middle knuckle: how far along, the middle
# (across, through), half the width, half the thickness
SECTIONS = [(-0.014, -0.007, 0.000, 0.025, 0.0180),     # (well inside the sleeve's end: a fuller first ring poked out through it)
            (0.030, 0.002, 0.008, 0.042, 0.0200),
            (0.070, 0.012, 0.014, 0.052, 0.0180),
            (0.105, 0.019, 0.018, 0.058, 0.0160),
            (0.132, 0.020, 0.019, 0.058, 0.0145),
            (0.143, 0.020, 0.019, 0.050, 0.0090)]
RING = 12


def solid(rings, first, last):
    """Corners and triangles of a closed solid lofted through rings of equal count, a point capping each end."""
    pts = [first] + [p for r in rings for p in r] + [last]
    n = len(rings[0]); tri = []
    at = lambda r, i: 1 + r * n + i % n
    for i in range(n):
        tri.append((0, at(0, i), at(0, i + 1)))
        tri.append((len(pts) - 1, at(len(rings) - 1, i + 1), at(len(rings) - 1, i)))
    for r in range(len(rings) - 1):
        for i in range(n):
            tri += [(at(r, i), at(r + 1, i), at(r + 1, i + 1)), (at(r, i), at(r + 1, i + 1), at(r, i + 1))]
    pts = np.array(pts); tri = np.array(tri)
    mid = pts[1:-1].mean(0)                                  # every face looks away from the middle
    nrm = np.cross(pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]])
    flip = (nrm * (pts[tri].mean(1) - mid)).sum(1) < 0
    tri[flip] = tri[flip][:, ::-1]
    return pts, tri


gone = np.zeros(len(m.pos), bool)
new_pts, new_tri, new_bone, said = [], [], [], []
for side in ('l', 'r'):
    need = [f'{k}_{side}' for k in ('hand', 'index_01', 'middle_01', 'pinky_01', 'thumb_01')]
    if any(k not in J for k in need):
        continue
    hand = J[f'hand_{side}']
    a = J[f'middle_01_{side}'] - hand; La = np.linalg.norm(a); a /= La
    w = J[f'index_01_{side}'] - J[f'pinky_01_{side}']; row = np.linalg.norm(w)
    w -= a * (w @ a); w /= np.linalg.norm(w)
    n = np.cross(a, w)
    if n[0] * hand[0] > 0:                                   # +n is the palm's side: towards the body as the arms hang
        n = -n
    k = La / 0.125
    hj = np.array([nm.endswith('_' + side) and nm.startswith(('hand',) + FING) for nm in names])
    on_hand = (we * hj[jo]).sum(1) > 0.5
    palm, thumb = [], None
    for piece in np.unique(pl[on_hand]):
        s = pl == piece
        if piece == body or not on_hand[s].all():
            continue
        d = m.pos[s] - hand
        if np.ptp(d @ w) > 0.6 * row:
            palm.append(int(piece))
        elif thumb is None or np.linalg.norm(m.pos[s] - J[f'thumb_01_{side}'], axis=1).min() < thumb[1]:
            near = np.linalg.norm(m.pos[s] - J[f'thumb_01_{side}'], axis=1)
            if (d @ w).mean() > 0.3 * row:                   # out on the thumb's side of the hand
                thumb = (int(piece), near.min())
    if not palm:
        continue
    gone |= np.isin(pl, palm)

    def at(u, x, y):
        return hand + a * u + w * x + n * y

    rings = []
    for u, cw, cn, hw, ht in SECTIONS:
        lean = -0.2 * min(max((u - 0.07) / 0.05, 0), 1)      # the knuckle end leans palmwards at the little finger
        ring = []
        for i in range(RING):
            th = 2 * math.pi * i / RING
            c, s_ = math.cos(th), math.sin(th)
            x = hw * math.copysign(abs(c) ** (2 / 2.8), c); y = ht * math.copysign(abs(s_) ** (2 / 2.8), s_)
            ring.append(at(u * k, (cw + x) * k, (cn + y + lean * x) * k))
        rings.append(ring)
    u0, cw0, cn0 = SECTIONS[0][:3]; u1, cw1, cn1 = SECTIONS[-1][:3]
    pts, tri = solid(rings, at((u0 - 0.004) * k, cw0 * k, cn0 * k), at((u1 + 0.004) * k, cw1 * k, cn1 * k))
    new_tri.append(tri + sum(len(p) for p in new_pts)); new_pts.append(pts)
    # the palm's first ring and its cap sit inside the sleeve's end and go with the forearm, so a
    # bent wrist doesn't swing them out through the cuff
    fore = f'lowerarm_{side}' if f'lowerarm_{side}' in names else f'hand_{side}'
    new_bone += [names.index(fore)] * (1 + RING) + [names.index(f'hand_{side}')] * (len(pts) - 1 - RING)
    if thumb is not None:                                    # the ball of the thumb
        tp = m.pos[pl == thumb[0]]
        dist = np.linalg.norm(tp - J[f'thumb_01_{side}'], axis=1)
        root = tp[dist <= np.percentile(dist, 30)].mean(0)   # the thumb's own root end
        p0 = J[f'thumb_01_{side}'] + n * 0.004 * k           # (a touch palmwards, to stay under the back of the hand)
        ax = root - p0; L = np.linalg.norm(ax); ax /= L
        e1 = np.cross(ax, a); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
        rt = tp[dist <= np.percentile(dist, 30)] - p0
        r_root = float(np.linalg.norm(rt - np.outer(rt @ ax, ax), axis=1).mean())   # how thick the thumb is at its root
        trings = [[p0 + ax * (t * L) + (e1 * math.cos(2 * math.pi * i / 8) + e2 * math.sin(2 * math.pi * i / 8)) * r for i in range(8)]
                  for t, r in ((0.0, 0.011 * k), (0.5, max(0.014 * k, 0.95 * r_root)), (1.0, 0.95 * r_root), (1.1, 0.6 * r_root))]
        pts, tri = solid(trings, p0 - ax * 0.005 * k, p0 + ax * (1.13 * L))
        new_tri.append(tri + sum(len(p) for p in new_pts)); new_pts.append(pts)
        tb = f'thumb_01_{side}'
        new_bone += [names.index(tb if tb in names else f'hand_{side}')] * len(pts)
    said.append(f'hand {side}: {len(palm)} palm pieces out, one palm in' + (' and the ball of the thumb' if thumb is not None else ''))

if not said:
    g.save(dst)
    print('no hand with a palm in pieces found')
    sys.exit()
pts = np.concatenate(new_pts); tris = np.concatenate(new_tri)
nrm = np.cross(pts[tris[:, 1]] - pts[tris[:, 0]], pts[tris[:, 2]] - pts[tris[:, 0]])
vn = np.zeros_like(pts)
for c in range(3):
    np.add.at(vn, tris[:, c], nrm)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
one = int(np.nonzero(gone)[0][0])                            # a corner that is going: for the kinds of the other attributes
remap = np.cumsum(~gone) - 1
keep_tri = ~gone[m.tri].any(1)
attrs = {}
for name, acc in pr['attributes'].items():
    old = g.acc(acc)
    if name == 'POSITION':
        new = pts
    elif name == 'NORMAL':
        new = vn
    elif name == 'JOINTS_0':
        new = np.zeros((len(pts), old.shape[1])); new[:, 0] = new_bone
    elif name == 'WEIGHTS_0':
        new = np.zeros((len(pts), old.shape[1])); new[:, 0] = 1 if old.dtype.kind == 'f' else np.iinfo(old.dtype).max
    else:
        new = np.repeat(old[one][None], len(pts), 0)
    attrs[name] = np.concatenate([old[~gone], new.astype(old.dtype)])
tri = np.concatenate([remap[m.tri[keep_tri]], tris + int((~gone).sum())])
g.set_prim(pr, attrs, tri.astype(np.uint32))
g.save(dst)
for s in said:
    print(s)
print(f'{int(gone.sum())} corners and {int((~keep_tri).sum())} triangles out, {len(pts)} corners and {len(tris)} triangles in')
