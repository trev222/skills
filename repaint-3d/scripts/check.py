# python check.py <model.glb>: can the repaint tools work on this model, and by which path?
# Run it first on any model that has not been through these tools before. It reads the file, says
# what it found, and ends with one line: CHARACTER (run.sh, hair.sh), PROP (prop.sh) or NOT YET with
# what to put right. Nothing is written.
import sys
import numpy as np
from glbio import Glb

path = sys.argv[1]
try:
    g = Glb(path)
except Exception as e:
    sys.exit(f'NOT YET: {path} could not be read as a binary glb ({e}). A .gltf with separate files must be packed into one .glb first.')
j = g.json
stop, warn = [], []
packed = [e for e in j.get('extensionsRequired', []) + j.get('extensionsUsed', []) if any(w in e.lower() for w in ('draco', 'meshopt'))]
if packed:
    sys.exit(f'NOT YET: the file is packed with {packed[0]}. Unpack it first (e.g. npx @gltf-transform/cli copy in.glb out.glb).')

prims = [p for me in j.get('meshes', []) for p in me['primitives']]
if not prims:
    sys.exit('NOT YET: no meshes in the file.')
tris = 0; pos = []
for p in prims:
    at = p['attributes']
    P = g.acc(at['POSITION']); pos.append(P)
    tris += (j['accessors'][p['indices']]['count'] if 'indices' in p else len(P)) // 3
pos = np.concatenate(pos)
lo, hi = pos.min(0), pos.max(0); size = hi - lo
print(f'{len(prims)} mesh part(s), {tris} triangles, {size[0]:.2f} wide x {size[1]:.2f} tall x {size[2]:.2f} deep')
mats = {p.get('material', 0) for p in prims}
has_pic = bool(j.get('materials')) and all('baseColorTexture' in j['materials'][m].get('pbrMetallicRoughness', {}) for m in mats)
if has_pic:
    m0 = j['materials'][sorted(mats)[0]]['pbrMetallicRoughness']['baseColorTexture']['index']
    print(f'colour picture: {"x".join(str(v) for v in g.image(j["textures"][m0]["source"]).size)}' + (f', {len(mats)} materials (a character\'s parts are merged onto the first)' if len(mats) > 1 else ''))
else:
    print('colour picture: none on at least one part (plain colours)')
whole = all('NORMAL' in p['attributes'] and 'TEXCOORD_0' in p['attributes'] and 'indices' in p for p in prims)

skins = j.get('skins', [])
if not skins:
    print('skeleton: none')
    print('PROP: use prop.sh (it reads the plain colours of the parts; a picture already on the piece is only averaged).')
    sys.exit()

names = [j['nodes'][n].get('name', '').lower() for n in skins[0]['joints']]
ibm = g.acc(skins[0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
J = {n: np.linalg.inv(m)[:3, 3] for n, m in zip(names, ibm)}
print(f'skeleton: {len(names)} joints' + (f' ({len(skins)} skins: only the first is used)' if len(skins) > 1 else ''))
head = next((n for n in names if n.endswith('head')), None)
if not head:
    stop.append('no joint whose name ends in "head" (the head sheet, the wrap and the hair tools all start from it): rename the head joint')
if not has_pic:
    stop.append('a character needs a base-colour picture on every part, even a plain one, for the photographs and for the new picture to replace')
if not whole:
    stop.append('every part needs normals, a picture layout (TEXCOORD_0) and indexed triangles')
if not all('JOINTS_0' in p['attributes'] for p in prims):
    stop.append('a part has no skin weights: every part of a character must hang on the skeleton')
limbs = [f'{b}_{s}' for b in ('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot') for s in 'lr']
missing = [n for n in limbs if n not in names]
if missing:
    warn.append(f'limb joints not found by these names: {", ".join(missing)}. The wrap still runs, but its care round arms and legs '
                f'(filling along a limb, no paint jumping from arm to ribs) is off, and mend.py, hands.py, people.py and skintone.py need them')
if not any(n.startswith('neck') for n in names):
    warn.append('no joint whose name starts with "neck": the neck sheet guesses the neck 11 cm under the head joint')
if not (0.5 < size[1] < 3.0):
    warn.append(f'{size[1]:.2f} tall. The tools take the numbers as metres (the head sheet starts 6 cm under the head joint, hair is cut '
                f'into 3 mm cubes): a character at another scale must be rescaled first')
if head:
    print(f'head joint "{head}" at height {J[head][1]:.2f}')
    if 'pelvis' in J and J[head][1] < J['pelvis'][1]:
        warn.append('the head joint is below the hips: +y must be up')
if 'upperarm_l' in J and J['upperarm_l'][0] < 0:
    warn.append('the left arm is on the -x side: the character must face +z (its left is then at +x)')
if 'ball_l' in J and 'foot_l' in J and J['ball_l'][2] < J['foot_l'][2]:
    warn.append('the toes point to -z: the character must face +z')
for w in warn:
    print('WARNING:', w)
if stop:
    print('NOT YET:'); [print('  -', s) for s in stop]
    print('(as a thing with no skeleton it could still go through prop.sh, which keeps no skeleton)')
else:
    print('CHARACTER: use run.sh (and hair.sh for hair on a bald, painted head).' + (' Read the warnings first.' if warn else ''))
