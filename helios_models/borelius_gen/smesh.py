"""smesh: smooth-shaded polygon meshes for item-display models (v3 pipeline).

Why (Gate 1, rig A 2026-12-13): the 1.21.11 client lights every baked quad by
the NEAREST AXIS of its model-space normal (shade:false is ignored). A curved
surface made of flat-coloured facets therefore breaks into three tones (up 1.0,
sides 0.50-0.74 with the entity's yaw, down 0.40): the "flat, featureless" look.

So the texture carries ALL the lighting: every texel's colour is computed from a
smooth per-pixel normal (interpolated from vertex normals), a perturbed detail
normal (scales, facets) and the material's colour field, then divided by the
client factor of its quad's axis. Seen in game, the facet steps vanish and only
a gentle per-heading side factor (0.8-1.2) remains.

Each polygon is one zero-thickness element with a south face (bmesh.Model.build),
textured with a cut-out tile. Vertex data per polygon:
  vn: vertex normals (None = flat facet)
  va: vertex attributes (tuples; interpolated and handed to the shader)
Materials carry shader(ctx) -> desired rendered RGB (or RGBA).
"""
import math, zlib, struct
import bmesh
from bmesh import add, sub, mul, dot, cross, norm, length, lerp, mix, clamp8, png_bytes

SIDE_SHADE = 0.62

# Model-space pre-rotation (v5, 2026-12-13). The client quantizes each quad's
# normal to the nearest MODEL axis, then rotates that axis with the display's
# pose and lights it with two fixed world lights. Rolling the geometry 45 deg
# about its long axis (and un-rolling it in the display transform) puts two
# model axes at +-45 deg above the horizon: every surface facing up or sideways
# then lights at ~1.0 regardless of heading, instead of 1.0 / 0.5-0.74 / 0.4.
# QROT rotates natural -> model space; the shader always sees natural space.
IDENT = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
QROT = IDENT
QINV = IDENT
_L1 = norm((0.2, 1.0, -0.7))
_L2 = norm((-0.2, 1.0, 0.7))


CUR_ROLL = None


def rot_mats(spec):
    """spec: a number = roll in degrees about z (the body axis), or
    ('x', deg) = tilt about x. Returns (QROT, QINV)."""
    if isinstance(spec, tuple) and spec[0] == 'cu':
        # corner up: natural x, y, z -> model (1,1,-2)/v6, (1,1,1)/v3, (1,-1,0)/v2.
        # A mirror of natural z is then a cube symmetry in model space.
        a, b, c = 1 / math.sqrt(6), 1 / math.sqrt(3), 1 / math.sqrt(2)
        R = ((a, b, c), (a, b, -c), (-2 * a, b, 0.0))
        return R, tuple(tuple(R[j][i] for j in range(3)) for i in range(3))
    if isinstance(spec, tuple) and spec[0] == 'aa':
        # ('aa', ax, ay, az, deg): rotation by deg about the axis (ax, ay, az)
        _, ax, ay, az, deg = spec
        L = math.sqrt(ax * ax + ay * ay + az * az)
        x, y, z = ax / L, ay / L, az / L
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        C = 1 - c
        R = ((c + x * x * C, x * y * C - z * s, x * z * C + y * s),
             (y * x * C + z * s, c + y * y * C, y * z * C - x * s),
             (z * x * C - y * s, z * y * C + x * s, c + z * z * C))
        return R, tuple(tuple(R[j][i] for j in range(3)) for i in range(3))
    if isinstance(spec, tuple):
        axis, deg = spec
    else:
        axis, deg = 'z', spec
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    if axis == 'x':
        return ((1, 0, 0), (0, c, -s), (0, s, c)), ((1, 0, 0), (0, c, s), (0, -s, c))
    return ((c, -s, 0), (s, c, 0), (0, 0, 1)), ((c, s, 0), (-s, c, 0), (0, 0, 1))


def set_roll(deg):
    global QROT, QINV, CUR_ROLL
    CUR_ROLL = deg
    QROT, QINV = rot_mats(deg)


def mvq(M, v):
    return (M[0][0] * v[0] + M[0][1] * v[1] + M[0][2] * v[2],
            M[1][0] * v[0] + M[1][1] * v[1] + M[1][2] * v[2],
            M[2][0] * v[0] + M[2][1] * v[1] + M[2][2] * v[2])


def client_light(n):
    """The client's diffuse factor for a final (world) normal n."""
    return min(1.0, 0.4 + 0.6 * (max(0.0, dot(n, _L1)) + max(0.0, dot(n, _L2))))


