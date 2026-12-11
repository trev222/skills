"""The kit the units are built with: plain arrays, no 3D program. A unit's script does `from kit import ...` and is run
through ./py, which puts this folder on the path: `py build.py <out.glb>` (examples/ has whole ones).

Everything is in metres, +y up, the figure faces +z, its left is +x.

  define   a material of your own (a "part class")
  Body     a sculpted base body, re-posed (a_pose), with its skin weights
  Surf     a set of triangles to measure against (where does the body's surface lie along this line?)
  Band     a strip of armour fitted round a line through the body: rays find the skin, the strip
           stands a clearance off it, and concave places are bridged so it reads as a plate
  shapes   box, hull, cyl, rod, strut, lathe, sphere, tube, bar, grid, patch; place, mirror, join; cape
  Unit     collects pieces (triangles + skin + a part class each) and writes the glb

A piece's PART CLASS names what it is made of (cloth, armour, glow ...). In the plain file each
class is a flat colour, which is what the painter is shown; after painting, the same colours say what
glows and how much each part shines (key.json, which Unit.save writes for repaint-3d's finish.py).
"""
import io
import json
import math
import os
import re

import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull

import gltf

HERE = os.path.dirname(os.path.abspath(__file__))
# where the base bodies are: in this skill; more of them (CC0, six builds) are in Quaternius's "Universal Base Characters"
BODIES = [p for p in (os.environ.get('UNIT_BODIES', ''), os.path.join(HERE, '..', 'assets', 'bases')) if p]

# part classes: name -> (colour shown to the painter, linear 0..1; roughness; metalness; glow: how strongly it is lit, 0 = not a light;
#                        wear: bright bare metal drawn along its sharp edges, this wide in metres; shade: how much of its paint's brightness it keeps)
# These are only to start from. A unit's script adds its own with define(), or changes one by defining its name again.
# Bare metal is kept rough and half metallic: polished, it throws white spots into a game's bloom wherever it faces the sun,
# and at full metalness painted steel and rust go dark and brown.
CLASSES = {}


def define(name, colour, rough=0.8, metal=0.0, glow=0.0, wear=0.0, shade=1.0):
    """A part class. colour: three numbers 0..1 in linear light, or 'rrggbb' as a picture has it. Make classes that touch each other
    plainly different to the eye (the painter tells them apart by it) and near the tone they will be painted: a painter keeps to the tone it is shown."""
    if isinstance(colour, str):
        h = colour.lstrip('#')
        colour = tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    CLASSES[name] = (tuple(float(c) for c in colour), rough, metal, glow, wear, shade)


define('cloth', (0.33, 0.35, 0.30), 0.95)
define('cloth2', (0.21, 0.22, 0.22), 1.00)                    # (a scarf, a hood, a cloak: cloth of another kind)
define('lining', (0.10, 0.105, 0.09), 1.00, shade=0.55)       # (the inside of a hood: the cloth again, in its own shadow)
define('armour', (0.56, 0.59, 0.56), 0.64, 0.06)              # (painted plate: barely metallic, or the paint goes dark)
define('webbing', (0.44, 0.45, 0.31), 0.90)                   # (straps, belts, pouches)
define('dark', (0.13, 0.13, 0.14), 0.75, 0.05)                # (rubber, gloves, boots, seals)
define('gunmetal', (0.36, 0.38, 0.41), 0.60, 0.55)
define('steel', (0.76, 0.78, 0.80), 0.60, 0.45)               # (bare bright metal)
define('frame', (0.50, 0.51, 0.52), 0.58, 0.35)               # (a machine's painted steel)
define('joint', (0.17, 0.17, 0.18), 0.62, 0.35)
define('cable', (0.10, 0.10, 0.11), 0.80, 0.10)
define('void', (0.05, 0.05, 0.06), 0.85, 0.30)                # (what is deep inside)
define('marking', (0.80, 0.79, 0.72), 0.80)                   # (bands and panels in another colour. Not white: white is the sheet's background)
define('glow', (0.30, 0.92, 1.00), 0.30, 0.0, 0.8)            # (the army's light. Give each army its own: define('glow', 'ff9d40', 0.35, 0, 1))
define('lamp', (1.00, 0.95, 0.80), 0.30, 0.0, 1.0)            # (a white lamp)


def swatches():
    """Each part class's colour as the plain file's picture has it, 0..255. No two alike: classes of one colour are told apart by a step or two,
    which no painter sees and finish.py needs (it finds a part's class again by its colour, the nearest within 8)."""
    out = []
    for c, *_ in CLASSES.values():
        base = np.array([round(255 * (min(max(v, 0), 1) ** (1 / 2.2))) for v in c], int)
        best = base
        for d in sorted(np.ndindex(9, 9, 9), key=lambda d: sum(abs(x - 4) for x in d)):
            q = np.clip(base + (np.array(d) - 4) * 3, 0, 255)
            if all(np.abs(q - o).max() >= 3 for o in out):
                best = q
                break
        out.append(best)
    return out


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-12)


def V3(*a):
    return np.array(a, float)


# ---------------------------------------------------------------- shapes: each returns (corners, faces)
def orient(V, F, ref=None):
    """Every face turned to look away from `ref` (the middle of the shape unless given)."""
    V = np.asarray(V, float)
    ref = V.mean(0) if ref is None else np.asarray(ref, float)
    out = []
    for f in F:
        p = V[list(f)]
        n = np.zeros(3)
        for k in range(len(f)):                               # (Newell: also right for a face that is not flat)
            a, b = p[k], p[(k + 1) % len(f)]
            n += np.cross(a, b)
        out.append(tuple(f) if n @ (p.mean(0) - ref) >= 0 else tuple(reversed(f)))
    return V, out


def hull(points):
    """The convex solid round a set of points."""
    P = np.asarray(points, float)
    h = ConvexHull(P)
    used = np.unique(h.simplices)
    remap = -np.ones(len(P), int)
    remap[used] = np.arange(len(used))
    return orient(P[used], [tuple(remap[s]) for s in h.simplices])


def box(w, h, d, bevel=0.0, taper=(1.0, 1.0)):
    """A box centred on the origin, its edges cut by `bevel`; taper = (x, z) scale of its top."""
    a, b, c = w / 2, h / 2, d / 2
    bevel = min(bevel, a * 0.49, b * 0.49, c * 0.49)
    pts = []
    for sx in (1, -1):
        for sy in (1, -1):
            for sz in (1, -1):
                if bevel <= 0:
                    pts.append((sx * a, sy * b, sz * c))
                else:
                    pts += [(sx * a, sy * (b - bevel), sz * (c - bevel)), (sx * (a - bevel), sy * b, sz * (c - bevel)),
                            (sx * (a - bevel), sy * (b - bevel), sz * c)]
    P = np.array(pts, float)
    if taper != (1.0, 1.0):
        k = (P[:, 1] + b) / (2 * b)
        P[:, 0] *= 1 + (taper[0] - 1) * k
        P[:, 2] *= 1 + (taper[1] - 1) * k
    return hull(P)


