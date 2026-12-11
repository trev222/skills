"""py outline.py <plain.glb> <turnaround.png> <out.png> [--part lo:hi] [--tall 1.80] [--swap]

A plain build laid over the design's turnaround, before any painting: a painting can't mend a shape.

The turnaround is four figures in a row on white, the same size, soles on one line: front, the unit's left side, back,
its right side (assets/prompts/turnaround_prompt.md). Ours is drawn at the sheet's own scale, by height from soles to
crown, and slid across to where the two outlines agree best.

  <out.png>            four columns (front, left side, back, right side) and three rows: the sheet, ours in clay, and our
                       outline in red over the sheet. Inside the sheet's figure: ours is too small there. Outside: too big.
  <out>_<view>.png     each overlay twice as large, with a grid: heights in cm above the soles, widths in cm from the middle
  and printed          how much the outlines overlap in each view, and the bands of height where ours is furthest out

  --part 0.82:1        only that share of the height, large, with a grid every 2 cm: the head (0.82:1), the boots (0:0.12).
                       Its outline is fitted by itself, so a head drawn a little high on the sheet still lies over ours.
  --tall 1.80          the sheet's figure is this tall, whatever ours is (else they are put at one height)
  --swap               the sheet has the two side views the other way round

Before trusting the sheet, hold it against the concept: a turnaround often draws the head bigger, and one-sided
details on the wrong side. Take sizes from the concept, shapes from the turnaround. And look at the clay from a quarter
in front, a quarter behind and above as well: a match from four flat sides can still be a box in the round.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

import repaint  # noqa: F401  (finds core.py)
from core import Model, View, render_view

NAMES = ('front', 'left', 'back', 'right')
YAW = {'front': 0, 'left': 90, 'back': 180, 'right': 270}         # the side each is seen from


def figures(sheet):
    """Where the four figures are: their ink (H,W), and for each its first and last column, crown row and sole row."""
    a = np.asarray(sheet.convert('RGB')).astype(int)
    edge = np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)])
    paper = np.median(edge, 0)
    ink = np.abs(a - paper).max(2) > 22
    ink = ndimage.binary_opening(ink, iterations=1)
    col = ink.sum(0)
    xs = np.nonzero(col > 3)[0]
    if not len(xs):
        sys.exit('nothing is drawn on that sheet')
    runs = [r for r in np.split(xs, np.nonzero(np.diff(xs) > 6)[0] + 1) if len(r) >= 0.02 * a.shape[1]]
    while len(runs) < 4:                                          # two figures that touch: cut the widest run where it is thinnest
        i = max(range(len(runs)), key=lambda k: len(runs[k]))
        r = runs[i]
        third = len(r) // 3
        cut = r[third] + int(np.argmin(col[r[third]:r[-third]]))
        runs[i:i + 1] = [r[r < cut], r[r > cut]]
    if len(runs) > 4:
        sys.exit(f'{len(runs)} figures found on the sheet, not four: crop it to the turnaround alone')
    out = []
    for r in runs:
        sub = ink[:, r[0]:r[-1] + 1]
        wide = np.nonzero(sub.sum(1) > 0.02 * a.shape[0])[0]      # (rows wider than an aerial or a horn)
        out.append((int(r[0]), int(r[-1]), int(wide[0]), int(wide[-1])))
    return ink, out


def ours(m, yaw, s, w, h, foot, middle=0.0):
    """Our model seen from a side at s pixels a metre in a w x h cell: its clay, and its outline filled in.
    foot: how far up the cell its lowest point is. Its own x=z=0 is at the cell's middle column plus `middle`."""
    r = math.radians(yaw)
    v = View('v', (-math.sin(r), 0.0, -math.cos(r)), np.zeros(3), s, (0, 0, w, h))
    v.center = v.up * (float(m.pos[:, 1].min()) + (h / 2 - foot) / s) - v.right * (middle / s)
    clay, mask = render_view(m, v, clay=(0.74, 0.74, 0.76))
    return Image.fromarray((np.clip(clay, 0, 1) * 255).astype(np.uint8)), mask > 0.5


