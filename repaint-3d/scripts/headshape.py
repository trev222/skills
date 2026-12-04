# python headshape.py <in.glb> <out.glb> [--slope 0.012] [--from 0.068] [--top 0.094] [--to 0.136] [--even 8]
#                                        [--spin 60] [--out 0.008] [--back 0]
#
# Two changes to the shape of a finished, painted head. Nothing is repainted: the paint rides on the
# corners. Made for the elf ranger men, whose head is the coded man's with tall ears added by another
# session. Run it LAST, on a finished file (bald or wearing hair): the paintings a character's hair is
# built from were made over photographs of the old shape, so the bald character hair.sh is given keeps that shape
# and hair.sh runs this at the end, with the flags in <hair folder>/finish_flags.
#
# --slope: the forehead leans back. The coded man's forehead stands straight up for 4 cm above the
#   brow ridge and then turns back sharply. Under full hair that corner is hidden; under sleek hair
#   that starts further back it shows as a block jutting out in front of the hair. Here every corner
#   in front of the head, the hair's too (so hair stays seated on the scalp it was built on), moves
#   back by an amount that grows from nothing at `from` (metres above the head joint: the top of the
#   brow ridge) to `slope` metres at `top` (the top of the straight wall) and dies away by `to`.
#   Normals lean with it. Ears and eyebrow blades are outside its reach.
#   --even: afterwards the skin of the upper forehead is evened out this many times (each corner
#   moved, front to back only, halfway to the middle of its neighbours and then as far out again,
#   which takes bumps off and leaves the curve): the rim where the scalp begins, a few millimetres
#   proud of the wall under it, showed as a band across the forehead. Moved halfway in only, the
#   whole forehead sank a further centimetre and looked receding.
# --spin: each tall ear turns about its own length by this many degrees, its edge by the head coming
#   forward and its free edge going back. The ears were built flat, facing the front: wide from the
#   front and a thin line from the side. Turned, the ear's inner face shows from the side.
#   --out moves the turned ear sideways off the skull (turned, its front edge would sink into the
#   head), --back moves it back.
# An ear is a small separate solid of the first part, on the head, taller than 12 cm.
# The file is marked as reshaped (extras.headshape, the flags used) and is refused a second time.
import sys
import numpy as np
from core import Model

argv = sys.argv[1:]
opt = {argv[i][2:]: float(argv[i + 1]) for i in range(len(argv) - 1) if argv[i].startswith('--')}
src, dst = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))][:2]
SLOPE, Y0, Y1, Y2 = opt.get('slope', 0), opt.get('from', 0.068), opt.get('top', 0.094), opt.get('to', 0.136)
SPIN, OUT, BACK, EVEN = opt.get('spin', 0), opt.get('out', 0), opt.get('back', 0), int(opt.get('even', 0))

m = Model(src)
g = m.glb; j = g.json
assert 'headshape' not in j.get('extras', {}), f"{src} has been reshaped already ({j['extras']['headshape']}): done twice, everything moves twice as far"
head = np.asarray(next(v for k, v in m.joints().items() if k.lower().endswith('head')), np.float64)
pos = m.pos.astype(np.float64).copy(); nor = m.nor.astype(np.float64).copy()
ease = lambda u: u * u * (3 - 2 * u)
said = []

# ---- the ears (found and turned on the shape as it came, before the forehead moves) ----
if SPIN:
    prims = [p for me in j['meshes'] for p in me['primitives']]
    n0 = j['accessors'][prims[0]['attributes']['POSITION']]['count']
    lab = m.pieces()[0][m.weld]
    for c in range(lab.max() + 1):
        idx = np.nonzero(lab == c)[0]
        e = pos[idx]
        if idx.max() >= n0 or len(e) > 400 or np.ptp(e[:, 1]) < 0.12 or e[:, 1].min() < head[1] - 0.03 or abs(e[:, 0].mean() - head[0]) < 0.05:
            continue
        mu = e.mean(0)
        _, v = np.linalg.eigh(np.cov((e - mu).T))
        side = np.sign(mu[0] - head[0])
        thin = v[:, 0] * np.sign(v[2, 0])                    # the face that looks forward
        wide = v[:, 1] * -side * np.sign(v[0, 1])            # across the ear, towards the head
        long_ = v[:, 2] * np.sign(v[1, 2])                   # root to tip
        a = np.radians(SPIN) * np.sign(np.cross(long_, wide) @ thin)      # the edge by the head goes forward
        K = np.array([[0, -long_[2], long_[1]], [long_[2], 0, -long_[0]], [-long_[1], long_[0], 0]])
        R = np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K
        pos[idx] = mu + (e - mu) @ R.T + np.array([side * OUT, 0, -BACK])
        nor[idx] = nor[idx] @ R.T
        said.append(f"ear {'left' if side > 0 else 'right'}: {len(idx)} corners turned {SPIN:.0f} degrees, {OUT * 1000:.0f} mm out")
    assert said, 'no ears found'

