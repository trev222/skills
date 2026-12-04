# python cape.py <in.glb> <out.glb> [--to 1.6] [--width 1.15] [--flare 0.08] [--neck 0.6] [--clear 0.020] [--across 9] [--rows 0]
#
# Hangs a cape on a rigged character: one sheet of its own down the back, from the shoulders to a
# hem between the hips and the ankles. Like a skirt (skirt.py), paint cannot make it, so the shape
# comes FIRST: run this on the model the paint will be wrapped onto (after skirt.py, if the outfit
# has a skirt too; save the result as the run folder's src.glb), and the painter then sees the cape
# on the grey mannequin and paints the cloth on it. It works on a painted model too, to look at a
# cape's shape and movement before a painting is spent on it.
#
# The shape. `across` corners from shoulder to shoulder, in rows about 9 cm apart (--rows says how
# many, if it must). --to says where the hem is, as for a skirt: the share of the way from the hip
# joint to the knee (1.0 the knee), and past 1 the share of the way on from the knee to the ankle
# (1.5 mid shin, 1.9 the lowest). --width is its width at the top as a share of the width between
# the two shoulder joints, and --flare how much wider each side is at the hem, in metres.
# Its top edge lies on the shoulders: at the shoulder joints' height at its two ends and --neck of
# the way up to the base of the neck in the middle (0: straight across, a cape pinned at the
# shoulders, the back of the collar showing above it; 1: up round the neck, a cloak).
# Each row lies behind everything above it: the body's outline from the top edge down to the next
# row is taken (arms, and a skirt already hung, included), bridged where it is hollow, and the row
# stands `clear` metres behind that. So it hangs straight from the shoulder blades and the seat and
# never dips into the small of the back. The top row alone is sunk a little into the body, so the
# cape comes out of the shoulders with no gap.
# It is one wall. The models' material is double-sided, so from the front its inside shows beside
# the body, in the paint of its outside.
#
# How it moves. Down to the hip joints it goes with the trunk, as the skin of the back does (never
# with the arms). Below them it follows the legs as a long skirt's back does: each side its own
# leg, shared between them in the middle, thighs above the knee and shins below. So a leg that
# swings back takes its side of the cape with it and does not come through it, and seated the cape
# folds under the thighs. It cannot billow or drape, and a hand that swings back passes through it.
# (capebones.py, run on the finished character, gives it joints of its own so that a game can let it flow.)
#
# The cape's corners are marked (_GARMENT = 1), as a skirt's are: wrap.py keeps cape and body from
# lending each other colour where no view saw them. Until it is painted, each corner shows the
# colour of the skin nearest it.
import sys
import numpy as np
from scipy.spatial import ConvexHull, cKDTree
from core import Model

argv = sys.argv[1:]
opt = {argv[i][2:]: float(argv[i + 1]) for i in range(len(argv) - 1) if argv[i].startswith('--')}
src, dst = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))][:2]
TO, WIDTH, FLARE, NECK = opt.get('to', 1.6), opt.get('width', 1.15), opt.get('flare', 0.08), opt.get('neck', 0.6)
CLEAR, ACROSS = opt.get('clear', 0.020), int(opt.get('across', 9))
SINK = 0.006
ease = lambda u: u * u * (3 - 2 * u)

m = Model(src)
g = m.glb; j = g.json
names = [j['nodes'][n].get('name', '').lower() for n in j['skins'][0]['joints']]
J = {k.lower(): np.asarray(v, float) for k, v in m.joints().items()}
for need in ('pelvis', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'foot_l', 'foot_r', 'upperarm_l', 'upperarm_r'):
    assert need in J, f'no joint named {need}: the cape hangs from the shoulders and follows the legs by these names'
neck_j = next((v for k, v in J.items() if k.startswith('neck')), None)
assert neck_j is not None, 'no joint whose name starts with "neck"'
prims = [p for me in j['meshes'] for p in me['primitives']]
jo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
we = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']).astype(np.float64) for p in prims])
if we.max() > 1.5:
    we /= we.max()
