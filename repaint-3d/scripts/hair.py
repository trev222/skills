# python hair.py <bald.glb> <views.json> <photo.png> <painted.png> <out.glb>
#        [--vox 0.003] [--tris 2400] [--tol 3] [--allow 1] [--hard 0.015] [--strict front] [--proud 0.005] [--cap 0.009] [--size 1024] [--pow 6] [--mirror 1] [--topsay 0.05] [--round 0.008] [--beard 0.10] [--shift 1]
#
# Builds a hair style as a part of its own from the painter's drawings of it.
# hairsheet.py photographed a bald character from eight sides; the painter drew one hair style
# on all eight. Here:
#   1. what is hair in each drawing: paint that is hair-coloured and is either outside the bald
#      character's outline or differs from the photograph (so brows and eyes stay face)
#   2. the hair's shape: a block of space round the head is cut into 3 mm cubes, and a cube stays
#      if every view that can see it shows hair there (a view whose sight of it is blocked by the
#      body has no say). What stays is the largest shape all eight drawings agree on. Where it
#      stands less than `proud` off the skin it is dropped: there the hair is paint on the skin.
#   3. the block is turned into a light mesh (marching cubes, then thinned to `tris` triangles),
#      given a colour picture of its own, and the eight drawings are wrapped onto it
#   4. the skin under and around it is painted hair-coloured where the drawings show hair lying on
#      the skin (the hairline, the nape), so no bald skin shows at the hair's edge
#   5. it is hung on the skeleton: the head's part on the head bone, what hangs below taking the
#      weights of the body beside it (arms left out), and written into a copy of the glb as a
#      second part with its own material
# --tol: pixels a drawing's hair may be off by and still count.
# --allow: views that may be outvoted about where the hair's edge runs (the eight drawings never
#          agree exactly), but only within --hard metres of hair in that view's own drawing, and
#          never the views named by --strict (the front).
# --mirror 1: for a style that is the same on both sides. Whatever hair one side has, the other
#          side gets too. Thin things that come in pairs (a slim lock or braid in front of each
#          shoulder) are drawn a centimetre or two apart from view to view, and often only one of
#          the pair survives the vote.
# --topsay 0.05: the view from straight above has no say about anything lower than this many metres
#          under the head joint. Seen from above, a slim braid down the chest is a dot beside the
#          chin, and the painter does not draw it where it would be; that one view then forbids
#          the braid the other seven show. The side views still bound the hair front to back.
# --round 0.008: for a big, wild style (a windswept mane, a mass of loose locks). The shape is
#          rounded off by about this many metres before it is turned into a mesh. Left ragged, its
#          surface is so large that thinning it to `tris` triangles tears it into big flat planes
#          that stand centimetres off the hair. Slim locks are lost by it: not for braids.
#          It keeps the largest piece only: not for a beard that does not join the hair.
# --beard 0.10: the style has a beard or a moustache. Two things change. A patch of hair inside the
#          face counts as hair if it lies below the nose, joined to other hair or not (without this
#          only patches under the chin may stand alone, and a goatee is dropped as if it were a
#          redrawn brow). And a beard hangs from the jaw: in front of the neck the head bone holds
#          the hair this many metres further down than elsewhere, fading into the chest's weights
#          below that, so a beard turns with the head and only a long one's end stays on the chest.
#          And the nose stays in sight: nothing is built in front of the face from 6 mm under the
#          tip of the nose up to the brows, within 3.5 cm of the middle. The painter draws the nose
#          a little shorter than ours and a moustache hard up under it; with the few pixels the
#          drawings are allowed to be off by, the moustache was built over the nose's end.
# --shift 1: paint counts as changed only if it differs from the photograph moved by up to this many
#          pixels each way as well. The painter redraws small dark details a pixel off (the lacing
#          of a tunic), and brown lacing that has "changed" is taken for hair: a braid hanging
#          beside it was built with the lacing joined on.
# Run with ./pyh (it needs scikit-image and fast-simplification on top of ./py).
import sys, json, copy
import numpy as np
import xatlas
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage import measure
import fast_simplification
from core import Model, raster, sample, load_views, save

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
src, vj, photo_p, paint_p, dst = args[:5]
VOX = float(opt.get('vox', 0.003)); TRIS = int(opt.get('tris', 2400)); TOL = int(opt.get('tol', 3))
ALLOW = int(opt.get('allow', 1)); PROUD = float(opt.get('proud', 0.005)); T = int(opt.get('size', 1024))
POW = float(opt.get('pow', 6))
STRICT = opt.get('strict', 'front').split(',')   # views that are never outvoted
HARD = float(opt.get('hard', 0.015))   # with --allow: a view may be outvoted only about hair's edge, by up to this many metres
CAP = float(opt.get('cap', 0.009))     # the least thickness of hair over scalp that is drawn as hair
MIRROR = bool(int(opt.get('mirror', 0)))
TOPSAY = float(opt['topsay']) if 'topsay' in opt else None
ROUND = float(opt.get('round', 0))
BEARD = float(opt.get('beard', 0))
SHIFT = int(opt.get('shift', 0))
UNDER = 0.008          # how far under the skin the hair's block may reach, so its surface dives into the body
SS = 2
LUM = np.array([0.3, 0.59, 0.11])

