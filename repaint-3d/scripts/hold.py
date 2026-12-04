# python hold.py <character.glb> <held.json> <out.glb> [--paint <painted piece.glb>] [--hand l|r] [--scale 1.0]
#
# Gives a rigged character something to carry: a piece made by held.py (a shield, a bow, a staff),
# added to the character's file as a part of its own that goes with one joint.
#   without --paint   the piece in its plain colours, to see how it sits before a painting is spent
#   with --paint      the painted piece (out.glb of prop.sh, or hat-style: prop.py wrap of that json)
# How each kind is carried (the json says which kind it is):
#   shield   strapped to the FOREARM (the left unless --hand r): its middle behind the forearm's
#            middle, its point towards the hand, its face away from the body and a third of the way
#            round to the front. It goes with the forearm, so it hangs right in any animation and
#            needs nothing from the game.
#   bow      in the HAND (the left), upright in front of the body, in a carry pose: the upper arm
#            down, the forearm forward, the hand level with the palm turned in and the fingers closed.
#   staff    in the HAND (the right), the same carry pose, upright with its foot on the ground.
#   quiver   slung on the BACK, leaning so that its mouth stands over one shoulder (the right unless
#            --hand l), outside whatever the wearer has on (a cape, a mantle). It goes with the upper
#            back's joint and needs nothing from the game. Give it after the cape and the shoulder
#            piece, and besides what the hands carry: run hold.py once for each thing.
# A carry pose is not an animation: the file's animations know nothing of it. hold.py works the pose
# out for this skeleton and writes it into the file (scene extras, `hold`), and whatever plays the
# character puts that arm in the pose AFTER its animation, every frame:
#   hold = [{ hand, world: [[bone, [x, y, z, w]], ...], local: { bone: [x, y, z, w], ... } }]
#   world: upper arm, forearm, hand, parent first: the bone's turn in the MODEL's space, so
#          bone.quaternion = inverse(parent's world turn) * model's world turn * this
#   local: the finger joints' own turns (bone.quaternion = this)
# The piece is placed so that it is upright in that pose. Without the pose applied it is still in
# the hand, but tilted as the arm happens to hang.
# --scale: the pieces are built for a figure 1.8 m tall; left out, the piece is sized to this one
# (its height over 1.8, between 0.85 and 1.1).
# The character's own shape, skeleton and paint are untouched.
import json
import sys
import numpy as np
from glbio import Glb

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 3:
    sys.exit('usage: hold.py <character.glb> <held.json> <out.glb> [--paint <painted piece.glb>] [--hand l|r]')
src, held_json, dst = args[:3]
spec = json.load(open(held_json))
assert 'held' in spec, f'{held_json} was not written by held.py (it has no "held" entry)'
how = spec['held']['as']
side = opt.get('hand', 'r' if how in ('staff', 'back') else 'l')
g = Glb(src); j = g.json
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-12)
perp = lambda v, a: unit(np.asarray(v, float) - (np.asarray(v, float) @ a) * a)

# ---- the skeleton at rest: every joint's place and turn in the model's space ----
nodes = j['nodes']
parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def mat_quat(m):
    t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2; q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m))); k, l = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(1 + m[i, i] - m[k, k] - m[l, l]) * 2
        q = [0, 0, 0, (m[l, k] - m[k, l]) / s]; q[i] = s / 4; q[k] = (m[k, i] + m[i, k]) / s; q[l] = (m[l, i] + m[i, l]) / s
    return [round(float(v), 6) for v in unit(q)]


