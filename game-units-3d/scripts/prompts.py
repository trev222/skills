"""py prompts.py <unit folder> <unit> <design.png or nothing> [kit]: the painter's prompts, written from assets/prompts.

Body and head (or, with `kit`, a class's kit). What each flat colour of the plain model is gets filled in from the build
itself: the colour in words, the part class, and the names of the pieces made of it. The <<EDIT>> parts are yours: what to paint.
A prompt that is already there is left alone. (The prompt for the sheet from above is repaint-3d's, written when it is needed.)
"""
import colorsys
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def word(h):
    """A colour as one would call it."""
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    H, L, _ = colorsys.rgb_to_hls(r, g, b)
    chroma = max(r, g, b) - min(r, g, b)
    tone = 'black' if L < 0.16 else 'very dark' if L < 0.30 else 'dark' if L < 0.38 else 'mid' if L < 0.62 else 'light' if L < 0.80 else 'pale'
    if chroma < 0.075:
        return 'black' if L < 0.16 else 'near white' if L > 0.93 else f'{tone} {"" if chroma < 0.035 else "warm " if r > b else "cool "}grey'
    names = [(15, 'red'), (42, 'orange'), (68, 'yellow'), (95, 'yellow-green'), (160, 'green'), (200, 'cyan'), (255, 'blue'), (290, 'violet'), (335, 'pink'), (361, 'red')]
    hue = next(n for lim, n in names if H * 360 < lim)
    if chroma < 0.16:
        hue = {'yellow': 'olive', 'orange': 'tan', 'red': 'brownish', 'yellow-green': 'greenish'}.get(hue, hue + 'ish' if hue != 'blue' else 'bluish') + ('' if hue in ('yellow', 'orange') else ' grey')
        return f'{tone} {hue}'
    if hue == 'orange' and L < 0.58:
        hue = 'brown'
    return f'{"bright" if chroma > 0.5 and L > 0.4 else tone} {hue}'


def legend(plain, first=0):
    """What is what on the sheet: 'light grey = armour (front plate, pauldrons ...)', the biggest first; only pieces from number `first` on."""
    stem = os.path.splitext(plain)[0]
    key = json.load(open(stem + '_key.json'))
    info = json.load(open(stem + '.json'))
    parts = np.load(stem + '_parts.npz')
    out, used = [], {}
    for h, e in key.items():
        sel = (parts['cls'] == info['classes'].index(e['name'])) & (parts['piece'] >= first)
        if not sel.any():
            continue
        names = []
        for p in np.unique(parts['piece'][sel]):
            n = re.sub(r'(_[lr]|[_ ]?\d+)+$', '', info['pieces'][p]).replace('_', ' ')
            if n not in names and n != '?':
                names.append(n)
        w = word(h)
        used[w] = used.get(w, 0) + 1
        out.append((int(sel.sum()), w, e['name'] + (', a light that glows' if e.get('glow') else ''), names))
    out.sort(key=lambda x: -x[0])
    twice = [w for w, n in used.items() if n > 1]
    if twice:
        print('two part classes look alike to a painter (' + ', '.join(twice) + '): give one another colour with define(), or say in the prompt which is which')
    return '; '.join(f'{w} = {c}' + (f' ({", ".join(n[:9])})' if n else '') for _, w, c, n in out)


if __name__ == '__main__':
    run, unit = sys.argv[1:3]
    design = next((a for a in sys.argv[3:] if a not in ('kit', '')), '')
    kit = 'kit' in sys.argv[3:]
    plain = os.path.join(run, 'plain', unit + '.glb')
    first = 0
    if kit:                                                   # (the kit's pieces: those kit.png was made of)
        first = json.load(open(os.path.join(run, 'kit.json')))['body']
    made = []
    for k in ('kit',) if kit else ('body', 'head'):
        to = os.path.join(run, f'{k}_prompt.md')
        if os.path.exists(to):
            continue
        s = open(os.path.join(HERE, '..', 'assets', 'prompts', f'unit_{k}_prompt.md')).read()
        if not design:
            s = '\n'.join(l for l in s.split('\n') if '{DESIGN}' not in l)
        s = s.replace('{DESIGN}', design).replace('{NAME}', unit).replace('{COLOURS}', legend(plain, first))
        if kit:
            v = json.load(open(os.path.join(run, 'kit.json')))
            s = s.replace('{SHAPE}', f'{"portrait" if v["H"] > v["W"] else "square" if v["H"] == v["W"] else "landscape"} image, exactly {v["W"]} x {v["H"]}')
        open(to, 'w').write(s)
        made.append(os.path.basename(to))
    if made:
        print('wrote', ', '.join(made), 'in', run)