m = Model(src)
views, W, H = load_views(vj)
region = json.load(open(vj))['region']
load = lambda p: np.asarray(Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
photo, paint = load(photo_p), load(paint_p)
J = {k.lower(): v for k, v in m.joints().items()}
head_x, head_y, head_z = (float(t) for t in next(v for k, v in J.items() if k.endswith('head')))


def zbuf(pos, tri, v):
    """Nearest depth of a mesh through a view, at SS times the cell's size (inf where nothing)."""
    x, y, z = v.project(pos)
    return raster(np.stack([x, y], -1)[tri] * SS, z[tri], v.cell[2] * SS, v.cell[3] * SS)[2]


def near(img, x, y, fill):
    """img at the pixel holding (x, y); `fill` outside it. Returns values and whether inside."""
    h, w = img.shape[:2]
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    out = np.full(x.shape, fill, img.dtype)
    out[ok] = img[iy[ok], ix[ok]]
    return out, ok


# ---- 1. what is hair in each drawing ---------------------------------------------------------
cells = []
for v in views:
    x, y, w, h = v.cell
    zb = zbuf(m.pos, m.tri, v)
    zc = zb.reshape(h, SS, w, SS).min((1, 3))                   # the body's nearest depth, a value a pixel
    cells.append(dict(v=v, zb=zb, zc=zc, sil=np.isfinite(zc), ph=photo[y:y + h, x:x + w], pa=paint[y:y + h, x:x + w]))
pix = []
for c in cells:                                                 # hair for certain: paint well outside the bald outline
    v = c['v']; h, w = c['sil'].shape
    c['out_by'] = ndimage.distance_transform_edt(~c['sil'])
    solid = ndimage.binary_erosion(c['pa'].min(2) < 0.9, iterations=2)
    # round the head only (above the collar): lower down the painter may have redrawn the body a
    # little fatter, and cloth outside the old outline would be taken for hair
    row = h / 2 - (head_y - 0.10 - v.center[1]) * v.s
    above = (np.arange(h)[:, None] < row) | (abs(v.fwd[1]) > 0.5)
    c['sure'] = solid & (c['out_by'] > 6) & (c['pa'] @ LUM < 0.55) & above
    pix.append(c['pa'][c['sure']])
pix = np.concatenate(pix)
if len(pix) < 500:
    sys.exit('the painting has almost no hair outside the bald outline: nothing to build')
mu = np.median(pix, 0); icov = np.eye(3) / 0.08 ** 2
for _ in range(4):                                              # the one colour most of it has, whatever else got in
    d2 = np.einsum('ni,ij,nj->n', pix - mu, icov, pix - mu)
    core_ = pix[d2 < 9]
    mu = core_.mean(0); icov = np.linalg.inv(np.cov((core_ - mu).T) + np.eye(3) * 0.015 ** 2)
hairlike = lambda im: np.einsum('...i,ij,...j->...', im - mu, icov, im - mu) < 30
print('hair colour', np.round(mu * 255).astype(int), 'from', len(core_), 'of', len(pix), 'pixels')
for c in cells:
    like = hairlike(c['pa'])
    # (changed in brightness, or in hue: brown hair over a dark green tunic is no brighter or
    # darker than the cloth, and by brightness alone a braid down his chest was not found)
    hue = lambda im: im / np.maximum(im.sum(-1, keepdims=True), 0.05)
    changed = (np.abs(c['pa'] - c['ph']).max(2) > 0.10) | (np.abs(hue(c['pa']) - hue(c['ph'])).sum(2) > 0.12)
    for dy in range(-SHIFT, SHIFT + 1):
        for dx in range(-SHIFT, SHIFT + 1):
            ph = np.roll(np.roll(c['ph'], dy, 0), dx, 1)
            changed &= (np.abs(c['pa'] - ph).max(2) > 0.10) | (np.abs(hue(c['pa']) - hue(ph)).sum(2) > 0.12)
    mask = like & (c['pa'].min(2) < 0.9) & ((c['out_by'] > 1) | changed)
    mask = ndimage.binary_opening(ndimage.binary_closing(mask, iterations=2), iterations=1)
    # only what hangs together with hair that is certain: the painter redraws brows and lashes
    # darker, and alone inside the face they are not hair
    # (hair below the chin may stand alone, though: a braid over the far shoulder shows in a side
    # view as a rope down the chest, joined to nothing, and dropped there it was built nowhere)
    lab, n = ndimage.label(mask)
    if n:
        ids = range(1, n + 1)
        size = ndimage.sum(c['sure'], lab, ids)
        area = ndimage.sum(mask, lab, ids)
        row = np.array(ndimage.center_of_mass(mask, lab, ids))[:, 0]
        chin = c['sure'].shape[0] / 2 - (head_y - (0.10 if not BEARD else -0.005) - c['v'].center[1]) * c['v'].s
        low = (row > chin) & (area >= 150) & (abs(c['v'].fwd[1]) < 0.5)
        # (and from above nothing is certain when the head lies wholly inside the shoulders' outline,
        # as a broad man's does: there any large patch counts. With none, the view from above said
        # "no hair anywhere" and nothing was built)
        low |= (area >= 150) & (abs(c['v'].fwd[1]) > 0.5)
        mask = np.isin(lab, 1 + np.nonzero((size >= 40) | low)[0])
    holes, n = ndimage.label(~mask)                             # small holes (a brow under a fringe) close up
    if n:
        size = ndimage.sum(~mask, holes, range(1, n + 1))
        mask |= np.isin(holes, 1 + np.nonzero(size < 60)[0])
    c['mask'] = mask
    c['wide'] = ndimage.binary_dilation(mask, iterations=TOL) if TOL else mask
    c['clear'] = ndimage.distance_transform_edt(~mask) > HARD * c['v'].s
    c['deep'] = np.clip((ndimage.distance_transform_edt(mask) - 1) / 3, 0, 1).astype(np.float32)   # 0 at the hair's edge, 1 four pixels in

# ---- 2. the shape: cubes every view agrees on -------------------------------------------------
half = region['half']; c0 = views[0].center
ax = [np.arange(-half, half, VOX) + VOX / 2, np.arange(region['y'][0], region['y'][1], VOX) + VOX / 2,
      np.arange(c0[2] - half, c0[2] + half, VOX) + VOX / 2]
shape = tuple(len(a) for a in ax)
G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3).astype(np.float32)
fails = np.zeros(len(G), np.int8); seen = np.zeros(len(G), bool); outside = np.zeros(len(G), bool)
last = np.zeros(len(G), np.int8)
veto = np.zeros(len(G), bool)
yes = np.zeros(len(G), np.int8); nay = np.zeros(len(G), np.int8)
for k, c in enumerate(cells):
    x, y, d = c['v'].project(G)
    hair, ok = near(c['wide'], x, y, False)
    zc, _ = near(c['zc'], x, y, np.float32(np.inf))
    no = ok & ~hair & ~(d > zc + 0.002)
    if TOPSAY is not None and abs(c['v'].fwd[1]) > 0.5:
        no &= G[:, 1] > head_y - TOPSAY
    fails += no; last[no] = k
    clear, _ = near(c['clear'], x, y, False)                    # nowhere near hair in this drawing: no vote can outweigh that
    # nor can the front view be outvoted at all: it is the face the player looks at, and outvoted
    # it let a flap of hair hang over her brow. (Making every view final about its own side of the
    # head was tried: the eight drawings differ by centimetres, and the hair came out cut flat.)
    veto |= no & (clear | (c['v'].name[5:] in STRICT))
    seen |= ok & hair & (d < zc + UNDER)
    onit = ok & (d <= zc) & (zc - d <= CAP + 0.003)           # just over the skin this view sees: is that skin under hair?
    exact, _ = near(c['mask'], x, y, False)
    yes += onit & exact; nay += onit & ~exact
    outside |= ok & (d < zc)
