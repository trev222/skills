"""For a gun that has no picture of its own (the painter would not draw it, or a part no picture shows): what a picture would have given
it, put on spot by spot. patch: a piece of plain material to paint from. worn: edges rubbed and chipped, markings, tints. stencil, stripes: masks."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as nd
from scipy.spatial import cKDTree

def _noise(seed, n=40):
    r = np.random.default_rng(seed).random((n, n, n)).astype(np.float32)

    def at(pos, size):
        q = np.mod(pos / size, n).T
        return nd.map_coordinates(r, q, order=1, mode='grid-wrap')
    return at


def edges(V, T, sharp=26):
    """Points along the outward edges of a piece (its faces meeting at more than `sharp` degrees), 1.2 px apart."""
    _, weld = np.unique(np.round(V, 2), axis=0, return_inverse=True)
    W = weld.reshape(-1)[T]
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    mid, seen, out = V[T].mean(1), {}, []
    for t, tri in enumerate(W):
        for k in range(3):
            e = tuple(sorted((tri[k], tri[(k + 1) % 3])))
            o = seen.setdefault(e, t)
            if o == t or n[o] @ n[t] > np.cos(np.radians(sharp)) or n[o] @ (mid[t] - mid[o]) > 0:
                continue
            a, b = V[T[t][k]], V[T[t][(k + 1) % 3]]
            m = max(2, int(np.linalg.norm(b - a) / 1.2))
            out.append(a + (b - a) * np.linspace(0, 1, m)[:, None])
    return np.concatenate(out) if out else np.zeros((0, 3))


def worn(g, chips, decals=(), tint=None, on=('paint',)):
    """Sets g.touch. `chips`: material -> (colour, width in px): its edges rubbed and chipped to that colour. `decals`: (mask 0..1,
    side, x, v, px per mask pixel, colour): side 'left', 'right' (v: the row) or 'top' (v: across the gun); x, v is its middle.
    `tint`: material -> f(x, y, c) -> a colour to take the paint to, and how far. `on`: the materials markings are put on."""
    mats = [p['mat'] for p in g.pieces]
    noise = _noise(8)

    def touch(col, pos, p_i, V, T, pid):
        col = col.copy()
        x, y, c = pos[:, 0], -pos[:, 1], pos[:, 2]
        n1, n2, n3 = noise(pos, 5.0), noise(pos + 91, 17.0), noise(pos + 37, 2.2)
        for i, mat in enumerate(mats):
            m = p_i == i
            if not m.any():
                continue
            if tint and mat in tint:
                to, k = tint[mat](x[m], y[m], c[m])
                col[m] = col[m] * (1 - k[:, None]) + to * k[:, None] * (0.8 + 0.4 * n2[m][:, None])
        for mask, side, x0, v0, s, colour, strength in decals:
            h, w = mask.shape
            if side == 'top':                                          # (read from behind the gun: up the picture is forwards)
                a, b, k = (c - v0) / s + w / 2, -(x - x0) / s + h / 2, y < g.Y0 - 60
            else:                                                      # (from the right the muzzle is at the right, from the left at the left)
                f = 1 if side == 'right' else -1
                a, b, k = f * (x - x0) / s + w / 2, (y - v0) / s + h / 2, c * f > 0
            hit = nd.map_coordinates(mask, [b, a], order=1, mode='constant') * k * np.array([mt in on for mt in mats])[p_i]
            hit = hit * strength * np.clip((n1 * 0.6 + n2 * 0.5 + n3 * 0.2 - 0.30) / 0.22, 0, 1)
            col = col * (1 - hit[:, None]) + np.array(colour) * hit[:, None]
        for i, mat in enumerate(mats):
            m = p_i == i
            if mat not in chips or not m.any():
                continue
            colour, width = chips[mat]
            e = edges(V, T[pid == i])
            if len(e):
                d = cKDTree(e).query(pos[m], distance_upper_bound=width * 7)[0]
                d = np.where(np.isfinite(d), d, 1e3)
                k = np.clip((width * (0.1 + 2.0 * n1[m] * (0.4 + n2[m])) - d) / 1.0, 0, 1) * 0.85            # the paint gone
                rub = 0.22 * np.exp(-d / (width * 2.2))                                                       # and rubbed thin next to it
                k = np.maximum(k, rub)[:, None]
                col[m] = col[m] * (1 - k) + np.array(colour) * (0.82 + 0.36 * n3[m][:, None]) * k
        return col
    g.touch = touch


def stencil(text, size=64, font=None):
    """Words as a mask, with the bridges a cut stencil has. font: a .ttf (a bold condensed one looks right)."""
    f = None
    for q in ([font] if font else []) + ['/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf', 'C:/Windows/Fonts/impact.ttf', 'DejaVuSansCondensed-Bold.ttf', 'LiberationSansNarrow-Bold.ttf']:
        try:
            f = ImageFont.truetype(q, size)
            break
        except OSError:
            continue
    f = f or ImageFont.load_default(size)
    x0, y0, x1, y1 = f.getbbox(text)
    im = Image.new('L', (x1 - x0 + 8, y1 - y0 + 8), 0)
    ImageDraw.Draw(im).text((4 - x0, 4 - y0), text, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255
    a[int(a.shape[0] * 0.48):int(a.shape[0] * 0.48) + max(2, size // 20)] = 0
    return a


def stripes(w, h, n, lean=1.0):
    """Slanted warning stripes as a mask."""
    yy, xx = np.mgrid[0:h, 0:w]
    return ((((xx + yy * lean) / w * n) % 1) < 0.5).astype(np.float32)


def patch(seed, base, rough=1.0, chips=(0.46, 0.463, 0.48)):
    """A patch of a plain material, where no picture has one big enough: clouded, finely brushed or grained, scratched and chipped."""
    r, n = np.random.default_rng(seed), 600
    f = lambda s: (lambda a: a / a.std())(nd.gaussian_filter(r.normal(0, 1, (n, n)), s, mode='wrap'))
    v = 0.022 * f(40) + 0.009 * f(9) + rough * (0.009 * f((0.6, 12)) + 0.007 * f((12, 0.6))) + (0.004 + 0.008 * (1 - rough)) * f(0.6 + (1 - rough))
    lay = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(lay)
    for _ in range(46):
        x, y, a, l = *r.uniform(0, n, 2), r.uniform(0, 2 * np.pi), r.uniform(14, 90)
        d.line([(x, y), (x + l * np.cos(a), y + l * np.sin(a))], fill=int(r.uniform(60, 210)), width=1)
    for _ in range(60):
        x, y, w = *r.uniform(0, n, 2), r.uniform(0.8, 2.6)
        d.ellipse([x - w, y - w, x + w, y + w], fill=int(r.uniform(80, 220)))
    k = (np.asarray(lay.filter(ImageFilter.GaussianBlur(0.7)), float) / 255)[..., None]
    v = np.array(base) * (1 + (v - 0.05 * np.clip(f(22) - 0.8, 0, 2)) / 0.33)[..., None]
    return Image.fromarray((np.clip(v * (1 - k) + np.array(chips) * k, 0, 1) * 255).astype(np.uint8)).resize((300, 300), Image.LANCZOS)
