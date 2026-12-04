# python ears.py <style.glb> <bald.glb> <out.glb> [--paint 1] [--shape 1] [--deep 0.015] [--behind 0.002]
#                 [--edge 0.012] [--skin 0] [--stray 4]
#
# Long ears kept clear of the hair. A long ear stands in front of the hair and is always in sight,
# and a finished style (out.glb of hair.sh, or a tint of it) leaves two kinds of mark on it:
#   paint: flecks and patches of hair colour on the ear's own skin. The second painting shows hair
#          just behind the ear's edge, and a pixel or two of it lands on the ear; and skin no view
#          shows keeps the hair colour hair.py gave it.
#   shape: where hair lies right behind an ear, the hair's surface runs almost along the ear's face,
#          and its coarse triangles poke through it: a wedge of hair in the hollow of the ear with the
#          rim and the lobe standing out of it as prongs, a ragged edge where the ear leaves the hair.
# Both are mended here, with no painting:
#   paint: every spot of the ears takes the bald character's paint again.
#   shape: each ear is looked at from the side its outer face looks to. Hair that stands in front of
#          that face is taken patch by patch. A patch that lies close on the face (six tenths of it
#          within `deep` metres) is pushed straight back to just behind the ear (`behind` metres
#          behind its inner face), all of it. Its triangles are cut small first (no edge longer than
#          `edge`), so that only the hair at the ear moves: the hair gains triangles; its picture,
#          its weights and the rest of its shape stay.
#          A patch that is mostly further out than `deep` is left, all of it: that is hair worn over
#          the ear (a braid across it, a thick fall in front of it) or a mass nearer the face that
#          only overlaps the ear from that side, and pushing it back would dent it.
#          A small island of hair left hanging by pushed corners alone (the tip of a spike whose foot
#          went behind the ear, standing through the ear as a thorn) is folded away onto them, if it
#          has no more than `stray` cm2 of surface of its own.
# --skin 0.001: for an ear whose root lies behind the cheek. Seen from the side such an ear's face
#          looks to, its root is behind the cheek's skin. Hair lying on that skin
#          is not on the ear, and pushed behind the ear it goes under the skin and leaves a ragged
#          bare patch in front of the ear. With --skin, the ear's face counts only where it is in
#          sight past the head's skin, and pushed hair stops that many metres above the skin instead
#          of going under it. A few tenths of a cm2 can then stay in front of the ear's front edge
#          (the line printed for each ear says how much). 0, the default, leaves the skin out of it.
#   <style.glb>  the character wearing a finished style: the body first, the hair as a part of its own
#   <bald.glb>   the bald character the style was built on (the ears' own paint is read from it)
# Ears are found as hair.py's makers leave them: small solids of their own at the two sides of the
# head. A body whose ears are one skin with the head has none to find, and nothing is done.
# --paint 0 / --shape 0: leave that half out.
# Not for ears a style is meant to hide: a short human ear under hair that covers it keeps its
# hair colour for a reason (where its tip pokes through, it does not show).
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from core import Model, raster
from glbio import Glb

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 3:
    sys.exit('usage: ears.py <style.glb> <bald.glb> <out.glb> [--paint 1] [--shape 1] [--deep 0.015] [--behind 0.002] [--edge 0.012] [--skin 0] [--stray 4]')
src, bald_p, dst = args[:3]
PAINT, SHAPE = float(opt.get('paint', 1)) > 0, float(opt.get('shape', 1)) > 0
DEEP, BEHIND = float(opt.get('deep', 0.015)), float(opt.get('behind', 0.002))
PX = 2000.0            # the ear is looked at this many pixels a metre
AHEAD = 0.0005         # hair counts as in front of the ear's face from this far in front of it
EDGE = float(opt.get('edge', 0.012))   # hair triangles on an ear are cut until no edge is longer than this
SHARE = 0.6            # a patch of hair in front of an ear is moved if this much of it is within `deep` of the face
STRAY = float(opt.get('stray', 4.0))   # an island of hair left hanging by pushed corners alone is folded away if it has no more surface of its own than this (cm2)
SKIN = float(opt.get('skin', 0))       # pushed hair stops this far above the head's skin (0: it may go under it, as at first)

