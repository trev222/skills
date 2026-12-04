# python held.py <out.json> --kind kite|tower|longbow|recurve|staff|quiver
#
# A thing a character carries, built in code as a low-poly piece in plain colours: a shield, a bow,
# a staff. It writes prop.py's parts json, so the piece is photographed and painted like any prop
# (prop.sh, or prop.py sheets + one painting of the `_all` sheet for a thin thing), and hold.py
# then puts the painted piece on a character.
#
# Every piece is built in one frame, which is what hold.py places: +y is up along the piece, +z is
# its front (a shield's face, the side of a bow away from the archer, the side of a quiver away from
# the wearer's back), and the origin is where it is held: a shield's middle (where the forearm lies
# behind it), a bow's handle, a staff's FOOT (it stands on the ground beside the hand that grips
# it), a quiver's middle.
#   kite      a knight's shield: wide and flat at the top, tapering to a point, bowed across
#   tower     a taller, straighter shield with a flat top and a short point
#   longbow   a plain long bow, strung
#   recurve   a shorter bow whose tips curl forward, strung; in more colours than the others (pale limbs
#             dark on the archer's side, dark tips, a metal band at each end of the grip), so it can be
#             carried as it is built, with no painting
#   staff     a pole with a ring-sphere at its head (three rings round a star) and a spike on top
#   quiver    a leather case with five arrows standing in its mouth, slung on the back (not held)
# Each part has its own plain colour, so a prompt can say "paint each part in the colour it has".
# Nothing here tapers to a true point: a face with no area has no direction, and one such corner
# can blank a frame in a game (glbio.py `mend_normals`).
import json
import sys
import numpy as np

KINDS = ('kite', 'tower', 'longbow', 'recurve', 'staff', 'quiver')