alone = np.bincount(last[(fails == 1) & seen], minlength=len(cells)) * VOX ** 3 * 1e6
print('cut away by one view alone (cm3):', ', '.join(f"{c['v'].name[5:]} {a:.0f}" for c, a in zip(cells, alone)))
keep = ((fails <= ALLOW) & ~veto & seen).reshape(shape)
outside = outside.reshape(shape)
if MIRROR:
    keep |= keep[::-1] & outside                                # (the block is laid out evenly about x = 0)
off = ndimage.distance_transform_edt(outside) * VOX             # how far each cube stands off the body
# Hair always covers the scalp it is drawn on, by at least CAP. The painter redraws the head a
# little differently each time, and where the drawn hair's outline happened to sit on our skull's
# own outline there was no room for any hair: the low bun came out with a hole over the crown
# and bald skin showing in it. Over the skull (not the face, neck or shoulders) any cube within
# CAP of skin that most views show under hair is hair, whatever the outlines say.
zone = (G[:, 1] > head_y + 0.05) | ((G[:, 2] < head_z - 0.015) & (G[:, 1] > head_y - 0.03))
cap = ((yes > nay) & zone).reshape(shape) & outside & (off <= CAP)
keep |= cap
if BEARD:
    face = (np.abs(m.pos[:, 0] - head_x) < 0.012) & (m.pos[:, 1] > head_y - 0.005) & (m.pos[:, 1] < head_y + 0.06)
    tip = m.pos[face][m.pos[face][:, 2].argmax()]               # the tip of the nose: the foremost point of the middle of the face
    nose = (np.abs(G[:, 0] - tip[0]) < 0.035) & (G[:, 1] > tip[1] - 0.006) & (G[:, 1] < tip[1] + 0.055) & (G[:, 2] > tip[2] - 0.035)
    print(f'nose tip {tip[1] - head_y:+.3f} m from the head joint: {int((keep & nose.reshape(shape)).sum() * VOX ** 3 * 1e6)} cm3 of hair taken off it')
    keep &= ~nose.reshape(shape)
