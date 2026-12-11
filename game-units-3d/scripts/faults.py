"""py faults.py <plain.glb>... [--all] [--picture <out.png>]

Two faults of shape that no painting shows and no flat view of the front gives away, looked for
in a plain build (kit.py's Unit.save: the glb, with its _parts.npz and .json beside it):

  see-through   a surface seen from its back. The game draws only the front of a surface, so a
                sheet of cloth with no inside (a hood, a flap) is not there from behind and the sky
                shows through it. The body is looked at from 26 sides (and the painter's own
                pictures draw both sides, so the sheets never show this).
  floating      a piece that touches nothing: the nearest it comes to any other piece is a gap.
                A box "stood on" a curved plate can touch it nowhere.

It prints each piece at fault with how bad (the most of it seen from behind, in cm2, and from
where; the gap in mm), and ends `no faults` or `FAULTS`. --all lists every piece measured.
--picture saves what was seen from the worst side of each fault (backs in red).
The body is looked at as built (at rest): a fault that only a pose opens is not found here.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

import gltf

PX = 240                # pixels a metre the body is looked at in
SEEN_CM2 = 25.0         # a piece is see-through when this much of what is seen of it, from some side, is its back
                        # (the sniper's unlined hood showed 121; a sliver between a strip's two faces, seen edge on, up to 15)
SEEN_SHARE = 0.15       # ... and that is at least this share of all that is seen of it from there
GAP_MM = 5.0            # a piece floats when it comes no nearer than this to anything else (a loose strip of scrim hangs 3 to 4 off)
STEP = 0.006            # how closely surfaces are sampled for the gap (m)
TOUCH = 0.005           # a point of a piece lies against another piece when it is this near one of its points (m)


def load(path):
    src = gltf.Src(path)
    prim = [p for m in src.json['meshes'] for p in m['primitives']][0]
    pos = src.acc(prim['attributes']['POSITION']).astype(float)
    tri = src.acc(prim['indices']).reshape(-1, 3).astype(int)
    stem = os.path.splitext(path)[0]
    parts = np.load(stem + '_parts.npz')
    assert 'piece' in parts.files, f'{stem}_parts.npz names no pieces: build the body again (kit.py writes them now)'
    names = json.load(open(stem + '.json'))['pieces']
    return pos, tri, parts['piece'].astype(int), names


def raster(P, Z, W, H):
    """Triangles in pixels (T,3,2) with depths (T,3): the nearest triangle at each pixel (-1: none)."""
    out = -np.ones((H, W), np.int32)
    zb = np.full((H, W), np.inf)
    x0 = np.clip(np.floor(P[..., 0].min(1)).astype(int), 0, W - 1)
    x1 = np.clip(np.ceil(P[..., 0].max(1)).astype(int), 0, W - 1)
    y0 = np.clip(np.floor(P[..., 1].min(1)).astype(int), 0, H - 1)
    y1 = np.clip(np.ceil(P[..., 1].max(1)).astype(int), 0, H - 1)
    for t in range(len(P)):
        a, b, c = P[t]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12:
            continue
        X, Y = np.meshgrid(np.arange(x0[t], x1[t] + 1) + 0.5, np.arange(y0[t], y1[t] + 1) + 0.5)
        w1 = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / d
        w2 = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / d
        w0 = 1 - w1 - w2
        z = w0 * Z[t, 0] + w1 * Z[t, 1] + w2 * Z[t, 2]
        sl = (slice(y0[t], y1[t] + 1), slice(x0[t], x1[t] + 1))
        upd = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (z < zb[sl])
        zb[sl][upd] = z[upd]
        out[sl][upd] = t
    return out


def sides():
    """26 ways to look at a body: eight round it at three heights, and from straight above and below."""
    out = []
    for el in (-35, 0, 35):
        for az in range(0, 360, 45):
            a, e = math.radians(az), math.radians(el)
            out.append((f'{az} round, {el:+d} up', -np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)])))
    return out + [('above', np.array([1e-3, -1.0, 0.0])), ('below', np.array([1e-3, 1.0, 0.0]))]


def see_through(pos, tri, piece, n):
    """→ per piece: the most of it seen from behind (cm2), the share that was of what was seen of it, the side, and that side's picture."""
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    mid = (pos.min(0) + pos.max(0)) / 2
    R = np.linalg.norm(pos - mid, axis=1).max()
    W = H = int(math.ceil(2 * R * PX)) + 4
    worst = np.zeros(n)
    share = np.zeros(n)
    where = [''] * n
    views = {}
    for name, fwd in sides():
        fwd = fwd / np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 1, 0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        d = pos - mid
        P = np.stack([W / 2 + (d @ right) * PX, H / 2 - (d @ up) * PX], -1)[tri]
        back = fn @ fwd > 1e-6                                   # facing away from the eye
        # (two faces back to back at one depth: the front one wins)
        Z = (d @ fwd)[tri] + 0.0015 * back[:, None]
        img = raster(P, Z, W, H)
        hit = img >= 0
        t = img[hit]
        seen = np.bincount(piece[t], minlength=n)
        behind = np.bincount(piece[t][back[t]], minlength=n)
        cm2 = behind / PX ** 2 * 1e4
        better = cm2 > worst
        for i in np.flatnonzero(better):
            worst[i], share[i], where[i] = cm2[i], behind[i] / max(seen[i], 1), name
        views[name] = (img, back)
    return worst, share, where, views


