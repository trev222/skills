"""A gun, from a picture of it to the files a game loads. No image model after the picture itself.

  py gun.py level <figure.png> <out.png> --box x0,y0,x1,y1 [--turn left|right|none] [--flip] [--fine 0.0] [--times 3]
        the gun cut out of a picture (a soldier holding it, its whole flat side to us) and laid level: muzzle right, top up.
        --box: round the gun, in the picture's pixels. --turn left: it pointed down (a quarter turn anticlockwise); right: it pointed up;
        none: it lay level already. --flip: its top came out at the bottom, so it is mirrored (both its sides are painted from the one
        picture anyway; only lettering would read backwards). --fine: a few degrees more, anticlockwise. It is made --times larger: the trace is in those pixels
  py gun.py grid <level.png> <out.png> x0 y0 x1 y1 [zoom 3]
        part of the level picture enlarged, with its own pixels marked: to read corners off
  py gun.py full <gun script> <out.glb> [--size 2048] [--png]
        the gun its script's full() builds (a gunkit.Gun), painted from its picture. <out>_trace.png: the trace in red over the picture
        (blue: the picture has gun there and the trace has none; yellow: the picture can't be used there, its material's patch is)
  py gun.py light <gun script> <full.glb> <out.glb> [--size 1024] [--png]
        its script's light() (a lowkit.Low) wearing the full gun's look: 1,200 to 2,500 triangles and a normal map
  py look.py <gun.glb> <out.png> [--views right,left,fr,rl,top] [--clay] [--with <other.glb>]     what came out, from several sides

A gun's script (examples/rifle.py is a whole one):      from gunkit import *
  def full():    g = Gun('rifle', 'rifle_level.png', S=.., X0=.., Y0=.., ground=[...]); g.add(shape, 'steel', 'receiver'); ...; return g
  def light():   import lowkit as L; g = L.Low('rifle'); g.add(L.prism(...), 'receiver', only=('receiver', 'screw')); ...; return g
The picture is looked for beside the script.
"""
import importlib.util
import os
import sys

from PIL import Image, ImageDraw


def load(path):
    spec = importlib.util.spec_from_file_location('the_gun', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def level(src, out, box, turn, fine, times, flip=False):
    im = Image.open(src).convert('RGB')
    if fine:
        im = im.rotate(fine, resample=Image.BICUBIC, center=((box[0] + box[2]) / 2, (box[1] + box[3]) / 2))
    im = im.crop(box)
    if turn != 'none':
        im = im.transpose({'left': Image.ROTATE_90, 'right': Image.ROTATE_270}[turn])
    if flip:
        im = im.transpose(Image.FLIP_TOP_BOTTOM)
    im = im.resize((im.width * times, im.height * times), Image.LANCZOS)      # (not sharpened: gunbake does that)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out)
    print(f'{out}: {im.width} x {im.height}')


def grid(src, out, x0, y0, x1, y1, zoom=3):
    im = Image.open(src).convert('RGB')
    step = 20 if (x1 - x0) <= 600 else 50
    g = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * zoom, (y1 - y0) * zoom), Image.BICUBIC)
    d = ImageDraw.Draw(g)
    for x in range(-(-x0 // step) * step, x1, step):
        big = x % 100 == 0
        d.line([((x - x0) * zoom, 0), ((x - x0) * zoom, g.height)], fill=(255, 60, 60) if big else (255, 255, 0), width=2 if big else 1)
        if x % (step * 2) == 0:
            d.text(((x - x0) * zoom + 2, 1), str(x), fill=(255, 0, 0))
    for y in range(-(-y0 // step) * step, y1, step):
        big = y % 100 == 0
        d.line([(0, (y - y0) * zoom), (g.width, (y - y0) * zoom)], fill=(255, 60, 60) if big else (255, 255, 0), width=2 if big else 1)
        d.text((1, (y - y0) * zoom + 1), str(y), fill=(255, 0, 0))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    g.save(out)
    print(f'{out}: {g.width} x {g.height}')


def main():
    argv = sys.argv[1:]
    flags = ('--box', '--turn', '--fine', '--times', '--size')
    opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i] in flags}
    a = [x for i, x in enumerate(argv) if not x.startswith('--') and not (i and argv[i - 1] in flags)]
    cmd = a[0] if a else ''
    if cmd == 'level' and len(a) == 3 and 'box' in opt:
        return level(a[1], a[2], tuple(int(v) for v in opt['box'].split(',')), opt.get('turn', 'left'), float(opt.get('fine', 0)), int(opt.get('times', 3)), '--flip' in argv)
    if cmd == 'grid' and len(a) in (7, 8):
        return grid(a[1], a[2], *[int(v) for v in a[3:]])
    if cmd not in ('full', 'light') or len(a) != (3 if cmd == 'full' else 4):
        sys.exit(__doc__)
    import gunbake
    gunbake.BASE, gunbake.PNG = os.path.dirname(os.path.abspath(a[1])), '--png' in argv
    m = load(a[1])
    g = m.full()
    if cmd == 'full':
        print(f'{g.name}: {g.S:.0f} px/m, {sum(p["shape"].num_tri() for p in g.pieces)} triangles before the buried ones go')
        gunbake.bake(g, a[2], int(opt.get('size', 2048)), os.path.splitext(a[2])[0] + '_trace.png')
    else:
        import gunlow
        gunlow.bake(g, m.light(), a[2], a[3], int(opt.get('size', 1024)))


if __name__ == '__main__':
    main()