def client_factor(n):
    """Expected client factor for a quad whose MODEL-space normal is n, averaged
    over the display's heading (yaw)."""
    ax = max(range(3), key=lambda k: abs(n[k]))
    a = [0.0, 0.0, 0.0]
    a[ax] = 1.0 if n[ax] > 0 else -1.0
    w = mvq(QINV, a)
    tot = 0.0
    for k in range(16):
        y = 2 * math.pi * k / 16
        c, s = math.cos(y), math.sin(y)
        tot += client_light((c * w[0] + s * w[2], w[1], -s * w[0] + c * w[2]))
    return tot / 16


class SMat:
    """shader(ctx) -> (r, g, b[, a]): the colour the player should SEE.
    ctx: n (smooth normal), fn (face normal), p (3D point), a (attrs tuple),
    s/t (tile coords), tag."""
    def __init__(self, name, shader, density=32, emission=0, comp=True):
        self.name, self.shader, self.density, self.emission, self.comp = name, shader, density, emission, comp
        # bmesh.Model.build reads these
        self.base, self.edge, self.edge_px, self.paint, self.alpha = (128, 128, 128), None, 0, None, 255

    def variant(self, name, **kw):
        m = SMat(name, self.shader, self.density, self.emission, self.comp)
        for k, v in kw.items():
            setattr(m, k, v)
        return m


class SPoly:
    __slots__ = ('pts', 'mat', 'edges', 'tag', 'vn', 'va', 'tlen')
    def __init__(self, pts, mat, vn=None, va=None, tag=None, edges=None):
        self.tlen = None
        self.pts = [tuple(p) for p in pts]
        self.mat, self.vn, self.va, self.tag, self.edges = mat, vn, va, tag, edges


def normal_of(pts):
    return bmesh.normal_of(pts)


class SModel(bmesh.Model):
    def __init__(self, K=0.25):
        super().__init__(K)

    def add(self, pts, mat, vn=None, va=None, tag=None, split_tol=0.004):
        """A polygon wound counter-clockwise seen from outside. Non-planar quads
        are split into triangles along the shorter diagonal."""
        if len(pts) < 3:
            return
        if len(pts) == 4:
            n = normal_of(pts)
            dev = max(abs(dot(sub(q, pts[0]), n)) for q in pts)
            if dev > split_tol:
                a, b, c, d = range(4)
                tris = ((0, 1, 2), (0, 2, 3))
                for tr in tris:
                    self.add([pts[i] for i in tr], mat, [vn[i] for i in tr] if vn else None,
                             [va[i] for i in tr] if va else None, tag)
                return
        # drop degenerate polygons
        if length(cross(sub(pts[1], pts[0]), sub(pts[-1], pts[0]))) < 1e-7 and len(pts) == 3:
            return
        self.polys.append(SPoly(pts, mat, vn, va, tag))

    def add_out(self, pts, mat, inside, vn=None, va=None, tag=None):
        n = normal_of(pts)
        cen = mul(bmesh.add_all(pts), 1.0 / len(pts))
        if dot(n, sub(cen, inside)) < 0:
            pts = list(reversed(pts))
            vn = list(reversed(vn)) if vn else None
            va = list(reversed(va)) if va else None
        self.add(pts, mat, vn, va, tag)

    def transformed(self, fp, fn=None):
        m = SModel(self.K)
        for p in self.polys:
            vn = [norm(fn(v)) for v in p.vn] if (p.vn and fn) else p.vn
            m.polys.append(SPoly([fp(q) for q in p.pts], p.mat, vn, p.va, p.tag))
        return m

    def mirror_from(self, k0=0):
        for p in list(self.polys[k0:]):
            pts = [(-x, y, z) for (x, y, z) in reversed(p.pts)]
            vn = [(-x, y, z) for (x, y, z) in reversed(p.vn)] if p.vn else None
            va = list(reversed(p.va)) if p.va else None
            self.polys.append(SPoly(pts, p.mat, vn, va, p.tag))

    def extend(self, other):
        self.polys += other.polys

    def build(self, texture_ref, overrides=None):
        model, tiles = super().build(texture_ref, overrides)
        for p, t, e in zip(self.polys, tiles, model['elements']):
            t['vn'], t['va'], t['smooth'] = p.vn, p.va, True
            t['roll'] = CUR_ROLL
            em = getattr(t['mat'], 'emission', 0)
            if em:
                e['light_emission'] = em
        return model, tiles


# ------------------------------------------------------------------ painting
def _tri_bary(p, a, b, c):
    den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(den) < 1e-12:
        return None
    l1 = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / den
    l2 = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / den
    return l1, l2, 1 - l1 - l2


GROW = 1.0


