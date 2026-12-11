"""The shapes a gun is built of, given in the pixels of its own level picture.

A gun is traced on a picture of itself (gun.py level): side-on, its right side, pointing right, top up. Shapes are given
in THAT picture's pixels: x right, y DOWN, and c across the gun (pixels too, 0 the middle, + towards the viewer: the
gun's right side). gunbake.py turns pixels into metres and takes each spot's paint from the picture straight through.

A shape is a manifold3d Manifold, so holes are real (`-`), and buried faces can be found and dropped.

  slab      an outline (any simple polygon, holes allowed) across the gun, its rim chamfered or rounded
  loft_x    a rounded body along the gun from its top and bottom curves (a stock)
  loft_y    the same standing down from the gun from its front and back curves (a grip)
  turned    a body turned about a line along the gun (a barrel)      rod   a round bar between two points
  disc      a body turned about a line across the gun (a drum seen as a circle)
  sleeve    a tube along the gun; slots, holes: what is cut out of it
  strap     a flat band along a path (a sling)                        screw, rail, box
"""
import math

import numpy as np
from manifold3d import CrossSection, FillRule, Manifold, Mesh, triangulate

TAU = 2 * math.pi
FINE = 1.0                                   # every round part's sides, as a share of what its build asks for (0.66 for a gun seen from further off)


def _seg(n):
    return max(6, int(round(n * FINE / 2)) * 2)


def solid(V, T):
    """A Manifold from corners [(x, -y, c)] and triangles."""
    m = Manifold(Mesh(np.asarray(V, np.float32), np.asarray(T, np.uint32)))
    if m.num_tri() == 0:
        raise ValueError(f'not a closed shape: {m.status()}')
    return m if m.volume() > 0 else Manifold(Mesh(np.asarray(V, np.float32), np.asarray(T, np.uint32)[:, ::-1].copy()))


