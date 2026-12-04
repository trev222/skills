# python hairlook.py <bald.glb> <donor style.glb> <style.glb>... [--crown 1]
#
# Which styles begin too far back? For each finished style, how much scalp it leaves bare and in
# sight above the hairline of a style whose hairline is right (the donor: see hairline.py).
# Nothing is written: it is a look before deciding what hairline.py should mend.
#   <bald.glb>         the bald character every style was built on
#   <donor style.glb>  a finished style on it whose hairline is right, worn up or cut short
#   <style.glb>...     the finished styles to look at (out.glb of hair.sh, or tints of them)
# A spot of scalp counts as bare and in sight when its paint is still the bald skin's and, seen
# from the middle of the head, no hair of the style's shape lies over it. Printed for each style,
# in square centimetres: all of it, then the front (within 50 degrees of straight ahead), the
# temples and above the ears (50 to 100 degrees) and the back.
# What the numbers have meant: under 5 is nothing to see; 5 to 20 is a bare temple or a tall corner
# of the forehead, worth a close picture from the front and from 40 degrees either side; a style
# that looked shaved at the sides had 127. A side parting or a fringe swept across counts for a few.
# The donor's hairline is read as hairline.py reads it, so the numbers are what that tool would
# paint and what is in sight of it. That reading needs a donor worn up or cut short: hair that
# hangs is painted on the neck and shoulders too, and is taken for a hairline far too low.
# --crown 1: for a people with no such style. The hairline is then read from the crown down: in
#   each direction, the height at which the paint that comes down from the top of the head stops.
#   Hanging hair no longer misleads it, but it reads the temples higher than they are, so the
#   numbers come out lower: the shaved-looking style had 56 this way and the three mild ones 1 to 3.
#   Its back number counts neck where the donor's hair hangs: read the front and the temples.
# Hair close to the skin's own colour (pale blond on fair skin) is told from skin less surely:
# measure a dark tint of such a style if the numbers look odd.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from core import Model, raster
from glbio import Glb
from hat import Head

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 3:
    sys.exit('usage: hairlook.py <bald.glb> <donor style.glb> <style.glb>... [--crown 1]')
