# The repaint method for a thing with no skeleton: a statue, a chest, a lectern. No skeleton,
# no head: the piece is photographed whole, from four sides and from the front alone, large; the painter
# paints over those photographs from its reference painting; the paint is wrapped back on as the piece's
# colour picture, beside a picture of how much each spot shines (from the code's own metal and cloth).
#   ./py prop.py sheets <piece.json> <stem> [--rows 2]   <stem>_all.png (1536 x 1024: front, left, back, right in a
#                                                   row; --rows 2: two above, two below, larger for a wide low piece)
#                                                   <stem>_front.png (the front alone, large: 1024 x 1536,
#                                                   or 1536 x 1024 for a piece wider than it is tall)
#                                                   with a .json of the views and a _mask.png beside each
#   ./py prop.py wrap <piece.json> <out.glb> <views.json>:<painted.png>[:boost] ... [--size 2048] [--outside 1]
#                                                   one glb: the shape, a new layout, the paint, the shine
# <piece.json> is a list of parts in plain colours: propfromglb.py reads one out of any glb with no skeleton,
# and a project can write its own for a piece built in code (the format is in propfromglb.py). prop.sh runs it all.
import io
import json
import struct
import sys
import numpy as np
import xatlas
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from core import View, raster, sample, save, save_views, load_views

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]


