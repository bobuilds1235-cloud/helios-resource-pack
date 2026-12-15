"""Borelius mesh -> Minecraft 1.21.11 item model.

A model is authored as a low-poly MESH (planar convex polygons, counter-
clockwise seen from outside, in blocks). Every polygon becomes ONE zero-
thickness element whose single "south" face is the polygon's bounding
rectangle, turned into place with the 1.21.11 multi-axis element rotation
{"x","y","z"} and textured with a cut-out of the exact polygon. So slopes,
tapers and points are real geometry, never staircases.

Scale: model units = 8 + 16 * K * blocks (K = model scale, default 1/4), so
the model origin sits at (8, 8, 8) and the server shows it at scale 1/K.
"""
import math, struct, zlib

# ---------------------------------------------------------------- vectors
def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def length(a): return math.sqrt(dot(a, a))
def norm(a):
    l = length(a) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)
def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))
def add_all(pts):
    s = (0.0, 0.0, 0.0)
    for p in pts:
        s = add(s, p)
    return s

# Rotation convention of the new element rotation. 'A' = extrinsic X then Y
# then Z (R = Rz Ry Rx), 'B' = R = Rx Ry Rz. Verified on the rig (see README).
EULER = 'A'

def rx(a):
    c, s = math.cos(a), math.sin(a)
    return ((1, 0, 0), (0, c, -s), (0, s, c))
def ry(a):
    c, s = math.cos(a), math.sin(a)
    return ((c, 0, s), (0, 1, 0), (-s, 0, c))
def rz(a):
    c, s = math.cos(a), math.sin(a)
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))
def mm(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))
def mv(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))

def euler_matrix(x, y, z, conv=None):
    conv = conv or EULER
    x, y, z = math.radians(x), math.radians(y), math.radians(z)
    return mm(rz(z), mm(ry(y), rx(x))) if conv == 'A' else mm(rx(x), mm(ry(y), rz(z)))

def euler_of(R, conv=None):
    """Degrees (x, y, z) with euler_matrix(x, y, z) == R."""
    conv = conv or EULER
    if conv == 'A':
        b = math.asin(max(-1, min(1, -R[2][0])))
        if abs(math.cos(b)) > 1e-6:
            a = math.atan2(R[2][1], R[2][2]); g = math.atan2(R[1][0], R[0][0])
        else:
            a = math.atan2(-R[1][2], R[1][1]); g = 0.0
    else:
        b = math.asin(max(-1, min(1, R[0][2])))
        if abs(math.cos(b)) > 1e-6:
            a = math.atan2(-R[1][2], R[2][2]); g = math.atan2(-R[0][1], R[0][0])
        else:
            a = math.atan2(R[2][1], R[1][1]); g = 0.0
    return math.degrees(a), math.degrees(b), math.degrees(g)