def _ccw(q):
    q = np.asarray(q, float)
    a = (q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()
    return q if a > 0 else q[::-1]


def inset(q, b):
    """A counter-clockwise outline moved in by b on every edge (a hole, clockwise, is moved out of the hole)."""
    q = np.asarray(q, float)
    p, n = np.roll(q, 1, 0), np.roll(q, -1, 0)
    e1, e2 = q - p, n - q
    e1 /= np.maximum(np.linalg.norm(e1, axis=1, keepdims=True), 1e-9)
    e2 /= np.maximum(np.linalg.norm(e2, axis=1, keepdims=True), 1e-9)
    n1, n2 = np.stack([-e1[:, 1], e1[:, 0]], 1), np.stack([-e2[:, 1], e2[:, 0]], 1)
    d = 1 + (n1 * n2).sum(1, keepdims=True)
    return q + b * (n1 + n2) / np.maximum(d, 0.35)


def slab(poly, half, bevel=1.0, steps=1, holes=(), c=0.0, half_back=None):
    """An outline across the gun, from c - half to c + half; its rim chamfered (steps 1) or rounded (steps 2, 3)."""
    outs = [_ccw([(x, -y) for x, y in poly])] + [_ccw([(x, -y) for x, y in h])[::-1] for h in holes]
    hb = half if half_back is None else half_back
    th = np.linspace(0, math.pi / 2, steps + 1)
    levels = [(-hb + bevel - bevel * math.sin(t), bevel * (1 - math.cos(t))) for t in th[::-1]]
    levels += [(half - bevel + bevel * math.sin(t), bevel * (1 - math.cos(t))) for t in th]
    V, T, base = [], [], 0
    rings = []
    for zc, ins in levels:
        ring = [inset(o, ins) for o in outs]
        rings.append(ring)
    n = [len(o) for o in outs]
    tot = sum(n)
    for (zc, _), ring in zip(levels, rings):
        for r in ring:
            V += [(a, b, c + zc) for a, b in r]
    for L in range(len(levels) - 1):
        off = 0
        for k in n:
            for i in range(k):
                j = (i + 1) % k
                a, b = L * tot + off + i, L * tot + off + j
                T += [(a, b, b + tot), (a, b + tot, a + tot)]
            off += k
    cap = triangulate([np.asarray(r, np.float64) for r in rings[0]])
    T += [(t[0], t[2], t[1]) for t in cap]
    cap = triangulate([np.asarray(r, np.float64) for r in rings[-1]])
    o = (len(levels) - 1) * tot
    T += [(t[0] + o, t[1] + o, t[2] + o) for t in cap]
    return solid(V, T)


def box(x0, y0, x1, y1, half, bevel=1.0, steps=1, c=0.0):
    return slab([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], half, bevel, steps, c=c)


def rbox(x0, y0, x1, y1, r, seg=4):
    """A rounded rectangle outline."""
    out = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out


def circle(x, y, r, seg=20):
    return [(x + r * math.cos(TAU * k / seg), y + r * math.sin(TAU * k / seg)) for k in range(seg)]


def smooth(pts, n=6, closed=False):
    """A Catmull-Rom curve through the points, n pieces a span."""
    p = np.asarray(pts, float)
    out = []
    m = len(p)
    spans = m if closed else m - 1
    for i in range(spans):
        g = (lambda k: p[k % m]) if closed else (lambda k: p[min(max(k, 0), m - 1)])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    if not closed:
        out.append(tuple(p[-1]))
    return out


def _rings(rings):
    """Closed rings of the same length joined into a solid, flat caps fanned from their middles."""
    R = [np.asarray(r, float) for r in rings]
    n = len(R[0])
    V = np.concatenate(R + [R[0].mean(0)[None], R[-1].mean(0)[None]])
    T = []
    for L in range(len(R) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = L * n + i, L * n + j
            T += [(a, b, b + n), (a, b + n, a + n)]
    c0, c1 = len(R) * n, len(R) * n + 1
    o = (len(R) - 1) * n
    for i in range(n):
        j = (i + 1) % n
        T += [(c0, j, i), (c1, o + i, o + j)]
    return solid(V, T)


def _super(seg, p):
    a = np.arange(seg) * TAU / seg
    f = lambda v: np.sign(v) * np.abs(v) ** (2.0 / p)
    return f(np.cos(a)), f(np.sin(a))


def curve(pts, t):
    q = np.asarray(sorted(pts), float)
    return np.interp(t, q[:, 0], q[:, 1])


def loft_x(top, bot, half, p=2.6, seg=28, n=24, c=0.0, round_ends=0.0):
    """A body along the gun: `top` and `bot` curves [(x, y)], `half` width [(x, half)]; p: 2 an oval, 4 nearly a box."""
    seg = _seg(seg)
    x0, x1 = max(min(a for a, _ in top), min(a for a, _ in bot)), min(max(a for a, _ in top), max(a for a, _ in bot))
    xs = np.unique(np.concatenate([np.linspace(x0, x1, n), [a for a, _ in top if x0 < a < x1], [a for a, _ in bot if x0 < a < x1]]))
    cs, sn = _super(seg, p)
    rings = []
    for x in xs:
        t, b, h = curve(top, x), curve(bot, x), curve(half, x)
        k = 1.0
        if round_ends:
            d = min(x - x0, x1 - x)
            if d < round_ends:
                k = math.sqrt(max(0.0, 1 - (1 - d / round_ends) ** 2)) * 0.45 + 0.55
        m, v = (t + b) / 2, (b - t) / 2
        rings.append(np.stack([np.full(seg, x), -(m - v * k * sn), c + h * k * cs], 1))
    return _rings(rings)


def loft_y(back, front, half, p=2.6, seg=28, n=24, c=0.0):
    """A body standing down from the gun: `back` and `front` curves [(y, x)], `half` width [(y, half)]."""
    seg = _seg(seg)
    y0, y1 = max(min(a for a, _ in back), min(a for a, _ in front)), min(max(a for a, _ in back), max(a for a, _ in front))
    ys = np.unique(np.concatenate([np.linspace(y0, y1, n), [a for a, _ in back if y0 < a < y1], [a for a, _ in front if y0 < a < y1]]))
    cs, sn = _super(seg, p)
    rings = []
    for y in ys:
        b, f, h = curve(back, y), curve(front, y), curve(half, y)
        m, v = (b + f) / 2, (f - b) / 2
        rings.append(np.stack([m + v * sn, np.full(seg, -y), c + h * cs], 1))
    return _rings(rings)


def turned(profile, y, seg=24, c=0.0):
    """A body turned about the line along the gun at row y: [(x, radius)] from the back. Radius 0 at an end closes it to a point."""
    seg = _seg(seg)
    a = np.arange(seg) * TAU / seg
    rings = [np.stack([np.full(seg, float(x)), -y + r * np.sin(a), c + r * np.cos(a)], 1) for x, r in profile]
    return _rings(rings)


def disc(x, y, profile, seg=36):
    """A body turned about the line across the gun through (x, y): [(c, radius)] from the left side."""
    seg = _seg(seg)
    a = np.arange(seg) * TAU / seg
    rings = [np.stack([x + r * np.cos(a), -y + r * np.sin(a), np.full(seg, float(cc))], 1) for cc, r in profile]
    return _rings(rings)


def upright(x, y0, y1, profile, seg=20, c=0.0):
    """A body turned about an upright line at (x, c): [(share of the way from y0 to y1, radius)]."""
    seg = _seg(seg)
    a = np.arange(seg) * TAU / seg
    rings = [np.stack([x + r * np.cos(a), np.full(seg, -(y0 + (y1 - y0) * t)), c + r * np.sin(a)], 1) for t, r in profile]
    return _rings(rings)


def rod(p, q, r, seg=14, r1=None, chamfer=0.0):
    """A round bar between (x, y, c) and (x, y, c)."""
    seg = _seg(seg)
    P, Q = np.array([p[0], -p[1], p[2]], float), np.array([q[0], -q[1], q[2]], float)
    d = Q - P
    L = np.linalg.norm(d)
    d /= L
    u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    w = np.cross(d, u)
    a = np.arange(seg) * TAU / seg
    r1 = r if r1 is None else r1
    prof = [(0, r), (L, r1)] if not chamfer else [(0, r - chamfer), (chamfer, r), (L - chamfer, r1), (L, r1 - chamfer)]
    return _rings([P + d * t + rr * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w) for t, rr in prof])


def pipe(points, r, seg=10, bend=6):
    """A round bar along a path of (x, y, c), its corners eased."""
    P = np.asarray(smooth([tuple(p) for p in points], bend) if bend else points, float)
    P = np.stack([P[:, 0], -P[:, 1], P[:, 2]], 1)
    return _sweep(P, lambda a: (r * np.cos(a), r * np.sin(a)), seg)


def strap(points, half_c, thick, bend=8):
    """A flat band along a path of (x, y, c): as wide as 2 half_c across the gun, `thick` px thick."""
    P = np.asarray(smooth([tuple(p) for p in points], bend) if bend else points, float)
    P = np.stack([P[:, 0], -P[:, 1], P[:, 2]], 1)
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    rings = []
    for p, t in zip(P, d):
        w = np.array([0, 0, 1.0])
        w = w - t * (w @ t)
        w /= np.linalg.norm(w)
        nrm = np.cross(t, w)
        h, k = half_c, thick / 2
        rings.append([p + w * a + nrm * b for a, b in ((-h, -k * 0.6), (-h * 0.9, -k), (h * 0.9, -k), (h, -k * 0.6), (h, k * 0.6), (h * 0.9, k), (-h * 0.9, k), (-h, k * 0.6))])
    return _rings(rings)


def _sweep(P, section, seg):
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    a = np.arange(seg) * TAU / seg
    s0, s1 = section(a)
    u = np.cross(d[0], (0, 0, 1) if abs(d[0][2]) < 0.9 else (1, 0, 0))
    rings = []
    for p, t in zip(P, d):
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        rings.append(p + s0[:, None] * u + s1[:, None] * w)
    return _rings(rings)


def coil(x0, x1, y, R, r, turns, seg=6, steps=14, c=0.0):
    """A wire wound round the line along the gun at row y."""
    t = np.linspace(0, 1, int(turns * steps) + 1)
    a = TAU * turns * t
    P = np.stack([x0 + (x1 - x0) * t, -y + R * np.sin(a), c + R * np.cos(a)], 1)
    return _sweep(P, lambda b: (r * np.cos(b), r * np.sin(b)), seg)


def sleeve(x0, x1, y, R, r, seg=30, chamfer=1.0, c=0.0):
    """A tube along the gun, open at both ends."""
    out = turned([(x0, R - chamfer), (x0 + chamfer, R), (x1 - chamfer, R), (x1, R - chamfer)], y, seg, c)
    return out - turned([(x0 - 5, r), (x1 + 5, r)], y, seg, c)


def around(m, y, angles, c=0.0):
    """Copies of a shape turned about the line along the gun at row y, joined."""
    out = []
    for a in angles:
        out.append(m.translate((0, y, -c)).rotate((a, 0, 0)).translate((0, -y, c)))
    return Manifold.batch_boolean(out, _ADD) if len(out) > 1 else out[0]


from manifold3d import OpType  # noqa: E402
_ADD = OpType.Add


def capsule(p, q, r, seg=6):
    """The outline of a slot with round ends, from p to q."""
    a = math.atan2(q[1] - p[1], q[0] - p[0])
    out = []
    for (x, y), a0 in ((q, a - math.pi / 2), (p, a + math.pi / 2)):
        out += [(x + r * math.cos(a0 + math.pi * k / seg), y + r * math.sin(a0 + math.pi * k / seg)) for k in range(seg + 1)]
    return out


def grow(pts, d):
    """A curve of a loft (top, bottom or half width) moved by d."""
    return [(x, v + d) for x, v in pts]


def join(*ms):
    return Manifold.batch_boolean(list(ms), _ADD)


def both(m):
    """A shape and its mirror on the gun's other side (joined if they meet)."""
    return m + m.mirror((0, 0, 1))


def screw(x, y, c, r, depth=1.4, slot=False, turn=30, hexa=False):
    """A screw head on the right side at half-width c (use both())."""
    s = disc(x, y, [(c - 1.5, r), (c + depth * 0.55, r), (c + depth, r * 0.72)], 14)
    if hexa:
        return s - disc(x, y, [(c + depth * 0.2, r * 0.45), (c + depth + 2, r * 0.45)], 6)
    if slot:
        a = math.radians(turn)
        dx, dy = math.cos(a), math.sin(a)
        w = r * 0.16
        s = s - slab([(x + dx * r * 1.3 - dy * w, y + dy * r * 1.3 + dx * w), (x + dx * r * 1.3 + dy * w, y + dy * r * 1.3 - dx * w),
                      (x - dx * r * 1.3 + dy * w, y - dy * r * 1.3 - dx * w), (x - dx * r * 1.3 - dy * w, y - dy * r * 1.3 + dx * w)], 3, 0.01, c=c + depth + 2.2)
    return s


def rail(x0, x1, y0, y1, half, pitch, gap=0.45):
    """An accessory rail on top: a base and real teeth, their sides undercut."""
    h = y1 - y0
    sec = [(half * 0.62, 0), (half * 0.62, h * 0.42), (half, h * 0.62), (half, h * 0.82), (half * 0.8, h), (-half * 0.8, h), (-half, h * 0.82), (-half, h * 0.62), (-half * 0.62, h * 0.42), (-half * 0.62, 0)]

    def bar(a, b, pts):
        return _rings([[(a, -y1 + v, u) for u, v in pts], [(b, -y1 + v, u) for u, v in pts]])
    base = bar(x0, x1, [(u, min(v, h * 0.45)) for u, v in (sec[0], sec[1], sec[-2], sec[-1])])
    n = max(1, int((x1 - x0) / pitch))
    step = (x1 - x0) / n
    teeth = [bar(x0 + k * step, x0 + (k + 1 - gap) * step, sec) for k in range(n)]
    return join(base, *teeth)


class Gun:
    """What a gun's build collects: its pieces, its picture and trace, and the facts the game wants.
    picture: the level picture, beside the gun's own script. S: how many of its pixels are a metre of the gun. X0, Y0: the pixel
    that is the gun's origin (its grip, at the height of the bore)."""

    def __init__(self, name, picture, S, X0, Y0, **kw):
        self.name, self.picture, self.S, self.X0, self.Y0 = name, picture, float(S), float(X0), float(Y0)
        self.pieces = []                     # (name, Manifold, material, smooth angle, paint)
        self.hide = []                       # polygons of the picture that are not the gun (a hand)
        self.swatch = {}                     # material -> (x0, y0, x1, y1) of the picture, or ('file', x0, y0, x1, y1)
        self.flat = {}                       # material -> a plain sRGB colour where there is no swatch
        self.ground = kw.get('ground')       # points of the picture that are backdrop (its colour is read there)
        self.tol = kw.get('tol', 0.055)
        self.lift = kw.get('lift', 1.0)      # how much the picture's dark tones are brightened for a game's light (1.6: a dark gun seen close)
        self.light = kw.get('light')         # the colour (r, g, b, 0..1) that glows wherever the picture paints it, on any piece
        self.light_boxes = None              # only inside these boxes of the picture, if given: [(x0, y0, x1, y1), ...]
        self.up = kw.get('up', 2)            # the picture is worked at this many times its size (3 for a small one)
        self.strength = 0.85                 # how strongly its lights are lit
        self.extras = {}                     # whatever the game wants to know, written into the file's scene extras

    def add(self, shape, mat, name, smooth=38, paint=None, glow=None, fold=15.0, group='gun', edge=0.0):
        """paint: None (the picture straight through), 'swatch' (its material's own patch everywhere), or a function
        (x, y) -> (x', y'): the picture's paint from somewhere else, whatever piece shows there. fold: how far in (px) an edge's
        paint may be carried over onto a top or an end. edge: how far (px) its paint
        keeps off its neighbours' (bars drawn over a fire leave their shadow on it). group 'sling': a node of its own in the file, so it can be hidden."""
        if shape.num_tri() == 0:
            raise ValueError(f'{name}: nothing left of it')
        self.pieces.append(dict(name=name, shape=shape, mat=mat, smooth=smooth, paint=paint, glow=glow, fold=fold, group=group, edge=edge))
        return shape

    def socket(self, name, x, y, c=0.0, forward=(0, 0, 1), up=(0, 1, 0)):
        """A named place on the gun for the game (grip, off_hand, muzzle, sight), given in the picture's pixels, written in metres."""
        self.extras.setdefault('sockets', {})[name] = dict(position=self.at(x, y, c), forward=list(forward), up=list(up))

    def at(self, x, y, c=0.0):
        """A place on the gun, in its own metres (x: the holder's left, y up, z forward)."""
        return [round(-c / self.S, 4), round((self.Y0 - y) / self.S, 4), round((x - self.X0) / self.S, 4)]


def outline(top, bot):
    """One outline from a top edge and a bottom edge, both given left to right."""
    return list(top) + list(bot)[::-1]


def arc_ring(x, y, r0, r1, a0, a1, n=24):
    """The outline of part of a ring, angles in degrees anticlockwise from the right (as the picture is seen)."""
    t = [math.radians(a0 + (a1 - a0) * k / n) for k in range(n + 1)]
    return [(x + r1 * math.cos(a), y - r1 * math.sin(a)) for a in t] + [(x + r0 * math.cos(a), y - r0 * math.sin(a)) for a in t[::-1]]
