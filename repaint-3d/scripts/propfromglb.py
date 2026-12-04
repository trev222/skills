# python propfromglb.py <piece.glb> <parts.json>
# Reads any plain glb with no skeleton into the parts prop.py works on: one part per mesh primitive,
# in the scene's own places (node moves, turns and scales applied), each with one plain colour and how
# metal and how rough it is, taken from its material (a material with pictures gives their average
# over that part). The sheets then show the piece in those plain colours, which is what lets the
# prompt say "paint each part in the colour it has".
# The json is the same one a project's own exporter can write for a piece built in code:
#   {"parts": [{"color": 0xRRGGBB, "metal": 0..1, "rough": 0..1, "map": null,
#               "pos": [x,y,z, ...], "nor": [x,y,z, ...], "uv": null, "idx": [a,b,c, ...]}, ...]}
# +y is up and +z is the piece's front, in metres. A part with "map" set is left out of the painting.
import json
import sys
import numpy as np
from glbio import Glb

src, dst = sys.argv[1:3]
g = Glb(src); j = g.json
bad = [e for e in j.get('extensionsRequired', []) if any(w in e.lower() for w in ('draco', 'meshopt'))]
if bad:
    sys.exit(f'{src} is packed with {bad[0]}: unpack it first (e.g. npx @gltf-transform/cli copy in.glb out.glb)')
nodes = j.get('nodes', [])


def local(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    x, y, z, w = n.get('rotation', [0, 0, 0, 1])
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M = np.eye(4)
    M[:3, :3] = R * np.array(n.get('scale', [1, 1, 1]), float)
    M[:3, 3] = n.get('translation', [0, 0, 0])
    return M


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def picture(tex_index):
    im = g.image(j['textures'][tex_index]['source']).convert('RGB')
    return np.asarray(im, np.float32) / 255


def mean_at(img, uv):
    """The picture's average over a part: at its corners' places (enough for a plain colour)."""
    u = (uv[:, 0] % 1.0) * (img.shape[1] - 1); v = (uv[:, 1] % 1.0) * (img.shape[0] - 1)
    return img[v.astype(int), u.astype(int)].mean(0)


parts = []


def take(prim, M):
    if prim.get('mode', 4) != 4:
        return
    at = prim['attributes']
    P = g.acc(at['POSITION']).astype(np.float64)
    idx = g.acc(prim['indices']).reshape(-1).astype(np.int64) if 'indices' in prim else np.arange(len(P))
    idx = idx[:len(idx) // 3 * 3]
    P = P @ M[:3, :3].T + M[:3, 3]
    if 'NORMAL' in at:
        N = g.acc(at['NORMAL']).astype(np.float64) @ np.linalg.inv(M[:3, :3])
    else:                                                     # none given: smooth ones from the triangles
        t = idx.reshape(-1, 3)
        fn = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
        N = np.zeros_like(P)
        for k in range(3):
            np.add.at(N, t[:, k], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    if np.linalg.det(M[:3, :3]) < 0:                          # a mirrored node turns its triangles inside out
        idx = idx.reshape(-1, 3)[:, ::-1].reshape(-1)
    uv = g.acc(at['TEXCOORD_0']).astype(np.float64) if 'TEXCOORD_0' in at else None
    mat = j['materials'][prim['material']] if 'material' in prim and j.get('materials') else {}
    pbr = mat.get('pbrMetallicRoughness', {})
    col = srgb(pbr.get('baseColorFactor', [1, 1, 1, 1])[:3])
    metal, rough = float(pbr.get('metallicFactor', 1)), float(pbr.get('roughnessFactor', 1))
    if uv is not None and 'baseColorTexture' in pbr:
        col = mean_at(picture(pbr['baseColorTexture']['index']), uv) * col
    if uv is not None and 'metallicRoughnessTexture' in pbr:
        mr = mean_at(picture(pbr['metallicRoughnessTexture']['index']), uv)
        rough *= float(mr[1]); metal *= float(mr[2])
    c = np.round(np.clip(col, 0, 1) * 255).astype(int)
    parts.append(dict(color=int(c[0]) << 16 | int(c[1]) << 8 | int(c[2]), metal=round(metal, 3), rough=round(rough, 3), map=None,
                      name=mat.get('name', ''), pos=np.round(P, 5).reshape(-1).tolist(), nor=np.round(N, 4).reshape(-1).tolist(),
                      uv=None, idx=idx.tolist()))


def walk(i, up):
    M = up @ local(nodes[i])
    if 'mesh' in nodes[i]:
        if 'skin' in nodes[i]:
            print(f'note: node {nodes[i].get("name", i)} has a skeleton; it is taken in its rest pose and the result will have none '
                  f'(for a character, use run.sh)')
        for prim in j['meshes'][nodes[i]['mesh']]['primitives']:
            take(prim, M)
    for c in nodes[i].get('children', []):
        walk(c, M)


scene = j.get('scenes', [{}])[j.get('scene', 0)] if j.get('scenes') else {}
kids = {c for n in nodes for c in n.get('children', [])}
for r in scene.get('nodes') or [i for i in range(len(nodes)) if i not in kids]:
    walk(r, np.eye(4))
if not parts:
    sys.exit(f'{src}: no triangle meshes found')
json.dump({'from': src.rsplit('/', 1)[-1], 'parts': parts}, open(dst, 'w'))
allp = np.concatenate([np.array(p['pos']).reshape(-1, 3) for p in parts])
size = allp.max(0) - allp.min(0)
print(f'{len(parts)} parts, {sum(len(p["idx"]) for p in parts) // 3} triangles, {size[0]:.2f} wide x {size[1]:.2f} tall x {size[2]:.2f} deep -> {dst}')
for p in parts:
    print(f'  {p["name"] or "(no name)":24s} #{p["color"]:06x}  metal {p["metal"]:.2f}  rough {p["rough"]:.2f}  {len(p["idx"]) // 3} triangles')
if max(size) > 30 or max(size) < 0.03:
    print(f'WARNING: {max(size):.2f} across. The tools take the numbers as metres; a piece in other units still paints, '
          f'but check the sheets.')
