"""What turns a gun's pieces (gunkit.Gun) into the game's file: buried faces dropped, a layout, and every spot's paint
taken from the gun's own picture. No image model. gun.py runs it.

A spot of the gun at (x, y) of the picture, c across it, takes its paint:
  facing sideways          from the picture straight through, both sides alike (the left one mirrored)
  facing up, down, an end  the side's paint folded over that edge: as far down the side as the spot is in from it
  where the picture cannot give it (another piece shows there, its backdrop, a hand: `hide`), or is told 'swatch':
                           from its material's own patch of the picture, mirrored on and on along the piece
Paint is only taken from where the picture shows the SAME piece, so nothing is painted with its neighbour. Then the
light that cannot get in is taken out (ambient occlusion, cast rays), little where the picture was drawn with it already.
Lights: a piece of a glowing material, and whatever the picture paints in the glow's own colour on any piece.
"""
import io
import json
import math
import os
import struct
import sys

import numpy as np
import trimesh
import xatlas
from PIL import Image
from scipy import ndimage as nd

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import repaint  # noqa: E402,F401  (finds core.py)
from core import raster  # noqa: E402

BASE = '.'                                  # where a gun's pictures are looked for: its own script's folder (gun.py sets it)
PNG = False                                 # PNG pictures in the file, for an engine that reads no WebP

# material -> roughness, metalness, glow (the light's colour, 0..1; None = not a light). material() adds one or changes one.
MATS = {}


def material(name, rough, metal=0.0, glow=None):
    MATS[name] = (rough, metal, glow)


material('paint', 0.68, 0.14)               # the army's paint on steel
material('steel', 0.48, 0.45)               # bare or blued gun steel (no shinier, no more metallic: it throws white bars)
material('dark', 0.57, 0.25)                # black oxide
material('polymer', 0.70, 0.02)
material('grip', 0.80, 0.02)
material('rubber', 0.92)
material('canvas', 0.95)
material('wood', 0.62)
material('copper', 0.42, 0.45)
material('brass', 0.36, 0.55)
material('chrome', 0.34, 0.60)
material('black', 0.85, 0.10)               # the inside of a hole
material('fire', 0.70)                      # a fire drawn in the picture keeps its drawn reds
material('glass', 0.18, 0.0, (0.10, 0.55, 0.60))
UP = 3                                      # the picture is worked at this many times its size


def split_normals(V, T, angle):
    """A normal for every corner: faces that meet at less than `angle` degrees share theirs."""
    _, weld = np.unique(np.round(V, 4), axis=0, return_inverse=True)
    wt = weld.reshape(-1)[T]
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    un = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    ct = math.cos(math.radians(angle))
    order = np.argsort(wt.reshape(-1), kind='stable')
    sv = wt.reshape(-1)[order]
    starts = np.nonzero(np.r_[True, sv[1:] != sv[:-1], True])[0]
    out = np.zeros((len(T), 3, 3))
    for s, e in zip(starts[:-1], starts[1:]):
        c = order[s:e]
        f = c // 3
        near = (un[f] @ un[f].T) >= ct
        N = near.astype(float) @ fn[f]
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        cap = np.abs(un[f][:, 2]) > 0.9995                        # (a slab's flat side stays flat; its rounded rim runs into it)
        if cap.any() and not cap.all():
            nc = near & cap[None]
            has = nc.any(1)
            N[has] = un[f][np.argmax(nc[has], axis=1)]
        out[f, c % 3] = N
    return out


def gather(g):
    """Every piece's corners and triangles, the ones buried in another piece dropped. A piece that moves or lights up hides nothing of
    its neighbours for good: each group's buried faces are found on their own."""
    got, off = [], 0
    for k in dict.fromkeys(p['group'] for p in g.pieces):
        idx = [i for i, p in enumerate(g.pieces) if p['group'] == k]
        V, T, pid, N = _gather([g.pieces[i] for i in idx])
        got.append((V, T + off, np.array(idx)[pid], N))
        off += len(V)
    return tuple(np.concatenate([x[i] for x in got]) for i in range(4))


