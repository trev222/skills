# python shoulder.py <character.glb> <piece.json> --kind plates|battlements|leaves|feathers|mantle [--clear 0.006]
#
# Builds what a rigged character wears on the shoulders, as a piece of its own in plain colours: the
# parts json prop.py photographs and wraps. Paint cannot make these (a shoulder plate stands off the
# arm, a mantle's edge hangs free), so each is a shape: built here from the wearer's own measure,
# painted once alone, then put on any character by wear.py, which builds the same piece again round
# that body and keeps the paint.
#
# On ONE shoulder (a guard). Always built on the LEFT shoulder, and painted there; wear.py puts it on
# the left, the right or both, the right as the mirror image.
#   plates       a knight's: a round cap over the shoulder and three plates down the upper arm, each
#                tucked under the one above and flaring at its lower edge
#   battlements  a champion's: a bigger cap with a ring of wall teeth standing on it, a wide flaring
#                tier below with teeth of its own, and one plate under that
#   leaves       a ranger's: a small cap and three rows of pointed leaves, each row over the next
# Round BOTH shoulders (a mantle):
#   feathers     two rows of pointed feathers hanging from the neck out over the shoulders, the upper
#                row over the lower
#   mantle       a smooth short cape over the shoulders with a point in front and behind, and a
#                horn standing on each shoulder, like a crescent's
#
# How it is fitted. A line is laid inside the body: for a guard the upper arm's own, from the
# shoulder joint down; for a mantle the line from one shoulder joint to the other and on down each
# upper arm. Every corner of the piece is sent out from the nearest point of that line until it
# leaves the body's skin (and a cape's sheet, if one hangs there), and stops `clear` beyond it, plus
# what its row stands off. Then every face is tried the same way at its middle and along its edges,
# and where the body comes nearer than `clear`, that face's corners move out: a piece of so few
# faces cuts corners a rule about corners cannot see.
# How it moves. A guard's cap goes with the collar bone's joint (the upper arm's parent) and the
# plates below with the upper arm, each rigid, as armour does: the plates slide under the cap when
# the arm rises. A mantle is cloth: each corner goes with the body's skin under it.
#
# Each part has one plain colour, and the prompt can then say "paint each part in the colour it
# has". The json also records the kind and the numbers, so wear.py can build it again.
import json
import sys
import numpy as np
from glbio import Glb

KINDS = {'plates': 'guard', 'battlements': 'guard', 'leaves': 'guard', 'feathers': 'mantle', 'mantle': 'mantle'}
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-12)
perp = lambda v, a: unit(np.asarray(v, float) - (np.asarray(v, float) @ a) * a)