we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
full = np.zeros((len(m.pos), len(names)))
for c in range(jo.shape[1]):
    np.add.at(full, (np.arange(len(jo)), jo[:, c]), we[:, c])
is_arm = np.array([n.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for n in names])
is_head = np.array([n.endswith('head') for n in names])
leg_l = np.array([n.endswith('_l') and n.startswith(('thigh', 'calf', 'foot', 'ball')) for n in names])
leg_r = np.array([n.endswith('_r') and n.startswith(('thigh', 'calf', 'foot', 'ball')) for n in names])
low = np.array([n.startswith(('calf', 'foot', 'ball')) for n in names])
garment = np.zeros(len(m.pos), bool)
if all('_GARMENT' in p['attributes'] for p in prims):
    garment = np.concatenate([g.acc(p['attributes']['_GARMENT']) for p in prims]).reshape(-1) > 0.5
trunk_skin = (full[:, is_arm].sum(1) < 0.3) & ~garment      # what the cape takes its movement from
solid = full[:, is_head].sum(1) < 0.5                       # what it must hang behind: all but the head (hair, a hat)

hip_y = (J['thigh_l'][1] + J['thigh_r'][1]) / 2
knee_y = (J['calf_l'][1] + J['calf_r'][1]) / 2
ankle_y = (J['foot_l'][1] + J['foot_r'][1]) / 2
leg_x = (abs(J['thigh_l'][0]) + abs(J['thigh_r'][0])) / 2
left = np.sign(J['thigh_l'][0])
assert 0 < TO <= 1.9, '--to runs from just above 0 (the hips) to 1.9 (the ankles)'
y_hem = hip_y - TO * (hip_y - knee_y) if TO <= 1 else knee_y - (TO - 1) * (knee_y - ankle_y)
sh_y = (J['upperarm_l'][1] + J['upperarm_r'][1]) / 2
cx = (J['upperarm_l'][0] + J['upperarm_r'][0]) / 2
half = abs(J['upperarm_l'][0] - J['upperarm_r'][0]) / 2 * WIDTH
u = np.linspace(-1, 1, ACROSS)
y_top = sh_y + NECK * (float(neck_j[1]) - sh_y) * (1 - np.abs(u) ** 1.5)       # the top edge, higher in the middle
ROWS = int(opt.get('rows', 0)) or max(4, int(round((y_top.max() - y_hem) / 0.09)) + 1)

T = m.pos[m.tri[solid[m.tri].all(1)]]


def section(y):
    d = T[..., 1] - y
    out = []
    for a, b in ((0, 1), (1, 2), (2, 0)):
        x = d[:, a] * d[:, b] < 0
        t = d[x, a] / (d[x, a] - d[x, b])
        out.append((T[x, a] + t[:, None] * (T[x, b] - T[x, a]))[:, [0, 2]])
    return np.concatenate(out)


def back_of(y0, y1, xs):
    """How far back (the least z) the body's bridged outline lies at each x, over everything from y0 down to y1."""
    pts = np.concatenate([section(y) for y in np.linspace(y0, y1, max(2, int(round((y0 - y1) / 0.01)) + 1))])
    h = ConvexHull(pts)
    v = pts[h.vertices]
    v = v[np.argsort(v[:, 0])]
    # the hull's lower chain (towards -z): from its leftmost corner to its rightmost, turning one way
    chain = []
    for p in v:
        while len(chain) >= 2 and (chain[-1][0] - chain[-2][0]) * (p[1] - chain[-2][1]) - (chain[-1][1] - chain[-2][1]) * (p[0] - chain[-2][0]) <= 0:
            chain.pop()
        chain.append(p)
    chain = np.array(chain)
    return np.interp(xs, chain[:, 0], chain[:, 1])           # (beyond its two ends: as far back as the end)


