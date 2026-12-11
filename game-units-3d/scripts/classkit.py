"""Another class on a body that is already painted: only its kit is painted, the body keeps its paint.

  py classkit.py sheet  <class plain.glb> <regular plain.glb> <regular painted.glb> <stem>
        the kit seen from four sides on the painted body: <stem>.png for the painter to paint over, <stem>.json the views,
        <stem>_mask.png where the kit is. <regular painted.glb> is the regular's out.glb (the wrap's own, not the finished file)
  py classkit.py hide   <class plain.glb> <out.glb>       the arm joints' names hidden (or `show`: put back). The wrap keeps the side views'
        paint off whatever hangs on an arm: right for an arm, wrong for a screen strapped to one or a mantle over both
  py classkit.py join   <class plain.glb> <regular plain.glb> <regular painted.glb> <wrapped.glb> <out.glb>
        the wrapped kit's paint, with the regular's put back on every spot of the body

The class's plain build must be the regular's pieces, in the same places, followed by the kit's pieces (both from one script). Every
triangle of the body is found again on the painted regular by its middle, and takes its colour spot for spot. So the classes match
for certain, and one painting a class is enough. class.sh runs it all.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

import gltf
from lod import raster

SIDES = [('front', (0, 0, -1)), ('left', (-1, 0, 0)), ('back', (0, 0, 1)), ('right', (1, 0, 0))]


def plain_mesh(path):
    """A plain build: corners, triangles, places in its swatch picture, that picture, each triangle's piece number, the pieces' names."""
    A = gltf.Src(path)
    pr = A.json['meshes'][0]['primitives'][0]
    stem = os.path.splitext(path)[0]
    a = pr['attributes']
    pic = np.asarray(Image.open(io.BytesIO(A.image_bytes(0))).convert('RGB'), float) / 255
    return (A.acc(a['POSITION']).astype(float), A.acc(pr['indices']).reshape(-1, 3).astype(int), A.acc(a['TEXCOORD_0']).astype(float), pic,
            np.load(stem + '_parts.npz')['piece'].astype(int), json.load(open(stem + '.json'))['pieces'])


class Painted:
    """A painted model asked for its colour at a spot of one of the plain build's triangles."""

    def __init__(self, path):
        B = gltf.Src(path)
        pr = B.json['meshes'][0]['primitives'][0]
        self.pos, self.uv = B.acc(pr['attributes']['POSITION']).astype(float), B.acc(pr['attributes']['TEXCOORD_0']).astype(float)
        self.tri = B.acc(pr['indices']).reshape(-1, 3).astype(int)
        t = B.json['materials'][0]['pbrMetallicRoughness']['baseColorTexture']['index']
        self.image = B.json['textures'][t]['source']
        self.pic = np.asarray(Image.open(io.BytesIO(B.image_bytes(self.image))).convert('RGB'), float) / 255
        self.tree = cKDTree(self.pos[self.tri].mean(1))
        self.src = B

    def find(self, centres):
        d, k = self.tree.query(centres)
        return np.where(d < 1e-3, k, -1)

    def at(self, k, p):
        """k: its triangle, p: the spot, (n,) and (n,3) -> colours."""
        a, b, c = (self.pos[self.tri[k, i]] for i in range(3))
        v0, v1, v2 = b - a, c - a, p - a
        d00, d01, d11, d20, d21 = ((x * y).sum(1) for x, y in ((v0, v0), (v0, v1), (v1, v1), (v2, v0), (v2, v1)))
        den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
        v, w = np.clip((d11 * d20 - d01 * d21) / den, 0, 1), np.clip((d00 * d21 - d01 * d20) / den, 0, 1)
        uv = self.uv[self.tri[k, 0]] * (1 - v - w)[:, None] + self.uv[self.tri[k, 1]] * v[:, None] + self.uv[self.tri[k, 2]] * w[:, None]
        H, W = self.pic.shape[:2]
        return np.stack([ndimage.map_coordinates(self.pic[..., q], [uv[:, 1] * H - 0.5, uv[:, 0] * W - 0.5], order=1, mode='nearest') for q in range(3)], 1)


def body_of(plain, regular):
    """How many of the class's pieces are the regular's, and a check that they are."""
    pos, tri, uv, pic, piece, names = plain_mesh(plain)
    rpos, rtri, _, _, rpiece, rnames = plain_mesh(regular)
    if names[:len(rnames)] != rnames:
        k = next(i for i, (a, b) in enumerate(zip(names + ['(none)'], rnames)) if a != b)
        sys.exit(f'the class must start with the regular\'s own pieces, in the same order: piece {k} is "{names[k] if k < len(names) else "(none)"}", the regular\'s is "{rnames[k]}"')
    if len(names) == len(rnames):
        sys.exit('this class has no pieces beyond the regular\'s: there is no kit to paint')
    d, _ = cKDTree(rpos[rtri].mean(1)).query(pos[tri[piece < len(rnames)]].mean(1))
    if (d > 1e-3).mean() > 0.02:
        sys.exit(f'{(d > 1e-3).mean() * 100:.0f}% of the body is not where the regular\'s is: kit changes nothing of the body')
    return len(rnames), pos, tri, uv, pic, piece, names


