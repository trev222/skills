# The inside of a thing: a room, a cabin, a ship's hold. No level photograph can look inside it, so its sides are laid out
# flat, like a cardboard box opened up, photographed from above, painted, wrapped, and folded back. room.sh runs it all.
#   ./py room.py flat <room.json> <stem> [--sheets "left right, floor ceiling, front back"] [--side "bench*=floor, pipe*=ceiling"] [--tops 1.2]
#        <stem>_flat.json          the same parts, laid flat
#        <stem>_<sheet>.png        each sheet of one or more sides, with a .json of its view and a _mask.png
#        <stem>_sheets.txt         for each sheet: its name, its size, and in words which side is where on it
#   ./py room.py fold <room.json> <stem> <painted flat.glb> <out.glb>       every corner put back where the room has it
#   ./py room.py look <room.json> <stem> <out.glb> <check.png>              from four corners, the near walls and the ceiling taken off
# <room.json> is a parts list (propfromglb.py says what it holds, and reads one out of a glb). +y is up. Standing inside and
# looking towards +z: the wall ahead is `front`, the one behind is `back`, `left` is at +x and `right` at -x.
#
# Which side a thing belongs to: the room's own shell is cut up by the way each face looks. A thing standing against a side
# goes with it whole (a locker with its wall, a lamp with the ceiling, a table with the floor); where it touches two, with
# the one it has more of against it. It is printed. --side puts parts where you say, by name (* allowed).
# The flat tops of things against a wall (a bench, a worktop), up to --tops metres above the floor (1.2; 0 = none), are
# laid with the floor, whose sheet sees them squarely. Higher up they would hide floor that is in plain sight.
# A thing's faces that look sideways from its wall (the ends of a locker) are seen by no sheet: they take the nearest paint
# of their own colour. Where that matters, leave the thing out and paint it by itself (prop.sh).
import json
import math
import sys
from fnmatch import fnmatch
import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
sys.argv = sys.argv[:1]                                       # (prop.py reads its own flags when it is loaded)
import prop  # noqa: E402
from core import View, raster  # noqa: E402

X, Y, Z = np.eye(3)
# side: (the way its inside looks, what is at the top of its picture)
SIDES = {'left': (-X, Y), 'right': (X, Y), 'floor': (Y, Z), 'ceiling': (-Y, Z), 'front': (-Z, Y), 'back': (Z, Y)}
WORDS = {'left': 'the LEFT wall', 'right': 'the RIGHT wall', 'floor': 'the FLOOR', 'ceiling': 'the CEILING', 'front': 'the END WALL ahead', 'back': 'the END WALL behind'}
GAP, PAD = 0.04, 30                                           # between two sides, as a share of the room's size; white round a sheet, in pixels


def read(path):
    parts = [p for p in json.load(open(path))['parts'] if not p['map']]
    for p in parts:
        p['P'], p['N'] = np.array(p['pos'], float).reshape(-1, 3), np.array(p['nor'], float).reshape(-1, 3)
        p['I'] = np.array(p['idx'], int).reshape(-1, 3)
    return parts


def sides(parts):
    """Each part's triangles' sides, as lists of names."""
    allp = np.concatenate([p['P'] for p in parts])
    lo, hi = allp.min(0), allp.max(0)
    size = hi - lo
    names, tops = list(SIDES), float(opt.get('tops', 1.2))
    inward = np.array([SIDES[n][0] for n in names])
    rules = [r.split('=') for r in opt.get('side', '').replace(' ', '').split(',') if r]
    out, told = [], {}
    for k, p in enumerate(parts):
        fn = np.cross(p['P'][p['I'][:, 1]] - p['P'][p['I'][:, 0]], p['P'][p['I'][:, 2]] - p['P'][p['I'][:, 0]])
        look = (fn @ inward.T).argmax(1)                      # the side whose inside looks most as the face does
        name = p.get('name') or f'part {k}'
        want = p.get('side') or next((s for pat, s in rules if fnmatch(name, pat)), None)
        if want:
            if want not in SIDES:
                sys.exit(f'"{want}" is not a side: {", ".join(SIDES)}')
            out.append(np.full(len(p['I']), names.index(want)))
            told.setdefault(want, set()).add(name)
            continue
        _, weld = np.unique(np.round(p['P'], 4), axis=0, return_inverse=True)
        w = weld.reshape(-1)[p['I']]
        n = w.max() + 1
        e = np.concatenate([w[:, :2], w[:, 1:]])
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        lab = lab[w[:, 0]]
        s = np.zeros(len(p['I']), int)
        for c in np.unique(lab):
            m = lab == c
            q = p['P'][p['I'][m]].reshape(-1, 3)
            a, b = q.min(0), q.max(0)
            big = (b - a) > 0.6 * size
            if big.sum() == 3 or (big.sum() == 2 and len(np.unique(look[m])) > 2 and (b - a).min() > 0.25 * size[(b - a).argmin()]):
                s[m] = look[m]                                # the shell itself
                told.setdefault('(cut up by side)', set()).add(name)
                continue
            # the sides it stands against, and how much of it is against each
            gap = np.array([hi[0] - b[0], a[0] - lo[0], a[1] - lo[1], hi[1] - b[1], hi[2] - b[2], a[2] - lo[2]])
            d = np.maximum(b - a, 1e-6)
            against = np.array([d[1] * d[2], d[1] * d[2], d[0] * d[2], d[0] * d[2], d[0] * d[1], d[0] * d[1]])
            near = gap <= max(0.12, gap.min() + 0.02)
            s[m] = np.where(near, against, -1).argmax()
            told.setdefault(names[s[m][0]], set()).add(name)
            if s[m][0] not in (2, 3) and min(d[0], d[2]) > 0.12:
                up = m & (fn[:, 1] > 0.9 * np.linalg.norm(fn, axis=1)) & (p['P'][p['I']].mean(1)[:, 1] - lo[1] < tops)
                if up.any():
                    s[up] = 2
                    told.setdefault('floor', set()).add(name + ' (its top)')
        out.append(s)
    return out, names, told


