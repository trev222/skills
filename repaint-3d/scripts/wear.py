# python wear.py <character.glb> <piece.json> <out.glb> [--paint <painted piece.glb>] [--side both|l|r]
#
# Puts a piece on a rigged character: a hat made by hat.py, or a shoulder piece made by shoulder.py.
# The piece is built again round THIS character (the same kind and numbers, read from the json), so
# it fits whoever wears it, and it is added to the character's file as a part of its own: a hat
# turns with the head joint, a shoulder guard's cap goes with the collar bone and its plates with
# the upper arm, a mantle goes with the skin under it.
#   without --paint   the hat in its plain colours: to see the shape on the head before a painting
#                     is spent on it
#   with --paint      the painted hat (out.glb of hat.sh or prop.sh, made from that same json):
#                     its picture and layout are kept, and each of its corners moves to where the
#                     hat built for this head has it. One painting serves every head.
# --side (a shoulder guard only: plates, battlements, leaves): which shoulders get it. Left out, both.
# It was built and painted on the left; the right one is its mirror image, fitted to the right arm.
# The character's own shape, skeleton and paint are untouched. Wearing a second hat replaces nothing:
# start from the character without one.
# Hair worn as a part of its own (wearhair.py, hair.sh: the part whose material is named `hair`) goes
# under the hat: the hat is built round the bare head, so a helmet sits close and round; hair that
# would stand through it is drawn in to lie just inside it, and hair the hat covers wholly is left
# out of the file. Hair below the rim is untouched, so it comes out from under the hat. Put the
# hair on first, then the hat.
import json
import sys
import numpy as np
from scipy.spatial import cKDTree
from core import Model
from glbio import Glb
from hat import build, normals, tuck

argv = sys.argv[1:]
opt = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith('--')}
args = [a for i, a in enumerate(argv) if not a.startswith('--') and not (i and argv[i - 1].startswith('--'))]
if len(args) < 3:
    sys.exit('usage: wear.py <character.glb> <piece.json> <out.glb> [--paint <painted piece.glb>] [--side both|l|r]')
src, hat_json, dst = args[:3]
spec = json.load(open(hat_json))
what = 'hat' if 'hat' in spec else 'shoulder' if 'shoulder' in spec else None
assert what, f'{hat_json} was not written by hat.py or shoulder.py (it has no "hat" or "shoulder" entry)'
m = Model(src)
g = m.glb; j = g.json
made = np.concatenate([np.array(p['pos'], float).reshape(-1, 3) for p in spec['parts']])    # the piece as it was painted
# each time the piece is worn: its parts built round this character, each part's joints (None: all
# on the head joint), and whether it is the mirror image of the piece as painted
if what == 'hat':
    parts, H = build(m, spec['hat']['kind'], spec['hat']['around'], spec['hat']['clear'])
    worn = [(parts, None, False)]
else:
    import shoulder
    kind = spec['shoulder']['kind']
    sides = ['l'] if shoulder.KINDS[kind] == 'mantle' else {'both': ['l', 'r'], 'l': ['l'], 'r': ['r']}[opt.get('side', 'both')]
    worn = [(*shoulder.build(g, kind, spec['shoulder']['clear'], side), side == 'r') for side in sides]
    parts = worn[0][0]
for wp, _, _ in worn:
    assert sum(len(p[4]) for p in wp) == len(made), 'the piece in the json and the piece built now do not have the same corners'
mine = np.concatenate([p[4] for p in parts])                                                # the same corners, round this character

node = next(n for n in j['nodes'] if 'skin' in n and 'mesh' in n)
mesh = j['meshes'][node['mesh']]
body = mesh['primitives'][0]
jtype = g.acc(body['attributes']['JOINTS_0']).dtype
wacc = j['accessors'][body['attributes']['WEIGHTS_0']]
wfull = 1.0 if wacc['componentType'] == 5126 else float(np.iinfo(g.acc(body['attributes']['WEIGHTS_0']).dtype).max)