def _gather(pieces):
    parts = []
    for p in pieces:
        m = p['shape'].to_mesh()
        V = np.asarray(m.vert_properties, float)[:, :3]
        T = np.asarray(m.tri_verts, int)
        a = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) / 2
        T = T[a > 1e-4]
        parts.append((V, T, trimesh.Trimesh(V, np.asarray(m.tri_verts, int), process=False)))
    keep_all, dropped = [], 0
    for i, (V, T, _) in enumerate(parts):
        P = V[T]
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        ar = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
        hid_all = np.ones(len(P), bool)
        lo, hi = P.min((0, 1)) - 0.3, P.max((0, 1)) + 0.3
        near = [j for j in range(len(parts)) if j != i and not ((parts[j][0].min(0) > hi).any() or (parts[j][0].max(0) < lo).any())]
        # (a triangle is buried when every spot of it is in another piece: the bigger it is, the more spots are tried)
        for kn, sel in ((3, ar <= 60), (8, (ar > 60) & (ar <= 1200)), (20, ar > 1200)):
            idx = np.nonzero(sel)[0]
            if not len(idx):
                continue
            w = np.array([(a + 0.25, bb + 0.25, kn - a - bb + 0.25) for a in range(kn + 1) for bb in range(kn + 1 - a)], float)
            w /= w.sum(1, keepdims=True)
            Q = (np.einsum('kj,tjd->tkd', w, P[idx]) + n[idx, None] * 0.15)
            flat = Q.reshape(-1, 3)
            hid = np.zeros(len(flat), bool)
            for j in near:
                l2, h2 = parts[j][0].min(0), parts[j][0].max(0)
                inb = ((flat > l2) & (flat < h2)).all(1) & ~hid
                if inb.any():
                    hid[np.nonzero(inb)[0]] = parts[j][2].contains(flat[inb])
            hid_all[idx] = hid.reshape(len(idx), -1).all(1)
        hid = hid_all[:, None]
        k = ~hid.all(1)
        dropped += int((~k).sum())
        keep_all.append(T[k])
    V = np.concatenate([p[0] for p in parts])
    off = np.cumsum([0] + [len(p[0]) for p in parts])
    T = np.concatenate([t + o for t, o in zip(keep_all, off)])
    pid = np.concatenate([np.full(len(t), i) for i, t in enumerate(keep_all)])
    N = np.concatenate([split_normals(parts[i][0], keep_all[i], pieces[i]['smooth']) if len(keep_all[i]) else np.zeros((0, 3, 3)) for i in range(len(parts))])
    print(f'{len(parts)} pieces, {len(T)} triangles ({dropped} buried ones dropped)')
    return V, T, pid, N


def layout(V, T, pid, size, room):
    """The layout: charts by xatlas, each triangle's corners' places in the picture (0..1). room: the less a triangle is seen the less
    it gets; but a flat face is one thing (half of it would come out tiny and dark where something stands on its middle), and none is tiny."""
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    key = np.concatenate([pid[:, None], np.round(n, 2), np.round((V[T[:, 0]] * n).sum(1) / 2)[:, None]], 1)
    _, k = np.unique(key, axis=0, return_inverse=True)
    best = np.zeros(k.max() + 1)
    np.maximum.at(best, k.reshape(-1), room)
    room = np.maximum(best[k.reshape(-1)], 0.4)
    atlas = xatlas.Atlas()
    groups = []
    for k in np.unique(room):
        for side in (0,):
            idx = np.nonzero(room == k)[0]
            used, inv = np.unique(T[idx], return_inverse=True)
            atlas.add_mesh((V[used] * k).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32))
            groups.append(idx)
    po = xatlas.PackOptions()
    po.resolution, po.padding, po.bilinear, po.rotate_charts = size, 4, True, True
    co = xatlas.ChartOptions()
    co.max_iterations = 2
    atlas.generate(co, po)
    uv = np.zeros((len(T), 3, 2))
    for gi, idx in enumerate(groups):
        _, ind, uvs = atlas[gi]
        uv[idx] = uvs[ind]
    return uv