g, b = Glb(src), Glb(bald_p)
gj = g.json
ps = g.prims()
body = ps[0]
hairs = [p for p in ps[1:] if gj['materials'][p['mat']].get('name') == 'hair'] or ps[1:2]
assert hairs, f'{src} has no hair part: it should be the out.glb of hair.sh'
hair = hairs[0]
bbody = b.prims()[0]
assert len(body['uv']) == len(bbody['uv']) and np.abs(body['uv'] - bbody['uv']).max() < 1e-4, \
    f'{src} does not share the bald character\'s body layout'
img_of = lambda glb, p: glb.json['textures'][glb.json['materials'][p['mat']]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
head = np.array(next(v for k, v in Model(src).joints().items() if k.lower().endswith('head')), float)


def weld(pos):
    """Corners that share a place count as one."""
    _, w = np.unique(np.round(pos, 5), axis=0, return_inverse=True)
    return w.reshape(-1)


def joined(n, pairs):
    """Which group each of n things is in, given pairs that belong together."""
    return connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(n, n)), directed=False)[1]


# ---- the ears: small solids of their own at the head's two sides ----
bw = weld(body['pos'])
wt = bw[body['tri']]
lab = joined(bw.max() + 1, np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]]))[bw]
ears = []
for piece in np.unique(lab):
    s = lab == piece
    c = body['pos'][s].mean(0)
    # (not the body, not an eye or a tooth near the middle, not a brow blade or a tusk in front)
    if s.sum() > 600 or abs(c[0] - head[0]) < 0.035 or not (head[1] - 0.03 < c[1] < head[1] + 0.25) or c[2] > head[2] + 0.03:
        continue
    if s.sum() == np.bincount(lab).max():
        continue
    ears.append(s)
if not ears:
    sys.exit('no ears found as solids of their own at the sides of the head: nothing done')
is_ear = np.any(ears, 0)
main = lab == np.bincount(lab).argmax()                              # the body itself, without its small solids

# ---- paint: the ears' own, as the bald character has it ----
if PAINT:
    im = g.image(img_of(g, body)).convert('RGB'); T = im.size[0]
    skin = np.asarray(im).copy()
    bare = np.asarray(b.image(img_of(b, bbody)).convert('RGB').resize(im.size, Image.LANCZOS))
    te = is_ear[body['tri']].all(1)
    cover = lambda tri: raster((body['uv'] * T)[tri], np.zeros((len(tri), 3)), T, T)[0] >= 0
    e, rest = cover(body['tri'][te]), cover(body['tri'][~te])
    mask = ndimage.binary_dilation(e, iterations=6) & ~(rest & ~e)      # (and the margin round the ears' islands)
    was = (np.abs(skin[e].astype(int) - bare[e]).max(1) > 25).mean()
    skin[mask] = bare[mask]
    g.set_image(img_of(g, body), Image.fromarray(skin))
    print(f'paint: {was * 100:.1f}% of the ears\' skin was not the bald character\'s: put back')

