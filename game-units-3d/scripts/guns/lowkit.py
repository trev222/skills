"""The shapes a LIGHT gun is built of (about 2,000 triangles; the `light()` of a gun's script), in the same picture pixels as the full
one (gunkit.py): as few corners as keep its outline, each corner written out, nothing the paint can show. gunlow.py puts the full
gun's looks on them. Everything is the same on both sides of the gun wherever it can be: the two sides then share their paint.

  prism    an outline across the gun, its rim square (chamfer > 0: one cut round it)
  tube     a body turned about a line along the gun, n sides            wheel   the same about a line across it
  post     the same about an upright line                               bar     a round bar between two points, n sides
  loft     a body along the gun from stations (x, top, bottom, half)    drop    the same standing down: (y, back, front, half)
  block    a box                                                        path    a bar along a path, n sides
"""
import math

import numpy as np
from manifold3d import Manifold, triangulate

from gunkit import TAU, _ccw, inset, solid


def simple(poly, tol):
    """An outline with the corners left out that move it by less than tol."""
    p = [tuple(q) for q in poly]
    if tol <= 0:
        return p
    i = max(range(len(p)), key=lambda k: -p[k][0])
    p = p[i:] + p[:i]
    j = max(range(len(p)), key=lambda k: (p[k][0] - p[0][0]) ** 2 + (p[k][1] - p[0][1]) ** 2)

    def dp(a):
        if len(a) < 3:
            return a
        A, B = np.array(a[0]), np.array(a[-1])
        d = B - A
        L = np.linalg.norm(d)
        q = np.array(a[1:-1]) - A
        e = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / L if L > 1e-9 else np.linalg.norm(q, axis=1)
        k = int(np.argmax(e))
        if e[k] < tol:
            return [a[0], a[-1]]
        return dp(a[:k + 2])[:-1] + dp(a[k + 1:])
    return dp(p[:j + 1])[:-1] + dp(p[j:] + [p[0]])[:-1]


def prism(poly, half, chamfer=0.0, holes=(), c=0.0, tol=0.0, htol=None):
    """An outline (x, y) across the gun, c - half to c + half. chamfer: its rim cut by that much (four triangles a corner, not two)."""
    outs = [_ccw([(x, -y) for x, y in simple(poly, tol)])] + [_ccw([(x, -y) for x, y in simple(h, tol if htol is None else htol)])[::-1] for h in holes]
    b = chamfer
    levels = [(-half, b), (-half + b, 0.0), (half - b, 0.0), (half, b)] if b else [(-half, 0.0), (half, 0.0)]
    V, T = [], []
    rings = [[inset(o, i) if i else o for o in outs] for _, i in levels]
    tot = sum(len(o) for o in outs)
    for (z, _), ring in zip(levels, rings):
        for r in ring:
            V += [(x, y, c + z) for x, y in r]
    for L in range(len(levels) - 1):
        off = 0
        for o in outs:
            k = len(o)
            for i in range(k):
                j = (i + 1) % k
                p, q = L * tot + off + i, L * tot + off + j
                T += [(p, q, q + tot), (p, q + tot, p + tot)]
            off += k
    cap = [tuple(int(v) for v in t) for t in triangulate([np.asarray(r, np.float64) for r in rings[-1]])]
    T += [(t[0], t[2], t[1]) for t in cap]
    e = (len(levels) - 1) * tot
    T += [(t[0] + e, t[1] + e, t[2] + e) for t in cap]
    return solid(V, T)


def block(x0, y0, x1, y1, half, chamfer=0.0, c=0.0):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], half, chamfer, c=c)


