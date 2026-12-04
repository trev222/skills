# python skirt.py <in.glb> <out.glb> [--top 0.06] [--to 0.5] [--clear 0.010] [--flare 0.020] [--bell 0.03] [--around 20] [--rings 5]
#                 [--open 0.14] [--openback 0.18]
#
# Hangs a skirt on a rigged character: a short tube of its own from the belt line down over both
# thighs, for a tunic, a coat or an apron that hangs below the hips. Paint cannot make this (only
# what lies on the body can be painted), so the shape comes FIRST: run this on the model the paint
# will be wrapped onto (save it as the run folder's src.glb), and the painter then sees the skirt
# on the grey mannequin and paints the cloth on it. It works on a painted model too, to look at a
# skirt's shape and movement before a painting is spent on it.
#
# The shape. Rings of `around` corners, `rings` of them, from `top` metres above the hip joints
# (the belt's lower edge) down to the hem. --to says where the hem is: the share of the way from the
# hip joint to the knee (0.5 the middle of the thigh, 1.0 the knee), and past 1 the share of the way
# on from the knee to the ankle (1.5 the middle of the shin, 1.9 the lowest it goes: a robe, a long
# coat). Each ring is the outline of the
# body there, seen from above, with the two legs bridged (its convex outline), taken over everything
# from the belt down to the NEXT ring: cloth hangs from the widest point, and a ring that cleared the
# body only at its own height let the seat through between rings. It stands `clear` metres off that
# outline, plus `flare` more by the hem, at the sides only: flared in front as well, the front stood
# up off the lap like a lampshade when the figure sat (the skirt turns with the thighs; it cannot
# drape). The top ring alone is sunk a little into the body at the waist, so the skirt comes out of
# the body under the belt with no gap.
# Below the knee (--to past 1) it also widens all the way round, by `bell` metres at the ankle: there
# it hangs in front of the shins whatever the thighs do, so room in front does no harm. A long one
# gets more rings (one about every 9 cm) unless --rings says how many.
# It is one wall, open at the hem. The models' material is double-sided, so its inside shows.
# --open leaves a gap down the middle of the front, that many metres wide at the hem and a third of
# that under the belt: a coat worn open, with the legs showing in it and striding through it.
# --openback leaves one down the back, nearly as wide at the top as at the hem: an apron, tied
# behind. The band under the belt stays whole either way, so a belt or a tie can run right round.
#
# How it moves. Above the hip joints it goes with the trunk, as the skin under it does. Below them it
# follows the thighs, nearly wholly from 11 cm down, and never less than the skin under it does:
# a skirt that follows less than the leg inside it lets the thigh through when it lifts. Each side
# follows its own leg from straight in front of that leg outward; between the legs the two are
# shared, crossing over smoothly, so the middle of the hem does not split into a notch in a stride.
# Below the knee it follows the shins the same way, changing over across the knee and never less
# than the skin under it there: seated, it lies over the lap and hangs down in front of the shins.
# It still cannot drape: in a long stride each side goes with its own leg, and a foot lifted behind
# takes that side of the hem back with it.
#
# The skirt's corners are marked (a per-corner attribute, _GARMENT = 1). wrap.py reads the mark:
# skirt and body never lend each other colour where no view saw them (the thigh under the skirt
# stays trousers, the skirt stays cloth), and the skirt's middle, which stretches when the legs
# part, is still painted.
# Until it is painted, each corner shows the colour of the skin nearest it.
import sys
import numpy as np
from scipy.spatial import ConvexHull, cKDTree
from core import Model

argv = sys.argv[1:]
opt = {argv[i][2:]: float(argv[i + 1]) for i in range(len(argv) - 1) if argv[i].startswith('--')}
src, dst = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))][:2]
TOP, TO = opt.get('top', 0.06), opt.get('to', 0.5)
CLEAR, FLARE, BELL = opt.get('clear', 0.010), opt.get('flare', 0.020), opt.get('bell', 0.03)
AROUND = int(opt.get('around', 20))
LONG = TO > 1                     # it goes on below the knee
OPEN, OPENBACK = opt.get('open', 0.0), opt.get('openback', 0.0)
SINK = 0.004                      # how far the top ring lies inside the body
ease = lambda u: u * u * (3 - 2 * u)