def picture(g):
    pic = Image.open(os.path.join(BASE, g.picture)).convert('RGB')
    big = pic.resize((pic.width * UP, pic.height * UP), Image.LANCZOS)
    A = np.asarray(pic, np.float32) / 255
    B = np.asarray(big, np.float32) / 255
    B = np.clip(B + 0.45 * (B - np.stack([nd.gaussian_filter(B[..., k], 1.2 * UP / 2) for k in range(3)], -1)), 0, 1)
    if g.ground:
        near = np.zeros(A.shape[:2], bool)
        for x, y in g.ground:
            bg = np.median(A[max(0, y - 3):y + 4, max(0, x - 3):x + 4].reshape(-1, 3), 0)
            near |= np.abs(A - bg).max(2) < g.tol
        lab, _ = nd.label(nd.binary_opening(near, iterations=1))
        size = np.bincount(lab.ravel())
        big_c = size > 260
        big_c[0] = False
        ground = big_c[lab]
        ground = nd.binary_dilation(ground, iterations=1) & (near | True)
    else:
        ground = np.zeros(A.shape[:2], bool)
    from PIL import ImageDraw
    h = Image.new('L', (pic.width * UP, pic.height * UP), 0)
    d = ImageDraw.Draw(h)
    for poly in g.hide:
        d.polygon([(x * UP, y * UP) for x, y in poly], fill=255)
    hide = np.asarray(h) > 0
    G = nd.zoom(ground.astype(np.uint8), UP, order=0).astype(bool)
    return B, ~(nd.binary_dilation(G, iterations=UP // 2 + 1) | hide), G, hide


def quilt(src, w, h, block, seed=1, tries=90):
    """A patch grown from a small one (image quilting): blocks that agree with what is laid already, joined along the
    path where they differ least, so a material goes on without mirrored figures."""
    rng = np.random.default_rng(seed)
    sh, sw = src.shape[:2]
    block = int(min(block, sh - 1, sw - 1))
    ov = max(2, block // 3)
    step = block - ov
    ny, nx = int(np.ceil((h - ov) / step)), int(np.ceil((w - ov) / step))
    out = np.zeros((ny * step + ov, nx * step + ov, 3), np.float32)
    ii = nd.uniform_filter  # noqa: F841

    def cut(e):                                                        # the cheapest path down an error strip: for each row, its column
        c = e.copy()
        for r in range(1, len(c)):
            p = np.pad(c[r - 1], 1, constant_values=1e9)
            c[r] += np.minimum(np.minimum(p[:-2], p[1:-1]), p[2:])
        k = [int(np.argmin(c[-1]))]
        for r in range(len(c) - 2, -1, -1):
            j = k[-1]
            a, z = max(j - 1, 0), min(j + 2, c.shape[1])
            k.append(a + int(np.argmin(c[r, a:z])))
        return np.array(k[::-1])
    for by in range(ny):
        for bx in range(nx):
            Y, X = by * step, bx * step
            best = None
            for _ in range(tries if (by or bx) else 1):
                sy, sx = rng.integers(0, sh - block + 1), rng.integers(0, sw - block + 1)
                s = src[sy:sy + block, sx:sx + block]
                e = 0.0
                if bx:
                    e += ((s[:, :ov] - out[Y:Y + block, X:X + ov]) ** 2).mean()
                if by:
                    e += ((s[:ov] - out[Y:Y + ov, X:X + block]) ** 2).mean()
                if best is None or e < best[0]:
                    best = (e, s)
            s = best[1]
            m = np.ones((block, block), np.float32)
            if bx:
                k = cut(((s[:, :ov] - out[Y:Y + block, X:X + ov]) ** 2).sum(2))
                m = np.minimum(m, np.clip((np.arange(block)[None] - k[:, None]) / 2.0 + 0.5, 0, 1))
            if by:
                k = cut(((s[:ov] - out[Y:Y + ov, X:X + block]) ** 2).sum(2).T)
                m = np.minimum(m, np.clip((np.arange(block)[:, None] - k[None]) / 2.0 + 0.5, 0, 1))
            out[Y:Y + block, X:X + block] = out[Y:Y + block, X:X + block] * (1 - m[..., None]) + s * m[..., None]
    return out[:h, :w]


def bake(g, out, size=2048, look=None):
    global UP
    UP = int(g.up)                                                 # (a big picture needs less)
    V, T, pid, N = gather(g)
    B, okpic, ground, hide = picture(g)
    H, W = B.shape[:2]
    names = [p['name'] for p in g.pieces]
    mats = [p['mat'] for p in g.pieces]

    # which piece the right side shows at each spot of the picture, and how far out it lies there
    P2 = np.stack([V[:, 0] * UP, -V[:, 1] * UP], -1)
    vis, vb, vz = raster(P2[T], -V[T][..., 2], W, H)
    ID = np.where(vis >= 0, pid[np.maximum(vis, 0)], -1)
    HALF = np.where(vis >= 0, -vz, np.nan)
    # (a plate as grey as the backdrop is not backdrop: well inside the model all the picture shows is taken)
    mod = nd.binary_erosion(ID >= 0, iterations=max(2, int(round(g.S * 0.0045 * UP))))
    okpic = (okpic | mod) & ~hide

    # the layout; faces hardly seen (deep in the gun, from any side) get less room
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(fn, axis=1) / 2
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    solid_ = np.array([p['group'] == 'gun' for p in g.pieces])[pid]          # (a hanging sling casts no lasting shadow on the gun)
    tm = trimesh.Trimesh(V, T[solid_], process=False)
    rng = np.random.default_rng(5)
    dirs = rng.normal(size=(48, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    cen = V[T].mean(1) + fn * 0.2
    vis_share = np.zeros(len(T))
    cnt = np.zeros(len(T))
    for dd in dirs:
        f = (fn @ dd) > 0.05
        hit = tm.ray.intersects_any(cen[f], np.tile(dd, (f.sum(), 1)))
        vis_share[f] += ~hit
        cnt[f] += 1
    share = vis_share / np.maximum(cnt, 1)
    room = np.where(share > 0.12, 1.0, np.where(share > 0.0, 0.55, 0.12))
    uv = layout(V, T, pid, size, room)

    # every spot of the picture-to-be
    tri, bary, _ = raster((uv * size), np.zeros((len(T), 3)), size, size)
    hit = tri >= 0
    ti = tri[hit]
    b = bary[hit].astype(float)
    pos = np.einsum('tj,tjd->td', b, V[T[ti]])
    nor = np.einsum('tj,tjd->td', b, N[ti])
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    f_n = fn[ti]
    p_i = pid[ti]
    x, y, c = pos[:, 0], -pos[:, 1], pos[:, 2]
    px_m = math.sqrt(hit.sum() / (area.sum() / g.S ** 2))
    print(f'layout: {hit.mean() * 100:.0f}% full, {px_m:.0f} px a metre (the picture has {g.S:.0f})')

    # where each takes its paint
    def lookup(M, xx, yy, fill):
        ix, iy = np.round(xx * UP - 0.5).astype(int), np.round(yy * UP - 0.5).astype(int)
        k = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        o = np.full(len(xx), fill, M.dtype if M.dtype != bool else float)
        o[k] = M[iy[k], ix[k]]
        return o
    xs, ys = x.copy(), y.copy()
    an = np.abs(nor)
    w = np.clip((0.62 - an[:, 2]) / 0.34, 0, 1)
    vert = an[:, 1] >= an[:, 0]
    sb, sa = np.sign(nor[:, 1]), np.sign(nor[:, 0])
    STEP = 1.3
    h = np.where(vert, lookup(HALF, x, y + sb * STEP, np.nan), lookup(HALF, x - sa * STEP, y, np.nan))
    d = np.clip(np.where(np.isnan(h), np.abs(c), h) - np.abs(c), 0, 40) * w
    ys = np.where(vert, ys + sb * d, ys)
    xs = np.where(~vert, xs - sa * d, xs)
    EDGE = np.array([p['edge'] for p in g.pieces])
    FOLD = np.array([p['fold'] for p in g.pieces])
    own = np.zeros(len(x))                     # how far inside its own drawn paint each spot's source lies (px), soft
    moved = np.zeros(len(x), bool)
    for i, p in enumerate(g.pieces):
        m = p_i == i
        if not m.any():
            continue
        if callable(p['paint']):
            xs[m], ys[m] = p['paint'](xs[m], ys[m])
            D = okpic
            own[m] = lookup(nd.distance_transform_edt(okpic) / UP, xs[m], ys[m], 0.0)
        elif p['paint'] == 'swatch':
            own[m] = 0
        else:
            same = (ID == i) & okpic
            if same.any():
                yy, xx_ = np.nonzero(same)
                y0, y1, x0, x1 = max(yy.min() - 2, 0), yy.max() + 3, max(xx_.min() - 2, 0), xx_.max() + 3
                D = np.zeros((H, W), np.float32)
                D[y0:y1, x0:x1] = nd.distance_transform_edt(same[y0:y1, x0:x1]) / UP
                own[m] = lookup(D, xs[m], ys[m], 0.0)
                if p['edge']:                                  # (what is too near a neighbour's paint takes the nearest that is not)
                    _, (ny, nx) = nd.distance_transform_edt(D <= p['edge'], return_indices=True)
                    xs[m], ys[m] = (lookup(nx.astype(float), xs[m], ys[m], 0.0) + 0.5) / UP, (lookup(ny.astype(float), xs[m], ys[m], 0.0) + 0.5) / UP
                    own[m] = p['edge'] + 9.0
    wt = np.clip((own - 0.15 - EDGE[p_i]) / 0.9, 0, 1) * np.clip((FOLD[p_i] - d) / 5.0, 0, 1)        # (paint folded far over an edge runs in streaks: the patch instead)

    def tex(M, xx, yy):
        co = [yy * UP - 0.5, xx * UP - 0.5]
        return np.stack([nd.map_coordinates(M[..., k], co, order=1, mode='nearest') for k in range(3)], -1)
    col = tex(B, xs, ys)

    # the patch of its material, mirrored on and on
    af = np.abs(f_n)
    u_ = np.where((af[:, 2] >= af[:, 0]) | (af[:, 1] >= af[:, 0]), x, c)
    v_ = np.where(af[:, 2] >= np.maximum(af[:, 0], af[:, 1]), y, np.where(af[:, 1] >= af[:, 0], c, y))
    sw = np.zeros_like(col)
    cache = {}
    for i, p in enumerate(g.pieces):
        m = p_i == i
        if not m.any():
            continue
        s = g.swatch.get(p['mat'])
        if s is None or p['mat'] in g.flat:
            sw[m] = np.array(g.flat.get(p['mat'], (0.12, 0.12, 0.125)))
            if MATS[p['mat']][2] is None:      # (a plain colour, a little uneven)
                if 'mottle' not in cache:
                    r0 = np.random.default_rng(11).normal(0, 1, (420, 700))
                    cache['mottle'] = np.clip(0.07 * nd.gaussian_filter(r0, 7, mode='wrap') * 14 + 0.05 * nd.gaussian_filter(r0, 1.2, mode='wrap') * 3, -0.2, 0.2)
                Mo = cache['mottle']
                sw[m] *= (1 + nd.map_coordinates(Mo, [(v_[m] * 3 + i * 31) % 419, (u_[m] * 3 + i * 17) % 699], order=1, mode='wrap'))[:, None]
            continue
        if p['mat'] not in cache:                                        # (its patch, grown to a big one once)
            src, key_ = B, p['mat']
            if isinstance(s[0], str):
                im = Image.open(os.path.join(BASE, s[0])).convert('RGB')
                src, s = np.asarray(im.resize((im.width * UP, im.height * UP), Image.LANCZOS), np.float32) / 255, s[1:]
            x0, y0, x1, y1 = [int(v * UP) for v in s[:4]]
            patch = src[y0:y1, x0:x1]
            sg = max(3.0, min(patch.shape[:2]) * 0.2)
            patch = patch - 0.85 * (np.stack([nd.gaussian_filter(patch[..., k], sg, mode='reflect') for k in range(3)], -1) - patch.mean((0, 1)))   # (the drawn light taken out)
            cache[key_] = quilt(np.clip(patch, 0, 1), 700, 420, min(patch.shape[:2]) * 0.62, seed=len(cache) + 3)
        Q = cache[p['mat']]
        qh, qw = Q.shape[0] / UP, Q.shape[1] / UP
        ou, ov = (i * 37.7) % (2 * qw), (i * 23.3) % (2 * qh)
        tu = np.abs((u_[m] + ou) % (2 * qw) - qw)
        tv = np.abs((v_[m] + ov) % (2 * qh) - qh)
        sw[m] = tex(Q, tu + 0.5 / UP, tv + 0.5 / UP)
    col = col * wt[:, None] + sw * (1 - wt[:, None])
    if getattr(g, 'touch', None):                                  # (a gun with no picture of its own: its wear and markings, pieces.py)
        col = g.touch(col, pos, p_i, V, T, pid)

    # the light that cannot get in
    n_t = len(pos)
    half = np.zeros((size, size), bool)
    half[::2, ::2] = True
    sub = half[hit]
    o = pos[sub] + nor[sub] * 0.35
    occ = np.zeros(sub.sum())
    cnt = np.zeros(sub.sum())
    sn = nor[sub]
    K = 40
    for dd in rng.normal(size=(K, 3)):
        dd = dd / np.linalg.norm(dd)
        cosv = sn @ dd
        f = cosv > 0.02
        hb = tm.ray.intersects_any(o[f], np.tile(dd, (f.sum(), 1)))
        occ[f] += cosv[f] * ~hb
        cnt[f] += cosv[f]
    ao_s = occ / np.maximum(cnt, 1e-6)
    AO = np.zeros((size, size), np.float32)
    M = np.zeros((size, size), bool)
    M[::2, ::2] = half[::2, ::2] & hit[::2, ::2]
    tmp = np.zeros((size, size), np.float32)
    ys_, xs_ = np.nonzero(hit)
    tmp[ys_[sub], xs_[sub]] = ao_s
    num = nd.gaussian_filter(tmp, 2.0)
    den = nd.gaussian_filter(M.astype(np.float32), 2.0)
    AO = (num / np.maximum(den, 1e-5))[hit]
    AO = np.clip(AO, 0, 1)
    gain = 0.50 * wt + 0.85 * (1 - wt)
    shade = 1 - gain * (1 - AO) * 0.9
    fire = np.array([p['mat'] == 'fire' for p in g.pieces])[p_i]            # (a fire keeps its drawn reds)
    if g.lift != 1:
        col = np.where(fire[:, None], col, col ** (1 / g.lift))

    # lights
    glow = np.zeros((n_t, 3))
    rough, metal = np.zeros(n_t), np.zeros(n_t)
    for i, p in enumerate(g.pieces):
        m = p_i == i
        r, me, gl = MATS[p['mat']]
        rough[m], metal[m] = r, me
        k = p['glow']
        if gl is not None and k != 0:
            base = np.array(gl)
            lum = col[m].max(1, keepdims=True)
            glow[m] = base * (k or 1.0) * (0.55 + 0.45 * lum)
            shade[m] = 1.0
            mix = 0.65 if p['mat'] != 'glass' else 0.2
            col[m] = col[m] * (1 - mix) + base * mix * 0.9
    s = np.zeros(n_t)
    if g.light is not None:                                        # the picture's own lights: what it paints in that hue, strongly and brightly
        L = np.asarray(g.light, float) / max(g.light)
        hue = lambda q: np.arctan2(np.sqrt(3) * (q[..., 1] - q[..., 2]), 2 * q[..., 0] - q[..., 1] - q[..., 2])
        d = np.abs((hue(col) - hue(L) + np.pi) % (2 * np.pi) - np.pi)
        s = np.clip((col.max(1) - col.min(1) - 0.20) / 0.16, 0, 1) * np.clip((col.max(1) - 0.42) / 0.2, 0, 1) * np.clip((0.75 - d) / 0.2, 0, 1)
        if g.light_boxes is not None:
            inside = np.zeros(n_t, bool)
            for x0, y0, x1, y1 in g.light_boxes:
                inside |= (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1)
            s = s * inside
    glow = np.maximum(glow, col * s[:, None])
    lit = [(p['name'], float((glow[p_i == i].max(1) > 0.25).mean())) for i, p in enumerate(g.pieces) if (p_i == i).any() and MATS[p['mat']][2] is None]
    print('lights painted on: ' + (', '.join(sorted({f'{n}' for n, v in lit if v > 0.004})) or 'nothing'))
    shade = np.where(s > 0.2, 1.0, shade)
    lumv = col @ np.array([0.299, 0.587, 0.114])
    rough = np.clip(rough + (0.35 - lumv) * 0.12, 0.2, 1)
    col = np.clip(col * shade[:, None] * (1 + rng.normal(0, 0.010, n_t))[:, None], 0, 1)

    def sheet(vals, back):
        a = np.zeros((size, size, vals.shape[1]), np.float32)
        a[hit] = vals
        _, (iy, ix) = nd.distance_transform_edt(~hit, return_indices=True)
        return (a[iy, ix] * 255).round().clip(0, 255).astype(np.uint8)
    c_im = Image.fromarray(sheet(col, 0))
    orm = Image.fromarray(sheet(np.stack([np.clip(AO, 0, 1), rough, metal], 1), 0))
    e_im = Image.fromarray(sheet(glow, 0)) if glow.max() > 0.05 else None
    write(g, out, V, T, N, uv, c_im, orm, e_im, np.array([p['group'] for p in g.pieces])[pid])

    if look:
        chk = B.copy()
        e = np.zeros((H, W), bool)
        e[:, 1:] |= ID[:, 1:] != ID[:, :-1]
        e[1:, :] |= ID[1:, :] != ID[:-1, :]
        bad = (ID >= 0) & ~okpic
        chk[bad] = chk[bad] * 0.5 + np.array([1, 0.9, 0]) * 0.5
        miss = (ID < 0) & ~ground & ~hide
        chk[miss] = chk[miss] * 0.6 + np.array([0.1, 0.3, 1]) * 0.4
        chk[e] = (1, 0, 0)
        Image.fromarray((chk * 255).astype(np.uint8)).resize((W // UP * 2, H // UP * 2), Image.LANCZOS).save(look)
    print(f'paint: {(wt > 0.5).mean() * 100:.0f}% the picture\'s own, the rest from its materials\' patches')
    return dict(tris=len(T))


def write(g, out, V, T, N, uv, c_im, orm, e_im, group, n_im=None):
    """One glb: the shape in metres, its layout, colour, shine and glow (WebP; a light gun's normal map too), and its facts in the scene's extras."""
    P = np.stack([-V[:, 2] / g.S, (g.Y0 + V[:, 1]) / g.S, (V[:, 0] - g.X0) / g.S], 1)
    Nn = np.stack([-N[..., 2], N[..., 1], N[..., 0]], -1)
    key = np.concatenate([T.reshape(-1, 1).astype(float), np.round(Nn.reshape(-1, 3), 3), np.round(uv.reshape(-1, 2) * 65536)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    pos = P[T.reshape(-1)[first]].astype('<f4')
    nor = Nn.reshape(-1, 3)[first].astype('<f4')
    uvs = uv.reshape(-1, 2)[first].astype('<f4')
    inv = inv.reshape(-1, 3)
    kinds = ['gun'] + [k for k in np.unique(group) if k != 'gun']
    idxs = [inv[group == k].reshape(-1).astype('<u4') for k in kinds]
    binv, views = bytearray(), []

    def view(data, target=None):
        while len(binv) % 4:
            binv.append(0)
        v = {'buffer': 0, 'byteOffset': len(binv), 'byteLength': len(data)}
        if target:
            v['target'] = target
        binv.extend(data)
        views.append(v)
        return len(views) - 1
    acc = [
        {'bufferView': view(pos.tobytes(), 34962), 'componentType': 5126, 'count': len(pos), 'type': 'VEC3', 'min': pos.min(0).tolist(), 'max': pos.max(0).tolist()},
        {'bufferView': view(nor.tobytes(), 34962), 'componentType': 5126, 'count': len(pos), 'type': 'VEC3'},
        {'bufferView': view(uvs.tobytes(), 34962), 'componentType': 5126, 'count': len(pos), 'type': 'VEC2'},
    ] + [{'bufferView': view(ix.tobytes(), 34963), 'componentType': 5125, 'count': len(ix), 'type': 'SCALAR'} for ix in idxs]
    images, textures = [], []

    def tex(im, q, exact=False):
        buf = io.BytesIO()
        if PNG:
            im.save(buf, 'PNG', optimize=True)
        else:
            im.save(buf, 'WEBP', quality=q, method=6, lossless=exact)
        images.append({'bufferView': view(buf.getvalue()), 'mimeType': 'image/png' if PNG else 'image/webp'})
        textures.append({'sampler': 0, 'source': len(images) - 1, **({} if PNG else {'extensions': {'EXT_texture_webp': {'source': len(images) - 1}}})})
        return {'index': len(textures) - 1}
    mat = {'name': g.name, 'pbrMetallicRoughness': {'baseColorTexture': tex(c_im, 92), 'metallicRoughnessTexture': tex(orm, 92)}}
    if n_im is not None:
        mat['normalTexture'] = tex(n_im, 60, True)
    if e_im is not None:
        mat['emissiveTexture'] = tex(e_im, 88)
        mat['emissiveFactor'] = [1.0, 1.0, 1.0]
        mat['extensions'] = {'KHR_materials_emissive_strength': {'emissiveStrength': float(g.strength)}}
    j = {'asset': {'version': '2.0', 'generator': 'game-units-3d'}, 'scene': 0,
         'scenes': [{'nodes': list(range(len(kinds))), 'extras': g.extras}], 'nodes': [{'mesh': k, 'name': g.name if k == 0 else f'{g.name}_{kinds[k]}'} for k in range(len(kinds))],
         'meshes': [{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2}, 'indices': 3 + k, 'material': 0}]} for k in range(len(kinds))],
         'materials': [mat], 'accessors': acc, 'bufferViews': views, 'images': images, 'textures': textures,
         'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 33071, 'wrapT': 33071}], 'buffers': [{'byteLength': 0}]}
    used = ([] if PNG else ['EXT_texture_webp']) + (['KHR_materials_emissive_strength'] if e_im is not None else [])
    if used:
        j['extensionsUsed'] = used
    while len(binv) % 4:
        binv.append(0)
    j['buffers'][0]['byteLength'] = len(binv)
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(binv)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
        f.write(struct.pack('<II', len(binv), 0x004E4942) + bytes(binv))
    print(f'{out}: {len(T)} triangles, {len(pos)} corners, {os.path.getsize(out) / 1e6:.2f} MB')