core = keep & (off > PROUD)
r = int(np.ceil((PROUD + 0.005) / VOX))
ball = np.linalg.norm(np.stack(np.meshgrid(*[np.arange(-r, r + 1)] * 3, indexing='ij')), axis=0) <= r
solid = keep & ndimage.binary_dilation(core, ball)
lab, n = ndimage.label(solid)
if n:
    size = ndimage.sum(solid, lab, range(1, n + 1))
    solid = np.isin(lab, 1 + np.nonzero(size >= max(300, 0.02 * size.max()))[0])
if solid.sum() < 500:
    sys.exit('no hair stands off the head: the drawings do not agree on any shape')
print(f'block {shape}, hair {solid.sum() * VOX ** 3 * 1e6:.0f} cm3 in {int(ndimage.label(solid)[1])} pieces')

if ROUND:
    solid = ndimage.gaussian_filter(solid.astype(np.float32), ROUND / VOX) > 0.5
    lab, n = ndimage.label(solid)
    solid = lab == 1 + int(np.argmax(ndimage.sum(solid, lab, range(1, n + 1))))

# ---- 3. a light mesh with a picture of its own ------------------------------------------------
# Only the hair's outside is wanted: the side that lies against the head, or faces a closed pocket
# between hair and neck, is never seen, and thinning the whole surface spent most of the
# triangles there (the outside came out as a few big flat planes). "Outside" is what the open
# air reaches: the free space joined to the edge of the block.
free = ~(solid | ~outside)
lab, n = ndimage.label(free)
edge = np.zeros(shape, bool)
edge[[0, -1]] = True; edge[:, [0, -1]] = True; edge[:, :, [0, -1]] = True
air = np.isin(lab, np.unique(lab[edge & free]))
vol = ndimage.gaussian_filter(np.pad(solid, 2).astype(np.float32), 1.0)
vert, face, _, _ = measure.marching_cubes(vol, 0.5, spacing=(VOX,) * 3)
org = np.array([a[0] for a in ax])
vert = vert + org - 2 * VOX
fn = np.cross(vert[face[:, 1]] - vert[face[:, 0]], vert[face[:, 2]] - vert[face[:, 0]])
fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
at = lambda grid, p: grid[tuple(np.clip(np.round((p - org) / VOX).astype(int), 0, np.array(shape) - 1).T)]
if at(solid, vert[face].mean(1) + fn * 1.5 * VOX).mean() > 0.5:   # faces look outwards
    face = face[:, ::-1]; fn = -fn