# ---- shape: hair close in front of an ear's outer face goes behind the ear ----
def halve(A, T, cut):
    """Triangles cut smaller. cut (len(T), 3): which of each triangle's edges (0-1, 1-2, 2-0) get a new corner
    at their middle. A: what each corner carries (name -> array). Gives back the triangles."""
    n = len(A['POSITION'])
    E = np.stack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], 1)
    pair = np.sort(E, 2)
    uniq, inv = np.unique((pair[..., 0] * n + pair[..., 1])[cut], return_inverse=True)   # one new corner for each pair of corners
    ca, cb = uniq // n, uniq % n
    mid = np.full(cut.shape, -1); mid[cut] = n + inv.reshape(-1)
    for k in list(A):
        if k not in ('JOINTS_0', 'WEIGHTS_0'):
            A[k] = np.concatenate([A[k], ((A[k][ca].astype(np.float64) + A[k][cb]) / 2).astype(A[k].dtype)])
    if 'JOINTS_0' in A:                                                        # (the two ends' bones, half each; the four that pull hardest)
        J, Wt = A['JOINTS_0'], A['WEIGHTS_0']
        Jn = np.zeros((len(ca), J.shape[1]), J.dtype); Wn = np.zeros((len(ca), Wt.shape[1]))
        for i, (x, y) in enumerate(zip(ca, cb)):
            acc = {}
            for jo, we in zip(np.concatenate([J[x], J[y]]), np.concatenate([Wt[x], Wt[y]]).astype(np.float64) / 2):
                if we > 0:
                    acc[int(jo)] = acc.get(int(jo), 0.0) + we
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:J.shape[1]]
            full = (float(Wt[x].sum()) + float(Wt[y].sum())) / 2 / max(sum(w for _, w in top), 1e-12)
            for k, (jo, we) in enumerate(top):
                Jn[i, k] = jo; Wn[i, k] = we * full
        A['JOINTS_0'] = np.concatenate([J, Jn])
        A['WEIGHTS_0'] = np.concatenate([Wt, np.round(Wn).astype(Wt.dtype) if Wt.dtype.kind in 'ui' else Wn.astype(Wt.dtype)])
    out = []
    for c, m_ in zip(T, mid):
        k = int((m_ >= 0).sum())
        if k == 0:
            out.append(c)
        elif k == 3:
            out += [(c[0], m_[0], m_[2]), (m_[0], c[1], m_[1]), (m_[2], m_[1], c[2]), (m_[0], m_[1], m_[2])]
        elif k == 1:
            i = int(np.argmax(m_ >= 0))
            out += [(c[i], m_[i], c[(i + 2) % 3]), (m_[i], c[(i + 1) % 3], c[(i + 2) % 3])]
        else:
            i = int(np.argmin(m_ >= 0))                                        # the one edge left whole runs from p to q
            p_, q_, r_ = c[i], c[(i + 1) % 3], c[(i + 2) % 3]
            out += [(r_, m_[(i + 2) % 3], m_[(i + 1) % 3]), (p_, q_, m_[(i + 1) % 3]), (p_, m_[(i + 1) % 3], m_[(i + 2) % 3])]
    return np.array(out, np.int64)