P = np.zeros((ROWS, ACROSS, 3))
for k in range(ROWS):
    t = k / (ROWS - 1)
    y = y_top + t * (y_hem - y_top)
    x = cx + u * (half + FLARE * t)
    if k == 0:
        z = np.array([back_of(y[i] + 0.006, y[i] - 0.006, x[i:i + 1])[0] for i in range(ACROSS)]) + SINK
    else:
        y_next = y_top + min(k + 1, ROWS - 1) / (ROWS - 1) * (y_hem - y_top)
        z = np.array([back_of(y_top[i] - 0.01, y_next[i], x[i:i + 1])[0] for i in range(ACROSS)]) - CLEAR
    P[k] = np.stack([x, y, z], 1)
# (a row never lies in front of the one above it: it hangs)
for k in range(2, ROWS):
    P[k, :, 2] = np.minimum(P[k, :, 2], P[k - 1, :, 2])
P = P.reshape(-1, 3)
tris = []
for k in range(ROWS - 1):
    for i in range(ACROSS - 1):
        a, b = k * ACROSS + i, k * ACROSS + i + 1
        tris += [[a, a + ACROSS, b], [b, a + ACROSS, b + ACROSS]]
tris = np.array(tris)
fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
if fn[:, 2].sum() > 0:                                       # faces look backward, away from the body
    tris = tris[:, ::-1]; fn = -fn
vn = np.zeros_like(P)
for k in range(3):
    np.add.at(vn, tris[:, k], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

# ---- how it moves ----
bi = np.nonzero(trunk_skin)[0]
near = bi[cKDTree(m.pos[bi]).query(P)[1]]
skin = full[near]
trunk = skin.copy(); trunk[:, leg_l | leg_r | is_arm | is_head] = 0
lone = trunk.sum(1) < 1e-6
trunk[lone, names.index('pelvis')] = 1
trunk /= trunk.sum(1, keepdims=True)
s = 0.97 * ease(np.clip((hip_y - P[:, 1]) / 0.11, 0, 1))                     # the legs' share, by depth below the hip joints
to_left = ease(np.clip(0.5 + left * (P[:, 0] - cx) / (2 * leg_x), 0, 1))
shin = ease(np.clip((knee_y + 0.03 - P[:, 1]) / 0.10, 0, 1))
W = (1 - s)[:, None] * trunk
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
if not had_mark:                                             # the mark: 0 on the body, 1 on the cape
    for p in prims:
        n = j['accessors'][p['attributes']['POSITION']]['count']
        mark = np.zeros(n, np.float32)
        if p is pr:
            mark[n_old:] = 1
        while len(g.bin) % 4: g.bin.append(0)
        j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': mark.nbytes, 'target': 34962})
        g.bin.extend(mark.tobytes())
        j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': n, 'type': 'SCALAR'})
        p['attributes']['_GARMENT'] = len(j['accessors']) - 1
g.save(dst)
two = j['materials'][pr.get('material', 0)].get('doubleSided', False) if j.get('materials') else False
gap = cKDTree(m.pos[np.nonzero(solid)[0]]).query(P[ACROSS:])[0]
print(f'cape: {ROWS} rows of {ACROSS}, {len(tris)} triangles, from the shoulders at y {sh_y:.3f} (its middle at {y_top.max():.3f}) to the hem at y {y_hem:.3f} '
      f'(hips {hip_y:.3f}, knees {knee_y:.3f}, ankles {ankle_y:.3f})')
print(f'  {half * 200:.0f} cm wide at the top, {(half + FLARE) * 200:.0f} at the hem; it stands {gap.min() * 1000:.0f} to {gap.max() * 1000:.0f} mm off the body below its top row')
if not two:
    print('  NOTE: the material is not double-sided, so the inside of the cape will not show: set doubleSided on it, or in the game')
print('wrote', dst)