vn = np.zeros_like(vert)
for k in range(3):
    np.add.at(vn, face[:, k], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
open_ = at(air, vert + vn * 1.5 * VOX) | at(air, vert + vn * 2.5 * VOX)
for _ in range(3):                                              # and a little past its edge, so the edge lies under the skin
    open_[face[open_[face].any(1)]] = True
face = face[open_[face].all(1)]
used, inv = np.unique(face, return_inverse=True)
vert = vert[used]; face = inv.reshape(-1, 3)
dense = len(face)
vert, face = vert.astype(np.float32), face.astype(np.int32)
for agg in (7, 8, 9, 10, 10):                                   # (one pass may stop short of the count on an open shell)
    if len(face) <= TRIS * 1.1:
        break
    vert, face = fast_simplification.simplify(vert, face, target_count=TRIS, agg=agg)
vert = vert.astype(np.float64); face = face.astype(np.int64)
print(f'outside of the hair: {dense} triangles thinned to {len(face)}')
used, inv = np.unique(face, return_inverse=True)
vert = vert[used]; face = inv.reshape(-1, 3)
fn = np.cross(vert[face[:, 1]] - vert[face[:, 0]], vert[face[:, 2]] - vert[face[:, 0]])
vn = np.zeros_like(vert)
for k in range(3):
    np.add.at(vn, face[:, k], fn)
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
atlas = xatlas.Atlas()
atlas.add_mesh(vert.astype(np.float32), face.astype(np.uint32))
po = xatlas.PackOptions(); po.resolution = T; po.padding = 4; po.bilinear = True; po.rotate_charts = True
atlas.generate(xatlas.ChartOptions(), po)
vmap, ind, uvs = atlas[0]
hv, hn, huv, ht = vert[vmap], vn[vmap], uvs.astype(np.float64), ind.astype(np.int64)
print(f'hair mesh: {len(hv)} corners, {len(ht)} triangles, {atlas.chart_count} islands')

tri, bary, _ = raster((huv * T)[ht], np.zeros((len(ht), 3)), T, T)
hit = tri >= 0
tv = ht[tri[hit]]; b = bary[hit].astype(np.float64)
pos = (hv[tv] * b[..., None]).sum(1)
nor = (hn[tv] * b[..., None]).sum(1); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
acc = np.zeros((len(pos), 3)); wsum = np.zeros(len(pos)); conf = np.zeros(len(pos))
for c in cells:
    v = c['v']
    c['zh'] = zbuf(hv, ht, v)                                   # the hair's own nearest depth
    zall = np.minimum(c['zb'], c['zh'])
    x, y, d = v.project(pos)
    z, ok = near(zall, x * SS, y * SS, np.float32(np.inf))
    facing = np.clip(nor @ -v.fwd, 0, 1)
    deep = sample(c['deep'][..., None], np.clip(x, 0, v.cell[2] - 1), np.clip(y, 0, v.cell[3] - 1))[:, 0]
    wgt = np.where(ok & (d < z + 0.006), facing ** POW * deep, 0.0)
    acc += sample(c['pa'], np.clip(x, 0, v.cell[2] - 1), np.clip(y, 0, v.cell[3] - 1)) * wgt[:, None]
    wsum += wgt
    conf = np.maximum(conf, np.where(wgt > 0, facing * deep, 0))
col = acc / np.maximum(wsum, 1e-9)[:, None]
sure = conf > 0.35
if sure.sum() < 100:
    sure = conf >= np.percentile(conf, 80)
_, j = cKDTree(pos[sure]).query(pos[~sure])
col[~sure] = col[sure][j]
tex = np.zeros((T, T, 3)); tex[hit] = col
_, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)
tex = tex[iy, ix]
print(f'hair picture: {sure.mean():.2f} of it painted, the rest filled from beside')

