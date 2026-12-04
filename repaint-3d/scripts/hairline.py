# python hairline.py <style.glb> <donor style.glb> <bald.glb> <out.glb> [--soft 2.0]
#
# Gives a hair style the hairline of another, in paint. For a style whose shape was built starting
# too far back: hair swept flat over the scalp has no thickness for hair.py to build, and where the
# first drawings did not sit on the head as drawn, the shape came out behind the hairline that was
# drawn. The second painting keeps the shape it is shown, so the forehead stays tall and the
# temples bare, as if the head were shaved there.
#   <style.glb>        the finished style to mend (out.glb of hair.sh, or a tint of it)
#   <donor style.glb>  another finished style on the SAME bald character whose hairline is right:
#                      one worn up or cut short, so that its edge at the nape is a hairline too
#   <bald.glb>         the bald character both were built on
# What it does. Seen from the middle of the head, every direction round it has a height at which
# the donor's hair begins: its hairline, read from where the donor's skin picture differs from the
# bald one (a few stray marks lower down do not count). Above that line all of the scalp is hair.
# Wherever this style's own skin is still bare there, it is painted in the style's own hair: each
# spot takes the colour of the nearest spots of its hair part, so the paint runs on from the shape
# without a seam, and a tinted style gets its own tint. Flat paint on the scalp reads as hair drawn
# tight to the head, which is what swept-back hair is.
# --soft: how many degrees the paint fades in over at the line (2 is about 3 mm).
# Only the style's skin picture changes: its hair part, shape and skeleton are untouched. The three
# files must share the body's picture layout, which they do when built on the one bald character.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from core import Model, raster
from glbio import Glb
from hat import Head

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 4:
    sys.exit('usage: hairline.py <style.glb> <donor style.glb> <bald.glb> <out.glb> [--soft 2.0]')