def grid(P, wrap=False, cap=(False, False), ref=None):
    """Faces over a rows x cols sheet of corners. wrap joins the last column to the first; cap closes
    the first / last row with a fan (for a tube's ends)."""
    P = np.asarray(P, float)
    rows, cols = P.shape[:2]
    V = P.reshape(-1, 3)
    F = []
    for i in range(rows - 1):
        for k in range(cols if wrap else cols - 1):
            a, b = i * cols + k, i * cols + (k + 1) % cols
            F.append((a, b, b + cols, a + cols))
    V = list(V)
    for end, row in ((0, 0), (1, rows - 1)):
        if cap[end]:
            V.append(P[row].mean(0))
            c = len(V) - 1
            for k in range(cols if wrap else cols - 1):
                F.append((row * cols + k, row * cols + (k + 1) % cols, c))
    return orient(np.array(V), F, ref)


def cyl(r0, r1, h, seg=10, caps=True):
    """Along +y, centred: radius r0 at the bottom, r1 at the top."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    ring = np.stack([np.cos(a), np.zeros(seg), np.sin(a)], 1)
    P = np.stack([ring * r0 + [0, -h / 2, 0], ring * r1 + [0, h / 2, 0]])
    return grid(P, wrap=True, cap=(caps, caps))


def lathe(profile, seg=12, caps=(True, True)):
    """A turned shape about +y: profile = [(radius, y), ...] from the bottom up."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    P = np.array([[(r * math.cos(t), y, r * math.sin(t)) for t in a] for r, y in profile])
    return grid(P, wrap=True, cap=caps)


