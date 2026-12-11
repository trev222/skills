# python wrap.py <in.glb> <out.glb> <views.json>:<painted.png>[:boost] ... [--size 2048] [--head 1.8]
# Wraps painted sheets back onto the model as its one colour picture.
#   1. a new layout for the picture (xatlas), the head given more room; the skeleton, weights and
#      shape are carried over untouched
#   2. each spot of the picture finds itself in every view that sees it and takes the paint there,
#      the view facing it most squarely winning; spots no view sees take their neighbours' colour
#   3. the result is written into a copy of the glb (all primitives merged onto the first material)
# --parts: the model is built in plain parts, one flat colour to a material (armour over cloth, a robot), and was photographed
#   in those colours. What no view saw is then filled from its own colour only (no steel smeared over the cloth behind a
#   canteen), and the side views paint the arms as well: plates and straps there are shape, so the views agree about them.
# --tophead 8: above the neck the sheet from above (topsheet.py, view `top`) paints as a head view does, at this boost,
#   instead of only filling in as the body sheet does there. Each spot of a helmet's crown then goes to whichever view
#   faces it most squarely. For helmets built of plates: the head sheet sees a crown's upward-facing strips only at a
#   slant, the painter's rim lines along the top of its side views miss the rims a little, and smeared across such a
#   strip they came out as brown blotches while the sheet from above had it clean. Leave it off for hair.
import sys, json
import numpy as np
import xatlas
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from core import Model, raster, sample, load_views, save
from glbio import CT, NC

FLAGS = ('--smooth', '--parts')
SMOOTH, PARTS = '--smooth' in sys.argv, '--parts' in sys.argv
argv = [a for a in sys.argv if a not in FLAGS]
opt = {argv[i][2:]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith('--')}
args = [a for a in argv[1:] if not a.startswith('--') and a not in opt.values()]
src, dst, sheets = args[0], args[1], args[2:]
T = int(opt.get('size', 2048))
HEAD_K = float(opt.get('head', 1.8))
POW = float(opt.get('pow', 6))
BEHIND = int(opt.get('behind', 10))
NPOW = float(opt.get('npow', 12))
SHINE = float(opt.get('shine', 0.35))
TOPHEAD = float(opt.get('tophead', 0))

m = Model(src)
J = m.joints()
neck_y = float(next(v for k, v in J.items() if k.lower().endswith('head'))[1])

# ---- 1. new layout -------------------------------------------------------------------------
wpos = np.zeros((m.weld.max() + 1, 3)); wpos[m.weld] = m.pos
wtri = m.weld[m.tri]
ok = (wtri[:, 0] != wtri[:, 1]) & (wtri[:, 1] != wtri[:, 2]) & (wtri[:, 0] != wtri[:, 2])
is_head = (wpos[wtri][..., 1] > neck_y - 0.05).all(1)
atlas = xatlas.Atlas()
groups = []
for sel, k in ((ok & ~is_head, 1.0), (ok & is_head, HEAD_K)):
    idx = np.nonzero(sel)[0]
    used, inv = np.unique(wtri[idx], return_inverse=True)
    atlas.add_mesh((wpos[used] * k).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32))
    groups.append(idx)
