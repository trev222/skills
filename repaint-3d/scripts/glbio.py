# Small glb reader/writer: positions, normals, uvs, triangles, base-colour image; swap the image.
import json, struct, io
import numpy as np
from PIL import Image
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
class Glb:
    def __init__(self, path):
        b = open(path, 'rb').read()
        jl = struct.unpack('<I', b[12:16])[0]
        self.json = json.loads(b[20:20 + jl])
        o = 20 + jl
        bl = struct.unpack('<I', b[o:o + 4])[0]
        self.bin = bytearray(b[o + 8:o + 8 + bl])
    def acc(self, i):
        a = self.json['accessors'][i]; v = self.json['bufferViews'][a['bufferView']]
        dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0); stride = v.get('byteStride', 0)
        if stride and stride != dt.itemsize * n:
            raw = np.frombuffer(self.bin, np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)[:, :dt.itemsize * n]
            return np.ascontiguousarray(raw).view(dt).reshape(a['count'], n)
        return np.frombuffer(self.bin, dt, count=a['count'] * n, offset=off).reshape(a['count'], n).copy()
    def put(self, i, arr):
        """Overwrite an accessor's values in place (same count and type)."""
        a = self.json['accessors'][i]; v = self.json['bufferViews'][a['bufferView']]
        dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]
        assert not v.get('byteStride') or v['byteStride'] == dt.itemsize * n, 'interleaved buffer'
        off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        data = np.ascontiguousarray(arr, dt).reshape(a['count'], n)
        self.bin[off:off + data.nbytes] = data.tobytes()
        if 'min' in a:
            a['min'] = data.min(0).tolist(); a['max'] = data.max(0).tolist()
    def set_prim(self, prim, attrs, tri):
        """New corners and triangles for a primitive: attrs name -> array (types as the old ones)."""
        j = self.json
        def add(arr, proto, target, minmax=False):
            while len(self.bin) % 4: self.bin.append(0)
            dt = np.dtype(CT[proto['componentType']])
            data = np.ascontiguousarray(arr, dt)
            bv = {'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': data.nbytes, 'target': target}
            j['bufferViews'].append(bv); self.bin.extend(data.tobytes())
            a = {k: v for k, v in proto.items() if k in ('componentType', 'type', 'normalized')}
            a.update(bufferView=len(j['bufferViews']) - 1, count=len(arr))
            if minmax: a.update(min=data.min(0).tolist(), max=data.max(0).tolist())
            j['accessors'].append(a)
            return len(j['accessors']) - 1
        prim['attributes'] = {n: add(v, j['accessors'][prim['attributes'][n]], 34962, n == 'POSITION') for n, v in attrs.items()}
        prim['indices'] = add(np.asarray(tri).reshape(-1, 1), dict(componentType=5125, type='SCALAR'), 34963)

    def prims(self):
        out = []
        for m in self.json['meshes']:
            for p in m['primitives']:
                at = p['attributes']
                out.append(dict(pos=self.acc(at['POSITION']).astype(np.float64), nor=self.acc(at['NORMAL']).astype(np.float64),
                                uv=self.acc(at['TEXCOORD_0']).astype(np.float64), tri=self.acc(p['indices']).reshape(-1, 3).astype(np.int64),
                                mat=p.get('material', 0), prim=p))
        return out
    def image(self, i=0):
        im = self.json['images'][i]; v = self.json['bufferViews'][im['bufferView']]
        o = v.get('byteOffset', 0)
        return Image.open(io.BytesIO(bytes(self.bin[o:o + v['byteLength']])))
    def set_image(self, i, pil):
        buf = io.BytesIO(); pil.save(buf, 'PNG', optimize=True); data = buf.getvalue()
        while len(self.bin) % 4: self.bin.append(0)
        self.json['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data)})
        self.bin.extend(data)
        self.json['images'][i]['bufferView'] = len(self.json['bufferViews']) - 1
        self.json['images'][i]['mimeType'] = 'image/png'
    def compact(self):
        """Drops accessors nothing uses and bytes nothing points at: replaced pictures and old corners
        stay in the file otherwise, and a model that has been through a few steps is twice its size."""
        j = self.json
        refs = []                                              # (holder, key) of everything that names an accessor
        for m in j.get('meshes', []):
            for p in m['primitives']:
                refs += [(p['attributes'], k) for k in p['attributes']]
                if 'indices' in p: refs.append((p, 'indices'))
                for t in p.get('targets', []):
                    refs += [(t, k) for k in t]
        refs += [(s, 'inverseBindMatrices') for s in j.get('skins', []) if 'inverseBindMatrices' in s]
        for an in j.get('animations', []):
            for s in an['samplers']:
                refs += [(s, 'input'), (s, 'output')]
        order = sorted({h[k] for h, k in refs})
        amap = {a: i for i, a in enumerate(order)}
        for h, k in refs:
            h[k] = amap[h[k]]
        j['accessors'] = [j['accessors'][a] for a in order]
        vrefs = [(a, 'bufferView') for a in j['accessors'] if 'bufferView' in a]
        for a in j['accessors']:
            if 'sparse' in a:
                vrefs += [(a['sparse']['indices'], 'bufferView'), (a['sparse']['values'], 'bufferView')]
        vrefs += [(im, 'bufferView') for im in j.get('images', []) if 'bufferView' in im]
        order = sorted({h[k] for h, k in vrefs})
        vmap = {b: i for i, b in enumerate(order)}
        new = bytearray()
        for b in order:
            v = j['bufferViews'][b]; o = v.get('byteOffset', 0)
            while len(new) % 4: new.append(0)
            data = self.bin[o:o + v['byteLength']]
            v['byteOffset'] = len(new); new.extend(data)
        for h, k in vrefs:
            h[k] = vmap[h[k]]
        j['bufferViews'] = [j['bufferViews'][b] for b in order]
        self.bin = new

    def mend_normals(self):
        """Gives a direction to every corner whose normal has none (no length, or not a number); how many.
        Such a corner is drawn as not-a-number, and in a game that blurs bright pixels (a glow pass) ONE such
        pixel blanks the whole picture for a frame: a black flicker that comes and goes with the camera.
        hair.py leaves a few in most styles, on slivers whose two sides are one face and its reverse, so
        their shared direction adds up to nothing. Each such corner takes the direction of its own faces."""
        j = self.json; fixed = 0
        for m in j.get('meshes', []):
            for p in m['primitives']:
                at = p.get('attributes', {})
                if 'NORMAL' not in at or 'POSITION' not in at or 'indices' not in p or p.get('mode', 4) != 4:
                    continue
                if j['accessors'][at['NORMAL']]['componentType'] != 5126:
                    continue
                N = self.acc(at['NORMAL']).astype(np.float64)
                bad = ~(np.linalg.norm(N, axis=1) > 1e-6) | ~np.isfinite(N).all(1)
                if not bad.any():
                    continue
                P = self.acc(at['POSITION']).astype(np.float64)
                T = self.acc(p['indices']).reshape(-1, 3).astype(np.int64)
                fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
                own = np.zeros_like(P)
                for k in range(3):
                    np.add.at(own, T[:, k], fn)
                L = np.linalg.norm(own, axis=1, keepdims=True)
                N[bad] = np.where(L[bad] > 1e-12, own[bad] / np.maximum(L[bad], 1e-12), [0.0, 1.0, 0.0])
                data = np.ascontiguousarray(N, np.float32)
                while len(self.bin) % 4: self.bin.append(0)
                j['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': data.nbytes, 'target': 34962})
                self.bin.extend(data.tobytes())
                j['accessors'].append({'bufferView': len(j['bufferViews']) - 1, 'componentType': 5126, 'count': len(N), 'type': 'VEC3'})
                at['NORMAL'] = len(j['accessors']) - 1
                fixed += int(bad.sum())
        return fixed
    def save(self, path):
        # (not with an extension that points at accessors or bytes in its own way)
        if not any(w in e.lower() for e in self.json.get('extensionsUsed', []) for w in ('draco', 'meshopt', 'instancing')):
            self.mend_normals()                              # (no file leaves with a corner that has no direction)
            self.compact()
        while len(self.bin) % 4: self.bin.append(0)
        self.json['buffers'][0]['byteLength'] = len(self.bin)
        js = json.dumps(self.json, separators=(',', ':')).encode()
        js += b' ' * ((4 - len(js) % 4) % 4)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin)))
            f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942)); f.write(bytes(self.bin))
