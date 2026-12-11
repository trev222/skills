"""py look.py <gun.glb> <out.png> [--clay] [--w 1500] [--views right,left,fr,rl,top,front] [--with <other.glb>]: a gun from several
sides, softly lit (a check picture, not the game's light), its normal map too if it has one; --with: another beside it, the same size."""
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import repaint  # noqa: E402,F401  (finds core.py)
from core import raster  # noqa: E402


def load(path):
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j = json.loads(d[20:20 + n])
    b = d[28 + n:]

    def view(i):
        v = j['bufferViews'][i]
        return b[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
    a = j['meshes'][0]['primitives'][0]
    ac = j['accessors']
    P = np.frombuffer(view(ac[a['attributes']['POSITION']]['bufferView']), '<f4').reshape(-1, 3).astype(float)
    N = np.frombuffer(view(ac[a['attributes']['NORMAL']]['bufferView']), '<f4').reshape(-1, 3).astype(float)
    U = np.frombuffer(view(ac[a['attributes']['TEXCOORD_0']]['bufferView']), '<f4').reshape(-1, 2).astype(float)
    I = np.concatenate([np.frombuffer(view(ac[q['primitives'][0]['indices']]['bufferView']), '<u4').reshape(-1, 3).astype(int) for q in j['meshes']])
    m = j['materials'][0]
    im = lambda t: np.asarray(Image.open(io.BytesIO(view(j['images'][j['textures'][t['index']]['source']]['bufferView']))).convert('RGB'), np.float32) / 255
    return P, N, U, I, im(m['pbrMetallicRoughness']['baseColorTexture']), im(m['emissiveTexture']) if 'emissiveTexture' in m else None, im(m['normalTexture']) if 'normalTexture' in m else None


VIEWS = {'right': (90, 0), 'left': (-90, 0), 'fr': (48, 22), 'fl': (-48, 22), 'rr': (132, 20), 'rl': (-132, 20), 'top': (90, 78), 'below': (60, -35), 'front': (12, 8), 'back': (170, 8)}


def render(M, view, w, clay=False, ss=2):
    P, N, U, I, C, E, NM = M
    yaw, pit = np.radians(VIEWS[view])
    # the eye's direction from the gun: yaw 0 in front of the muzzle, 90 its right side (model -x)
    e = np.array([-np.sin(yaw) * np.cos(pit), np.sin(pit), np.cos(yaw) * np.cos(pit)])
    r = np.cross((0, 1, 0), e)
    r /= np.linalg.norm(r)
    u = np.cross(e, r)
    q = np.stack([P @ r, P @ u, P @ e], 1)
    lo, hi = q[:, :2].min(0), q[:, :2].max(0)
    s = (w - 30) / (hi[0] - lo[0])
    s = min(s, 620 / (hi[1] - lo[1]))
    h = int((hi[1] - lo[1]) * s) + 30
    px = np.stack([(q[:, 0] - lo[0]) * s + (w - (hi[0] - lo[0]) * s) / 2, h - 15 - (q[:, 1] - lo[1]) * s], 1) * ss
    tri, b, _ = raster(px[I], -q[:, 2][I], w * ss, h * ss)
    hit = tri >= 0
    t = I[tri[hit]]
    bb = b[hit].astype(float)
    n = np.einsum('tj,tjd->td', bb, N[t])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    uv = np.einsum('tj,tjd->td', bb, U[t])
    S = C.shape[0]
    co = [uv[:, 1] * S - 0.5, uv[:, 0] * S - 0.5]
    col = np.stack([nd.map_coordinates(C[..., k], co, order=1, mode='nearest') for k in range(3)], -1) ** 2.2
    if NM is not None:                                                       # (as three.js turns it, the two directions worked out from the layout)
        tx = np.stack([nd.map_coordinates(NM[..., k], co, order=1, mode='nearest') for k in range(3)], -1) * 2 - 1
        e1, e2, d1, d2 = P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]], U[t[:, 1]] - U[t[:, 0]], U[t[:, 2]] - U[t[:, 0]]
        q1p, q0p = np.cross(e2, n), np.cross(n, e1)
        f = np.sign(np.einsum('ij,ij->i', np.cross(e1, e2), n))[:, None]
        Tu, Tv = (q1p * d1[:, :1] + q0p * d2[:, :1]) * f, (q1p * d1[:, 1:] + q0p * d2[:, 1:]) * f
        sc = 1 / np.sqrt(np.maximum(np.maximum((Tu ** 2).sum(1), (Tv ** 2).sum(1)), 1e-30))[:, None]
        n = Tu * sc * tx[:, :1] - Tv * sc * tx[:, 1:2] + n * tx[:, 2:]
        n /= np.linalg.norm(n, axis=1, keepdims=True)
    if clay:
        col = np.full_like(col, 0.42)
    key = np.array([-0.45, 0.75, 0.5]) if e[0] < 0 else np.array([0.45, 0.75, 0.5])
    key = key / np.linalg.norm(key)
    dif = np.clip(n @ key, 0, 1)
    amb = 0.45 + 0.25 * n[:, 1]
    hv = (key + e) / np.linalg.norm(key + e)
    spec = np.clip(n @ hv, 0, 1) ** 24 * 0.16
    out = col * (amb * 1.15 + dif * 1.5)[:, None] + spec[:, None]
    if E is not None and not clay:
        out += np.stack([nd.map_coordinates(E[..., k], co, order=1, mode='nearest') for k in range(3)], -1) ** 2.2 * 1.2
    img = np.full((h * ss, w * ss, 3), 0.30)
    img[hit] = np.clip(out, 0, 1) ** (1 / 2.2)
    return Image.fromarray((img * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)


if __name__ == '__main__':
    a = sys.argv[1:]
    w = int(a[a.index('--w') + 1]) if '--w' in a else 1500
    vs = a[a.index('--views') + 1].split(',') if '--views' in a else ['right', 'fr', 'rl', 'below', 'top']
    M = load(a[0])
    ims = [render(M, v, w, '--clay' in a) for v in vs]
    if '--with' in a:
        M2 = load(a[a.index('--with') + 1])
        for k, v in enumerate(vs):
            other = render(M2, v, w, '--clay' in a)
            both = Image.new('RGB', (w * 2, max(ims[k].height, other.height)), (70, 70, 74))
            both.paste(other, (0, 0))
            both.paste(ims[k], (w, 0))
            ims[k] = both
        w *= 2
    o = Image.new('RGB', (w, sum(i.height for i in ims)), (70, 70, 74))
    y = 0
    for i in ims:
        o.paste(i, (0, y))
        y += i.height
    os.makedirs(os.path.dirname(os.path.abspath(a[1])), exist_ok=True)
    o.save(a[1])
    print(a[1], o.size)