# ---------------------------------------------------------------- png
def png_bytes(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

# ---------------------------------------------------------------- materials
def clamp8(c): return max(0, min(255, int(round(c))))
def mix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

class Material:
    """base: RGB. edge: RGB drawn along the polygon's marked edges (crisp
    highlight), edge_px: its width in texels. paint(ctx) may return an RGB
    to override (patterns). density: texels per block."""
    def __init__(self, name, base, edge=None, edge_px=1.0, paint=None, density=16, alpha=255):
        self.name, self.base, self.edge, self.edge_px = name, base, edge, edge_px
        self.paint, self.density, self.alpha = paint, density, alpha
    def variant(self, name, **kw):
        m = Material(name, self.base, self.edge, self.edge_px, self.paint, self.density, self.alpha)
        for k, v in kw.items():
            setattr(m, k, v)
        return m

class Poly:
    __slots__ = ('pts', 'mat', 'edges', 'tag')
    def __init__(self, pts, mat, edges=None, tag=None):
        self.pts, self.mat, self.edges, self.tag = [tuple(p) for p in pts], mat, edges, tag

def normal_of(pts):
    n = (0.0, 0.0, 0.0)
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = add(n, cross(a, b))
    return norm(n)

# ---------------------------------------------------------------- the model
class Model:
    def __init__(self, K=0.25):
        self.K = K
        self.polys = []

    def poly(self, pts, mat, edges=None, tag=None):
        if len(pts) >= 3:
            self.polys.append(Poly(pts, mat, edges, tag))

    def quad(self, a, b, c, d, mat, edges=None, tag=None, split_tol=0.02):
        """a b c d counter-clockwise from outside. Non-planar quads are split
        into two triangles along the shorter diagonal."""
        n = normal_of([a, b, c, d])
        dev = abs(dot(sub(d, a), n)) + abs(dot(sub(c, a), n)) + abs(dot(sub(b, a), n))
        if dev <= split_tol:
            self.poly([a, b, c, d], mat, edges, tag)
            return
        e = edges or (0, 0, 0, 0)
        if length(sub(c, a)) <= length(sub(d, b)):
            self.poly([a, b, c], mat, (e[0], e[1], 0), tag)
            self.poly([a, c, d], mat, (0, e[2], e[3]), tag)
        else:
            self.poly([a, b, d], mat, (e[0], 0, e[3]), tag)
            self.poly([b, c, d], mat, (e[1], e[2], 0), tag)

    def mirror_x(self, tag_filter=None):
        """Adds the mirror image (x -> -x) of every polygon (winding reversed)."""
        for p in list(self.polys):
            if tag_filter and p.tag not in tag_filter:
                continue
            pts = [(-x, y, z) for (x, y, z) in reversed(p.pts)]
            edges = None
            if p.edges:
                e = list(p.edges)
                n = len(e)
                # reversed order: edge i (pts i -> i+1) becomes edge n-2-i
                edges = tuple(e[(n - 2 - i) % n] for i in range(n))
            self.polys.append(Poly(pts, p.mat, edges, p.tag))

    def face_out(self, pts, mat, inside, edges=None, tag=None):
        """Adds a polygon (or a quad, split if needed) wound so its normal
        points away from `inside`."""
        n = normal_of(pts)
        cen = mul(add_all(pts), 1.0 / len(pts))
        if dot(n, sub(cen, inside)) < 0:
            k = len(pts)
            pts = list(reversed(pts))
            if edges:
                edges = tuple(edges[(k - 2 - j) % k] for j in range(k))
        if len(pts) == 4:
            self.quad(pts[0], pts[1], pts[2], pts[3], mat, edges, tag)
        else:
            self.poly(pts, mat, edges, tag)

    def transformed(self, fn_point):
        m = Model(self.K)
        for p in self.polys:
            m.polys.append(Poly([fn_point(q) for q in p.pts], p.mat, p.edges, p.tag))
        return m

    # ------------------------------------------------------------ export
    def build(self, texture_ref, overrides=None):
        """Returns (model_json, tiles) where tiles are filled into an atlas by
        the caller (Atlas.finish), which then patches the uvs."""
        overrides = overrides or {}
        elems, tiles = [], []
        U = 16 * self.K
        for p in self.polys:
            mat = overrides.get(p.mat.name, p.mat)
            pts = p.pts
            n = normal_of(pts)
            # u axis: the longest edge
            best, ui = -1, 0
            for i in range(len(pts)):
                l = length(sub(pts[(i + 1) % len(pts)], pts[i]))
                if l > best:
                    best, ui = l, i
            u = norm(sub(pts[(ui + 1) % len(pts)], pts[ui]))
            u = norm(sub(u, mul(n, dot(u, n))))
            v = cross(n, u)
            o = pts[0]
            p2 = [(dot(sub(q, o), u), dot(sub(q, o), v)) for q in pts]
            u0, u1 = min(q[0] for q in p2), max(q[0] for q in p2)
            v0, v1 = min(q[1] for q in p2), max(q[1] for q in p2)
            w, h = max(u1 - u0, 1e-4), max(v1 - v0, 1e-4)
            c = add(o, add(mul(u, (u0 + u1) / 2), mul(v, (v0 + v1) / 2)))
            # plane offset: average distance of the points from o along n (planar ~0)
            d = sum(dot(sub(q, o), n) for q in pts) / len(pts)
            c = add(c, mul(n, d))
            R = ((u[0], v[0], n[0]), (u[1], v[1], n[1]), (u[2], v[2], n[2]))
            ex, ey, ez = euler_of(R)
            cm = [8 + U * c[0], 8 + U * c[1], 8 + U * c[2]]
            frm = [cm[0] - U * w / 2, cm[1] - U * h / 2, cm[2]]
            to = [cm[0] + U * w / 2, cm[1] + U * h / 2, cm[2]]
            for a in range(3):
                assert not getattr(self, 'bounded', True) or (-16 <= frm[a] <= 32 and -16 <= to[a] <= 32), ('out of bounds', frm, to)
            e = {'from': [round(x, 4) for x in frm], 'to': [round(x, 4) for x in to],
                 'faces': {'south': {'uv': [0, 0, 1, 1], 'texture': '#t'}}}
            if abs(ex) > 1e-4 or abs(ey) > 1e-4 or abs(ez) > 1e-4:
                e['rotation'] = {'origin': [round(x, 4) for x in cm], 'x': round(ex, 4), 'y': round(ey, 4), 'z': round(ez, 4)}
            elems.append(e)
            # the tile: polygon in (s, t) = (along u from u0, along v from v0)
            D = mat.density
            tl = getattr(p, 'tlen', None)     # stored -> true length factor (stretched models)
            fw, fh = (tl(u), tl(v)) if tl else (1.0, 1.0)
            W, H = max(1, int(math.ceil(w * fw * D - 1e-6))), max(1, int(math.ceil(h * fh * D - 1e-6)))
            loc = [(q[0] - u0, q[1] - v0) for q in p2]
            tiles.append({'elem': e, 'W': W, 'H': H, 'w': w, 'h': h, 'poly': loc, 'mat': mat, 'tag': p.tag,
                          'edges': p.edges, 'n': n, 'c': c, 'u': u, 'v': v, 'o3': add(o, add(mul(u, u0), mul(v, v0))),
                          'pts': pts})
        model = {'textures': {'t': texture_ref, 'particle': texture_ref}, 'elements': elems}
        return model, tiles

# ---------------------------------------------------------------- texturing
def _seg_dist(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    l2 = ax * ax + ay * ay or 1e-12
    t = max(0, min(1, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / l2))
    dx, dy = p[0] - (a[0] + ax * t), p[1] - (a[1] + ay * t)
    return math.sqrt(dx * dx + dy * dy)

def _inside(p, poly):
    # convex polygon, counter-clockwise in (s, t) (t up)
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) < -1e-9:
            return False
    return True

def paint_tile(t):
    W, H, w, h, poly, mat = t['W'], t['H'], t['w'], t['h'], t['poly'], t['mat']
    px = [(0, 0, 0, 0)] * (W * H)
    edges = t['edges'] or ()
    texel = 1.0 / mat.density
    grow = 0.55 * texel             # dilate a little: neighbours overlap, no pinholes
    for j in range(H):
        for i in range(W):
            s = (i + 0.5) / W * w
            tt = h - (j + 0.5) / H * h
            p = (s, tt)
            dists = [_seg_dist(p, poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly))]
            inside = _inside(p, poly)
            if not inside and min(dists) > grow:
                continue
            col = mat.base
            if mat.paint:
                ctx = {'s': s, 't': tt, 'w': w, 'h': h, 'dists': dists, 'edges': edges, 'texel': texel,
                       'p3': add(t['o3'], add(mul(t['u'], s), mul(t['v'], tt))), 'n': t['n'], 'i': i, 'j': j,
                       'tag': t.get('tag')}
                r = mat.paint(ctx)
                if r is not None:
                    col = r
            if mat.edge is not None and edges:
                de = min([dists[k] for k in range(len(dists)) if k < len(edges) and edges[k]] or [9e9])
                if de <= mat.edge_px * texel:
                    col = mat.edge
            # a paint or edge colour may carry its own alpha (r, g, b, a)
            a = mat.alpha
            if len(col) == 4:
                a = clamp8(col[3])
            px[j * W + i] = (clamp8(col[0]), clamp8(col[1]), clamp8(col[2]), a)
    return px

