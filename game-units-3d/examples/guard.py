"""A desert frontier guard: py guard.py <out.glb> [regular|engineer]

A whole small unit, to learn the kit from and to start a new one from. The regular is clothes and armour on the base body; the
engineer is the regular's own pieces and then its kit's, so that class.sh can paint the kit alone.

Every number here was read off the design's turnaround with `outline.py`, which lays this build over it with a grid in centimetres:
heights are metres above the soles, widths metres from the middle. The figure faces +z, its own left is +x.
"""
import math
import sys

import numpy as np
from scipy.spatial import ConvexHull

from kit import Band, Body, Unit, V3, a_pose, bar, box, cyl, define, frame, grid, hanging, hull, join, lathe, mirror, patch, place, rod, sphere, strut, tube, unit

X, Y, Z = V3(1, 0, 0), V3(0, 1, 0), V3(0, 0, 1)

# ---- what things are made of: the colour the painter sees, near the tone it will be painted; roughness, metalness; glow; worn edges
define('cloth', 'a8793c', 0.95)                                 # ochre tunic and trousers
define('cloth2', 'c9a67c', 1.00)                                # the neck cloth and the blanket
define('armour', 'a9a49a', 0.72, 0.02)                          # chalk-grey ceramic plates
define('webbing', '5b3d2a', 0.82)                               # leather: belt, straps, pouches
define('dark', '43302a', 0.85)                                  # gloves and boots
define('steel', '7c7a76', 0.58, 0.45)                           # the pack, the buckle, the canteen
define('glow', '8ff07a', 0.30, 0.0, 1.0)                        # the guard's green light