def lin(c):
    c = np.array([(c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def add_part(P, N, UV, tris, material, skin=None):
    """One more part of the character's mesh: all of it on the head joint, or each corner on the joints given."""
    n = len(P)
    if skin is None:
        jo = np.zeros((n, 4), jtype); jo[:, 0] = H.joint
        we = np.zeros((n, 4)); we[:, 0] = wfull
    else:
        jo = skin[0].astype(jtype)
        we = skin[1] * wfull
        if wfull > 1:                                        # whole numbers that still add up to the full weight
            we = np.round(we); we[np.arange(n), we.argmax(1)] += wfull - we.sum(1)
        jo = np.where(we > 0, jo, 0)
    attrs = {'POSITION': P, 'NORMAL': N, 'TEXCOORD_0': UV, 'JOINTS_0': jo, 'WEIGHTS_0': we}
    if '_GARMENT' in body['attributes']:
        attrs['_GARMENT'] = np.ones((n, 1))
    prim = {'attributes': {k: body['attributes'][k] for k in attrs}, 'material': material}
    if 'mode' in body:
        prim['mode'] = body['mode']
    g.set_prim(prim, attrs, tris.astype(np.uint32))
    mesh['primitives'].append(prim)


def add_image(data, mime):
    while len(g.bin) % 4: g.bin.append(0)
    j['bufferViews'].append({'buffer': 0, 'byteOffset': len(g.bin), 'byteLength': len(data)})
    g.bin.extend(data)
    j.setdefault('images', []).append({'bufferView': len(j['bufferViews']) - 1, 'mimeType': mime})
    j.setdefault('textures', []).append({'source': len(j['images']) - 1})
    return len(j['textures']) - 1


j.setdefault('materials', [])
# ---- hair worn as a part of its own goes under the hat ----
shell = [p for p in parts if p[0] in ('crown', 'band')] if what == 'hat' else []     # (a scarf's hanging ends cover nothing)
offs = np.cumsum([0] + [len(p[4]) for p in shell])
if shell:
    shell_P = np.concatenate([p[4] for p in shell]); shell_T = np.concatenate([p[5] + o for p, o in zip(shell, offs)])
for prim in [p for p in mesh['primitives'] if shell and 'material' in p and j['materials'][p['material']].get('name') == 'hair']:
    at = {k: g.acc(a) for k, a in prim['attributes'].items()}
    tri = g.acc(prim['indices']).reshape(-1, 3).astype(np.int64)
    n0 = len(at['POSITION'])
    Q, tri2, (ea, eb, et) = tuck(H, shell_P, shell_T, at['POSITION'].astype(np.float64), tri)
    if not len(tri2):
        mesh['primitives'].remove(prim)
        print('hair: all of it is under the hat, left out')
        continue
    moved = int((np.linalg.norm(Q[:n0] - at['POSITION'], axis=1) > 1e-6).sum())
    for k, v in at.items():                                  # what the corners made along the rim carry
        if k == 'POSITION':
            continue
        if k in ('NORMAL', 'TEXCOORD_0'):
            new = v[ea] * (1 - et)[:, None] + v[eb] * et[:, None]
            if k == 'NORMAL':
                new = new / np.maximum(np.linalg.norm(new, axis=1, keepdims=True), 1e-12)
        else:                                                # (joints and their weights: the nearer end's, both from the same end)
            new = np.where((et < 0.5).reshape(-1, *[1] * (v.ndim - 1)), v[ea], v[eb])
        at[k] = np.concatenate([v, new.astype(v.dtype)])
    at['POSITION'] = Q
    used = np.zeros(len(Q), bool); used[tri2] = True
    g.set_prim(prim, {k: v[used] for k, v in at.items()}, (np.cumsum(used) - 1)[tri2].astype(np.uint32))
    print(f'hair under the hat: {moved} corners drawn in, {len(ea)} made along the rim, {len(tri2)} of {len(tri)} triangles left')
if 'paint' in opt:
    hg = Glb(opt['paint']); hj = hg.json
    hp = hj['meshes'][0]['primitives'][0]
    P0 = hg.acc(hp['attributes']['POSITION']).astype(np.float64)
    d, idx = cKDTree(made).query(P0)
    assert d.max() < 2e-4, f'{opt["paint"]} is not the piece of {hat_json}: a corner lies {d.max() * 1000:.1f} mm from any of its corners'
    tris0 = hg.acc(hp['indices']).reshape(-1, 3).astype(np.int64)
    hm = hj['materials'][hp.get('material', 0)]
    pbr = dict(hm.get('pbrMetallicRoughness', {}))

    def carry(tex):
        im = hj['images'][hj['textures'][tex['index']]['source']]
        v = hj['bufferViews'][im['bufferView']]; o = v.get('byteOffset', 0)
        return {'index': add_image(bytes(hg.bin[o:o + v['byteLength']]), im.get('mimeType', 'image/png'))}
    for key in ('baseColorTexture', 'metallicRoughnessTexture'):
        if key in pbr:
            pbr[key] = carry(pbr[key])
    j['materials'].append({'name': what, 'pbrMetallicRoughness': pbr, 'doubleSided': True})
    for wp, skins, mirror in worn:
        mine = np.concatenate([p[4] for p in wp])
        tris = tris0[:, ::-1] if mirror else tris0            # (a mirror image's faces run the other way round)
        P = mine[idx]
        # smooth light across the layout's seams: corners that were one corner share a normal
        fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]])
        acc = np.zeros_like(mine)
        for k in range(3):
            np.add.at(acc, idx[tris[:, k]], fn)
        N = acc[idx]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
        skin = None if skins is None else (np.concatenate([s[0] for s in skins])[idx], np.concatenate([s[1] for s in skins])[idx])
        add_part(P, N, hg.acc(hp['attributes']['TEXCOORD_0']), tris, len(j['materials']) - 1, skin)
        if what == 'hat':
            print(f'painted hat: {len(P)} corners, {len(tris)} triangles, moved to this head (the furthest by {np.linalg.norm(P - P0, axis=1).max() * 100:.1f} cm)')
        else:
            print(f'painted {kind}{", the mirror image on the right" if mirror else ""}: {len(P)} corners, {len(tris)} triangles')
else:
    first = len(j['materials'])
    for name, colour, metal, rough, P, tris in parts:
        j['materials'].append({'name': what + '_' + name, 'doubleSided': True,
                               'pbrMetallicRoughness': {'baseColorFactor': [*lin(colour).round(4).tolist(), 1], 'metallicFactor': metal, 'roughnessFactor': rough}})
        if what == 'hat':
            add_part(P, normals(P, tris), np.zeros((len(P), 2)), tris, len(j['materials']) - 1)
    for wp, skins, _ in worn if what != 'hat' else []:
        for k, (name, colour, metal, rough, P, tris) in enumerate(wp):
            add_part(P, shoulder.normals(P, tris), np.zeros((len(P), 2)), tris, first + k, skins[k])
    print(f'plain {what if what == "hat" else kind}: {len(parts)} parts in their plain colours')
g.save(dst)
if what == 'hat':
    print(f'the {spec["hat"]["kind"]} sits from y {mine[:, 1].min():.3f} to {mine[:, 1].max():.3f} (this head: brow line {H.brow:.3f}, top {H.top:.3f})')
else:
    print(f'the {kind} is worn on {"both shoulders" if len(worn) == 2 or shoulder.KINDS[kind] == "mantle" else "the " + ("right" if worn[0][2] else "left") + " shoulder"}')
print('wrote', dst)
