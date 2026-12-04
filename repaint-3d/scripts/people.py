# python people.py <in.glb> <out.glb> <people>      (people: dwarf, orc for the women; dwarf_man, orc_man)
#
# Gives a painted character another people's build: the same corners, triangles, picture, bones and
# weights, with the bones' places and the body's girth changed by a short table of numbers. Nothing
# is repainted: the paint rides on the surface. Run it on the finished, painted, bald character,
# before hair is made (hair.sh builds a style on whatever shape it is given).
#
# The table, per bone: how many times as long, as wide and as deep that part is as the human's.
# Upright parts (trunk, neck, head, legs, feet) are measured along the world's up, across and
# front-to-back; arms along the bone itself and across it (one number). A corner follows its bones
# by its skin weights, so parts run into each other smoothly. Each bone's children are carried
# along by its numbers (wider hips set the legs further apart; a shorter thigh raises the knee).
# Afterwards the whole figure is set back on the ground.
#
# The women's numbers were measured bone by bone off a dwarf and an orc woman modelled from drawings,
# against the human woman, rounded, and then pushed where it helps the people read at game size:
# limbs, shoulders and head fuller, the orc 3% taller. Waists are kept near the human's on purpose
# (a slim waist was wanted even where a drawing is not).
# The men's rows were measured the same way and pushed the same way: barrel chests, heavy arms, thick necks.
# Add a row for a people of your own: the names are this skeleton's bones, without the _l / _r.
import sys
import numpy as np
from core import Model

#            length width depth
PEOPLES = {
    'dwarf': {
        'pelvis': (0.93, 1.12, 1.06), 'spine_01': (0.90, 1.05, 1.03), 'spine_02': (0.89, 1.06, 1.05),
        'spine_03': (0.89, 1.08, 1.06), 'neck_01': (0.90, 1.14, 1.14), 'head': (1.08, 1.13, 1.10),
        'clavicle': (1.04, 1.10), 'upperarm': (0.84, 1.18), 'lowerarm': (0.84, 1.16), 'hand': (1.08, 1.08),
        'thigh': (0.81, 1.16, 1.14), 'calf': (0.80, 1.22, 1.22), 'foot': (1.05, 1.12, 1.12),
    },
    'orc': {
        'pelvis': (1.02, 1.12, 1.08), 'spine_01': (1.02, 1.05, 1.04), 'spine_02': (1.02, 1.06, 1.04),
        'spine_03': (1.03, 1.14, 1.06), 'neck_01': (1.00, 1.15, 1.15), 'head': (1.00, 1.05, 1.03),
        'clavicle': (1.12, 1.08), 'upperarm': (1.03, 1.32), 'lowerarm': (1.03, 1.30), 'hand': (1.15, 1.15),
        'thigh': (1.03, 1.15, 1.15), 'calf': (1.03, 1.24, 1.24), 'foot': (1.05, 1.12, 1.12),
    },
    'dwarf_man': {
        'pelvis': (0.88, 1.12, 1.15), 'spine_01': (0.86, 1.14, 1.18), 'spine_02': (0.86, 1.17, 1.20),
        'spine_03': (0.86, 1.20, 1.18), 'neck_01': (0.82, 1.22, 1.20), 'head': (1.08, 1.12, 1.08),
        'clavicle': (1.12, 1.18), 'upperarm': (0.86, 1.32), 'lowerarm': (0.86, 1.28), 'hand': (1.12, 1.12),
        'thigh': (0.76, 1.20, 1.18), 'calf': (0.76, 1.24, 1.24), 'foot': (1.03, 1.16, 1.16),
    },
    'orc_man': {
        'pelvis': (1.00, 1.10, 1.15), 'spine_01': (1.00, 1.12, 1.15), 'spine_02': (1.00, 1.13, 1.18),
        'spine_03': (1.02, 1.18, 1.20), 'neck_01': (0.92, 1.35, 1.28), 'head': (1.03, 1.10, 1.05),
        'clavicle': (1.10, 1.20), 'upperarm': (1.02, 1.42), 'lowerarm': (1.02, 1.36), 'hand': (1.15, 1.15),
        'thigh': (1.02, 1.20, 1.20), 'calf': (1.02, 1.26, 1.26), 'foot': (1.05, 1.15, 1.15),
    },
}
ARM = ('clavicle', 'upperarm', 'lowerarm')
NEXT = {'clavicle': 'upperarm', 'upperarm': 'lowerarm', 'lowerarm': 'hand'}
FINGER = ('index', 'middle', 'ring', 'pinky', 'thumb')