def sphere(r, seg=12, rows=8, scale=(1, 1, 1)):
    P = []
    for i in range(1, rows):
        ph = math.pi * i / rows
        P.append([(r * math.sin(ph) * math.cos(t), r * math.cos(ph), r * math.sin(ph) * math.sin(t))
                  for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
    V, F = grid(np.array(P), wrap=True, cap=(True, True))
    V[len(P) * seg] = (0, r, 0)
    V[len(P) * seg + 1] = (0, -r, 0)
    return orient(V * np.array(scale, float), F)


def tube(points, r, seg=6, caps=True):
    """A round pipe through the given points."""
    pts = np.asarray(points, float)
    rings = []
    prev = None
    for i, p in enumerate(pts):
        t = unit(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        if prev is None:
            u = np.cross(t, [0, 1, 0])
            if np.linalg.norm(u) < 0.2:
                u = np.cross(t, [1, 0, 0])
        else:
            u = prev - t * (prev @ t)
        u = unit(u)
        prev = u
        v = np.cross(t, u)
        rr = r[i] if np.ndim(r) else r
        rings.append([p + rr * (math.cos(a) * u + math.sin(a) * v) for a in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
    return grid(np.array(rings), wrap=True, cap=(caps, caps), ref=None) if len(pts) == 2 else _tube_faces(np.array(rings), caps)


def _tube_faces(P, caps):
    """A bent pipe is not star-shaped, so its faces are wound ring by ring instead of from one middle."""
    rows, cols = P.shape[:2]
    V = list(P.reshape(-1, 3))
    F = []
    for i in range(rows - 1):
        mid = (P[i].mean(0) + P[i + 1].mean(0)) / 2
        for k in range(cols):
            a, b = i * cols + k, i * cols + (k + 1) % cols
            f = (a, b, b + cols, a + cols)
            p = np.array([V[x] for x in f])
            n = np.cross(p[1] - p[0], p[2] - p[0])
            F.append(f if n @ (p.mean(0) - mid) >= 0 else tuple(reversed(f)))
    if caps:
        for row, sign in ((0, -1), (rows - 1, 1)):
            V.append(P[row].mean(0))
            c = len(V) - 1
            out = (P[row].mean(0) - P[row - sign if 0 < row else 1].mean(0)) if row else (P[0].mean(0) - P[1].mean(0))
            for k in range(cols):
                f = (row * cols + k, row * cols + (k + 1) % cols, c)
                p = np.array([V[x] for x in f])
                n = np.cross(p[1] - p[0], p[2] - p[0])
                F.append(f if n @ out >= 0 else tuple(reversed(f)))
    return np.array(V), F


def patch(P, N, thick, ref, inner=False, rim=True):
    """A plate over a rows x cols sheet of corners P: its outer face and a rim turned in along every
    edge, `thick` deep (N: each corner's outward direction). Faces look away from `ref`.
    inner=True closes it with an inner face too, looking back towards `ref`: for cloth that stands
    off the body (a cloak, a mantle), whose inside is seen. Without it the game, which draws only
    the front of each face, shows nothing there but the rims. rim=False leaves the rim out: for a
    thin strip of cloth, two faces a hair apart (not at the same place: the painting tools draw both
    sides of every face, and two at one depth fight)."""
    P = np.asarray(P, float)
    N = np.asarray(N, float)
    rows, cols = P.shape[:2]
    n = rows * cols
    V = np.concatenate([P.reshape(-1, 3), (P - N * thick).reshape(-1, 3)])
    F = []
    for i in range(rows - 1):
        for k in range(cols - 1):
            a = i * cols + k
            F.append((a, a + 1, a + 1 + cols, a + cols))
    for i in ((0, rows - 1) if rim else ()):
        for k in range(cols - 1):
            a = i * cols + k
            F.append((a, a + 1, a + 1 + n, a + n))
    for k in ((0, cols - 1) if rim else ()):
        for i in range(rows - 1):
            a = i * cols + k
            F.append((a, a + cols, a + cols + n, a + n))
    V, F = orient(V, F, ref)
    if inner:
        Fi = [(a + n, a + 1 + n, a + 1 + cols + n, a + cols + n) for i in range(rows - 1) for k in range(cols - 1) for a in [i * cols + k]]
        F += [tuple(reversed(f)) for f in orient(V, Fi, ref)[1]]
    return V, F


# ---------------------------------------------------------------- torn cloth: a scrim cloak and its strips
def torn(P, depth, rng, sides=0.0):
    """The last rows of a sheet of corners (rows x cols x 3) torn into tongues: every other column a
    tongue, its length drawn from clusters of long and short (not an even zigzag); the columns
    between are the notches. sides: the side edges torn too, row by row."""
    P = P.copy()
    n = P.shape[1]
    raw = rng.random(n + 4)
    cluster = np.convolve(raw, np.ones(5) / 5, 'valid')
    L = depth * (0.08 + 0.92 * np.clip(0.6 * (cluster - 0.3) / 0.4 + 0.4 * rng.random(n), 0, 1) ** 1.7)
    L[0::2] *= 0.15 + 0.25 * rng.random(len(L[0::2]))
    P[-1, :, 1] -= L
    P[-2, :, 1] -= np.maximum(L, np.roll(L, 1)) * 0.30                  # (a long tongue starts a little higher)
    if sides:
        for k, k2 in ((0, 1), (-1, -2)):
            f = sides * (0.2 + 0.8 * rng.random(P.shape[0])) * (np.arange(P.shape[0]) % 2)
            P[:, k] += (P[:, k2] - P[:, k]) * f[:, None]
    return P


def sheet_at(G, r, c):
    """A point of the sheet G (rows x cols x 3) at fractional row r and column c; below its last row
    the sheet runs on as it ran there."""
    rows, cols = G.shape[:2]
    c = min(max(c, 0.0), cols - 1.0)
    c0 = min(int(c), cols - 2)
    fc = c - c0
    line = lambda i: G[i, c0] * (1 - fc) + G[i, c0 + 1] * fc
    if r >= rows - 1:
        return line(rows - 1) + (line(rows - 1) - line(rows - 2)) * (r - (rows - 1))
    r0 = int(r)
    return line(r0) * (1 - (r - r0)) + line(r0 + 1) * (r - r0)


def strips(G, D, rows_at, count, length, width, out, row_m, rng):
    """Loose torn strips hanging down over the sheet G (its outward directions D): a tier at each of
    rows_at (ragged, not in a line), `count` a tier, each `length` (m, a range) long and `width` wide,
    tapering to a torn point, `out` off the sheet (row_m: metres a row). Each strip comes as
    (corners 4x2x3, outward directions, (row, column) of each corner on the sheet, for its skin)."""
    shapes = []
    cols = G.shape[1]
    for tier, r0 in enumerate(rows_at):
        cs = np.linspace(0.4, cols - 1.4, count) + rng.uniform(-0.45, 0.45, count) * (cols - 1) / count
        for c in cs:
            Ls = rng.uniform(*length) * (0.8 + 0.4 * tier / max(len(rows_at) - 1, 1))
            w = rng.uniform(*width)
            rs = r0 + rng.uniform(-0.7, 0.7) + np.linspace(0, Ls / row_m, 4)
            Q, N, RC = [], [], []
            for j, r in enumerate(rs):
                p = sheet_at(G, r, c)
                side = sheet_at(G, r, c + 0.5) - sheet_at(G, r, c - 0.5)
                side = side / max(np.linalg.norm(side), 1e-9)
                nrm = sheet_at(D, min(r, D.shape[0] - 1), c)
                nrm = nrm / max(np.linalg.norm(nrm), 1e-9)
                half = w / 2 * (1 - 0.72 * j / 3)
                tip = 0.012 * (j == 3) * rng.uniform(-1, 1)                # (its end torn off at a slant)
                lift = out * (1 + 0.6 * j / 3)                              # (hanging a little away, lower down)
                Q.append([p - side * half + nrm * lift + V3(0, 1, 0) * tip, p + side * half + nrm * lift - V3(0, 1, 0) * tip])
                N.append([nrm, nrm])
                RC.append([(r, c), (r, c)])
            shapes.append((np.array(Q), np.array(N), np.array(RC)))
    return shapes


def cape(u, band, clear, cls, rng, hem, sides, tiers, count, length, width, out, row_m,
         anchor='spine_03', chains=7, links=6, name='scrim_cloak', strip_rim=True):
    """A torn cloak down the back on joints of its own, so the game can let it swing:
    `chains` chains down it (its two edges, its middle, and between), each a fixed top joint and
    links-1 below, children of `anchor`, named cape_<chain>_<link> (chain 0 on the side of -x). They
    come after the body's own joints, so every clip still fits. Each corner of the cloak, and of the
    strips on it, goes with the four joints round its place on the cloak; below the last row, the last.
    band: the Band it hangs on; clear: its clearance; hem/sides: how it is torn (torn()); tiers,
    count, length, width, out: its loose strips (strips()); strip_rim=False: each strip two faces
    back to back and no edge (less than half the triangles)."""
    G = band.points(clear)
    CR, CC = G.shape[:2]
    chain_c = np.linspace(0, CC - 1, chains)
    link_r = np.linspace(0, CR - 1, links)
    mid_sheet = G - band.D * 0.005
    order = np.argsort([sheet_at(mid_sheet, 0, c)[0] for c in chain_c])
    names = [[f'cape_{i}_{k}' for k in range(links)] for i in range(chains)]
    u.add_joints([(names[i][k], anchor, sheet_at(mid_sheet, link_r[k], chain_c[order[i]])) for i in range(chains) for k in range(links)])
    jid = np.array([[u.skel.idx[names[list(order).index(ci)][k]] for k in range(links)] for ci in range(chains)])

    def skin(RC):
        r = np.clip(RC[:, 0], 0, CR - 1)
        c = np.clip(RC[:, 1], 0, CC - 1)
        W = np.zeros((len(RC), len(u.skel.names)))
        i = np.clip(np.searchsorted(chain_c, c, side='right') - 1, 0, chains - 2)
        k = np.clip(np.searchsorted(link_r, r, side='right') - 1, 0, links - 2)
        fc = (c - chain_c[i]) / (chain_c[i + 1] - chain_c[i])
        fr = (r - link_r[k]) / (link_r[k + 1] - link_r[k])
        for di, wc in ((0, 1 - fc), (1, fc)):
            for dk, wr in ((0, 1 - fr), (1, fr)):
                np.add.at(W, (np.arange(len(RC)), jid[i + di, k + dk]), wc * wr)
        return W

    P = torn(G, hem, rng, sides=sides)
    sh = patch(P, band.D, 0.010, band.C.mean(0), inner=True)
    rc = np.array([(i, k) for i in range(CR) for k in range(CC)], float)
    u.add(sh, cls, skin(np.concatenate([rc, rc])), smooth=70, name=name)
    for Q, N, RC in strips(G, band.D, tiers, count, length, width, out, row_m, rng):
        sh = patch(Q, N, 0.003, band.C.mean(0), inner=True, rim=strip_rim)
        rcq = RC.reshape(-1, 2)
        u.add(sh, cls, skin(np.concatenate([rcq, rcq])), smooth=70, name=name + '_strip')
    u.extras['cape'] = {'anchor': anchor, 'chains': names,
                        'legs': [['thigh_l', 'calf_l', 'foot_l'], ['thigh_r', 'calf_r', 'foot_r']]}
    return names


def bar(points, w, d, out_ref, seg_up=None):
    """A flat bar (w across, d deep) through the points, its broad face turned away from `out_ref`
    (a point inside the frame it belongs to): riveted strap steel, a rib, a brace."""
    pts = np.asarray(points, float)
    rings = []
    for i, p in enumerate(pts):
        t = unit(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)])
        o = (p - np.asarray(out_ref, float)) if seg_up is None else np.asarray(seg_up, float)
        o = unit(o - t * (o @ t))
        s = np.cross(t, o)
        rings.append([p + s * w / 2 + o * d / 2, p - s * w / 2 + o * d / 2, p - s * w / 2 - o * d / 2, p + s * w / 2 - o * d / 2])
    return _tube_faces(np.array(rings), True)


def frame(a, b, up=(0, 0, 1)):
    """3x3 whose +y runs from a to b and whose +z leans towards `up`."""
    y = unit(np.asarray(b, float) - np.asarray(a, float))
    z = np.asarray(up, float) - y * (np.asarray(up, float) @ y)
    if np.linalg.norm(z) < 1e-6:
        z = np.cross(y, [1, 0, 0])
    z = unit(z)
    return np.stack([np.cross(y, z), y, z], 1)


def place(shape, pos=(0, 0, 0), rot=None, scale=None):
    """Move a shape: rot is a 3x3, or (rx, ry, rz) in degrees applied x then y then z."""
    V, F = shape
    V = np.array(V, float)
    if scale is not None:
        V = V * np.asarray(scale, float)
    if rot is not None:
        R = np.asarray(rot, float)
        if R.shape != (3, 3):
            R = (gltf.axis_rot((0, 0, 1), R[2]) @ gltf.axis_rot((0, 1, 0), R[1]) @ gltf.axis_rot((1, 0, 0), R[0]))[:3, :3]
        V = V @ R.T
    return V + np.asarray(pos, float), F


def strut(a, b, w, d, bevel=0.0, up=(0, 0, 1), taper=(1.0, 1.0)):
    """A beam from a to b: w across, d along `up`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return place(box(w, np.linalg.norm(b - a), d, bevel, taper), (a + b) / 2, frame(a, b, up))


def rod(a, b, r, seg=6, r1=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return place(cyl(r, r if r1 is None else r1, np.linalg.norm(b - a), seg), (a + b) / 2, frame(a, b))


def mirror(shape):
    """The same shape on the other side of the body."""
    V, F = shape
    V = np.array(V, float)
    V[:, 0] *= -1
    return V, [tuple(reversed(f)) for f in F]


def join(*shapes):
    V, F, n = [], [], 0
    for sv, sf in shapes:
        V.append(np.asarray(sv, float))
        F += [tuple(i + n for i in f) for f in sf]
        n += len(sv)
    return np.concatenate(V), F


# ---------------------------------------------------------------- measuring the body
class Surf:
    """Triangles to measure against."""

    def __init__(self, V, T):
        self.A = V[T[:, 0]]
        self.E1 = V[T[:, 1]] - self.A
        self.E2 = V[T[:, 2]] - self.A

    def first_hit(self, o, d):
        """How far along the line from o in direction d the surface first lies (either side of it)."""
        p = np.cross(d, self.E2)
        det = (self.E1 * p).sum(1)
        ok = np.abs(det) > 1e-12
        inv = 1 / np.where(ok, det, 1)
        s = o - self.A
        u = (s * p).sum(1) * inv
        q = np.cross(s, self.E1)
        v = (q @ d) * inv
        t = (self.E2 * q).sum(1) * inv
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-6)
        return t[hit].min() if hit.any() else math.inf

    def radius(self, c, d, far=0.45):
        """How far out from c, in direction d, the surface's outermost skin lies (nan: none that way)."""
        t = self.first_hit(c + d * far, -d)
        return far - t if math.isfinite(t) and t < far else math.nan

    def out(self, c, d, clear=0.0, far=0.45):
        """The point `clear` beyond the outermost skin from c along d."""
        r = self.radius(np.asarray(c, float), unit(d), far)
        assert not math.isnan(r), f'nothing of the body lies {d} of {c}'
        return np.asarray(c, float) + unit(d) * (r + clear)


def _hull_radii(R, A, arc):
    """Radii pushed out to the convex outline of one ring (never inward)."""
    pts = np.stack([R * np.cos(A), R * np.sin(A)], 1)
    if arc:
        pts = np.concatenate([pts, [[0, 0]]])
    try:
        h = ConvexHull(pts)
    except Exception:
        return R
    out = R.copy()
    for k, a in enumerate(A):
        d = np.array([math.cos(a), math.sin(a)])
        nd = h.equations[:, :2] @ d
        ok = nd > 1e-9
        if ok.any():
            out[k] = max(R[k], (-h.equations[ok, 2] / nd[ok]).min())
    return out


class Band:
    """A strip fitted round the line A -> B.

    ts     where along the line each row sits (0 at A, 1 at B; outside 0..1 runs on past the ends)
    half   half the strip's width in degrees about `ref`, one number or one a row; 180 is a full ring
    ref    the direction the middle of the strip faces
    The strip's corners are found by rays: each is sent in from outside towards the line and stops
    at the body. plate=True then pushes each row out to its convex outline, so the strip bridges the
    body's hollows as a plate does instead of following them as cloth does.
    """

    def __init__(self, surf, A, B, ts, half, ref, cols=12, plate=True, even=1, far=0.45):
        A, B = np.asarray(A, float), np.asarray(B, float)
        self.axis = unit(B - A)
        ref = np.asarray(ref, float)
        self.u = unit(ref - self.axis * (ref @ self.axis))
        self.v = np.cross(self.axis, self.u)
        self.ts = np.asarray(ts, float)
        rows = len(self.ts)
        halves = np.full(rows, half, float) if np.ndim(half) == 0 else np.asarray(half, float)
        self.full = bool((halves >= 180).all())
        self.C = A[None, :] + (B - A)[None, :] * self.ts[:, None]
        self.ang = np.zeros((rows, cols))
        for i in range(rows):
            self.ang[i] = (np.linspace(-math.pi, math.pi, cols, endpoint=False) if self.full
                           else np.radians(np.linspace(-halves[i], halves[i], cols)))
        self.D = np.cos(self.ang)[..., None] * self.u + np.sin(self.ang)[..., None] * self.v
        R = np.array([[surf.radius(self.C[i], self.D[i, k], far) for k in range(cols)] for i in range(rows)])
        for i in range(rows):                                 # a ray that met nothing takes its neighbours' distance
            bad = np.isnan(R[i])
            if bad.all():
                continue
            if bad.any():
                R[i, bad] = np.interp(np.nonzero(bad)[0], np.nonzero(~bad)[0], R[i, ~bad])
        empty = np.isnan(R).all(1)
        assert not empty.all(), 'the strip met nothing of the body'
        for i in np.nonzero(empty)[0]:
            near = min(np.nonzero(~empty)[0], key=lambda k: abs(k - i))
            R[i] = R[near]
        if plate:
            for i in range(rows):
                R[i] = _hull_radii(R[i], self.ang[i], not self.full)
        for _ in range(even):                                 # evened along the line too, never inward
            R2 = R.copy()
            R2[1:-1] = np.maximum(R[1:-1], (R[:-2] + R[2:]) / 2)
            R = R2
        self.R = R

    def points(self, clear):
        rows, cols = self.R.shape
        if callable(clear):
            clear = np.array([[clear(i / max(rows - 1, 1), k / max(cols - 1, 1)) for k in range(cols)] for i in range(rows)])
        return self.C[:, None, :] + self.D * (self.R + clear)[..., None]

    def shape(self, clear, thick=0.012):
        """The strip as a shape: its outer face and a rim turned in towards the body along every open edge."""
        P = self.points(clear)
        rows, cols = P.shape[:2]
        inner = P - self.D * thick
        V = np.concatenate([P.reshape(-1, 3), inner.reshape(-1, 3)])
        n = rows * cols
        F = []
        rng = range(cols if self.full else cols - 1)
        for i in range(rows - 1):
            for k in rng:
                a, b = i * cols + k, i * cols + (k + 1) % cols
                F.append((a, b, b + cols, a + cols))
        for i in (0, rows - 1):                               # the rim along the two end rows
            for k in rng:
                a, b = i * cols + k, i * cols + (k + 1) % cols
                F.append((a, b, b + n, a + n))
        if not self.full:                                     # and down the two side edges
            for k in (0, cols - 1):
                for i in range(rows - 1):
                    a, b = i * cols + k, (i + 1) * cols + k
                    F.append((a, b, b + n, a + n))
        mid = self.C.mean(0) if self.full else P.reshape(-1, 3).mean(0) - self.D.reshape(-1, 3).mean(0) * (thick + 0.02)
        return orient(V, F, mid)

    def covers(self, points, margin_t=0.0, margin_deg=0.0, reach=0.02):
        """Which points lie under the strip (inside its rows and its width, and no further out than its face)."""
        A0 = self.C[0]
        L = (self.C[-1] - A0) @ self.axis
        rel = np.asarray(points, float) - A0
        along = rel @ self.axis
        lo, hi = (0, L) if L >= 0 else (L, 0)
        m = abs(L) * margin_t
        ok = (along > lo + m) & (along < hi - m)
        rad = rel - along[:, None] * self.axis
        a = np.degrees(np.arctan2(rad @ self.v, rad @ self.u))
        if not self.full:
            half = np.degrees(np.abs(self.ang).max())
            ok &= np.abs(a) < half - margin_deg
        ok &= np.linalg.norm(rad, axis=1) < self.R.max() + reach
        return ok


# ---------------------------------------------------------------- the body
def a_pose(arm_down=70, legs_out=0.0, elbow=14, shoulders=0.0):
    """A rest pose for Body: the arms `arm_down` degrees below level and a little bent at the elbow, each leg
    `legs_out` degrees out from straight down with its foot kept flat, the shoulders let down by `shoulders` degrees. Armour is built for arms that hang, and the
    painter sees every side of them. 68: clear of the hips, for a bulky unit. 73 with legs_out 4: a lean one."""
    s, c = math.sin(math.radians(arm_down)), math.cos(math.radians(arm_down))
    pose = [('clavicle_l', (0, 0, 1), -shoulders), ('clavicle_r', (0, 0, 1), shoulders)] if shoulders else []
    pose += [('upperarm_l', (0, 0, 1), shoulders - arm_down), ('upperarm_r', (0, 0, 1), arm_down - shoulders),
            ('lowerarm_l', (s, c, 0), -elbow), ('lowerarm_r', (-s, c, 0), elbow)]
    if legs_out:
        pose += [('thigh_l', (0, 0, 1), legs_out), ('thigh_r', (0, 0, 1), -legs_out),
                 ('foot_l', (0, 0, 1), -legs_out), ('foot_r', (0, 0, 1), legs_out)]
    return pose


def body_file(name):
    for d in [''] + BODIES:
        for ext in ('', '.gltf', '.glb', '_FullBody.gltf'):
            p = os.path.join(d, name + ext)
            if os.path.isfile(p):
                return p
    raise SystemExit(f'no base body {name} in {BODIES} (UNIT_BODIES=<folder> adds a place to look)')


class Body:
    """A base body on its own skeleton, optionally re-posed: 'Regular_Male', 'Regular_Female', 'Superhero_Male' (assets/bases),
    or the path of a skinned gltf or glb of your own. It must be saved in its bind pose, in metres; a joint comes before its children.
    The kit's own joint names are the Unreal mannequin's (pelvis, spine_01, upperarm_l, Head ...)."""

    def __init__(self, file='Regular_Male', pose=None):
        src = gltf.Src(body_file(file))
        j = src.json
        rest = gltf.Skeleton.from_src(src)
        # the body is the biggest part; the eyes and brows are the others
        prims = [(m['name'], p) for m in j['meshes'] for p in m['primitives']]
        name, p = max(prims, key=lambda mp: j['accessors'][mp[1]['attributes']['POSITION']]['count'])
        pos = src.acc(p['attributes']['POSITION']).astype(float)
        ji = src.acc(p['attributes']['JOINTS_0']).astype(int)
        jw = src.acc(p['attributes']['WEIGHTS_0']).astype(float)
        tri = src.acc(p['indices']).reshape(-1, 3).astype(int)
        # corners that share a place are one corner (the file splits them along the picture's seams)
        _, first, weld = np.unique(np.round(pos, 5), axis=0, return_index=True, return_inverse=True)
        weld = weld.reshape(-1)
        self.V = pos[first]
        self.T = weld[tri]
        self.T = self.T[(self.T[:, 0] != self.T[:, 1]) & (self.T[:, 1] != self.T[:, 2]) & (self.T[:, 0] != self.T[:, 2])]
        nb = len(rest.names)
        W = np.zeros((len(pos), nb))
        for k in range(4):
            np.add.at(W, (np.arange(len(pos)), ji[:, k]), jw[:, k])
        self.W = W[first]
        self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-12)
        self.skel = rest
        if pose:
            self.skel, delta = rest.posed(pose)
            Vh = np.concatenate([self.V, np.ones((len(self.V), 1))], 1)
            moved = np.einsum('jab,nb->nja', delta, Vh)[..., :3]          # every corner as every joint would carry it
            self.V = (self.W[..., None] * moved).sum(1)
            self.delta = delta
        self.dom = self.W.argmax(1)
        self.keep = np.ones(len(self.T), bool)

    def bones(self, *names):
        """Joint numbers for names; a name ending in * takes every joint that starts with it."""
        out = []
        for n in names:
            out += [i for i, b in enumerate(self.skel.names) if (b.startswith(n[:-1]) if n.endswith('*') else b == n)]
        return out

    def normals(self):
        fn = np.cross(self.V[self.T[:, 1]] - self.V[self.T[:, 0]], self.V[self.T[:, 2]] - self.V[self.T[:, 0]])
        N = np.zeros_like(self.V)
        for k in range(3):
            np.add.at(N, self.T[:, k], fn)
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    def inflate(self, amounts, default=0.0):
        """Every corner moved out along its normal: by each joint's amount, shared out by its weights."""
        per = np.full(len(self.skel.names), default)
        for names, a in amounts.items():
            for i in self.bones(*names.split()):
                per[i] = a
        self.V = self.V + self.normals() * (self.W @ per)[:, None]

    def taut(self, names, rounds=10):
        """Cloth lies across hollows: corners on these joints are moved to the middle of their neighbours wherever that is further out,
        `rounds` times, which takes the muscles and clefts of a bare body out of what is to be clothes."""
        near = np.unique(np.round(self.V, 5), axis=0, return_inverse=True)[1].ravel()     # (corners split along seams move together)
        n = near.max() + 1
        E = np.unique(np.sort(np.concatenate([near[self.T[:, [a, b]]] for a, b in ((0, 1), (1, 2), (2, 0))]), 1), axis=0)
        E = E[E[:, 0] != E[:, 1]]
        share = np.zeros(n)
        np.maximum.at(share, near, self.W[:, self.bones(*names.split())].sum(1))
        P, N = np.zeros((n, 3)), np.zeros((n, 3))
        P[near] = self.V
        np.add.at(N, near, self.normals())
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        count = np.bincount(E.ravel(), minlength=n)
        for _ in range(rounds):
            mean = np.zeros((n, 3))
            np.add.at(mean, E[:, 0], P[E[:, 1]])
            np.add.at(mean, E[:, 1], P[E[:, 0]])
            d = mean / np.maximum(count, 1)[:, None] - P
            P += d * (((d * N).sum(1) > 0) * share * 0.8)[:, None]
        self.V = P[near]

    def swell(self, a, b, along, by, names):
        """Let the corners on `names` out from the line between two joints: `by` metres at each share `along` it (0 at a, 1 at b).
        For sleeves and trousers that blouse."""
        A, B = self.skel.at(a), self.skel.at(b)
        ax = B - A
        t = (self.V - A) @ ax / (ax @ ax)
        out = self.V - A - t[:, None] * ax
        share = self.W[:, self.bones(*names.split())].sum(1)
        self.V = self.V + out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9) * (np.interp(t, along, by) * share)[:, None]

    def region(self, *names):
        """The triangles that mostly belong to these joints, to measure against."""
        ids = set(self.bones(*names))
        m = np.isin(self.dom[self.T], list(ids)).sum(1) >= 2
        return Surf(self.V, self.T[m])

    def tri_mask(self, *names):
        return np.isin(self.dom[self.T], self.bones(*names)).sum(1) >= 2

    def cut(self, mask):
        """Drop triangles (what a helmet or a plate hides for good)."""
        self.keep &= ~mask

    def thinned(self, hands=0.30, rest=0.56, below=None):
        """The body itself with fewer triangles: the hands (two fifths of the base body) folded down to `hands` of what they had, the rest
        to `rest`; what is cut is left out, and so is all below the height `below` (feet, inside boots for good).
        → corners, their weights, triangles, and each triangle's joint (the one most of its corners follow), to give it a part class by."""
        T = self.T[self.keep]
        if below is not None:
            T = T[self.V[T][:, :, 1].max(1) > below]
        ids = self.bones('hand_*', 'index_*', 'middle_*', 'ring_*', 'pinky_*', 'thumb_*')
        hand = np.isin(self.dom[T], ids).sum(1) >= 2
        used = lambda tri: np.isin(np.arange(len(self.V)), tri)
        V, W, Th = decimate(self.V, T[hand], int(hand.sum() * hands), self.W, lock=used(T[~hand]))
        V, W, Tb = decimate(V, T[~hand], int((~hand).sum() * rest), W, lock=used(T[hand]))
        T = np.concatenate([Th, Tb])
        d = W.argmax(1)[T]
        return V, W, T, np.where(d[:, 1] == d[:, 2], d[:, 1], d[:, 0])

    def skin(self, points, allow=None, k=6):
        """Skin weights for loose points: those of the body's nearest corners, kept to the joints allowed."""
        P = np.asarray(points, float)
        cand = np.arange(len(self.V))
        if allow:
            ids = self.bones(*allow)
            cand = np.nonzero(np.isin(self.dom, ids))[0]
        d2 = ((P[:, None, :] - self.V[cand][None, :, :]) ** 2).sum(-1)
        near = np.argpartition(d2, min(k, d2.shape[1] - 1), axis=1)[:, :k]
        w = 1 / (np.take_along_axis(d2, near, 1) + 1e-6)
        W = (w[..., None] * self.W[cand][near]).sum(1)
        if allow:
            off = np.ones(W.shape[1], bool)
            off[ids] = False
            W[:, off] = 0
            W[W.sum(1) <= 1e-9, ids[0]] = 1                             # (nothing allowed nearby: the first joint allowed)
        return W / np.maximum(W.sum(1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- a unit being built
def decimate(V, T, target, W=None, lock=None, stiff=3.0):
    """Fewer triangles over a surface. Edges are folded to a point, cheapest first by how far the
    surface moves (the quadric error of Garland and Heckbert), until `target` triangles are left. The
    point an edge folds to is where the surface moves least (so a thin shape, a finger, keeps its
    thickness and is not whittled to a blade), and its skin weights are its two ends' own, mixed by
    how near it is to each. W: the corners' weights; folding two corners that different joints move
    costs more (by `stiff`), which leaves the rings of corners round a joint that let it bend. lock:
    corners that stay as they are (where this surface meets another). An open edge stays where it
    is, only thinned along itself. Returns (corners, weights, triangles): the corners and weights are
    V's and W's with the folded points moved, the triangles those left."""
    import heapq
    V = np.array(V, float)
    W = None if W is None else np.array(W, float)
    T = np.array(T, int)
    alive = np.ones(len(T), bool)
    vf = {}
    for fi, t in enumerate(T):
        for v in t:
            vf.setdefault(int(v), set()).add(fi)
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(N, axis=1)
    Nn = N / np.maximum(area, 1e-12)[:, None]
    pl = np.concatenate([Nn, -(Nn * V[T[:, 0]]).sum(1, keepdims=True)], 1)
    Q = np.zeros((len(V), 4, 4))
    K = pl[:, :, None] * pl[:, None, :] * area[:, None, None]
    for k in range(3):
        np.add.at(Q, T[:, k], K)
    count = {}
    for fi, t in enumerate(T):
        for k in range(3):
            e = (min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3]))
            count.setdefault(e, []).append(fi)
    rim = np.zeros(len(V), bool)                                  # corners on an open edge
    rim_edges = set()
    for (a, b), fs in count.items():
        if len(fs) == 1:
            rim[[a, b]] = True
            rim_edges.add((int(a), int(b)))
            n = np.cross(V[b] - V[a], Nn[fs[0]])                  # a wall along the open edge holds it in place
            n /= max(np.linalg.norm(n), 1e-12)
            p = np.append(n, -n @ V[a])
            Kb = np.outer(p, p) * (np.linalg.norm(V[b] - V[a]) ** 2) * 30
            Q[a] += Kb
            Q[b] += Kb
    fixed = np.zeros(len(V), bool) if lock is None else np.asarray(lock, bool).copy()
    ver = np.zeros(len(V), int)
    err = lambda q, p: float(np.append(p, 1.0) @ q @ np.append(p, 1.0))

    def near(v):
        out = set()
        for f in vf[v]:
            out.update(int(x) for x in T[f])
        out.discard(v)
        return out

    def plan(u, v):
        """Folding the edge u-v: (cost, the corner that goes, the corner that stays, where it is put), or None."""
        on_rim = (min(u, v), max(u, v)) in rim_edges
        for a, b in ((u, v), (v, u)):                             # a goes, b stays
            if fixed[a] or (rim[a] and not on_rim):
                continue
            q = Q[u] + Q[v]
            if fixed[b] or (rim[b] and not on_rim):
                spots = [V[b]]                                    # b may not move
            else:
                spots = [V[b], V[a], (V[a] + V[b]) / 2]
                try:
                    best = np.linalg.solve(q[:3, :3], -q[:3, 3])
                    if np.linalg.norm(best - (V[a] + V[b]) / 2) < 1.2 * np.linalg.norm(V[a] - V[b]):
                        spots.append(best)
                except np.linalg.LinAlgError:
                    pass
            p = min(spots, key=lambda s: err(q, s))
            c = err(q, p) + 1e-9 * float((V[u] - V[v]) @ (V[u] - V[v]))
            if W is not None:
                c *= 1 + stiff * float(np.abs(W[u] - W[v]).sum())
            return c, a, b, p
        return None

    def ok(a, b, p):
        shared = vf[a] & vf[b]
        if len(near(a) & near(b)) != len(shared):                 # (or the surface would pinch)
            return False
        for f in (vf[a] | vf[b]) - shared:
            t = T[f]
            old = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
            q = [p if x in (a, b) else V[x] for x in t]
            new = np.cross(q[1] - q[0], q[2] - q[0])
            ln = np.linalg.norm(new)
            if ln < 1e-12 or old @ new < 0.2 * ln * np.linalg.norm(old):    # (or a triangle would turn over)
                return False
        return True

    heap = []

    def push(u, v):
        pl_ = plan(u, v)
        if pl_ is not None:
            c, a, b, p = pl_
            heapq.heappush(heap, (c, a, b, ver[a], ver[b], tuple(p)))

    for (a, b) in count:
        push(int(a), int(b))
    left = int(alive.sum())
    while heap and left > target:
        c, a, b, sa, sb, p = heapq.heappop(heap)
        p = np.array(p)
        if ver[a] != sa or ver[b] != sb or a not in vf or b not in vf or not ok(a, b, p):
            continue
        if W is not None:
            d = V[b] - V[a]
            t = float(np.clip((p - V[a]) @ d / max(d @ d, 1e-18), 0, 1))
            W[b] = (1 - t) * W[a] + t * W[b]
            W[b] /= max(W[b].sum(), 1e-12)
        V[b] = p
        for f in list(vf[a]):
            if b in T[f]:
                alive[f] = False
                left -= 1
                for x in T[f]:
                    vf[int(x)].discard(f)
            else:
                T[f][T[f] == a] = b
                vf[b].add(f)
        del vf[a]
        Q[b] += Q[a]
        if rim[a]:
            sw = lambda x: b if x == a else x
            rim_edges = {(min(sw(x), sw(y)), max(sw(x), sw(y))) for x, y in rim_edges}
        ver[a] = -1
        ver[b] += 1
        ring = near(b)
        for n in ring:
            ver[n] += 1                                           # (b moved: every edge round its neighbours is costed again)
        for n in ring:
            push(b, n)
            for m in near(n):
                if m != b and m < n or m not in ring and m != b:
                    push(n, m)
    return V, W, T[alive]


def split_normals(V, T, angle):
    """A normal for every corner of every triangle: faces that meet at less than `angle` degrees share
    theirs (a smooth surface), sharper ones keep their own (an edge)."""
    _, weld = np.unique(np.round(V, 5), axis=0, return_inverse=True)
    wt = weld.reshape(-1)[T]
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    un = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    cos_t = math.cos(math.radians(angle))
    order = np.argsort(wt.reshape(-1), kind='stable')
    sorted_v = wt.reshape(-1)[order]
    starts = np.nonzero(np.r_[True, sorted_v[1:] != sorted_v[:-1], True])[0]
    out = np.zeros((len(T), 3, 3))
    for s, e in zip(starts[:-1], starts[1:]):
        c = order[s:e]
        f = c // 3
        U = un[f]
        N = ((U @ U.T) >= cos_t).astype(float) @ fn[f]
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        out[f, c % 3] = N
    return out


def hanging(pieces, stood, reach=0.10, least=4.0):
    """Boxes stood on a surface that do not sit on it: [(the piece's name, how far each base corner hangs
    above what is under it, in mm)], for those with a corner more than `least` mm in the air.
    pieces: a Unit's. stood: [(the piece's number, its base corners, the way it faces)].
    A corner sits when it is inside another piece (going out from it, the first surface met is a back);
    otherwise it hangs by how far under it the first surface is (inf: nothing under it within reach)."""
    A, B, C, own = [], [], [], []
    for i, p in enumerate(pieces):
        if len(p['T']):
            V, T = p['V'], p['T']
            A.append(V[T[:, 0]]); B.append(V[T[:, 1]]); C.append(V[T[:, 2]]); own.append(np.full(len(T), i))
    A, B, C, own = (np.concatenate(x) for x in (A, B, C, own))
    e1, e2 = B - A, C - A
    N = np.cross(e1, e2)

    def first(o, d, skip):
        """(distance, is it a back) of the first surface a ray from o along d meets, other than piece `skip`'s."""
        h = np.cross(d, e2)
        det = (e1 * h).sum(1)
        ok = np.abs(det) > 1e-14
        f = 1 / np.where(ok, det, 1)
        s_ = o - A
        u = f * (s_ * h).sum(1)
        q = np.cross(s_, e1)
        v = f * (q @ d)
        t = f * (e2 * q).sum(1)
        ok &= (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t < reach) & (own != skip)
        if not ok.any():
            return math.inf, False
        k = np.flatnonzero(ok)[t[ok].argmin()]
        return float(t[k]), bool(N[k] @ d > 0)

    out = []
    for i, base, d in stood:
        if i >= len(pieces):
            continue
        d = unit(d)
        gaps = []
        for c in base:
            _t, back = first(c, d, i)
            if back:                                              # inside something: seated
                gaps.append(0.0)
                continue
            t, back = first(c, -d, i)
            gaps.append(0.0 if back else t * 1000)
        if max(gaps) > least:
            out.append((pieces[i]['name'] or '?', gaps))
    return out


def grid_size():
    return max(4, math.ceil(math.sqrt(len(CLASSES))))              # the plain file's colour picture is so many swatches across and down


class Unit:
    """A unit being built: add() pieces, socket() the places a game needs, save() the files."""

    def __init__(self, skel):
        self.skel = skel
        self.pieces = []
        self.sockets = {}
        self.extras = {}                                          # more for the game, beside the sockets (a cape's joints)

    def add(self, shape, cls, skin, smooth=38.0, name=''):
        """A piece. skin: a joint's name (it moves with that joint alone), {joint: share}, or an
        (n, joints) array of weights, one row a corner. cls: a part class, or one a face."""
        V, F = shape
        V = np.asarray(V, float)
        T, src = [], []
        for fi, f in enumerate(F):                            # faces to triangles, each four-sided one cut along its shorter diagonal
            f = list(f)
            if len(f) == 4 and np.linalg.norm(V[f[0]] - V[f[2]]) > np.linalg.norm(V[f[1]] - V[f[3]]):
                f = f[1:] + f[:1]
            for k in range(1, len(f) - 1):
                T.append((f[0], f[k], f[k + 1]))
                src.append(fi)
        T = np.array(T, int)
        src = np.array(src, int)
        area = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1)
        T, src = T[area > 1e-10], src[area > 1e-10]
        nb = len(self.skel.names)
        if isinstance(skin, str):
            skin = {skin: 1.0}
        if isinstance(skin, dict):
            W = np.zeros((len(V), nb))
            for b, w in skin.items():
                W[:, self.skel.idx[b]] = w
        else:
            W = np.asarray(skin, float)
        names = list(CLASSES)
        for x in ({cls} if isinstance(cls, str) else set(cls)):
            assert x in names, f'no part class "{x}": define() it'
        c = np.full(len(F), names.index(cls)) if isinstance(cls, str) else np.array([names.index(x) for x in cls])
        self.pieces.append(dict(V=V, T=T, W=W, cls=c[src], smooth=smooth, name=name))
        return self

    def both(self, shape, cls, skin_l, smooth=38.0, name=''):
        """A piece built on the left, and its mirror on the right (joint names swapped _l -> _r)."""
        self.add(shape, cls, skin_l, smooth, name + '_l')
        other = {b[:-2] + '_r' if b.endswith('_l') else b: w for b, w in ({skin_l: 1.0} if isinstance(skin_l, str) else skin_l).items()}
        self.add(mirror(shape), cls, other, smooth, name + '_r')
        return self

    def add_joints(self, joints):
        """New joints after the body's own, so every clip still finds its joints by name and number:
        [(name, parent, position)], each at rest turned as the model is (no turn of its own). Pieces
        added before keep their weights (the new joints get none of them)."""
        sk = self.skel
        names, parents, local, world = list(sk.names), list(sk.parents), list(sk.local), list(sk.world)
        for name, parent, pos in joints:
            p = names.index(parent)
            w = np.eye(4)
            w[:3, 3] = pos
            names.append(name)
            parents.append(p)
            local.append(np.linalg.inv(world[p]) @ w)
            world.append(w)
        self.skel = gltf.Skeleton(names, parents, local, sk.pre, sk.top)

    def socket(self, name, joint, pos, forward=(0, 0, 1), up=(0, 1, 0)):
        """A named place on a joint, written into the file for the game (a muzzle, a hand grip, a core)."""
        self.sockets[name] = dict(joint=joint, position=[round(float(v), 4) for v in pos],
                                  forward=[round(float(v), 4) for v in unit(forward)], up=[round(float(v), 4) for v in unit(up)])

    def build(self):
        G = grid_size()
        pos, nor, uv, ji, jw, cls = [], [], [], [], [], []
        for p in self.pieces:
            if not len(p['T']):
                continue
            N = split_normals(p['V'], p['T'], p['smooth'])
            T = p['T']
            pos.append(p['V'][T].reshape(-1, 3))
            nor.append(N.reshape(-1, 3))
            c = np.repeat(p['cls'], 3)
            uv.append(np.stack([(c % G + 0.5) / G, (c // G + 0.5) / G], 1))
            Wp = np.zeros((len(p['V']), len(self.skel.names)))                 # (pieces added before new joints: padded)
            Wp[:, :p['W'].shape[1]] = p['W']
            W = Wp[T].reshape(-1, Wp.shape[1])
            top = np.argsort(-W, axis=1)[:, :4]
            w4 = np.take_along_axis(W, top, 1)
            w4 /= np.maximum(w4.sum(1, keepdims=True), 1e-12)
            top[w4 <= 0] = 0
            ji.append(top)
            jw.append(w4)
            cls.append(p['cls'])
        pos, nor, uv, ji, jw = (np.concatenate(a) for a in (pos, nor, uv, ji, jw))
        cls = np.concatenate(cls)
        key = np.concatenate([np.round(pos, 5), np.round(nor, 3), np.round(uv, 4), ji, np.round(jw, 3)], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        tri = inv.reshape(-1, 3)
        return dict(pos=pos[first], nor=nor[first], uv=uv[first], joints=ji[first], weights=jw[first], tri=tri), cls

    def tally(self):
        """Where the triangles are: {piece name (its _l/_r and numbers dropped): triangles}, most first."""
        n = {}
        for p in self.pieces:
            key = re.sub(r'(_[lr]|\d+)$', '', p['name'] or '?')
            n[key] = n.get(key, 0) + len(p['T'])
        return dict(sorted(n.items(), key=lambda kv: -kv[1]))

    def save(self, path, name):
        mesh, cls = self.build()
        if os.environ.get('UNITS_TALLY'):                         # UNITS_TALLY=1: print the triangle budget, piece by piece
            for k, v in self.tally().items():
                print(f'  {v:6d}  {k}')
        sw, G, sws = 16, grid_size(), swatches()
        pic = Image.new('RGB', (G * sw, G * sw))
        for i, c in enumerate(sws):
            pic.paste(tuple(int(v) for v in c), (i % G * sw, i // G * sw, i % G * sw + sw, i // G * sw + sw))
        buf = io.BytesIO()
        pic.save(buf, 'PNG')
        material = {'name': name, 'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.0, 'roughnessFactor': 0.8}}
        gltf.write_skinned(path, self.skel, mesh, material, [(buf.getvalue(), 'image/png')], name, {'sockets': self.sockets, **self.extras})
        # beside it: what each triangle is made of, found again after painting by where the triangle is
        cen = mesh['pos'][mesh['tri']].mean(1)
        # (and which piece it belongs to, by number in the json's `pieces`: for the checks in faults.py and for carry.py)
        built = [p for p in self.pieces if len(p['T'])]
        piece = np.concatenate([np.full(len(p['T']), i) for i, p in enumerate(built)])
        np.savez_compressed(os.path.splitext(path)[0] + '_parts.npz', centre=cen.astype(np.float32), cls=cls.astype(np.uint8), piece=piece.astype(np.uint16))
        lo, hi = mesh['pos'].min(0), mesh['pos'].max(0)
        print(f'{os.path.basename(path)}: {len(mesh["tri"])} triangles, {len(mesh["pos"])} corners, {len(self.pieces)} pieces, '
              f'{hi[0] - lo[0]:.2f} wide x {hi[1] - lo[1]:.2f} tall x {hi[2] - lo[2]:.2f} deep')
        json.dump({'name': name, 'classes': list(CLASSES), 'sockets': self.sockets, **self.extras, 'triangles': int(len(mesh['tri'])),
                   'pieces': [p['name'] or '?' for p in built]},
                  open(os.path.splitext(path)[0] + '.json', 'w'), indent=1)
        # and the colour key: what each flat colour is made of, for repaint-3d's finish.py and within.py
        key = {}
        for i, (cname, (_c, rough, metal, glow, wear, shade)) in enumerate(CLASSES.items()):
            if (cls == i).any():
                e = {'name': cname, 'rough': rough, 'metal': metal}
                e.update({k: v for k, v, d in (('glow', glow, 0), ('wear', wear, 0), ('shade', shade, 1)) if v != d})
                key['%02x%02x%02x' % tuple(int(v) for v in sws[i])] = e
        json.dump(key, open(os.path.splitext(path)[0] + '_key.json', 'w'), indent=1)