# ---- 4. hair painted on the skin where it lies on the skin ------------------------------------
g = m.glb; gj = g.json
prims = [p for me in gj['meshes'] for p in me['primitives']]
bmat = gj['materials'][prims[0].get('material', 0)]
img_i = gj['textures'][bmat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
skin = np.asarray(g.image(img_i).convert('RGB'), np.float32) / 255
BT = skin.shape[0]
reach = (m.pos[m.tri][..., 1] > region['y'][0]).any(1)          # only the part of the body the views hold
tri, bary, _ = raster((m.uv * BT)[m.tri[reach]], np.zeros((int(reach.sum()), 3)), BT, BT)
bhit = tri >= 0
tv = m.tri[reach][tri[bhit]]; b = bary[bhit].astype(np.float64)
pos = (m.pos[tv] * b[..., None]).sum(1)
nor = (m.smooth[tv] * b[..., None]).sum(1); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
num = np.zeros((len(pos), 3)); anum = np.zeros(len(pos)); den = np.zeros(len(pos))
# (on skin only, told by the bald character's own colour there: the height rule below let a
# short-necked dwarf's hair be painted on the top of his tunic)
hue_ = lambda c: c / np.maximum(c.sum(-1, keepdims=True), 0.05)
skin_mu = np.median(skin[bhit][(pos[:, 1] > head_y) & (pos[:, 1] < head_y + 0.05)], 0)
onskin = (np.abs(hue_(skin[bhit]) - hue_(skin_mu)).sum(1) < 0.12) & (skin[bhit] @ LUM > 0.45 * float(skin_mu @ LUM))
for c in cells:
    v = c['v']
    x, y, d = v.project(pos)
    zb, ok = near(c['zb'], x * SS, y * SS, np.float32(np.inf))
    zh, _ = near(c['zh'], x * SS, y * SS, np.float32(np.inf))
    w = np.where(ok & (d < zb + 0.004), np.clip(nor @ -v.fwd, 0, 1) ** POW, 0.0)
    xs, ys = np.clip(x, 0, v.cell[2] - 1), np.clip(y, 0, v.cell[3] - 1)
    hair = np.clip(sample(c['deep'][..., None], xs, ys)[:, 0] * 3, 0, 1)
    # hair drawn here belongs to the skin only if the hair's own shape is not standing in front of it
    stand = np.where(np.isfinite(zh), d - zh, 0.0)
    # (on the scalp itself it always does: bald skin must not show under the hair's edge from any side)
    scalp = (pos[:, 1] > head_y + 0.09) | ((pos[:, 2] < head_z - 0.015) & (pos[:, 1] > head_y - 0.03))
    # (and none below the top of the neck: hair that hangs over the shoulders is shape or nothing.
    # Painted flat on the tunic it read as a stain, and it would not move with the hair)
    a = w * hair * np.where(scalp, 1.0, np.clip(1 - (stand - 0.006) / 0.006, 0, 1)) * np.clip((pos[:, 1] - (head_y - 0.13)) / 0.04, 0, 1) * onskin
    num += sample(c['pa'], xs, ys) * a[:, None]; anum += a; den += w
alpha = np.clip(anum / np.maximum(den, 1e-9), 0, 1)[:, None]
alpha = alpha * alpha * (3 - 2 * alpha)
out = skin.copy()
out[bhit] = skin[bhit] * (1 - alpha) + num / np.maximum(anum, 1e-9)[:, None] * alpha
changed = np.zeros((BT, BT), bool); changed[bhit] = alpha[:, 0] > 0.02
_, (iy, ix) = ndimage.distance_transform_edt(~bhit, return_indices=True)   # carry the new edge out past the islands
grow = ndimage.binary_dilation(changed, iterations=6) & ~bhit
out[grow] = out[iy[grow], ix[grow]]
print(f'hair painted on the skin: {int((alpha[:, 0] > 0.5).sum())} spots')

# ---- 5. hung on the skeleton and written -------------------------------------------------------
names = [gj['nodes'][n].get('name', '').lower() for n in gj['skins'][0]['joints']]
nj = len(names)
bjo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
bwe = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']) for p in prims]).astype(np.float64)
bwe /= np.maximum(bwe.sum(1, keepdims=True), 1e-12)
dense = np.zeros((len(m.pos), nj))
for k in range(bjo.shape[1]):
    np.add.at(dense, (np.arange(len(m.pos)), bjo[:, k]), bwe[:, k])
limb = np.array([n.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky', 'thigh', 'calf', 'foot', 'ball')) for n in names])
dense[:, limb] = 0
head_i = next(i for i, n in enumerate(names) if n.endswith('head'))
chest_i = max((i for i, n in enumerate(names) if n.startswith('spine')), key=lambda i: names[i], default=head_i)
dd, jj = cKDTree(m.pos).query(hv, k=6)
wk = 1 / np.maximum(dd, 1e-4) ** 2
hw = (dense[jj] * wk[..., None]).sum(1)
none = hw.sum(1) < 1e-9
hw[none, chest_i] = 1
hw /= hw.sum(1, keepdims=True)
t = np.clip((hv[:, 1] - (head_y - 0.10)) / 0.08, 0, 1)
if BEARD:                                                       # in front of the neck, the head holds it further down
    f = np.clip((hv[:, 2] - (head_z + 0.02)) / 0.03, 0, 1) * (1 - np.clip((np.abs(hv[:, 0]) - 0.09) / 0.04, 0, 1))
    t = np.maximum(t, np.clip((hv[:, 1] - (head_y - 0.10 - 2 * BEARD * f)) / (0.08 + BEARD * f), 0, 1))
t = (t * t * (3 - 2 * t))[:, None]
one = np.zeros(nj); one[head_i] = 1
hw = hw * (1 - t) + one * t
wv = np.unique(np.round(hv, 5), axis=0, return_inverse=True)[1].reshape(-1)   # corners at one place move as one
nb = np.zeros((wv.max() + 1, nj)); cnt = np.zeros(wv.max() + 1)
for _ in range(8):                                              # even the weights out along the hair
    ww = np.zeros((wv.max() + 1, nj)); np.add.at(ww, wv, hw); cn = np.bincount(wv, minlength=wv.max() + 1)
    ww /= cn[:, None]
    nb[:] = 0; cnt[:] = 0
    for a_, b_ in ((0, 1), (1, 2), (2, 0)):
        np.add.at(nb, wv[ht[:, a_]], ww[wv[ht[:, b_]]]); np.add.at(nb, wv[ht[:, b_]], ww[wv[ht[:, a_]]])
        np.add.at(cnt, wv[ht[:, a_]], 1); np.add.at(cnt, wv[ht[:, b_]], 1)
    sm = 0.5 * ww + 0.5 * nb / np.maximum(cnt, 1)[:, None]
    hw = sm[wv] * (1 - t) + one * t
top4 = np.argsort(-hw, 1)[:, :4]
w4 = np.take_along_axis(hw, top4, 1); w4 /= w4.sum(1, keepdims=True)


def add(arr, ctype, kind, target=34962, minmax=False, normalized=False):
    while len(g.bin) % 4: g.bin.append(0)
    data = np.ascontiguousarray(arr).tobytes()
    gj['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(data), 'target': target})
    g.bin.extend(data)
    a = dict(bufferView=len(gj['bufferViews']) - 1, componentType=ctype, type=kind, count=len(arr))
    if normalized: a['normalized'] = True
    if minmax: a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
    gj['accessors'].append(a)
    return len(gj['accessors']) - 1


g.set_image(img_i, Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)))
gj['images'].append(dict(gj['images'][img_i]))
g.set_image(len(gj['images']) - 1, Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8)))
btex = gj['textures'][bmat['pbrMetallicRoughness']['baseColorTexture']['index']]
gj['textures'].append(dict(btex, source=len(gj['images']) - 1))
hmat = copy.deepcopy(bmat); hmat['name'] = 'hair'; hmat['doubleSided'] = True
hmat['pbrMetallicRoughness']['baseColorTexture']['index'] = len(gj['textures']) - 1
gj['materials'].append(hmat)
attrs = dict(POSITION=add(hv.astype(np.float32), 5126, 'VEC3', minmax=True), NORMAL=add(hn.astype(np.float32), 5126, 'VEC3'),
             TEXCOORD_0=add(huv.astype(np.float32), 5126, 'VEC2'), JOINTS_0=add(top4.astype(np.uint16), 5123, 'VEC4'),
             WEIGHTS_0=add(w4.astype(np.float32), 5126, 'VEC4'))
