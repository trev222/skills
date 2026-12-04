# python neck.py <in.glb> <out.glb> <metres> [slim]: stands the head back over the shoulders by that
# much; with a second number, also thins the neck front to back by that share (0.26 = a quarter off).
#
# For a figure whose neck slants forward, so the head hangs out in front of the chest (human_man:
# his ear 5 cm in front of his shoulder joint, the woman's 2 cm). The head is moved straight back,
# not tipped, so the face stays level; the neck is sheared to follow; the shoulders stay put.
# The head and neck joints move with the skin, so every animation still plays.
#
# The colour picture and its layout are untouched, so run this AFTER wrap.py, on its result: the
# photographs were taken before the move and the paintings made over them still fit. (run.sh does
# it when the run folder holds a file `head_back` with the number in it.)
import sys, math
import numpy as np
from core import Model

src, dst, back = sys.argv[1], sys.argv[2], float(sys.argv[3])
slim = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0     # the share of the neck's depth, front to back, taken off at its middle
m = Model(src)
g = m.glb; j = g.json
nodes = j['nodes']
sk = j['skins'][0]; joints = sk['joints']
name = [nodes[n].get('name', '').lower() for n in joints]
J = {k.lower(): v for k, v in m.joints().items()}
head_i = next(i for i, n in enumerate(name) if n.endswith('head'))
neck_i = next((i for i, n in enumerate(name) if n.startswith('neck')), None)
parent = {c: i for i, nd in enumerate(nodes) for c in nd.get('children', [])}


def under(n, top):
    """Is node n the node `top`, or hung from it?"""
    while n != top and n in parent:
        n = parent[n]
    return n == top


y_head = float(J[name[head_i]][1])
y_neck = float(J[name[neck_i]][1]) if neck_i is not None else y_head - 0.10
span = y_head - y_neck
y0, y1 = y_neck - 0.5 * span, y_head - 0.2 * span          # nothing moves below y0; all of it from y1 up


def ramp(y):
    t = np.clip((y - y0) / (y1 - y0), 0, 1)
    return t * t * (3 - 2 * t), 6 * t * (1 - t) / (y1 - y0)   # the share of the move at this height, and its slope


# ---- the skin: what the head bone holds moves whole, the rest by its height (the neck only) ----
rigid = np.array([under(n, joints[head_i]) for n in joints])
for p in [p for me in j['meshes'] for p in me['primitives']]:
    at = p['attributes']
    pos = g.acc(at['POSITION']).astype(np.float64)
    jo = g.acc(at['JOINTS_0']).astype(int)
    we = g.acc(at['WEIGHTS_0']).astype(np.float64)
    we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
    wh = (we * rigid[jo]).sum(1)
    r, slope = ramp(pos[:, 1])
    wide = np.clip((np.abs(pos[:, 0]) - 0.07) / 0.05, 0, 1)   # out on the shoulders, beside the neck
    wide = wide * wide * (3 - 2 * wide) * (1 - r)
    f = wh + (1 - wh) * r * (1 - wide)
    pos[:, 2] -= back * f
    nor = g.acc(at['NORMAL']).astype(np.float64) if 'NORMAL' in at else None
    if nor is not None:                                       # the sheared neck's planes lean with it
        nor[:, 1] += back * (1 - wh) * slope * (1 - wide) * nor[:, 2]
    if slim:
        # A neck that is too deep seen from the side (human_man: 17.5 cm front to back under a head of
        # 24; the woman's is 10 under 21) is drawn in towards its own middle line, most half way up,
        # not at all at the collar or the jaw. The line runs through where the two joints now stand.
        ya, yb = y0 - 0.2 * span, y1
        t = np.clip((pos[:, 1] - ya) / (yb - ya), 0, 1)
        bump = np.sin(math.pi * t) ** 2
        dbump = math.pi * np.sin(2 * math.pi * t) / (yb - ya) * ((t > 0) & (t < 1))
        wide2 = np.clip((np.abs(pos[:, 0]) - 0.07) / 0.05, 0, 1)
        amt = slim * (1 - wh) * (1 - wide2 * wide2 * (3 - 2 * wide2))
        zn = float(J[name[neck_i]][2]) - back * ramp(y_neck)[0] if neck_i is not None else float(J[name[head_i]][2]) - back
        zh = float(J[name[head_i]][2]) - back
        zc = zn + (zh - zn) * np.clip((pos[:, 1] - y_neck) / max(span, 1e-6), -0.5, 1)
        fz = 1 - amt * bump
        off = pos[:, 2] - zc
        pos[:, 2] = zc + off * fz
        if nor is not None:
            nor[:, 1] += nor[:, 2] * off * amt * dbump / np.maximum(fz, 0.3)
            nor[:, 2] /= np.maximum(fz, 0.3)
    g.put(at['POSITION'], pos.astype(np.float32))
    if nor is not None:
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
        g.put(at['NORMAL'], nor.astype(np.float32))

# ---- the joints: the head (and anything hung from it) the whole way, the neck its share ----
dj = np.zeros((len(joints), 3))
for i, n in enumerate(joints):
    if rigid[i]:
        dj[i, 2] = -back
    elif i == neck_i:
        dj[i, 2] = -back * ramp(y_neck)[0]


def local(nd):
    if 'matrix' in nd:
        return np.array(nd['matrix'], np.float64).reshape(4, 4).T
    M = np.eye(4)
    x, y, z, w = nd.get('rotation', [0, 0, 0, 1])
    M[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    M[:3, :3] *= np.array(nd.get('scale', [1, 1, 1]), np.float64)[None]
    M[:3, 3] = nd.get('translation', [0, 0, 0])
    return M


world = {}
def walk(n, pw):
    world[n] = pw @ local(nodes[n])
    for c in nodes[n].get('children', []):
        walk(c, world[n])
for n in range(len(nodes)):
    if n not in parent:
        walk(n, np.eye(4))
moved = {joints[i]: dj[i] for i in range(len(joints))}
for i, n in enumerate(joints):                               # each joint's place as its parent sees it
    p = parent.get(n)
    step = dj[i] - moved.get(p, np.zeros(3))
    if np.abs(step).max() < 1e-9:
        continue
    add = np.linalg.solve(world[p][:3, :3], step) if p is not None else step
    nd = nodes[n]
    if 'matrix' in nd:
        M = np.array(nd['matrix'], np.float64).reshape(4, 4).T
        M[:3, 3] += add
        nd['matrix'] = M.T.ravel().tolist()
    else:
        nd['translation'] = (np.array(nd.get('translation', [0, 0, 0]), np.float64) + add).tolist()
ibm = g.acc(sk['inverseBindMatrices'])
bind = np.linalg.inv(ibm.reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64))
bind[:, :3, 3] += dj
g.put(sk['inverseBindMatrices'], np.linalg.inv(bind).transpose(0, 2, 1).reshape(ibm.shape).astype(ibm.dtype))
g.save(dst)
print(f'head set back {back * 100:.1f} cm; the neck sheared between y {y0:.3f} and y {y1:.3f}' + (f'; neck thinned by {slim * 100:.0f}% front to back at its middle' if slim else ''))