po = xatlas.PackOptions(); po.resolution = T; po.padding = max(4, T // 256); po.bilinear = True; po.rotate_charts = True
co = xatlas.ChartOptions(); co.max_iterations = 2
atlas.generate(co, po)
corner_uv = np.zeros((len(m.tri), 3, 2))
for gi, idx in enumerate(groups):
    vmap, ind, uvs = atlas[gi]
    assert len(ind) == len(idx), 'xatlas changed the face count'
    corner_uv[idx] = uvs[ind]
print('atlas', atlas.width, atlas.height, 'charts', atlas.chart_count, 'uv', corner_uv.min().round(3), corner_uv.max().round(3))
keep = np.nonzero(ok)[0]
# output vertices: one per (original vertex, new uv)
ov = m.tri[keep].reshape(-1)
cu = corner_uv[keep].reshape(-1, 2)
key = np.concatenate([(m.weld[ov] if SMOOTH else ov)[:, None].astype(np.float64), np.round(cu * 65536)], 1)
_, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
new_from = ov[first]; new_uv = cu[first]; new_tri = inv.reshape(-1, 3)
print('verts', len(m.pos), '->', len(new_from), 'tris', len(new_tri))

# ---- 2. the picture -------------------------------------------------------------------------
P = (new_uv * T)[new_tri]
tri, bary, _ = raster(P, np.zeros((len(P), 3)), T, T)
hit = tri >= 0
ti = tri[hit]; b = bary[hit].astype(np.float64)
ovt = new_from[new_tri[ti]]                                  # (N,3) original vertex of each corner
pos = (m.pos[ovt] * b[..., None]).sum(1)
nor = (m.smooth[ovt] * b[..., None]).sum(1); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
fno = m.fnor[keep][ti]
N = len(pos)
# A nose that is its own little solid is painted from the views that paint the face round it, not
# from the views its own planes happen to face. Weighted by its planes, its sides took the side
# views' paint while the cheeks beside them took the front view's, and the two never agreed at
# the join: the nose read as another material. Weighted by the face's own direction there, the
# front view paints nose and cheek alike and the paint runs on across the join.
on_nose = np.zeros(N, bool)
if len(m.set_in):
    on_nose = np.isin(m.weld[ovt], m.set_in).all(1)
    lab, body = m.pieces()
    wp = np.zeros((m.weld.max() + 1, 3)); wp[m.weld] = m.pos
    bidx = np.nonzero(lab == body)[0]
    wn = np.zeros((m.weld.max() + 1, 3)); wn[m.weld] = m.smooth
    _, j = cKDTree(wp[bidx]).query(wp[m.set_in].mean(0), k=24)
    face_dir = wn[bidx[j]].mean(0); face_dir /= np.linalg.norm(face_dir)
    nor[on_nose] = face_dir
    print('nose painted as the face looks there:', face_dir.round(2), 'over', int(on_nose.sum()), 'spots')
# An arm hangs out from the body at a slant, and only the front and back views show that slant.
# From the side it can't be seen, so there the painter draws a band round the arm level, where the
# front view has it slanting: on the arm's outer side the two disagree by a centimetre or two, and
# the cuff got a dark notch where they met. So on the arms the front and back views decide, and the
# strip down the outer side is filled from them; the side views still paint hands and shoulder caps.
on_arm = np.zeros(N); arm_share = np.zeros(N); along_arm = np.zeros(N); along_leg = np.zeros(N)
try:
    gj = m.glb.json
    jn_ = [gj['nodes'][n].get('name', '').lower() for n in gj['skins'][0]['joints']]
    armj = np.array([n.startswith(('upperarm', 'lowerarm')) for n in jn_])
    prs = [p for me in gj['meshes'] for p in me['primitives']]
    jo_ = np.concatenate([m.glb.acc(p['attributes']['JOINTS_0']) for p in prs]).astype(int)
    we_ = np.concatenate([m.glb.acc(p['attributes']['WEIGHTS_0']) for p in prs]).astype(np.float64)
    armw = (we_ * armj[jo_]).sum(1) / np.maximum(we_.sum(1), 1e-12)
    arm_share = (armw[ovt] * b).sum(1)
    on_arm = np.clip((arm_share - 0.15) / 0.5, 0, 1)
    # the whole of each limb, hand and foot included (for measuring along it, further down)
    wholearm = np.array([n.startswith(('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for n in jn_])
    wholeleg = np.array([n.startswith(('thigh', 'calf', 'foot', 'ball')) for n in jn_])
    armw2 = (we_ * wholearm[jo_]).sum(1) / np.maximum(we_.sum(1), 1e-12)
    legw2 = (we_ * wholeleg[jo_]).sum(1) / np.maximum(we_.sum(1), 1e-12)
    along_arm = np.clip(((armw2[ovt] * b).sum(1) - 0.15) / 0.5, 0, 1)
    along_leg = np.clip(((legw2[ovt] * b).sum(1) - 0.15) / 0.5, 0, 1)
except (KeyError, IndexError):
    pass
# A garment that hangs off the body (skirt.py marks its corners _GARMENT) is a thing of its own.
# Where no view saw them, body and garment never lend each other colour: the thigh hidden under a
# skirt stays trousers, not cloth that shows when the leg lifts, and the skirt stays cloth. And the
# rule about skin that is pulled out when a limb is raised does not apply to it: the middle of a
# skirt stretches when the legs part, and it is where an apron's panel is painted.
on_gar = np.zeros(N, bool)
gprs = [p for me in m.glb.json['meshes'] for p in me['primitives']]
if all('_GARMENT' in p['attributes'] for p in gprs):
    on_gar = (np.concatenate([m.glb.acc(p['attributes']['_GARMENT']) for p in gprs]).reshape(-1) > 0.5)[ovt].all(1)
    print('garment:', int(on_gar.sum()), 'spots')
acc = np.zeros((N, 3)); wsum = np.zeros(N); conf = np.zeros(N)
SS = 2
shares = []
SPREAD = m.spread()
hue = np.zeros(N, int)                     # --parts: which plain colour a spot has
if PARTS:
    from key import flat_colours
    hue = np.unique(np.round(flat_colours(m)), axis=0, return_inverse=True)[1].reshape(-1)[keep][ti]
    print('parts:', len(np.unique(hue)), 'plain colours')
HAS_HEAD = any('head' in spec.split(':')[0].rsplit('/', 1)[-1] for spec in sheets)
# Which sheet paints what. The head sheet paints from the jaw up (`up`). A neck sheet
# (necksheet.py: the neck and collar, large, seen from a little below) paints the part of the
# model its json names (`window`), fading out at that part's edges. The body sheet paints the
# rest, and under the other two only fills in: there a millimetre is half a pixel of it, and its
# collar edges and jaw line came out ragged and a few millimetres off.
up = np.clip((pos[:, 1] - (neck_y - 0.075)) / 0.04, 0, 1)
up_h = up if HAS_HEAD else np.zeros(N)
neckw = np.zeros(N)
for spec in sheets:
    win = json.load(open(spec.split(':')[0])).get('window')
    if win:
        f = win.get('fade', 0.025)
        ease = lambda t: t * t * (3 - 2 * t)
        neckw = np.maximum(neckw, ease(np.clip((pos[:, 1] - win['y'][0]) / f, 0, 1)) * ease(np.clip((win['half'] - np.abs(pos[:, 0])) / f, 0, 1)) * (1 - up_h))
for spec in sheets:
    parts = spec.split(':')
    views, W, H = load_views(parts[0])
    img = np.asarray(Image.open(parts[1]).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
    boost = float(parts[2]) if len(parts) > 2 else 1.0
    # how far each painted pixel is from the white around the figure, in pixels
    fg = ndimage.binary_fill_holes(img.min(2) < 0.93)
    inside = ndimage.distance_transform_edt(fg).astype(np.float32)[..., None]
    for v in views:
        x0, y0, w, h = v.cell
        px, py, pz = v.project(m.pos)
        vt, vb, zb = raster(np.stack([px, py], -1)[m.tri] * SS, pz[m.tri], w * SS, h * SS)
        fin = np.isfinite(zb)
        rng = ndimage.maximum_filter(np.where(fin, zb, -1e9), 3) - ndimage.minimum_filter(np.where(fin, zb, 1e9), 3)
        # ... and where two parts merely touch in the picture (an arm lying against the ribs: no jump
        # in depth, no white between): neighbours in the picture that are far apart with the limbs
        # spread. The painter's cuff ran a few pixels over that line and left gold flecks on the ribs.
        sp = np.zeros(zb.shape + (3,))
        sp[fin] = (SPREAD[m.tri[vt[fin]]] * vb[fin][..., None].astype(np.float64)).sum(1)
        jump = np.zeros(zb.shape)
        for c in range(3):
            jump = np.maximum(jump, ndimage.maximum_filter(np.where(fin, sp[..., c], -1e9), 3) - ndimage.minimum_filter(np.where(fin, sp[..., c], 1e9), 3))
        clear = (ndimage.distance_transform_edt(~(fin & ((rng > 0.025) | (jump > 0.04)))) / SS).astype(np.float32)[..., None]
        # ... and by the model's own outline, not only the painting's: where the painter fills a narrow
        # gap (a puffed cuff bridging the slit between arm and ribs), the painting has no white there
        # to warn of an edge, and the cuff's gold landed on the body's side
        own = (ndimage.distance_transform_edt(fin) / SS).astype(np.float32)[..., None]
        # ... and further out on the part behind. The painter draws a cuff or a hand a little fatter
        # than the model's, so its colour lands on whatever lies behind it, up to a centimetre or
        # two from its outline (the cuff's gold on the body's side, seen with the arm raised). A
        # spot with something nearer to the camera within BEHIND pixels of it is not painted.
        # (Behind means across a jump in depth, on its far side: a rounded limb's own outline is not one.)
        # Past BEHIND pixels the paint comes back in over as many again, not at a line: where one
        # view stops at such a shadow and another carries on, a hard stop showed as a thin line
        # (across the throat, under the chin's shadow in the view from above).
        free = np.ones(zb.shape + (1,), np.float32)
        step = fin & (rng > 0.025)
        if step.any():
            dist, (iy, ix) = ndimage.distance_transform_edt(~step, return_indices=True)
            front = ndimage.minimum_filter(np.where(fin, zb, 1e9), 3)[iy, ix]   # the near side of the nearest jump
            far = fin & (zb - front > 0.02)
            free[far, 0] = np.clip(dist[far] / (BEHIND * SS) - 1, 0, 1)
        x, y, z = v.project(pos)
        inb = (x >= 1) & (x < w - 1) & (y >= 1) & (y < h - 1)
        xi = np.clip((x * SS).astype(int), 0, w * SS - 1); yi = np.clip((y * SS).astype(int), 0, h * SS - 1)
        facing = nor @ -v.fwd
        vis = inb & (z <= zb[yi, xi] + 0.012) & (fno @ -v.fwd > 0.05) & (facing > 0.15)
        edge = np.clip((sample(inside, x + x0, y + y0)[:, 0] - 1.5) / 4.0, 0, 1)
        edge = edge * np.clip((sample(clear, x * SS, y * SS)[:, 0] - 1.5) / 3.0, 0, 1)
        edge = edge * np.clip((sample(own, x * SS, y * SS)[:, 0] - 1.5) / 4.0, 0, 1)
        edge = edge * sample(free, x * SS, y * SS)[:, 0]
        if abs(v.fwd[0]) > 0.7 and not PARTS:             # a side view: not on the arms
            edge = edge * (1 - on_arm)
        wgt = np.where(vis, np.clip(facing, 0, 1) ** POW * edge * boost, 0.0)
        if v.name.startswith('head_'):      # the head sheet hands over down the neck
            wgt *= up
        elif v.name.startswith('neck_'):    # the neck sheet: its own part, and not right at its cells' edges
            mine = neckw * np.clip((np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) - 4) / 12, 0, 1)
            wgt *= mine
        elif v.name == 'top' and TOPHEAD:   # (--tophead: the sheet from above paints the head's top as a head view does)
            wgt = wgt * (1 - 0.97 * np.clip(up_h + neckw, 0, 1)) + wgt / boost * TOPHEAD * up_h
        else:                               # and under those two the body sheet only fills in
            wgt *= 1 - 0.97 * np.clip(up_h + neckw, 0, 1)
        col = sample(img, x + x0, y + y0)
        acc += col * wgt[:, None]; wsum += wgt
        sees = np.where(vis, np.clip(facing, 0, 1) * edge, 0.0)
        if v.name.startswith('head_'):      # (a head view vouches for a spot only where it also paints it)
            sees = sees * up
        elif v.name.startswith('neck_'):
            sees = sees * mine
        else:                               # (and in the neck sheet's part the body sheet vouches for nothing:
            sees = sees * (1 - 0.97 * neckw)    # what the neck sheet didn't see there is filled from what it did)
        conf = np.maximum(conf, sees)
        k = np.nonzero(wgt > 0)[0]
        # (a neck sheet's views are chosen between more sharply AMONG THEMSELVES, further down: this
        # is each one's say in that choice. By which way a spot faces, not by where it lies round the
        # neck: sharing the neck out in quarter turns was tried, and put the joins on the front of
        # the collar, where the side views see it at a slant and draw it worst; it stepped by 5 mm.)
        sharp = (wgt[k] * np.clip(facing[k], 0, 1) ** (NPOW - POW)) if v.name.startswith('neck_') else None
        shares.append((v.name, k, col[k].astype(np.float32), wgt[k].astype(np.float32), boost, sharp))
        print(f'  {v.name:12s} paints {int((wgt > 0).sum()):8d} spots')
seen = wsum > 1e-4
gains = {}
for name, k, c, w, boost, sharp in shares:   # each view against the others, where both paint a spot squarely
    ow = wsum[k] - w
    both = (ow > 0.05) & (w > 0.05 * boost)
    if both.sum() > 500:
        other = (acc[k][both] - c[both] * w[both, None]) / ow[both, None]
        ratio = other.mean(0) / np.maximum(c[both].mean(0), 1e-6)
        print(f'  {name:12s} vs the rest: colour ratio {np.round(ratio, 3)} over {int(both.sum())} spots')
        if name.startswith('neck_'):
            gains[name] = np.clip(ratio, 0.9, 1.1)
# A neck sheet's views against each other. Each is first brought to the tone of the rest where it
# overlaps them (the view from under the chin came back 5% darker than the others, and showed
# where it took over). Then, between themselves, the one facing a spot most squarely takes nearly
# all of it (NPOW): each view redraws the collar's edges a pixel or two from the next one's, and
# shared half and half the two edges showed as a ghost beside the band. Against the other sheets
# the neck sheet's say is unchanged. (Sharpening its views' weights outright made the whole sheet
# weak wherever it was seen at a slant, and the body sheet's dark jaw line came back.)
plain = np.zeros((N, 3)); wplain = np.zeros(N); keen = np.zeros((N, 3)); wkeen = np.zeros(N)
for name, k, c, w, boost, sharp in shares:
    if sharp is not None:
        plain[k] += c * w[:, None]; wplain[k] += w
        keen[k] += c * gains.get(name, 1.0) * sharp[:, None]; wkeen[k] += sharp
has = wkeen > 1e-30
acc[has] += keen[has] / wkeen[has, None] * wplain[has, None] - plain[has]
col = np.zeros((N, 3)); col[seen] = acc[seen] / wsum[seen, None]
# A spot only glimpsed (edge-on, or by an outline) has paint that can't be trusted: the white round
# the figure or a neighbour's colour. Such spots, and those no view saw, take the colour of the
# nearest spots that were seen squarely, fading in over the glimpsed band.
# Skin that is pulled out a long way when a limb is raised (the web under an arm) is the body's
# cloth, however the paint fell on it. As the figure stands it is a few pixels in the armpit's
# corner; a cuff's corner painted there became a gold patch a hand wide with the arm up. Such
# spots are never trusted, and are filled from the body only, not from the limb.
def sides(P):
    t = P[m.tri]
    return np.stack([np.linalg.norm(t[:, i] - t[:, k], axis=1) for i, k in ((0, 1), (1, 2), (2, 0))], 1)
conf[~seen] = 0
web = ((sides(SPREAD) / np.maximum(sides(m.pos), 1e-9)).max(1) > 1.6)[keep][ti] & ~on_gar
conf[web] = 0
sure = conf > 0.45
trust = np.clip((conf - 0.3) / 0.15, 0, 1)
print('seen squarely', round(sure.mean(), 3), 'glimpsed', round(((conf > 0) & ~sure).mean(), 3), 'unseen', round((conf == 0).mean(), 3))
# "Nearest" is measured with the limbs spread (Model.spread: arms straight out, legs apart), not as
# the model stands. As it stands, an arm hangs a finger's width from the ribs, and nearest through
# the air put sleeve colour on the body's side and tunic colour inside the arm (seen as soon as the
# arms were raised). Spread, the nearest painted spots are on the same limb, round it.
need = trust < 1
if need.any():
    far = (SPREAD[ovt] * b[..., None]).sum(1)
    # ... and along a limb counts three times what round it does. A band round a sleeve then
    # carries on round the limb at its own height, shading from what one side saw into what the
    # other saw; with plain nearest, the two met along the unseen strip in lumps.
    Jl = {k.lower(): v for k, v in J.items()}
    if 'upperarm_l' in Jl and 'thigh_l' in Jl:
        out = np.maximum(np.abs(far[:, 0]) - abs(float(Jl['upperarm_l'][0])), 0)
        far[:, 0] += np.sign(far[:, 0]) * 2 * along_arm * out
        far[:, 1] -= 2 * along_leg * np.maximum(float(Jl['thigh_l'][1]) - far[:, 1], 0)
    own_parts = [on_gar, ~on_gar] if on_gar.any() else [np.ones(N, bool)]        # (body and garment each from its own)
    if PARTS:
        own_parts = [g & (hue == k) for g in own_parts for k in np.unique(hue)]
    for part in own_parts:
        nd = need & part
        own = sure & part if (sure & part).sum() >= 50 else sure
        if not nd.any():
            continue
        if PARTS:                            # (not from its odd spots: the shadow or the neighbour's paint along its edge would be spread over what is hidden)
            off = np.abs(col - np.median(col[own], axis=0)).sum(1)
            own = own & (off <= np.percentile(off[own], 70))
        tree = cKDTree(far[own][::2]); src_col = col[own][::2]
        d, i = tree.query(far[nd], k=8)
        w8 = 1.0 / (d + 0.003) ** 2
        fill = (src_col[i] * w8[..., None]).sum(1) / w8.sum(1, keepdims=True)
        col[nd] = col[nd] * trust[nd, None] + fill * (1 - trust[nd, None])
    body = sure & (arm_share < 0.3)
    if web.any() and body.any():
        for k in np.unique(hue[web]):      # (one round, unless the model is in parts)
            mine = body & (hue == k)
            mine, pulled = mine if mine.sum() >= 50 else body, web & (hue == k)
            d, i = cKDTree(far[mine][::2]).query(far[pulled], k=8)
            w8 = 1.0 / (d + 0.003) ** 2
            col[pulled] = (col[mine][::2][i] * w8[..., None]).sum(1) / w8.sum(1, keepdims=True)
        print('pulled-out skin filled from the body:', int(web.sum()), 'spots')
# A set-in nose's painted shine is toned down to the cheeks beside it. The painter lights the
# ridge of a nose; the game lights it again, and on skin this bright the red runs out first, so the
# ridge turned pale yellow against orange cheeks: "a different colour", though unlit it matched.
# Only what is lighter than the cheeks is brought down (to SHINE of the difference); shade stays.
if on_nose.any():
    npos = pos[on_nose]
    y0, y1 = npos[:, 1].min(), npos[:, 1].max()
    hw = np.abs(npos[:, 0]).max()
    ax_ = np.abs(pos[:, 0])
    cheek = sure & ~on_nose & (pos[:, 1] > y0) & (pos[:, 1] < y0 + 0.6 * (y1 - y0)) & (ax_ > hw + 0.004) & (ax_ < hw + 0.03) & (pos[:, 2] > npos[:, 2].min() - 0.03)
    if cheek.sum() > 200:
        ref = np.median(col[cheek], axis=0)
        over = col[on_nose] - ref
        cn_ = ref + np.where(over > 0, over * SHINE, over)
        # ... and at the nose's root, under the brow, the front view's paint is eyebrow and brow
        # shadow: on the root's little side planes it showed as a dark sliver beside the nose
        lw = np.array([0.3, 0.59, 0.11])
        dark = (npos[:, 1] > y0 + 0.75 * (y1 - y0)) & (cn_ @ lw < 0.82 * float(ref @ lw))
        cn_[dark] = ref * 0.88
        col[on_nose] = cn_
        print('nose shine toned to the cheeks beside it:', np.round(ref * 255).astype(int), 'from', int(cheek.sum()), 'spots')
# --hands 0.3: the hands' skin evened out. For a hand whose painting can't be trusted in detail
# (human_man: his palm was rebuilt after the painting was made, and the painter had shaded the old
# palm's two solids in two tones). On the hand's own pieces (palm, thumb, fingers; not the sleeve's
# end, which is the body's) every spot is skin: what is not skin-coloured there (a cuff's edge, the
# trousers behind a finger) becomes the hand's middle skin tone, and skin keeps only that share of
# its difference from it. The game's own light then shapes the hand.
if opt.get('hands') is not None:
    keep_ = float(opt['hands'])
    gj = m.glb.json
    jn2 = [gj['nodes'][n].get('name', '').lower() for n in gj['skins'][0]['joints']]
    handj = np.array([n.startswith(('hand', 'thumb', 'index', 'middle', 'ring', 'pinky')) for n in jn2])
    handw = (we_ * handj[jo_]).sum(1) / np.maximum(we_.sum(1), 1e-12)
    labp, bodyp = m.pieces()
    plab = labp[m.weld]
    hp = [k for k in np.unique(plab) if k != bodyp and handw[plab == k].mean() > 0.7]   # (a palm's first ring may go with the forearm)
    on_hp = np.isin(plab[ovt[:, 0]], hp)
    if on_hp.any():
        src_ = on_hp & sure if (on_hp & sure).sum() > 500 else on_hp
        ref = np.median(col[src_], axis=0)
        c = col[on_hp]
        chroma = lambda x: x / np.maximum(x.sum(-1, keepdims=True), 1e-6)
        lum = c @ np.array([0.3, 0.59, 0.11]); rl = float(ref @ np.array([0.3, 0.59, 0.11]))
        skin = (np.abs(chroma(c) - chroma(ref)).sum(1) < 0.09) & (lum > 0.62 * rl)
        col[on_hp] = np.where(skin[:, None], ref + (c - ref) * keep_, ref)
        print(f'hands evened: {int(on_hp.sum())} spots on {len(hp)} pieces, skin tone {np.round(ref * 255).astype(int)}, {int((~skin).sum())} were not skin-coloured')
if opt.get('unseen'):   # --unseen ff00ff: show the spots that were filled in that colour
    col[trust < 0.5] = [int(opt['unseen'][i:i + 2], 16) / 255 for i in (0, 2, 4)]
tex = np.zeros((T, T, 3)); tex[hit] = col
_, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)   # bleed out past the islands' edges
tex = tex[iy, ix]
cover = np.zeros((T, T)); cover[hit] = trust
save(tex, dst.replace('.glb', '_skin.png')); save(np.repeat(cover[..., None], 3, 2), dst.replace('.glb', '_seen.png'))

# ---- 3. the glb ----------------------------------------------------------------------------
g = m.glb; j = g.json
prims = [p for me in j['meshes'] for p in me['primitives']]
def raw(name):
    return np.concatenate([g.acc(p['attributes'][name]) for p in prims])
def add(arr, proto, target=None, minmax=False):
    while len(g.bin) % 4: g.bin.append(0)
    data = np.ascontiguousarray(arr).tobytes()
    bv = {'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(data)}
    if target: bv['target'] = target
    j['bufferViews'].append(bv); g.bin.extend(data)
    a = {k: v for k, v in proto.items() if k in ('componentType', 'type', 'normalized')}
    a.update(bufferView=len(j['bufferViews']) - 1, count=len(arr))
    if minmax: a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
    j['accessors'].append(a)
    return len(j['accessors']) - 1
p0 = prims[0]; at = p0['attributes']
new_at = {}
for name in list(at):
    proto = j['accessors'][at[name]]
    if name == 'TEXCOORD_0':
        new_at[name] = add(new_uv.astype(np.float32), dict(componentType=5126, type='VEC2'), 34962)
    else:
        arr = raw(name)[new_from]
        if name == 'JOINTS_0':
            # Hair can use 16-bit joint indices on a body with 8-bit indices.
            # The joined array takes the wider type, so its accessor must too.
            proto = {**proto, 'componentType': 5123 if arr.dtype.itemsize == 2 else 5121}
        if name == 'NORMAL' and SMOOTH:
            arr = m.smooth[new_from].astype(arr.dtype)
        new_at[name] = add(arr, proto, 34962, minmax=name == 'POSITION')
p0['attributes'] = new_at
p0['indices'] = add(new_tri.astype(np.uint32).reshape(-1, 1), dict(componentType=5125, type='SCALAR'), 34963)
for me in j['meshes']:
    me['primitives'] = [p for p in me['primitives'] if p is p0]
mat = j['materials'][p0.get('material', 0)]
img_i = j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
g.set_image(img_i, Image.fromarray((np.clip(tex, 0, 1) * 255).astype(np.uint8)))
g.save(dst)
print('wrote', dst)
