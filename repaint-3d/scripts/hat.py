# python hat.py <character.glb> <hat.json> --kind helmet|helm|cap|beret|scarf [--around 14] [--clear 0.008]
#
# Builds a hat that fits a rigged character's head, as a piece of its own in plain colours: the
# parts json prop.py photographs and wraps (hat.sh runs the whole chain). Paint cannot make a hat
# (only what lies on the body can be painted), and a hat painted on one outfit could not be worn
# with another, so it is a separate piece: built here from the head's own measure, painted once,
# then put on any character by wear.py, which builds the same hat again round that head and keeps
# the paint.
#
# The measure. The head is every corner that goes mostly with the joint whose name ends in "head",
# hair and ears included. Its outline seen from above is taken at each height (the convex outline:
# cloth and steel bridge hollows). The nose's tip is the head's most forward point in its lower
# middle; the brow line is 5.5 cm above it; the hat's rim is set from the brow line, lower at the
# back than in front.
# The shape. Rings of `around` corners from the rim up to a point on top. In every direction the
# hat starts as wide as the head is anywhere above the rim, plus `clear`. Then every face of it is
# tried against the head itself, and where a tuft of hair comes nearer than 4 mm, or through, the
# corners of that face move outward until it does not: a hat of so few faces cuts corners that a
# rule about outlines cannot see. A head with a bun gets a longer hat.
#
#   helmet  a round iron cap with a band round its rim (a guard's)
#   helm    a taller iron helmet, a little pointed, with a wider band (a warden's)
#   cap     a cloth band with a soft puffed crown (a baker's)
#   beret   a narrow band with a wide flat crown, hanging to the wearer's right (a scribe's)
#   scarf   a cloth tied over the head, down to the nape, its two ends hanging behind (a cook's)
#
# Each part has one plain colour, and the prompt can then say "paint each part in the colour it
# has". The json also records the kind and the numbers, so wear.py can build it again.
import json
import sys
import numpy as np
from scipy.spatial import ConvexHull
from core import Model

ease = lambda u: u * u * (3 - 2 * u)
# kind: rim above the brow line in front and at the back (metres), default clearance, colours of (crown, band)
KINDS = {
    'helmet': dict(front=0.012, back=-0.045, clear=0.008, crown=(0x8d9299, 0.5, 0.5), band=(0x5f646b, 0.5, 0.55)),
    'helm':   dict(front=0.008, back=-0.050, clear=0.008, crown=(0x8d9299, 0.5, 0.5), band=(0x5f646b, 0.5, 0.55)),
    'cap':    dict(front=0.022, back=-0.005, clear=0.007, crown=(0xefe8d8, 0.0, 0.9), band=(0xd9cdb2, 0.0, 0.9)),
    'beret':  dict(front=0.030, back=0.000, clear=0.006, crown=(0x2b3350, 0.0, 0.9), band=(0xb8923f, 0.0, 0.8)),
    'scarf':  dict(front=0.035, back=-0.065, clear=0.005, crown=(0xe2d6bc, 0.0, 0.9), band=(0xcbbd9d, 0.0, 0.9)),
    # a kettle hat: a round iron crown with a brim all round, sloping down and out (the brim is its `band` part)
    'kettle': dict(front=0.020, back=-0.025, clear=0.008, crown=(0x8d9299, 0.5, 0.5), band=(0x7b8088, 0.5, 0.5)),
    # a raised hood: over the top of the head and down the sides and back to `below` metres under the
    # head's lowest corner (the base of the neck), open round the face. `turn`: how far round from the
    # front, in degrees, its edge starts to drop, and over how many degrees it gets down.
    'hood':   dict(front=0.040, back=None, below=0.055, turn=(35, 45), clear=0.014, crown=(0x4b2a7a, 0.0, 0.9), band=(0x4b2a7a, 0.0, 0.9)),
}


