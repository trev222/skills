"""py carry.py <carry folder> <plain.glb> <painted.glb>

Paint kept on pieces that have been moved since they were painted.

A painting fits the shape it was painted on: move a piece (seat a box lower, turn a pouch) and
the wrap lays the paint of whatever used to be there onto it. For a small move there is no need
to paint again: the piece's own paint is in the body as it was, and is carried across here. Run
after the wrap and before finish.py (unit.sh does, when the carry folder is there); the painted
model's colour picture is changed in place.

The carry folder (`carry` in the unit's folder) is the body as it was when painted:
  plain.glb, plain_parts.npz, plain.json   the plain build then (built with kit.py as it now is,
                                           so its pieces are named)
  out.glb                                  the painted model then (the repaint skill's out.glb)
  pieces                                   the pieces to carry, one name a line (the n-th of a
                                           name in one build is the n-th in the other)

For each piece the move from where it was to where it is, is worked out from its own corners (it
must be the same shape, moved and turned only). Every pixel of the new picture on that piece takes
the colour the old picture had at the same place on the piece. Delete the folder when the body is
painted again: the new painting is made on the new shape.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

import gltf


def painted(path):
    src = gltf.Src(path)
    prims = [p for m in src.json['meshes'] for p in m['primitives']]
    assert len(prims) == 1, 'one mesh part expected'
    a = prims[0]['attributes']
    return src, src.acc(a['POSITION']).astype(float), src.acc(a['TEXCOORD_0']).astype(float), src.acc(prims[0]['indices']).reshape(-1, 3).astype(int)


def colour_of(src):
    mat = src.json['materials'][0]
    image = src.json['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
    return image, np.asarray(Image.open(io.BytesIO(src.image_bytes(image))).convert('RGB'), float)


def plain(stem):
    src = gltf.Src(stem + '.glb')
    prim = [p for m in src.json['meshes'] for p in m['primitives']][0]
    pos = src.acc(prim['attributes']['POSITION']).astype(float)
    tri = src.acc(prim['indices']).reshape(-1, 3).astype(int)
    parts = np.load(stem + '_parts.npz')
    assert 'piece' in parts.files, f'{stem}_parts.npz names no pieces: build it again with kit.py as it now is'
    return pos, tri, parts['piece'].astype(int), json.load(open(stem + '.json'))['pieces']


def pieces_of(pos, tri, ppos, ptri, ppiece):
    """Which piece of the plain build each painted triangle is, by where its middle is."""
    dist, match = cKDTree(ppos[ptri].mean(1)).query(pos[tri].mean(1))
    assert dist.max() < 2e-3, 'the painted model is not this plain build'
    return ppiece[match]


def rigid(X, Y):
    """The turn R and shift t that carry points X onto Y (least squares), and the worst miss."""
    cx, cy = X.mean(0), Y.mean(0)
    U, _, Vt = np.linalg.svd((X - cx).T @ (Y - cy))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    t = cy - R @ cx
    return R, t, float(np.linalg.norm(X @ R.T + t - Y, axis=1).max())


def nearest(p, a, b, c):
    """The point of triangle a b c nearest each point p (all (n, 3)), as shares of its corners (n, 3)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(np.abs(den) < 1e-30, 1e-30, den)
    w = np.stack([1 - vb / den - vc / den, vb / den, vc / den], 1)                 # inside the face
    def put(m, vals):
        nonlocal w
        w = np.where(m[:, None], vals, w)
    z = np.zeros(len(p))
    t = np.clip(d1 / np.where(np.abs(d1 - d3) < 1e-30, 1e-30, d1 - d3), 0, 1)
    put((vc <= 0) & (d1 >= 0) & (d3 <= 0), np.stack([1 - t, t, z], 1))
    t = np.clip(d2 / np.where(np.abs(d2 - d6) < 1e-30, 1e-30, d2 - d6), 0, 1)
    put((vb <= 0) & (d2 >= 0) & (d6 <= 0), np.stack([1 - t, z, t], 1))
    e = (d4 - d3) + (d5 - d6)
    t = np.clip((d4 - d3) / np.where(np.abs(e) < 1e-30, 1e-30, e), 0, 1)
    put((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), np.stack([z, 1 - t, t], 1))
    put((d1 <= 0) & (d2 <= 0), np.array([1.0, 0, 0]))
    put((d3 >= 0) & (d4 <= d3), np.array([0, 1.0, 0]))
    put((d6 >= 0) & (d5 <= d6), np.array([0, 0, 1.0]))
    return w


