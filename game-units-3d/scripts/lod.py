"""py lod.py <unit.glb>... [--tris 3000,800] [--size 512,256] [--out <folder>]

The lower levels of a finished body, for units seen from far off: `<unit>_lod1.glb` and
`<unit>_lod2.glb` beside the finished file (the full body is level 0 and is not touched).

A level is the same unit with less in it: about 3,000 triangles and a 512 picture for 22 to 60 m,
about 800 and a 256 picture beyond that. It is on the SAME skeleton (every joint, in the same order,
a cape's own joints too), so a game swaps one for another on a body that is already animated, and
the same clip drives all three. Full bodies only, from finish.py: one mesh, one material, colour,
shine and glow pictures (a missing shine or glow picture is taken as matt and dark).

How a level is made, from the finished file alone (nothing is painted, nothing is asked of anyone):

  1. SEEN. The body is looked at from 64 sides, as the game draws it (back faces not drawn). That
     says how much of every piece is ever seen, and gives a cloud of points that ARE seen, each with
     the paint it shows.
  2. LESS. Pieces nobody could make out at that distance go (a bolt, a strap, an aerial: anything
     whose seen area is well under a pixel there), unless they are lights. Their paint is not lost:
     step 5 puts it on whatever lies behind them. Fingers and (at the far level) toes are handed to
     the hand and the foot.
  3. SIMPLER. Each hand becomes a mitten: the hull round its fingers. At the far level every stiff
     piece (a plate, a pouch, a pack, a machine's strut) becomes its own hull in a dozen triangles or
     so, unless that hull would swallow something seen (a hood's would swallow the face). Thinning a
     small piece edge by edge leaves shards; a hull cannot.
  4. THINNER. What was not replaced (the body, cloth, anything a hull does not suit) loses the
     triangles now buried under the rest, save a ring left under every edge, and is thinned to what
     is left of the level's triangle count (kit.decimate: skin weights kept, rings of corners left
     round the joints so limbs still bend).
  5. PAINT. The level gets a small picture of its own, laid out afresh (xatlas). Each spot of it takes
     the colour, the shine and the glow of the seen points of the full body nearest to it that face
     the same way. Paint hidden under a plate is never picked, because it was never seen in step 1.

Judge a level at the size it is seen, not close up: line the levels up at their distances in the game.

unit.sh runs this last. LOD_DEBUG=1 says what became of every lump of small pieces at the far level.
"""
import io
import os
import sys
import time

import numpy as np
import xatlas
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree

import gltf
from kit import decimate


VIEWS = 64                # how many sides the body is looked at from
PXM = 450.0               # at how many pixels a metre
VOXEL = 0.003             # one seen point is kept for every 3 mm cube of surface, and each way it faces
FINGERS = ('thumb_', 'index_', 'middle_', 'ring_', 'pinky_')

# What each level is for. `gone`: a piece whose seen area, averaged over all sides, is under this (m2) is
# left out: at 22 m a pixel is 10 cm2 on a 1080 screen and 2.4 on a 4K one; at 60 m it is 72 and 18.
# `lit`: the same for a light, which shows long after its size says it should.
LEVELS = {
    1: dict(tris=3000, size=512, gone=1.0e-4, lit=0.3e-4, hulls=False, rings=2, crease=40, stiff=3.0, sigma=0.0035, toes=False),
    2: dict(tris=860, size=256, gone=10e-4, lit=1.0e-4, hulls=True, rings=1, crease=55, stiff=1.2, sigma=0.007, toes=True),
}
DEBUG = bool(os.environ.get('LOD_DEBUG'))
SOFT_SHARE = 0.36         # at a level with hulls, at least this share of its triangles is kept for what is thinned (the body)


# ---------------------------------------------------------------- small tools
def raster(P, Z, W, H):
    """Triangles drawn into a W x H picture, nearest wins. P (T,3,2) pixel coords, Z (T,3) depth
    -> which triangle (H,W; -1 none), where in it (H,W,3), its depth (H,W)."""
    tri = -np.ones((H, W), np.int32)
    bary = np.zeros((H, W, 3), np.float32)
    zb = np.full((H, W), np.inf, np.float32)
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
        upd = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (z < zb[sl])
        zb[sl][upd] = z[upd]
        tri[sl][upd] = t
        bary[sl][upd] = np.stack([w0, w1, w2], -1)[upd]
    return tri, bary, zb