m = Model(src)
g = m.glb; j = g.json
names = [j['nodes'][n].get('name', '').lower() for n in j['skins'][0]['joints']]
J = {k.lower(): np.asarray(v, float) for k, v in m.joints().items()}
for need in ('pelvis', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r') + (('foot_l', 'foot_r') if LONG else ()):
    assert need in J, f'no joint named {need}: the skirt hangs from the hips and follows the legs by these names'
prims = [p for me in j['meshes'] for p in me['primitives']]
jo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
we = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']).astype(np.float64) for p in prims])
if we.max() > 1.5:                # weights stored as whole numbers
    we /= we.max()
we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
full = np.zeros((len(m.pos), len(names)))
for c in range(jo.shape[1]):
    np.add.at(full, (np.arange(len(jo)), jo[:, c]), we[:, c])
is_arm = np.array([n.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for n in names])
leg_l = np.array([n.endswith('_l') and n.startswith(('thigh', 'calf', 'foot', 'ball')) for n in names])
leg_r = np.array([n.endswith('_r') and n.startswith(('thigh', 'calf', 'foot', 'ball')) for n in names])
low = np.array([n.startswith(('calf', 'foot', 'ball')) for n in names])       # the leg below the knee
body = full[:, is_arm].sum(1) < 0.3                         # corners that are not arm or hand
if '_GARMENT' in prims[0]['attributes'] and all('_GARMENT' in p['attributes'] for p in prims):
    body &= np.concatenate([g.acc(p['attributes']['_GARMENT']) for p in prims]).reshape(-1) < 0.5

hip_y = (J['thigh_l'][1] + J['thigh_r'][1]) / 2
knee_y = (J['calf_l'][1] + J['calf_r'][1]) / 2
leg_x = (abs(J['thigh_l'][0]) + abs(J['thigh_r'][0])) / 2
left = np.sign(J['thigh_l'][0])                             # which side of x the left leg is on
y_top, y_hem = hip_y + TOP, hip_y - TO * (hip_y - knee_y)
if LONG:
    ankle_y = (J['foot_l'][1] + J['foot_r'][1]) / 2
    assert TO <= 1.9, '--to goes no lower than 1.9: lower than that the hem is in the feet'
    y_hem = knee_y - (TO - 1) * (knee_y - ankle_y)
RINGS = int(opt.get('rings', max(5, int(round((y_top - y_hem) / 0.09)) + 1) if LONG else 5))
ys = np.linspace(y_top, y_hem, RINGS)

# ---- the body's outline at a height: where its triangles cross that level ----
T = m.pos[m.tri[body[m.tri].all(1)]]


def section(y):
    d = T[..., 1] - y
    out = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        x = d[:, a] * d[:, b] < 0
        t = d[x, a] / (d[x, a] - d[x, b])
        out.append((T[x, a] + t[:, None] * (T[x, b] - T[x, a]))[:, [0, 2]])
    return np.concatenate(out)


def outline(y0, y1):
    """Every crossing from y0 down to y1, a centimetre apart."""
    return np.concatenate([section(y) for y in np.linspace(y0, y1, max(2, int(round((y0 - y1) / 0.01)) + 1))])


whole = outline(y_top, y_hem)
c = np.array([(whole[:, 0].min() + whole[:, 0].max()) / 2, (whole[:, 1].min() + whole[:, 1].max()) / 2])
ang = 2 * np.pi * np.arange(AROUND) / AROUND                 # 0 = towards +x, a quarter turn = the front (+z)
dirs = np.stack([np.cos(ang), np.sin(ang)], 1)


def radii(pts):
    """How far the points' convex outline reaches from the middle, along each direction."""
    h = ConvexHull(pts)
    n, b = h.equations[:, :2], h.equations[:, 2]
    nd = dirs @ n.T
    return np.where(nd > 1e-9, -(n @ c + b)[None] / np.maximum(nd, 1e-9), np.inf).min(1)


rings = []
for k, y in enumerate(ys):
    if k == 0:
        r = radii(outline(y + 0.006, y - 0.006)) - SINK                      # the waist itself, sunk in
    else:
        r = radii(outline(y_top, ys[min(k + 1, RINGS - 1)])) + CLEAR + FLARE * k / (RINGS - 1) * dirs[:, 0] ** 2      # it flares sideways only
        if LONG:                                                             # and below the knee, all round
            r = r + BELL * np.clip((knee_y - y) / (knee_y - ankle_y), 0, 1)
    rings.append(np.stack([c[0] + r * dirs[:, 0], np.full(AROUND, y), c[1] + r * dirs[:, 1]], 1))
# ---- a gap down the front or the back: the same strips of every ring but the top one are left out ----
gone = set()                                                 # the strips left out (i: the one from corner i to corner i + 1)
for width, mid, top in ((OPEN, AROUND // 4, 0.35), (OPENBACK, 3 * AROUND // 4, 0.75)):
    if width <= 0:
        continue
    assert AROUND % 4 == 0 and RINGS >= 3, 'a gap needs --around to divide by 4, and three rings or more'
    q = AROUND // 4 - 1
    idx = (mid + np.arange(-q, q + 1)) % AROUND              # the corners of that half, from one side to the other
    off = rings[-1][idx, 0] - c[0]
    n = int((np.abs(off) < width / 2).sum()) // 2            # corners inside the gap at the hem, each side of the middle one
    n = min(n, q - 2)
    for k in range(1, RINGS):                                # the gap's corners spread evenly across it, on the ring's own line
        ring = rings[k]; x = ring[idx, 0] - c[0]; z = ring[idx, 2]
        order = np.argsort(x)
        gap_k = width * (top + (1 - top) * (k - 1) / max(RINGS - 2, 1))
        for mm in range(-(n + 1), n + 2):
            want = np.sign(x[q + mm] - x[q]) * abs(mm) / (n + 1) * gap_k / 2 if mm else 0.0
            ring[(mid + mm) % AROUND, 0] = c[0] + want
            ring[(mid + mm) % AROUND, 2] = np.interp(want, x[order], z[order])
    gone |= {(mid + mm) % AROUND for mm in range(-(n + 1), n + 1)}
P = np.concatenate(rings)
tris = []
for k in range(RINGS - 1):
    for i in range(AROUND):
        if k and i in gone:
            continue
        a, b = k * AROUND + i, k * AROUND + (i + 1) % AROUND
        tris += [[a, a + AROUND, b], [b, a + AROUND, b + AROUND]]
tris = np.array(tris)
fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
if (fn * (P[tris].mean(1) - [c[0], 0, c[1]]))[:, [0, 2]].sum() < 0:          # faces look outward
    tris = tris[:, ::-1]; fn = -fn
vn = np.zeros_like(P)
for k in range(3):
    np.add.at(vn, tris[:, k], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

# ---- how it moves ----
bi = np.nonzero(body)[0]
near = bi[cKDTree(m.pos[bi]).query(P)[1]]                    # the skin nearest each corner of the skirt
skin = full[near]
trunk = skin.copy(); trunk[:, leg_l | leg_r] = 0
lone = trunk.sum(1) < 1e-6
trunk[lone, names.index('pelvis')] = 1
trunk /= trunk.sum(1, keepdims=True)
s = 0.97 * ease(np.clip((hip_y - P[:, 1]) / 0.11, 0, 1))                     # the legs' share, by depth below the hip joints
s = np.maximum(s, skin[:, leg_l | leg_r].sum(1))                             # never less than the skin under it
to_left = ease(np.clip(0.5 + left * (P[:, 0] - c[0]) / (2 * leg_x), 0, 1))   # all its own leg's from in front of that leg outward
W = (1 - s)[:, None] * trunk
shin = np.zeros(len(P))                                                      # the share of that the shins take
if LONG:                                                                     # changing over across the knee, and never less than the skin's
    legs = skin[:, leg_l | leg_r].sum(1)
    shin = np.maximum(ease(np.clip((knee_y + 0.03 - P[:, 1]) / 0.10, 0, 1)), np.where(legs > 0.05, skin[:, low].sum(1) / np.maximum(legs, 1e-9), 0))
    W[:, names.index('calf_l')] += s * to_left * shin
    W[:, names.index('calf_r')] += s * (1 - to_left) * shin
W[:, names.index('thigh_l')] += s * to_left * (1 - shin)
W[:, names.index('thigh_r')] += s * (1 - to_left) * (1 - shin)
n4 = jo.shape[1]
top4 = np.argsort(-W, axis=1)[:, :n4]
w4 = np.take_along_axis(W, top4, 1); w4 /= w4.sum(1, keepdims=True)

# ---- written into the first part ----
pr = prims[0]
n_old = j['accessors'][pr['attributes']['POSITION']]['count']
had_mark = '_GARMENT' in pr['attributes']
attrs = {}
for name, acc in pr['attributes'].items():
    old = g.acc(acc)
    if name == 'POSITION': new = P
    elif name == 'NORMAL': new = vn
    elif name == 'TEXCOORD_0': new = g.acc(acc)[near] if len(prims) == 1 else np.repeat(old[0][None], len(P), 0)
    elif name == 'JOINTS_0': new = top4
    elif name == 'WEIGHTS_0': new = w4 if old.dtype.kind == 'f' else np.round(w4 * np.iinfo(old.dtype).max)
    elif name == '_GARMENT': new = np.ones((len(P), 1))
    else: new = np.repeat(old[0][None], len(P), 0)
    attrs[name] = np.concatenate([old, np.asarray(new).astype(old.dtype)])
idx = g.acc(pr['indices']).reshape(-1, 3).astype(np.int64)
g.set_prim(pr, attrs, np.concatenate([idx, tris + n_old]).astype(np.uint32))
if not had_mark:                                             # the mark: 0 on the body, 1 on the skirt
    mark = np.concatenate([np.zeros(n_old, np.float32), np.ones(len(P), np.float32)])
    while len(g.bin) % 4: g.bin.append(0)
    j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': mark.nbytes, 'target': 34962})
    g.bin.extend(mark.tobytes())
    j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': len(mark), 'type': 'SCALAR'})
    pr['attributes']['_GARMENT'] = len(j['accessors']) - 1
    for p in prims[1:]:                                      # (every part carries the mark, or none can be read)
        n = j['accessors'][p['attributes']['POSITION']]['count']
        z = np.zeros(n, np.float32)
        while len(g.bin) % 4: g.bin.append(0)
        j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': z.nbytes, 'target': 34962})
        g.bin.extend(z.tobytes())
        j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': n, 'type': 'SCALAR'})
        p['attributes']['_GARMENT'] = len(j['accessors']) - 1
g.save(dst)
two = j['materials'][pr.get('material', 0)].get('doubleSided', False) if j.get('materials') else False
gap = cKDTree(m.pos[bi]).query(P[AROUND:])[0]
print(f'skirt: {RINGS} rings of {AROUND}, {len(tris)} triangles, from y {y_top:.3f} (the hip joints are at {hip_y:.3f}) to the hem at y {y_hem:.3f} (the knees at {knee_y:.3f}'
      + (f', the ankles at {ankle_y:.3f})' if LONG else ')'))
print(f'  hem {np.ptp(rings[-1][:, 0]) * 100:.0f} cm wide and {np.ptp(rings[-1][:, 2]) * 100:.0f} cm deep; waist {np.ptp(rings[0][:, 0]) * 100:.0f} by {np.ptp(rings[0][:, 2]) * 100:.0f}; '
      f'it stands {gap.min() * 1000:.0f} to {gap.max() * 1000:.0f} mm off the skin below its top ring')
if gone:
    print(f'  open: {len(gone)} of {AROUND} strips left out below the top band' + (f', front gap {OPEN * 100:.0f} cm at the hem' if OPEN else '') + (f', back gap {OPENBACK * 100:.0f} cm at the hem' if OPENBACK else ''))
if not two:
    print('  NOTE: the material is not double-sided, so the inside of the skirt will not show: set doubleSided on it, or in the game')
print('wrote', dst)
