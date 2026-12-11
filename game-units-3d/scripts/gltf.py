"""Reading a glTF skeleton and writing a skinned glb, with nothing but numpy.

The unit bodies are built as plain arrays (kit.py) and written here onto the base body's own
joints, so the skeleton that leaves is the skeleton that came in: same names, same order, same
local axes. That is what lets a shared animation library play on every unit later.
"""
import json
import os
import struct
from urllib.parse import unquote

import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Src:
    """A glTF file read whole: a .glb, or a .gltf with its .bin beside it."""

    def __init__(self, path):
        if path.lower().endswith('.glb'):
            b = open(path, 'rb').read()
            jl = struct.unpack('<I', b[12:16])[0]
            self.json = json.loads(b[20:20 + jl])
            o = 20 + jl
            bl = struct.unpack('<I', b[o:o + 4])[0]
            self.bins = [b[o + 8:o + 8 + bl]]
        else:
            self.json = json.load(open(path))
            d = os.path.dirname(path)
            self.bins = [open(os.path.join(d, unquote(bf['uri'])), 'rb').read() for bf in self.json['buffers']]

    def acc(self, i):
        a = self.json['accessors'][i]
        v = self.json['bufferViews'][a['bufferView']]
        buf = self.bins[v.get('buffer', 0)]
        dt = np.dtype(CT[a['componentType']])
        n = NC[a['type']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = v.get('byteStride', 0)
        if stride and stride != dt.itemsize * n:
            raw = np.frombuffer(buf, np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)[:, :dt.itemsize * n]
            return np.ascontiguousarray(raw).view(dt).reshape(a['count'], n)
        return np.frombuffer(buf, dt, count=a['count'] * n, offset=off).reshape(a['count'], n).copy()

    def image_bytes(self, i):
        im = self.json['images'][i]
        v = self.json['bufferViews'][im['bufferView']]
        o = v.get('byteOffset', 0)
        return bytes(self.bins[v.get('buffer', 0)][o:o + v['byteLength']])


# ---------------------------------------------------------------- transforms
def quat_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def mat_quat(m):
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = np.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = [s / 4, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
    elif m[1, 1] > m[2, 2]:
        s = np.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = [(m[0, 1] + m[1, 0]) / s, s / 4, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
    else:
        s = np.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, s / 4, (m[1, 0] - m[0, 1]) / s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def node_matrix(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    m = np.eye(4)
    m[:3, :3] = quat_mat(n.get('rotation', [0, 0, 0, 1])) * np.array(n.get('scale', [1, 1, 1]), float)[None, :]
    m[:3, 3] = n.get('translation', [0, 0, 0])
    return m


def axis_rot(axis, deg, pivot=(0, 0, 0)):
    """4x4: a turn of `deg` about `axis` through `pivot`."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    t = np.radians(deg)
    c, s = np.cos(t), np.sin(t)
    x, y, z = a
    r = np.array([
        [c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
        [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
        [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)],
    ])
    m = np.eye(4)
    m[:3, :3] = r
    p = np.asarray(pivot, float)
    m[:3, 3] = p - r @ p
    return m


# ---------------------------------------------------------------- skeleton
class Skeleton:
    """Joints in the skin's own order: names, parents, rest transforms."""

    def __init__(self, names, parents, local, pre=None, top='Armature'):
        self.names = list(names)
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parents = list(parents)
        self.local = np.array(local, float)
        self.pre = np.eye(4) if pre is None else pre
        self.top = top
        self.world = np.zeros_like(self.local)
        for i, p in enumerate(self.parents):           # (parents come before their children in a skin)
            assert p < i, 'a joint is listed before its parent'
            self.world[i] = (self.pre if p < 0 else self.world[p]) @ self.local[i]

    @classmethod
    def from_src(cls, src, skin=0):
        j = src.json
        nodes = j['nodes']
        joints = j['skins'][skin]['joints']
        parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
        pre = np.eye(4)
        top = 'Armature'
        up = parent.get(joints[0])
        while up is not None:
            pre = node_matrix(nodes[up]) @ pre
            top = nodes[up].get('name', top)
            up = parent.get(up)
        jset = {n: k for k, n in enumerate(joints)}
        sk = cls([nodes[n]['name'] for n in joints], [jset.get(parent.get(n), -1) for n in joints],
                 [node_matrix(nodes[n]) for n in joints], pre, top)
        ibm = src.acc(j['skins'][skin]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        err = max(np.abs(np.linalg.inv(ibm[i]) - sk.world[i]).max() for i in range(len(joints)))
        assert err < 1e-3, f'the file is not saved in its bind pose (off by {err:.4f})'
        return sk

    def at(self, name):
        """Where a joint is, at rest."""
        return self.world[self.idx[name]][:3, 3].copy()

    def subtree(self, i):
        out = [i]
        for k in range(i + 1, len(self.names)):
            if self.parents[k] in out:
                out.append(k)
        return out

    def posed(self, spec):
        """A new skeleton whose REST is this one posed, and each joint's move (n, 4, 4) for carrying
        the skin with it. spec: [(joint, axis, degrees)], turns in world space about the joint, in order."""
        world = self.world.copy()
        delta = np.tile(np.eye(4), (len(self.names), 1, 1))
        for name, axis, deg in spec:
            i = self.idx[name]
            r = axis_rot(axis, deg, world[i][:3, 3])
            for k in self.subtree(i):
                world[k] = r @ world[k]
                delta[k] = r @ delta[k]
        local = [np.linalg.inv(self.pre if p < 0 else world[p]) @ world[i] for i, p in enumerate(self.parents)]
        return Skeleton(self.names, self.parents, local, self.pre, self.top), delta


# ---------------------------------------------------------------- writing
class Out:
    """A glb being written: one buffer, grown as things are added."""

    def __init__(self):
        self.bin = bytearray()
        self.j = {'asset': {'version': '2.0', 'generator': 'game-units-3d'}, 'bufferViews': [], 'accessors': []}

    def view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data)}
        if target:
            v['target'] = target
        self.bin.extend(data)
        self.j['bufferViews'].append(v)
        return len(self.j['bufferViews']) - 1

    def acc(self, arr, ctype, kind, target=None, minmax=False, normalized=False):
        dt = np.dtype(CT[ctype])
        data = np.ascontiguousarray(arr, dt)
        a = {'bufferView': self.view(data.tobytes(), target), 'componentType': ctype, 'count': len(data), 'type': kind}
        if minmax:
            a['min'] = data.reshape(len(data), -1).min(0).tolist()
            a['max'] = data.reshape(len(data), -1).max(0).tolist()
        if normalized:
            a['normalized'] = True
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1

    def save(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        js = json.dumps(self.j, separators=(',', ':')).encode()
        js += b' ' * ((4 - len(js) % 4) % 4)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin)))
            f.write(struct.pack('<II', len(js), 0x4E4F534A))
            f.write(js)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942))
            f.write(bytes(self.bin))


