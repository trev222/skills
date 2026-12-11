"""A gun's LIGHT version (lowkit.py: 1,200 to 2,500 triangles, drawn by hand in the same pixels) wearing the full one's looks: for a gun
carried by soldiers seen from a few metres and more. `py gun.py light` runs it. The full gun's file is only read.

From every spot of the light gun's layout a ray is cast inward, from a little outside it, onto the full gun: what it meets gives
that spot its colour, shine and glow, and the way that surface faces, as a normal map: so bolts, slots, ribs and rounded edges are
still there in the light, though the shape has none of them. Its two sides share one half of the layout wherever the shape is the
same on both. (The normal map is made for three.js, which works the two directions across a face out from its layout.)
"""
import io
import json
import math
import os
import struct
import sys

import numpy as np
import trimesh
import xatlas
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

import gunbake
from gunbake import gather, raster, split_normals  # noqa: F401

SS = 2                                      # the looks are taken at this many times the picture's size, and averaged


def full(g, path):
    """The full gun as its file has it: corners (in its picture's px), normals, layout, its pieces' names, its pictures."""
    V, T, pid, _ = gather(g)
    cen = V[T].mean(1)
    d = open(path, 'rb').read()
    n = struct.unpack('<I', d[12:16])[0]
    j, b = json.loads(d[20:20 + n]), d[28 + n:]

    def view(i):
        v = j['bufferViews'][i]
        return b[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]

    def acc(i):
        a = j['accessors'][i]
        return np.frombuffer(view(a['bufferView']), {5126: '<f4', 5125: '<u4'}[a['componentType']]).reshape(a['count'], -1)
    at = j['meshes'][0]['primitives'][0]['attributes']
    P, N, U = (acc(at[k]).astype(float) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0'))
    I = np.concatenate([acc(p['indices']).reshape(-1, 3).astype(int) for m in j['meshes'] for p in m['primitives']])
    X = np.stack([P[:, 2] * g.S + g.X0, P[:, 1] * g.S - g.Y0, -P[:, 0] * g.S], 1)
    Nx = np.stack([N[:, 2], N[:, 1], -N[:, 0]], 1)
    far, k = cKDTree(cen).query(X[I].mean(1))
    # (a build may come out a sliver more or less from one time to the next)
    assert (far < 0.05).mean() > 0.995, f'{path} is not what the gun\'s script builds now ({(far < 0.05).mean() * 100:.1f}% of it found): make it again first'
    im = lambda t: np.asarray(Image.open(io.BytesIO(view(j['images'][j['textures'][t['index']]['source']]['bufferView']))).convert('RGB'), np.float32) / 255
    m = j['materials'][0]
    return dict(g=g, all={p['name'] for p in g.pieces}, X=X, N=Nx, U=U, I=I, names=np.array([p['name'] for p in g.pieces])[pid[k]], col=im(m['pbrMetallicRoughness']['baseColorTexture']),
                orm=im(m['pbrMetallicRoughness']['metallicRoughnessTexture']), glow=im(m['emissiveTexture']) if 'emissiveTexture' in m else None,
                strength=m.get('extensions', {}).get('KHR_materials_emissive_strength', {}).get('emissiveStrength', 1.0), facts=j['scenes'][0].get('extras', {}))


def twins(V, T):
    """For every triangle: the one that is its mirror on the gun's other side, and which of its corners is which of this one's; or -1."""
    key = lambda P: tuple(np.round(P, 2) + 0.0)
    at = {}
    for t, tri in enumerate(V[T]):
        at.setdefault(tuple(sorted(key(p) for p in tri)), []).append(t)
    tw, order = np.full(len(T), -1), np.zeros((len(T), 3), int)
    for t, tri in enumerate(V[T]):
        m = tri * (1, 1, -1)
        for s in at.get(tuple(sorted(key(p) for p in m)), []):
            if s != t and tw[t] < 0:
                other = [key(p) for p in V[T[s]]]
                try:
                    order[t] = [other.index(key(p)) for p in m]
                except ValueError:
                    continue
                tw[t] = s
    return tw, order


def layout(V, T, N, own, size, room, pad):
    """xatlas over the triangles that have a place of their own, seams wherever the shading has an edge."""
    best = None
    atlas = xatlas.Atlas()
    groups = []
    for k in np.unique(room[own]):
        idx = np.nonzero(own & (room == k))[0]
        key = np.concatenate([np.round(V[T[idx]].reshape(-1, 3), 3), np.round(N[idx].reshape(-1, 3), 2)], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        pos = (V[T[idx]].reshape(-1, 3)[first] * k).astype(np.float32)
        nor = N[idx].reshape(-1, 3)[first].astype(np.float32)
        atlas.add_mesh(pos, inv.reshape(-1, 3).astype(np.uint32), nor)
        groups.append(idx)
    co, po = xatlas.ChartOptions(), xatlas.PackOptions()
    co.normal_seam_weight, co.max_iterations, co.max_cost = 1001.0, 4, 4.0
    po.resolution, po.padding, po.bilinear, po.rotate_charts, po.bruteForce = size, pad, True, True, True
    atlas.generate(co, po)
    uv = np.zeros((len(T), 3, 2))
    for gi, idx in enumerate(groups):
        _, ind, uvs = atlas[gi]
        uv[idx] = uvs[ind]
    return uv, atlas.chart_count


def rays(F, use, o, d, reach):
    """The first face of the full gun met that faces the ray: its triangle (of F['I']) and where on it; -1 for none."""
    idx = np.nonzero(use)[0]
    tm = trimesh.Trimesh(F['X'], F['I'][idx], process=False)
    fn = tm.face_normals
    tri, pt = np.full(len(o), -1), np.zeros((len(o), 3))
    go, at = np.arange(len(o)), o.copy()
    for _ in range(8):
        if not len(go):
            break
        loc, ray, hit = tm.ray.intersects_location(at[go], d[go], multiple_hits=False)
        if not len(ray):
            break
        r = go[ray]
        t = np.einsum('ij,ij->i', loc - o[r], d[r])
        ok = t <= reach[r]
        good = ok & (np.einsum('ij,ij->i', fn[hit], d[r]) < -0.02)
        tri[r[good]], pt[r[good]] = idx[hit[good]], loc[good]
        again = ok & ~good
        go = r[again]
        at[go] = loc[again] + d[go] * 0.02
    return tri, pt


def corner(F, tri, pt):
    """Each spot's shares of its triangle's three corners."""
    A, B, C = (F['X'][F['I'][tri, k]] for k in range(3))
    u, v, w = B - A, C - A, pt - A
    uu, vv, uv_, wu, wv = (np.einsum('ij,ij->i', a, b) for a, b in ((u, u), (v, v), (u, v), (w, u), (w, v)))
    den = np.maximum(uu * vv - uv_ ** 2, 1e-12)
    s, t = (vv * wu - uv_ * wv) / den, (uu * wv - uv_ * wu) / den
    return np.clip(np.stack([1 - s - t, s, t], 1), 0, 1)


def bake(g, L, path, out, size=1024, pad=4):
    """g: the full gun as its script builds it, path: its file. L: the light one (lowkit.Low)."""
    F = full(g, path)
    V, T, pid, N = gather(L)
    keep = np.array([[p['name'] for p in L.pieces][i] for i in pid])
    count = {}
    for k in keep:
        count[k] = count.get(k, 0) + 1
    print('  ' + ', '.join(f'{k} {v}' for k, v in sorted(count.items(), key=lambda t: -t[1])))
    unknown = {s for p in L.pieces for s in (*(p['only'] or ()), *p['skip'])} - F['all']
    assert not unknown, f'no such pieces in the full gun: {sorted(unknown)} (it has {sorted(F["all"])})'

    tw, order = twins(V, T)
    cz = V[T].mean(1)[:, 2]
    copy = (tw >= 0) & (cz < -1e-6)                        # (the left side's, where the right has its mirror)
    for t in np.nonzero(copy)[0]:
        if tw[tw[t]] != t:
            copy[t] = False
    own = ~copy
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    area = np.linalg.norm(fn, axis=1) / 2
    fn /= np.maximum(2 * area[:, None], 1e-12)
    # (what is hardly seen from anywhere gets less room)
    tm = trimesh.Trimesh(V, T[np.array([p['group'] == 'gun' for p in L.pieces])[pid]], process=False)
    rng = np.random.default_rng(5)
    seen, cnt = np.zeros(len(T)), np.zeros(len(T))
    for dd in rng.normal(size=(64, 3)):
        dd /= np.linalg.norm(dd)
        f = fn @ dd > 0.05
        seen[f] += ~tm.ray.intersects_any(V[T[f]].mean(1) + fn[f] * 0.2, np.tile(dd, (f.sum(), 1)))
        cnt[f] += 1
    share = seen / np.maximum(cnt, 1)
    room = np.where(share > 0.15, 1.0, np.where(share > 0.0, 0.6, 0.25))
    for i, p in enumerate(L.pieces):
        if p['room']:
            room[pid == i] = p['room']
    uv, charts = layout(V, T, N, own, size, room, pad)
    for t in np.nonzero(copy)[0]:
        uv[t] = uv[tw[t]][order[t]]

    n = size * SS
    ids = np.nonzero(own)[0]
    tri, bary, _ = raster(uv[ids] * n, np.zeros((len(ids), 3)), n, n)
    hit = tri >= 0
    ti, b = ids[tri[hit]], bary[hit].astype(float)
    pos = np.einsum('tj,tjd->td', b, V[T[ti]])
    nor = np.einsum('tj,tjd->td', b, N[ti])
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
    print(f'  layout: {len(T)} triangles ({copy.sum()} share the other side\'s), {charts} charts, {hit.mean() * 100:.0f}% full, {math.sqrt(hit.sum() / SS ** 2 / (area[own].sum() / g.S ** 2)):.0f} px a metre (the picture has {g.S:.0f})')

    src, pt, side = np.full(len(pos), -1), np.zeros((len(pos), 3)), np.ones((len(pos), 3))
    miss = np.zeros(len(pos), bool)
    SP, SF = trimesh.sample.sample_surface(trimesh.Trimesh(F['X'], F['I'], process=False), 300000, seed=3)
    sn = np.cross(F['X'][F['I'][SF, 1]] - F['X'][F['I'][SF, 0]], F['X'][F['I'][SF, 2]] - F['X'][F['I'][SF, 0]])
    sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-12)
    shared = np.zeros(len(T), bool)
    shared[tw[copy]] = True
    for i, p in enumerate(L.pieces):
        m = np.nonzero(pid[ti] == i)[0]
        if not len(m):
            continue
        use = np.isin(F['names'], p['only']) if p['only'] else ~np.isin(F['names'], p['skip']) if p['skip'] else np.ones(len(F['I']), bool)
        if p['group'] == 'gun' and not p['only']:
            hang = {q['name'] for q in g.pieces if q['group'] != 'gun'}
            use &= ~np.isin(F['names'], list(hang))
        mir = np.where((p['left'] & shared[ti[m]])[:, None], (1.0, 1.0, -1.0), (1.0, 1.0, 1.0))
        side[m] = mir
        s, q = rays(F, use, (pos[m] + nor[m] * p['out']) * mir, -nor[m] * mir, np.full(len(m), p['out'] + p['deep']))
        src[m], pt[m] = s, q
        lost = m[s < 0]
        if len(lost):                                        # (past the full gun's edge: the nearest spot of what it may take that faces that way)
            k_ = np.nonzero(use[SF])[0]
            d, k = cKDTree(SP[k_]).query(pos[lost] * side[lost], k=min(24, len(k_)))
            k = k_[k.reshape(len(lost), -1)]
            dot = np.einsum('tkd,td->tk', sn[k], nor[lost] * side[lost])
            pick = k[np.arange(len(k)), np.argmin(d.reshape(len(lost), -1) + np.where(dot > 0.35, 0, 40), axis=1)]
            src[lost], pt[lost], miss[lost] = SF[pick], SP[pick], True
    w = corner(F, src, pt)
    fuv = np.einsum('tj,tjd->td', w, F['U'][F['I'][src]])

    def tex(M):
        s = M.shape[0]
        co = [fuv[:, 1] * s - 0.5, fuv[:, 0] * s - 0.5]
        return np.stack([nd.map_coordinates(M[..., k], co, order=1, mode='nearest') for k in range(3)], -1)
    col, orm = tex(F['col']), tex(F['orm'])
    glow = tex(F['glow']) if F['glow'] is not None else None
    inside = np.einsum('ij,ij->i', pos - pt * side, nor)                          # (how far inside the light gun each spot's source lies)
    dim = np.array([p['dim'] for p in L.pieces])[pid[ti]]
    k = np.where(inside > 1.6, dim, 1.0)[:, None]
    col *= k
    if glow is not None:
        glow *= k
    hn = np.einsum('tj,tjd->td', w, F['N'][F['I'][src]])
    hn = hn * side / np.maximum(np.linalg.norm(hn, axis=1, keepdims=True), 1e-12)
    hn[miss] = nor[miss]
    # its normal in three.js's own two directions across the face: how the layout's u and v grow along it
    P0, P1, P2 = (V[T[ti, k]] for k in range(3))
    U0, U1, U2 = (uv[ti, k] for k in range(3))
    e1, e2, d1, d2 = P1 - P0, P2 - P0, U1 - U0, U2 - U0
    q1p, q0p = np.cross(e2, nor), np.cross(nor, e1)
    Tu = q1p * d1[:, :1] + q0p * d2[:, :1]
    Tv = q1p * d1[:, 1:] + q0p * d2[:, 1:]
    front = np.sign(np.einsum('ij,ij->i', np.cross(e1, e2), nor))[:, None]
    Tu, Tv = Tu * front, Tv * front
    sc = 1 / np.sqrt(np.maximum(np.maximum((Tu ** 2).sum(1), (Tv ** 2).sum(1)), 1e-20))[:, None]
    M = np.stack([Tu * sc, -Tv * sc, nor], -1)
    # (the gun's own axes are a turn of the model's, not a mirror: the same in both)
    ts = np.linalg.solve(M + np.eye(3) * 1e-9, hn[..., None])[..., 0]
    ts[:, 2] = np.maximum(ts[:, 2], 0.15)
    ts /= np.linalg.norm(ts, axis=1, keepdims=True)

    def sheet(vals, unit=False):
        a = np.zeros((n, n, vals.shape[1]), np.float32)
        a[hit] = vals
        c = hit.astype(np.float32)[..., None]
        s = lambda q: q.reshape(size, SS, size, SS, -1).sum((1, 3))
        aa, cc = s(a), s(c)
        got = cc[..., 0] > 0
        out = aa / np.maximum(cc, 1)
        if unit:
            out /= np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-6)
        _, (iy, ix) = nd.distance_transform_edt(~got, return_indices=True)
        return out[iy, ix]
    to8 = lambda a: Image.fromarray((a * 255).round().clip(0, 255).astype(np.uint8))
    c_im, o_im = to8(sheet(col)), to8(sheet(orm))
    e_im = to8(sheet(glow)) if glow is not None else None
    n_im = to8(sheet(ts, True) * 0.5 + 0.5)
    g.extras, g.strength = F['facts'], F['strength']
    group = np.array([p['group'] for p in L.pieces])[pid]
    gunbake.write(g, out, V, T, N, uv, c_im, o_im, e_im, group, n_im=n_im)
    print(f'  {miss.mean() * 100:.1f}% of it met nothing (the nearest was taken)')
    return len(T)
