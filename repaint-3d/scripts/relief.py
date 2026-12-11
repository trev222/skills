# python relief.py <painted.glb> [<out.glb>] [--size 2048] [--depth 2.0] [--look relief.png] [--webp]
# A relief (normal) picture read out of the paint. The painter paints rivets, seams, louvres and chipped edges, but as
# flat colour: under a game's moving light they stay flat. This reads them back as heights, so they catch the light:
#   thin dark things (a seam, the shadow side of a rivet, a slot)       sink
#   thin bright things (a chipped edge, a rivet's top, a weld bead)     stand up
#   broad changes of colour (a camouflage block, a hazard stripe)       stay level: they are paint, not shape
# Lights are left flat. Run it last, on a finished file. It was made for large hard things seen close (a ship, the
# inside of a cabin); a small figure does not need it, and skin and cloth come out pitted. Check that your engine reads
# the green channel as glTF does (+y): if rivets look sunk, it does not.
import io
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from glbio import Glb

a = sys.argv[1:]
opt = {a[i][2:]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith('--') and a[i] != '--webp'}
args = [x for i, x in enumerate(a) if not x.startswith('--') and not (i and a[i - 1].startswith('--') and a[i - 1] != '--webp')]
size, depth = int(opt.get('size', 2048)), float(opt.get('depth', 2.0))
g = Glb(args[0]); j = g.json
mat = j['materials'][0]
if 'normalTexture' in mat:
    sys.exit(f'{args[0]} already has a relief picture')
pic = lambda t: g.image(j['textures'][t['index']]['source'])
lum = np.asarray(pic(mat['pbrMetallicRoughness']['baseColorTexture']).convert('RGB').resize((size, size), Image.LANCZOS).convert('L'), np.float32) / 255
k = max(3, int(round(size / 2048 * 5)) | 1)                          # how wide a "thin" thing may be, in pixels
dark = np.clip(ndimage.grey_closing(lum, size=k) - lum - 0.07, 0, None)     # only what stands well clear of the paint round it:
bright = np.clip(lum - ndimage.grey_opening(lum, size=k) - 0.09, 0, None)   # a camouflage block is a small step of tone, a seam a deep one
h = 0.7 * bright - 1.0 * dark + 0.05 * (lum - ndimage.gaussian_filter(lum, 1.5))
if 'emissiveTexture' in mat:
    glow = np.asarray(pic(mat['emissiveTexture']).convert('L').resize((size, size), Image.LANCZOS), np.float32) / 255
    h *= 1 - np.clip(ndimage.gaussian_filter(glow, 2) * 6, 0, 1)
h = ndimage.gaussian_filter(h, 0.6)
n = np.stack([-ndimage.sobel(h, axis=1) * depth * size / 2048, ndimage.sobel(h, axis=0) * depth * size / 2048, np.ones_like(h)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
img = Image.fromarray(((n * 0.5 + 0.5) * 255).round().astype(np.uint8))
if 'look' in opt:
    img.save(opt['look'])
buf = io.BytesIO()
webp = '--webp' in a
img.save(buf, 'WEBP', lossless=True, quality=70, method=4) if webp else img.save(buf, 'PNG', optimize=True)
while len(g.bin) % 4: g.bin.append(0)
j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(buf.getvalue())})
g.bin.extend(buf.getvalue())
j['images'].append({'bufferView': len(j['bufferViews']) - 1, 'mimeType': 'image/webp' if webp else 'image/png'})
tex = {'source': len(j['images']) - 1, **({'sampler': 0} if j.get('samplers') else {})}
if webp:
    tex['extensions'] = {'EXT_texture_webp': {'source': tex['source']}}
    j['extensionsUsed'] = sorted(set(j.get('extensionsUsed', [])) | {'EXT_texture_webp'})
j['textures'].append(tex)
mat['normalTexture'] = {'index': len(j['textures']) - 1, 'scale': 1.0}
g.save(args[1] if len(args) > 1 else args[0])
tilt = np.degrees(np.arccos(np.clip(n[..., 2], 0, 1)))
print(f'{args[-1]}: relief picture {size} x {size}, {len(buf.getvalue()) // 1024} KB; tilted more than 10 degrees over {(tilt > 10).mean() * 100:.1f}% of it')