def samples(pos, tri):
    """Points over every triangle, no more than STEP apart: (points, the triangle each is on)."""
    pts, own = [], []
    a, b, c = (pos[tri[:, k]] for k in range(3))
    longest = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
    cuts = np.maximum(1, np.ceil(longest / STEP).astype(int))
    for k in np.unique(cuts):
        s = np.flatnonzero(cuts == k)
        ij = [(i, j) for i in range(k + 1) for j in range(k + 1 - i)]
        for i, j in ij:
            u, v = i / k, j / k
            pts.append(a[s] * (1 - u - v) + b[s] * u + c[s] * v)
            own.append(s)
    return np.concatenate(pts), np.concatenate(own)


def to_triangle(p, a, b, c):
    """How far each point p is from its triangle a b c (all (n, 3))."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = (ab * ap).sum(1), (ac * ap).sum(1)
    bp = p - b
    d3, d4 = (ab * bp).sum(1), (ac * bp).sum(1)
    cp = p - c
    d5, d6 = (ab * cp).sum(1), (ac * cp).sum(1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = np.maximum(va + vb + vc, 1e-30)
    v, w = vb / den, vc / den
    q = a + ab * v[:, None] + ac * w[:, None]                    # inside the face
    def edge(m, o, e, t):
        nonlocal q
        t = np.clip(t, 0, 1)
        q = np.where(m[:, None], o + e * t[:, None], q)
    edge((vc <= 0) & (d1 >= 0) & (d3 <= 0), a, ab, d1 / np.maximum(d1 - d3, 1e-30))
    edge((vb <= 0) & (d2 >= 0) & (d6 <= 0), a, ac, d2 / np.maximum(d2 - d6, 1e-30))
    edge((va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), b, c - b, (d4 - d3) / np.maximum((d4 - d3) + (d5 - d6), 1e-30))
    for m, o in (((d1 <= 0) & (d2 <= 0), a), ((d3 >= 0) & (d4 <= d3), b), ((d6 >= 0) & (d5 <= d6), c)):
        q = np.where(m[:, None], o, q)
    return np.linalg.norm(p - q, axis=1)


def gaps(pos, tri, piece, n):
    """→ per piece: the nearest it comes to any other piece (mm; inf: nothing within REACH), and the share
    of its surface that lies against another piece (within TOUCH of it)."""
    REACH = 0.06
    pts, own = samples(pos, tri)
    lab = piece[own]
    gap = np.full(n, np.inf)
    touch = np.zeros(n)
    A, B, C = (pos[tri[:, k]] for k in range(3))
    order = np.argsort(lab, kind='stable')
    start = np.searchsorted(lab[order], np.arange(n + 1))
    for i in range(n):
        mine = order[start[i]:start[i + 1]]
        if not len(mine):
            continue
        lo, hi = pts[mine].min(0) - REACH, pts[mine].max(0) + REACH
        cand = np.flatnonzero((lab != i) & (pts >= lo).all(1) & (pts <= hi).all(1))       # the others' points about it
        if not len(cand):
            continue
        dist, idx = cKDTree(pts[cand]).query(pts[mine], distance_upper_bound=REACH)
        ok = np.isfinite(dist)
        if not ok.any():
            continue
        touch[i] = float((dist < TOUCH).mean())
        p, o, dist = mine[ok], cand[idx[ok]], dist[ok]
        near = np.argsort(dist)[:80]
        p, o = p[near], o[near]
        # the closest pairs measured exactly: its point to the other's triangle, the other's point to its triangle
        d1 = to_triangle(pts[p], A[own[o]], B[own[o]], C[own[o]])
        d2 = to_triangle(pts[o], A[own[p]], B[own[p]], C[own[p]])
        gap[i] = min(d1.min(), d2.min()) * 1000
    return gap, touch


def picture(path, shots):
    """shots: [(title, the picture seen, which triangles are backs, the piece's own triangles)]."""
    tiles = []
    for _title, img, back, mine in shots:
        hit = img >= 0
        rgb = np.full(img.shape + (3,), 244, np.uint8)
        rgb[hit] = (150, 152, 158)
        own = hit & mine[np.maximum(img, 0)]
        rgb[own] = (70, 110, 190)
        rgb[hit & back[np.maximum(img, 0)]] = (235, 40, 40)
        ys, xs = np.nonzero(own)
        if len(ys):                                              # closed in on the piece: a square about it
            cy, cx = (ys.min() + ys.max()) // 2, (xs.min() + xs.max()) // 2
            r = max(ys.max() - ys.min(), xs.max() - xs.min()) // 2 + 30
            pad = np.full((img.shape[0] + 2 * r, img.shape[1] + 2 * r, 3), 244, np.uint8)
            pad[r:-r, r:-r] = rgb
            rgb = pad[cy:cy + 2 * r, cx:cx + 2 * r]
        tiles.append(Image.fromarray(rgb).resize((360, 360), Image.NEAREST))
    if not tiles:
        return
    sheet = Image.new('RGB', (360 * len(tiles), 360), 'white')
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * 360, 0))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path)