class Body:
    """The character under the piece: its first part (the body, with any skirt or cape it wears as a
    sheet), its joints at rest, and each corner's joints. Hair, hats and carried things are parts
    after the first, and are not what a shoulder piece is fitted to."""

    def __init__(self, g):
        j = g.json; nodes = j['nodes']
        parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
        memo = {}

        def own(n):
            if 'matrix' in n:
                return np.array(n['matrix'], float).reshape(4, 4).T
            x, y, z, w = n.get('rotation', [0, 0, 0, 1])
            m = np.eye(4)
            m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get('scale', [1, 1, 1]), float)
            m[:3, 3] = n.get('translation', [0, 0, 0])
            return m

        def world(i):
            if i not in memo:
                memo[i] = (world(parent[i]) if i in parent else np.eye(4)) @ own(nodes[i])
            return memo[i]
        joints = j['skins'][0]['joints']
        self.names = [nodes[n].get('name', '').lower() for n in joints]
        self.place = [world(n)[:3, 3].copy() for n in joints]
        self.parent = [joints.index(parent[n]) if parent.get(n) in joints else -1 for n in joints]
        node = next(n for n in nodes if 'skin' in n and 'mesh' in n)
        prim = j['meshes'][node['mesh']]['primitives'][0]
        A = prim['attributes']
        self.P = g.acc(A['POSITION']).astype(np.float64)
        self.T = g.acc(prim['indices']).reshape(-1, 3).astype(np.int64)
        worn = g.acc(A['_GARMENT']).reshape(-1) > 0.5 if '_GARMENT' in A else np.zeros(len(self.P), bool)
        self.sheet = worn[self.T].any(1)                     # a skirt's or a cape's triangles
        jo = g.acc(A['JOINTS_0']).astype(int); we = g.acc(A['WEIGHTS_0']).astype(np.float64)
        we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
        self.W = np.zeros((len(self.P), len(joints)))
        np.add.at(self.W, (np.arange(len(self.P))[:, None], jo), we)
        self.tall = float(self.P[~worn, 1].max() - min(p[1] for p in self.place))

    def joint(self, name):
        assert name in self.names, f'no joint named {name}: a shoulder piece is placed by upperarm_l, lowerarm_l (and _r) and the joint above the upper arm'
        return self.names.index(name)

    def at(self, name):
        return self.place[self.joint(name)]

    def out(self, O, D, far=0.4):
        """From each point O inside the body along D: how far to the skin (inf: never), which triangle
        is met and where on it, and how far a skirt's or cape's sheet lies if one is met within 4 cm
        outside the skin (0: none). (Further off it is not lying on the body there: a line that runs
        along the back meets a cape far away, and a corner sent there stood out like a blade.)"""
        n = len(O)
        lo, hi = O.min(0) - far, O.max(0) + far
        c = self.P[self.T]
        idx = np.nonzero(((c >= lo) & (c <= hi)).all(2).any(1))[0]
        a = self.P[self.T[idx, 0]]; e1 = self.P[self.T[idx, 1]] - a; e2 = self.P[self.T[idx, 2]] - a
        skin = ~self.sheet[idx]
        reach = np.full(n, np.inf); tri = np.full(n, -1); bary = np.zeros((n, 3)); sheet = np.zeros(n)
        for s in range(0, n, 96):
            o = O[s:s + 96, None, :]; d = D[s:s + 96, None, :]
            h = np.cross(d, e2[None]); det = (h * e1[None]).sum(-1)
            ok = np.abs(det) > 1e-12
            inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
            sv = o - a[None]
            u = (sv * h).sum(-1) * inv
            q = np.cross(sv, e1[None])
            v = (d * q).sum(-1) * inv
            t = (e2[None] * q).sum(-1) * inv
            hit = ok & (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4) & (t > 1e-5) & (t < far)
            ts = np.where(hit & skin[None], t, np.inf)
            k = ts.argmin(1); rows = np.arange(len(k)); r = ts[rows, k]
            reach[s:s + 96] = r
            tri[s:s + 96] = np.where(np.isfinite(r), idx[k], -1)
            bary[s:s + 96] = np.stack([1 - u[rows, k] - v[rows, k], u[rows, k], v[rows, k]], 1)
            near = np.where(np.isfinite(r), r, 0.0)[:, None] + 0.04
            sheet[s:s + 96] = np.where(hit & ~skin[None] & (t < near), t, 0.0).max(1)
        return reach, tri, bary, sheet