mesh = next(me for me in gj['meshes'] if prims[0] in me['primitives'])
mesh['primitives'].append(dict(attributes=attrs, indices=add(ht.astype(np.uint32).reshape(-1, 1), 5125, 'SCALAR', target=34963),
                               material=len(gj['materials']) - 1, mode=4))
g.save(dst)
save(tex, dst.replace('.glb', '_hairskin.png'))

# ---- how well the shape holds what each drawing shows ------------------------------------------
check = np.ones((H, W, 3), np.float32)
said = []
for c in cells:
    v = c['v']; x, y, w, h = v.cell
    shp = np.isfinite(c['zh'].reshape(h, SS, w, SS).min((1, 3)))
    said.append(f"{v.name[5:]} {(shp & c['mask']).sum() / max(1, c['mask'].sum()):.2f}")
    im = c['pa'].copy()
    im[c['mask'] ^ ndimage.binary_erosion(c['mask'])] = (0, 1, 0)       # green: what was read as hair
    im[shp ^ ndimage.binary_erosion(shp)] = (1, 0, 1)                   # pink: the shape that was built
    check[y:y + h, x:x + w] = im
save(check, dst.replace('.glb', '_check.png'))
print('drawn hair that the shape covers:', ', '.join(said))
print('wrote', dst)
