# python finish.py <plain.glb> <painted.glb> <out.glb> [--key key.json] [--lift 1.3] [--glow 1.1] [--size 2048] [--webp]
# The last step for a model that was built in plain parts: the painted model made ready for a game.
# The painting gives the colour picture and nothing else. This puts back what the plain model knew and the
# painting could not carry. <plain.glb> is the model as it was photographed (for a prop or a room, its parts list .json),
# <painted.glb> the wrap's out.glb.
#   edges   the wrap smooths every normal, which turns a bevelled plate into a pillow. Each triangle is found again
#           in the plain model by where it is, and takes its own normals back. Always done.
#   lift    painters paint dark things darker than a game's light can show. --lift brightens the picture's shadows
#           and middle tones and leaves its lights alone: 1.55 was right for dark camouflage under an overcast sky,
#           1.15 for rusty steel, 1 changes nothing. Look at it in the game's own light before choosing.
#   shine   with a key (key.py says what it holds): a roughness/metalness picture from each part's plain colour.
#           Keep bare metal rough (0.5 to 0.7) and half metallic at most: polished, it throws white spots into a
#           game's bloom, and painted steel at full metalness goes dark and brown.
#   glow    with a key: the parts that are lights become the glow picture, in their own colour, shaded by the paint
#   wear    with a key: bright bare metal along the sharp edges of the parts that ask for it, worked out from the
#           shape, so it is as crisp and even on every plate whichever view painted it
# Not for a skin of skin and cloth alone: it has no hard edges to get back.
import io
import sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from core import Model, raster
import key as K

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--') and argv[i] != '--webp'}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--') and argv[i - 1] != '--webp')]
if len(args) != 3:
    sys.exit('usage: finish.py <plain.glb> <painted.glb> <out.glb> [--key key.json] [--lift 1.3] [--glow 1.1] [--size 2048] [--webp]')
plain_path, painted_path, out_path = args
size, lift, glow_k, webp = int(opt.get('size', 2048)), float(opt.get('lift', 1)), float(opt.get('glow', 1.1)), '--webp' in argv
S = min(size, 1024)                                          # the shine and glow pictures: parts are big, they need no more
STEEL = np.array((0.76, 0.77, 0.78))                         # worn edges: bright bare metal, rather rough

A = K.Parts(plain_path) if plain_path.endswith('.json') else Model(plain_path)
B = Model(painted_path)
if len(B.glb.prims()) != 1:
    sys.exit(f'{painted_path}: one mesh part expected (give the wrap\'s own out.glb)')

# ---- every painted triangle found again in the plain model, by its middle
dist, match = cKDTree(A.pos[A.tri].mean(1)).query(B.pos[B.tri].mean(1))
reach = 0.001 * max(1.0, float(np.ptp(A.pos, axis=0).max()))
print(f'{len(B.tri)} painted triangles, {len(A.tri)} plain; furthest match {dist.max() * 1000:.3f} mm')
if dist.max() > reach:
    sys.exit('the painted model is not this plain model: its shape was changed after the photographs (or a piece was left out)')

# ---- edges: each corner takes the normal its own corner had
pa, pb = A.pos[A.tri[match]], B.pos[B.tri]
corner = np.linalg.norm(pb[:, :, None] - pa[:, None], axis=-1).argmin(2)
nor = np.take_along_axis(A.nor[A.tri[match]], corner[..., None], 1).reshape(-1, 3)
flat = B.tri.reshape(-1)
_, first, inv = np.unique(np.concatenate([flat[:, None], np.round(nor, 3)], 1), axis=0, return_index=True, return_inverse=True)
src, tri = flat[first], inv.reshape(-1, 3)
prim = B.glb.json['meshes'][0]['primitives'][0]
attrs = {n: B.glb.acc(i)[src] for n, i in prim['attributes'].items() if n != 'TANGENT'}
attrs['NORMAL'] = nor[first].astype(np.float32)
print(f'{len(B.pos)} smooth corners -> {len(src)} with their edges back')

j = B.glb.json
mat = j['materials'][prim.get('material', 0)]
pbr = mat['pbrMetallicRoughness']
tex = pbr['baseColorTexture']['index']
painted = B.glb.image(j['textures'][tex]['source']).convert('RGB')
if painted.size != (size, size):
    painted = painted.resize((size, size), Image.LANCZOS)