if SHAPE:
    at = hair['prim']['attributes']
    A = {k: g.acc(v) for k, v in at.items()}
    HT = hair['tri'].copy()
    first = A['POSITION'].astype(np.float64)
    n_tri = len(HT)
    for s in ears:
        P = body['pos'][s]; c = P.mean(0)
        side = 'left' if c[0] > head[0] else 'right'
        # the ear's own directions: o out of its outer face, d along it to the tip, e across it
        _, V = np.linalg.eigh(np.cov((P - c).T))
        away = c - head; away[1] = 0
        o = V[:, 0] * (np.sign(V[:, 0] @ away) or 1.0)
        d = V[:, 2] * (np.sign(V[:, 2][1]) or 1.0)
        e = np.cross(o, d)
        flat = lambda X: (np.stack([(X - c) @ e, (X - c) @ d], 1), (X - c) @ o)
        pe, se = flat(body['pos'])
        pad = 0.03
        org = pe[s].min(0) - pad
        W, H = (np.ceil((pe[s].max(0) - org + pad) * PX)).astype(int)
        et = body['tri'][s[body['tri']].all(1)]
        t0, _, z0 = raster(((pe - org) * PX)[et], -se[et], W, H)
        foot = t0 >= 0                                               # the ear, seen from the side its face looks to
        outer = np.where(foot, -z0, 0.0)                             # how far out its outer face is
        inner = np.where(foot, raster(((pe - org) * PX)[et], se[et], W, H)[2], 0.0)   # and its inner face
        _, (iy, ix) = ndimage.distance_transform_edt(~foot, return_indices=True)
        inner = inner[iy, ix]                                        # (beside the ear: as at the nearest of it)
        face, lift = foot, np.full((H, W), -np.inf)
        if SKIN > 0:
            # the head's own skin, seen from the same side. An ear turned out from the head has its root behind the
            # cheek from there: hair lying on that skin is not on the ear, and pushed back it left a ragged patch of
            # bare skin in front of the ear. So the ear's face counts only where it is in sight past the skin, and
            # hair that is pushed stops on the skin where behind the ear would be under it.
            xy = (pe - org) * PX
            bt = body['tri'][main[body['tri']].all(1)]
            bt = bt[(xy[bt][..., 0].max(1) > 0) & (xy[bt][..., 0].min(1) < W) & (xy[bt][..., 1].max(1) > 0) & (xy[bt][..., 1].min(1) < H)]
            t1, _, z1 = raster(xy[bt], -se[bt], W, H)
            skin_at = np.where(t1 >= 0, -z1, -np.inf)
            face = foot & (outer > skin_at)
            lift = np.where(face, np.minimum(skin_at + SKIN, outer - 0.001), skin_at + SKIN)

        def ahead(Q, T, where=None, reach=None):
            """Hair in front of the ear's face. The nearest of it, pixel by pixel: how far in front (inf: none).
            And, given `where` (pixels), which triangles stand in front of the face there."""
            ph, sh = flat(Q)
            xy = (ph - org) * PX
            lo, hi = xy[T].min(1), xy[T].max(1)
            near = np.full((H, W), np.inf); there = np.zeros(len(T), bool)
            for t in np.nonzero((hi[:, 0] > 0) & (lo[:, 0] < W) & (hi[:, 1] > 0) & (lo[:, 1] < H))[0]:
                a, b_, c_ = xy[T[t]]
                det = (b_[0] - a[0]) * (c_[1] - a[1]) - (b_[1] - a[1]) * (c_[0] - a[0])
                x0, x1 = max(int(np.floor(lo[t, 0])), 0), min(int(np.ceil(hi[t, 0])), W - 1)
                y0, y1 = max(int(np.floor(lo[t, 1])), 0), min(int(np.ceil(hi[t, 1])), H - 1)
                if abs(det) < 1e-9 or x1 < x0 or y1 < y0:
                    continue
                X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
                w1 = ((X - a[0]) * (c_[1] - a[1]) - (Y - a[1]) * (c_[0] - a[0])) / det
                w2 = ((b_[0] - a[0]) * (Y - a[1]) - (b_[1] - a[1]) * (X - a[0])) / det
                w0 = 1 - w1 - w2
                sl = (slice(y0, y1 + 1), slice(x0, x1 + 1))
                far = w0 * sh[T[t, 0]] + w1 * sh[T[t, 1]] + w2 * sh[T[t, 2]] - outer[sl]
                far = np.where((w0 >= 0) & (w1 >= 0) & (w2 >= 0) & face[sl] & (far > AHEAD), far, np.inf)
                near[sl] = np.minimum(near[sl], far)
                if where is not None:
                    there[t] = (where[sl] & (far < (3 * DEEP if reach is None else reach))).any()   # (not a mass far out that only overlaps it from this side)
            return near, there

        cm2 = lambda mask: mask.sum() / PX ** 2 * 1e4
        near = ahead(A['POSITION'].astype(np.float64), HT)[0]
        # patch by patch: one that lies close on the face goes behind the ear, all of it; one that is mostly
        # thicker hair stays, all of it (trimmed where it thins out, its edge came out as ragged steps)
        patch, n = ndimage.label(np.isfinite(near))
        thin = np.zeros((H, W), bool); left = 0.0
        for k in range(1, n + 1):
            p = patch == k
            if (near[p] <= DEEP).mean() >= SHARE:
                thin |= p
            else:
                left += cm2(p)
        if not thin.any():
            print(f'{side} ear: no hair lying close on its face' + (f' ({left:.1f} cm2 of it under thicker hair, left)' if left else ''))
            continue
        # the triangles there are cut small first, so that what moves is the hair at the ear and no more:
        # a big triangle would take a corner three centimetres off with it and dent the hair there
        def push(pick):
            """The triangles pick() names are cut small, then their corners go behind the ear. Gives back which corners moved, and the furthest."""
            global HT
            close = pick()
            for _ in range(6):
                Q = A['POSITION'].astype(np.float64)
                hw = weld(Q)
                E = np.stack([HT[:, [0, 1]], HT[:, [1, 2]], HT[:, [2, 0]]], 1)
                key = np.sort(hw[E], 2); key = key[..., 0] * (hw.max() + 1) + key[..., 1]      # (an edge is the same edge on both sides of a seam)
                long_ = np.linalg.norm(Q[E[..., 0]] - Q[E[..., 1]], axis=2) > EDGE
                cut = np.isin(key, key[close][long_[close]])
                if not cut.any():
                    break
                HT = halve(A, HT, cut)
                close = pick()
            Q = A['POSITION'].astype(np.float64)
            hw = weld(Q)
            mine = np.zeros(hw.max() + 1, bool); mine[hw[HT[close]].reshape(-1)] = True
            ph, sh = flat(Q)
            pix = np.clip(((ph - org) * PX).astype(int), 0, [W - 1, H - 1])
            cap = np.maximum(inner[pix[:, 1], pix[:, 0]] - BEHIND, lift[pix[:, 1], pix[:, 0]])
            go = mine[hw] & (sh > cap + 1e-6)
            Q[go] -= np.outer((sh - cap)[go], o)
            A['POSITION'] = Q.astype(A['POSITION'].dtype)
            return go, (float((sh - cap)[go].max()) if go.any() else 0.0)

        gone, furthest = push(lambda: ahead(A['POSITION'].astype(np.float64), HT, thin)[1])

        # then the islands: hair that now hangs on to the rest only by corners that went behind the ear. The tip of a
        # spike whose foot was pushed back stayed where it was and stood through the ear as a thorn. A small one
        # (`stray`) is folded away, onto the pushed corners it hangs by; a larger one is hair in its own right, and stays.
        Q = A['POSITION'].astype(np.float64)
        hw = weld(Q); wt = hw[HT]
        g_ = np.zeros(hw.max() + 1, bool); g_[hw[gone]] = True
        ed = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]])
        comp = joined(hw.max() + 1, ed[~g_[ed].any(1)])
        cross = ed[g_[ed[:, 0]] != g_[ed[:, 1]]]
        far_end, near_end = np.where(g_[cross[:, 0]], cross[:, 1], cross[:, 0]), np.where(g_[cross[:, 0]], cross[:, 0], cross[:, 1])
        place = np.zeros((hw.max() + 1, 3)); place[hw] = Q
        rest_ = np.bincount(comp[~g_]).argmax()                      # (the hair itself)
        area3 = np.linalg.norm(np.cross(Q[HT[:, 1]] - Q[HT[:, 0]], Q[HT[:, 2]] - Q[HT[:, 0]]), axis=1) / 2 * 1e4
        folded = 0
        for piece in np.unique(comp[far_end]):
            isle = (comp == piece) & ~g_
            if piece == rest_ or area3[isle[wt].all(1)].sum() > STRAY:   # (its own surface: not the skirt that ties it to the pushed corners)
                continue
            Q[isle[hw]] = place[near_end[comp[far_end] == piece]].mean(0)
            folded += int(isle[hw].sum())
        if folded:
            A['POSITION'] = Q.astype(A['POSITION'].dtype)
        after = ahead(A['POSITION'].astype(np.float64), HT)[0]
        print(f'{side} ear: hair lying on {cm2(thin):.1f} cm2 of its face pushed behind it ({int(gone.sum())} corners, the furthest '
              f'{furthest * 1000:.0f} mm' + (f', and {folded} of a spike left standing folded away' if folded else '') + f'); {cm2(np.isfinite(after) & thin):.1f} cm2 of that still in front'
              + (f'; {left:.1f} cm2 under thicker hair, left' if left else ''))
    Q = A['POSITION'].astype(np.float64)
    step = np.ones(len(Q), bool)
    step[:len(first)] = np.linalg.norm(Q[:len(first)] - first, axis=1) > 1e-7
    if step.any():
        # the new and the moved corners' normals, and their neighbours': as hair.py makes them, from the faces round each place
        hw = weld(Q)
        fn = np.cross(Q[HT[:, 1]] - Q[HT[:, 0]], Q[HT[:, 2]] - Q[HT[:, 0]])
        vn = np.zeros((hw.max() + 1, 3))
        for k in range(3):
            np.add.at(vn, hw[HT[:, k]], fn)
        by = np.zeros(hw.max() + 1, bool)
        by[hw[HT[step[HT].any(1)]].reshape(-1)] = True
        L = np.linalg.norm(vn, axis=1)
        new = by[hw] & (L[hw] > 1e-12)
        N = A['NORMAL'].astype(np.float64)
        N[new] = (vn / np.maximum(L, 1e-12)[:, None])[hw][new]
        # (a new corner on a sliver whose two sides face opposite ways has no such direction: it keeps the mean of its two ends', made unit)
        Ln = np.linalg.norm(N, axis=1); odd = step & ~new & (Ln > 1e-6)
        N[odd] /= Ln[odd][:, None]
        A['NORMAL'] = N.astype(A['NORMAL'].dtype)
        g.set_prim(hair['prim'], A, HT)
        print(f'hair: {n_tri} triangles, now {len(HT)}')

g.save(dst)
print('wrote', dst)