def paint_smooth(t):
    W, H, w, h, poly, mat = t['W'], t['H'], t['w'], t['h'], t['poly'], t['mat']
    fn = t['n']
    vn, va = t.get('vn'), t.get('va')
    o3, u, v = t['o3'], t['u'], t['v']
    texel = 1.0 / mat.density
    grow = GROW * max(texel, w / W, h / H)     # at least one real texel (stretched tiles)
    comp = client_factor(fn) if mat.comp else 1.0
    fnn = mvq(QINV, fn)
    tris = [(0, i, i + 1) for i in range(1, len(poly) - 1)]
    px = [(0, 0, 0, 0)] * (W * H)
    shader = mat.shader
    outline = getattr(mat, 'outline', False)
    nv = len(poly)
    for j in range(H):
        tt = h - (j + 0.5) / H * h
        for i in range(W):
            s = (i + 0.5) / W * w
            p = (s, tt)
            # inside test / distance to the outline
            inside = True
            dmin = 9e9
            for k in range(nv):
                a, b = poly[k], poly[(k + 1) % nv]
                cr = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
                if cr < -1e-9:
                    inside = False
                    d = bmesh._seg_dist(p, a, b)
                    if d < dmin:
                        dmin = d
            if not inside and dmin > grow:
                continue
            # barycentric weights in the best fan triangle (clamped outside)
            best, bw = None, None
            for tr in tris:
                l = _tri_bary(p, poly[tr[0]], poly[tr[1]], poly[tr[2]])
                if l is None:
                    continue
                m = min(l)
                if best is None or m > best:
                    best, bw = m, (tr, l)
            n = fn
            at = None
            if bw:
                tr, l = bw
                l = [max(0.0, x) for x in l]
                sl = sum(l) or 1.0
                l = [x / sl for x in l]
                if vn:
                    n = norm(add(add(mul(vn[tr[0]], l[0]), mul(vn[tr[1]], l[1])), mul(vn[tr[2]], l[2])))
                if va:
                    A, B, C = va[tr[0]], va[tr[1]], va[tr[2]]
                    at = tuple(A[q] * l[0] + B[q] * l[1] + C[q] * l[2] for q in range(len(A)))
            p3 = add(o3, add(mul(u, s), mul(v, tt)))
            ed = None
            if outline:
                ed = 0.0 if not inside else min(bmesh._seg_dist(p, poly[k], poly[(k + 1) % nv]) for k in range(nv))
            col = shader({'n': mvq(QINV, n), 'fn': fnn, 'p': mvq(QINV, p3), 'a': at, 's': s, 't': tt, 'tag': t.get('tag'),
                          'texel': texel, 'ed': ed})
            a = 255 if len(col) == 3 else col[3]
            r0, g0, b0 = col[0] / comp, col[1] / comp, col[2] / comp
            mx = max(r0, g0, b0)
            if mx > 255:
                f = 255.0 / mx
                r0, g0, b0 = r0 * f, g0 * f, b0 * f
            px[j * W + i] = (clamp8(r0), clamp8(g0), clamp8(b0), clamp8(a))
    return px


def paint_any(t):
    if t.get('smooth'):
        # paint with the roll the tile was BUILT with (per-item rolls)
        keep = CUR_ROLL
        if t.get('roll') is not None:
            set_roll(t['roll'])
        try:
            return paint_smooth(t)
        finally:
            if keep is not None:
                set_roll(keep)
    return bmesh.paint_tile(t)


# ------------------------------------------------------------------ atlas
class SAtlas:
    """Paints every tile once (identical polygon + material reuse the pixels),
    packs them in shelves with 2 texels of padding (colour extended, alpha 0)
    into a power-of-two texture, patches the uvs."""
    PAD = 2

    def __init__(self, name):
        self.name, self.tiles = name, []

    def add(self, tiles):
        self.tiles += tiles

    def finish(self):
        cache, uniq, ref = {}, [], []
        for t in self.tiles:
            key = (t['mat'].name, tuple(round(c, 5) for q in t['pts'] for c in q), t['W'], t['H'],
                   tuple(round(c, 4) for q in (t['vn'] or ()) for c in q),
                   tuple(round(c, 4) for q in (t['va'] or ()) for c in q), t.get('roll'))
            if key not in cache:
                cache[key] = len(uniq)
                uniq.append((t['W'], t['H'], paint_any(t)))
            ref.append(cache[key])
        P = self.PAD
        order = sorted(range(len(uniq)), key=lambda i: -uniq[i][1])
        area = sum((u[0] + 2 * P) * (u[1] + 2 * P) for u in uniq)
        Wt = 64
        while Wt * Wt < area:
            Wt *= 2
        while True:
            pos, x, y, shelf, ok = {}, 0, 0, 0, True
            for i in order:
                tw, th = uniq[i][0] + 2 * P, uniq[i][1] + 2 * P
                if tw > Wt:
                    ok = False; break
                if x + tw > Wt:
                    x, y, shelf = 0, y + shelf, 0
                pos[i] = (x + P, y + P)
                x += tw
                shelf = max(shelf, th)
            Ht = 16
            while Ht < y + shelf:
                Ht *= 2
            if ok and Ht <= Wt:
                break
            Wt *= 2
        img = [(0, 0, 0, 0)] * (Wt * Ht)
        for i, (tw, th, px) in enumerate(uniq):
            ax, ay = pos[i]
            # extend colours into the padding (alpha 0) so mipmaps don't bleed dark
            for j in range(-P, th + P):
                jj = min(th - 1, max(0, j))
                for k in range(-P, tw + P):
                    kk = min(tw - 1, max(0, k))
                    c = px[jj * tw + kk]
                    if 0 <= j < th and 0 <= k < tw:
                        img[(ay + j) * Wt + ax + k] = c
                    else:
                        img[(ay + j) * Wt + ax + k] = (c[0], c[1], c[2], 0)
        for t, r in zip(self.tiles, ref):
            ax, ay = pos[r]
            ku, kv = 16.0 / Wt, 16.0 / Ht
            t['elem']['faces']['south']['uv'] = [round(ax * ku, 5), round(ay * kv, 5),
                                                 round((ax + t['W']) * ku, 5), round((ay + t['H']) * kv, 5)]
        self.size = (Wt, Ht)
        self.unique = len(uniq)
        return _png_rect(Wt, Ht, img)