def normals(P, tris):
    n = np.zeros_like(P)
    fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    for k in range(3):
        np.add.at(n, tris[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def shield(rows, cols, bow=0.045, thick=0.016, colours=(0x8a2a2a, 0x6b4a2f, 0xb8923f)):
    """rows: (height, half width) from the top down; cols: places across, -1 to 1. Front wall, back wall, rim."""
    rows = np.array(rows, float); u = np.array(cols, float)
    nr, nc = len(rows), len(u)
    front = np.array([[uu * w, y, 0.012 - bow * uu * uu] for y, w in rows for uu in u])
    back = front - [0, 0, thick]
    quads = [(r * nc + c, r * nc + c + 1, (r + 1) * nc + c + 1, (r + 1) * nc + c) for r in range(nr - 1) for c in range(nc - 1)]
    ft = np.array([t for a, b, c, d in quads for t in ((a, d, b), (b, d, c))])                    # looks to +z
    bt = ft[:, ::-1]
    # the rim: round the outline, front edge to back edge
    loop = [c for c in range(nc)] + [r * nc + nc - 1 for r in range(1, nr)] + [(nr - 1) * nc + c for c in range(nc - 2, -1, -1)] + [r * nc for r in range(nr - 2, 0, -1)]
    L = len(loop)
    rim_p = np.concatenate([front[loop], back[loop]])
    rim_t = np.array([t for i in range(L) for t in ((i, (i + 1) % L, L + i), ((i + 1) % L, L + (i + 1) % L, L + i))])
    cen = front.mean(0)
    fn = np.cross(rim_p[rim_t[:, 1]] - rim_p[rim_t[:, 0]], rim_p[rim_t[:, 2]] - rim_p[rim_t[:, 0]])
    if (fn * (rim_p[rim_t].mean(1) - cen)).sum() < 0:
        rim_t = rim_t[:, ::-1]
    return [('face', colours[0], 0.0, 0.8, front, ft), ('back', colours[1], 0.0, 0.9, back, bt), ('rim', colours[2], 0.5, 0.5, rim_p, rim_t)]


def bow(length, depth, curl, colours, fine=None):
    """A strung bow in the plane of y and z: the handle at the origin, the tips drawn back towards the archer (-z).
    fine = (belly, tips, bands): three more colours, for a bow that is to be carried as it is built, with
    no painting: the limbs' side towards the archer, their last stretch at each end, and a metal band at
    each end of the grip."""
    n = 12
    t = np.linspace(-1, 1, n + 1)
    y = t * length / 2
    z = -depth * t * t + curl * np.clip(np.abs(t) - 0.72, 0, 1) ** 2 / 0.28 ** 2
    path = np.stack([np.zeros_like(t), y, z], 1)
    tan = np.gradient(path, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    nor = np.stack([np.zeros_like(t), -tan[:, 2], tan[:, 1]], 1)
    wx = 0.017 - 0.009 * np.abs(t); wz = 0.014 - 0.007 * np.abs(t)
    X = np.array([1.0, 0, 0])
    rings = np.stack([path + wx[:, None] * X, path + wz[:, None] * nor, path - wx[:, None] * X, path - wz[:, None] * nor], 1)   # (n + 1, 4, 3)
    P = rings.reshape(-1, 3)

    def tube(a, b):
        tris = []
        for k in range(a, b):
            for i in range(4):
                p, q = k * 4 + i, k * 4 + (i + 1) % 4
                tris += [(p, q, p + 4), (q, q + 4, p + 4)]
        return np.array(tris)
    mid = n // 2
    limbs = np.concatenate([tube(0, mid - 1), tube(mid + 1, n)])
    used = np.unique(limbs); remap = np.full(len(P), -1); remap[used] = np.arange(len(used))
    grip = tube(mid - 1, mid + 1)
    gused = np.unique(grip); gmap = np.full(len(P), -1); gmap[gused] = np.arange(len(gused))
    gp = P[gused] * [1.25, 1, 1] + (P[gused] - path[np.repeat(np.arange(n + 1), 4)][gused]) * [0, 0, 0.25]
    if fine:
        # (a tube's triangles come eight to a stretch, two to a side: sides 0 and 1 look to the front, 2 and 3 to the archer)
        stretch = np.concatenate([np.repeat(np.arange(0, mid - 1), 8), np.repeat(np.arange(mid + 1, n), 8)])
        side = np.tile(np.repeat(np.arange(4), 2), len(limbs) // 8)
        end = (stretch == 0) | (stretch == n - 1)

        def cut(sel):
            u = np.unique(limbs[sel]); mp = np.full(len(P), -1); mp[u] = np.arange(len(u))
            return P[u], mp[limbs[sel]]
        parts = [('limbs', colours[0], 0.0, 0.8, *cut(~end & (side < 2))), ('belly', fine[0], 0.0, 0.85, *cut(~end & (side >= 2))),
                 ('tips', fine[1], 0.0, 0.8, *cut(end)), ('grip', colours[1], 0.0, 0.9, gp, gmap[grip])]
        # a band at each end of the grip: a short four-sided sleeve, a little wider than the limb there
        bp, bt = [], []
        for k in (mid - 1, mid + 1):
            ring = (rings[k] - path[k]) * 1.55
            for d in (-0.009, 0.009):
                bp.append(path[k] + ring + tan[k] * d)
            o = len(bp) * 4 - 8
            bt += [t for i in range(4) for t in ((o + i, o + (i + 1) % 4, o + 4 + i), (o + (i + 1) % 4, o + 4 + (i + 1) % 4, o + 4 + i))]
        parts.append(('bands', fine[2], 0.6, 0.45, np.concatenate(bp), np.array(bt)))
    else:
        parts = [('limbs', colours[0], 0.0, 0.8, P[used], remap[limbs]), ('grip', colours[1], 0.0, 0.9, gp, gmap[grip])]
    # the string: two thin ribbons crossed, tip to tip
    a, b = path[0], path[-1]
    w = 0.0025
    sp = np.array([a - [w, 0, 0], a + [w, 0, 0], b + [w, 0, 0], b - [w, 0, 0], a - [0, 0, w], a + [0, 0, w], b + [0, 0, w], b - [0, 0, w]])
    st = np.array([(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7)])
    parts.append(('string', colours[2], 0.0, 0.9, sp, st))
    return parts


def staff():
    """A pole from the ground up, a ring-sphere at its head, a spike on top. The origin is its foot."""
    parts = []
    six = 2 * np.pi * np.arange(6) / 6

    def prism(y0, y1, r0, r1, sides=six):
        k = len(sides)
        P = np.array([[r * np.cos(a), y, r * np.sin(a)] for y, r in ((y0, r0), (y1, r1)) for a in sides])
        T = np.array([t for i in range(k) for t in ((i, k + i, (i + 1) % k), ((i + 1) % k, k + i, k + (i + 1) % k))])
        return P, T

    def join(items):
        P, T, off = [], [], 0
        for p, t in items:
            P.append(p); T.append(t + off); off += len(p)
        return np.concatenate(P), np.concatenate(T)
    parts.append(('pole', 0x5a3a28, 0.0, 0.85, *prism(0.07, 1.53, 0.015, 0.014)))
    four = 2 * np.pi * (np.arange(4) + 0.5) / 4
    gold = [prism(0.0, 0.07, 0.004, 0.017), prism(1.53, 1.575, 0.024, 0.020),                     # the foot's point, the collar
            prism(1.83, 1.93, 0.016, 0.003, four)]                                               # the spike on top
    cy, R, w = 1.705, 0.118, 0.0075
    seg = 2 * np.pi * np.arange(12) / 12

    def ring(ax_u, ax_v):
        """A flat band round the head's middle, in the plane of two directions."""
        P = np.array([[0, cy, 0] + (R + s * w) * (np.cos(a) * ax_u + np.sin(a) * ax_v) for s in (-1, 1) for a in seg])
        T = np.array([t for i in range(12) for t in ((i, (i + 1) % 12, 12 + i), ((i + 1) % 12, 12 + (i + 1) % 12, 12 + i))])
        return P, T
    X, Y, Z = np.eye(3)
    tilt = (X + Z) / np.sqrt(2)
    gold += [ring(X, Y), ring(Z, Y), ring(tilt, np.cross(tilt, Y) * 0.94 + Y * 0.34)]
    parts.append(('gold', 0xc9a24a, 0.5, 0.45, *join(gold)))
    # the star at the middle of the rings: two four-sided points, base to base, and a short point each way across
    s = 0.05
    P = np.array([[0, cy + 1.5 * s, 0], [0, cy - 1.5 * s, 0], [s, cy, 0], [0, cy, s], [-s, cy, 0], [0, cy, -s]])
    T = np.array([(0, 3, 2), (0, 4, 3), (0, 5, 4), (0, 2, 5), (1, 2, 3), (1, 3, 4), (1, 4, 5), (1, 5, 2)])
    parts.append(('star', 0x8fc8ff, 0.0, 0.5, P, T))
    return parts


def quiver():
    """A case for arrows, slung on the back. The origin is its middle, +y runs to its mouth, +z is the
    side away from the wearer. A little flat from front to back, so it lies against the back."""
    six = 2 * np.pi * (np.arange(6) + 0.5) / 6
    ring = lambda y, rx, rz: np.array([[rx * np.cos(a), y, rz * np.sin(a)] for a in six])

    def tube(rings):
        P = np.concatenate(rings); k = len(rings[0]); T = []
        for r in range(len(rings) - 1):
            for i in range(k):
                p, q = r * k + i, r * k + (i + 1) % k
                T += [(p, p + k, q), (q, p + k, q + k)]
        return P, np.array(T)

    def outward(P, T, mid):
        """Every face looks away from the upright line through `mid` (x, z)."""
        c = P[T].mean(1) - [mid[0], 0, mid[1]]; c[:, 1] = 0
        fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        return np.where(((fn * c).sum(1) < 0)[:, None], T[:, ::-1], T)

    def join(items):
        P, T, off = [], [], 0
        for p, t in items:
            P.append(p); T.append(t + off); off += len(p)
        return np.concatenate(P), np.concatenate(T)
    P, T = tube([ring(-0.23, 0.036, 0.029), ring(-0.05, 0.043, 0.034), ring(0.20, 0.047, 0.037)])
    T = outward(P, T, (0, 0))
    foot = np.array([[0, -0.238, 0]]); ft = np.array([(0, 1 + (i + 1) % 6, 1 + i) for i in range(6)])     # the closed foot, looking down
    fp = np.concatenate([foot, ring(-0.23, 0.036, 0.029)])
    if np.cross(fp[ft[0, 1]] - fp[ft[0, 0]], fp[ft[0, 2]] - fp[ft[0, 0]])[1] > 0:
        ft = ft[:, ::-1]
    parts = [('case', 0x5a3d2b, 0.0, 0.85, *join([(P, T), (fp, ft)]))]
    P, T = tube([ring(0.193, 0.053, 0.042), ring(0.236, 0.055, 0.044)])
    parts.append(('rim', 0x3f2c20, 0.0, 0.8, P, outward(P, T, (0, 0))))
    mp = np.concatenate([[[0, 0.224, 0]], ring(0.224, 0.051, 0.040)])                                  # the dark inside of the mouth, looking up
    mt = np.array([(0, 1 + i, 1 + (i + 1) % 6) for i in range(6)])
    if np.cross(mp[mt[0, 1]] - mp[mt[0, 0]], mp[mt[0, 2]] - mp[mt[0, 0]])[1] < 0:
        mt = mt[:, ::-1]
    parts.append(('inside', 0x1c1512, 0.0, 0.95, mp, mt))
    # five arrows standing in the mouth: a three-sided shaft each, and two flat vanes crossed at its top
    shafts, vanes = [], []
    three = 2 * np.pi * np.arange(3) / 3
    for i, (x, z, top) in enumerate(((-0.022, 0.006, 0.385), (0.000, -0.012, 0.405), (0.022, 0.008, 0.375), (-0.008, 0.017, 0.395), (0.013, -0.002, 0.365))):
        a = np.array([x, 0.12, z]); b = np.array([x * 1.45, top, z * 1.45])                           # they spread a little towards their tops
        ax = (b - a) / np.linalg.norm(b - a)
        u = np.cross(ax, [0, 0, 1.0]); u /= np.linalg.norm(u); v = np.cross(ax, u)
        sp = np.array([p + 0.0045 * (np.cos(t) * u + np.sin(t) * v) for p in (a, b) for t in three])
        st = np.array([t for k in range(3) for t in ((k, 3 + k, (k + 1) % 3), ((k + 1) % 3, 3 + k, 3 + (k + 1) % 3))])
        mid3 = (a + b) / 2
        st = outward(sp, st, (mid3[0], mid3[2]))
        shafts.append((sp, st))
        lo, hi = b - ax * 0.088, b - ax * 0.012
        turn = 0.5 * i                                       # each arrow's vanes turned a little differently
        for d in (np.cos(turn) * u + np.sin(turn) * v, -np.sin(turn) * u + np.cos(turn) * v):
            vp = np.array([lo - 0.020 * d, lo + 0.020 * d, hi + 0.008 * d, hi - 0.008 * d])
            vanes.append((vp, np.array([(0, 1, 2), (0, 2, 3)])))
    parts.append(('shafts', 0xa8875a, 0.0, 0.8, *join(shafts)))
    parts.append(('feathers', 0xe4dcc6, 0.0, 0.9, *join(vanes)))
    return parts


def build(kind):
    if kind == 'kite':
        return shield([(0.43, 0.215), (0.40, 0.245), (0.14, 0.245), (-0.10, 0.215), (-0.33, 0.135), (-0.52, 0.035), (-0.56, 0.012)], [-1, -0.5, 0, 0.5, 1])
    if kind == 'tower':
        return shield([(0.56, 0.225), (0.20, 0.235), (-0.16, 0.225), (-0.40, 0.16), (-0.57, 0.05), (-0.62, 0.014)], [-1, -0.5, 0, 0.5, 1],
                      bow=0.05, colours=(0x2f3b55, 0x4a3a2c, 0xc9a24a))
    if kind == 'longbow':
        return bow(1.55, 0.13, 0.0, (0x4a3524, 0x2e2118, 0xe8e0c8))
    if kind == 'recurve':
        return bow(1.34, 0.15, 0.10, (0xd9cfb4, 0x33241a, 0xe8e0c8), fine=(0x5a3d27, 0x33241a, 0xa9adb3))
    if kind == 'staff':
        return staff()
    if kind == 'quiver':
        return quiver()
    raise SystemExit('kinds: ' + ', '.join(KINDS))


if __name__ == '__main__':
    argv = sys.argv[1:]
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
    if len(args) < 1 or opt.get('kind') not in KINDS:
        sys.exit('usage: held.py <out.json> --kind ' + '|'.join(KINDS))
    kind = opt['kind']
    parts = build(kind)
    out = {'held': {'kind': kind, 'as': 'shield' if kind in ('kite', 'tower') else 'bow' if kind in ('longbow', 'recurve') else 'back' if kind == 'quiver' else 'staff'}, 'parts': []}
    for name, colour, metal, rough, P, tris in parts:
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        assert (np.linalg.norm(fn, axis=1) > 1e-10).all(), f'{name}: a face with no area'
        out['parts'].append({'name': name, 'color': colour, 'metal': metal, 'rough': rough, 'map': None,
                             'pos': np.round(P, 5).reshape(-1).tolist(), 'nor': np.round(normals(P, tris), 4).reshape(-1).tolist(),
                             'uv': None, 'idx': np.asarray(tris).reshape(-1).tolist()})
    allp = np.concatenate([p[4] for p in parts])
    print(f'{kind}: {len(parts)} parts, {sum(len(p[5]) for p in parts)} triangles; {np.ptp(allp[:, 0]) * 100:.0f} cm wide, {np.ptp(allp[:, 1]) * 100:.0f} tall, {np.ptp(allp[:, 2]) * 100:.0f} deep')
    json.dump(out, open(args[0], 'w'))
    print('wrote', args[0])
