# python skintone.py <model.glb> <views.json> <painting.png> <out.png> --like <picture.png> | --to RRGGBB
#        [--parts hand,index,middle,ring,pinky,thumb,neck,head,spine_03,clavicle]
#
# Changes the colour of the bare skin in a painting of a character, and nothing else: for another
# people who wears the same clothes on the same body (an orc is green to her fingertips, and only
# her head is painted afresh). The painting must be one made over this model's photographs, with
# its views file, so every pixel is known to lie on a part of the body.
#
# Skin is found two ways at once. By place: only pixels on the parts named in --parts can be skin
# (for the woman's outfit: hands, neck, head and the top of the chest; the rest is clothed). By
# colour: the skin's own colour is learnt from the hands (the neck, on a sheet without hands), and
# a pixel is skin if its hue is close to that and it is not much darker (laces, a belt, hair).
# Light and dark are kept: each skin pixel becomes the new colour at its own brightness.
# Also for a people of the same colouring whose painted face came out another tone than the
# human's (the dwarf's is ruddier): her hands and neck are brought to her face's tone.
# --like: the new colour is the main colour of that picture (the people's painted head sheet), so
# hands and neck match the face the painter made. --to: a colour given outright.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from core import Model, raster, load_views

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
src, vj, paint_p, dst = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))][:4]
PARTS = opt.get('parts', 'hand,index,middle,ring,pinky,thumb,neck,head,spine_03,clavicle').split(',')
LW = np.array([0.3, 0.59, 0.11])
hue = lambda c: c / np.maximum(c.sum(-1, keepdims=True), 0.05)


def main_colour(pix):
    """The colour most of these pixels have (the rest, however many colours, is left out step by step)."""
    mu = np.median(pix, 0)
    for _ in range(5):
        near = pix[np.abs(pix - mu).max(1) < 0.12]
        if len(near) < 20:
            break
        mu = near.mean(0)
    return mu


if 'to' in opt:
    new = np.array([int(opt['to'][i:i + 2], 16) / 255 for i in (0, 2, 4)])
else:
    like = np.asarray(Image.open(opt['like']).convert('RGB'), np.float32) / 255
    new = main_colour(like[like.min(2) < 0.85].reshape(-1, 3))

m = Model(src)
g = m.glb; j = g.json
names = [j['nodes'][n].get('name', '').lower() for n in j['skins'][0]['joints']]
prims = [p for me in j['meshes'] for p in me['primitives']]
jo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
we = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']).astype(np.float64) for p in prims])
bone = np.array(names)[jo[np.arange(len(jo)), we.argmax(1)]]              # each corner's main bone
part = lambda words: np.array([any(b.startswith(w) for w in words) for b in bone])
may = part(PARTS)[m.tri].any(1)
hands = part(['hand', 'index', 'middle', 'ring', 'pinky', 'thumb'])[m.tri].all(1)
neck = part(['neck'])[m.tri].all(1)

views, W, H = load_views(vj)
im = Image.open(paint_p).convert('RGB')
size = im.size
paint = np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255
cells = []
for v in views:
    x, y, z = v.project(m.pos)
    x0, y0, w, h = v.cell
    tri = raster(np.stack([x, y], -1)[m.tri], z[m.tri], w, h)[0]
    on = tri >= 0
    cells.append(dict(cell=v.cell, may=ndimage.binary_dilation(on & may[tri], iterations=3),
                      hands=ndimage.binary_erosion(on & hands[tri], iterations=2), neck=ndimage.binary_erosion(on & neck[tri], iterations=2)))
pick = lambda k: np.concatenate([paint[c['cell'][1]:c['cell'][1] + c['cell'][3], c['cell'][0]:c['cell'][0] + c['cell'][2]][c[k]] for c in cells])
learn = pick('hands')
if len(learn) < 300:
    learn = pick('neck')
skin = main_colour(learn)
count = 0
out = paint.copy()
for c in cells:
    x0, y0, w, h = c['cell']
    pa = paint[y0:y0 + h, x0:x0 + w]
    far = np.abs(hue(pa) - hue(skin)).sum(2)
    lum = (pa @ LW) / float(skin @ LW)
    a = np.clip((0.115 - far) / 0.03, 0, 1) * np.clip((lum - 0.45) / 0.1, 0, 1) * np.clip((1.7 - lum) / 0.1, 0, 1) * c['may']
    a = ndimage.gaussian_filter(a, 0.6)[..., None]
    res = pa * (1 - a) + np.clip(new * np.clip(lum, 0.4, 1.5)[..., None], 0, 1) * a
    # (the pixel or two where skin meets cloth is a blend of both and has neither's hue: left alone
    # it stayed as a pink line round a green neck. It takes the change in part, by how skin-like it is)
    edge = np.clip((0.21 - far) / 0.13, 0, 1) * np.clip((lum - 0.45) / 0.1, 0, 1) * ndimage.binary_dilation(a[..., 0] > 0.6, iterations=2)
    res += ((1 - a[..., 0]) * edge)[..., None] * (new - skin)
    out[y0:y0 + h, x0:x0 + w] = np.clip(res, 0, 1)
    count += int((a[..., 0] > 0.5).sum())
Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize(size, Image.LANCZOS).save(dst)
rgb = lambda c: tuple(int(round(float(v) * 255)) for v in c)
print(f'skin {rgb(skin)} -> {rgb(new)} on {count} pixels: {dst}')