paint = np.asarray(painted, np.float32) / 255
colour = paint ** (1 / lift) if lift != 1 else paint.copy()
B.glb.set_prim(prim, attrs, tri)


def put(img, q):
    """A picture added to the file, as a texture; its number."""
    im, buf = Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)), io.BytesIO()
    im.save(buf, 'WEBP', quality=q, method=4) if webp else im.save(buf, 'JPEG', quality=q + 2, subsampling=0)
    while len(B.glb.bin) % 4: B.glb.bin.append(0)
    j['bufferViews'].append({'buffer': 0, 'byteOffset': len(B.glb.bin), 'byteLength': len(buf.getvalue())})
    B.glb.bin.extend(buf.getvalue())
    j['images'].append({'bufferView': len(j['bufferViews']) - 1, 'mimeType': 'image/webp' if webp else 'image/jpeg'})
    t = {'source': len(j['images']) - 1, 'sampler': 0}
    if webp:                                                 # (`source` kept beside the extension, pointing at the same picture)
        t['extensions'] = {'EXT_texture_webp': {'source': t['source']}}
    j['textures'].append(t)
    return len(j['textures']) - 1


orm = emis = None
if 'key' in opt:
    entries, which = K.read(opt['key'], A)
    cls = which[match]
    get = lambda n: np.array([e[n] for e in entries], float)
    uv = B.uv[B.tri]
    # which entry of the key every pixel belongs to: lights drawn last, so they win a shared edge
    lab = Image.new('L', (S, S), 255)
    d = ImageDraw.Draw(lab)
    for t in np.argsort(get('glow')[cls], kind='stable'):
        d.polygon([tuple(p) for p in uv[t] * S], fill=int(cls[t]), outline=int(cls[t]))
    lab = np.array(lab)
    known = lab != 255
    _, (iy, ix) = ndimage.distance_transform_edt(~known, return_indices=True)
    spread = lab[iy, ix]                                     # every pixel takes the nearest part's: no dark seams between islands
    rough, metal, lit = (get(n)[spread] for n in ('rough', 'metal', 'glow'))

    if (get('shade')[np.unique(cls)] < 1).any():             # (after the lift, which would undo it)
        k = Image.fromarray(get('shade')[spread].astype(np.float32)).resize((size, size), Image.NEAREST)
        colour *= np.asarray(k)[..., None]

    # wear: bright metal along the plain model's own sharp edges, part by part
    bright = np.zeros((size, size), np.float32)
    if (get('wear')[np.unique(which)] > 0).any():
        part = K.solids(A, which)
        ti, bary, _ = raster(uv * size, np.zeros((len(uv), 3)), size, size)
        on = ti >= 0
        where = np.zeros((size, size, 3), np.float32)
        where[on] = (B.pos[B.tri[ti[on]]] * bary[on][..., None]).sum(1)
        at = np.where(on, part[match][np.maximum(ti, 0)], -1)
        dark = np.zeros_like(bright)
        n = A.fnor
        boxes = ndimage.find_objects(at + 1)
        for p in np.unique(part[get('wear')[which] > 0]):
            sl = boxes[p] if p < len(boxes) else None
            if sl is None:
                continue
            f = np.nonzero(part == p)[0]
            w = float(get('wear')[which[f[0]]])
            share = {}                                       # the part's edges: open, or where two faces meet at more than 48 degrees
            for t in f:
                for a, b in ((0, 1), (1, 2), (2, 0)):
                    a, b = A.tri[t, a], A.tri[t, b]
                    share.setdefault((min(A.weld[a], A.weld[b]), max(A.weld[a], A.weld[b])), []).append((t, a, b))
            pts = []
            for fs in share.values():
                if len(fs) == 2 and n[fs[0][0]] @ n[fs[1][0]] > np.cos(np.radians(48)):
                    continue
                a, b = A.pos[fs[0][1]], A.pos[fs[0][2]]
                pts.append(a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / (w * 0.4))))[:, None])
            if not pts:
                continue
            mine = at[sl] == p
            dd, _ = cKDTree(np.concatenate(pts)).query(where[sl][mine])
            bright[sl][mine] = np.clip((w - dd) / (w * 0.22) + 0.5, 0, 1)
            dark[sl][mine] = np.exp(-((dd - w * 1.22) / (w * 0.30)) ** 2)     # a thin dark line where the paint stops
        r = np.random.default_rng(3)
        grain = ndimage.gaussian_filter(r.standard_normal((size, size)), 1.2) * 0.10 + ndimage.gaussian_filter(r.standard_normal((size, size)), 9) * 0.55
        steel = np.clip(STEEL * (1 + np.clip(grain, -0.28, 0.16))[..., None], 0, 1)
        colour *= (1 - 0.55 * dark * (1 - bright))[..., None]
        colour = colour * (1 - bright)[..., None] + steel * bright[..., None]
        far, (iy, ix) = ndimage.distance_transform_edt(~on, return_indices=True)
        gut = ~on & (far < 7)                                # into the gutter, so no dark hairline shows where two islands meet
        colour[gut], bright[gut] = colour[iy, ix][gut], bright[iy, ix][gut]
        print(f'worn edges cover {(bright[on] > 0.5).mean() * 100:.1f}% of the surface')

    small = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((S, S), Image.LANCZOS), np.float32) / 255
    # shine: a little of the paint's own light and dark let into the roughness, so scuffs read
    grey = small(colour).mean(-1)
    rough = np.clip(rough - (grey - ndimage.gaussian_filter(grey, 6)) * 0.4 * (metal > 0.2), 0.32, 1.0)
    orm = np.stack([np.ones_like(rough), rough, metal], -1)
    if bright.any():
        b = small(bright)[..., None]
        orm = orm * (1 - b) + np.array((1.0, 0.54, 0.35)) * b

    # glow: only where a light was built, in its own colour; the paint gives its light and dark (a screen's figures, a cell's bands)
    if (get('glow')[np.unique(cls)] > 0).any():
        is_lit = lit > 0
        soft = ndimage.gaussian_filter(is_lit.astype(float), 0.8) * (is_lit | ndimage.binary_dilation(known & (get('glow')[np.minimum(lab, len(entries) - 1)] > 0), iterations=3))
        value = small(paint).max(-1)
        tone = 0.30 + 0.70 * np.clip(value / max(float(np.percentile(value[is_lit], 90)), 0.05), 0, 1)
        hue = np.where(is_lit[..., None], np.array([e['light'] for e in entries])[spread], small(paint))
        strength = ndimage.grey_dilation(lit.astype(float), size=5)
        emis = np.clip(hue * tone[..., None] * strength[..., None] * soft[..., None], 0, 1)
        print(f'lights cover {is_lit[known].mean() * 100:.1f}% of the surface')