def sheet(plain, regular, painted, stem):
    body, pos, tri, uv, pic, piece, names = body_of(plain, regular)
    kit = pos[tri[piece >= body]].reshape(-1, 3)
    lo, hi = kit.min(0), kit.max(0)
    mid, size = (lo + hi) / 2, (hi - lo) + 0.10                              # (a hand's breadth of the body round it)
    wide = max(size[0], size[2])
    s, W, H = max((min(W / 2 / wide, H / 2 / size[1]), W, H) for W, H in ((1024, 1024), (1536, 1024), (1024, 1536)))
    w, h = W // 2, H // 2
    views = [{'name': n, 'fwd': list(map(float, f)), 'center': mid.tolist(), 's': float(s), 'cell': [(i % 2) * w, (i // 2) * h, w, h]} for i, (n, f) in enumerate(SIDES)]
    json.dump({'W': W, 'H': H, 'views': views, 'body': body}, open(stem + '.json', 'w'))      # (body: how many of the pieces are the regular's)
    P = Painted(painted)
    k = P.find(pos[tri].mean(1))
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    flat = pic[np.minimum((uv[tri].mean(1)[:, 1] * pic.shape[0]).astype(int), pic.shape[0] - 1), np.minimum((uv[tri].mean(1)[:, 0] * pic.shape[1]).astype(int), pic.shape[1] - 1)]
    SS = 2
    im, mask = np.ones((H * SS, W * SS, 3)), np.zeros((H, W), bool)
    for v in views:
        x0, y0, vw, vh = v['cell']
        fwd = np.array(v['fwd'])
        right = np.cross(fwd, (0, 1.0, 0))
        d = pos - mid
        t, b, _ = raster(np.stack([vw * SS / 2 + d @ right * s * SS, vh * SS / 2 - d[:, 1] * s * SS], -1)[tri], (d @ fwd)[tri], vw * SS, vh * SS)
        hit = t >= 0
        tt = np.maximum(t, 0)
        where = (pos[tri[tt]] * b[..., None]).sum(2)
        col = np.ones(t.shape + (3,))
        on_body = hit & (piece[tt] < body) & (k[tt] >= 0)
        col[on_body] = P.at(k[t[on_body]], where[on_body])
        on_kit = hit & ~on_body
        shade = 0.80 + 0.20 * np.abs(fn[t[on_kit]] @ -fwd) + 0.05 * fn[t[on_kit]][:, 1]
        col[on_kit] = np.clip(flat[t[on_kit]] * shade[:, None], 0, 1)
        ids = np.where(hit, piece[tt], -1)                                   # (a thin dark line where one part meets another, so its own shape is seen)
        col[(ndimage.maximum_filter(ids, 3) != ndimage.minimum_filter(ids, 3)) & on_kit] *= 0.45
        im[y0 * SS:(y0 + vh) * SS, x0 * SS:(x0 + vw) * SS] = col
        mask[y0:y0 + vh, x0:x0 + vw] = on_kit[::SS, ::SS]
    Image.fromarray((im * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS).save(stem + '.png')
    Image.fromarray((mask * 255).astype(np.uint8)).save(stem + '_mask.png')
    print(f'{stem}.png: {W} x {H}, {s:.0f} px/m, the kit\'s {len(names) - body} pieces: ' + ', '.join(dict.fromkeys(names[body:])))


def join(plain, regular, painted, wrapped, out):
    body, pos, tri, uv, pic, piece, names = body_of(plain, regular)
    K, P = Painted(wrapped), Painted(painted)
    size = K.pic.shape[0]
    _, m = cKDTree(pos[tri].mean(1)).query(K.pos[K.tri].mean(1))
    t, b, _ = raster((K.uv * size)[K.tri], np.zeros((len(K.tri), 3)), size, size)
    tt = np.maximum(t, 0)
    where = (K.pos[K.tri[tt]] * b[..., None]).sum(2)
    find = P.find(K.pos[K.tri].mean(1))
    on = (t >= 0) & (piece[m][tt] < body) & (find[tt] >= 0)
    a = K.pic.copy()
    a[on] = P.at(find[t[on]], where[on])
    far, (iy, ix) = ndimage.distance_transform_edt(t < 0, return_indices=True)
    g = (t < 0) & (far < 10)                                                 # (the gutters take their islands' colour)
    a[g] = a[iy, ix][g]
    buf = io.BytesIO()
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8)).save(buf, 'PNG')
    o = gltf.Out()
    o.j, o.bin = K.src.json, bytearray(K.src.bins[0])
    o.j['images'][K.image].update(bufferView=o.view(buf.getvalue()), mimeType='image/png')
    o.save(out)
    print(f'{out}: {on.sum() / max((t >= 0).sum(), 1) * 100:.0f}% of the surface keeps the regular\'s paint')


def rename(src, dst, off):
    B = gltf.Src(src)
    for n in B.json['nodes']:
        k = n.get('name', '')
        if off and k.lower().startswith(('upperarm', 'lowerarm', 'hand_')):
            n['name'] = 'kit__' + k
        elif not off and k.startswith('kit__'):
            n['name'] = k[5:]
    o = gltf.Out()
    o.j, o.bin = B.json, bytearray(B.bins[0])
    o.save(dst)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 5 and a[0] == 'sheet':
        sheet(*a[1:])
    elif len(a) == 6 and a[0] == 'join':
        join(*a[1:])
    elif len(a) == 3 and a[0] in ('hide', 'show'):
        rename(a[1], a[2], a[0] == 'hide')
    else:
        sys.exit(__doc__)
