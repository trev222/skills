# python hairsheet.py <bald painted.glb> <out stem> [--drop 0.40] [--half 0.24] [--rise 0.07]
#
# The sheet the painter draws a hair style on: a bald, painted character's head and shoulders
# eight times at one scale, unlit, 1536 x 1024 in four columns and two rows:
#   FRONT         FRONT 3/4 (facing left)   LEFT PROFILE     REAR 3/4 (over her left shoulder)
#   BACK          RIGHT PROFILE             FRONT 3/4 (facing right)   from straight ABOVE (face down the panel)
# Unlike the other sheets the painter is asked to ADD something that stands off the model, so the
# outline grows. hair.py then finds the hair's shape from where the eight drawings agree, and
# wraps their paint onto it.
#
# --drop: how far below the head joint the panels reach (0.40 holds hair to the shoulder blades,
#         0.15 a bun or a crown of braids). The less, the larger the head is drawn.
# --half: half the width each panel holds, in metres.  --rise: room left above the bald crown.
# Writes <stem>_hair.png (the photographs), <stem>_hair_mask.png, <stem>_hair.json (the views).
# --again <views.json> <name>: photograph through views made earlier and write <stem>_<name>.png only
#          (the character wearing the hair hair.py built, for the painter to repaint it cleanly).
import sys, math
import numpy as np
from core import Model, View, render_sheet, save, save_views

args = sys.argv[1:]
if '--again' in args:
    from core import load_views
    i = args.index('--again')
    views, W, H = load_views(args[i + 1])
    sheet, _ = render_sheet(Model(args[0]), views, W, H, flat=True)
    save(sheet, f'{args[1]}_{args[i + 2]}.png')
    sys.exit()
opt = {args[i][2:]: float(args[i + 1]) for i in range(len(args) - 1) if args[i].startswith('--')}
path, stem = [a for i, a in enumerate(args) if not a.startswith('--') and not (i and args[i - 1].startswith('--'))][:2]
drop, half, rise = opt.get('drop', 0.40), opt.get('half', 0.24), opt.get('rise', 0.07)

m = Model(path)
J = {k.lower(): v for k, v in m.joints().items()}
head = next(v for k, v in J.items() if k.endswith('head'))
top = float(m.pos[:, 1].max()) + rise
bot = float(head[1]) - drop
cw, ch, pad = 384, 512, 6
s = min((cw - 2 * pad) / (2 * half), (ch - 2 * pad) / (top - bot))
c = np.array([0.0, (top + bot) / 2, float(head[2]) - 0.02])
q = math.sqrt(0.5)
DIRS = [('front', (0, 0, -1)), ('front_left', (-q, 0, -q)), ('left', (-1, 0, 0)), ('back_left', (-q, 0, q)),
        ('back', (0, 0, 1)), ('right', (1, 0, 0)), ('front_right', (q, 0, -q)), ('top', (0, -1, -0.0001))]
views = [View('hair_' + name, f, c, s, (i % 4 * cw, i // 4 * ch, cw, ch)) for i, (name, f) in enumerate(DIRS)]
W, H = 4 * cw, 2 * ch
sheet, mask = render_sheet(m, views, W, H, flat=True)
save(sheet, stem + '_hair.png'); save(np.repeat(mask[..., None], 3, 2), stem + '_hair_mask.png')
save_views(views, W, H, stem + '_hair.json', region=dict(y=[bot, top], half=half))
print(f'hair sheet: y {bot:.3f} to {top:.3f}, {half * 100:.0f} cm either side, {s:.0f} px/m')