def sides(n):
    """n directions spread evenly over the sphere."""
    i = np.arange(n) + 0.5
    y = 1 - 2 * i / n
    r = np.sqrt(1 - y * y)
    a = i * np.pi * (3 - 5 ** 0.5)
    return np.stack([r * np.cos(a), y, r * np.sin(a)], 1)


def face_normals(V, T):
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(N, axis=1)
    return N / np.maximum(area, 1e-12)[:, None], area / 2


def packed(arr, webp, quality=90):
    buf = io.BytesIO()
    im = Image.fromarray((np.clip(arr, 0, 1) * 255).round().astype(np.uint8))
    im.save(buf, 'WEBP', quality=quality, method=4) if webp else im.save(buf, 'JPEG', quality=quality, subsampling=0)
    return buf.getvalue(), 'image/webp' if webp else 'image/jpeg'


def lookup(img, uv):
    """A picture's values at uv (0..1, v down), nearest pixel."""
    h, w = img.shape[:2]
    x = np.clip((uv[:, 0] * w).astype(int), 0, w - 1)
    y = np.clip((uv[:, 1] * h).astype(int), 0, h - 1)
    return img[y, x]


# ---------------------------------------------------------------- looking at a shape from every side
def scan(V, T, lo, hi, pxm=PXM, views=VIEWS, points=None):
    """A shape looked at from `views` sides, as the game draws it (back faces are not drawn, so they
    hide nothing): how many pixels of each triangle are seen. points(triangles hit, where in each)
    is called for every side, to gather what is seen."""
    N, _ = face_normals(V, T)
    c = (lo + hi) / 2
    R = float(np.linalg.norm(hi - lo) / 2) + 0.02
    S = int(np.ceil(2 * R * pxm))
    hits = np.zeros(len(T))
    rel = V - c
    for d in sides(views):
        up = np.array([0.0, 1.0, 0.0]) if abs(d[1]) < 0.95 else np.array([1.0, 0.0, 0.0])
        right = np.cross(d, up)
        right /= np.linalg.norm(right)
        up = np.cross(right, d)
        xy = np.stack([rel @ right, -(rel @ up)], 1) * pxm + S / 2
        z = rel @ d
        front = np.nonzero(N @ d < -1e-4)[0]
        t, b, _ = raster(xy[T[front]], z[T[front]], S, S)
        hit = t >= 0
        ft = front[t[hit]]
        hits += np.bincount(ft, minlength=len(T))
        if points:
            points(ft, b[hit].astype(float))
    return hits


def buried(T, unseen, rings):
    """Triangles nobody sees whose neighbours, `rings` out, nobody sees either."""
    nv = T.max() + 1
    deep = unseen.copy()
    for _ in range(rings):
        touched = np.zeros(nv, bool)
        touched[T[~deep].reshape(-1)] = True                         # corners of a triangle that stays
        deep &= ~touched[T].any(1)
    return deep


def hull_of(P):
    """The hull round some points -> (which of them are its corners, its triangles over those, facing
    out, its faces as planes, its volume), or None if the points lie flat."""
    try:
        h = ConvexHull(P)
    except Exception:
        return None
    if h.volume < 2e-7:
        return None
    used, T = np.unique(h.simplices, return_inverse=True)
    T = T.reshape(-1, 3)
    Q = P[used]
    n = np.cross(Q[T[:, 1]] - Q[T[:, 0]], Q[T[:, 2]] - Q[T[:, 0]])
    flip = (n * (Q[T].mean(1) - Q.mean(0))).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    return used, T, h.equations, float(h.volume)


def brick(P, W):
    """The box that lies along some points' own length, breadth and depth, a little inside their
    outermost -> (corners, weights (each corner's nearest point's), 12 triangles facing out)."""
    c = P.mean(0)
    _, _, ax = np.linalg.svd(P - c, full_matrices=False)
    if np.linalg.det(ax) < 0:
        ax[2] *= -1
    q = (P - c) @ ax.T
    cut = np.array([4.0, 14.0, 14.0])                                # (all of its length; its breadth and depth without the thumb and the spread of the fingers)
    lo, hi = np.array([np.percentile(q[:, k], cut[k]) for k in range(3)]), np.array([np.percentile(q[:, k], 100 - cut[k]) for k in range(3)])
    corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    V = c + corners @ ax
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    T = np.array([t for a, b, c_, d in quads for t in ((a, b, c_), (a, c_, d))])
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = (n * (V[T].mean(1) - c)).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    return V, W[cKDTree(P).query(V)[1]], T


