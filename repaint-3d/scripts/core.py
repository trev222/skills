# Shared pieces of the repaint test: a small z-buffer rasteriser, orthographic views laid out on
# a sheet, and a soft-lit render of a glb through them. The same View maths is used to render the
# sheet the painter paints over and to wrap the painted sheet back onto the model, so they agree.
import os
import json
import numpy as np
from PIL import Image
from glbio import Glb

UP = np.array([0.0, 1.0, 0.0])


def raster(P, Z, W, H):
    """P (T,3,2) pixel coords, Z (T,3) depth (smaller is nearer) -> tri (H,W), bary (H,W,3), zbuf (H,W)."""
    tri = -np.ones((H, W), np.int32)
    bary = np.zeros((H, W, 3), np.float32)
    zb = np.full((H, W), np.inf, np.float32)
    x0 = np.clip(np.floor(P[..., 0].min(1)).astype(int), 0, W - 1)
    x1 = np.clip(np.ceil(P[..., 0].max(1)).astype(int), 0, W - 1)
    y0 = np.clip(np.floor(P[..., 1].min(1)).astype(int), 0, H - 1)
    y1 = np.clip(np.ceil(P[..., 1].max(1)).astype(int), 0, H - 1)
    for t in range(len(P)):
        a, b, c = P[t]
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-12 or x1[t] < x0[t] or y1[t] < y0[t]:
            continue
        X, Y = np.meshgrid(np.arange(x0[t], x1[t] + 1) + 0.5, np.arange(y0[t], y1[t] + 1) + 0.5)
        w1 = ((X - a[0]) * (c[1] - a[1]) - (Y - a[1]) * (c[0] - a[0])) / d
        w2 = ((b[0] - a[0]) * (Y - a[1]) - (b[1] - a[1]) * (X - a[0])) / d
        w0 = 1 - w1 - w2
        z = w0 * Z[t, 0] + w1 * Z[t, 1] + w2 * Z[t, 2]
        sl = (slice(y0[t], y1[t] + 1), slice(x0[t], x1[t] + 1))
        upd = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (z < zb[sl])
        zb[sl][upd] = z[upd]
        tri[sl][upd] = t
        bary[sl][upd] = np.stack([w0, w1, w2], -1)[upd]
    return tri, bary, zb


class View:
    """An orthographic look along `fwd` at `center`, `s` pixels a metre, drawn in a cell of a sheet."""

    def __init__(self, name, fwd, center, s, cell):
        self.name = name
        self.fwd = np.asarray(fwd, float) / np.linalg.norm(fwd)
        self.right = np.cross(self.fwd, UP)
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.right, self.fwd)
        self.center = np.asarray(center, float)
        self.s = float(s)
        self.cell = tuple(int(v) for v in cell)  # x, y, w, h on the sheet

    def project(self, p):
        """World points (...,3) -> (x, y) in cell pixels and depth."""
        d = p - self.center
        x = self.cell[2] / 2 + (d @ self.right) * self.s
        y = self.cell[3] / 2 - (d @ self.up) * self.s
        return x, y, d @ self.fwd

    def to_json(self):
        return dict(name=self.name, fwd=self.fwd.tolist(), center=self.center.tolist(), s=self.s, cell=self.cell)

    @staticmethod
    def from_json(j):
        return View(j['name'], j['fwd'], j['center'], j['s'], j['cell'])


NOSE_LEAN = float(os.environ.get('NOSE_LEAN', 0.85))   # a set-in nose's normals: 1 = lit wholly as the face behind it, 0 = by its own planes


