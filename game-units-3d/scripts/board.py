"""py board.py <out.png> <concept.png> <turnaround.png> [more.png ...]: pictures side by side at one height, on white.

The design picture the painter is given: the concept on the left, the four-side turnaround on its right. With it the
paintings fit the model better than with the concept alone (0.94 to 0.97 overlap against 0.92 to 0.94), and the backs are
painted as designed instead of guessed. Also for putting a result beside its design. --high 1024 is the height.
"""
import os
import sys

from PIL import Image

a = sys.argv[1:]
high = int(a[a.index('--high') + 1]) if '--high' in a else 1024
paths = [x for i, x in enumerate(a) if not x.startswith('--') and not (i and a[i - 1] == '--high')]
if len(paths) < 3:
    sys.exit('usage: board.py <out.png> <concept.png> <turnaround.png> [more.png ...] [--high 1024]')
ims = []
for p in paths[1:]:
    im = Image.open(p).convert('RGBA')
    flat = Image.new('RGB', im.size, 'white')
    flat.paste(im, (0, 0), im)
    ims.append(flat.resize((round(im.width * high / im.height), high), Image.LANCZOS))
gap = 24
out = Image.new('RGB', (sum(i.width for i in ims) + gap * (len(ims) - 1), high), 'white')
x = 0
for im in ims:
    out.paste(im, (x, 0))
    x += im.width + gap
os.makedirs(os.path.dirname(os.path.abspath(paths[0])), exist_ok=True)
out.save(paths[0])
print(f'{paths[0]}: {out.width} x {out.height}')