class Lay:
    """Corners laid on the body from a line inside it (a row of points joined in turn)."""

    def __init__(self, body, line, most):
        self.body, self.line, self.most = body, np.asarray(line, float), most

    def origin(self, p):
        """The line's nearest point to each of p."""
        best = None; bd = None
        for a, b in zip(self.line[:-1], self.line[1:]):
            ab = b - a
            t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
            c = a + t[:, None] * ab
            d = np.linalg.norm(p - c, axis=1)
            if best is None:
                best, bd = c, d
            else:
                nearer = d < bd
                best = np.where(nearer[:, None], c, best); bd = np.minimum(d, bd)
        return best

    def reach(self, p):
        """For points p: the line's nearest point, the way out from it through p, how far out p is,
        how far out the body reaches that way, and where the skin is met (triangle, place on it)."""
        O = self.origin(p)
        d = p - O; dist = np.linalg.norm(d, axis=1)
        D = d / np.maximum(dist, 1e-9)[:, None]
        r, tri, bary, sheet = self.body.out(O, D)
        # (a line that runs on inside the body, down an arm or across the chest, never says where the
        # skin is: such a corner stands as far out as it was drawn)
        lost = ~np.isfinite(r) | (r > self.most)
        r = np.where(lost, np.minimum(dist, self.most), r)
        tri = np.where(lost, -1, tri)
        return O, D, dist, np.maximum(r, sheet), tri, bary

    def lay(self, nominal, off, rows=()):
        """The drawn corners laid on the body, each `off` clear of it. Along each row the distance out is
        evened a little (never inward): the body's own facets otherwise show in the piece's edge as steps."""
        O, D, dist, r, tri, bary = self.reach(nominal)
        d = r + off
        for idx in rows:
            if len(idx) < 3:
                continue
            v = d[idx]
            if np.linalg.norm(nominal[idx[0]] - nominal[idx[-1]]) < 1e-6:       # a ring: its last corner lies on its first
                c = v[:-1]; c = np.maximum(c, (np.roll(c, 1) + 2 * c + np.roll(c, -1)) / 4)
                d[idx] = np.append(c, c[0])
            else:
                c = v.copy(); c[1:-1] = np.maximum(v[1:-1], (v[:-2] + 2 * v[1:-1] + v[2:]) / 4)
                d[idx] = c
        return O + D * d[:, None], D, tri, bary

    def free(self, P, tris, D, least, rounds=5):
        """No face nearer the body than `least`: where one is, its corners move out along their own lines."""
        m = len(tris)
        owner = np.concatenate([np.arange(m), np.repeat(np.arange(m), 3)])
        for _ in range(rounds):
            c = P[tris]
            pts = np.concatenate([c.mean(1), ((c + np.roll(c, 1, 1)) / 2).reshape(-1, 3)])
            _, _, dist, r, tri, _ = self.reach(pts)
            lack = np.where(tri >= 0, r + least - dist, 0.0)
            face = np.zeros(m); np.maximum.at(face, owner, lack)
            need = np.zeros(len(P))
            for k in range(3):
                np.maximum.at(need, tris[:, k], face)
            if need.max() < 2e-4:
                break
            P = P + D * need[:, None] * 1.05
        return P


class Shape:
    """Rows of corners, as drawn (before they are laid on the body), and the parts made of them."""

    def __init__(self):
        self.nom, self.off, self.parts, self.rows, self.stood = [], [], [], [], []

    def row(self, pts, off):
        k = len(self.nom)
        pts = np.atleast_2d(pts)
        self.nom += list(pts); self.off += list(np.broadcast_to(off, len(pts)))
        self.rows.append(np.arange(k, k + len(pts)))
        return self.rows[-1]

    def stand(self, corner, on, by):
        """This corner is not laid on the body: it stands `by` (x, y, z) from where corner `on` comes to lie."""
        self.stood.append((int(corner), int(on), np.asarray(by, float)))

    @staticmethod
    def band(A, B):
        """Faces between two rows of as many corners."""
        return [t for i in range(len(A) - 1) for t in ((A[i], B[i], A[i + 1]), (A[i + 1], B[i], B[i + 1]))]

    @staticmethod
    def fan(p, A):
        return [(p[0], A[i], A[i + 1]) for i in range(len(A) - 1)]

    @staticmethod
    def points(A, tips):
        """A row's lower edge cut to points: one point under each gap between two corners."""
        return [(A[i], tips[i], A[i + 1]) for i in range(len(tips))]

    def part(self, name, stuff, moves, tris):
        self.parts.append((name, *stuff, moves, np.array(tris, int).reshape(-1, 3)))


def finish(body, lay, M, clear):
    """The drawn rows laid on the body, cleared, faced outward and cut into parts; each corner's joints."""
    nom = np.array(M.nom); off = np.array(M.off)
    P, D, tri, bary = lay.lay(nom, off, M.rows)
    alltris = np.concatenate([p[5] for p in M.parts])
    P = lay.free(P, alltris, D, clear)
    for corner, on, by in M.stood:
        P[corner] = P[on] + by
        tri[corner], bary[corner] = tri[on], bary[on]        # (and it goes with the skin under what it stands on)
    out, skins = [], []
    for name, colour, metal, rough, moves, tris in M.parts:
        c = P[tris].mean(1)
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        tris = np.where(((fn * (c - lay.origin(c))).sum(1) < 0)[:, None], tris[:, ::-1], tris)       # every face looks away from the body
        used = np.unique(tris); mp = np.full(len(P), -1); mp[used] = np.arange(len(used))
        out.append((name, colour, metal, rough, P[used], mp[tris]))
        if moves is None:                                    # cloth: with the skin under each corner
            W = np.zeros((len(used), body.W.shape[1]))
            hit = tri[used] >= 0
            W[hit] = (body.W[body.T[tri[used][hit]]] * bary[used][hit][..., None]).sum(1)
            if (~hit).any():                                 # (a corner whose line met no skin: as the nearest corner of the body)
                d = np.linalg.norm(body.P[None] - P[used][~hit][:, None], axis=2)
                W[~hit] = body.W[d.argmin(1)]
            top = np.argsort(-W, 1)[:, :4]
            w4 = np.take_along_axis(W, top, 1)
            skins.append((top, w4 / np.maximum(w4.sum(1, keepdims=True), 1e-12)))
        else:                                                # armour: all of it with one joint
            jo = np.zeros((len(used), 4), int); jo[:, 0] = moves
            we = np.zeros((len(used), 4)); we[:, 0] = 1
            skins.append((jo, we))
    return out, skins


