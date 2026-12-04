# python capebones.py <in.glb> <out.glb> [--chains 5] [--links 5]
#
# Gives a cape (cape.py) bones of its own, so that whatever plays the character can let it flow.
# As cape.py hangs it, a cape moves with the trunk and the legs: it never comes through a leg, but
# it cannot trail behind a walker, swing when they turn, or settle when they stop. Here it is taken
# off the body's joints and put on a grid of joints of its own: `chains` down it (5: its two edges,
# its middle, and one between each) of `links` joints each below a top row that stays fixed. The
# game then moves those joints every frame, after the animation, as a cloth would move.
#
# Run it on a finished character: after the paint is wrapped on, and before or after hair, hats,
# shoulder pieces and carried things (their joints keep their numbers: the new ones are added last).
#
# What it writes.
#   - one joint for every place in the grid, named cape_<chain>_<link> (chain 0 on the side of -x,
#     link 0 the top row), all children of the upper back's joint (the one above the collar bones).
#     At rest each stands where the cape's own corner is, turned as the model is (no turn of its own).
#   - the cape's corners go with the four joints round them, by how near they are in the grid.
#   - scenes[0].extras.cape (three.js: gltf.scene.userData.cape):
#       { anchor: <joint name>, chains: [[names, top first], ...], legs: [[thigh, calf, foot], ...] }
#     which is all a game needs to find them. references/characters.md says what to do with them.
# Left alone (a game that knows nothing of it), the cape keeps its shape and moves rigidly with
# the upper back.
#
# The cape is found by its shape: of the sheets marked _GARMENT, the one that reaches from above the
# middle of the trunk downward (a skirt starts at the hips). Its corners are a grid, rows by
# columns, and the grid is read back from how its triangles join, since the paint's wrap may have
# put its corners in another order.
import sys
import numpy as np
from glbio import Glb

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 2:
    sys.exit('usage: capebones.py <in.glb> <out.glb> [--chains 5] [--links 5]')
src, dst = args[:2]
CHAINS, LINKS = int(opt.get('chains', 5)), int(opt.get('links', 5))
g = Glb(src); j = g.json
scene = j['scenes'][j.get('scene', 0)]
if 'cape' in scene.get('extras', {}):
    sys.exit(f'{src} already has cape bones')

# ---- the skeleton at rest ----
nodes = j['nodes']
parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}


def own(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get('scale', [1, 1, 1]), float)
    m[:3, 3] = n.get('translation', [0, 0, 0])
    return m


memo = {}


def world(i):
    if i not in memo:
        memo[i] = (world(parent[i]) if i in parent else np.eye(4)) @ own(nodes[i])
    return memo[i]


skin = j['skins'][0]
joints = skin['joints']
low = [nodes[n].get('name', '').lower() for n in joints]


def J(name):
    assert name in low, f'no joint named {name}: the cape\'s bones are placed by upperarm_l, thigh_l, calf_l, foot_l (and _r)'
    return joints[low.index(name)]


up = parent.get(J('upperarm_l'))
up = parent[up] if parent.get(up) in joints else up
assert up in joints, 'no joint above the upper arm for the cape to hang from'
A = world(up)
assert abs(np.linalg.norm(A[:3, 0]) - 1) < 1e-3, 'the skeleton is scaled: bake its scale into the model first'
hip_y = (world(J('thigh_l'))[1, 3] + world(J('thigh_r'))[1, 3]) / 2
sh_y = (world(J('upperarm_l'))[1, 3] + world(J('upperarm_r'))[1, 3]) / 2