def build(out, kind='regular'):
    body = Body('Regular_Male', a_pose(64.5, 3, shoulders=12))
    J, u, sk = body.skel.at, Unit(body.skel), body.skel
    stood = []                                                  # boxes stood on something, to check that they sit on it

    # ---- clothes: the body let out, joint by joint
    body.inflate({'pelvis': 0.022, 'spine_01': 0.020, 'spine_*': 0.004, 'upperarm_*': 0.013, 'lowerarm_*': 0.011, 'hand_*': 0.004,
                  'thigh_*': 0.018, 'calf_*': 0.021, 'foot_* ball_*': 0.010}, default=0.003)
    body.taut('pelvis thigh_* calf_* spine_01 spine_02 upperarm_* lowerarm_*', 30)                 # clothes: no muscles, no cleft
    for s in 'lr':                                              # trousers that blouse over the knee straps
        body.swell('thigh_' + s, 'calf_' + s, [0.20, 0.50, 0.74, 0.90, 1.00], [0.0, 0.020, 0.040, 0.030, 0.006], 'thigh_' + s)
    P = body.V[body.T].mean(1)                                  # the helmet is closed: no head inside it, only the neck up to its edge
    body.cut((P[:, 1] > 1.630) | ((P[:, 1] > 1.545) & (P[:, 2] > 0.030)))

    torso = body.region('pelvis', 'spine_*', 'neck_01', 'clavicle_*')
    hips = body.region('pelvis', 'spine_01', 'thigh_*')
    mid = lambda y, z=-0.010: V3(0, y, z)                       # the trunk's own middle line

    def on(surf, c, d, size, sink=0.0, cls='webbing', skin='pelvis', name='', bevel=0.008, off=0.0):
        """A box (across, up, out) standing on a surface: found from c along d."""
        d = unit(d)
        side = unit(np.cross(Y, d))
        up = np.cross(d, side)
        at = surf.out(c, d, size[2] / 2 - sink + off)
        stood.append((len(u.pieces), np.array([at + side * a * size[0] / 2 + up * b * size[1] / 2 - d * size[2] / 2 for a in (1, -1) for b in (1, -1)]), d))
        u.add(place(box(*size, bevel), at, np.stack([side, up, d], 1)), cls, skin, name=name)
        return at

    # ---- the trunk: chest plate with a shallow point, back plate
    rows = np.linspace(0, 1, 8)
    chest = Band(torso, mid(1.170), mid(1.480), rows, np.interp(rows, [0, .25, .6, .8, 1], [70, 74, 66, 50, 34]), Z, cols=13)
    P = chest.points(lambda t, a: 0.020 + 0.014 * math.sin(math.pi * min(t * 1.15, 1)) * math.sin(math.pi * a))
    for i, down in ((0, 0.036), (1, 0.014)):                    # its lower edge runs down to a point
        P[i, :, 1] -= down * np.clip(1 - np.abs(np.linspace(-1, 1, P.shape[1])) / 0.9, 0, 1)
    sh = patch(P, chest.D, 0.016, mid(1.32))
    u.add(sh, 'armour', body.skin(sh[0], ['spine_02', 'spine_03']), smooth=30, name='chest_plate')
    back = Band(torso, mid(1.150), mid(1.490), rows, np.interp(rows, [0, .25, .6, .8, 1], [66, 72, 64, 52, 40]), -Z, cols=13)
    sh = back.shape(0.014, 0.016)
    u.add(sh, 'armour', body.skin(sh[0], ['spine_02', 'spine_03']), smooth=30, name='back_plate')

    # ---- belt, buckle, two pouches on the right, a canteen on the left
    belt = Band(hips, mid(1.040), mid(1.108), [0, 0.5, 1], 180, Z, cols=24)
    sh = belt.shape(0.012, 0.014)
    u.add(sh, 'webbing', body.skin(sh[0], ['pelvis', 'spine_01']), smooth=50, name='belt')
    front = torso.out(mid(1.074), Z, 0.020)
    ring = join(*[strut(front + V3(a * 0.030, b * 0.030, 0), front + V3(c * 0.030, d * 0.030, 0), 0.009, 0.010, 0.002) for a, b, c, d in ((-1, -1, -1, 1), (-1, 1, 1, 1), (1, 1, 1, -1), (1, -1, -1, -1))])
    u.add(ring, 'steel', 'pelvis', name='buckle')
    for x in (-0.50, -0.95):
        d = unit(V3(x, 0, 0.80))
        at = on(hips, mid(1.045), d, (0.070, 0.125, 0.056), name='pouch', sink=0.018, off=0.010, bevel=0.010)
        side = unit(np.cross(Y, d))
        u.add(place(box(0.076, 0.056, 0.014, 0.004), at + d * 0.029 + Y * 0.036, np.stack([side, Y, d], 1)), 'webbing', 'pelvis', name='pouch_flap')
    d = unit(V3(0.95, 0, 0.62))
    can = hips.out(mid(0.960), d, 0.050)
    side = unit(np.cross(Y, d))
    M = np.stack([side, Y, d], 1)
    u.add(place(sphere(0.056, 16, 10, (1.0, 1.28, 0.80)), can, M), 'steel', 'pelvis', smooth=60, name='canteen')
    u.add(place(cyl(0.017, 0.015, 0.034, 10), can + Y * 0.080), 'steel', 'pelvis', name='canteen_neck')
    a = np.linspace(0, 2 * math.pi, 17)
    u.add(bar([can + M @ V3(0.059 * math.cos(t), 0, 0.048 * math.sin(t)) for t in a], 0.014, 0.005, can, None), 'webbing', 'pelvis', name='canteen_strap')
    u.add(strut(can + Y * 0.060 - d * 0.030, can + Y * 0.120 - d * 0.042, 0.016, 0.010, 0.002, up=d), 'webbing', 'pelvis', name='canteen_hook')

    # ---- arms: a round cap and a smaller plate under it, a flat plate on the forearm
    arm = body.region('clavicle_l', 'upperarm_l', 'lowerarm_l')
    S, E, Wr = J('upperarm_l'), J('lowerarm_l'), J('hand_l')
    out_dir = body.delta[sk.idx['upperarm_l']][:3, :3] @ Y      # the arm's outer side, now that it hangs
    low = Band(arm, S, E, np.linspace(0.30, 0.68, 4), [62, 66, 64, 56], unit(out_dir), cols=9)
    u.both(low.shape(0.012, 0.012), 'armour', 'upperarm_l', smooth=26, name='arm_plate')
    cap = Band(arm, S, E, np.linspace(-0.16, 0.42, 7), [34, 62, 78, 84, 84, 78, 66], unit(out_dir + 0.15 * Y), cols=11)
    u.both(cap.shape(lambda t, a: 0.013 + 0.012 * math.sin(math.pi * a) * min(1, 1.6 * t), 0.016), 'armour', {'clavicle_l': 0.5, 'upperarm_l': 0.5}, smooth=40, name='shoulder_cap')
    fore = body.region('lowerarm_l', 'hand_l')
    fdir = body.delta[sk.idx['lowerarm_l']][:3, :3] @ Y
    plate = Band(fore, E, Wr, np.linspace(0.10, 0.92, 5), [50, 56, 58, 60, 58], unit(fdir), cols=7)
    u.both(plate.shape(0.012, 0.012), 'armour', 'lowerarm_l', smooth=26, name='forearm_plate')
    for t in (0.34, 0.70):
        st = Band(fore, E, Wr, [t, t + 0.07], 180, unit(fdir), cols=12, plate=False)
        u.both(st.shape(0.008, 0.008), 'webbing', 'lowerarm_l', name='forearm_strap')
    cuff = Band(fore, E, Wr, [0.93, 1.02, 1.12], 180, unit(fdir), cols=12, plate=False)
    u.both(cuff.shape(0.008, 0.010), 'dark', 'lowerarm_l', name='glove_cuff')

    # ---- legs: a round knee cup, a shin plate with two straps, ankle boots
    leg = body.region('thigh_l', 'calf_l', 'foot_l')
    H, K, A = J('thigh_l'), J('calf_l'), J('foot_l')
    knee = Band(leg, K, A, [-0.13, -0.09, -0.02, 0.06, 0.12, 0.16], [26, 48, 60, 60, 46, 24], Z, cols=9)
    pad = knee.shape(lambda t, a: 0.012 + 0.030 * math.sin(math.pi * t) * math.sin(math.pi * a), 0.014)
    along = (pad[0] - K) @ (A - K) / ((A - K) @ (A - K))
    thigh_share = np.interp(along, [-0.13, 0.12], [0.9, 0.0])   # the cup bends with the knee: its top on the thigh, its foot on the shin
    for s, shape in (('l', pad), ('r', mirror(pad))):
        W = np.zeros((len(pad[0]), len(sk.names)))
        W[:, sk.idx['thigh_' + s]], W[:, sk.idx['calf_' + s]] = thigh_share, 1 - thigh_share
        u.add(shape, 'armour', W, smooth=60, name='knee_cup_' + s)
    for t in (-0.035, 0.285, 0.665):                            # (round the knee, and the shin plate's two)
        st = Band(leg, K, A, [t, t + 0.06], 180, Z, cols=14, plate=False)
        u.both(st.shape(0.007, 0.010), 'webbing', 'calf_l', name='leg_strap')
    shin = Band(leg, K, A, np.linspace(0.175, 0.86, 6), [64, 72, 72, 70, 66, 60], Z, cols=9)
    u.both(shin.shape(lambda t, a: 0.016 + 0.010 * (1 - abs(2 * a - 1)), 0.014), 'armour', 'calf_l', smooth=22, name='shin_plate')

    foot = body.V[np.isin(body.dom, body.bones('foot_l', 'ball_l', 'ball_leaf_l')) & (body.V[:, 1] < A[1] + 0.012)]
    o = foot[ConvexHull(foot[:, [0, 2]]).vertices][:, [0, 2]]   # the foot's own outline from above, for the boot and its sole
    c = o.mean(0)
    o = c + (o - c) * np.array([0.80, 0.92]) + np.array([0, 0.006])
    grow = lambda d: c + (o - c) + d * (o - c) / np.linalg.norm(o - c, axis=1, keepdims=True)
    level = lambda g, y: np.insert(g, 1, y, 1)
    ball, toe = J('ball_l')[2], o[:, 1].max()
    top = lambda z: np.interp(z, [A[2] + 0.05, ball - 0.04, ball + 0.03, toe + 0.02], [0.122, 0.088, 0.072, 0.056])
    r = grow(0.008)
    fr = r[:, 1] > ball - 0.05
    ankle = lambda y, w, d, z: [V3(A[0] + w * math.sin(t), y, A[2] + z + d * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 14, endpoint=False)]
    shell = hull(np.concatenate([level(r, 0.026), level(r, 0.050), np.stack([r[fr, 0], top(r[fr, 1]) - 0.012, r[fr, 1]], 1),
                                 np.stack([grow(-0.010)[fr, 0], top(grow(-0.010)[fr, 1]), grow(-0.010)[fr, 1]], 1), ankle(0.132, 0.046, 0.062, 0.010)]))
    shaft = hull(np.concatenate([ankle(0.080, 0.046, 0.056, 0.002), ankle(0.140, 0.055, 0.066, 0.004), ankle(0.174, 0.061, 0.066, 0.004)]))

    def foot_skin(P):                                           # the toes bend, the top goes with the shin
        k = np.clip((P[:, 2] - (ball - 0.02)) / 0.04, 0, 1)
        up = np.clip((P[:, 1] - (A[1] + 0.03)) / 0.05, 0, 1) * (P[:, 2] < ball - 0.04)
        return {'ball_': k * (1 - up), 'foot_': (1 - k) * (1 - up), 'calf_': up}

    for shape, cls, name in ((shell, 'dark', 'boot'), (shaft, 'dark', 'boot_shaft'), (hull(np.concatenate([level(grow(0.014), -0.002), level(grow(0.015), 0.028)])), 'dark', 'sole')):
        for s, q in (('l', shape), ('r', mirror(shape))):
            W = np.zeros((len(q[0]), len(sk.names)))
            for j, w in foot_skin(shape[0]).items():
                W[:, sk.idx[j + s]] = w
            u.add(q, cls, W, smooth=34, name=f'{name}_{s}')
    body.cut(body.tri_mask('ball_*'))                           # the toes, inside the boots for good

    # ---- the helmet: a dome, a faceted faceplate, one lit slit, a ridge, two ear discs. Sized from the concept: small
    hy, hz = 1.640, -0.022                                      # its widest height, its middle
    at = lambda x, y, z: V3(x, y, hz + z)
    side = [(0.083, -0.030), (0.092, 0.000), (0.094, 0.050), (0.088, 0.092), (0.072, 0.124), (0.046, 0.148), (0.018, 0.158), (0.0, 0.160)]
    u.add(place(lathe(side, 20, caps=(True, False)), at(0, hy, -0.004), scale=(1, 1, 1.16)), 'armour', 'Head', smooth=50, name='helmet')
    face = [(x * s, y, z) for x, y, z in ((0.020, 1.722, 0.100), (0.076, 1.722, 0.062), (0.092, 1.700, 0.014), (0.020, 1.640, 0.120), (0.082, 1.640, 0.078), (0.094, 1.640, 0.010),
                                          (0.016, 1.572, 0.098), (0.052, 1.578, 0.066), (0.078, 1.606, 0.012)) for s in (1, -1)]
    u.add(hull([at(*p) for p in face]), 'armour', 'Head', smooth=20, name='faceplate')
    strip = lambda lo, hi, w=1.0: hull([at(x * s * w, y, z + dz) for x, z in ((0.021, 0.1150), (0.080, 0.074), (0.090, 0.036)) for s in (1, -1) for y, g in (lo, hi) for dz in (g, -0.024)])
    u.add(strip((1.692, 0.006), (1.732, -0.012)), 'armour', 'Head', smooth=1, name='brow')        # (it leans back with the dome)
    u.add(strip((1.674, 0.0020), (1.690, 0.0020), 0.86), 'glow', 'Head', smooth=1, name='visor_slit')
    u.add(strip((1.652, 0.007), (1.672, 0.005)), 'armour', 'Head', smooth=1, name='lower_lip')
    ridge = [(0, y, 1.16 * q) for q, y in side[3:]] + [(0, y, -1.16 * q) for q, y in side[-2::-1]]
    u.add(bar([at(x, hy + y, z - 0.004) for x, y, z in ridge], 0.020, 0.013, at(0, hy + 0.03, 0)), 'armour', 'Head', smooth=40, name='ridge')
    for s in (1, -1):
        u.add(place(cyl(0.034, 0.031, 0.016, 16), at(0.098 * s, 1.658, 0.002), (0, 0, -90 * s)), 'armour', 'Head', name='ear_disc_' + ('l' if s > 0 else 'r'))

    # ---- the neck cloth: two rolls, drooping in front
    def roll(rings):
        P = []
        for rx, rz, y, droop in rings:
            P.append([V3(rx * math.sin(t), y - droop * max(math.cos(t), 0) ** 2, -0.028 + rz * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)])
        return grid(np.array(P), wrap=True)
    for k, rings in enumerate(([(0.060, 0.066, 1.566, 0.0), (0.080, 0.086, 1.592, 0.014), (0.098, 0.102, 1.574, 0.022), (0.098, 0.102, 1.536, 0.026), (0.070, 0.074, 1.520, 0.024)],
                               [(0.076, 0.080, 1.522, 0.012), (0.112, 0.112, 1.532, 0.022), (0.134, 0.126, 1.506, 0.036), (0.132, 0.124, 1.474, 0.046), (0.096, 0.094, 1.462, 0.040)])):
        sh = roll(rings)
        u.add(sh, 'cloth2', body.skin(sh[0], ['neck_01', 'spine_03']), smooth=70, name=f'neck_cloth_{k}')

    # ---- the pack: a slim steel box, a rolled blanket across its top, two straps over the shoulders, the lamp
    pz = torso.out(mid(1.36), -Z, 0.030)[2]
    c = V3(0, 1.356, pz - 0.058)
    u.add(place(box(0.270, 0.312, 0.116, 0.010), c), 'steel', 'spine_03', name='pack')
    for y in (1.225, 1.488):
        u.add(place(box(0.278, 0.030, 0.124, 0.005), V3(0, y, c[2])), 'steel', 'spine_03', name='pack_band')
    u.add(place(box(0.092, 0.092, 0.012, 0.004), c + V3(0, 0.040, -0.060)), 'steel', 'spine_03', name='pack_panel')
    blanket = V3(0, 1.566, c[2] - 0.004)
    u.add(place(cyl(0.056, 0.056, 0.400, 18), blanket, (0, 0, 90)), 'cloth2', 'spine_03', smooth=50, name='blanket')
    for s in (1, -1):
        x = 0.072 * s
        lr = 'l' if s > 0 else 'r'
        ring = [blanket + V3(x, 0.059 * math.sin(t), 0.060 * math.cos(t)) for t in np.radians(np.linspace(-30, 180, 10))]
        u.add(bar(ring, 0.026, 0.008, blanket + V3(x, 0, 0)), 'webbing', 'spine_03', smooth=50, name='blanket_strap_' + lr)
        u.add(strut(V3(x, blanket[1], c[2] - 0.064), V3(x, 1.205, c[2] - 0.064), 0.026, 0.008, 0.002), 'webbing', 'spine_03', name='pack_strap_' + lr)
        hub = V3(0.128 * s, 1.360, -0.020)
        over = [torso.out(hub, V3(0, math.sin(t), math.cos(t)), 0.014 + 0.026 * abs(math.cos(t))) for t in np.radians(np.linspace(-30, 158, 13))]
        sh = bar(over, 0.030, 0.008, hub)
        u.add(sh, 'webbing', body.skin(sh[0], ['spine_03', 'clavicle_' + lr]), smooth=60, name='shoulder_strap_' + lr)
    lamp = V3(-0.146, 1.426, c[2] + 0.006)
    u.add(place(box(0.026, 0.058, 0.058, 0.006), lamp), 'steel', 'spine_03', name='lamp_case')
    u.add(place(box(0.006, 0.040, 0.040, 0.002), lamp + V3(-0.014, 0, 0)), 'glow', 'spine_03', name='lamp')

    # ---- the body itself, thinned, in what it wears where
    V, W, T, dom = body.thinned(below=0.160)
    glove = np.isin(dom, body.bones('hand_*', 'index_*', 'middle_*', 'ring_*', 'pinky_*', 'thumb_*'))
    u.add((V, [tuple(t) for t in T]), list(np.where(glove, 'dark', 'cloth')), W, smooth=70, name='body')

    # ================================================================ the engineer: all of the above, then its kit
    if kind == 'engineer':
        coil = V3(0.172, 1.350, c[2])                           # a coil of cable hung on the pack's left side
        for k, r in enumerate((0.072, 0.062)):
            t = np.linspace(0, 2 * math.pi, 19)
            u.add(tube([coil + V3(0.004 - 0.014 * k, r * math.sin(a), 0.8 * r * math.cos(a)) for a in t], 0.0125, 8), 'cable', 'spine_03', smooth=70, name='cable_coil')
        u.add(place(box(0.044, 0.030, 0.034, 0.004), coil + V3(-0.012, 0.070, 0)), 'webbing', 'spine_03', name='coil_tie')
        for k in (0, 1):                                        # two tool tubes on its right, under the lamp
            q = V3(-0.160, 1.290, c[2] + 0.028 - 0.054 * k)
            u.add(place(cyl(0.024, 0.024, 0.170, 12), q), 'dark', 'spine_03', smooth=40, name='tool_tube')
            u.add(place(cyl(0.027, 0.027, 0.022, 12), q + Y * 0.086), 'steel', 'spine_03', smooth=40, name='tube_cap')
        o_ = unit(fdir)                                         # a lit gauge on the left forearm, over the plate
        m_ = E + (Wr - E) * 0.52
        ax = unit(Wr - E)
        M = np.stack([np.cross(ax, unit(o_ - ax * (o_ @ ax))), ax, unit(o_ - ax * (o_ @ ax))], 1)   # (right-handed, or it is inside out)
        g = fore.out(m_, M[:, 2], 0.030)
        u.add(place(box(0.066, 0.096, 0.030, 0.006), g, M), 'steel', 'lowerarm_l', name='gauge_case')
        u.add(place(box(0.046, 0.058, 0.006, 0.002), g + M[:, 2] * 0.0155 + ax * -0.008, M), 'glow', 'lowerarm_l', name='gauge')
        thigh = body.region('thigh_l')                          # a tool pouch on the outside of the left thigh, and its strap
        st = Band(leg, H, K, [0.40, 0.47], 180, Z, cols=14, plate=False)
        u.add(st.shape(0.006, 0.010), 'webbing', 'thigh_l', name='thigh_strap')
        on(thigh, H + (K - H) * 0.42, V3(1, 0, 0.10), (0.100, 0.130, 0.066), name='tool_pouch', skin='thigh_l', bevel=0.012, sink=0.030)

    # ---- the places a game needs, and the check that nothing hangs in the air
    for s in 'lr':
        h = J('hand_' + s)
        u.socket('hand_' + s, 'hand_' + s, h + unit(J('middle_01_' + s) - h) * 0.08, forward=Z)
    u.socket('eyes', 'Head', at(0, 1.680, 0.10), forward=Z)
    u.socket('back', 'spine_03', V3(0, 1.36, c[2] - 0.07), forward=-Z)
    for name, gaps in hanging(u.pieces, stood):
        print(f'  hangs in the air: {name}, its base corners {", ".join("over nothing" if math.isinf(g) else f"{g:.0f}" for g in gaps)} mm up')
    u.save(out, 'guard' if kind == 'regular' else 'guard_' + kind)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else 'guard.glb', sys.argv[2] if len(sys.argv) > 2 else 'regular')