def guard(body, kind, side, clear):
    S, E = body.at(f'upperarm_{side}'), body.at(f'lowerarm_{side}')
    upper = body.joint(f'upperarm_{side}'); collar = body.parent[upper]
    assert collar >= 0, 'the upper arm has no joint above it for the cap to go with'
    L1 = np.linalg.norm(E - S); a = (E - S) / L1
    k = L1 / 0.25                                            # the numbers below are for an upper arm 25 cm long
    sx = 1.0 if S[0] > body.at(f'upperarm_{"r" if side == "l" else "l"}')[0] else -1.0
    o = perp([sx, 0, 0], a)                                  # away from the body, square to the arm
    f = np.cross(o, a); f = f if f[2] > 0 else -f            # to the front
    lay = Lay(body, [S, S + a * 0.7 * L1], 0.2)
    ph = np.radians(np.linspace(-70, 70, 9))
    r = body.out(np.tile(S + a * 0.04 * k, (9, 1)), np.cos(ph)[:, None] * o + np.sin(ph)[:, None] * f)[0]
    R0 = float(np.median(r[np.isfinite(r)])) if np.isfinite(r).any() else 0.055 * k        # how thick the arm is below the joint
    lay.most = 1.8 * R0
    M = Shape()

    def row(s, phis, off):
        """A row of corners s metres down the arm from the joint (above it: that far back over the
        shoulder's round), at angles phis round the arm (0 straight out, + to the front), standing off by `off`."""
        ph = np.radians(np.atleast_1d(np.asarray(phis, float)))
        rad = np.cos(ph)[:, None] * o + np.sin(ph)[:, None] * f
        if s >= 0:
            p = S + a * s * k + R0 * rad
        else:                                                # (-0.094 is the top of the round, whatever the arm's thickness)
            th = min(-s / 0.094, 1.0) * np.pi / 2
            p = S + R0 * (np.cos(th) * rad - np.sin(th) * a)
        return M.row(p, clear + off * k)
    across = lambda span, n: np.linspace(-span, span, n)
    mids = lambda x: (x[:-1] + x[1:]) / 2

    def crown(name, stuff, moves, s0, off0, phis, high, low, lean=0.25):
        """A wall standing straight up on the piece, with teeth along its top like a castle's: every
        other stretch `high` metres tall, the others `low`; it leans out by `lean` of its height."""
        base = row(s0, phis, off0)
        ph = np.radians(phis); rad = np.cos(ph)[:, None] * o + np.sin(ph)[:, None] * f
        tris = []
        for i in range(len(phis) - 1):
            h = (high if i % 2 == 0 else low) * k
            t = row(s0, phis[i:i + 2], off0)
            for c, b in zip(t, (i, i + 1)):
                M.stand(c, base[b], [rad[b][0] * lean * h, h, rad[b][2] * lean * h])
            tris += [(base[i], t[0], base[i + 1]), (base[i + 1], t[0], t[1])]
        M.part(name, stuff, moves, tris)
    if kind == 'plates':
        steel, dark = (0x8d9299, 0.5, 0.5), (0x767b83, 0.5, 0.5)
        n = 8
        r1, r2, r3 = row(-0.062, across(150, n), 0.016), row(-0.022, across(122, n), 0.021), row(0.024, across(108, n), 0.028)
        M.part('cap', steel, collar, M.fan(row(-9, [0], 0.016), r1) + M.band(r1, r2) + M.band(r2, r3))
        for i, (s0, s1, span, o0, o1) in enumerate(((0.008, 0.062, 104, 0.006, 0.023), (0.048, 0.100, 100, 0.005, 0.020), (0.086, 0.136, 96, 0.004, 0.017))):
            M.part(f'plate{i + 1}', dark if i % 2 == 0 else steel, upper, M.band(row(s0, across(span, n), o0), row(s1, across(span, n), o1)))
    elif kind == 'battlements':
        slate, wall = (0x3a4152, 0.4, 0.55), (0x4d566b, 0.4, 0.55)
        n = 8                                                # (seven stretches: four teeth, the two end ones included)
        r1, r2 = row(-0.064, across(150, n), 0.020), row(-0.016, across(122, n), 0.026)
        M.part('cap', slate, collar, M.fan(row(-9, [0], 0.020), r1) + M.band(r1, r2))
        crown('teeth1', wall, collar, -0.050, 0.022, across(132, n), 0.044, 0.020)
        t1, t2, t3 = row(-0.024, across(114, n), 0.010), row(0.014, across(114, n), 0.034), row(0.074, across(110, n), 0.040)
        M.part('tier', slate, upper, M.band(t1, t2) + M.band(t2, t3))
        crown('teeth2', wall, upper, 0.012, 0.034, across(114, n), 0.040, 0.018)
        M.part('plate', wall, upper, M.band(row(0.054, across(100, n), 0.006), row(0.120, across(100, n), 0.024)))
    elif kind == 'leaves':
        leaf, leaf2 = (0x5a3d2b, 0.0, 0.85), (0x6e4c35, 0.0, 0.85)
        M.part('cap', leaf2, collar, M.fan(row(-9, [0], 0.010), row(-0.060, across(150, 7), 0.010)))
        for i, (s0, s1, s2, span, m, o0, o1, o2, moves) in enumerate(((-0.066, -0.016, 0.034, 122, 5, 0.012, 0.019, 0.025, collar),
                                                                      (-0.032, 0.040, 0.086, 98, 4, 0.006, 0.015, 0.021, upper),
                                                                      (0.026, 0.088, 0.134, 106, 5, 0.005, 0.013, 0.017, upper))):
            x = across(span, m + 1)
            top, mid, tip = row(s0, x, o0), row(s1, x, o1), row(s2, mids(x), o2)
            M.part(f'leaves{i + 1}', leaf if i % 2 == 0 else leaf2, moves, M.band(top, mid) + M.points(mid, tip))
    return finish(body, lay, M, clear)


