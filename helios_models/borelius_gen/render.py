"""Offline preview renderer for bmesh models (what the client will draw):
convex textured polygons, alpha cut-out, back faces culled, the game's fixed
item lighting (0.4 ambient + 0.6 x two world lights), z-buffer.
"""
import math
from PIL import Image
import bmesh
from bmesh import add, sub, mul, dot, cross, norm, mv

L0 = norm((0.2, 1.0, -0.7))
L1 = norm((-0.2, 1.0, 0.7))

def light(n):
    return min(1.0, (max(0.0, dot(L0, n)) + max(0.0, dot(L1, n))) * 0.6 + 0.4)

_cache = {}

def prepared(model):
    """Per polygon: local points, tile pixels and the local texture frame."""
    key = id(model)
    if key in _cache:
        return _cache[key]
    _, tiles = model.build('x:y')
    out = []
    for t in tiles:
        import smesh
        px = smesh.paint_any(t)
        out.append((t['pts'], t['n'], px, t['W'], t['H'], t['w'], t['h'], t['o3'], t['u'], t['v']))
    _cache[key] = out
    return out


def basis_from_forward(f, up=(0, 1, 0)):
    f = norm(f)
    if abs(dot(f, up)) > 0.999:
        up = (0, 0, 1)
    x = norm(cross(up, f))
    y = cross(f, x)
    return ((x[0], y[0], f[0]), (x[1], y[1], f[1]), (x[2], y[2], f[2]))


def rot_x(deg):
    return bmesh.rx(math.radians(deg))


def rot_y(deg):
    return bmesh.ry(math.radians(deg))


def rot_z(deg):
    return bmesh.rz(math.radians(deg))


class Inst:
    def __init__(self, model, R=None, T=(0, 0, 0), S=1.0, flat=None):
        self.model, self.R, self.T, self.S, self.flat = model, R or ((1, 0, 0), (0, 1, 0), (0, 0, 1)), T, S, flat


class Camera:
    def __init__(self, kind, yaw=0, pitch=0, center=(0, 0, 0), extent=10, eye=None, target=None, fov=70):
        self.kind = kind
        if kind == 'ortho':
            cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
            # yaw 0 looks toward -z (we stand at +z looking at the model's front)
            self.d = norm((-sy * cp, -sp, -cy * cp))
            self.center, self.extent = center, extent
        else:
            self.eye, self.d = eye, norm(sub(target, eye))
            self.f = 1.0 / math.tan(math.radians(fov) / 2)
        if abs(self.d[1]) < 0.999:
            self.right = norm(cross(self.d, (0, 1, 0)))
        else:
            self.right = (math.cos(math.radians(yaw)), 0, -math.sin(math.radians(yaw)))
        self.up = cross(self.right, self.d)

    def project(self, p, W, H):
        if self.kind == 'ortho':
            q = sub(p, self.center)
            s = min(W, H) / (2 * self.extent)
            return (W / 2 + dot(q, self.right) * s, H / 2 - dot(q, self.up) * s, dot(q, self.d))
        q = sub(p, self.eye)
        z = dot(q, self.d)
        if z < 0.05:
            return None
        s = self.f * min(W, H) / 2
        return (W / 2 + dot(q, self.right) / z * s, H / 2 - dot(q, self.up) / z * s, z)

    def facing(self, p, n):
        v = mul(self.d, -1) if self.kind == 'ortho' else sub(self.eye, p)
        return dot(n, v) > 0