class Model:
    def __init__(self, path):
        self.glb = Glb(path)
        ps = self.glb.prims()
        off = 0
        pos, nor, uv, tri, mat = [], [], [], [], []
        for p in ps:
            pos.append(p['pos']); nor.append(p['nor']); uv.append(p['uv']); tri.append(p['tri'] + off)
            mat.append(np.full(len(p['tri']), p['mat']))
            off += len(p['pos'])
        self.pos, self.nor, self.uv = np.concatenate(pos), np.concatenate(nor), np.concatenate(uv)
        self.tri, self.mat = np.concatenate(tri), np.concatenate(mat)
        # welded positions, and normals smoothed over them (for shading the sheet and weighting the wrap)
        q = np.round(self.pos, 5)
        _, self.weld = np.unique(q, axis=0, return_inverse=True)
        self.weld = self.weld.reshape(-1)
        acc = np.zeros((self.weld.max() + 1, 3))
        fn = np.cross(self.pos[self.tri[:, 1]] - self.pos[self.tri[:, 0]], self.pos[self.tri[:, 2]] - self.pos[self.tri[:, 0]])
        for k in range(3):
            np.add.at(acc, self.weld[self.tri[:, k]], fn)  # area-weighted face normals
        acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
        self.fnor = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        self._wnor = acc
        self.set_in = self._shade_set_in(fn)      # corners (welded) of a nose set into the face, if any
        self.smooth = self._wnor[self.weld]

    def pieces(self):
        """The separate solids the model is made of: (label of each welded corner, the body's label)."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = self.weld.max() + 1
        wt = self.weld[self.tri]
        e = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]])
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
        return lab, int(np.bincount(lab).argmax())

    def behind(self, o, lab=None, body=None):
        """How far behind the point (towards the back of the head, -z) the body's surface first lies;
        negative: the point is under the surface."""
        if lab is None:
            lab, body = self.pieces()
        wpos = np.zeros((self.weld.max() + 1, 3)); wpos[self.weld] = self.pos
        bt = self.weld[self.tri]; bt = bt[lab[bt[:, 0]] == body]
        A, B, C = wpos[bt[:, 0]], wpos[bt[:, 1]], wpos[bt[:, 2]]
        back = np.array([0.0, 0.0, -1.0])
        e1, e2 = B - A, C - A
        p = np.cross(back, e2); det = (e1 * p).sum(1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        t = o - A; u = (t * p).sum(1) * inv
        q = np.cross(t, e1); v = (q @ back) * inv
        d = (e2 * q).sum(1) * inv
        good = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (d > -0.03)
        return d[good].min() if good.any() else np.inf

    def noses(self):
        """Small solids set against the middle of the face: lists of welded corners."""
        lab, body = self.pieces()
        wpos = np.zeros((self.weld.max() + 1, 3)); wpos[self.weld] = self.pos
        try:
            head_y = float(next(v for k, v in self.joints().items() if k.lower().endswith('head'))[1])
        except (StopIteration, KeyError, IndexError):
            return [], lab, body, wpos
        out = []
        for c in range(lab.max() + 1):
            idx = np.nonzero(lab == c)[0]
            p = wpos[idx]
            if c != body and len(idx) <= 40 and np.abs(p[:, 0]).max() <= 0.03 and p[:, 1].min() >= head_y - 0.02:
                out.append(idx)
        return out, lab, body, wpos

    def _shade_set_in(self, fn):
        """A nose that is its own little solid is shaded as part of the face: its faces hidden under
        the face's surface don't count towards its normals, and its corners at or under that surface
        share the face's normal there (as a weld would), so light runs on from cheek to nose."""
        from scipy.spatial import cKDTree
        found, lab, body, wpos = self.noses()
        if not found:
            return np.zeros(0, int)
        wt = self.weld[self.tri]
        bidx = np.nonzero(lab == body)[0]
        tree = cKDTree(wpos[bidx])
        face0 = self._wnor.copy()
        moved = []
        for idx in found:
            mine = np.nonzero(np.isin(wt[:, 0], idx))[0]
            cen = wpos[wt[mine]].mean(1)
            shown = [t for t, c in zip(mine, cen) if self.behind(c, lab, body) > 0]
            acc = np.zeros((len(wpos), 3))
            for k in range(3):
                np.add.at(acc, wt[shown, k], fn[shown])
            for i in idx:
                own = acc[i] / max(np.linalg.norm(acc[i]), 1e-12)
                # (the face's normal taken broadly, over a couple of centimetres: the nearest corners
                # alone may be the underside of a brow, and the nose's root went dark with them)
                j = tree.query_ball_point(wpos[i], 0.03)
                dj = np.linalg.norm(wpos[bidx[j]] - wpos[i], axis=1)
                face = (face0[bidx[j]] * np.exp(-(dj / 0.015) ** 2)[:, None]).sum(0)
                face /= max(np.linalg.norm(face), 1e-12)
                # Where it meets the face it takes the face's normal outright, so light runs on
                # unbroken from cheek to nose; out to the ridge and tip it still leans mostly the
                # face's way (NOSE_LEAN). Lit by its own planes the nose came out a paler block than
                # the cheeks beside it, though its paint matched them: the painting already carries
                # the nose's shading, and real light on top of it doubled it.
                out = self.behind(wpos[i], lab, body)            # how far it stands in front of the face
                w = 1.0 if out < 0.005 else max(NOSE_LEAN, 1 - (out - 0.005) / 0.02 * (1 - NOSE_LEAN))
                own = face * w + own * (1 - w)
                self._wnor[i] = own / max(np.linalg.norm(own), 1e-12)
            moved.extend(idx.tolist())
        return np.array(moved, int)

    def spread(self):
        """The corners' places with the limbs spread: arms straight out level, legs a little apart
        (each limb turned about its own top joint, the skin following by its weights). In this pose
        nothing hangs beside anything else, so "the nearest painted spot" is on the same limb.
        Returns the rest places unchanged if the skeleton hasn't these bones."""
        import math
        j = self.glb.json
        sk = j['skins'][0]; joints = sk['joints']
        name = {n: j['nodes'][n].get('name', '').lower() for n in joints}
        byname = {v: k for k, v in name.items()}
        parent = {c: i for i, nd in enumerate(j['nodes']) for c in nd.get('children', [])}
        J = {k.lower(): v for k, v in self.joints().items()}
        delta = {n: np.eye(4) for n in joints}

        def turn(top, to, want=None, by=None):
            if top not in J or to not in J:
                return
            p, d = J[top], J[to] - J[top]
            if by is None:                       # bring the limb's line (seen from the front) round to `want`
                by = math.atan2(want[1], want[0]) - math.atan2(d[1], d[0])
            c, s_ = math.cos(by), math.sin(by)
            R = np.eye(4); R[:2, :2] = [[c, -s_], [s_, c]]
            T = np.eye(4); T[:3, 3] = p
            Ti = np.eye(4); Ti[:3, 3] = -p
            D = T @ R @ Ti
            for n in joints:                     # the joint and everything hanging from it
                q = n
                while q in name and q != byname[top]:
                    q = parent.get(q, -1)
                if q == byname[top]:
                    delta[n] = D
        turn('upperarm_l', 'lowerarm_l', want=(1, 0)); turn('upperarm_r', 'lowerarm_r', want=(-1, 0))
        turn('thigh_l', 'calf_l', by=math.radians(18)); turn('thigh_r', 'calf_r', by=math.radians(-18))
        prs = [p for me in j['meshes'] for p in me['primitives']]
        jo = np.concatenate([self.glb.acc(p['attributes']['JOINTS_0']) for p in prs]).astype(int)
        we = np.concatenate([self.glb.acc(p['attributes']['WEIGHTS_0']) for p in prs]).astype(np.float64)
        we /= np.maximum(we.sum(1, keepdims=True), 1e-12)
        D = np.stack([delta[n] for n in joints])
        ph = np.concatenate([self.pos, np.ones((len(self.pos), 1))], 1)
        out = np.zeros((len(self.pos), 3))
        for k in range(jo.shape[1]):
            out += we[:, k:k + 1] * np.einsum('nij,nj->ni', D[jo[:, k]], ph)[:, :3]
        return out

    def textures(self):
        """One RGB float image per material."""
        out = {}
        j = self.glb.json
        for m in set(self.mat.tolist()):
            ti = j['materials'][m]['pbrMetallicRoughness']['baseColorTexture']['index']
            out[m] = np.asarray(self.glb.image(j['textures'][ti]['source']).convert('RGB'), np.float32) / 255
        return out

    def joints(self):
        """name -> world position at rest, read off the inverse bind matrices."""
        j = self.glb.json
        sk = j['skins'][0]
        ibm = self.glb.acc(sk['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
        return {j['nodes'][n].get('name', str(n)): np.linalg.inv(m)[:3, 3] for n, m in zip(sk['joints'], ibm)}


def sample(img, u, v):
    """Bilinear sample of an (H,W,C) image at pixel coords (texel centres at +0.5)."""
    H, W = img.shape[:2]
    x = np.clip(u - 0.5, 0, W - 1.001); y = np.clip(v - 0.5, 0, H - 1.001)
    x0 = x.astype(int); y0 = y.astype(int); fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def render_view(m, view, albedo=None, ss=2, clay=None, clay_below=None, flat=False):
    """Soft-lit picture of the model through one view: RGB (h,w,3) in 0..1 and its mask.
    albedo: per-material textures (default the model's own). clay: an RGB the surface fades to
    below the height clay_below (a grey mannequin body under a textured head). flat: no light at
    all, the colour picture as it is (for a touch-up, where the colours must come back unchanged)."""
    x, y, w, h = view.cell
    px, py, pz = view.project(m.pos)
    P = np.stack([px, py], -1)[m.tri] * ss
    tri, bary, zb = raster(P, pz[m.tri], w * ss, h * ss)
    hit = tri >= 0
    t = tri[hit]; b = bary[hit].astype(np.float64)
    tv = m.tri[t]
    n = (m.smooth[tv] * b[..., None]).sum(1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    uv = (m.uv[tv] * b[..., None]).sum(1)
    yy = (m.pos[tv][..., 1] * b).sum(1)
    tex = albedo or m.textures()
    col = np.zeros((len(t), 3))
    mt = m.mat[t]
    for k, im in tex.items():
        s = mt == k
        uu = uv[s] % 1.0
        col[s] = sample(im, uu[:, 0] * im.shape[1], uu[:, 1] * im.shape[0])
    if clay is not None:
        f = np.clip((clay_below - yy) / 0.03, 0, 1)[:, None] if clay_below is not None else 1.0
        col = col * (1 - f) + np.asarray(clay) * f
    key = -view.fwd + 0.45 * view.up + 0.25 * view.right
    key /= np.linalg.norm(key)
    lit = 0.62 + 0.38 * np.clip(n @ key, 0, 1) + 0.06 * np.clip(n @ -view.fwd, 0, 1)
    if flat:
        lit = np.ones(len(n))
    out = np.ones((h * ss, w * ss, 3))
    out[hit] = np.clip(col * lit[:, None], 0, 1)
    img = Image.fromarray((out * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    mask = Image.fromarray((hit * 255).astype(np.uint8)).resize((w, h), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255, np.asarray(mask, np.float32) / 255


def render_sheet(m, views, W, H, **kw):
    sheet = np.ones((H, W, 3), np.float32)
    mask = np.zeros((H, W), np.float32)
    for v in views:
        x, y, w, h = v.cell
        img, mk = render_view(m, v, **kw)
        sheet[y:y + h, x:x + w] = img
        mask[y:y + h, x:x + w] = mk
    return sheet, mask


def save(img, path):
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(path)


def save_views(views, W, H, path, **more):
    json.dump(dict(W=W, H=H, views=[v.to_json() for v in views], **more), open(path, 'w'))


def load_views(path):
    j = json.load(open(path))
    return [View.from_json(v) for v in j['views']], j['W'], j['H']