def mantle(body, kind, clear):
    Sl, Sr = body.at('upperarm_l'), body.at('upperarm_r')
    El, Er = body.at('lowerarm_l'), body.at('lowerarm_r')
    if Sl[0] < Sr[0]:
        Sl, Sr, El, Er = Sr, Sl, Er, El                      # (l is the side of +x here, whatever the joints are called)
    k = float(np.clip(body.tall / 1.78, 0.85, 1.1))          # the numbers below are for a figure 1.78 m tall
    half = (Sl[0] - Sr[0]) / 2
    C = (Sl + Sr) / 2 + [0, -0.10 * k, 0.012 * k]            # the drawing's middle: inside the chest
    ax, ay, az = half + 0.12 * k, 0.20 * k, 0.15 * k
    lay = Lay(body, [Sr + (Er - Sr) * 0.6, Sr, Sl, Sl + (El - Sl) * 0.6], 0.24 * k)
    M = Shape()

    def row(beta, psis, off):
        """A row of corners drawn on a rounded shape over the shoulders: beta degrees down from straight
        up, at angles psis round the neck (0 the wearer's left, 90 the front), standing off by `off`."""
        b = np.radians(np.broadcast_to(np.asarray(beta, float), np.shape(psis))); p = np.radians(np.asarray(psis, float))
        return M.row(C + np.stack([ax * np.sin(b) * np.cos(p), ay * np.cos(b), az * np.sin(b) * np.sin(p)], 1), clear + off * k)
    c2 = lambda psi: np.cos(np.radians(psi)) ** 2             # 1 over a shoulder, 0 in front and behind
    vee = lambda psi, at, wide: np.clip(1 - np.abs((np.asarray(psi) - at + 180) % 360 - 180) / wide, 0, 1)
    ring = lambda n, turn=0.0: np.arange(n + 1) * 360.0 / n + turn       # all the way round: the last corner on the first
    if kind == 'feathers':
        pale, grey = (0xdcd7c8, 0.0, 0.8), (0xb9b4a4, 0.0, 0.8)
        n = 18
        for name, stuff, turn, b0, b1, b2, o0, o1, o2 in (('lower', grey, 360.0 / n / 2, 42, 60, lambda p: 76 + 8 * c2(p), 0.004, 0.012, 0.018),
                                                           ('upper', pale, 0.0, 25, 43, lambda p: 57 + 5 * c2(p), 0.014, 0.022, 0.027)):
            x = ring(n, turn); xm = (x[:-1] + x[1:]) / 2
            top, mid, tip = row(b0, x, o0), row(b1, x, o1), row(b2(xm), xm, o2)
            M.part(name, stuff, None, M.band(top, mid) + M.points(mid, tip))
    elif kind == 'mantle':
        cloth = (0x4b2a7a, 0.0, 0.9)
        n = 20
        x = ring(n)
        hem = 70 + 16 * c2(x) + 16 * vee(x, 90, 30) + 9 * vee(x, 270, 30)
        r1, r2, r3 = row(24, x, 0.010), row(48, x, 0.014), row(hem, x, 0.020)
        M.part('mantle', cloth, None, M.band(r1, r2) + M.band(r2, r3))
        # a horn standing on each shoulder, like a crescent's: a flat blade seen from the front and from
        # behind, its foot along the shoulder's top and its point up over the shoulder's outer end
        horn = []
        for psi, out in ((0.0, 1.0), (180.0, -1.0)):
            foot = row([36.0, 58.0], [psi, psi], 0.016)
            tip = row([58.0], [psi], 0.016)[0]
            M.stand(tip, foot[1], [out * 0.022 * k, 0.085 * k, 0])
            horn.append((foot[0], foot[1], tip))
        M.part('horns', (0xc9a24a, 0.5, 0.45), None, horn)
    return finish(body, lay, M, clear)