src, dst, who = sys.argv[1:4]
table = PEOPLES[who]
m = Model(src)
g = m.glb; j = g.json; sk = j['skins'][0]
nodes = j['nodes']; joints = sk['joints']
names = [nodes[n].get('name', str(n)).lower() for n in joints]
at = {n: k for k, n in enumerate(names)}


def local(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R * np.array(n.get('scale', [1, 1, 1]), float)
    M[:3, 3] = n.get('translation', [0, 0, 0])
    return M


parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
world = {}


def world_of(i):
    if i not in world:
        world[i] = (world_of(parent[i]) if i in parent else np.eye(4)) @ local(nodes[i])
    return world[i]


Wm = np.array([world_of(n) for n in joints])
ibm = g.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64)
J = np.array([np.linalg.inv(b)[:3, 3] for b in ibm])           # where each joint is at rest
jpar = [joints.index(parent[n]) if parent.get(n) in joints else -1 for n in joints]


def depth(k):
    d = 0
    while jpar[k] >= 0:
        k = jpar[k]; d += 1
    return d


order = sorted(range(len(joints)), key=depth)

# ---- each bone's own stretch ----
base = lambda n: n[:-2] if n.endswith(('_l', '_r')) else n
side = lambda n: n[-2:] if n.endswith(('_l', '_r')) else ''
S = np.repeat(np.eye(3)[None], len(joints), 0)
for k, n in enumerate(names):
    b = base(n)
    if b in ARM and b in table:
        ln, girth = table[b]
        a = J[at[NEXT[b] + side(n)]] - J[k]; a /= np.linalg.norm(a)
        S[k] = girth * np.eye(3) + (ln - girth) * np.outer(a, a)
    elif b == 'hand' or b.split('_')[0] in FINGER:
        S[k] = table.get('hand', (1, 1))[0] * np.eye(3)
    elif b in table or (b == 'ball' and 'foot' in table):
        ln, wide, deep = table['foot' if b == 'ball' else b]
        S[k] = np.diag([wide, ln, deep])

# ---- the joints' new places, parents first ----
Jn = J.copy()
for k in order:
    if jpar[k] >= 0:
        Jn[k] = Jn[jpar[k]] + S[jpar[k]] @ (J[k] - J[jpar[k]])

# ---- the corners ----
prims = [p for me in j['meshes'] for p in me['primitives']]
jo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
we = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']).astype(np.float64) for p in prims])
we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
pos = np.zeros_like(m.pos); nor = np.zeros_like(m.nor)
Sit = np.linalg.inv(S).transpose(0, 2, 1)
for c in range(jo.shape[1]):
    k = jo[:, c]; w = we[:, c:c + 1]
    pos += w * (Jn[k] + np.einsum('nij,nj->ni', S[k], m.pos - J[k]))
    nor += w * np.einsum('nij,nj->ni', Sit[k], m.nor)
nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
drop = m.pos[:, 1].min() - pos[:, 1].min()                     # back onto the ground
pos[:, 1] += drop
Jn[[k for k in range(len(joints)) if jpar[k] >= 0], 1] += drop

# ---- written: corners, the bones' places, and the rest pose the skin is bound in ----
off = 0
for p in prims:
    a = p['attributes']; n = j['accessors'][a['POSITION']]['count']
    g.put(a['POSITION'], pos[off:off + n].astype(np.float32))
    g.put(a['NORMAL'], nor[off:off + n].astype(np.float32)); off += n
Wn = Wm.copy(); Wn[:, :3, 3] += Jn - J
new_ibm = np.zeros_like(ibm)
for k, n in enumerate(joints):
    up = np.eye(4)
    if n in parent:
        up = Wn[joints.index(parent[n])] if parent[n] in joints else world_of(parent[n])
    L = np.linalg.inv(up) @ Wn[k]
    if 'matrix' in nodes[n]:
        nodes[n]['matrix'] = L.T.reshape(-1).tolist()
    else:
        nodes[n]['translation'] = L[:3, 3].tolist()
    new_ibm[k] = np.linalg.inv(Wn[k]) @ (Wm[k] @ ibm[k])
g.put(sk['inverseBindMatrices'], new_ibm.transpose(0, 2, 1).reshape(-1, 16).astype(np.float32))
g.save(dst)
tall = lambda p: p[:, 1].max() - p[:, 1].min()
print(f'{who}: {tall(m.pos):.3f} m -> {tall(pos):.3f} m tall; hips {J[at["pelvis"]][1]:.3f} -> {Jn[at["pelvis"]][1]:.3f}; '
      f'head joint {J[at["head"]][1]:.3f} -> {Jn[at["head"]][1]:.3f}; widest {np.ptp(m.pos[:, 0]):.3f} -> {np.ptp(pos[:, 0]):.3f}')