# ---- the forehead ----
if SLOPE:
    def back(p):
        q = p - head
        rise = np.clip((q[:, 1] - Y0) / (Y1 - Y0), 0, 1)
        fall = 1 - ease(np.clip((q[:, 1] - Y1) / (Y2 - Y1), 0, 1))
        across = 1 - ease(np.clip((np.abs(q[:, 0]) - 0.050) / 0.040, 0, 1))      # full across the forehead, none by the ears
        front = ease(np.clip((q[:, 2] - 0.025) / 0.040, 0, 1))                   # none behind the temples
        return SLOPE * np.where(q[:, 1] < Y1, rise, fall) * across * front
    f = back(pos)
    h = 0.0005
    grad = np.stack([(back(pos + h * np.eye(3)[k]) - back(pos - h * np.eye(3)[k])) / (2 * h) for k in range(3)], -1)
    nor = nor + grad * (nor[:, 2] / (1 - grad[:, 2]))[:, None]         # a normal under p -> p - f(p) z
    pos[:, 2] -= f
    said.append(f'forehead: {int((f > 0.0005).sum())} corners moved back, the furthest {f.max() * 1000:.1f} mm')

    if EVEN:
        prims = [p for me in j['meshes'] for p in me['primitives']]
        n0 = j['accessors'][prims[0]['attributes']['POSITION']]['count']
        lab = m.pieces()[0]
        skin = np.bincount(lab[m.weld[:n0]]).argmax()                 # the big solid of the first part: the body
        nw = m.weld.max() + 1
        first = np.zeros(nw, int); first[m.weld[::-1]] = np.arange(len(pos))[::-1]
        P = pos[first]
        q = P - head
        band = ease(np.clip((q[:, 1] - Y0 - 0.008) / 0.012, 0, 1)) * (1 - ease(np.clip((q[:, 1] - Y2 + 0.014) / 0.014, 0, 1)))
        wgt = band * (1 - ease(np.clip((np.abs(q[:, 0]) - 0.050) / 0.040, 0, 1))) * ease(np.clip((q[:, 2] - 0.025) / 0.040, 0, 1)) * (lab == skin)
        wt = m.weld[m.tri]
        e = np.unique(np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]], wt[:, [1, 0]], wt[:, [2, 1]], wt[:, [0, 2]]]), axis=0)
        cnt = np.bincount(e[:, 0], minlength=nw)

        def wnormals(P):
            fn = np.cross(P[wt[:, 1]] - P[wt[:, 0]], P[wt[:, 2]] - P[wt[:, 0]])
            acc = np.zeros((nw, 3))
            for k in range(3):
                np.add.at(acc, wt[:, k], fn)
            return acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
        before = wnormals(P); z0 = P[:, 2].copy()
        for _ in range(EVEN):
            for step in (0.5, -0.53):      # in, then out again: bumps go, the forehead's own curve stays
                mean = np.bincount(e[:, 0], P[e[:, 1], 2], minlength=nw) / np.maximum(cnt, 1)
                P[:, 2] += step * wgt * (mean - P[:, 2])
        pos[:, 2] += (P[:, 2] - z0)[m.weld]
        nor += (wnormals(P) - before)[m.weld] * (wgt[m.weld] > 0)[:, None]
        said.append(f'forehead evened {EVEN} times: {int((np.abs(P[:, 2] - z0) > 0.0005).sum())} corners moved, the furthest {np.abs(P[:, 2] - z0).max() * 1000:.1f} mm')

nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
off = 0
for p in [p for me in j['meshes'] for p in me['primitives']]:
    a = p['attributes']; n = j['accessors'][a['POSITION']]['count']
    g.put(a['POSITION'], pos[off:off + n].astype(np.float32))
    g.put(a['NORMAL'], nor[off:off + n].astype(np.float32)); off += n
j.setdefault('extras', {})['headshape'] = ' '.join(a for a in argv if a not in (src, dst))      # the mark that stops a second go
g.save(dst)
for s in said:
    print(s)
print('wrote', dst)