def render(insts, cam, W=900, H=600, textured=True, bg=(28, 32, 44), ss=1, grey=(200, 207, 216), clay=False, flat_light=False):
    W2, H2 = W * ss, H * ss
    img = [bg] * (W2 * H2)
    zb = [1e18] * (W2 * H2)
    persp = cam.kind != 'ortho'
    for ins in insts:
        R, T, S = ins.R, ins.T, ins.S
        for pts, n, px, TW, TH, w, h, o3, u, v in prepared(ins.model):
            wpts = [add(mv(R, mul(p, S)), T) for p in pts]
            nw = mv(R, n)
            cen = mul(bmesh.add_all(wpts), 1.0 / len(wpts))
            if not cam.facing(cen, nw):
                continue
            # the client lights a baked quad with the NEAREST AXIS normal of
            # its model-space face (BakedQuad.direction), turned by the pose
            ax = max(range(3), key=lambda a: abs(n[a]))
            qn = tuple((1.0 if n[ax] > 0 else -1.0) if a == ax else 0.0 for a in range(3))
            k = light(mv(R, qn))
            if flat_light:
                k = 1.0
            if clay:
                key = norm(add(add(mul(cam.d, -0.6), mul(cam.up, 0.7)), mul(cam.right, -0.45)))
                k = 0.28 + 0.62 * max(0.0, dot(nw, key)) + 0.12 * max(0.0, -dot(nw, cam.d))
            proj = [cam.project(p, W2, H2) for p in wpts]
            if any(p is None for p in proj):
                continue
            st = [(dot(sub(p, o3), u), dot(sub(p, o3), v)) for p in pts]
            for a, b, c in [(0, i, i + 1) for i in range(1, len(pts) - 1)]:
                A, B, C = proj[a], proj[b], proj[c]
                den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
                if abs(den) < 1e-9:
                    continue
                x0 = max(0, int(min(A[0], B[0], C[0]))); x1 = min(W2 - 1, int(max(A[0], B[0], C[0])) + 1)
                y0 = max(0, int(min(A[1], B[1], C[1]))); y1 = min(H2 - 1, int(max(A[1], B[1], C[1])) + 1)
                if x1 < x0 or y1 < y0:
                    continue
                sA, sB, sC = st[a], st[b], st[c]
                if persp:
                    wa, wb, wc = 1 / A[2], 1 / B[2], 1 / C[2]
                for yy in range(y0, y1 + 1):
                    Y = yy + 0.5
                    for xx in range(x0, x1 + 1):
                        X = xx + 0.5
                        l1 = ((B[1] - C[1]) * (X - C[0]) + (C[0] - B[0]) * (Y - C[1])) / den
                        if l1 < -1e-6:
                            continue
                        l2 = ((C[1] - A[1]) * (X - C[0]) + (A[0] - C[0]) * (Y - C[1])) / den
                        l3 = 1 - l1 - l2
                        if l2 < -1e-6 or l3 < -1e-6:
                            continue
                        if persp:
                            q1, q2, q3 = l1 * wa, l2 * wb, l3 * wc
                            qs = q1 + q2 + q3
                            l1, l2, l3 = q1 / qs, q2 / qs, q3 / qs
                            dz = 1 / qs
                        else:
                            dz = l1 * A[2] + l2 * B[2] + l3 * C[2]
                        i = yy * W2 + xx
                        if dz >= zb[i]:
                            continue
                        s = l1 * sA[0] + l2 * sB[0] + l3 * sC[0]
                        t = l1 * sA[1] + l2 * sB[1] + l3 * sC[1]
                        ti = min(TW - 1, max(0, int(s / w * TW)))
                        tj = min(TH - 1, max(0, int((h - t) / h * TH)))
                        col = px[tj * TW + ti]
                        if col[3] < 26:
                            continue
                        zb[i] = dz
                        base = (ins.flat or grey) if not textured else col
                        if textured and col[3] < 255:
                            # translucent: blended over what is already drawn (the
                            # game draws a model's elements in order, depth written)
                            o, al = img[i], col[3] / 255.0
                            img[i] = (int(o[0] + (base[0] * k - o[0]) * al), int(o[1] + (base[1] * k - o[1]) * al),
                                      int(o[2] + (base[2] * k - o[2]) * al))
                        else:
                            img[i] = (int(base[0] * k), int(base[1] * k), int(base[2] * k))
    im = Image.new('RGB', (W2, H2))
    im.putdata(img)
    if ss > 1:
        im = im.resize((W, H), Image.LANCZOS)
    return im


# ------------------------------------------------------------------ helpers
def box_model(K, x0, y0, z0, x1, y1, z1, mat):
    m = bmesh.Model(K)
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    P = lambda x, y, z: (x, y, z)
    faces = [
        [P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)],
        [P(x1, y0, z0), P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0)],
        [P(x1, y0, z1), P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1)],
        [P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1), P(x0, y1, z0)],
        [P(x0, y1, z1), P(x1, y1, z1), P(x1, y1, z0), P(x0, y1, z0)],
        [P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1)],
    ]
    for f in faces:
        m.face_out(f, mat, c)
    return m


def player_model():
    """A plain 1.8-block player figure for scale."""
    M = bmesh.Material
    skin, shirt, pants, shoe, hair = (M('pskin', (196, 150, 112), density=8), M('pshirt', (40, 170, 175), density=8),
                                      M('ppants', (62, 62, 160), density=8), M('pshoe', (90, 90, 96), density=8),
                                      M('phair', (70, 46, 30), density=8))
    parts = []
    parts.append(box_model(1, -0.25, 1.4, -0.25, 0.25, 1.9, 0.25, skin).polys)
    parts.append(box_model(1, -0.26, 1.78, -0.26, 0.26, 1.92, 0.26, hair).polys)
    parts.append(box_model(1, -0.25, 0.7, -0.125, 0.25, 1.4, 0.125, shirt).polys)
    parts.append(box_model(1, -0.5, 0.7, -0.125, -0.25, 1.4, 0.125, shirt).polys)
    parts.append(box_model(1, 0.25, 0.7, -0.125, 0.5, 1.4, 0.125, shirt).polys)
    parts.append(box_model(1, -0.25, 0.1, -0.125, 0.0, 0.7, 0.125, pants).polys)
    parts.append(box_model(1, 0.0, 0.1, -0.125, 0.25, 0.7, 0.125, pants).polys)
    parts.append(box_model(1, -0.25, 0.0, -0.125, 0.25, 0.1, 0.125, shoe).polys)
    m = bmesh.Model(1)
    m.bounded = False
    for p in parts:
        m.polys += p
    return m


def ground_model(x0, z0, x1, z1, y=0.0):
    def paint(ctx):
        p = ctx['p3']
        return (96, 150, 70) if (math.floor(p[0]) + math.floor(p[2])) % 2 == 0 else (86, 138, 62)
    mat = bmesh.Material('ground', (90, 140, 66), paint=paint, density=2)
    m = bmesh.Model(1)
    m.bounded = False
    step = 4
    x = x0
    while x < x1:
        z = z0
        while z < z1:
            m.face_out([(x, y, z), (x + step, y, z), (x + step, y, z + step), (x, y, z + step)], mat, (x + 2, y - 1, z + 2))
            z += step
        x += step
    return m