class Head:
    """A character's head, measured: where its outline lies at each height, the brow line, the top."""

    def __init__(self, m):
        g = m.glb; j = g.json
        names = [j['nodes'][n].get('name', '').lower() for n in j['skins'][0]['joints']]
        heads = [i for i, n in enumerate(names) if n.endswith('head')]
        assert heads, 'no joint whose name ends in "head": a hat is fitted to the corners that go with it'
        prims = [p for me in j['meshes'] for p in me['primitives']]
        jo = np.concatenate([g.acc(p['attributes']['JOINTS_0']) for p in prims]).astype(int)
        we = np.concatenate([g.acc(p['attributes']['WEIGHTS_0']).astype(np.float64) for p in prims])
        we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
        on = (we * (jo == heads[0])).sum(1) > 0.5
        if all('_GARMENT' in p['attributes'] for p in prims):     # (a hat already worn is not the head)
            on &= np.concatenate([g.acc(p['attributes']['_GARMENT']) for p in prims]).reshape(-1) < 0.5
        # (nor is hair worn as a part of its own, by wearhair.py or hair.sh: the hat is built round the
        # bare head, and wear.py tucks the hair under it)
        mats = j.get('materials', [])
        on &= ~np.concatenate([np.full(j['accessors'][p['attributes']['POSITION']]['count'],
                                       'material' in p and mats[p['material']].get('name') == 'hair') for p in prims])
        self.joint = heads[0]
        P = m.pos[on]
        self.T = m.pos[m.tri[on[m.tri].all(1)]]
        self.pts = np.concatenate([P, self.T.mean(1), (self.T + np.roll(self.T, 1, 1)).reshape(-1, 3) / 2])     # corners, face middles, edge middles
        self.low, self.top = P[:, 1].min(), P[:, 1].max()
        h = self.top - self.low
        mid = P[(P[:, 1] > self.low + 0.25 * h) & (P[:, 1] < self.low + 0.5 * h) & (np.abs(P[:, 0] - P[:, 0].mean()) < 0.02)]
        self.nose = mid[mid[:, 2].argmax()]
        self.brow = self.nose[1] + 0.055
        up = P[P[:, 1] > self.brow - 0.01]
        self.c = np.array([(up[:, 0].min() + up[:, 0].max()) / 2, (up[:, 2].min() + up[:, 2].max()) / 2])
        # the outline's reach from the middle, every 5 mm of height and every 5 degrees
        self.ys = np.arange(self.low, self.top + 0.0051, 0.005)
        self.ang = np.radians(np.arange(0, 360, 5.0))
        dirs = np.stack([np.cos(self.ang), np.sin(self.ang)], 1)
        self.S = np.zeros((len(self.ys), len(self.ang)))
        for k, y in enumerate(self.ys):
            pts = np.concatenate([self._cut(y + d) for d in (-0.005, 0.0, 0.005)])
            if len(pts) < 3:
                continue
            try:
                hull = ConvexHull(pts)
            except Exception:
                continue
            n, b = hull.equations[:, :2], hull.equations[:, 2]
            off = -(n @ self.c + b)
            if (off < 0).any():                              # the middle lies outside this cut (the chin): no say
                continue
            nd = dirs @ n.T
            self.S[k] = np.where(nd > 1e-9, off[None] / np.maximum(nd, 1e-9), np.inf).min(1)
        self.above = np.maximum.accumulate(self.S[::-1], 0)[::-1]      # the widest it is from each height up

    def _cut(self, y):
        d = self.T[..., 1] - y
        out = [np.zeros((0, 2))]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            x = d[:, a] * d[:, b] < 0
            t = d[x, a] / (d[x, a] - d[x, b])
            out.append((self.T[x, a] + t[:, None] * (self.T[x, b] - self.T[x, a]))[:, [0, 2]])
        return np.concatenate(out)

    def reach(self, y, ang, above=False):
        """How far the head reaches from the middle at height y towards ang (0 above its top)."""
        S = self.above if above else self.S
        y = np.asarray(y, float); ang = np.mod(np.asarray(ang, float), 2 * np.pi)
        fy = np.clip((y - self.ys[0]) / 0.005, 0, len(self.ys) - 1); y0 = np.floor(fy).astype(int); y1 = np.minimum(y0 + 1, len(self.ys) - 1)
        fa = ang / np.radians(5.0); a0 = np.floor(fa).astype(int) % len(self.ang); a1 = (a0 + 1) % len(self.ang)
        ty, ta = fy - y0, fa - np.floor(fa)
        r = (S[y0, a0] * (1 - ta) + S[y0, a1] * ta) * (1 - ty) + (S[y1, a0] * (1 - ta) + S[y1, a1] * ta) * ty
        return np.where(y > self.top, 0.0, r)