# ---- the cape: the marked sheet that reaches from above the middle of the trunk ----
node = next(n for n in nodes if 'skin' in n and 'mesh' in n)
prim = j['meshes'][node['mesh']]['primitives'][0]
at = prim['attributes']
assert '_GARMENT' in at, 'nothing in this model is marked as a garment: hang the cape with cape.py first'
P = g.acc(at['POSITION']).astype(np.float64)
T = g.acc(prim['indices']).reshape(-1, 3).astype(np.int64)
mark = g.acc(at['_GARMENT']).reshape(-1) > 0.5
_, weld = np.unique(np.round(P, 5), axis=0, return_inverse=True)
weld = weld.reshape(-1)
gt = weld[T[mark[T].all(1)]]                                 # the garments' triangles, by welded corner
root = np.arange(weld.max() + 1)


def find(a):
    while root[a] != a:
        root[a] = root[root[a]]; a = root[a]
    return a


for a, b, c in gt:
    ra, rb, rc = find(a), find(b), find(c)
    root[rb] = ra; root[rc] = ra
wpos = np.zeros((weld.max() + 1, 3)); wpos[weld] = P
sheets = {}
for t in gt:
    sheets.setdefault(find(t[0]), []).append(t)
capes = [np.array(t) for t in sheets.values() if wpos[np.unique(t), 1].max() > (hip_y + sh_y) / 2]
assert capes, 'no cape found: no marked sheet reaches above the middle of the trunk'
ct = max(capes, key=len)
cv = np.unique(ct)

# ---- its grid, from how its triangles join ----
count = {}
edges = {}
nb = {}
for t in ct:
    for k in range(3):
        a, b = int(t[k]), int(t[(k + 1) % 3])
        count[a] = count.get(a, 0) + 1
        edges[(min(a, b), max(a, b))] = edges.get((min(a, b), max(a, b)), 0) + 1
        nb.setdefault(a, set()).add(b); nb.setdefault(b, set()).add(a)
corner = [v for v in cv if count[v] <= 2]
assert len(corner) == 4, f'the cape is not a plain grid of rows and columns ({len(corner)} corners found, not 4)'
rim = {}
for (a, b), n in edges.items():
    if n == 1:
        rim.setdefault(a, []).append(b); rim.setdefault(b, []).append(a)
loop = [corner[0]]
prev = None
while True:                                                  # round the edge of the sheet
    nxt = [v for v in rim[loop[-1]] if v != prev]
    prev = loop[-1]
    if nxt[0] == loop[0] and len(loop) > 2:
        break
    loop.append(nxt[0])
cut = sorted(loop.index(c) for c in corner)
sides = [loop[cut[i]:cut[i + 1] + 1] for i in range(3)] + [loop[cut[3]:] + loop[:1]]
top = max(sides, key=lambda s: wpos[s, 1].mean())
row = {v: 0 for v in top}
front = list(top)
while front:                                                 # each corner's row: how many edges it is from the top edge
    new = []
    for v in front:
        for w in nb[v]:
            if w not in row:
                row[w] = row[v] + 1; new.append(w)
    front = new
ROWS = max(row.values()) + 1
grid = []
for k in range(ROWS):
    r = [v for v in cv if row[v] == k]
    grid.append(sorted(r, key=lambda v: wpos[v, 0]))
ACROSS = len(grid[0])
assert all(len(r) == ACROSS for r in grid), 'the cape\'s rows are not all as long: it is not a plain grid'
grid = np.array(grid)
assert CHAINS >= 2 and LINKS >= 2 and CHAINS <= ACROSS and LINKS < ROWS, f'the cape has {ROWS} rows of {ACROSS}: too few for {CHAINS} chains of {LINKS} links'
cols = np.round(np.linspace(0, ACROSS - 1, CHAINS)).astype(int)
rows = np.round(np.linspace(0, ROWS - 1, LINKS + 1)).astype(int)

# ---- the joints ----
Rinv = (A[:3, :3] / np.linalg.norm(A[:3, :3], axis=0)).T     # undoes the upper back's own turn at rest


def mat_quat(m):
    t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2; q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m))); k, l = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(1 + m[i, i] - m[k, k] - m[l, l]) * 2
        q = [0, 0, 0, (m[l, k] - m[k, l]) / s]; q[i] = s / 4; q[k] = (m[k, i] + m[i, k]) / s; q[l] = (m[l, i] + m[i, l]) / s
    q = np.array(q, float)
    return [round(float(v), 7) for v in q / np.linalg.norm(q)]