def build(g, kind, clear=None, side='l'):
    """The piece's parts round this character: [(name, colour, metal, rough, corners, triangles)], and
    for each part its corners' joints and weights ((n, 4) each; the weights add up to 1)."""
    assert kind in KINDS, 'kinds: ' + ', '.join(KINDS)
    clear = 0.006 if clear is None else clear
    body = Body(g)
    return guard(body, kind, side, clear) if KINDS[kind] == 'guard' else mantle(body, kind, clear)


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
        sys.exit('usage: shoulder.py <character.glb> <piece.json> --kind ' + '|'.join(KINDS) + ' [--clear 0.006]')
    src, dst = args[:2]
    kind = opt['kind']
    clear = float(opt['clear']) if 'clear' in opt else None
    parts, _ = build(Glb(src), kind, clear)
    out = {'shoulder': {'kind': kind, 'clear': clear, 'on': 'one shoulder (the left)' if KINDS[kind] == 'guard' else 'both shoulders'}, 'parts': []}
    for name, colour, metal, rough, P, tris in parts:
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        assert (np.linalg.norm(fn, axis=1) > 1e-10).all(), f'{name}: a face with no area'
        out['parts'].append({'name': name, 'color': colour, 'metal': metal, 'rough': rough, 'map': None,
                             'pos': np.round(P, 5).reshape(-1).tolist(), 'nor': np.round(normals(P, tris), 4).reshape(-1).tolist(),
                             'uv': None, 'idx': tris.reshape(-1).tolist()})
    json.dump(out, open(dst, 'w'))
    allp = np.concatenate([p[4] for p in parts])
    print(f'{kind}: {len(parts)} parts, {sum(len(p[5]) for p in parts)} triangles, on {out["shoulder"]["on"]}')
    print(f'  {np.ptp(allp[:, 0]) * 100:.0f} cm wide, {np.ptp(allp[:, 2]) * 100:.0f} deep, from y {allp[:, 1].min():.3f} to {allp[:, 1].max():.3f}')
    print('wrote', dst)
