# The colour key: what each flat colour of a plain model is made of. Used by finish.py and within.py.
#
# A model that is photographed in flat part colours (an empty `sheet_flags`, see references/characters.md) tells
# the painter what each part is by its colour. The same colours tell finish.py how much each part shines, what
# glows and whose edges are worn, if a key.json says so:
#   {"8f9a8f": {"name": "armour", "rough": 0.64, "metal": 0.06, "wear": 0.0025},
#    "7cf5ff": {"name": "visor glass", "rough": 0.3, "metal": 0, "glow": 0.8}, ...}
#   the colour        as the sheet's own picture has it, six hex digits (the model's base-colour picture times its factor)
#   rough, metal      0..1 (left out: 0.8 and 0)
#   glow              how strongly it is lit, 0..1 (0: not a light). It glows in its key colour, deepened, or in "light": "rrggbb"
#   wear              its sharp edges are drawn as bright bare metal this wide, in metres (0.002 to 0.005)
#   shade             how much of its paint's brightness it keeps (0.5 for the inside of a hood, seen only in its own shadow)
# A colour the model has and the key has not is taken as the nearest one within 8 of 255, or else as matt and plain.
import json
import re
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

DEFAULT = dict(name='-', rough=0.8, metal=0.0, glow=0.0, wear=0.0, shade=1.0)


class Parts:
    """A parts list (propfromglb.py) as the plain model: what finish.py asks of a Model, without a glb."""

    def __init__(self, path):
        parts = [p for p in json.load(open(path))['parts'] if not p['map']]
        P = [np.array(p['pos'], float).reshape(-1, 3) for p in parts]
        off = np.cumsum([0] + [len(p) for p in P])
        self.pos = np.concatenate(P)
        self.nor = np.concatenate([np.array(p['nor'], float).reshape(-1, 3) for p in parts])
        self.tri = np.concatenate([np.array(p['idx'], int).reshape(-1, 3) + o for p, o in zip(parts, off)])
        self.flat = np.concatenate([np.tile([p['color'] >> 16 & 255, p['color'] >> 8 & 255, p['color'] & 255], (len(p['idx']) // 3, 1)) for p in parts]).astype(float)
        _, w = np.unique(np.round(self.pos, 5), axis=0, return_inverse=True)
        self.weld = w.reshape(-1)
        n = np.cross(self.pos[self.tri[:, 1]] - self.pos[self.tri[:, 0]], self.pos[self.tri[:, 2]] - self.pos[self.tri[:, 0]])
        self.fnor = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def rgb(h):
    h = h.lstrip('#')
    if not re.fullmatch('[0-9a-fA-F]{6}', h):
        raise SystemExit(f'key: "{h}" is not a colour of six hex digits')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def flat_colours(m):
    """Each triangle's plain colour, 0..255: the model's own picture at the triangle's middle."""
    if hasattr(m, 'flat'):
        return m.flat
    out = np.zeros((len(m.tri), 3))
    uv = m.uv[m.tri].mean(1) % 1.0
    mats = m.glb.json['materials']
    for k in np.unique(m.mat):
        s = m.mat == k
        pbr = mats[k].get('pbrMetallicRoughness', {})
        f = np.array(pbr.get('baseColorFactor', [1, 1, 1, 1])[:3], float)
        f = np.where(f <= 0.0031308, f * 12.92, 1.055 * f ** (1 / 2.4) - 0.055)
        col = np.ones((s.sum(), 3))
        if 'baseColorTexture' in pbr:
            im = np.asarray(m.glb.image(m.glb.json['textures'][pbr['baseColorTexture']['index']]['source']).convert('RGB'), float) / 255
            h, w = im.shape[:2]
            col = im[np.minimum((uv[s, 1] * h).astype(int), h - 1), np.minimum((uv[s, 0] * w).astype(int), w - 1)]
        out[s] = np.round(col * f * 255)
    return out


def read(path, m):
    """The key's entries (the last is the plain default) and each triangle's number in them."""
    j = json.load(open(path)) if path else {}
    entries, cols = [], []
    for h, e in j.items():
        cols.append(rgb(h))
        entries.append({**DEFAULT, **e, 'light': rgb(e['light']) / 255 if 'light' in e else (cols[-1] / 255) ** 2.2})
    entries.append({**DEFAULT, 'light': np.ones(3)})
    flat = flat_colours(m)
    which = np.full(len(m.tri), len(entries) - 1)
    if cols:
        d = np.abs(flat[:, None] - np.array(cols)[None]).max(2)
        near = d.argmin(1)
        ok = d[np.arange(len(d)), near] <= 8
        which[ok] = near[ok]
        if (~ok).any():
            lost, n = np.unique(flat[~ok].astype(int), axis=0, return_counts=True)
            print('not in the key, taken as matt and plain: ' + ', '.join(f'#{a:02x}{b:02x}{c:02x} ({k} triangles)' for (a, b, c), k in sorted(zip(lost.tolist(), n.tolist()), key=lambda x: -x[1])[:6]))
    return entries, which


def solids(m, which):
    """The parts of a model: each separate solid, cut where its plain colour changes. A number for each triangle."""
    n = m.weld.max() + 1
    wt = m.weld[m.tri]
    e = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]]])
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    _, part = np.unique(np.stack([lab[wt[:, 0]], which], 1), axis=0, return_inverse=True)
    return part.reshape(-1)