style_p, donor_p, bald_p, dst = args[:4]
SOFT = float(opt.get('soft', 2.0))
g, d, b = Glb(style_p), Glb(donor_p), Glb(bald_p)
ps = g.prims()
assert len(ps) >= 2, f'{style_p} has no hair part: it should be the out.glb of hair.sh'
body, hair = ps[0], ps[1]
img_of = lambda glb, p: glb.json['textures'][glb.json['materials'][p['mat']]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
mine_i = img_of(g, body)
mine = np.asarray(g.image(mine_i).convert('RGB'), np.float32) / 255
BT = mine.shape[0]
pic = lambda glb: np.asarray(glb.image(img_of(glb, glb.prims()[0])).convert('RGB').resize((BT, BT), Image.LANCZOS), np.float32) / 255
theirs, bare = pic(d), pic(b)
for other, name in ((d, donor_p), (b, bald_p)):
    assert len(other.prims()[0]['uv']) == len(body['uv']) and np.abs(other.prims()[0]['uv'] - body['uv']).max() < 1e-4, \
        f'{name} does not share this style\'s body layout: all three must be built on the one bald character'

H = Head(Model(bald_p))
cen = np.array([H.c[0], H.brow + 0.02, H.c[1]])


def texels(p, T, only=None):
    """Every spot of a part's picture: where it is on the picture, and its place on the model."""
    tri = p['tri'] if only is None else p['tri'][only]
    t, bary, _ = raster((p['uv'] * T)[tri], np.zeros((len(tri), 3)), T, T)
    hit = t >= 0
    tv = tri[t[hit]]; bb = bary[hit].astype(np.float64)
    return hit, (p['pos'][tv] * bb[..., None]).sum(1)


hit, pos = texels(body, BT, only=(body['pos'][body['tri']][..., 1] > H.low - 0.02).any(1))
rel = pos - cen
az = np.degrees(np.arctan2(rel[:, 0], rel[:, 2]))            # 0 the front, +-180 the back
el = np.degrees(np.arctan2(rel[:, 1], np.hypot(rel[:, 0], rel[:, 2])))
theirs_hair = np.abs(theirs[hit] - bare[hit]).max(1) > 0.12
mine_hair = np.abs(mine[hit] - bare[hit]).max(1) > 0.10

# ---- the donor's hairline: for every 5 degrees round the head, the height its hair begins at ----
BIN = 5.0
nb = int(360 / BIN)
k = np.clip(((az + 180) / BIN).astype(int), 0, nb - 1)
line = np.full(nb, np.nan)
for i in range(nb):
    e = el[theirs_hair & (k == i)]
    if len(e) > 30:
        line[i] = np.percentile(e, 3)                        # (all but the lowest few: a stray mark on the neck is not the hairline)
assert np.isfinite(line).sum() > nb * 0.8, 'the donor has hair on too little of its scalp to read a hairline from'
idx = np.arange(nb)
line = np.interp(idx, idx[np.isfinite(line)], line[np.isfinite(line)], period=nb)
line = np.minimum(line, line[::-1])                          # (the same on both sides: the lower of the two, where a side's own edge was not painted)
line = ndimage.median_filter(line, 3, mode='wrap')
line = ndimage.uniform_filter1d(line, 3, mode='wrap')
at = np.interp((az + 180) / BIN - 0.5, idx, line, period=nb)     # (a bin's height stands at its middle)

# ---- the scalp above it that this style has left bare ----
# (not the ears. Seen from the middle of the head an ear lies over the skin of the skull behind it: it is
# whatever, at the head's two sides, stands more than 4 mm out past the innermost skin in its own direction.
# Nor the skin just behind the ears: from the ears back and no higher than their tops, only where the donor
# has hair too. In front of the ears and above them the line itself is followed: a donor's own temples may
# be bare paint under its hair.)
r3 = np.linalg.norm(rel, axis=1)
cell = np.clip(((az + 180) / 3).astype(int), 0, 119) * 60 + np.clip(((el + 90) / 3).astype(int), 0, 59)
inner = np.full(120 * 60, np.inf)
np.minimum.at(inner, cell, r3)
ear = (r3 > inner[cell] + 0.004) & (np.abs(az) > 55) & (np.abs(az) < 135) & (pos[:, 1] < H.brow + 0.03)
by_ear = np.zeros(len(pos), bool)
if ear.any():
    by_ear = (np.abs(az) > np.median(np.abs(az[ear])) - 5) & (np.abs(az) < 135) & (pos[:, 1] < np.percentile(pos[ear, 1], 98))
alpha = np.clip((el - at) / max(SOFT, 1e-3), 0, 1) * ~ear * (~by_ear | theirs_hair)
todo = alpha > 0
ht, hpos = texels(hair, g.image(img_of(g, hair)).size[0])
hcol = (np.asarray(g.image(img_of(g, hair)).convert('RGB'), np.float32) / 255)[ht]
dist, near = cKDTree(hpos[::3]).query(pos[todo], k=12)         # (a dozen, for a soft run of colour: four gave a patchwork)
w4 = 1.0 / (dist + 0.004) ** 2
col = (hcol[::3][near] * w4[..., None]).sum(1) / w4.sum(1, keepdims=True)
# how bare each spot still is: 1 the bald skin's own colour, 0 the hair's. So bare scalp is painted, and the
# pale fringe the style's own hairline left where skin and hair were mixed, and hair already painted is kept.
new = mine[hit].copy()
span = bare[hit][todo] - col
share = np.clip(((new[todo] - col) * span).sum(1) / np.maximum((span * span).sum(1), 1e-4), 0, 1)
alpha[todo] *= np.clip((share - 0.2) / 0.3, 0, 1)
new[todo] = new[todo] * (1 - alpha[todo, None]) + col * alpha[todo, None]
out = mine.copy(); out[hit] = new
changed = np.zeros((BT, BT), bool); changed[hit] = alpha > 0  # (and a little past the layout's edges, so no seam shows)
_, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)
grow = ndimage.binary_dilation(changed, iterations=6) & ~hit
out[grow] = out[iy[grow], ix[grow]]
g.set_image(mine_i, Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)))
g.save(dst)
front = float(np.interp(0.0, (idx + 0.5) * BIN - 180, line))
print(f'hairline: {int((alpha > 0.5).sum())} spots of bare scalp painted as hair; at the middle of the forehead it stands '
      f'{100 * np.tan(np.radians(front)) * float(np.hypot(*(pos[np.abs(az) < 4][:, [0, 2]] - cen[[0, 2]]).T).mean()) + 2:.1f} cm above the brow line')
print('wrote', dst)