def own(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    m = np.eye(4)
    m[:3, :3] = quat_mat(n.get('rotation', [0, 0, 0, 1])) * np.array(n.get('scale', [1, 1, 1]), float)
    m[:3, 3] = n.get('translation', [0, 0, 0])
    return m


memo = {}


def world(i):
    if i not in memo:
        memo[i] = (world(parent[i]) if i in parent else np.eye(4)) @ own(nodes[i])
    return memo[i]


joints = j['skins'][0]['joints']
names = [nodes[n].get('name', '') for n in joints]
low = [n.lower() for n in names]


def J(name):
    assert name in low, f'no joint named {name}: a carried piece is placed by these names (upperarm, lowerarm, hand, index_01, middle_01, pinky_01, with _l or _r)'
    return joints[low.index(name)]


pos = lambda name: world(J(name))[:3, 3].copy()
def turn(name):
    m = world(J(name))[:3, :3]
    return m / np.linalg.norm(m, axis=0, keepdims=True)


S, E0, W0 = pos(f'upperarm_{side}'), pos(f'lowerarm_{side}'), pos(f'hand_{side}')
tall = float(g.prims()[0]['pos'][:, 1].max() - min(world(n)[1, 3] for n in joints))
SCALE = float(opt['scale']) if 'scale' in opt else float(np.clip(tall / 1.8, 0.85, 1.1))
sx = float(np.sign(S[0])) or 1.0                             # which side of x this arm is on
frame = lambda a, s: np.stack([a, s, np.cross(a, s)], 1)

# ---- where the piece goes ----
hold = None
if how == 'shield':
    joint = low.index(f'lowerarm_{side}')
    a = unit(W0 - E0)                                        # down the forearm
    n = perp([sx * 0.866, 0, 0.5], a)                        # away from the body and a third round to the front, square to the forearm
    R = np.stack([np.cross(-a, n), -a, n], 1)                # the piece's x, y (up: towards the elbow), z (its face)
    t = E0 + a * 0.45 * np.linalg.norm(W0 - E0) + n * 0.075
    place = lambda P: t + (P * SCALE) @ R.T
    spin = lambda N: N @ R.T
elif how == 'back':
    up = parent.get(J(f'upperarm_{side}'))                   # the collar bone's joint, and the upper back's above it
    up = parent.get(up, up) if parent.get(up) in joints else up
    assert up in joints, 'no joint above the upper arm for a slung piece to go with'
    joint = joints.index(up)
    mid = (S + pos(f'upperarm_{"l" if side == "r" else "r"}')) / 2
    lean = np.radians(28.0)
    y = np.array([sx * np.sin(lean), np.cos(lean), 0.0])     # up the piece: its mouth over this shoulder
    z = np.array([0.0, 0.0, -1.0])                           # its outer side: straight back
    R = np.stack([np.cross(y, z), y, z], 1)
    t = mid + np.array([sx * 0.03, -0.10, 0.0]) * SCALE
    # how far back the wearer reaches under it, clothes and all (but not what is already carried)
    mats = j.get('materials', [])
    worn = np.concatenate([p['pos'] for p in g.prims() if not str(mats[p['mat']].get('name', '') if mats else '').startswith('held')])
    rel = worn - t
    under = (np.abs(rel @ y) < 0.24 * SCALE) & (np.abs(rel @ R[:, 0]) < 0.05 * SCALE) & (worn[:, 2] < t[2])
    assert under.any(), 'nothing of the wearer lies under the slung piece'
    # it lies along the back: tipped as the back slopes between its upper and its lower half (a
    # quarter at most), then set a finger clear of whatever comes nearest
    hi, lo = under & (rel @ y > 0), under & (rel @ y <= 0)
    if hi.any() and lo.any():
        slope = float(np.clip((worn[hi, 2].min() - worn[lo, 2].min()) / (0.24 * SCALE), -0.25, 0.25))
        y = unit(y + np.array([0.0, 0.0, slope]))
        z = perp(z, y)
        R = np.stack([np.cross(y, z), y, z], 1)
    t = t + z * (float(((worn[under] - t) @ z).max()) + 0.050 * SCALE)        # (its half depth and the clearance)
    place = lambda P: t + (P * SCALE) @ R.T
    spin = lambda N: N @ R.T
else:
    joint = low.index(f'hand_{side}')
    M0, I0, K0 = pos(f'middle_01_{side}'), pos(f'index_01_{side}'), pos(f'pinky_01_{side}')
    L1, L2 = np.linalg.norm(E0 - S), np.linalg.norm(W0 - E0)
    u = unit([sx * 0.16, -1, 0.12])                          # the upper arm: down, a little out and forward
    f = unit([sx * 0.12, -0.18, 1.0])                        # the forearm: forward, a little down and out
    a1 = unit([f[0], 0, f[2]])                               # the hand: level, so a fist's grip stands upright
    n1 = perp([-sx, 0, 0], a1)                               # the palm: turned in towards the body
    a0 = unit(M0 - W0)                                       # at rest: the way the fingers point,
    k0 = perp(K0 - I0, a0)                                   # the line of the knuckles (index to little finger),
    n0 = (1 if side == 'r' else -1) * np.cross(a0, k0)       # and the way the palm faces
    au, al = unit(E0 - S), unit(W0 - E0)
    Ru = frame(u, perp(f, u)) @ frame(au, perp([0, 0, 1], au)).T          # the elbow bends forward
    Rl = frame(f, perp(n1, f)) @ frame(al, perp(n0, al)).T               # the forearm turns with the palm
    Rh = frame(a1, n1) @ frame(a0, n0).T
    E1 = S + u * L1; W1 = E1 + f * L2
    Qu, Ql, Qh = Ru @ turn(f'upperarm_{side}'), Rl @ turn(f'lowerarm_{side}'), Rh @ turn(f'hand_{side}')
    hold = {'hand': side, 'world': [[names[low.index(f'{b}_{side}')], mat_quat(q)] for b, q in (('upperarm', Qu), ('lowerarm', Ql), ('hand', Qh))], 'local': {}}
    # the fingers closed round the grip: each joint turned towards the palm, about the line of the knuckles
    axis = unit(np.cross(a1, n1))

    def about(ax, deg):
        c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
        return np.eye(3) + s * K + (1 - c) * (K @ K)
    for finger in ('index', 'middle', 'ring', 'pinky'):
        up = Qh
        for k, deg in ((1, 70), (2, 160), (3, 210)):
            name = f'{finger}_0{k}_{side}'
            if name not in low:
                break
            now = about(axis, deg) @ Rh @ turn(name)
            hold['local'][names[low.index(name)]] = mat_quat(up.T @ now)
            up = now
    grip = W1 + a1 * (np.linalg.norm(M0 - W0) - 0.022) + n1 * 0.026        # in the fold of the closed fingers
    if how == 'staff':
        feet = min(float(world(n)[1, 3]) for n in joints)
        grip = np.array([grip[0], feet - 0.015, grip[2]])                   # its foot on the ground, under the fist
    place = lambda P: W0 + (grip + P * SCALE - W1) @ Rh                     # upright in the pose, carried back to the rest pose
    spin = lambda N: N @ Rh

node = next(n for n in nodes if 'skin' in n and 'mesh' in n)
mesh = j['meshes'][node['mesh']]
body = mesh['primitives'][0]
jtype = g.acc(body['attributes']['JOINTS_0']).dtype
wacc = j['accessors'][body['attributes']['WEIGHTS_0']]
wfull = 1.0 if wacc['componentType'] == 5126 else float(np.iinfo(g.acc(body['attributes']['WEIGHTS_0']).dtype).max)


def lin(c):
    c = np.array([(c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def add_part(P, N, UV, tris, material):
    n = len(P)
    jo = np.zeros((n, 4), jtype); jo[:, 0] = joint
    we = np.zeros((n, 4)); we[:, 0] = wfull
    attrs = {'POSITION': place(P), 'NORMAL': spin(N), 'TEXCOORD_0': UV, 'JOINTS_0': jo, 'WEIGHTS_0': we}
    if '_GARMENT' in body['attributes']:
        attrs['_GARMENT'] = np.ones((n, 1))
    prim = {'attributes': {k: body['attributes'][k] for k in attrs}, 'material': material}
    if 'mode' in body:
        prim['mode'] = body['mode']
    g.set_prim(prim, attrs, np.asarray(tris).astype(np.uint32))
    mesh['primitives'].append(prim)


j.setdefault('materials', [])
if 'paint' in opt:
    hg = Glb(opt['paint']); hj = hg.json
    for hp in [p for me in hj['meshes'] for p in me['primitives']]:
        hm = hj['materials'][hp.get('material', 0)]
        pbr = dict(hm.get('pbrMetallicRoughness', {}))
        for key in ('baseColorTexture', 'metallicRoughnessTexture'):
            if key in pbr:
                im = hj['images'][hj['textures'][pbr[key]['index']]['source']]
                v = hj['bufferViews'][im['bufferView']]; o = v.get('byteOffset', 0)
                data = bytes(hg.bin[o:o + v['byteLength']])
                while len(g.bin) % 4: g.bin.append(0)
                j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(data)})
                g.bin.extend(data)
                j.setdefault('images', []).append({'bufferView': len(j['bufferViews']) - 1, 'mimeType': im.get('mimeType', 'image/png')})
                j.setdefault('textures', []).append({'source': len(j['images']) - 1})
                pbr[key] = {'index': len(j['textures']) - 1}
        j['materials'].append({'name': 'held', 'pbrMetallicRoughness': pbr, 'doubleSided': True})
        add_part(hg.acc(hp['attributes']['POSITION']).astype(np.float64), hg.acc(hp['attributes']['NORMAL']).astype(np.float64),
                 hg.acc(hp['attributes']['TEXCOORD_0']), hg.acc(hp['indices']).reshape(-1, 3), len(j['materials']) - 1)
    print(f'painted {spec["held"]["kind"]} from {opt["paint"]}')
else:
    for p in spec['parts']:
        P = np.array(p['pos'], float).reshape(-1, 3)
        j['materials'].append({'name': 'held_' + p['name'], 'doubleSided': True,
                               'pbrMetallicRoughness': {'baseColorFactor': [*lin(p['color']).round(4).tolist(), 1], 'metallicFactor': p['metal'], 'roughnessFactor': p['rough']}})
        add_part(P, np.array(p['nor'], float).reshape(-1, 3), np.zeros((len(P), 2)), np.array(p['idx']).reshape(-1, 3), len(j['materials']) - 1)
    print(f'plain {spec["held"]["kind"]}: {len(spec["parts"])} parts in their plain colours')
if hold:
    scene = j['scenes'][j.get('scene', 0)]
    scene.setdefault('extras', {}).setdefault('hold', [])
    scene['extras']['hold'] = [h for h in scene['extras']['hold'] if h.get('hand') != side] + [hold]
    print(f'carry pose written for the {"right" if side == "r" else "left"} arm: {len(hold["world"])} arm joints, {len(hold["local"])} finger joints')
g.save(dst)
print(f'carried {"on the forearm" if how == "shield" else "on the back" if how == "back" else "in the hand"}, {"right" if side == "r" else "left"} side (joint {names[joint]})')
print('wrote', dst)