def _png_rect(w, h, px):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(px[y * w + x])
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b'')


# ------------------------------------------------------------------ surfaces
def grid_normals(G, closed_u=False, mirror_x0=False, flip=False):
    """G[i][j]: rows i (along), columns j (around). Smooth normals from central
    differences. mirror_x0: column 0 lies on x = 0 and the surface continues
    mirrored (normal x forced to 0 there)."""
    R, C = len(G), len(G[0])
    N = []
    for i in range(R):
        row = []
        for j in range(C):
            a = G[min(R - 1, i + 1)][j]; b = G[max(0, i - 1)][j]
            if closed_u:
                c = G[i][(j + 1) % C]; d = G[i][(j - 1) % C]
            else:
                c = G[i][min(C - 1, j + 1)]
                if j == 0 and mirror_x0:
                    q = G[i][1]; d = (-q[0], q[1], q[2])
                else:
                    d = G[i][max(0, j - 1)]
            n = cross(sub(a, b), sub(c, d))
            if flip:
                n = mul(n, -1)
            n = norm(n)
            if j == 0 and mirror_x0:
                n = norm((0.0, n[1], n[2]))
            row.append(n)
        N.append(row)
    return N


def grid_faces(m, G, N, mat_of, A=None, closed_u=False, inside_of=None, flip=False):
    """Quads (i, j)-(i, j+1)-(i+1, j+1)-(i+1, j). mat_of(i, j) -> material or None
    (skip). A: attrs grid. Orientation: wound so the face normal agrees with the
    vertex normals."""
    R, C = len(G), len(G[0])
    for i in range(R - 1):
        for j in range(C if closed_u else C - 1):
            j2 = (j + 1) % C
            mat = mat_of(i, j)
            if mat is None:
                continue
            idx = [(i, j), (i, j2), (i + 1, j2), (i + 1, j)]
            pts = [G[a][b] for a, b in idx]
            vn = [N[a][b] for a, b in idx]
            va = [A[a][b] for a, b in idx] if A else None
            fnrm = normal_of(pts)
            avg = norm(bmesh.add_all(vn))
            if dot(fnrm, avg) < 0:
                pts.reverse(); vn.reverse()
                if va:
                    va.reverse()
            m.add(pts, mat, vn, va)


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 +
                        (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in range(len(p1)))


def spline(pts, n_per, closed=False):
    """Catmull-Rom through pts, n_per samples per span (endpoints kept)."""
    out = []
    L = len(pts)
    spans = L if closed else L - 1
    for s in range(spans):
        p0 = pts[(s - 1) % L] if closed else pts[max(0, s - 1)]
        p1 = pts[s % L]
        p2 = pts[(s + 1) % L]
        p3 = pts[(s + 2) % L] if closed else pts[min(L - 1, s + 2)]
        for k in range(n_per):
            out.append(catmull(p0, p1, p2, p3, k / n_per))
    if not closed:
        out.append(tuple(pts[-1]))
    return out


# ------------------------------------------------------------------ noise
def _h(ix, iy, seed=0):
    n = (ix * 374761393 + iy * 668265263 + seed * 982451653) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def vnoise(x, y, seed=0):
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _h(ix, iy, seed), _h(ix + 1, iy, seed)
    c, d = _h(ix, iy + 1, seed), _h(ix + 1, iy + 1, seed)
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def hexc(s):
    s = s.lstrip('#')
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