class Piece:
    """The piece's parts in one list: corners, triangles, and each triangle's colour, metalness, roughness.
    Parts on a picture of their own (the knight's sheaf cut from its painting) are left out: the painter paints those."""

    def __init__(self, path):
        j = json.load(open(path))
        pos, nor, tri, col, met, rgh = [], [], [], [], [], []
        off = 0
        for p in j['parts']:
            if p['map']:
                continue
            P = np.array(p['pos'], float).reshape(-1, 3); I = np.array(p['idx'], int).reshape(-1, 3)
            pos.append(P); nor.append(np.array(p['nor'], float).reshape(-1, 3)); tri.append(I + off); off += len(P)
            c = p['color']
            col.append(np.tile([(c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255], (len(I), 1)))
            met.append(np.full(len(I), p['metal'])); rgh.append(np.full(len(I), p['rough']))
        self.pos, self.nor, self.tri = np.concatenate(pos), np.concatenate(nor), np.concatenate(tri)
        self.col, self.met, self.rgh = np.concatenate(col), np.concatenate(met), np.concatenate(rgh)
        self.nor /= np.maximum(np.linalg.norm(self.nor, axis=1, keepdims=True), 1e-12)
        fn = np.cross(self.pos[self.tri[:, 1]] - self.pos[self.tri[:, 0]], self.pos[self.tri[:, 2]] - self.pos[self.tri[:, 0]])
        self.area = np.linalg.norm(fn, axis=1) / 2
        self.fnor = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        # a part drawn from both sides (the surcoat's cloth, a plume) faces each view on one side or the other
        self.lo, self.hi = self.pos.min(0), self.pos.max(0)


def render(pc, view, ss=2):
    """The piece through one view in its own colours, softly lit as the character sheets are: RGB and mask."""
    x, y, w, h = view.cell
    px, py, pz = view.project(pc.pos)
    tri, bary, _ = raster(np.stack([px, py], -1)[pc.tri] * ss, pz[pc.tri], w * ss, h * ss)
    hit = tri >= 0
    t = tri[hit]; b = bary[hit].astype(np.float64)
    n = (pc.nor[pc.tri[t]] * b[..., None]).sum(1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    n *= np.sign(n @ -view.fwd + 1e-9)[:, None]          # a two-sided part shows its near side lit
    key = -view.fwd + 0.45 * view.up + 0.25 * view.right
    key /= np.linalg.norm(key)
    lit = 0.62 + 0.38 * np.clip(n @ key, 0, 1) + 0.06 * np.clip(n @ -view.fwd, 0, 1)
    out = np.ones((h * ss, w * ss, 3))
    out[hit] = np.clip(pc.col[t] * lit[:, None], 0, 1)
    img = Image.fromarray((out * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    mask = Image.fromarray((hit * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255, np.asarray(mask, np.float32) / 255


def sheet(pc, views, W, H, stem):
    img = np.ones((H, W, 3), np.float32); mask = np.zeros((H, W), np.float32)
    for v in views:
        x, y, w, h = v.cell
        img[y:y + h, x:x + w], mask[y:y + h, x:x + w] = render(pc, v)
    save(img, stem + '.png'); save(np.repeat(mask[..., None], 3, 2), stem + '_mask.png')
    save_views(views, W, H, stem + '.json')


DIRS = [('front', (0, 0, -1)), ('left', (-1, 0, 0)), ('back', (0, 0, 1)), ('right', (1, 0, 0))]


def sheets(pc, stem):
    lo, hi = pc.lo, pc.hi
    c = (lo + hi) / 2
    wide, deep, tall = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    W, H, pad = 1536, 1024, 26
    s = min((W - 8 * pad) / (2 * wide + 2 * deep), (H - 2 * 40) / tall)
    cw = [wide * s + 2 * pad, deep * s + 2 * pad, wide * s + 2 * pad, deep * s + 2 * pad]
    x0 = (W - sum(cw)) / 2
    views = []
    for (name, f), w in zip(DIRS, cw):
        views.append(View(name, f, c, s, (round(x0), 0, round(w), H)))
        x0 += w
    if opt.get('rows') == '2':                               # --rows 2: front and left above, back and right below.
        s = min((W - 4 * pad) / (wide + deep), (H / 2 - 2 * 24) / tall)      # A piece wider than it is tall (a shoulder
        cw = [wide * s + 2 * pad, deep * s + 2 * pad]                        # piece, a mantle) comes out up to twice as large.
        views = []
        for r in range(2):
            x0 = (W - sum(cw)) / 2
            for (name, f), w in zip(DIRS[r * 2:r * 2 + 2], cw):
                views.append(View(name, f, c, s, (round(x0), r * H // 2, round(w), H // 2)))
                x0 += w
    sheet(pc, views, W, H, stem + '_all')
    print('all sides', round(s), 'px/m')
    W2, H2 = (1024, 1536) if tall >= wide else (1536, 1024)     # a wide piece lies better on a landscape sheet
    s2 = min((W2 - 2 * 40) / wide, (H2 - 2 * 40) / tall)
    sheet(pc, [View('big_front', (0, 0, -1), c, s2, (0, 0, W2, H2))], W2, H2, stem + '_front')
    print('front alone', round(s2), 'px/m')


def wrap(pc, dst, specs, T):
    POW, BEHIND = 6.0, 10
    # ---- a new layout: one island per run of faces, welded where corners meet
    q = np.round(pc.pos, 5)
    _, weld = np.unique(q, axis=0, return_inverse=True); weld = weld.reshape(-1)
    wpos = np.zeros((weld.max() + 1, 3)); wpos[weld] = pc.pos
    wtri = weld[pc.tri]
    ok = (wtri[:, 0] != wtri[:, 1]) & (wtri[:, 1] != wtri[:, 2]) & (wtri[:, 0] != wtri[:, 2]) & (pc.area > 1e-10)
    keep = np.nonzero(ok)[0]
    # How much of the picture each face gets. A piece built in code is mostly parts pushed into one another:
    # given room by size alone, 61% of the knight's picture went to faces no one can see (inside the
    # plates, under the plinth). Faces the paintings show from the front or sides get full room; those
    # only the back view shows, half (the piece stands against a wall); those seen only from above (the
    # plinth's ledges, the shoulders' tops), a third; the rest almost none. The shape is not changed.
    SS = 2
    looks = {}
    for spec in specs:
        views, _, _ = load_views(spec.split(':')[0])
        for v in views:
            px, py, pz = v.project(pc.pos)
            looks[v.name] = (v, raster(np.stack([px, py], -1)[pc.tri] * SS, pz[pc.tri], v.cell[2] * SS, v.cell[3] * SS))
    c = (pc.lo + pc.hi) / 2
    s = 1000 / np.linalg.norm(pc.hi - pc.lo)
    above = []
    for az in (0, -45, 45, -90, 90):
        for el in (30, 60):
            a, e_ = np.radians(az), np.radians(el)
            v = View(f'above{az}_{el}', (-np.sin(a) * np.cos(e_), -np.sin(e_), -np.cos(a) * np.cos(e_)), c, s, (0, 0, 1024, 1024))
            px, py, pz = v.project(pc.pos)
            above.append(raster(np.stack([px, py], -1)[pc.tri], pz[pc.tri], 1024, 1024)[0])
    def counts(bufs):
        n = np.zeros(len(pc.tri))
        for t in bufs:
            n += np.bincount(t[t >= 0], minlength=len(pc.tri))
        return n
    shown = counts([r[0] for v, r in looks.values() if v.fwd[2] < 0.5])
    backs = counts([r[0] for v, r in looks.values() if v.fwd[2] >= 0.5])
    tops = counts(above)
    room = np.where(shown > 0, 1.0, np.where(backs > 0, 0.5, np.where(tops > 0, 0.35, 0.06)))
    print('faces by room: full', int((room[keep] == 1).sum()), 'half', int((room[keep] == 0.5).sum()),
          'third', int((room[keep] == 0.35).sum()), 'hidden', int((room[keep] == 0.06).sum()))
    atlas = xatlas.Atlas()
    groups = []
    for k in (1.0, 0.5, 0.35, 0.06):
        idx = keep[room[keep] == k]
        if not len(idx):
            continue
        used, inv = np.unique(wtri[idx], return_inverse=True)
        atlas.add_mesh((wpos[used] * k).astype(np.float32), inv.reshape(-1, 3).astype(np.uint32))
        groups.append(idx)
    po = xatlas.PackOptions(); po.resolution = T; po.padding = max(4, T // 256); po.bilinear = True; po.rotate_charts = True
    co = xatlas.ChartOptions(); co.max_iterations = 2
    atlas.generate(co, po)
    corner_uv = np.zeros((len(pc.tri), 3, 2))
    for gi, idx in enumerate(groups):
        vmap, ind, uvs = atlas[gi]
        assert len(ind) == len(idx), 'xatlas changed the face count'
        corner_uv[idx] = uvs[ind]
    corner_uv = corner_uv[keep]
    ov = pc.tri[keep].reshape(-1); cu = corner_uv.reshape(-1, 2)
    key = np.concatenate([ov[:, None].astype(np.float64), np.round(cu * 65536)], 1)   # the code's own corners kept: hard edges stay hard
    _, first, inv2 = np.unique(key, axis=0, return_index=True, return_inverse=True)
    new_from = ov[first]; new_uv = cu[first]; new_tri = inv2.reshape(-1, 3)
    e = np.diff((new_uv * T)[new_tri], axis=1)
    area_px = np.abs(e[:, 0, 0] * e[:, 1, 1] - e[:, 0, 1] * e[:, 1, 0]).sum() / 2
    print('atlas charts', atlas.chart_count, 'verts', len(pc.pos), '->', len(new_from), 'tris', len(new_tri),
          'about', round(float(np.sqrt(area_px / pc.area[keep].sum()))), 'px/m in the picture')
    # ---- every spot of the picture: where it lies on the piece, which way it faces, what it is made of
    P = (new_uv * T)[new_tri]
    tri, bary, _ = raster(P, np.zeros((len(P), 3)), T, T)
    hit = tri >= 0
    ti = tri[hit]; b = bary[hit].astype(np.float64)
    ovt = new_from[new_tri[ti]]
    pos = (pc.pos[ovt] * b[..., None]).sum(1)
    nor = (pc.nor[ovt] * b[..., None]).sum(1); nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    ft = keep[ti]
    fno = pc.fnor[ft]
    N = len(pos)
    acc = np.zeros((N, 3)); wsum = np.zeros(N); conf = np.zeros(N)
    for spec in specs:
        parts = spec.split(':')
        views, W, H = load_views(parts[0])
        img = np.asarray(Image.open(parts[1]).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
        boost = float(parts[2]) if len(parts) > 2 else 1.0
        fg = ndimage.binary_fill_holes(img.min(2) < 0.93)
        inside = ndimage.distance_transform_edt(fg).astype(np.float32)[..., None]
        for v in views:
            x0, y0, w, h = v.cell
            vt, vb, zb = looks[v.name][1]
            fin = np.isfinite(zb)
            rng = ndimage.maximum_filter(np.where(fin, zb, -1e9), 3) - ndimage.minimum_filter(np.where(fin, zb, 1e9), 3)
            clear = (ndimage.distance_transform_edt(~(fin & (rng > 0.025))) / SS).astype(np.float32)[..., None]
            own = (ndimage.distance_transform_edt(fin) / SS).astype(np.float32)[..., None]
            # paint just past a nearer part's outline is that part's, drawn a little fat: not the part behind's
            free = np.ones(zb.shape + (1,), np.float32)
            step = fin & (rng > 0.025)
            if step.any():
                dist, (iy, ix) = ndimage.distance_transform_edt(~step, return_indices=True)
                front = ndimage.minimum_filter(np.where(fin, zb, 1e9), 3)[iy, ix]
                far = fin & (zb - front > 0.02)
                free[far, 0] = np.clip(dist[far] / (BEHIND * SS) - 1, 0, 1)
            x, y, z = v.project(pos)
            inb = (x >= 1) & (x < w - 1) & (y >= 1) & (y < h - 1)
            xi = np.clip((x * SS).astype(int), 0, w * SS - 1); yi = np.clip((y * SS).astype(int), 0, h * SS - 1)
            facing = np.abs(nor @ -v.fwd)          # two-sided parts: either side may face the view
            fside = fno @ -v.fwd
            nearest = np.abs(z - zb[yi, xi]) <= 0.012
            vis = inb & nearest & (np.abs(fside) > 0.05) & (facing > 0.15)
            if opt.get('outside'):                 # --outside 1: a face takes paint only from the side it looks out of.
                vis &= fside > 0.05                # (a hood: the front view sees its inside through the opening for
                                                   # the face, and that lining's paint went onto the back of the hood)
            edge = np.clip((sample(inside, x + x0, y + y0)[:, 0] - 1.5) / 4.0, 0, 1)
            edge = edge * np.clip((sample(clear, x * SS, y * SS)[:, 0] - 1.5) / 3.0, 0, 1)
            edge = edge * np.clip((sample(own, x * SS, y * SS)[:, 0] - 1.5) / 4.0, 0, 1)
            edge = edge * sample(free, x * SS, y * SS)[:, 0]
            wgt = np.where(vis, np.clip(facing, 0, 1) ** POW * edge * boost, 0.0)
            col = sample(img, x + x0, y + y0)
            acc += col * wgt[:, None]; wsum += wgt
            conf = np.maximum(conf, np.where(vis, np.clip(facing, 0, 1) * edge, 0.0))
            print(f'  {v.name:10s} paints {int((wgt > 0).sum()):8d} spots')
    seen = wsum > 1e-4
    col = np.zeros((N, 3)); col[seen] = acc[seen] / wsum[seen, None]
    conf[~seen] = 0
    sure = conf > 0.45
    trust = np.clip((conf - 0.3) / 0.15, 0, 1)
    print('seen squarely', round(sure.mean(), 3), 'glimpsed', round(((conf > 0) & ~sure).mean(), 3), 'unseen', round((conf == 0).mean(), 3))
    # what no view saw squarely takes the colour of the nearest spots that were, on the same stuff
    # (gold from gold, cloth from cloth), so a plume's hidden side is never steel-coloured
    stuff = np.round(pc.col[ft] * 255).astype(int) @ np.array([65536, 256, 1])
    need = trust < 1
    for k in np.unique(stuff[need]):
        mine = stuff == k
        src = sure & mine
        if src.sum() < 8:
            src = sure
        tree = cKDTree(pos[src][::2]); src_col = col[src][::2]
        sel = need & mine
        d, i = tree.query(pos[sel], k=8)
        w8 = 1.0 / (d + 0.003) ** 2
        fill = (src_col[i] * w8[..., None]).sum(1) / w8.sum(1, keepdims=True)
        col[sel] = col[sel] * trust[sel, None] + fill * (1 - trust[sel, None])
    if opt.get('unseen'):
        col[trust < 0.5] = [int(opt['unseen'][i:i + 2], 16) / 255 for i in (0, 2, 4)]
    tex = np.zeros((T, T, 3)); tex[hit] = col
    mr = np.zeros((T, T, 3)); mr[hit, 1] = pc.rgh[ft]; mr[hit, 2] = pc.met[ft]; mr[hit, 0] = 1
    _, (iy, ix) = ndimage.distance_transform_edt(~hit, return_indices=True)
    tex = tex[iy, ix]; mr = mr[iy, ix]
    cover = np.zeros((T, T)); cover[hit] = trust
    save(tex, dst.replace('.glb', '_paint.png')); save(np.repeat(cover[..., None], 3, 2), dst.replace('.glb', '_seen.png'))
    write_glb(dst, pc.pos[new_from], pc.nor[new_from], new_uv, new_tri, tex, mr)


def write_glb(path, pos, nor, uv, tri, tex, mr, size=None):
    """A plain glb: one mesh, one material, its colour and shine pictures (JPEG) inside."""
    bin_ = bytearray(); views, accs = [], []

    def blob(data, target=None):
        while len(bin_) % 4: bin_.append(0)
        views.append({'buffer': 0, 'byteOffset': len(bin_), 'byteLength': len(data), **({'target': target} if target else {})})
        bin_.extend(data)
        return len(views) - 1

    def acc(arr, ctype, typ, target, minmax=False):
        a = {'bufferView': blob(np.ascontiguousarray(arr).tobytes(), target), 'componentType': ctype, 'count': len(arr), 'type': typ}
        if minmax: a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        accs.append(a)
        return len(accs) - 1

    def jpeg(img, q):
        im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
        b = io.BytesIO(); im.save(b, 'JPEG', quality=q, subsampling=0); return b.getvalue()

    at = {'POSITION': acc(pos.astype(np.float32), 5126, 'VEC3', 34962, True), 'NORMAL': acc(nor.astype(np.float32), 5126, 'VEC3', 34962),
          'TEXCOORD_0': acc(uv.astype(np.float32), 5126, 'VEC2', 34962)}
    ix = acc(tri.astype(np.uint32).reshape(-1), 5125, 'SCALAR', 34963)
    imgs = [{'bufferView': blob(jpeg(tex, 90)), 'mimeType': 'image/jpeg'}, {'bufferView': blob(jpeg(mr, 92)), 'mimeType': 'image/jpeg'}]
    j = {'asset': {'version': '2.0', 'generator': 'repaint-3d prop.py'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
         'nodes': [{'mesh': 0, 'name': 'piece'}], 'meshes': [{'primitives': [{'attributes': at, 'indices': ix, 'material': 0}]}],
         'materials': [{'name': 'painted', 'doubleSided': True, 'pbrMetallicRoughness': {
             'baseColorTexture': {'index': 0}, 'metallicRoughnessTexture': {'index': 1}, 'metallicFactor': 1, 'roughnessFactor': 1}}],
         'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}], 'samplers': [{'magFilter': 9729, 'minFilter': 9987}],
         'images': imgs, 'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(bin_)}]}
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    while len(bin_) % 4: bin_.append(0)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)
    open(path, 'wb').write(out)
    print('wrote', path, round(len(out) / 1e6, 2), 'MB')


if __name__ == '__main__':
    cmd, src = args[0], args[1]
    pc = Piece(src)
    print('piece', len(pc.pos), 'corners', len(pc.tri), 'triangles, size', (pc.hi - pc.lo).round(3))
    if cmd == 'sheets':
        sheets(pc, args[2])
    elif cmd == 'wrap':
        wrap(pc, args[2], args[3:], int(opt.get('size', 2048)))