def build(m, kind, around=14, clear=None):
    """The hat's parts round this character's head: [(name, colour, metal, rough, corners, triangles)], and the head."""
    K = KINDS[kind]
    clear = K['clear'] if clear is None else clear
    H = Head(m)
    ang = 2 * np.pi * np.arange(around) / around             # 0 = towards +x, a quarter turn = the front (+z)
    dx, dz = np.cos(ang), np.sin(ang)
    from_front = np.degrees(np.abs(np.angle(np.exp(1j * (ang - np.pi / 2)))))
    t0, span = K.get('turn', (75, 75))
    back = K['back'] if K['back'] is not None else (H.low - K['below']) - H.brow
    rim = H.brow + K['front'] + (back - K['front']) * ease(np.clip((from_front - t0) / span, 0, 1))
    R0 = H.reach(rim, ang, above=True) + clear               # as wide as the head is anywhere above the rim

    def ring(y, r, shift=(0.0, 0.0), sink=0.0):
        """A ring of corners at heights y and reaches r, never nearer the head than `clear`."""
        y = np.broadcast_to(np.asarray(y, float), ang.shape).copy()
        r = np.maximum(np.broadcast_to(np.asarray(r, float), ang.shape), H.reach(y, ang) + clear)
        p = np.stack([H.c[0] + r * dx + shift[0], y, H.c[1] + r * dz + shift[1]], 1)
        if sink:                                             # (a beret hangs to the wearer's right, which is -x)
            p[:, 1] -= sink * np.clip(-(p[:, 0] - H.c[0]) / 0.1, 0, 1)
            a2 = np.arctan2(p[:, 2] - H.c[1], p[:, 0] - H.c[0]); r2 = np.hypot(p[:, 0] - H.c[0], p[:, 2] - H.c[1])
            need = H.reach(p[:, 1], a2) + clear
            grow = np.maximum(need / np.maximum(r2, 1e-9), 1)
            p[:, 0] = H.c[0] + (p[:, 0] - H.c[0]) * grow; p[:, 2] = H.c[1] + (p[:, 2] - H.c[1]) * grow
        return p

    def shell(rings, tip=None):
        """Rings joined into a wall, closed with a point on top if one is given."""
        P = np.concatenate(rings + ([np.asarray(tip, float)[None]] if tip is not None else []))
        tris = []
        for k in range(len(rings) - 1):
            for i in range(around):
                a, b = k * around + i, k * around + (i + 1) % around
                tris += [[a, b, a + around], [b, b + around, a + around]]
        if tip is not None:
            t0 = (len(rings) - 1) * around
            tris += [[t0 + i, t0 + (i + 1) % around, len(P) - 1] for i in range(around)]
        tris = np.array(tris)
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        out = P[tris].mean(1) - [H.c[0], P[:, 1].mean() - 0.05, H.c[1]]
        if (fn * out).sum() < 0:                             # faces look outward
            tris = tris[:, ::-1]
        return P, tris

    crown, band = K['crown'], K['band']
    parts = []
    if kind in ('helmet', 'helm', 'scarf', 'kettle', 'hood'):
        tall = dict(helmet=0.012, helm=0.034, scarf=0.0, kettle=0.016, hood=0.018)[kind]
        apex = H.top + clear + tall
        p1, p2 = dict(helmet=(2.4, 2.4), helm=(1.75, 1.95), scarf=(2.4, 2.4), kettle=(2.2, 2.3), hood=(2.2, 2.2))[kind]
        prof = lambda t: (1 - t ** p1) ** (1 / p2)
        wall = lambda y: R0 * prof(np.clip((y - rim) / (apex - rim), 0, 1))
        ts = [0.0, 0.28, 0.52, 0.74, 0.90]
        rings = [ring(rim + t * (apex - rim), R0 * prof(t)) for t in ts]
        parts.append(('crown', *crown, *shell(rings, [H.c[0], apex, H.c[1]])))
        if kind == 'kettle':                                 # the brim: its outer, lower edge first (the hat's lowest ring)
            parts.append(('band', *band, *shell([ring(rim - 0.022, R0 + 0.050), ring(rim + 0.003, R0 + 0.004)])))
        elif kind == 'hood':                                 # (nothing more: its edge is painted on it)
            pass
        elif kind != 'scarf':                                # a band standing a little proud round the rim
            bh = 0.020 if kind == 'helmet' else 0.030
            proud = 0.006
            b = [ring(rim - 0.004, R0 + proud), ring(rim + bh, np.maximum(wall(rim + bh), H.reach(rim + bh, ang) + clear) + proud),
                 ring(rim + bh + 0.007, np.maximum(wall(rim + bh + 0.007), H.reach(rim + bh + 0.007, ang) + clear) + 0.001)]
            parts.append(('band', *band, *shell(b)))
        else:                                                # the cloth's two tied ends, hanging behind
            back = int(np.argmax(from_front)); zb = H.c[1] - R0[back]; yb = rim[back]
            for s in (-1, 1):
                q = np.array([[H.c[0] + s * 0.006, yb + 0.012, zb - 0.002], [H.c[0] + s * 0.034, yb + 0.006, zb - 0.004],
                              [H.c[0] + s * 0.070, yb - 0.070, zb - 0.016], [H.c[0] + s * 0.036, yb - 0.082, zb - 0.014]])
                t = np.array([[0, 1, 2], [0, 2, 3]]) if s > 0 else np.array([[0, 2, 1], [0, 3, 2]])
                fn = np.cross(q[t[0, 1]] - q[t[0, 0]], q[t[0, 2]] - q[t[0, 0]])
                parts.append(('end', *band, q, t if fn[2] < 0 else t[:, ::-1]))
    elif kind == 'cap':
        bh = 0.040
        apex = max(H.top + 0.055, rim.max() + bh + 0.07)
        y1 = rim + bh
        parts.append(('band', *band, *shell([ring(rim, R0 + 0.002), ring(y1, R0 + 0.002)])))
        y2 = y1 + 0.018
        rings = [ring(y1, R0 + 0.001), ring(y2, R0 * 1.22), ring(y2 + 0.55 * (apex - y2), R0 * 1.26), ring(y2 + 0.88 * (apex - y2), R0 * 0.80)]
        parts.append(('crown', *crown, *shell(rings, [H.c[0], apex, H.c[1]])))
    elif kind == 'beret':
        bh = 0.022
        y1 = rim + bh
        parts.append(('band', *band, *shell([ring(rim, R0 + 0.002), ring(y1, R0 + 0.002)])))
        ytop = np.maximum(H.top + 0.012, y1 + 0.05)
        hang, sink = (-0.022, 0.0), 0.024
        rings = [ring(y1, R0 + 0.001), ring(y1 + 0.016, R0 * 1.30, hang, sink), ring(ytop, R0 * 0.80, hang, sink)]
        tip = [H.c[0] + hang[0], float(np.max(ytop)) + 0.008, H.c[1]]
        parts.append(('crown', *crown, *shell(rings, tip)))
    # clear of the head: the crown is moved off any hair that comes through it, and the band goes with
    # the crown beside it (moved on its own it would part from the crown, or sink into it)
    low = float(rim.min())
    was = next(P for n, _, _, _, P, _ in parts if n == 'crown')
    now = clear_of(H, was, next(t for n, _, _, _, _, t in parts if n == 'crown'), low)
    D0, D1 = (now - was)[:around], (now - was)[around:2 * around]
    y0, y1 = was[:around, 1], was[around:2 * around, 1]
    out = []
    for n, c, me, ro, P, tris in parts:
        if n == 'crown':
            P = now
        elif n == 'band':
            P = P.copy()
            for k in range(len(P) // around):
                s = slice(k * around, (k + 1) * around)
                f = np.clip((P[s, 1] - y0) / np.maximum(y1 - y0, 1e-9), 0, 1)[:, None]
                P[s] += D0 * (1 - f) + D1 * f
        out.append((n, c, me, ro, P, tris))
    # the rim as built, for tuck(): its height and its reach from the middle in each direction
    low_ring = next((P for n, _, _, _, P, _ in out if n == 'band'), out[0][4])[:around]
    H.rim = (ang, low_ring[:, 1].copy(), np.hypot(low_ring[:, 0] - H.c[0], low_ring[:, 2] - H.c[1]))
    return out, H


def clear_of(H, P, tris, low, margin=0.004, rounds=8):
    """The corners moved outward wherever the head comes through a face, or nearer it than `margin`.
    Tried along the lines from the middle of the head out to each point of it, a little past the point."""
    Q = H.pts[H.pts[:, 1] > low - 0.004]
    cen = np.array([H.c[0], H.brow + 0.02, H.c[1]])
    ray = Q - cen
    far = np.linalg.norm(ray, axis=1)
    ray /= np.maximum(far, 1e-12)[:, None]
    far = far + margin                                       # the line runs on past the point by the margin
    for _ in range(rounds):
        need = np.zeros(len(P))
        for tri in tris:
            a, e1, e2 = P[tri[0]], P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]]
            h = np.cross(ray, e2); det = h @ e1
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
            s = cen - a
            u = (h @ s) * inv
            q = np.cross(s, e1)
            v = (ray @ q) * inv
            dist = (e2 @ q) * inv                            # how far along the line the face is met
            hit = ok & (u >= -0.01) & (v >= -0.01) & (u + v <= 1.01) & (dist > 0) & (dist < far)
            if hit.any():
                need[tri] = np.maximum(need[tri], (far[hit] - dist[hit]).max())
        if need.max() < 1e-5:
            break
        out = P - cen; out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
        P = P + out * need[:, None] * 1.05
    return P