def check(path, everything=False):
    pos, tri, piece, names = load(path)
    n = len(names)
    worst, share, where, views = see_through(pos, tri, piece, n)
    gap, touch = gaps(pos, tri, piece, n)
    unit = os.path.splitext(os.path.basename(path))[0]
    bad, shots = [], []
    for i in range(n):
        through = worst[i] >= SEEN_CM2 and share[i] >= SEEN_SHARE
        floats = gap[i] > GAP_MM
        if through:
            bad.append(f'  see-through  {names[i]:22s} {worst[i]:6.1f} cm2 of its back seen ({share[i] * 100:.0f}% of what shows of it) from {where[i]}')
            shots.append((names[i], *views[where[i]], piece == i))
        if floats:
            bad.append(f'  floating     {names[i]:22s} ' + (f'{gap[i]:6.1f} mm from anything' if np.isfinite(gap[i]) else 'more than 60 mm from anything'))
        elif everything and not through:
            print(f'  ok           {names[i]:22s} back seen {worst[i]:5.1f} cm2 ({share[i] * 100:3.0f}%), gap {gap[i]:4.1f} mm, {touch[i] * 100:4.1f}% of it against another piece')
    print(f'{unit}: {len(tri)} triangles, {n} pieces: ' + ('nothing wrong' if not bad else f'{len(bad)} at fault'))
    for line in bad:
        print(line)
    return bad, shots


if __name__ == '__main__':
    a = sys.argv[1:]
    out = a[a.index('--picture') + 1] if '--picture' in a else None
    names = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--picture')]
    if not names:
        sys.exit('usage: faults.py <plain.glb>... [--all] [--picture <out.png>]')
    faults, shots = 0, []
    for x in names:
        bad, s = check(x, '--all' in a)
        faults += len(bad)
        shots += s
    if out:
        picture(out, shots)
    print('no faults' if not faults else 'FAULTS')
    sys.exit(1 if faults else 0)