def write_skinned(path, skel, mesh, material, images, name='unit', extras=None):
    """One skinned mesh on `skel`.
    mesh: pos, nor (n,3), uv (n,2), joints (n,4) int, weights (n,4), tri (m,3)
    material: a glTF material dict whose texture indices point into `images`
    images: [(png or jpg or webp bytes, mime type)]"""
    o = Out()
    j = o.j
    n = len(skel.names)
    top = {'name': skel.top, 'children': [i + 1 for i, p in enumerate(skel.parents) if p < 0]}
    if not np.allclose(skel.pre, np.eye(4), atol=1e-7):
        top['matrix'] = skel.pre.T.reshape(-1).tolist()
    nodes = [top]
    for i, nm in enumerate(skel.names):
        m = skel.local[i]
        sc = np.linalg.norm(m[:3, :3], axis=0)
        nd = {'name': nm}
        t = m[:3, 3]
        if np.abs(t).max() > 1e-9:
            nd['translation'] = [float(v) for v in t]
        q = mat_quat(m[:3, :3] / sc[None, :])
        if abs(abs(q[3]) - 1) > 1e-9:
            nd['rotation'] = [float(v) for v in q]
        if np.abs(sc - 1).max() > 1e-6:
            nd['scale'] = [float(v) for v in sc]
        kids = [k + 1 for k, p in enumerate(skel.parents) if p == i]
        if kids:
            nd['children'] = kids
        nodes.append(nd)
    ibm = np.array([np.linalg.inv(w) for w in skel.world]).transpose(0, 2, 1).reshape(n, 16)
    j['skins'] = [{'joints': list(range(1, n + 1)), 'inverseBindMatrices': o.acc(ibm, 5126, 'MAT4'), 'skeleton': 1}]
    w = np.asarray(mesh['weights'], float)
    w = w / np.maximum(w.sum(1, keepdims=True), 1e-12)
    prim = {'attributes': {
        'POSITION': o.acc(mesh['pos'], 5126, 'VEC3', 34962, True),
        'NORMAL': o.acc(mesh['nor'], 5126, 'VEC3', 34962),
        'TEXCOORD_0': o.acc(mesh['uv'], 5126, 'VEC2', 34962),
        'JOINTS_0': o.acc(mesh['joints'], 5123, 'VEC4', 34962),
        'WEIGHTS_0': o.acc(w, 5126, 'VEC4', 34962),
    }, 'indices': o.acc(np.asarray(mesh['tri']).reshape(-1), 5125, 'SCALAR', 34963), 'material': 0}
    j['meshes'] = [{'name': name, 'primitives': [prim]}]
    nodes.append({'name': name, 'mesh': 0, 'skin': 0})
    j['nodes'] = nodes
    j['scenes'] = [{'name': name, 'nodes': [0, len(nodes) - 1]}]
    if extras:
        j['scenes'][0]['extras'] = extras
    j['scene'] = 0
    j['materials'] = [material]
    j['samplers'] = [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}]
    j['images'] = [{'bufferView': o.view(data), 'mimeType': mime} for data, mime in images]
    j['textures'] = [{'source': i, 'sampler': 0} for i in range(len(images))]
    o.save(path)