def _first(cen, P, tris, pts):
    """Along the line from cen out through each point: how far the hat is first met (inf: never),
    how far the point is, and the line's direction."""
    ray = pts - cen
    far = np.linalg.norm(ray, axis=1)
    ray = ray / np.maximum(far, 1e-12)[:, None]
    first = np.full(len(pts), np.inf)
    for tri in tris:
        a, e1, e2 = P[tri[0]], P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]]
        h = np.cross(ray, e2); det = h @ e1
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = cen - a
        u = (h @ s) * inv
        q = np.cross(s, e1)
        v = (ray @ q) * inv
        dist = (e2 @ q) * inv
        hit = ok & (u >= -0.01) & (v >= -0.01) & (u + v <= 1.01) & (dist > 0)
        first[hit] = np.minimum(first[hit], dist[hit])
    return first, far, ray


def tuck(H, P, tris, Q, T, margin=0.004, flare=0.6):
    """Hair under a hat. P, tris: the hat's shell (crown and band). Q, T: the hair's corners and triangles.
    A corner is under the hat if the line from the middle of the head out through it meets the hat.
      - triangles wholly under the hat are left out: they cannot be seen
      - triangles partly under it are cut along the rim's line, and the cut's new corners lie just
        inside the rim, so the hair comes out from under the hat along a clean edge
      - below the rim the hair may reach no further than the rim does, and `flare` further for each
        metre lower: it widens downward from under the hat. Left at its full width there it stood
        out past the rim as a ragged shelf of spikes.
    Gives back (corners, triangles, made): the corners are the old ones, moved or not, followed by
    the new ones; made = (a, b, t) says each new corner lies t of the way from old corner a to old
    corner b, for giving it the rest of what a corner carries."""
    cen = np.array([H.c[0], H.brow + 0.02, H.c[1]])
    first, far, ray = _first(cen, P, tris, Q)
    under = np.isfinite(first)
    out = Q.copy()
    ra, ry, rr = H.rim
    o = np.argsort(ra)
    xa = np.concatenate([ra[o] - 2 * np.pi, ra[o], ra[o] + 2 * np.pi])
    a = np.mod(np.arctan2(out[:, 2] - H.c[1], out[:, 0] - H.c[0]), 2 * np.pi)
    drop = np.interp(a, xa, np.tile(ry[o], 3)) - out[:, 1]               # how far below the rim
    r = np.hypot(out[:, 0] - H.c[0], out[:, 2] - H.c[1])
    allow = np.maximum(np.interp(a, xa, np.tile(rr[o], 3)) - margin + flare * np.maximum(drop, 0), H.reach(out[:, 1], a) + margin)
    # (every corner the hat does not cover: one above the rim's height and far out is not covered
    # either, the line to it passing under the rim, and left alone it stood out as a thorn)
    pull = ~under & (r > allow)
    k = (allow / np.maximum(r, 1e-9))[pull]
    out[pull, 0] = H.c[0] + (out[pull, 0] - H.c[0]) * k
    out[pull, 2] = H.c[1] + (out[pull, 2] - H.c[1]) * k
    # the cut: on every edge that runs from under the hat to outside it, the last point still under it
    n_under = under[T].sum(1)
    part = T[(n_under > 0) & (n_under < 3)]
    edge = {}
    for t3 in part:
        for i in range(3):
            c, d = int(t3[i]), int(t3[(i + 1) % 3])
            if under[c] != under[d]:
                edge.setdefault((c, d) if under[c] else (d, c), len(edge))
    E = np.array(list(edge), int).reshape(-1, 2)
    lo, hi = np.zeros(len(E)), np.ones(len(E))
    at = lambda t: Q[E[:, 0]] * (1 - t)[:, None] + Q[E[:, 1]] * t[:, None]
    for _ in range(10):
        mid = (lo + hi) / 2
        cov = np.isfinite(_first(cen, P, tris, at(mid))[0]) if len(E) else np.zeros(0, bool)
        lo, hi = np.where(cov, mid, lo), np.where(cov, hi, mid)
    if len(E):
        f, fe, re = _first(cen, P, tris, at(lo))
        new = cen + re * np.minimum(np.maximum(f - margin, 0), fe)[:, None]
    else:
        new = np.zeros((0, 3))
    cut = []
    for t3 in part:
        poly = []
        for i in range(3):
            c, d = int(t3[i]), int(t3[(i + 1) % 3])
            if not under[c]:
                poly.append(c)
            if under[c] != under[d]:
                poly.append(len(Q) + edge[(c, d) if under[c] else (d, c)])
        cut += [[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]
    T2 = np.concatenate([T[n_under == 0], np.array(cut, int).reshape(-1, 3)])
    return np.concatenate([out, new]), T2, (E[:, 0], E[:, 1], lo)


def normals(P, tris):
    n = np.zeros_like(P)
    fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
    for k in range(3):
        np.add.at(n, tris[:, k], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


if __name__ == '__main__':
    argv = sys.argv[1:]
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
    if len(args) < 2 or opt.get('kind') not in KINDS:
        sys.exit('usage: hat.py <character.glb> <hat.json> --kind ' + '|'.join(KINDS) + ' [--around 14] [--clear 0.008]')
    src, dst = args[:2]
    kind, around = opt['kind'], int(opt.get('around', 14))
    clear = float(opt['clear']) if 'clear' in opt else None
    parts, H = build(Model(src), kind, around, clear)
    out = {'hat': {'kind': kind, 'around': around, 'clear': clear}, 'parts': []}
    for name, colour, metal, rough, P, tris in parts:
        out['parts'].append({'name': name, 'color': colour, 'metal': metal, 'rough': rough, 'map': None,
                             'pos': np.round(P, 5).reshape(-1).tolist(), 'nor': np.round(normals(P, tris), 4).reshape(-1).tolist(),
                             'uv': None, 'idx': tris.reshape(-1).tolist()})
    json.dump(out, open(dst, 'w'))
    allp = np.concatenate([p[4] for p in parts])
    print(f'hat: {kind}, {len(parts)} parts, {sum(len(p[5]) for p in parts)} triangles; the head from y {H.low:.3f} to {H.top:.3f}, '
          f'nose tip at {H.nose[1]:.3f}, brow line {H.brow:.3f}')
    print(f'  {np.ptp(allp[:, 0]) * 100:.0f} cm wide, {np.ptp(allp[:, 2]) * 100:.0f} deep, from y {allp[:, 1].min():.3f} to {allp[:, 1].max():.3f}')
    print('wrote', dst)
