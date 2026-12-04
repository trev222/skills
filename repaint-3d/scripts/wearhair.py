# python wearhair.py <bald character.glb> <style.glb> <the style's bald.glb> <out.glb> [--tol 0.002]
#
# Puts a finished hair style on another character with the same head: the same body in other
# clothes. So one style, painted once, is worn with every outfit, and one outfit with every style.
#   <style.glb>             out.glb of hair.sh: a bald character wearing the hair as a second part
#   <the style's bald.glb>  the bald character that style was built on (hair.sh's first argument)
#   <bald character.glb>    who is to wear it: bald, with the same head and the same skeleton
# A style is two things, and both go across:
#   - the hair itself: the second part, with its own picture and its own skin weights (long hair
#     goes with the neck and back as well as the head)
#   - hair painted on the skin: the hairline, and the scalp under the hair. Wherever the style's
#     skin picture differs from its bald character's, that difference is added at the same place
#     on this character's head. The two pictures are laid out differently, so places are matched
#     in space, not on the pictures.
# The hair becomes the character's second part (after the body, before a hat), marked as not body
# (_GARMENT, if the body has that mark) and with its material named `hair`, which is how wear.py
# knows what to tuck under a hat.
# For another colour, make the style again with hairpaint.py --tint (no new painting) and wear that.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from core import Model, raster
from glbio import Glb

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 4:
    sys.exit('usage: wearhair.py <bald character.glb> <style.glb> <the style\'s bald.glb> <out.glb> [--tol 0.002]')
char_p, style_p, bald_p, dst = args[:4]
TOL = float(opt.get('tol', 0.002))
TURN = 0.004      # metres that facing the other way counts for: the two sides of an ear are not each other

g = Glb(char_p); j = g.json
s = Glb(style_p); sj = s.json
b = Glb(bald_p)
body = g.prims()[0]
sps = s.prims()
if len(sps) < 2:
    sys.exit(f'{style_p} has no hair part: it should be the out.glb of hair.sh (a bald character and its hair)')
sbody, shair = sps[0], sps[1]
if any(j['materials'][p['mat']].get('name') == 'hair' for p in g.prims()[1:]):
    sys.exit(f'{char_p} already wears hair: start from the bald character')


