# python baldskull.py <in.glb> <bald guide.glb> <hair mask.png> <out.glb>
#
# Makes a head bald whose hair is modelled into its skull (human_man: the quiff, the sides and the
# back are the head's own surface, so bald.py finds no pieces to take off, and hair.py needs a bald
# head to build styles on).
#
# The guide is another model of the same character, bald, on the same skeleton (man_bald.glb, the
# Tripo man without hair). The hair mask is the tint picture beside the model (red where the skin
# picture is hair), in the model's own layout. Every corner the mask calls hair is drawn in along
# its line from the middle of the head until it lies on the guide's skull. The two heads do not
# agree to the millimetre, so the guide is first shifted in or out to meet this head's own skin
# along the hairline (forehead, temples, nape), smoothly in between. A corner is never moved
# outwards. Only places change: corners, triangles, layout and weights are as they were, so the
# hair in the colour picture is now paint on a bald head, for the painter to take off.
import sys
import numpy as np
from PIL import Image
from core import Model, sample

src, guide, mask_p, dst = sys.argv[1:5]
m = Model(src); t = Model(guide)
g = m.glb; j = g.json
J = {k.lower(): v for k, v in m.joints().items()}; Jt = {k.lower(): v for k, v in t.joints().items()}
head = next(v for k, v in J.items() if k.endswith('head'))
shift = head - next(v for k, v in Jt.items() if k.endswith('head'))      # the guide's head brought onto this one's
tp = t.pos + shift

# ---- which corners are hair (by the mask), as welded places so split corners move as one ----
mask = np.asarray(Image.open(mask_p).convert('RGB'), np.float32) / 255
uv = m.uv % 1.0
red = sample(mask, uv[:, 0] * mask.shape[1], uv[:, 1] * mask.shape[0])[:, 0]
lab, body = m.pieces()
nw = m.weld.max() + 1
wpos = np.zeros((nw, 3)); wpos[m.weld] = m.pos
# (the mask alone misses the lighter locks on top, so the skin picture's own colour counts too:
# above the brows anything dark is hair; lower down only behind the face, where nothing else is dark)
skin = list(m.textures().values())[0]
dark = sample(skin, uv[:, 0] * skin.shape[1], uv[:, 1] * skin.shape[0]) @ np.array([0.3, 0.59, 0.11]) < 0.45
hair = np.zeros(nw, bool)
is_hair = (red > 0.06) | (dark & ((m.pos[:, 1] > head[1] + 0.085) | (m.pos[:, 2] < head[2] + 0.02)))
np.logical_or.at(hair, m.weld, is_hair & (m.pos[:, 1] > head[1] - 0.03))
hair &= lab == body
wt = m.weld[m.tri]
for _ in range(1):                                             # a corner ringed by hair is hair (the mask is sampled at corners only)
    cnt = np.zeros(nw); tot = np.zeros(nw)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        np.add.at(cnt, wt[:, a], hair[wt[:, b]]); np.add.at(tot, wt[:, a], 1)
        np.add.at(cnt, wt[:, b], hair[wt[:, a]]); np.add.at(tot, wt[:, b], 1)
    hair |= (cnt == tot) & (tot > 0) & (wpos[:, 1] > head[1] + 0.06) & (lab == body)
edge = np.zeros(nw, bool)                                      # skin corners that touch hair: the hairline
for a, b in ((0, 1), (1, 2), (2, 0)):
    np.logical_or.at(edge, wt[:, a], hair[wt[:, b]]); np.logical_or.at(edge, wt[:, b], hair[wt[:, a]])
edge &= ~hair & (lab == body)

# ---- the guide's skull along each corner's line from the middle of the head ----
C = np.array([0.0, head[1] + 0.065, head[2] - 0.005])
tsel = (tp[t.tri][..., 1] > head[1] - 0.06).any(1)
A, B, D = (tp[t.tri[tsel]][:, k] for k in range(3))


def reach(dirs):
    """How far from C the guide's outer surface lies along each direction (nan where it is not met)."""
    e1, e2 = B - A, D - A
    out = np.full(len(dirs), np.nan)
    for i, d in enumerate(dirs):
        p = np.cross(d, e2); det = (e1 * p).sum(1)
        ok = np.abs(det) > 1e-14
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = C - A; u = (s * p).sum(1) * inv
        q = np.cross(s, e1); v = (q @ d) * inv
        dist = (e2 * q).sum(1) * inv
        good = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (dist > 0.02) & (dist < 0.25)
        if good.any():
            out[i] = dist[good].max()
    return out


