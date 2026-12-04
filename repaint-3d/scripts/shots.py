# python shots.py <out.png> <glb>... [--head] [--yaws 0,45,135,180,270] [--flat] [--clay] [--spread]
# Check pictures of models side by side, with no browser: one row a model, turned through the yaws
# (0 = from the front), the full figure or the head close. They use this folder's own soft light and
# smooth shading, so they show the paint and the shape, not the final look in a game.
#   --flat    no light at all: the colour picture as it is (is a fault paint, or light?)
#   --clay    no paint at all: plain grey (is a fault shape, or paint?)
#   --spread  a character with its arms straight out and legs apart: what hides under the arms
import sys, math, numpy as np
from core import Model, View, render_view, save
a = sys.argv[1:]
head = '--head' in a
kw = dict(flat='--flat' in a)
if '--clay' in a:
    kw['clay'] = (0.74, 0.74, 0.76)
yaws = [float(x) for x in a[a.index('--yaws') + 1].split(',')] if '--yaws' in a else [0, 40, 90, 140, 180, 270, 320]
files = [x for x in a[1:] if x.endswith('.glb')]
if not a or a[0].endswith('.glb') or a[0].startswith('--') or not files:
    sys.exit('usage: shots.py <out.png> <model.glb>... [--head] [--yaws 0,45,180] [--flat] [--clay] [--spread]   (the picture to write comes first)')
rows = []
for f in files:
    m = Model(f)
    if '--spread' in a:
        m.pos = m.spread()
        fn = np.cross(m.pos[m.tri[:, 1]] - m.pos[m.tri[:, 0]], m.pos[m.tri[:, 2]] - m.pos[m.tri[:, 0]])
        acc = np.zeros((m.weld.max() + 1, 3))
        for k in range(3):
            np.add.at(acc, m.weld[m.tri[:, k]], fn)
        m.smooth = (acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12))[m.weld]
    lo, hi = m.pos.min(0), m.pos.max(0)
    if head:
        ny = float(next(v for k, v in m.joints().items() if k.lower().endswith('head'))[1])
        hv = m.pos[m.pos[:, 1] > ny - 0.06]; lo, hi = hv.min(0), hv.max(0)
        w = h = 420
        s = (h - 60) / max(hi - lo)
    else:                              # the whole thing in sight: a wide piece, or arms spread, sets the scale
        h = 760
        across = max(hi[0] - lo[0], hi[2] - lo[2])
        w = 760 if across > 0.55 * (hi[1] - lo[1]) else 400
        s = min((h - 30) / max(hi[1] - lo[1], 0.01), (w - 30) / max(across, 0.01))
    c = (lo + hi) / 2
    row = []
    for y in yaws:
        r = math.radians(y)
        narrow = not head and w == 400 and abs(math.sin(r)) >= 0.8
        v = View('v', (-math.sin(r), -0.12 if not head else 0.0, -math.cos(r)), c, s, (0, 0, 260 if narrow else w, h))
        img, _ = render_view(m, v, **kw)
        row.append(img)
    rows.append(np.concatenate(row, 1))
W = max(r.shape[1] for r in rows)
save(np.concatenate([np.pad(r, ((0, 0), (0, W - r.shape[1]), (0, 0)), constant_values=1) for r in rows], 0), a[0])
print('wrote', a[0])
