# python bald.py <in.glb> <out.glb> [--above 0.08] [--min 0]: takes the hair pieces off a head.
#
# For a model whose hair is separate solids set on the skull (woman_coded: a fringe, a side lock and
# a bun). A piece counts as hair if it is not the body and its top stands more than `above` metres
# over the head joint: ears and a set-in nose end lower than that (4 to 5 cm), hair pieces reach
# the crown (12 to 15 cm). The skull under them must be whole; look at the result in clay.
# A model with its hair built into the skull (human_man) has no such pieces and is copied unchanged.
# --min: a piece with fewer welded corners than this is never hair. For a head with other tall
# pieces on it (an elf's ears stand 19 cm over the head joint): `--min 600` takes off only a hair
# shape made by hair.py, which has over a thousand corners.
#
# The first step of a hair style (hairsheet.py): the painter needs a bald head to draw hair on.
import sys
import numpy as np
from core import Model

args = sys.argv[1:]
above = float(args[args.index('--above') + 1]) if '--above' in args else 0.08
least = int(args[args.index('--min') + 1]) if '--min' in args else 0
src, dst = [a for i, a in enumerate(args) if not a.startswith('--') and not (i and args[i - 1].startswith('--'))][:2]
m = Model(src)
g = m.glb
lab, _ = m.pieces()
head_y = float(next(v for k, v in m.joints().items() if k.lower().endswith('head'))[1])
wpos = np.zeros((m.weld.max() + 1, 3)); wpos[m.weld] = m.pos
# (the body is the piece that runs from head to foot: a long head of hair can have more corners than it)
body = int(np.argmax([np.ptp(wpos[lab == c][:, 1]) for c in range(lab.max() + 1)]))
hair = [c for c in range(lab.max() + 1) if c != body and (lab == c).sum() >= least and wpos[lab == c][:, 1].max() > head_y + above]
gone_all = np.isin(lab[m.weld], hair)                          # per corner, over every primitive in turn
off = 0
for p in [p for me in g.json['meshes'] for p in me['primitives']]:
    n = g.json['accessors'][p['attributes']['POSITION']]['count']
    gone = gone_all[off:off + n]; off += n
    if not gone.any():
        continue
    tri = g.acc(p['indices']).reshape(-1, 3).astype(np.int64)
    tri = tri[~gone[tri].any(1)]
    remap = np.cumsum(~gone) - 1
    g.set_prim(p, {name: g.acc(a)[~gone] for name, a in p['attributes'].items()}, remap[tri].astype(np.uint32))
g.save(dst)
print(f'{len(hair)} hair pieces off, {int(gone_all.sum())} corners' if hair else 'no hair pieces found: copied unchanged')