def img_of(glb, p):
    jj = glb.json
    return jj['textures'][jj['materials'][p['mat']]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']


def joint_names(glb):
    return [glb.json['nodes'][n].get('name', '') for n in glb.json['skins'][0]['joints']]


def weights(glb, prim):
    jo = glb.acc(prim['attributes']['JOINTS_0']).astype(int)
    we = glb.acc(prim['attributes']['WEIGHTS_0']).astype(np.float64)
    return jo, we / np.maximum(we.sum(1, keepdims=True), 1e-12)


# ---- the same skeleton, the same head? ----
names, snames = joint_names(g), joint_names(s)
to = {n: i for i, n in enumerate(names)}
remap = np.array([to.get(n, -1) for n in snames])
head = next((i for i, n in enumerate(names) if n.lower().endswith('head')), None)
assert head is not None, 'no joint whose name ends in "head"'
jo, we = weights(g, body['prim'])
on = (we * (jo == head)).sum(1) > 0.5
d, _ = cKDTree(sbody['pos']).query(body['pos'][on])
off = float(np.percentile(d, 99))
if off > 1e-3:
    sys.exit(f'not the same head: this character\'s head lies up to {off * 1000:.1f} mm from the head the style was built on. '
             f'A style fits the head it was built on (hair.sh builds one for this head).')

# ---- hair painted on the skin: the style's change to its bald character, added here ----
head_y = float(next(v for k, v in Model(bald_p).joints().items() if k.lower().endswith('head'))[1])
simg = np.asarray(s.image(img_of(s, sbody)).convert('RGB'), np.float32) / 255
ST = simg.shape[0]
bimg = np.asarray(b.image(img_of(b, b.prims()[0])).convert('RGB').resize((ST, ST), Image.LANCZOS), np.float32) / 255
timg = np.asarray(g.image(img_of(g, body)).convert('RGB'), np.float32) / 255
TT = timg.shape[0]
delta = simg - bimg


def texels(p, T, low=None):
    """Every spot of a part's picture (of its faces above `low`): which spots, their places, the way their faces look."""
    tri = p['tri'] if low is None else p['tri'][(p['pos'][p['tri']][..., 1] > low).any(1)]
    t, bary, _ = raster((p['uv'] * T)[tri], np.zeros((len(tri), 3)), T, T)
    hit = t >= 0
    if low is None:
        return hit, None, None
    tv = tri[t[hit]]; w = bary[hit].astype(np.float64)
    pos = (p['pos'][tv] * w[..., None]).sum(1)
    fn = np.cross(p['pos'][tri[:, 1]] - p['pos'][tri[:, 0]], p['pos'][tri[:, 2]] - p['pos'][tri[:, 0]])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    return hit, pos, fn[t[hit]]


LOW = head_y - 0.20
hs, ps, ns = texels(sbody, ST, LOW)
ht, pt, nt = texels(body, TT, LOW)
dist, i = cKDTree(np.concatenate([ps, ns * TURN], 1)).query(np.concatenate([pt, nt * TURN], 1), distance_upper_bound=TOL)
found = np.isfinite(dist)
add = np.zeros((len(pt), 3), np.float32)
add[found] = delta[hs][i[found]]
changed = np.abs(add).max(1) > 1.5 / 255
spots = np.argwhere(ht)
out = timg.copy()
ys, xs = spots[changed, 0], spots[changed, 1]
out[ys, xs] = np.clip(timg[ys, xs] + add[changed], 0, 1)
# (the picture's unused spots beside a changed one take the new colour too, or the old one shows as a thin line along the seams)
mark = np.zeros((TT, TT), bool); mark[ys, xs] = True
used, _, _ = texels(body, TT)
beside = ~used & ndimage.binary_dilation(mark, iterations=6)
_, (iy, ix) = ndimage.distance_transform_edt(~used, return_indices=True)
out[beside] = out[iy[beside], ix[beside]]
g.set_image(img_of(g, body), Image.fromarray((out * 255 + 0.5).astype(np.uint8)))
miss = float((np.abs(delta[hs]).max(1) > 1.5 / 255).sum()) / ST ** 2 * TT ** 2
print(f'hair on the skin: {int(changed.sum())} spots of the picture changed (the style has about {int(miss)} at this size)')

# ---- the hair itself ----
hp = shair['prim']
P = s.acc(hp['attributes']['POSITION']); n = len(P)
hj, hw = weights(s, hp)
used_j = np.unique(hj[hw > 0])
lost = [snames[k] for k in used_j if remap[k] < 0]
assert not lost, f'the hair goes with joints this character does not have: {lost}'
hj = np.where(hw > 0, remap[hj], 0)
bp = body['prim']
jtype = g.acc(bp['attributes']['JOINTS_0']).dtype
wacc = j['accessors'][bp['attributes']['WEIGHTS_0']]
if wacc['componentType'] == 5126:
    wout = hw
else:
    full = float(np.iinfo(g.acc(bp['attributes']['WEIGHTS_0']).dtype).max)
    wout = np.round(hw * full); wout[np.arange(n), hw.argmax(1)] += full - wout.sum(1)
attrs = {'POSITION': P, 'NORMAL': s.acc(hp['attributes']['NORMAL']), 'TEXCOORD_0': s.acc(hp['attributes']['TEXCOORD_0']),
         'JOINTS_0': hj.astype(jtype), 'WEIGHTS_0': wout}
if '_GARMENT' in bp['attributes']:
    attrs['_GARMENT'] = np.ones((n, 1))

hm = sj['materials'][hp.get('material', 0)]
pbr = dict(hm.get('pbrMetallicRoughness', {}))
for key in ('baseColorTexture', 'metallicRoughnessTexture'):
    if key in pbr:
        im = sj['images'][sj['textures'][pbr[key]['index']]['source']]
        v = sj['bufferViews'][im['bufferView']]; o = v.get('byteOffset', 0)
        data = bytes(s.bin[o:o + v['byteLength']])
        while len(g.bin) % 4: g.bin.append(0)
        j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(data)})
        g.bin.extend(data)
        j.setdefault('images', []).append({'bufferView': len(j['bufferViews']) - 1, 'mimeType': im.get('mimeType', 'image/png')})
        j.setdefault('textures', []).append({'source': len(j['images']) - 1})
        pbr[key] = {'index': len(j['textures']) - 1}
mat = {k: v for k, v in hm.items() if k not in ('pbrMetallicRoughness', 'name')}
mat.update(name='hair', pbrMetallicRoughness=pbr)
j['materials'].append(mat)
prim = {'attributes': {k: bp['attributes'][k] for k in attrs}, 'material': len(j['materials']) - 1}
if 'mode' in bp:
    prim['mode'] = bp['mode']
g.set_prim(prim, attrs, shair['tri'].astype(np.uint32))
mesh = next(me for me in j['meshes'] if bp in me['primitives'])
mesh['primitives'].insert(mesh['primitives'].index(bp) + 1, prim)
g.save(dst)
print(f'hair: {n} corners, {len(shair["tri"])} triangles, from y {P[:, 1].min():.3f} to {P[:, 1].max():.3f}')
print('wrote', dst)
