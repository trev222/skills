# python fit.py <views.json> <mask.png> <painted.png> [overlay.png]: how well the painted figures sit on the model's.
import sys, numpy as np
from PIL import Image
from scipy import ndimage
from core import load_views
views, W, H = load_views(sys.argv[1])
mask = np.asarray(Image.open(sys.argv[2]).convert('L').resize((W, H)), np.float32) / 255 > 0.5
img = np.asarray(Image.open(sys.argv[3]).convert('RGB').resize((W, H), Image.LANCZOS), np.float32) / 255
fg = ndimage.binary_fill_holes(img.min(2) < 0.93)
for v in views:
    x, y, w, h = v.cell
    a, b = mask[y:y + h, x:x + w], fg[y:y + h, x:x + w]
    iou = (a & b).sum() / max(1, (a | b).sum())
    best = (iou, 0, 0)
    for dx in range(-8, 9):
        for dy in range(-8, 9):
            bb = np.roll(np.roll(b, dx, 1), dy, 0)
            i = (a & bb).sum() / max(1, (a | bb).sum())
            if i > best[0]: best = (i, dx, dy)
    ya, yb = np.nonzero(a.any(1))[0], np.nonzero(b.any(1))[0]
    xa, xb = np.nonzero(a.any(0))[0], np.nonzero(b.any(0))[0]
    print(f'{v.name:12s} overlap {iou:.3f}  best {best[0]:.3f} at shift {best[1]:+d},{best[2]:+d}  model covered by paint {(a & b).sum() / a.sum():.3f}  box model x{xa[0]}-{xa[-1]} y{ya[0]}-{ya[-1]} paint x{xb[0]}-{xb[-1]} y{yb[0]}-{yb[-1]}')
if len(sys.argv) > 4:
    o = img.copy()
    edge = mask ^ ndimage.binary_erosion(mask, iterations=1)
    o[edge] = (0, 1, 0)
    Image.fromarray((o * 255).astype(np.uint8)).save(sys.argv[4])