def tidy(V, W, T):
    """Only the corners the triangles use, and no triangle of no size."""
    _, area = face_normals(V, T)
    T = T[area > 1e-10]
    used, T = np.unique(T, return_inverse=True)
    return V[used], W[used], T.reshape(-1, 3)


def corner_normals(V, T, crease):
    """A normal for every corner of every triangle: the faces round that corner that lie within
    `crease` degrees of this one, averaged by size. So a rounded form shades smooth and a box keeps its edges."""
    N, area = face_normals(V, T)
    cosc = np.cos(np.radians(crease))
    out = np.zeros((len(T), 3, 3))
    order = np.argsort(T.reshape(-1), kind='stable')
    vs = T.reshape(-1)[order]
    fs = order // 3
    start = np.searchsorted(vs, np.arange(T.max() + 2))
    for v in range(T.max() + 1):
        f = fs[start[v]:start[v + 1]]
        if not len(f):
            continue
        n = N[f]
        w = (n @ n.T >= cosc) * area[f][None, :]
        m = w @ n
        m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)
        for i, fi in enumerate(f):
            out[fi, np.nonzero(T[fi] == v)[0]] = m[i]
    return out


# ---------------------------------------------------------------- the full body
class Full:
    """The finished body: its corners welded by where they are, its pictures, its skeleton."""

    def __init__(self, path):
        src = self.src = gltf.Src(path)
        j = src.json
        prims = [p for m in j['meshes'] for p in m['primitives']]
        assert len(prims) == 1, 'one mesh part expected'
        a = prims[0]['attributes']
        self.pos = src.acc(a['POSITION']).astype(float)
        self.uv = src.acc(a['TEXCOORD_0']).astype(float)
        ji = src.acc(a['JOINTS_0']).astype(int)
        jw = src.acc(a['WEIGHTS_0']).astype(float)
        self.tri = src.acc(prims[0]['indices']).reshape(-1, 3).astype(int)
        self.skel = gltf.Skeleton.from_src(src)
        nb = len(self.skel.names)
        W = np.zeros((len(self.pos), nb))
        np.add.at(W, (np.arange(len(self.pos))[:, None], ji), jw)
        # corners at one place are one corner: the pieces are whole again, and can be thinned across their own seams
        _, first, weld = np.unique(np.round(self.pos / 1e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        self.V = self.pos[first]
        self.W = W[first] / np.maximum(W[first].sum(1, keepdims=True), 1e-12)
        T = weld.reshape(-1)[self.tri]
        ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        self.T, self.tri = T[ok], self.tri[ok]                       # (`tri`: the same triangles over the file's own corners, which carry the picture's place)
        mat = self.material = j['materials'][0]
        pic = lambda t: np.asarray(Image.open(io.BytesIO(src.image_bytes(j['textures'][t['index']]['source']))).convert('RGB'), np.float32) / 255
        self.colour = pic(mat['pbrMetallicRoughness']['baseColorTexture'])
        flat = lambda *c: np.full((8, 8, 3), c, np.float32)
        pbr = mat['pbrMetallicRoughness']
        self.orm = pic(pbr['metallicRoughnessTexture']) if 'metallicRoughnessTexture' in pbr else flat(1, pbr.get('roughnessFactor', 0.8), 0)
        self.emis = pic(mat['emissiveTexture']) if 'emissiveTexture' in mat else flat(0, 0, 0)
        self.webp = any(im.get('mimeType') == 'image/webp' for im in j['images'])          # (a level's pictures are of the full body's kind)
        self.N, self.area = face_normals(self.V, self.T)
        # pieces: triangles that hang together
        n = len(self.V)
        e = np.concatenate([self.T[:, [0, 1]], self.T[:, [1, 2]]])
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        self.piece = lab[self.T[:, 0]]
        self.lo, self.hi = self.V.min(0), self.V.max(0)

    def look(self):
        """From every side: how much of each triangle and each piece is seen, and the seen points
        (where, facing which way, at what place in the picture, and on which piece)."""
        got = {'k': np.zeros(0, np.int64), 'p': np.zeros((0, 9), np.float32)}

        def gather(ft, bb):
            p = (self.V[self.T[ft]] * bb[..., None]).sum(1)
            uv = (self.uv[self.tri[ft]] * bb[..., None]).sum(1)
            nn = self.N[ft]
            oct_ = (nn[:, 0] > 0) * 1 + (nn[:, 1] > 0) * 2 + (nn[:, 2] > 0) * 4
            q = np.floor((p - self.lo) / VOXEL).astype(np.int64)
            k, first = np.unique(((q[:, 0] * 4096 + q[:, 1]) * 4096 + q[:, 2]) * 8 + oct_, return_index=True)
            new = ~np.isin(k, got['k'], assume_unique=True)
            keys = np.concatenate([got['k'], k[new]])
            order = np.argsort(keys)
            add = np.concatenate([p, nn, uv, ft[:, None]], 1)[first[new]].astype(np.float32)
            got['p'] = np.concatenate([got['p'], add])[order]
            got['k'] = keys[order]

        self.hits = scan(self.V, self.T, self.lo, self.hi, points=gather)
        pts = got['p']
        self.seen_p, self.seen_n, self.seen_uv = pts[:, :3].astype(float), pts[:, 3:6].astype(float), pts[:, 6:8].astype(float)
        self.seen_piece = self.piece[pts[:, 8].round().astype(int)]
        self.tree = cKDTree(self.seen_p)
        # each piece: its seen area averaged over the sides (m2), and whether it is a light
        np_ = self.piece.max() + 1
        self.piece_seen = np.bincount(self.piece, self.hits, np_) / PXM ** 2 / VIEWS
        glow = lookup(self.emis, self.uv[self.tri].mean(1)).max(1) > 0.25
        lit_area = np.bincount(self.piece, self.area * glow, np_)
        self.piece_lit = lit_area > 0.2 * np.maximum(np.bincount(self.piece, self.area, np_), 1e-12)


# ---------------------------------------------------------------- one level
def level(full, n, opt, log=print):
    L = {**LEVELS[n], **opt}
    names, idx = full.skel.names, full.skel.idx
    V0, T0 = full.V, full.T
    W0 = full.W.copy()
    # fingers go with the hand (and at the far level, toes with the foot)
    for i, nm in enumerate(names):
        to = 'hand_' + nm[-1] if nm.startswith(FINGERS) else 'foot_' + nm[-1] if L['toes'] and nm.startswith('ball_') else None
        if to in idx:
            W0[:, idx[to]] += W0[:, i]
            W0[:, i] = 0
    dom = W0.argmax(1)

    # ---- less: the pieces that can still be made out
    keep_piece = np.where(full.piece_lit, full.piece_seen >= L['lit'], full.piece_seen >= L['gone'])
    alive = keep_piece[full.piece]                                   # the triangles still to be thinned ("the rest")
    parts = []                                                       # shapes already made: (corners, weights, triangles)
    budget = L['tris']

    # ---- simpler: a mitten for each hand, a brick the size of the hand (thinned to a dozen triangles a hand's
    # own hull is a spearhead). A hand built of separate blocks (a machine's) keeps them at the near level.
    for side in 'lr':
        h = idx.get('hand_' + side)
        sel = alive & (dom[T0] == h).all(1)
        if sel.sum() < 12:
            continue
        one_piece = np.bincount(full.piece[sel]).max() > 0.6 * sel.sum()
        if not (L['hulls'] or one_piece):
            continue
        vs = np.unique(T0[sel])
        parts.append(brick(V0[vs], W0[vs]))
        alive[sel] = False
    budget -= sum(len(p[2]) for p in parts)

    # ---- simpler still, at the far level: every stiff piece is its own hull
    n_hull = 0
    how = 'thinned as they are'
    if L['hulls']:
        cand = []
        soft = 0
        for p in np.nonzero(keep_piece)[0]:
            tsel = alive & (full.piece == p)
            if not tsel.any():
                continue
            vs = np.unique(T0[tsel])
            jn = np.bincount(dom[vs])
            got = hull_of(V0[vs]) if (np.count_nonzero(jn) <= 2 or jn.max() >= 0.7 * len(vs)) else None
            if got is not None:
                # would the hull swallow what is seen of OTHER pieces? (a hood's would swallow the face; a strap's, the chest)
                used, Th, eq, _ = got
                lo, hi = V0[vs].min(0), V0[vs].max(0)
                near = np.nonzero(((full.seen_p > lo) & (full.seen_p < hi)).all(1) & (full.seen_piece != p))[0]
                inside = int(((full.seen_p[near] @ eq[:, :3].T + eq[:, 3]) < -0.015).all(1).sum()) if len(near) else 0
                own = int((full.seen_piece == p).sum())
                if inside > 0.35 * max(own, 1):
                    got = None
                    if full.piece_seen[p] < 0.012 and not full.piece_lit[p]:      # a small piece no hull suits (a strap, a hose) goes
                        alive[tsel] = False
                        continue
            if got is None:
                soft += int(tsel.sum())
                continue
            faces = int(np.clip(round(7 + 420 * full.piece_seen[p]), 6, 28))
            if names[int(jn.argmax())] == 'Head':                    # the helmet is what a soldier is known by
                faces = int(np.clip(faces * 2, 14, 48))
            if full.piece_lit[p]:
                faces = max(faces, 12)
            cand.append((1e9 if full.piece_lit[p] else full.piece_seen[p], p, tsel, vs, used, Th, faces))
        room = budget - (int(SOFT_SHARE * L['tris']) if soft > 300 else min(soft, 80))
        lumps = int(0.2 * room)                                      # triangles held back for what is gathered below
        room -= lumps
        left = [p for p in np.nonzero(~keep_piece & (full.piece_seen > 0.02 * L['gone']) & ~full.piece_lit)[0]]
        for _, p, tsel, vs, used, Th, faces in sorted(cand, key=lambda c: -c[0]):
            alive[tsel] = False
            if faces > room and not full.piece_lit[p]:               # no triangles left for it
                left.append(p)
                continue
            part = tidy(*decimate(V0[vs][used], Th, faces, W0[vs][used], stiff=0.3))
            parts.append(part)
            room -= len(part[2])
            n_hull += 1
        # What was let go, gathered: pieces on one joint that touch become one lump (a neck of discs, a
        # spine of blocks, a row of small pouches), if the lump swallows nothing seen and is not mostly air.
        room += lumps
        pv = {p: np.unique(T0[full.piece == p]) for p in left}
        pj = {p: int(np.bincount(dom[pv[p]]).argmax()) for p in left}
        box = {p: (V0[pv[p]].min(0) - 0.012, V0[pv[p]].max(0) + 0.012) for p in left}
        groups = []
        todo = set(left)
        while todo:
            g = [todo.pop()]
            for q in g:
                for r in [r for r in todo if pj[r] == pj[q] and (box[r][0] < box[q][1]).all() and (box[q][0] < box[r][1]).all()]:
                    todo.discard(r)
                    g.append(r)
            if len(g) > 1:
                groups.append(g)
        made = []
        slim = {p: (lambda e: e[2] > 4.5 * e[1])(np.sort(V0[pv[p]].max(0) - V0[pv[p]].min(0))) for p in left}
        chain = {idx[n] for n in ('pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01') if n in idx}

        def lump(g, depth=0):
            """One lump of the pieces g, or, if that swallows something seen or is mostly air, of each half of them."""
            g = [p for p in g if not slim[p]]                        # (an aerial in a lump makes a spike of it)
            if len(g) < 2:
                return
            seen = float(full.piece_seen[g].sum())
            vs = np.unique(np.concatenate([pv[p] for p in g]))
            got = hull_of(V0[vs]) if seen >= 0.5 * L['gone'] else None
            what = f'{names[pj[g[0]]]} of {len(g)} ({seen * 1e4:.1f} cm2)'
            if got is None:
                DEBUG and log(f'     lump on {what}: too little seen, or flat')
                return
            used, Th, eq, volume = got
            lo, hi = V0[vs].min(0), V0[vs].max(0)
            near = np.nonzero(((full.seen_p > lo) & (full.seen_p < hi)).all(1) & ~np.isin(full.seen_piece, g))[0]
            inside = int(((full.seen_p[near] @ eq[:, :3].T + eq[:, 3]) < -0.015).all(1).sum()) if len(near) else 0
            own = sum(h[3] for h in (hull_of(V0[pv[p]]) for p in g) if h)
            if inside > 0.35 * max(int(np.isin(full.seen_piece, g).sum()), 1) or volume > 4.0 * max(own, 1e-9):
                DEBUG and log(f'     lump on {what}: swallows {inside} seen points, {volume / max(own, 1e-9):.1f} times its pieces in size: halved')
                if depth < 4:
                    c = np.array([V0[pv[p]].mean(0) for p in g])
                    k = int(np.argmax(c.max(0) - c.min(0)))
                    cut = np.median(c[:, k])
                    a, b = [p for p, x in zip(g, c[:, k]) if x <= cut], [p for p, x in zip(g, c[:, k]) if x > cut]
                    if a and b:
                        lump(a, depth + 1)
                        lump(b, depth + 1)
                return
            # (what joins head to chest to hips counts for more than its size: without it they float apart)
            made.append((seen * (4 if pj[g[0]] in chain else 1), vs, used, Th, int(np.clip(round(7 + 420 * seen), 6, 20)), what))

        for g in groups:
            lump(g)
        n_lump = 0
        for seen, vs, used, Th, faces, what in sorted(made, key=lambda c: -c[0]):
            DEBUG and log(f'     lump on {what}: {faces} faces, room {room}')
            if faces > room:
                continue
            part = tidy(*decimate(V0[vs][used], Th, faces, W0[vs][used], stiff=0.3))
            parts.append(part)
            room -= len(part[2])
            n_lump += 1
        how = f'{n_hull} of them as hulls, and {n_lump} lumps of smaller ones'
        budget = L['tris'] - sum(len(p[2]) for p in parts)

    # ---- thinner: the rest, less what is now buried, thinned to the triangles that are left
    rest = np.nonzero(alive)[0]
    if len(rest):
        allV = np.concatenate([V0] + [p[0] for p in parts])
        off = np.cumsum([len(V0)] + [len(p[0]) for p in parts])
        allT = np.concatenate([T0[rest]] + [p[2] + o for p, o in zip(parts, off)])
        hits = scan(allV, allT, full.lo, full.hi, pxm=360, views=48)[:len(rest)]
        deep = buried(T0[rest], hits == 0, L['rings'])
        rest = rest[~deep]
        t0 = time.time()
        used, Tr = np.unique(T0[rest], return_inverse=True)
        soup = tidy(*decimate(V0[used], Tr.reshape(-1, 3), max(budget, 4), W0[used], stiff=L['stiff']))
        parts.append(soup)
        log(f'  level {n}: {int(keep_piece.sum())} of {len(keep_piece)} pieces big enough to see, {how}; '
            f'the rest {len(rest) + int(deep.sum())} triangles, {int(deep.sum())} buried, thinned to {len(soup[2])} in {time.time() - t0:.0f} s')
    else:
        log(f'  level {n}: {int(keep_piece.sum())} of {len(keep_piece)} pieces big enough to see, {how}; nothing else')
    V = np.concatenate([p[0] for p in parts])
    W = np.concatenate([p[1] for p in parts])
    off = np.cumsum([0] + [len(p[0]) for p in parts])
    T = np.concatenate([p[2] + o for p, o in zip(parts, off)])

    # ---- a layout for its picture
    size = L['size']
    atlas = xatlas.Atlas()
    atlas.add_mesh(V.astype(np.float32), T.astype(np.uint32))
    co = xatlas.ChartOptions()
    co.max_cost = 4.0                                                # (bigger islands than the default: fewer seams to pad in a small picture)
    co.max_iterations = 2
    po = xatlas.PackOptions()
    po.resolution = size
    po.padding = 2
    po.bilinear = True
    po.rotate_charts = True
    atlas.generate(co, po)
    vmap, ind, uvs = atlas[0]
    assert len(ind) == len(T), 'xatlas changed the face count'
    uv_c = uvs[ind]                                                  # (m, 3, 2) each corner's place in the picture, 0..1
    cn = corner_normals(V, T, L['crease'])

    # ---- paint: each spot of the picture from the seen points of the full body near it
    t, b, _ = raster(uv_c * size, np.zeros((len(T), 3)), size, size)
    hit = t >= 0
    ti = t[hit]
    bb = b[hit].astype(float)
    p = (V[T[ti]] * bb[..., None]).sum(1)
    fn, _ = face_normals(V, T)
    nn = fn[ti]
    k = 12
    d, near = full.tree.query(p, k=k)
    agree = np.clip((full.seen_n[near] * nn[:, None, :]).sum(-1), 0, 1)
    w = np.exp(-(d / L['sigma']) ** 2) * (0.02 + agree ** 2)
    # nothing near enough to weigh in: the nearest point that faces the same way, wherever it is
    far = w.sum(1) < 1e-6
    best = np.argmin(d + 0.03 * (1 - agree), axis=1)
    w[far] = 0
    w[far, best[far]] = 1
    w /= w.sum(1, keepdims=True)
    pictures = []
    for img in (full.colour, full.orm, full.emis):
        val = (lookup(img, full.seen_uv[near.reshape(-1)]).reshape(len(p), k, 3) * w[..., None]).sum(1)
        out = np.zeros((size, size, 3), np.float32)
        out[hit] = val
        _, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)
        pictures.append(out[iy, ix])                                 # (the gutter round every island takes the nearest painted spot)
    log(f'  level {n}: {len(T)} triangles; {atlas.chart_count} islands in a {size} picture, {hit.mean() * 100:.0f}% of it used; '
        f'{far.mean() * 100:.1f}% of its spots lie more than {L["sigma"] * 3000:.0f} mm from anything seen')

    # ---- corners: one for each place, way of facing and place in the picture
    key = np.concatenate([T.reshape(-1, 1), np.round(cn.reshape(-1, 3) * 500), np.round(uv_c.reshape(-1, 2) * 65535)], 1)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    src_v = T.reshape(-1)[first]
    top = np.argsort(-W[src_v], axis=1)[:, :4]
    wt = np.take_along_axis(W[src_v], top, 1)
    wt[wt < 1e-4] = 0
    top[wt == 0] = 0
    mesh = dict(pos=V[src_v], nor=cn.reshape(-1, 3)[first], uv=uv_c.reshape(-1, 2)[first], joints=top,
                weights=wt / np.maximum(wt.sum(1, keepdims=True), 1e-12), tri=inv.reshape(-1, 3))
    return mesh, pictures


def write(full, n, mesh, pictures, out_path, name):
    m0 = full.material
    material = {
        'name': f'{name}_lod{n}',
        'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 1.0, 'roughnessFactor': 1.0},
        'emissiveTexture': {'index': 2}, 'emissiveFactor': m0.get('emissiveFactor', [1.0, 1.0, 1.0]),
    }
    if 'extensions' in m0:
        material['extensions'] = m0['extensions']
    images = [packed(p, full.webp, q) for p, q in zip(pictures, (90, 88, 90))]
    extras = {'unit': name, 'lod': n, 'triangles': int(len(mesh['tri']))}
    gltf.write_skinned(out_path, full.skel, mesh, material, images, f'{name}_lod{n}', extras)
    raw = gltf.Src(out_path)                                         # (the extensions used, named)
    used = list(material.get('extensions', {}))
    if full.webp:
        used.append('EXT_texture_webp')
        for t in raw.json['textures']:
            t['extensions'] = {'EXT_texture_webp': {'source': t['source']}}
    if used:
        raw.json['extensionsUsed'] = used
    o = gltf.Out()
    o.j = raw.json
    o.bin = bytearray(raw.bins[0])
    o.save(out_path)
    return os.path.getsize(out_path) / 1024


def main():
    args = sys.argv[1:]
    opt = {args[i][2:]: args[i + 1] for i in range(len(args) - 1) if args[i].startswith('--')}
    units = [a for i, a in enumerate(args) if not a.startswith('--') and not (i and args[i - 1].startswith('--'))]
    if not units:
        sys.exit('usage: lod.py <unit.glb>... [--tris 3000,800] [--size 512,256] [--out <folder>]')
    tris = [int(x) for x in opt['tris'].split(',')] if 'tris' in opt else None
    sizes = [int(x) for x in opt['size'].split(',')] if 'size' in opt else None
    for u in units:
        path = u
        name = os.path.splitext(os.path.basename(path))[0]
        out_dir = opt.get('out', os.path.dirname(path))
        t0 = time.time()
        full = Full(path)
        full.look()
        print(f'{name}: {len(full.T)} triangles in {full.piece.max() + 1} pieces; seen from {VIEWS} sides in {time.time() - t0:.0f} s: '
              f'{(full.hits > 0).mean() * 100:.0f}% of its triangles are ever seen, {len(full.seen_p)} seen points')
        for k, n in enumerate(sorted(LEVELS)):
            o = {}
            if tris:
                o['tris'] = tris[k]
            if sizes:
                o['size'] = sizes[k]
            mesh, pictures = level(full, n, o)
            out = os.path.join(out_dir, f'{name}_lod{n}.glb')
            kb = write(full, n, mesh, pictures, out, name)
            print(f'{os.path.relpath(out)}: {len(mesh["tri"])} triangles, {len(mesh["pos"])} corners, {len(full.skel.names)} joints, {kb:.0f} KB')


if __name__ == '__main__':
    main()