bald_p, donor_p, styles = args[0], args[1], args[2:]
CROWN = float(opt.get('crown', 0)) > 0
b, d = Glb(bald_p), Glb(donor_p)
img_of = lambda glb, p: glb.json['textures'][glb.json['materials'][p['mat']]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
body = b.prims()[0]
BT = b.image(img_of(b, body)).size[0]
pic = lambda glb: np.asarray(glb.image(img_of(glb, glb.prims()[0])).convert('RGB').resize((BT, BT), Image.LANCZOS), np.float32) / 255
bare, theirs = pic(b), pic(d)
H = Head(Model(bald_p))
cen = np.array([H.c[0], H.brow + 0.02, H.c[1]])


def texels(p, T, only=None):
    """Every spot of a part's picture: where it is on the picture, its place on the model, and how much of the model it covers."""
    tri = p['tri'] if only is None else p['tri'][only]
    U = (p['uv'] * T)[tri]
    t, bary, _ = raster(U, np.zeros((len(tri), 3)), T, T)
    hit = t >= 0
    tv = tri[t[hit]]; bb = bary[hit].astype(np.float64)
    P3 = p['pos'][tri]
    a3 = np.linalg.norm(np.cross(P3[:, 1] - P3[:, 0], P3[:, 2] - P3[:, 0]), axis=1) / 2
    a2 = np.abs((U[:, 1, 0] - U[:, 0, 0]) * (U[:, 2, 1] - U[:, 0, 1]) - (U[:, 1, 1] - U[:, 0, 1]) * (U[:, 2, 0] - U[:, 0, 0])) / 2
    return hit, (p['pos'][tv] * bb[..., None]).sum(1), (a3 / np.maximum(a2, 1e-9))[t[hit]]


def hair_of(glb):
    """A style's hair part: its usual colour, and spots all over its surface."""
    p = glb.prims()[1]
    im = np.asarray(glb.image(img_of(glb, p)).convert('RGB').resize((512, 512), Image.LANCZOS), np.float32) / 255
    h, hpos, _ = texels(p, 512)
    return np.median(im[h], 0), hpos


def painted_as_hair(skin, col):
    """Which spots of a style's skin are hair paint: changed from the bald skin, or nearer the hair's colour than the skin's."""
    span = bare[hit] - col
    share = ((skin[hit] - col) * span).sum(1) / np.maximum((span * span).sum(1), 1e-4)
    return (np.abs(skin[hit] - bare[hit]).max(1) > 0.10) | (share < 0.5)


def polar(pos):
    rel = pos - cen
    return (np.degrees(np.arctan2(rel[:, 0], rel[:, 2])), np.degrees(np.arctan2(rel[:, 1], np.hypot(rel[:, 0], rel[:, 2]))),
            np.linalg.norm(rel, axis=1))


# ---- the ears, and the donor's hairline ----
hit, pos, area = texels(body, BT, only=(body['pos'][body['tri']][..., 1] > H.low - 0.02).any(1))
az, el, r3 = polar(pos)
# (an ear lies over the skull's skin as seen from the middle of the head: it is whatever, at the head's two
# sides, stands out past the innermost skin in its own direction)
cell = np.clip(((az + 180) / 3).astype(int), 0, 119) * 60 + np.clip(((el + 90) / 3).astype(int), 0, 59)
inner = np.full(120 * 60, np.inf); np.minimum.at(inner, cell, r3)
out = r3 - inner[cell]                                           # how far a spot stands out past the innermost skin its way
ear = (np.abs(az) > 55) & (np.abs(az) < 135) & (((out > 0.004) & (pos[:, 1] < H.brow + 0.03)) | (out > 0.015))   # (a long ear's tip, well above the brow)
theirs_hair = painted_as_hair(theirs, hair_of(d)[0])
BIN = 5.0; nb = int(360 / BIN)
k = np.clip(((az + 180) / BIN).astype(int), 0, nb - 1)
SL = 4.0; ns = int(180 / SL)
sl = np.clip(((90 - el) / SL).astype(int), 0, ns - 1)             # slices of 4 degrees of height, from the top down
line = np.full(nb, np.nan)
for i in range(nb):
    m = k == i
    if CROWN:                                                    # down from the crown, as far as the paint goes on
        m &= ~ear                                                # (an ear has no hair on it: it would stop the paint short)
        n = np.bincount(sl[m], minlength=ns); p = np.bincount(sl[m], weights=theirs_hair[m], minlength=ns)
        end = 0
        for j in range(ns):
            if n[j] >= 10 and p[j] < 0.3 * n[j]:
                break
            end = j
        m &= sl <= end
    e = el[m & theirs_hair]
    if len(e) > 30:
        line[i] = np.percentile(e, 3)                            # (all but the lowest few: a stray mark on the neck is not the hairline)
assert np.isfinite(line).sum() > nb * 0.8, 'the donor has hair on too little of its scalp to read a hairline from'
idx = np.arange(nb)
line = np.interp(idx, idx[np.isfinite(line)], line[np.isfinite(line)], period=nb)
line = np.minimum(line, line[::-1])
line = ndimage.uniform_filter1d(ndimage.median_filter(line, 3, mode='wrap'), 3, mode='wrap')
at = np.interp((az + 180) / BIN - 0.5, idx, line, period=nb)
by_ear = np.zeros(len(pos), bool)
if ear.any():
    by_ear = (np.abs(az) > np.median(np.abs(az[ear])) - 5) & (np.abs(az) < 135) & (pos[:, 1] < np.percentile(pos[ear, 1], 98))
zone = (el > at + 2) & ~ear & (~by_ear | theirs_hair)            # the scalp that should be hair

# ---- each style: what of that scalp is neither painted as hair nor under the hair's shape ----
C = 2.0; na, ne = int(360 / C), int(180 / C)
cell2 = lambda a, e: np.clip(((a + 180) / C).astype(int), 0, na - 1) * ne + np.clip(((e + 90) / C).astype(int), 0, ne - 1)
front = np.abs(az) < 50; temples = (np.abs(az) >= 50) & (np.abs(az) < 100)


def bare_of(g, name):
    """A style's bare scalp in sight, in cm2: all of it, the front, the temples, the back."""
    ps = g.prims()
    assert len(ps) >= 2, f'{name} has no hair part: it should be the out.glb of hair.sh'
    assert len(ps[0]['uv']) == len(body['uv']) and np.abs(ps[0]['uv'] - body['uv']).max() < 1e-4, \
        f'{name} does not share the bald character\'s body layout'
    col, hpos = hair_of(g)
    painted = painted_as_hair(pic(g), col)
    ha, he, hr = polar(hpos)
    far = np.zeros(na * ne); np.maximum.at(far, cell2(ha, he), hr)     # how far out the hair reaches, each way from the middle
    far = ndimage.grey_dilation(far.reshape(na, ne), size=(3, 3), mode='wrap').reshape(-1)   # (a cell either side: no pinholes between samples)
    seen = zone & ~painted & ~(far[cell2(az, el)] > r3 - 0.003)
    return [1e4 * area[seen & m].sum() for m in (np.ones(len(seen), bool), front, temples, ~front & ~temples)]


# (the donor measured against itself should come to nothing: if it does not, its hairline was read badly)
own = bare_of(d, donor_p)[0]
if own > 5:
    print(f'NOTE: the donor itself has {own:.0f} cm2 of scalp that counts as bare, so its hairline was read too low '
          f'(hanging hair or stray marks on the skin). {"Choose another donor." if CROWN else "Run again with --crown 1, or choose another donor."}')
print(f'{"bare scalp in sight, cm2":44s}    all  front  temples  back')
for sp in styles:
    n = bare_of(Glb(sp), sp)
    print(f'{sp.split("/")[-1][:44]:44s} {n[0]:6.1f} {n[1]:6.1f} {n[2]:8.1f} {n[3]:5.1f}')