idx = np.nonzero(hair | edge)[0]
vec = wpos[idx] - C
r_old = np.linalg.norm(vec, axis=1); dirs = vec / r_old[:, None]
r_g = reach(dirs)
is_edge = edge[idx] & np.isfinite(r_g)
is_hair = hair[idx]
gap = r_old[is_edge] - r_g[is_edge]                            # this head's skin against the guide's, along the hairline
gap = np.clip(gap, -0.04, 0.04)
ang = np.arccos(np.clip(dirs[is_hair] @ dirs[is_edge].T, -1, 1))
w = 1 / np.maximum(ang, 0.02) ** 3
fit = (w * gap).sum(1) / w.sum(1)                              # the guide shifted to meet the hairline, smoothly in between
r_new = r_old[is_hair].copy()
want = r_g[is_hair] + fit
ok = np.isfinite(want)
r_new[ok] = np.minimum(r_old[is_hair][ok], want[ok])
hi = idx[is_hair]
new = wpos.copy()
new[hi] = C + dirs[is_hair] * r_new[:, None]
for _ in range(6):                                             # the skull's own surface is smooth: even out what the hair's folds left
    acc = np.zeros((nw, 3)); cnt = np.zeros(nw)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        np.add.at(acc, wt[:, a], new[wt[:, b]]); np.add.at(cnt, wt[:, a], 1)
        np.add.at(acc, wt[:, b], new[wt[:, a]]); np.add.at(cnt, wt[:, b], 1)
    avg = acc / np.maximum(cnt, 1)[:, None]
    rr = np.linalg.norm(avg[hi] - C, axis=1)                   # only its distance from the middle is evened, not its place on the skull
    cur = np.linalg.norm(new[hi] - C, axis=1)
    new[hi] = C + dirs[is_hair] * np.minimum(0.5 * cur + 0.5 * rr, r_old[is_hair])[:, None]
moved = np.linalg.norm(new - wpos, axis=1)

# ---- written back: places, and normals smoothed over the new shape ----
pos = new[m.weld]
fn = np.cross(pos[m.tri[:, 1]] - pos[m.tri[:, 0]], pos[m.tri[:, 2]] - pos[m.tri[:, 0]])
old_fn = np.cross(m.pos[m.tri[:, 1]] - m.pos[m.tri[:, 0]], m.pos[m.tri[:, 2]] - m.pos[m.tri[:, 0]])
on_hair = hair[wt].any(1)
cen = pos[m.tri].mean(1) - C
flipped = on_hair & ((fn * cen).sum(1) < 0) & ((old_fn * (m.pos[m.tri].mean(1) - C)).sum(1) > 0)
wn = np.zeros((nw, 3))
for k in range(3):
    np.add.at(wn, wt[:, k], fn)
wn /= np.maximum(np.linalg.norm(wn, axis=1, keepdims=True), 1e-12)
off = 0
for p in [p for me in j['meshes'] for p in me['primitives']]:
    at = p['attributes']; n = j['accessors'][at['POSITION']]['count']
    sl = slice(off, off + n); off += n
    was = g.acc(at['POSITION'])
    g.put(at['POSITION'], pos[sl].astype(was.dtype))
    if 'NORMAL' in at:
        nor = g.acc(at['NORMAL']).astype(np.float64)
        mv = hair[m.weld[sl]]
        nor[mv] = wn[m.weld[sl]][mv]
        g.put(at['NORMAL'], nor.astype(np.float32))
g.save(dst)
print(f'{int(hair.sum())} hair places drawn in onto the skull, by {moved[hi].mean() * 1000:.1f} mm on average and {moved.max() * 1000:.1f} at most; '
      f'{int(is_edge.sum())} hairline places, this skin {gap.mean() * 1000:+.1f} mm off the guide there; '
      f'top of the head {wpos[:, 1].max():.3f} -> {new[:, 1].max():.3f}; {int(flipped.sum())} triangles turned over')