def iou(a, b):
    return (a & b).sum() / max((a | b).sum(), 1)


def slide(mask, ref, reach, dys=(0,)):
    """The shift (dx, dy) of mask that lies best over ref."""
    best = (-1, 0, 0)
    for step in (6, 1):
        _, cx, cy = best if step == 1 else (0, 0, 0)
        for dy in (dys if step == 6 else range(cy - 3, cy + 4) if len(dys) > 1 else (0,)):
            for dx in range(cx - (reach if step == 6 else 6), cx + (reach if step == 6 else 6) + 1, step):
                q = iou(ndimage.shift(mask, (dy, dx), order=0), ref) if step == 6 and dy else iou(np.roll(np.roll(mask, dx, 1), dy, 0), ref)
                if q > best[0]:
                    best = (q, dx, dy)
    return best


def main():
    argv = sys.argv[1:]
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i] in ('--part', '--tall')}
    args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1] in ('--part', '--tall'))]
    if len(args) != 3:
        sys.exit(__doc__.split('\n')[0])
    glb, sheet_path, out = args
    sheet = Image.open(sheet_path).convert('RGB')
    ink, figs = figures(sheet)
    if '--swap' in argv:
        figs = [figs[0], figs[3], figs[2], figs[1]]
    m = Model(glb)
    lo, hi = (float(x) for x in opt['part'].split(':')) if 'part' in opt else (0.0, 1.0)

    # ---- one scale for all: the sheet's height from crown to soles against ours (over rows wider than an aerial)
    _, mk = ours(m, 0, 500.0, 900, 1300, 60)
    wide = np.nonzero(mk.sum(1) > 0.02 * mk.any(1).sum())[0]
    tall = (wide[-1] - wide[0]) / 500.0
    sheet_tall = float(np.median([f[3] - f[2] for f in figs]))
    s = sheet_tall / float(opt.get('tall', tall))
    print(f'ours is {tall:.3f} m from crown to soles; the sheet\'s figures are ' + ', '.join(str(f[3] - f[2]) for f in figs) + f' px: {s:.0f} px a metre')
    if max(f[3] - f[2] for f in figs) - min(f[3] - f[2] for f in figs) > 0.03 * sheet_tall:
        print('  (the sheet\'s own figures differ in height by more than 3%: measure from the front view first)')

    band = (hi - lo) * sheet_tall
    zoom = 1 if 'part' not in opt else max(1, int(round(560 / band)))
    pad = 24
    span = []                                                                # each figure's own columns within the part
    for x0, x1, crown, sole in figs:
        c = np.nonzero(ink[max(0, sole - int(hi * sheet_tall)):sole - int(lo * sheet_tall) + 1, x0:x1 + 1].any(0))[0]
        span.append((x0 + int(c[0]), x0 + int(c[-1])) if len(c) else (x0, x1))
    half = max((b - a) // 2 for a, b in span) + (60 if 'part' not in opt else max(16, int(0.06 * s)))
    W, H = 2 * half, int(round(band)) + 2 * pad
    rows = [[], [], []]
    for name, (x0, x1, crown, sole), (p0, p1) in zip(NAMES, figs, span):
        mid = (p0 + p1) // 2
        low = sole - int(round(lo * sheet_tall)) + pad                       # the cell's last row on the sheet
        box = (mid - half, low - H, mid + half, low)
        canvas = Image.new('RGB', sheet.size, tuple(int(v) for v in np.median(np.asarray(sheet)[:6].reshape(-1, 3), 0)))
        keep = Image.new('L', sheet.size, 0)
        keep.paste(255, (max(x0 - 4, 0), 0, x1 + 5, sheet.size[1]))          # (its neighbours left out)
        canvas.paste(sheet, (0, 0), keep)
        ref = Image.new('RGB', (W, H), canvas.getpixel((0, 0)))
        ref.paste(canvas, (-box[0], -box[1]))
        rm = np.zeros((H, W), bool)
        X0, X1, Y0, Y1 = max(x0, box[0]), min(x1 + 1, box[2]), max(0, box[1]), min(sheet.size[1], box[3])
        rm[Y0 - box[1]:Y1 - box[1], X0 - box[0]:X1 - box[0]] = ink[Y0:Y1, X0:X1]
        rm = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(rm, 8), iterations=2))[8:-8, 8:-8]
        foot = pad - lo * sheet_tall
        _, om = ours(m, YAW[name], s, W, H, foot)
        om = ndimage.binary_fill_holes(om)
        # the part alone is compared (not the rows beyond it that the cell's margin shows)
        use = np.zeros((H, 1), bool)
        use[pad:H - pad] = True
        q, dx, dy = slide(om & use, rm & use, half - 8, (0,) if 'part' not in opt else range(-24, 25, 6))
        S = s * zoom
        clay, om2 = ours(m, YAW[name], S, W * zoom, H * zoom, (foot - dy) * zoom, dx * zoom)
        ref2 = ref.resize((W * zoom, H * zoom), Image.LANCZOS)
        rm2 = np.asarray(Image.fromarray(rm).resize((W * zoom, H * zoom))) > 0
        edge = om2 & ~ndimage.binary_erosion(om2, iterations=2)
        over = (np.asarray(ref2).astype(float) * 0.6 + 255 * 0.4).astype(np.uint8)
        over[edge] = (230, 20, 20)
        over = Image.fromarray(over)
        for row, im in zip(rows, (ref2, clay, over)):
            row.append(im)
        # where we are out, band by band of height
        step = 0.05 if 'part' not in opt else 0.02
        said = []
        for k in range(int((hi - lo) * tall / step) + 1):
            y = (H - pad) * zoom - int((k + 0.5) * step * S)
            if not 0 <= y < H * zoom:
                continue
            sl = slice(max(0, y - int(step * S / 4)), y + int(step * S / 4) + 1)
            a, b = np.nonzero(om2[sl].any(0))[0], np.nonzero(rm2[sl].any(0))[0]
            if len(a) and len(b):
                said.append((max(abs(a[0] - b[0]), abs(a[-1] - b[-1])) / S * 100, lo * tall + (k + 0.5) * step, (b[0] - a[0]) / S * 100, (a[-1] - b[-1]) / S * 100))
        said.sort(reverse=True)
        print(f'{name:6s} overlap {q:.3f}' + (f', slid {dy / s * 100:+.1f} cm down' if dy else '') +
              '; furthest out: ' + '; '.join(f'at {h * 100:.0f} cm up, {l:+.1f} on the picture\'s left, {r:+.1f} on its right' for _, h, l, r in said[:3]) + ' (cm, + = ours is bigger)')
        # the large overlay with its grid
        k2 = 2 if zoom == 1 else 1
        big = over.resize((W * zoom * k2, H * zoom * k2), Image.LANCZOS)
        d = ImageDraw.Draw(big)
        P = S * k2
        cm = 10 if 'part' not in opt else 2
        base = (H - pad) * zoom * k2 + lo * sheet_tall * zoom * k2
        for k in range(0, 400 // cm):
            y = base - k * cm / 100 * P
            if 0 <= y < big.size[1]:
                d.line([(0, y), (big.size[0], y)], fill=(0, 0, 200) if k % 5 == 0 else (120, 120, 255))
                d.text((3, y - 12), str(k * cm), fill=(0, 0, 160))
        for k in range(-100 // cm, 100 // cm + 1):
            x = big.size[0] / 2 + dx * zoom * k2 + k * cm / 100 * P
            if 0 <= x < big.size[0]:
                d.line([(x, 0), (x, big.size[1])], fill=(200, 0, 0) if k == 0 else (255, 160, 160))
                d.text((x + 3, 3), str(k * cm), fill=(160, 0, 0))
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        big.save(os.path.splitext(out)[0] + f'_{name}.png')
    board = Image.new('RGB', (W * zoom * 4, H * zoom * 3), 'white')
    for i, row in enumerate(rows):
        for j, im in enumerate(row):
            board.paste(im, (j * W * zoom, i * H * zoom))
    board.save(out)
    print('wrote', out)


if __name__ == '__main__':
    main()