j.setdefault('samplers', [])
if not j['samplers']:
    j['samplers'].append({'magFilter': 9729, 'minFilter': 9987})
if orm is not None:                                          # (the painted file's own pictures go: compact() drops what nothing points at)
    j['images'], j['textures'] = [], []
    pbr['baseColorTexture'] = {'index': put(colour, 90)}
    pbr['metallicRoughnessTexture'] = {'index': put(orm, 88)}
    pbr['metallicFactor'] = pbr['roughnessFactor'] = 1.0
    pbr.pop('baseColorFactor', None)
    for k in ('normalTexture', 'occlusionTexture', 'emissiveTexture', 'emissiveFactor'):
        mat.pop(k, None)
    if emis is not None:
        mat['emissiveTexture'] = {'index': put(emis, 90)}
        mat['emissiveFactor'] = [1.0, 1.0, 1.0]
        mat.setdefault('extensions', {})['KHR_materials_emissive_strength'] = {'emissiveStrength': glow_k}
else:
    pbr['baseColorTexture'] = {'index': put(colour, 90)}
used = set(j.get('extensionsUsed', []))
used |= {'EXT_texture_webp'} if webp else set()
used |= {'KHR_materials_emissive_strength'} if emis is not None else set()
if used:
    j['extensionsUsed'] = sorted(used)
B.glb.save(out_path)
import os  # noqa: E402
print(f'{out_path}: {len(tri)} triangles, {len(src)} corners, {os.path.getsize(out_path) / 1024:.0f} KB')
