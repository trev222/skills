# python hairpaint.py <bald.glb> <built.glb> <views.json> <painted2.png> <out.glb> [--size 1024] [--pow 6] [--tint e9dcae] [--streaks 0.10]
#
# The second painting of a hair style, wrapped on. hair.py built the hair's shape from the
# painter's first drawings and wrapped those on, but they were drawn before the shape existed and
# never agree with it or each other exactly, so that paint is soft and smeared. For this pass the
# character was photographed wearing the built hair (hairsheet.py --again) and the painter
# repainted the hair in place: paint over a shape that is in the photograph stays within a pixel
# of it, as on the body. Here that painting goes onto the hair's own picture, and onto the skin
# where it shows hair lying on the skin (the hairline); skin it shows bare goes back to the bald
# character's, and skin hidden under the hair keeps the hair colour hair.py gave it.
# --tint: the hair's colour. Every style is painted the one dark brown, which is what lets hair.py
# find hair in the drawings; here its lights and darks are kept and its colour changed, on the
# hair and on the hair painted on the skin (pale blond e9dcae, silver c9ccd2, copper b5562a).
# --streaks: for hair the painter was asked to paint in two tones of the one colour (lighter ribbons
# along some locks, which the tint turns into bright streaks). Paint counts as hair if its hue is
# within this much of the hair's, whatever its brightness; without it the lighter ribbons are taken
# for something painted over the hair and left out.
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from core import raster, sample, load_views, save
from glbio import Glb

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
bald_p, built_p, vj, paint_p, dst = args[:5]
POW = float(opt.get('pow', 6)); SS = 2
views, W, H = load_views(vj)
head_y = float(next(v for k, v in __import__('core').Model(bald_p).joints().items() if k.lower().endswith('head'))[1])
paint = np.asarray(Image.open(paint_p).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
g = Glb(built_p); gj = g.json
body, hair = g.prims()[:2]
img_of = lambda p: gj['textures'][gj['materials'][p['mat']]['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
smooth = lambda p: p['nor'] / np.maximum(np.linalg.norm(p['nor'], axis=1, keepdims=True), 1e-12)


def zbuf(p, v):
    x, y, z = v.project(p['pos'])
    return raster(np.stack([x, y], -1)[p['tri']] * SS, z[p['tri']], v.cell[2] * SS, v.cell[3] * SS)[2]


def near(img, x, y, fill):
    h, w = img.shape[:2]
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    out = np.full(x.shape, fill, img.dtype)
    out[ok] = img[iy[ok], ix[ok]]
    return out, ok


def texels(p, T, only=None):
    """Every spot of a part's picture: where it is on the picture, its place and its normal."""
    tri = p['tri'] if only is None else p['tri'][only]
    t, bary, _ = raster((p['uv'] * T)[tri], np.zeros((len(tri), 3)), T, T)
    hit = t >= 0
    tv = tri[t[hit]]; b = bary[hit].astype(np.float64)
    pos = (p['pos'][tv] * b[..., None]).sum(1)
    nor = (smooth(p)[tv] * b[..., None]).sum(1); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    return hit, pos, nor


cells = []
for v in views:
    x, y, w, h = v.cell
    zb, zh = zbuf(body, v), zbuf(hair, v)
    shown = (zh < zb).reshape(h, SS, w, SS).mean((1, 3)) > 0.5       # where the hair is what the view sees
    cells.append(dict(v=v, zb=zb, zh=zh, shown=shown, pa=paint[y:y + h, x:x + w]))
pix = np.concatenate([c['pa'][ndimage.binary_erosion(c['shown'], iterations=4)] for c in cells])
mu = np.median(pix, 0); icov = np.eye(3) / 0.08 ** 2
for _ in range(4):
    d2 = np.einsum('ni,ij,nj->n', pix - mu, icov, pix - mu)
    core_ = pix[d2 < 9]
    mu = core_.mean(0); icov = np.linalg.inv(np.cov((core_ - mu).T) + np.eye(3) * 0.015 ** 2)
hairlike = lambda im: np.einsum('...i,ij,...j->...', im - mu, icov, im - mu) < 30
if opt.get('streaks'):
    HUE = float(opt['streaks']); one_tone = hairlike; W3 = np.array([0.3, 0.59, 0.11])
    hue = lambda im: im / np.maximum(im.sum(-1, keepdims=True), 0.05)
    hairlike = lambda im: one_tone(im) | ((np.abs(hue(im) - hue(mu)).sum(-1) < HUE) & (im @ W3 > 0.3 * float(mu @ W3)))
for c in cells:
    like = hairlike(c['pa']) & (c['pa'].min(2) < 0.9)
    lab, n = ndimage.label(ndimage.binary_closing(like | c['shown'], iterations=1))
    joined = np.isin(lab, np.unique(lab[c['shown']])) & (lab > 0)   # brows the painter redrew are not joined to the hair
    c['skinhair'] = np.clip(ndimage.distance_transform_edt(like & joined) / 2, 0, 1).astype(np.float32)
    # (the hair takes paint only where the painter left hair: asked to tidy the hairline it may
    # draw skin or cloth over a corner of the shape, and that went onto the hair as red and pink marks)
    c['deep'] = np.clip((ndimage.distance_transform_edt(c['shown'] & like) - 1) / 3, 0, 1).astype(np.float32)
print('hair colour', np.round(mu * 255).astype(int))
LW = np.array([0.3, 0.59, 0.11])
if opt.get('tint'):
    T3 = np.array([int(opt['tint'][i:i + 2], 16) / 255 for i in (0, 2, 4)]); base = float(mu @ LW)
    # (most of the painted light and dark is kept: with less, pale hair came out a flat cream under the game's light)
    def tint(c):
        out = T3 * (0.30 + 0.70 * np.clip((c @ LW) / base, 0.3, 2.4))[..., None]
        # (brighter than the colour can go: paler in the same hue. Cut off channel by channel, a
        # blond's red ran out first and its highlights turned greenish yellow)
        m = np.maximum(out.max(-1, keepdims=True), 1.0)
        out = out / m
        return np.clip(out + (1 - out) * np.clip((m - 1) * 0.6, 0, 0.5), 0, 1)
else:
    tint = lambda c: c

# ---- the hair's own picture ----
T = int(opt.get('size', g.image(img_of(hair)).size[0]))
hit, pos, nor = texels(hair, T)
acc = np.zeros((len(pos), 3)); wsum = np.zeros(len(pos)); conf = np.zeros(len(pos))
for c in cells:
    v = c['v']
    x, y, d = v.project(pos)
    z, ok = near(np.minimum(c['zb'], c['zh']), x * SS, y * SS, np.float32(np.inf))
    xs, ys = np.clip(x, 0, v.cell[2] - 1), np.clip(y, 0, v.cell[3] - 1)
    facing = np.clip(nor @ -v.fwd, 0, 1)
    deep = sample(c['deep'][..., None], xs, ys)[:, 0]
    wgt = np.where(ok & (d < z + 0.004), facing ** POW * deep, 0.0)
    acc += sample(c['pa'], xs, ys) * wgt[:, None]; wsum += wgt
    conf = np.maximum(conf, np.where(wgt > 0, facing * deep, 0))
col = acc / np.maximum(wsum, 1e-9)[:, None]
sure = conf > 0.35
_, j = cKDTree(pos[sure]).query(pos[~sure])
col[~sure] = col[sure][j]
col = tint(col)
tex = np.zeros((T, T, 3)); tex[hit] = col
_, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)
tex = tex[iy, ix]
print(f'hair picture: {sure.mean():.2f} of it painted, the rest filled from beside')

# ---- the skin: hair where the painting shows hair on it, bald skin where it shows skin ----
was = np.asarray(g.image(img_of(body)).convert('RGB'), np.float32) / 255          # with hair.py's hair on the skin
bare = np.asarray(Glb(bald_p).image(img_of(body)).convert('RGB'), np.float32) / 255
BT = was.shape[0]
lo = min(float(c['v'].center[1]) - c['v'].cell[3] / 2 / c['v'].s for c in cells if abs(c['v'].fwd[1]) < 0.5)
hitb, pos, nor = texels(body, BT, only=(body['pos'][body['tri']][..., 1] > lo).any(1))
num = np.zeros((len(pos), 3)); anum = np.zeros(len(pos)); den = np.zeros(len(pos))
bare_at = bare[hitb]
# (hair is painted on skin only, told by the bald character's own colour there. Height alone, "none
# below the top of the neck", let a short-necked dwarf's hair be painted on the top of his tunic)
hue_ = lambda c: c / np.maximum(c.sum(-1, keepdims=True), 0.05)
skin_mu = np.median(bare_at[(pos[:, 1] > head_y) & (pos[:, 1] < head_y + 0.05)], 0)
onskin = (np.abs(hue_(bare_at) - hue_(skin_mu)).sum(1) < 0.12) & (bare_at @ LW > 0.45 * float(skin_mu @ LW))
for c in cells:
    v = c['v']
    x, y, d = v.project(pos)
    z, ok = near(np.minimum(c['zb'], c['zh']), x * SS, y * SS, np.float32(np.inf))
    xs, ys = np.clip(x, 0, v.cell[2] - 1), np.clip(y, 0, v.cell[3] - 1)
    w = np.where(ok & (d < z + 0.004), np.clip(nor @ -v.fwd, 0, 1) ** POW, 0.0)
    got = sample(c['pa'], xs, ys)
    a = w * sample(c['skinhair'][..., None], xs, ys)[:, 0] * np.clip((pos[:, 1] - (head_y - 0.13)) / 0.04, 0, 1)   # none on the clothes
    # (and only where the painting differs from the bald skin's own paint: dark eyebrows that the
    # hair touches are hair-coloured and joined to it, and would be tinted with it)
    a = a * (np.abs(got - bare_at).max(1) > 0.12) * onskin
    num += got * a[:, None]; anum += a; den += w
seen = den > 0.02
alpha = np.where(seen, np.clip(anum / np.maximum(den, 1e-9), 0, 1), 0)[:, None]
alpha = alpha * alpha * (3 - 2 * alpha)
hid = np.clip(np.abs(was[hitb] - bare_at).max(1) / 0.2, 0, 1)[:, None]       # hair.py's hair on skin no view shows now
under = bare_at * (1 - hid) + tint(was[hitb]) * hid
new = np.where(seen[:, None], bare_at * (1 - alpha) + tint(num / np.maximum(anum, 1e-9)[:, None]) * alpha, under)
out = was.copy(); out[hitb] = new
changed = np.zeros((BT, BT), bool); changed[hitb] = np.abs(new - was[hitb]).max(1) > 0.01
_, (iy, ix) = ndimage.distance_transform_edt(~hitb, return_indices=True)
grow = ndimage.binary_dilation(changed, iterations=6) & ~hitb
out[grow] = out[iy[grow], ix[grow]]
print(f'skin: {int((alpha[:, 0] > 0.5).sum())} spots painted as hair, {int((seen & (alpha[:, 0] < 0.5)).sum())} back to bare skin')

g.set_image(img_of(body), Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)))
g.set_image(img_of(hair), Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8)))
g.save(dst)
save(tex, dst.replace('.glb', '_hairskin.png'))
print('wrote', dst)