turn = mat_quat(Rinv)
Ainv = np.linalg.inv(A)
jid = np.zeros((CHAINS, LINKS + 1), int)                     # each grid place's number among the skin's joints
names = []
ibm = [g.acc(skin['inverseBindMatrices']).astype(np.float32).reshape(-1, 16)] if 'inverseBindMatrices' in skin else [np.tile(np.eye(4, dtype=np.float32).reshape(-1), (len(joints), 1))]
for c in range(CHAINS):
    names.append([])
    for l in range(LINKS + 1):
        p = wpos[grid[rows[l], cols[c]]]
        name = f'cape_{c}_{l}'
        nodes.append({'name': name, 'translation': [round(float(v), 6) for v in (Ainv @ [*p, 1.0])[:3]], 'rotation': turn})
        nodes[up].setdefault('children', []).append(len(nodes) - 1)
        joints.append(len(nodes) - 1)
        jid[c, l] = len(joints) - 1
        m = np.eye(4, dtype=np.float32); m[:3, 3] = -p
        ibm.append(m.T.reshape(1, 16))                       # (column by column, as glTF has it)
        names[-1].append(name)
data = np.ascontiguousarray(np.concatenate(ibm), np.float32)
while len(g.bin) % 4: g.bin.append(0)
j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': data.nbytes})
g.bin.extend(data.tobytes())
j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': len(data), 'type': 'MAT4'})
skin['inverseBindMatrices'] = len(j['accessors']) - 1

# ---- the cape's corners go with the four joints round them ----
jo = g.acc(at['JOINTS_0']); we = g.acc(at['WEIGHTS_0'])
assert len(joints) - 1 <= np.iinfo(jo.dtype).max, 'more joints than this model\'s joint numbers can hold'
full = 1.0 if we.dtype.kind == 'f' else float(np.iinfo(we.dtype).max)
place = {int(grid[k, i]): (k, i) for k in range(ROWS) for i in range(ACROSS)}
moved = 0
for v in np.nonzero(np.isin(weld, cv))[0]:
    k, i = place[int(weld[v])]
    l = min(int(np.searchsorted(rows, k, side='right')) - 1, LINKS - 1)
    c = min(int(np.searchsorted(cols, i, side='right')) - 1, CHAINS - 2)
    a = (k - rows[l]) / (rows[l + 1] - rows[l]); b = (i - cols[c]) / (cols[c + 1] - cols[c])
    w = np.array([(1 - a) * (1 - b), a * (1 - b), (1 - a) * b, a * b])
    ids = np.array([jid[c, l], jid[c, l + 1], jid[c + 1, l], jid[c + 1, l + 1]])
    if full > 1:
        w = np.round(w * full); w[w.argmax()] += full - w.sum()
    jo[v] = np.where(w > 0, ids, 0)[:jo.shape[1]]; we[v] = w[:we.shape[1]]
    moved += 1
g.put(at['JOINTS_0'], jo); g.put(at['WEIGHTS_0'], we)
scene.setdefault('extras', {})['cape'] = {
    'anchor': nodes[up].get('name', ''), 'chains': names,
    'legs': [[nodes[J(f'{b}_{s}')].get('name', '') for b in ('thigh', 'calf', 'foot')] for s in ('l', 'r')]}
g.save(dst)
length = float(np.linalg.norm(np.diff(wpos[grid[rows, cols[CHAINS // 2]]], axis=0), axis=1).sum())
print(f'cape: {ROWS} rows of {ACROSS}; {CHAINS} chains of {LINKS} links under a fixed top row ({CHAINS * (LINKS + 1)} joints, {len(joints)} in all), '
      f'hung from {nodes[up].get("name", "")}; {moved} corners moved onto them; {length * 100:.0f} cm down its middle')
print('wrote', dst)