def flat(path, stem):
    parts = read(path)
    side, names, told = sides(parts)
    for k, v in told.items():
        print(f'  {k:16s} {", ".join(sorted(v))}')
    rot = {}
    for n, (look, up) in SIDES.items():
        r = np.cross(-look, up)                               # what is to the right, seen from inside
        rot[n] = np.stack([r, look, -up])                     # right -> +x, towards the viewer -> +y, up -> -z (the top of a sheet)
    laid = {}                                                 # each side's box when laid flat at the origin
    for i, n in enumerate(names):
        q = [p['P'][p['I'][s == i]].reshape(-1, 3) @ rot[n].T for p, s in zip(parts, side) if (s == i).any()]
        if q:
            q = np.concatenate(q)
            laid[n] = (q.min(0), q.max(0))
    size = max(np.ptp(np.concatenate([p['P'] for p in parts]), axis=0))
    gap = GAP * size
    sheets, put, off = [], {}, 0.0
    for group in opt.get('sheets', 'left right, floor ceiling, front back').split(','):
        group = [g for g in group.split() if g in laid]
        if not group:
            continue
        wh = [(laid[g][1] - laid[g][0])[[0, 2]] for g in group]
        best = None
        for across in (False, True):                          # side by side, or one under another: whichever comes out larger
            w = sum(a for a, _ in wh) + gap * (len(wh) - 1) if across else max(a for a, _ in wh)
            h = max(b for _, b in wh) if across else sum(b for _, b in wh) + gap * (len(wh) - 1)
            for W, H in ((1536, 1024), (1024, 1536)):
                s = min((W - 2 * PAD) / w, (H - 2 * PAD) / h)
                if best is None or s > best[0]:
                    best = (s, W, H, across, w, h)
        s, W, H, across, w, h = best
        at, words = 0.0, []
        for k, (g, (gw, gh)) in enumerate(zip(group, wh)):
            x, z = (at, (h - gh) / 2) if across else ((w - gw) / 2, at)
            lo = laid[g][0]
            put[g] = np.array([off + x - lo[0], -lo[1], z - lo[2]])
            at += (gw if across else gh) + gap
            place = '' if len(group) == 1 else (['On the left: ', 'On the right: '] if across else ['Above: ', 'Below: '])[k] if len(group) == 2 else f'{"From left to right" if across else "From the top down"}, number {k + 1}: '
            words.append(f'{place}{WORDS[g]}, seen from inside' + (', the far end at the top' if g in ('floor', 'ceiling') else ', its top at the top') + '.')
        sheets.append((''.join(group), W, H, s, np.array([off + w / 2, 0, h / 2]), ' '.join(words)))
        off += w + size                                       # well clear of the next sheet's
    missing = [n for n in laid if n not in put]
    if missing:
        sys.exit(f'--sheets leaves out: {", ".join(missing)}')
    # the same parts, each side's triangles turned and moved to their place (corners split where a part spans two sides)
    new = []
    for p, sd in zip(parts, side):
        for i in np.unique(sd):
            R, T = rot[names[i]], put[names[i]]
            use, inv = np.unique(p['I'][sd == i], return_inverse=True)
            new.append({**{k: p[k] for k in ('color', 'metal', 'rough', 'map')}, 'name': p.get('name', ''), 'side': names[i],
                        'pos': (p['P'][use] @ R.T + T).reshape(-1).tolist(), 'nor': (p['N'][use] @ R.T).reshape(-1).tolist(), 'uv': None,
                        'idx': inv.reshape(-1).tolist(), 'home': p['P'][use].reshape(-1).tolist(), 'homenor': p['N'][use].reshape(-1).tolist()})
    json.dump({'from': path, 'parts': new}, open(stem + '_flat.json', 'w'))
    pc = prop.Piece(stem + '_flat.json')
    t = math.radians(89.9)                                    # (a view cannot look straight down)
    with open(stem + '_sheets.txt', 'w') as f:
        for name, W, H, s, c, words in sheets:
            c[1] = pc.hi[1] / 2
            prop.sheet(pc, [View(name, (0, -math.sin(t), -math.cos(t)), c, s, (0, 0, W, H))], W, H, f'{stem}_{name}')
            f.write(f'{name}\t{"portrait" if H > W else "landscape"} image, exactly {W} x {H}\t{words}\n')
            print(f'sheet {name}: {W} x {H}, {s:.0f} px/m')