class Atlas:
    def __init__(self, name):
        self.name, self.tiles = name, []

    def add(self, tiles):
        self.tiles += tiles

    def finish(self, namespace='helios'):
        # shelf packing, tallest first, 1 texel gap
        order = sorted(range(len(self.tiles)), key=lambda i: -self.tiles[i]['H'])
        size = 64
        while True:
            pos, x, y, shelf, ok = {}, 0, 0, 0, True
            for i in order:
                t = self.tiles[i]
                if t['W'] + 1 > size:
                    ok = False; break
                if x + t['W'] + 1 > size:
                    x, y, shelf = 0, y + shelf + 1, 0
                if y + t['H'] + 1 > size:
                    ok = False; break
                pos[i] = (x, y)
                x += t['W'] + 1
                shelf = max(shelf, t['H'])
            if ok:
                break
            size *= 2
        img = [(0, 0, 0, 0)] * (size * size)
        cache = {}
        for i, t in enumerate(self.tiles):
            ax, ay = pos[i]
            px = paint_tile(t)
            for j in range(t['H']):
                row = (ay + j) * size + ax
                img[row:row + t['W']] = px[j * t['W']:(j + 1) * t['W']]
            k = 16.0 / size
            t['elem']['faces']['south']['uv'] = [round(ax * k, 5), round(ay * k, 5),
                                                 round((ax + t['W']) * k, 5), round((ay + t['H']) * k, 5)]
        self.size = size
        return png_bytes(size, size, img)