def sample(img, x, y):
    """The picture at pixel places (x, y), between pixels (their middles at +0.5)."""
    H, W = img.shape[:2]
    x = np.clip(x - 0.5, 0, W - 1.001)
    y = np.clip(y - 0.5, 0, H - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    return img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy


def main(folder, plain_path, painted_path):
    wanted = [l.strip() for l in open(os.path.join(folder, 'pieces')) if l.strip() and not l.startswith('#')]
    opos, otri, opiece, onames = plain(os.path.join(folder, 'plain'))
    npos, ntri, npiece, nnames = plain(os.path.splitext(plain_path)[0])
    osrc, oP, oUV, oT = painted(os.path.join(folder, 'out.glb'))
    nsrc, nP, nUV, nT = painted(painted_path)
    _, old = colour_of(osrc)
    image, new = colour_of(nsrc)
    H, W = new.shape[:2]
    owho = pieces_of(oP, oT, opos, otri, opiece)
    nwho = pieces_of(nP, nT, npos, ntri, npiece)

    # which painted triangle each pixel of the new picture is on (0: none)
    ids = Image.new('I', (W, H), 0)
    draw = ImageDraw.Draw(ids)
    uvp = nUV[nT] * [W, H]
    for t in range(len(nT)):
        draw.polygon([tuple(p) for p in uvp[t]], fill=t + 1, outline=t + 1)
    ids = np.array(ids)

    for name in dict.fromkeys(wanted):
        olist = [i for i, n in enumerate(onames) if n == name]
        nlist = [i for i, n in enumerate(nnames) if n == name]
        assert olist and len(olist) == len(nlist), f'{name}: {len(olist)} in the build as it was, {len(nlist)} now'
        for io_, in_ in zip(olist, nlist):
            X, Y = opos[otri[opiece == io_]].reshape(-1, 3), npos[ntri[npiece == in_]].reshape(-1, 3)
            assert X.shape == Y.shape, f'{name} is not the shape it was ({len(X) // 3} triangles then, {len(Y) // 3} now)'
            R, t, miss = rigid(X, Y)
            assert miss < 5e-4, f'{name} has changed shape (a corner {miss * 1000:.1f} mm from where a move alone puts it): it cannot be carried'
            mine = np.flatnonzero(nwho == in_)                   # its painted triangles now
            was = np.flatnonzero(owho == io_)                    # and then
            on = np.isin(ids - 1, mine) & (ids > 0)
            ys, xs = np.nonzero(on)
            tr = ids[ys, xs] - 1
            # where on the piece each pixel is: its shares of its triangle's corners, in the picture
            a, b, c = (uvp[tr, k] for k in range(3))
            p = np.stack([xs + 0.5, ys + 0.5], 1)
            den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
            den = np.where(np.abs(den) < 1e-12, 1e-12, den)
            w1 = ((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / den
            w2 = ((b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[:, 0] - a[:, 0])) / den
            w = np.clip(np.stack([1 - w1 - w2, w1, w2], 1), 0, 1)
            w /= w.sum(1, keepdims=True)
            here = (nP[nT[tr]] * w[..., None]).sum(1)
            then = (here - t) @ R                                # (R's inverse is its transpose)
            # the nearest place on the piece as it was painted, and the picture there
            best = np.full(len(then), np.inf)
            uv = np.zeros((len(then), 2))
            for k in was:
                A, B, C = (np.broadcast_to(oP[oT[k, j]], then.shape) for j in range(3))
                sh = nearest(then, A, B, C)
                q = sh[:, :1] * A + sh[:, 1:2] * B + sh[:, 2:] * C
                d = np.linalg.norm(then - q, axis=1)
                better = d < best
                best[better] = d[better]
                uv[better] = (sh[better, :, None] * oUV[oT[k]]).sum(1)
            new[ys, xs] = sample(old, uv[:, 0] * old.shape[1], uv[:, 1] * old.shape[0])
            # the gutter round its islands (no triangle's pixels) takes the nearest of its colours, so no seam shows
            dist, (iy, ix) = ndimage.distance_transform_edt(~on, return_indices=True)
            rim = (dist > 0) & (dist <= 6) & (ids == 0)
            new[rim] = new[iy[rim], ix[rim]]
            shift = np.linalg.norm(Y.mean(0) - X.mean(0)) * 1000
            print(f'  {name}: moved {shift:.0f} mm, {len(ys)} pixels of paint carried (furthest from where it was painted {best.max() * 1000:.2f} mm)')

    buf = io.BytesIO()
    Image.fromarray(new.round().clip(0, 255).astype(np.uint8)).save(buf, 'PNG')
    o = gltf.Out()
    o.j = nsrc.json
    o.bin = bytearray(nsrc.bins[0])
    o.j['images'][image] = {'bufferView': o.view(buf.getvalue()), 'mimeType': 'image/png'}     # (the old picture's bytes stay in the file, unused: finish.py writes a clean one)
    o.save(painted_path)
    print(f'{painted_path}: paint carried on {len(dict.fromkeys(wanted))} piece name(s)')


if __name__ == '__main__':
    main(*sys.argv[1:4])