def fold(stem, painted, out):
    from glbio import Glb
    parts = read(stem + '_flat.json')
    tri = np.concatenate([p['P'][p['I']] for p in parts])
    home = np.concatenate([np.array(p['home']).reshape(-1, 3)[p['I']] for p in parts])
    hnor = np.concatenate([np.array(p['homenor']).reshape(-1, 3)[p['I']] for p in parts])
    g = Glb(painted)
    at = g.json['meshes'][0]['primitives'][0]['attributes']
    m = g.prims()[0]
    P = m['pos'][m['tri']]
    d, k = cKDTree(tri.mean(1)).query(P.mean(1))
    if d.max() > 2e-3 * max(1, np.ptp(tri.reshape(-1, 3), axis=0).max() / 10):
        sys.exit(f'{painted} is not this flat layout')
    which = np.linalg.norm(P[:, :, None] - tri[k][:, None], axis=-1).argmin(2)[..., None]
    pos, nor = np.zeros_like(m['pos']), np.zeros_like(m['nor'])
    pos[m['tri'].reshape(-1)] = np.take_along_axis(home[k], which, 1).reshape(-1, 3)
    nor[m['tri'].reshape(-1)] = np.take_along_axis(hnor[k], which, 1).reshape(-1, 3)
    g.put(at['POSITION'], pos); g.put(at['NORMAL'], nor)
    g.save(out)
    print(f'{out}: {len(P)} triangles folded back, {np.round(np.ptp(pos, axis=0), 2)} m')


def look(stem, glb, out):
    """From four corners above, without the sides that stand between."""
    from core import sample
    from glbio import Glb
    parts = read(stem + '_flat.json')
    home = np.concatenate([np.array(p['home']).reshape(-1, 3)[p['I']].mean(1) for p in parts])
    names = list(SIDES)
    of = np.concatenate([np.full(len(p['I']), names.index(p['side'])) for p in parts])
    g = Glb(glb)
    m = g.prims()[0]
    mt = g.json['materials'][0]
    img = np.asarray(g.image(g.json['textures'][mt['pbrMetallicRoughness']['baseColorTexture']['index']]['source']).convert('RGB'), np.float32) / 255
    side = of[cKDTree(home).query(m['pos'][m['tri']].mean(1))[1]]
    lo, hi = m['pos'].min(0), m['pos'].max(0)
    cells = []
    for yaw in (40, 140, 220, 320):
        a, e = math.radians(yaw), math.radians(32)
        fwd = np.array([-math.sin(a) * math.cos(e), -math.sin(e), -math.cos(a) * math.cos(e)])
        near = [i for i, n in enumerate(names) if SIDES[n][0] @ fwd > 0.05]
        use = m['tri'][~np.isin(side, near)]
        v = View('v', fwd, (lo + hi) / 2, 1, (0, 0, 900, 700))
        x, y, _ = v.project(m['pos'])
        v.s = min(860 / np.ptp(x), 660 / np.ptp(y))
        x, y, z = v.project(m['pos'])
        t, b, _ = raster(np.stack([x, y], -1)[use], z[use], 900, 700)
        hit = t >= 0
        uv = (m['uv'][use[t[hit]]] * b[hit][..., None]).sum(1)
        n = (m['nor'][use[t[hit]]] * b[hit][..., None]).sum(1)
        pic = np.ones((700, 900, 3), np.float32)
        pic[hit] = np.clip(sample(img, uv[:, 0] * img.shape[1], uv[:, 1] * img.shape[0]) * (0.8 + 0.2 * np.clip(n @ np.array([0.3, 0.8, 0.5]), -0.5, 1))[:, None], 0, 1)
        cells.append(pic)
    Image.fromarray((np.concatenate([np.concatenate(cells[:2], 1), np.concatenate(cells[2:], 1)]) * 255).astype(np.uint8)).save(out)
    print('wrote', out)


if __name__ == '__main__':
    cmd = args[0] if args else ''
    if cmd == 'flat' and len(args) == 3:
        flat(*args[1:])
    elif cmd == 'fold' and len(args) == 5:
        fold(*args[2:])
    elif cmd == 'look' and len(args) == 5:
        look(*args[2:])
    else:
        sys.exit('usage: room.py flat <room.json> <stem> | fold <room.json> <stem> <painted flat.glb> <out.glb> | look <room.json> <stem> <out.glb> <check.png>')