def _join(rings, side=2):
    """Closed rings joined into a solid, its two sides the mirror of each other (the quads' cuts with them). side: the axis across."""
    R = [np.asarray(r, float) for r in rings]
    n = len(R[0])
    V = np.concatenate(R + [R[0].mean(0)[None], R[-1].mean(0)[None]])
    T = []
    for L in range(len(R) - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = L * n + i, L * n + j
            d, e = a + n, b + n
            if V[[a, b, d, e], side].mean() >= 0:
                T += [(a, b, e), (a, e, d)]
            else:
                T += [(a, b, d), (b, e, d)]
    c0, c1 = len(R) * n, len(R) * n + 1
    o = (len(R) - 1) * n
    for i in range(n):
        j = (i + 1) % n
        if np.linalg.norm(R[0] - R[0].mean(0), axis=1).max() > 1e-6:
            T.append((c0, j, i))
        if np.linalg.norm(R[-1] - R[-1].mean(0), axis=1).max() > 1e-6:
            T.append((c1, o + i, o + j))
    return solid(V, T)


def _round(n, fat=True):
    """n angles about a line, the same on both sides of it; and how much bigger a circle they stand on, to fill what it does."""
    return (np.arange(n) + (0.5 if n % 4 else 0.5)) * TAU / n, (1 + 0.45 * (1 / math.cos(math.pi / n) - 1) if fat else 1.0)


def tube(profile, y, n=10, c=0.0, turn=0.0):
    """Turned about the line along the gun at row y: [(x, radius)] from the back."""
    a, f = _round(n)
    a = a + math.radians(turn)
    return _join([np.stack([np.full(n, float(x)), -y + f * r * np.sin(a), c + f * r * np.cos(a)], 1) for x, r in profile])


def hollow(x0, x1, y, R, r, n=10, deep=12.0, back=False):
    """A tube's end: open at x1, its bore `deep` long (open at x0 too: back)."""
    out = tube([(x0, R[0] if isinstance(R, (tuple, list)) else R), (x1, R[1] if isinstance(R, (tuple, list)) else R)], y, n)
    return out - tube([(x0 - 5 if back else x1 - deep, r), (x1 + 5, r)], y, n)


def wheel(x, y, profile, n=16):
    """Turned about the line across the gun through (x, y): [(c, radius)] from the left."""
    a = (np.arange(n) + 0.5) * TAU / n
    f = 1 + 0.45 * (1 / math.cos(math.pi / n) - 1)
    return _join([np.stack([x + f * r * np.cos(a), -y + f * r * np.sin(a), np.full(n, float(cc))], 1) for cc, r in profile])


def post(x, y0, y1, profile, n=8, c=0.0):
    """Turned about an upright line: [(share of the way from y0 to y1, radius)]."""
    a, f = _round(n)
    return _join([np.stack([x + f * r * np.cos(a), np.full(n, -(y0 + (y1 - y0) * t)), c + f * r * np.sin(a)], 1) for t, r in profile])


def bar(p, q, r, n=6, r1=None):
    P, Q = np.array([p[0], -p[1], p[2]], float), np.array([q[0], -q[1], q[2]], float)
    d = Q - P
    d /= np.linalg.norm(d)
    u = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    w = np.cross(d, u)
    a, f = _round(n)
    return _join([X + f * rr * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w) for X, rr in ((P, r), (Q, r if r1 is None else r1))])


def path(points, r, n=6, r_c=None):
    """A bar along a path of (x, y, c) in the gun's middle plane or beside it, mitred; r_c: its half width across, if not round."""
    P = np.array([(x, -y, c) for x, y, c in points], float)
    a, f = _round(n)
    rings = []
    for i in range(len(P)):
        d0 = P[i] - P[i - 1] if i else P[1] - P[0]
        d1 = P[i + 1] - P[i] if i < len(P) - 1 else d0
        d0, d1 = d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)
        t = d0 + d1
        t /= np.linalg.norm(t)
        k = 1 / max(0.5, float(t @ d0))
        w = np.array([0, 0, 1.0])
        u = np.cross(w, t)
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        rings.append(P[i] + f * (r * k * np.cos(a)[:, None] * u + (r_c or r) * np.sin(a)[:, None] * w))
    return _join(rings)


def _oval(n, p):
    a = (np.arange(n) + 0.5) * TAU / n
    g = lambda v: np.sign(v) * np.abs(v) ** (2.0 / p)
    cs, sn = g(np.cos(a)), g(np.sin(a))
    k = 1 + 0.4 * (1 / math.cos(math.pi / n) - 1) if p < 3.4 else 1.0
    return cs * k, sn * k


def loft(stations, n=8, p=2.6, c=0.0):
    """A body along the gun: (x, top, bottom, half)."""
    cs, sn = _oval(n, p)
    return _join([np.stack([np.full(n, float(x)), -((t + b) / 2 - (b - t) / 2 * sn), c + h * cs], 1) for x, t, b, h in stations])


def drop(stations, n=8, p=2.6, c=0.0):
    """A body standing down from the gun: (y, back, front, half); y may be (y at its back, y at its front)."""
    cs, sn = _oval(n, p)
    out = []
    for y, b, f, h in stations:
        y0, y1 = y if isinstance(y, (tuple, list)) else (y, y)
        m, v = (b + f) / 2, (f - b) / 2
        out.append(np.stack([m + v * sn, -((y0 + y1) / 2 + (y1 - y0) / 2 * sn), c + h * cs], 1))
    return _join(out)


def pair(m):
    """A shape and its mirror on the other side, as one piece (they do not touch)."""
    return m + m.mirror((0, 0, 1))


class Low:
    """What a light gun's build collects. The full gun's place, picture scale and facts are its own (gunlow.py reads them)."""

    def __init__(self, name, out=3.0):
        self.name, self.pieces, self.out = name, [], out

    def add(self, shape, name, smooth=40, only=None, skip=(), out=None, deep=6.0, group='gun', left=False, dim=1.0, room=None):
        """only / skip: the full gun's pieces (by name) this one takes its looks from / never from. out, deep: how far (px) outside it
        and inside it they are looked for: deep enough for the bottom of a slot its flat side stands in for. left: what both its sides
        share is taken from the full gun's left one (its right has something on it that is a piece of its own here). dim: how bright what
        is met well inside it is left (it lies at the bottom of holes that are flat here: in the full gun their walls are over most of it). room: its share of the layout,
        for what is worth more of it than its size (1 is an ordinary piece's)."""
        if shape.num_tri() == 0:
            raise ValueError(f'{name}: nothing left of it')
        self.pieces.append(dict(name=name, shape=shape, smooth=smooth, only=only, skip=tuple(skip), out=self.out if out is None else out, deep=deep, group=group, left=left, dim=dim, room=room))
        return shape
