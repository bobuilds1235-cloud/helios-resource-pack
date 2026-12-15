"""Borelius body prototype, second stage (owner's "strict reference matching"
revision, 2026-12-13). Rig only, nothing published.

Three connected body sections (rear: mostly clean; middle: a secondary growth
and the opposite-flank growth; front: the primary crystal formation), each a
straight piece of the serpent with ball-joint ends, so they can be posed like
the boss's segments (straight, horizontal and vertical curves, tight bend).

LIGHTING (Stage A). The client lights a face by the NEAREST MODEL AXIS of its
normal, then by that axis's world direction. Each section is TWO displays that
share one stored rotation, "corner up": natural up maps to the model's
(1,1,1) diagonal, so three model axes point 35.3 deg above the horizon in
every heading, and any face whose nearest axis is one of them is lit
0.96-0.97 whatever the heading. Every other face is put in the MIRRORED twin
(scale z = -4, positions mirrored before storing): there the client lights it
with its inward normal, whose nearest axis is one of those three. So EVERY
face, body and crystal, up or down, is lit 0.96-0.97: the client adds no
shading of its own, and all the shading is the texture artwork.
(The previous prototype used rolls of +-65 deg and mirrored -45: faces lit
0.81-0.93 next to faces lit 1.0 made the grey flank band, and the end caps,
whose normals ran along the body, were lit 0.41-0.75: the dark patches.)

TEXTURE (Stage B/C). The body colour is ONE function of the surface
coordinates (s along the body, th around it): bodycol(s, th). The same
function paints the unwrapped artwork image and every packed tile, so
neighbouring faces and sections can't disagree.
"""
import math
import os
import bmesh
import smesh
from bmesh import add, sub, mul, dot, cross, norm, length, lerp
from smesh import SModel, SMat, grid_normals, vnoise, smoothstep, hexc, _h
from glacial import mix

NS = 'helios'
CLIENT_LIGHT = 1.0             # what the squashed corner-up pair is lit at (exactly 1, pitch +-30)
SQ = 0.2                       # display squash in natural y (geometry stored stretched by 1/SQ)
KM = 0.0625                    # model scale: 1 stored unit = 1 MC unit (display scale 16)
CU = ('cu',)

# ------------------------------------------------------------------ palette
B_HI = hexc('F5F3F4')          # near-white highlight
B_IV = hexc('E8E4EE')          # main pearlescent ivory
B_PK = hexc('E5DDE8')          # soft pinkish ivory
B_LV = hexc('CCC8DF')          # pale lavender
B_LB = hexc('ADB7D6')          # cool lavender-blue
B_SH = hexc('879CC7')          # glacial contour shadow
B_GL = hexc('D6E2F2')          # pale glacier blue (cloudy variation, reflected light)

I_ROOT = (50, 74, 140)         # deepest, at the crystal roots
I_DEEP = (63, 98, 168)
I_MED = (88, 140, 207)         # medium glacier blue
I_PERI = (115, 144, 214)       # periwinkle
I_PALE = (159, 214, 238)       # pale cyan (thin extensions)
I_STRK = (205, 237, 249)       # light crystalline streaks

X_ICE = hexc('EFFAFF')         # crystal palette (v6c, from the owner's direction)
X_PALE = hexc('C6EAF6')        # pale crystalline blue
X_LC = hexc('A0DDEB')          # luminous cyan
X_MID = hexc('78C4DC')         # medium glacial cyan
X_SAT = hexc('6598CD')         # crystal blue
X_DEEP = hexc('577BB9')        # periwinkle shadow
X_DS = hexc('4667A7')          # deep crystalline shadow
X_TURQ = (140, 224, 232)       # turquoise cast
X_LAVB = (120, 140, 205)       # blue-violet

# ------------------------------------------------------------------ the body
SEC_LEN = 3.0
SECTIONS = [(-4.5, -1.5), (-1.5, 1.5), (1.5, 4.5)]      # rear, middle, front (s grows toward the head)
COLS = 40
ROW_STEP = float(os.environ.get('P2_ROWSTEP', '0.5'))   # the tube is a near-prism: few rows (v6c; was 0.2)


def half_w(s):
    return 1.30 + 0.045 * math.sin(0.55 * s + 0.3)


def half_h(s):
    return 1.21 + 0.035 * math.sin(0.45 * s + 1.2)


def Rm(s):
    return 0.5 * (half_w(s) + half_h(s))


FULL = 0.07


def section(s, th):
    """Organic cross-section: fuller than an ellipse on the diagonals (a third
    harmonic, smooth everywhere: no seam at the equator), a little wider below
    the middle, the belly slightly flatter with a rounded keel. th = 0 is the
    spine, +pi/2 the right flank (+x)."""
    W, H = half_w(s), half_h(s)
    sn, c = math.sin(th), math.cos(th)
    x = W * (sn - FULL * math.sin(3 * th)) / (1 + FULL)
    y = H * (c + FULL * math.cos(3 * th)) / (1 + FULL)
    x *= 1.0 - 0.045 * c
    y -= 0.05 * H * sn * sn
    return x, y


def sec_normal(s, th):
    e = 1e-4
    x0, y0 = section(s, th - e)
    x1, y1 = section(s, th + e)
    tx, ty = x1 - x0, y1 - y0
    L = math.hypot(tx, ty)
    return (-ty / L, tx / L)       # outward (th runs clockwise seen from behind: spine, right flank, keel)


def surface(s, th, lift=0.0):
    """Natural-space point (global s along +z), outward normal."""
    x, y = section(s, th)
    nx, ny = sec_normal(s, th)
    return (x + nx * lift, y + ny * lift, s), (nx, ny, 0.0)


def sv_to_th(s, v):
    return v / Rm(s)


def th_to_v(s, th):
    d = (th + math.pi) % (2 * math.pi) - math.pi
    return d * Rm(s)


# ------------------------------------------------------------------ smooth colour ramps
def ramp(keys, x):
    """Cubic (Catmull-Rom) interpolation through (x, colour) keys: C1
    continuous, so no Mach bands at the keys."""
    if x <= keys[0][0]:
        return keys[0][1]
    if x >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        if keys[i][0] <= x <= keys[i + 1][0]:
            break
    x0, c0 = keys[i]
    x1, c1 = keys[i + 1]
    t = (x - x0) / (x1 - x0)
    cm = keys[i - 1][1] if i > 0 else c0
    xm = keys[i - 1][0] if i > 0 else x0 - (x1 - x0)
    cp = keys[i + 2][1] if i + 2 < len(keys) else c1
    xp = keys[i + 2][0] if i + 2 < len(keys) else x1 + (x1 - x0)
    out = []
    for k in range(3):
        m0 = (c1[k] - cm[k]) / (x1 - xm) * (x1 - x0)
        m1 = (cp[k] - c0[k]) / (xp - x0) * (x1 - x0)
        t2, t3 = t * t, t * t * t
        v = (2 * t3 - 3 * t2 + 1) * c0[k] + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * c1[k] + (t3 - t2) * m1
        lo, hi = min(c0[k], c1[k]), max(c0[k], c1[k])
        out.append(min(hi, max(lo, v)))     # no overshoot
    return tuple(out)


# key light of the painting: above, a little to the right and ahead
PAINT_L = norm((0.32, 1.0, 0.12))
BODY_KEYS = [(-1.0, (176, 177, 206)),        # keel: light bounced back off the ground
             (-0.80, (166, 168, 203)),
             (-0.55, (168, 168, 203)),       # lower contour shadow (lavender, not blue)
             (-0.25, (183, 180, 211)),
             (0.05, (199, 192, 219)),        # pink-lavender lower flank
             (0.30, (216, 205, 226)),
             (0.55, (229, 220, 233)),        # pinkish ivory
             (0.80, B_IV),
             (1.0, B_HI)]

def fbm(x, y, seed):
    return 0.6 * vnoise(x, y, seed) + 0.3 * vnoise(x * 2.1 + 5.3, y * 2.1 + 1.7, seed + 1) + 0.1 * vnoise(x * 4.3, y * 4.3, seed + 2)


# ------------------------------------------------------------------ the ice network (v6c), in (s, v)
# v = around the body from the spine, positive down the RIGHT flank.
# v6c: the growth is built from ANGULAR polygons, never from round or
# elliptical masses: an irregular core strip along each growth path (quads
# whose two sides change width abruptly at each corner, with pinches and
# breaks), long pointed shards swept along the flow that leave its edges
# (some forked), loose fragments, and a few thin white slits cut out of the
# broad masses. Every polygon is split into two facets (a lit and a shaded
# half) and carries its own tones; selected outline edges get a thin
# periwinkle accent, others fade through pale cyan.
I_WHITE = hexc('EFFAFF')       # ice-white highlight
I_PB = hexc('C6EAF6')          # pale crystalline blue
I_LC = hexc('A0DDEB')          # luminous cyan
I_MG = hexc('78C4DC')          # medium glacial cyan
I_CB = hexc('6598CD')          # crystal blue
I_PS = hexc('577BB9')          # periwinkle shadow
I_DS = hexc('4667A7')          # deep crystalline shadow
I_PERI = (122, 150, 214)       # medium periwinkle underlying regions

ROOTS = [  # (s, v, radius): where the crystals stand
    (2.62, 0.82, 0.72),     # primary formation (front section)
    (-0.95, 0.98, 0.46),    # secondary (middle section)
    (0.35, -1.04, 0.3),     # opposite flank (middle section)
]

# growth paths, in the direction the ice spreads: (s, v, core half-width).
# kind: (shard rate, shard length min, max, side bias (+1 = toward the spine
# side of the flow), angle min, max (deg off the flow), seed)
GROWTHS = [
    # primary mass: from the front, spreading back along the upper flank
    ([(4.05, 0.50, 0.04), (3.55, 0.58, 0.34), (3.05, 0.72, 0.65), (2.62, 0.84, 0.73), (2.20, 0.94, 0.52),
      (1.85, 0.99, 0.31), (1.62, 1.00, 0.21)], (0.62, 0.3, 1.0, 0.0, 14, 40, 11)),
    # forward tip toward the head
    ([(3.50, 0.60, 0.16), (3.95, 0.46, 0.10), (4.45, 0.33, 0.0)], (0.5, 0.15, 0.45, 0.0, 12, 35, 12)),
    # down the flank under the formation
    ([(2.80, 0.98, 0.39), (2.58, 1.42, 0.34), (2.34, 1.88, 0.16), (2.16, 2.30, 0.00)], (0.55, 0.2, 0.6, 0.0, 15, 40, 13)),
    ([(2.10, 1.10, 0.18), (1.86, 1.52, 0.16), (1.72, 1.86, 0.00)], (0.45, 0.15, 0.4, 0.0, 15, 40, 14)),
    # over the spine toward the far flank
    ([(2.90, 0.70, 0.24), (3.00, 0.30, 0.14), (3.02, -0.06, 0.05), (2.70, -0.46, 0.04), (2.20, -0.72, 0.02)],
     (0.45, 0.15, 0.45, -1.0, 15, 40, 15)),
    # connector: a broad angular plate, a near-closed pinch, then two thin
    # branches that part and meet again before the secondary growth
    ([(1.70, 1.00, 0.22), (1.42, 1.05, 0.30), (1.16, 0.99, 0.13), (0.92, 1.01, 0.03), (0.78, 1.00, 0.01)],
     (0.4, 0.12, 0.45, 0.0, 15, 40, 16)),
    ([(0.82, 1.00, 0.02), (0.52, 0.86, 0.06), (0.22, 0.87, 0.09), (-0.12, 0.95, 0.12)], (0.35, 0.1, 0.32, 1.0, 15, 38, 17)),
    ([(0.82, 1.02, 0.02), (0.55, 1.20, 0.05), (0.24, 1.23, 0.07), (-0.12, 1.08, 0.10)], (0.35, 0.1, 0.3, -1.0, 15, 38, 18)),
    # secondary mass
    ([(-0.10, 1.00, 0.21), (-0.52, 0.96, 0.39), (-0.95, 1.00, 0.52), (-1.34, 1.09, 0.36), (-1.68, 1.18, 0.16),
      (-1.98, 1.24, 0.05)], (0.5, 0.18, 0.65, 0.0, 14, 40, 19)),
    ([(-0.85, 1.15, 0.20), (-1.06, 1.52, 0.17), (-1.22, 1.84, 0.00)], (0.45, 0.12, 0.35, 0.0, 15, 40, 20)),
    # transitional growth: shallow, broken, small projections, fading into
    # the clean rear
    ([(-1.98, 1.24, 0.06), (-2.35, 1.14, 0.07), (-2.62, 1.20, 0.01), (-2.80, 1.18, 0.04), (-3.10, 1.10, 0.0)],
     (0.45, 0.08, 0.28, 0.0, 15, 40, 21)),
    # far flank: a broken tendril arriving, then a small growth
    ([(1.20, -0.92, 0.0), (0.88, -0.98, 0.08), (0.36, -1.04, 0.24), (0.00, -1.12, 0.17), (-0.36, -1.20, 0.05),
      (-0.62, -1.24, 0.0)], (0.5, 0.12, 0.42, 0.0, 14, 40, 22)),
    ([(0.38, -1.12, 0.10), (0.22, -1.50, 0.08), (0.10, -1.76, 0.0)], (0.4, 0.1, 0.28, 0.0, 15, 40, 23)),
]
# loose fragments of incomplete growth just beyond an edge: (s, v, length,
# width, flow angle in degrees)
FRAGS = [(1.30, 1.38, 0.24, 0.06, -160), (1.02, 0.76, 0.16, 0.05, 170), (2.30, 2.52, 0.16, 0.05, -110),
         (-2.22, 1.48, 0.20, 0.05, -170), (-0.40, 0.72, 0.13, 0.04, 175), (-0.80, -1.44, 0.14, 0.04, -170),
         (3.95, 0.72, 0.17, 0.05, 160), (1.75, -0.82, 0.14, 0.035, -170), (1.48, -0.88, 0.1, 0.03, 170),
         (-3.35, 1.14, 0.12, 0.035, -175), (3.30, 0.12, 0.12, 0.04, -120)]
# thin white slits cut out of the broad masses: (s, v, length, width, angle)
GAPS = [(2.18, 1.04, 0.44, 0.025, 172), (3.02, 0.92, 0.30, 0.02, 160), (1.32, 1.10, 0.26, 0.02, 178),
        (-1.05, 0.95, 0.30, 0.018, 176)]


def _pl(x, seed, step, salt):
    """Piecewise-linear noise in -1..1 (angular, not smooth)."""
    i = math.floor(x / step)
    f = x / step - i
    return 2 * ((1 - f) * _h(seed, i, salt) + f * _h(seed, i + 1, salt)) - 1


def _r2(x, y, a):
    ca, sa = math.cos(a), math.sin(a)
    return x * ca - y * sa, x * sa + y * ca


def _rootprox(s, v):
    d = 0.0
    for rs, rv, rr in ROOTS:
        r = math.hypot((s - rs) * 0.7, v - rv)
        d = max(d, 1 - r / rr)
    return max(0.0, d)


class IPoly:
    __slots__ = ('V', 'box', 'kind', 'ra', 'rb', 'lit', 'shade', 'ridge', 'hl', 'edges', 'pid', 'width', 'rootp')


_POLYS = []


def _mkpoly(V, kind, ra, rb, width, pid):
    p = IPoly()
    p.V = V
    xs = [q[0] for q in V]
    ys = [q[1] for q in V]
    p.box = (min(xs) - 0.12, max(xs) + 0.12, min(ys) - 0.12, max(ys) + 0.12)
    p.kind, p.ra, p.rb, p.width, p.pid = kind, ra, rb, width, pid
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    rp = _rootprox(cx, cy)
    p.rootp = rp
    h1, h2, h3 = _h(pid, 1, 301), _h(pid, 2, 301), _h(pid, 3, 301)
    thin = width < 0.07
    if kind == 'gap':
        p.lit = p.shade = None
    elif kind == 'inner':                            # shapes inside the ice: deeper or brighter layers
        p.lit = [I_MG, I_PERI, mix(I_MG, I_CB, 0.5), I_WHITE, I_PB][int(h1 * 5) % 5]
        p.shade = p.lit
    elif rp > 0.72:                                  # blue-violet concentration at a root
        p.lit = mix(I_MG, I_LC, 0.5 * h1)
        p.shade = mix(I_CB, I_PS, 0.25 + 0.6 * h2)
    elif thin:                                       # thin ice: pale
        p.lit = mix(I_PB, I_WHITE, 0.35 * h1)
        p.shade = mix(I_LC, I_MG, 0.4 * h2)
    else:
        p.lit = [I_PB, I_LC, mix(I_LC, I_PB, 0.5), mix(I_PB, I_WHITE, 0.3)][int(h1 * 4) % 4]
        p.shade = [I_MG, mix(I_LC, I_MG, 0.5), mix(I_MG, I_CB, 0.45), I_LC][int(h2 * 4) % 4]
        if rp > 0.3:
            p.shade = mix(p.shade, I_CB, 0.6 * rp)
    p.ridge = 'dark' if h3 < (0.38 if kind == 'shard' else 0.12) else ('none' if h3 < 0.72 else 'faint')
    if kind == 'core':                               # one growth = one base tone, small variation
        g = pid // 1000
        base_l = [I_LC, mix(I_LC, I_PB, 0.5), mix(I_MG, I_LC, 0.6)][g % 3]
        p.lit = mix(base_l, p.lit, 0.25)
        p.shade = mix(mix(I_MG, I_CB, 0.3), p.shade, 0.3)
        if rp > 0.3:
            p.shade = mix(p.shade, I_PS, 0.7 * rp)
            p.lit = mix(p.lit, I_CB, 0.45 * rp)
    if kind == 'shard':                              # the two halves of a shard: related tones
        p.shade = mix(p.shade, p.lit, 0.25)
    p.hl = _h(pid, 4, 301) > (0.6 if kind == 'shard' else 0.75)
    # outline edge styles: dark accent, pale fade, or plain
    p.edges = []
    for i in range(len(V)):
        q = _h(pid, 10 + i, 302)
        p.edges.append('dark' if q < 0.42 else ('pale' if q < 0.8 else 'plain'))
    _POLYS.append(p)
    return p


def _shard(root, d, L, bw, pid, depth=0, kind='shard'):
    """A long pointed ice shard: asymmetric shoulders, a slightly bent tip."""
    px_, py_ = -d[1], d[0]
    f1 = 0.22 + 0.3 * _h(pid, 0, 311)
    f2 = 0.3 + 0.35 * _h(pid, 1, 311)
    w1 = bw * (0.7 + 0.7 * _h(pid, 2, 311))
    w2 = bw * (0.45 + 0.5 * _h(pid, 3, 311))
    if _h(pid, 4, 311) > 0.5:
        w1, w2 = w2, w1
    bend = 0.12 * (_h(pid, 5, 311) - 0.5) * L
    rl = (root[0] + px_ * bw, root[1] + py_ * bw)
    rr = (root[0] - px_ * bw, root[1] - py_ * bw)
    s1 = (root[0] + d[0] * L * f1 + px_ * w1, root[1] + d[1] * L * f1 + py_ * w1)
    s2 = (root[0] + d[0] * L * f2 - px_ * w2, root[1] + d[1] * L * f2 - py_ * w2)
    tip = (root[0] + d[0] * L + px_ * bend, root[1] + d[1] * L + py_ * bend)
    back = (root[0] - d[0] * bw * 1.2, root[1] - d[1] * bw * 1.2)
    _mkpoly([back, rl, s1, tip, s2, rr], kind, root, tip, bw, pid)
    # some shards fork: a smaller point leaving the wider shoulder
    if depth == 0 and _h(pid, 6, 311) > 0.68 and L > 0.22:
        side = 1 if w1 >= w2 else -1
        sp = s1 if side > 0 else s2
        a = math.radians(25 + 25 * _h(pid, 7, 311)) * side
        d2 = _r2(d[0], d[1], a)
        _shard((sp[0] - d[0] * 0.02, sp[1] - d[1] * 0.02), d2, L * (0.35 + 0.2 * _h(pid, 8, 311)), bw * 0.5, pid * 7 + 3, 1)


def _build_network():
    _POLYS.clear()
    for gi, (path, (rate, lmin, lmax, bias, amin, amax, seed)) in enumerate(GROWTHS):
        # sample the path at irregular steps
        pts = []
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(L / 0.24))
            for k in range(n):
                t = (k + 0.25 + 0.5 * _h(seed, i * 20 + k, 321)) / n if k > 0 else 0.0
                pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t))
        pts.append(path[-1])
        # each side's width jumps at every corner (angular, never smooth)
        L_, R_ = [], []
        for i, (s, v, w) in enumerate(pts):
            j = pts[min(i + 1, len(pts) - 1)]
            k = pts[max(i - 1, 0)]
            tx, ty = j[0] - k[0], j[1] - k[1]
            tl = math.hypot(tx, ty) or 1.0
            tx, ty = tx / tl, ty / tl
            nx, ny = -ty, tx
            wl = w * (0.55 + 0.8 * _h(seed, i, 322))
            wr = w * (0.55 + 0.8 * _h(seed, i, 323))
            L_.append((s + nx * wl, v + ny * wl))
            R_.append((s - nx * wr, v - ny * wr))
        for i in range(len(pts) - 1):
            if pts[i][2] + pts[i + 1][2] < 0.012:
                continue                             # a break in the growth
            pid = 1000 * (gi + 1) + i
            q = [L_[i], L_[i + 1], R_[i + 1], R_[i]]
            wq = 0.5 * (pts[i][2] + pts[i + 1][2])
            # the strip is one body of ice along the flow (diagonal facets read
            # as low-poly); its structure comes from a few inner shapes
            ra, rb = pts[i][:2], pts[i + 1][:2]
            _mkpoly(q, 'core', ra, rb, wq, pid)
            if wq > 0.1:
                fx, fy = rb[0] - ra[0], rb[1] - ra[1]
                fl = math.hypot(fx, fy) or 1.0
                fx, fy = fx / fl, fy / fl
                for j in range(1 + (wq > 0.3)):
                    off = (_h(pid, j, 331) - 0.5) * 1.1 * wq
                    d = _r2(fx, fy, math.radians(16 * (_h(pid, j, 332) - 0.5)))
                    r0 = (ra[0] - fy * off - fx * 0.05, ra[1] + fx * off - fy * 0.05)
                    Li = fl * (1.1 + 0.9 * _h(pid, j, 333))
                    _shard(r0, d, Li, max(0.02, wq * (0.16 + 0.18 * _h(pid, j, 334))), pid * 5 + j, 1, 'inner')
        # shards leaving the edges, swept along the flow
        for i in range(1, len(pts) - 1):
            s, v, w = pts[i]
            for side in (1, -1):
                hh = _h(seed * 3 + (side > 0), i, 325)
                r = rate * (1 + 0.5 * bias * side)
                if hh > r:
                    continue
                j = pts[i + 1]
                tx, ty = j[0] - s, j[1] - v
                tl = math.hypot(tx, ty) or 1.0
                tx, ty = tx / tl, ty / tl
                ang = math.radians(amin + (amax - amin) * _h(seed, i * 2 + (side > 0), 326)) * side
                d = _r2(tx, ty, ang)
                Lh = lmin + (lmax - lmin) * _h(seed, i * 2 + (side > 0), 327) ** 1.8
                Lh *= 0.6 + 0.6 * min(1.0, w / 0.3) if w > 0 else 0.6
                base = L_[i] if side > 0 else R_[i]
                root = (base[0] - (base[0] - s) * 0.35, base[1] - (base[1] - v) * 0.35)
                bw = max(0.022, min(0.11, 0.028 + 0.1 * Lh * (0.5 + 0.6 * _h(seed, i, 328))))
                _shard(root, d, Lh, bw, 50000 + gi * 100 + i * 2 + (side > 0))
    for i, (s, v, L, w, ang) in enumerate(FRAGS):
        d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        root = (s - d[0] * L * 0.3, v - d[1] * L * 0.3)
        _shard(root, d, L, w, 90000 + i, 1)
    for i, (s, v, L, w, ang) in enumerate(GAPS):
        d = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        a = (s - d[0] * L / 2, v - d[1] * L / 2)
        b = (s + d[0] * L / 2, v + d[1] * L / 2)
        px_, py_ = -d[1] * w, d[0] * w
        m = (s + d[0] * L * 0.1, v + d[1] * L * 0.1)
        _mkpoly([a, (m[0] + px_, m[1] + py_), b, (m[0] - px_ * 0.6, m[1] - py_ * 0.6)], 'gap', a, b, w, 95000 + i)
    # spatial hash
    grid = {}
    for p in _POLYS:
        for gx in range(int(math.floor(p.box[0] / 0.5)), int(math.floor(p.box[1] / 0.5)) + 1):
            for gy in range(int(math.floor(p.box[2] / 0.5)), int(math.floor(p.box[3] / 0.5)) + 1):
                grid.setdefault((gx, gy), []).append(p)
    return grid


_GRID = _build_network()


def poly_sd(x, y, V):
    """Signed distance to a simple polygon (negative inside) and the nearest
    edge (edge i runs from V[i] to V[i+1])."""
    n = len(V)
    d = (x - V[0][0]) ** 2 + (y - V[0][1]) ** 2
    sgn = 1.0
    ei = 0
    j = n - 1
    for i in range(n):
        vi, vj = V[i], V[j]
        ex, ey = vj[0] - vi[0], vj[1] - vi[1]
        wx, wy = x - vi[0], y - vi[1]
        ee = ex * ex + ey * ey
        t = (wx * ex + wy * ey) / ee if ee > 0 else 0.0
        t = 0.0 if t < 0 else (1.0 if t > 1 else t)
        bx, by = wx - ex * t, wy - ey * t
        dd = bx * bx + by * by
        if dd < d:
            d, ei = dd, j
        c1 = y >= vi[1]
        c2 = y < vj[1]
        c3 = ex * wy > ey * wx
        if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
            sgn = -sgn
        j = i
    return sgn * math.sqrt(d), ei


def network(s, v):
    """(sd of the whole ice, owner polygon, its nearest edge, inner shape
    containing the point and its sd)."""
    cell = _GRID.get((int(math.floor(s / 0.5)), int(math.floor(v / 0.5))))
    if not cell:
        return 9.0, None, 0, None, 9.0
    best, owner, oe = 9.0, None, 0
    inner, isd = None, 9.0
    gaps = []
    for p in cell:
        b = p.box
        if s < b[0] or s > b[1] or v < b[2] or v > b[3]:
            continue
        sd, ei = poly_sd(s, v, p.V)
        if p.kind == 'gap':
            gaps.append(sd)
        elif p.kind == 'inner':
            if sd < isd:
                inner, isd = p, sd
        elif sd < best:
            best, owner, oe = sd, p, ei
    for g in gaps:
        best = max(best, -g)
    return best, owner, oe, inner, isd


def edge_exposed(s, v, sd, p, ei):
    """True when the owner's nearest edge is really the outline of the ice
    (not a seam shared with a neighbouring polygon)."""
    V = p.V
    a, b = V[ei], V[(ei + 1) % len(V)]
    ex, ey = b[0] - a[0], b[1] - a[1]
    ee = ex * ex + ey * ey or 1e-9
    t_ = max(0.0, min(1.0, ((s - a[0]) * ex + (v - a[1]) * ey) / ee))
    cx, cy = a[0] + ex * t_, a[1] + ey * t_
    nx, ny = -ey, ex
    nl = math.hypot(nx, ny) or 1.0
    nx, ny = nx / nl, ny / nl
    # outward: the side of the edge away from the polygon's centre
    mx = sum(q[0] for q in V) / len(V)
    my = sum(q[1] for q in V) / len(V)
    if (cx - mx) * nx + (cy - my) * ny < 0:
        nx, ny = -nx, -ny
    qx, qy = cx + nx * 0.025, cy + ny * 0.025
    cell = _GRID.get((int(math.floor(qx / 0.5)), int(math.floor(qy / 0.5)))) or []
    ingap = False
    inside = False
    for o in cell:
        if o is p or o.kind == 'inner':
            continue
        bx = o.box
        if qx < bx[0] or qx > bx[1] or qy < bx[2] or qy > bx[3]:
            continue
        d, _ = poly_sd(qx, qy, o.V)
        if d < 0:
            if o.kind == 'gap':
                ingap = True
            else:
                inside = True
    return ingap or not inside


def ice_colour(s, v, sd, p, ei, k, inner=None, isd=9.0):
    """Colour inside the ice: two facets per polygon, a gradient along the
    growth, a few ridge lines and bright highlights, edge accents."""
    ax, ay = p.ra
    bx, by = p.rb
    rx, ry = bx - ax, by - ay
    rl2 = rx * rx + ry * ry or 1e-6
    tt = ((s - ax) * rx + (v - ay) * ry) / rl2            # 0 at the root, 1 at the tip
    lat = ((s - ax) * ry - (v - ay) * rx) / math.sqrt(rl2)   # signed distance from the ridge
    lit_side = (lat > 0) == (_h(p.pid, 5, 301) > 0.5) or p.kind == 'core'
    c = p.lit if lit_side else p.shade
    if p.kind == 'core':
        # one body of ice: a little deeper along its middle
        c = mix(c, p.shade, (1 - smoothstep(0.0, 0.8, abs(lat) / max(p.width, 0.03))) * 0.35)
    # subtle variation inside each facet: lighter toward a shard's point,
    # a soft drift of tone (never noise-speckled)
    if p.kind == 'shard':
        c = mix(c, mix(I_PB, I_WHITE, 0.3), smoothstep(0.35, 1.0, tt) * (0.35 if lit_side else 0.25))
    w_ = fbm(s * 1.6 + p.pid * 0.13, v * 1.6, 341)
    c = mix(c, I_PB if lit_side else I_PERI, smoothstep(0.55, 0.85, w_) * 0.22)
    # ridge: a thin darker division on some, a faint one on others
    if p.ridge != 'none' and 0.08 < tt < 0.82:
        wl = 0.011 if p.ridge == 'dark' else 0.008
        a = 0.65 if p.ridge == 'dark' else 0.3
        fade = smoothstep(0.08, 0.2, tt) * (1 - smoothstep(0.65, 0.82, tt))
        c = mix(c, I_PS, smoothstep(wl, wl * 0.3, abs(lat)) * a * fade)
    # bright highlight along the lit side of some facets
    if p.hl and lit_side:
        off = 0.3 * p.width + 0.01 + 0.04 * (tt - 0.5) * (_h(p.pid, 9, 301) - 0.5)
        wid = 0.008 + 0.01 * _h(p.pid, 6, 301) + 0.06 * min(p.width, 0.12)
        t0 = 0.06 + 0.15 * _h(p.pid, 7, 301)
        t1 = t0 + 0.55 + 0.3 * _h(p.pid, 8, 301)
        if t0 < tt < t1:
            x_ = (tt - t0) / (t1 - t0)
            taper = min(1.0, x_ * 6) * (1 - x_) ** 0.6
            c = mix(c, I_WHITE, smoothstep(wid * taper, wid * taper * 0.3, abs(abs(lat) - off)) * 0.85)
    # inner layers: deeper ice or a bright plane seen through the surface;
    # one long side of some of them is a crisp division
    if inner is not None and isd < 0.004:
        cov_i = smoothstep(0.004, -0.01, isd)
        deep = 0.5 if inner.lit != I_WHITE else 0.6
        c = mix(c, inner.lit, cov_i * deep)
        if inner.ridge == 'dark' and isd > -0.01:
            ia, ib = inner.ra, inner.rb
            ix, iy = ib[0] - ia[0], ib[1] - ia[1]
            tti = ((s - ia[0]) * ix + (v - ia[1]) * iy) / (ix * ix + iy * iy or 1e-6)
            if 0.1 < tti < 0.8:
                c = mix(c, I_PS, 0.5)
    # edges of the ice: a thin periwinkle accent on some, pale cyan on others
    e = -sd
    st = p.edges[ei] if ei < len(p.edges) else 'plain'
    if st != 'plain' and e < 0.04 and not edge_exposed(s, v, sd, p, ei):
        st = 'plain'
    if st == 'dark':
        c = mix(c, mix(I_PS, I_DS, 0.3), smoothstep(0.024, 0.012, e) * 0.9)
    elif st == 'pale':
        c = mix(c, I_PB, smoothstep(0.035, 0.0, e) * 0.55)
    # the ice follows the body's own shading: cooler and deeper lower down
    c = mix(c, mix(c, I_PS, 0.35), smoothstep(0.2, -0.7, k) * 0.6)
    return c


def edge_style(p, ei):
    return p.edges[ei] if (p is not None and ei < len(p.edges)) else 'plain'


def pnoise(fn, s, th, sc_s, sc_v, seed):
    """Noise that wraps seamlessly round the body: two samples cross-faded so
    th = 0 and th = 2 pi meet exactly (no seam at the spine or the keel)."""
    P_ = 2 * math.pi * Rm(s)
    x = (th % (2 * math.pi)) * Rm(s)
    a = fn(s * sc_s, x * sc_v, seed)
    b = fn(s * sc_s, (x - P_) * sc_v, seed)
    w = x / P_
    return (1 - w) * a + w * b


B_REF = (198, 216, 240)      # pale blue reflected from the ice


def bodycol(s, th):
    """THE body artwork: colour the player should see at (s, th)."""
    nx, ny = sec_normal(s, th)
    k = nx * PAINT_L[0] + ny * PAINT_L[1]
    k = k / math.hypot(PAINT_L[0], PAINT_L[1])
    ka = math.cos(th - math.atan2(PAINT_L[0], PAINT_L[1]))
    k = 0.3 * k + 0.7 * ka
    # the lavender begins at the flank (as in the reference), the back stays bright
    k = 1.3 * k - 0.4
    # local anatomy: the shadow line rises and falls along the body (broader
    # lavender shadows in places), plus a soft drift
    k += 0.13 * (vnoise(s * 0.38 + 3.1, 0.7, 61) - 0.5) * (1 - 0.6 * abs(k))
    k += 0.10 * (pnoise(fbm, s, th, 0.22, 0.12, 13) - 0.5) * (1 - abs(k))
    c = ramp(BODY_KEYS, k)
    v = th_to_v(s, th)
    q1 = pnoise(fbm, s, th, 0.42, 0.55, 11)
    q2 = pnoise(fbm, s, th, 0.30, 0.40, 12)
    q3 = pnoise(fbm, s, th, 0.18, 0.30, 14)
    up = max(0.0, k)
    # pinkish-white regions on the flanks, varying along the body
    c = mix(c, B_PK, smoothstep(0.45, 0.78, q1) * 0.6 * smoothstep(0.0, 0.5, up) * (1 - smoothstep(0.85, 1.0, k)))
    c = mix(c, (232, 214, 228), smoothstep(0.55, 0.8, q3) * 0.35 * smoothstep(-0.1, 0.3, k) * (1 - smoothstep(0.6, 0.9, k)))
    # soft ivory highlights on the back
    c = mix(c, B_HI, smoothstep(0.5, 0.75, q2) * 0.4 * smoothstep(0.7, 0.95, k))
    c = mix(c, B_GL, smoothstep(0.6, 0.88, q2) * 0.3 * smoothstep(-0.2, 0.5, k))
    # broader lavender shadows on some curved stretches of the flank
    c = mix(c, (198, 192, 221), smoothstep(0.52, 0.8, q3) * 0.45 * smoothstep(-0.1, 0.2, k) * (1 - smoothstep(0.45, 0.75, k)))
    # broader lavender in the lower shadow, varying
    c = mix(c, mix(B_LV, B_LB, 0.5), smoothstep(0.5, 0.8, q3) * 0.35 * smoothstep(0.2, -0.4, k))
    sd, p, ei, inner, isd = network(s, v)
    if sd > 0:
        # restrained pale-blue reflection near the ice, strongest round the
        # big roots and below them, broken up (no even halo)
        rp = _rootprox(s, v * 0.85)
        reach = 0.02 + 0.10 * smoothstep(0.45, 0.85, vnoise(s * 1.6 + 2.0, v * 1.6 + 9.0, 47)) + 0.45 * rp
        if edge_style(p, ei) == 'pale':
            reach += 0.04
        if sd < reach:
            f = 1 - sd / reach
            c = mix(c, B_REF, f * f * (0.32 + 0.2 * rp))
        # very broad, faint cool cast round the primary formation
        c = mix(c, mix(B_GL, B_REF, 0.5), smoothstep(0.0, 0.6, _rootprox(s, v * 0.5) * 0.7) * 0.18)
        if edge_style(p, ei) == 'pale' and sd < 0.03:
            c = mix(c, I_PB, (1 - sd / 0.03) * 0.45)
        return c
    ice = ice_colour(s, v, sd, p, ei, k, inner, isd)
    if edge_style(p, ei) == 'pale':
        cov = smoothstep(0.012, -0.012, sd)
    else:
        cov = smoothstep(0.005, -0.005, sd)
    return mix(c, ice, cov)


# ------------------------------------------------------------------ crystals (Stage D)
CRYS = {}       # crystal seed -> per-crystal look parameters for the shader


def crystal(m, base, direction, L, r, mat, seed, sides=6, flat=0.85, bend=(0.0, 0.0, 0.0), sink=0.18,
            up_hint=(0, 1, 0), profile='leader', tip=0.5, rootdeep=0.32):
    """A naturally grown crystal: several cross-sections along its length,
    each vertex with its own radius (facets of unequal width that change
    thickness at different places), a centre ridge that drifts, an axis that
    bends, an occasional protruding facet, and an off-centre sharp tip."""
    CRYS[seed] = (tip, rootdeep, sides)
    d = norm(direction)
    hint = up_hint if abs(dot(norm(up_hint), d)) < 0.95 else (1, 0, 0)
    ex = norm(cross(hint, d))
    ey = cross(d, ex)
    if profile == 'leader':           # broad root, long straight taper to a sharp point
        ts = (0.0, 0.06, 0.16, 0.28, 0.40, 0.52, 0.64, 0.75, 0.85, 0.93, 1.0)
        rs = (1.0, 0.98, 0.88, 0.77, 0.66, 0.55, 0.44, 0.33, 0.22, 0.11, 0.0)
    elif profile in ('blade', 'creeper'):   # flattened, elongated, controlled thickness
        ts = (0.0, 0.08, 0.22, 0.38, 0.54, 0.68, 0.80, 0.91, 1.0)
        rs = (1.0, 1.02, 0.9, 0.76, 0.6, 0.45, 0.3, 0.16, 0.0)
    elif profile == 'broad':
        ts = (0.0, 0.10, 0.28, 0.48, 0.66, 0.82, 0.93, 1.0)
        rs = (1.0, 1.04, 0.96, 0.84, 0.66, 0.42, 0.2, 0.0)
    elif profile == 'needle':
        ts = (0.0, 0.10, 0.30, 0.55, 0.75, 0.9, 1.0)
        rs = (1.0, 0.98, 0.86, 0.66, 0.44, 0.2, 0.0)
    elif profile == 'mound':          # low angular root: spreads more than it rises
        ts = (0.0, 0.3, 0.65, 1.0)
        rs = (1.0, 0.7, 0.32, 0.0)
    else:
        ts = (0.0, 0.3, 0.7, 1.0)
        rs = (1.0, 0.85, 0.42, 0.0)
    # uneven facet angles and per-vertex thickness
    step = 2 * math.pi / sides
    ang0 = [k * step + (_h(seed, k, 1) - 0.5) * 0.7 * step for k in range(sides)]
    thick = [0.72 + 0.5 * _h(seed, k, 2) for k in range(sides)]
    bump_t = 0.3 + 0.35 * _h(seed, 0, 3)
    bump_k = int(_h(seed, 1, 3) * sides) % sides
    tipoff = (0.12 * (_h(seed, 2, 3) - 0.5), 0.12 * (_h(seed, 3, 3) - 0.5))

    def axis(t):
        tt = t * (1 + sink) - sink
        p = add(base, mul(d, tt * L))
        p = add(p, mul(bend, max(0.0, tt) ** 2))
        # the ridge drifts a little as the crystal grows
        drift = 0.18 * r * math.sin(t * 2.6 + 6 * _h(seed, 4, 3)) * t
        return add(p, mul(ex, drift))
    rings = []
    for t, rr in zip(ts, rs):
        c = axis(t)
        if rr <= 0:
            rings.append((t, None, add(c, add(mul(ex, tipoff[0] * r), mul(ey, tipoff[1] * r)))))
            continue
        ring = []
        for k in range(sides):
            a = ang0[k] + 0.22 * _pl(t * 3, seed + k, 1.0, 5)
            m_k = thick[k] * (1 + 0.14 * _pl(t * 4, seed * 3 + k, 1.0, 6))
            if k == bump_k:
                m_k *= 1 + 0.22 * math.exp(-((t - bump_t) / 0.09) ** 2)
            R = r * rr * m_k
            ring.append(add(c, add(mul(ex, math.cos(a) * R), mul(ey, math.sin(a) * R * flat))))
        rings.append((t, ring, c))
    for i in range(len(rings) - 1):
        t0, R0, c0 = rings[i]
        t1, R1, c1 = rings[i + 1]
        cin = lerp(c0, c1 if R1 is not None else c0, 0.5)
        for k in range(sides):
            k2 = (k + 1) % sides
            f = float(seed * 16 + k)
            if R1 is None:
                m.add_out([R0[k], R0[k2], c1], mat, cin, None, [(t0, 0.0, f), (t0, 1.0, f), (1.0, 0.5, f)])
            else:
                m.add_out([R0[k], R0[k2], R1[k2], R1[k]], mat, cin, None,
                          [(t0, 0.0, f), (t0, 1.0, f), (t1, 1.0, f), (t1, 0.0, f)])


X_KEY = norm((0.32, 1.0, 0.25))


def _vein(t, u, fid, j):
    """An organic highlight on a facet: wandering centre, varying width,
    fading ends, one possible branch."""
    u0 = 0.2 + 0.6 * _h(fid, j, 101)
    t0 = 0.12 + 0.35 * _h(fid, j, 102)
    t1 = min(0.97, t0 + 0.3 + 0.45 * _h(fid, j, 103))
    if not (t0 < t < t1):
        return 0.0
    uc = u0 + 0.16 * _pl(t, fid * 5 + j, 0.22, 104)
    w = 0.025 + 0.05 * (0.5 + 0.5 * _pl(t, fid * 5 + j, 0.18, 105))
    fade = smoothstep(t0, t0 + 0.1, t) * (1 - smoothstep(t1 - 0.14, t1, t))
    k = smoothstep(w, w * 0.25, abs(u - uc)) * fade
    if _h(fid, j, 106) > 0.45:                   # a branch splitting off
        tb = t0 + (t1 - t0) * (0.3 + 0.3 * _h(fid, j, 107))
        if t > tb:
            dirb = 0.9 if _h(fid, j, 108) > 0.5 else -0.9
            ub = uc + dirb * (t - tb)
            wb = w * 0.6 * (1 - smoothstep(tb, tb + 0.25, t))
            if wb > 0:
                k = max(k, smoothstep(wb, wb * 0.25, abs(u - ub)) * fade)
    return k


def _band(t, u, fid, j, wmin, wmax):
    """A broad, irregular pale structure inside the ice, following the
    growth: its centre wanders, its width changes, its edges are ragged, it
    fades at both ends and may branch. Returns coverage 0..1 (soft inside)."""
    t0 = 0.04 + 0.35 * _h(fid, j, 121)
    t1 = min(1.02, t0 + 0.35 + 0.5 * _h(fid, j, 122))
    if not (t0 < t < t1):
        return 0.0
    uc = 0.2 + 0.6 * _h(fid, j, 123) + 0.18 * _pl(t, fid * 7 + j, 0.3, 124)
    w = wmin + (wmax - wmin) * (0.5 + 0.5 * _pl(t, fid * 7 + j, 0.22, 125))
    w *= 1 + 0.25 * _pl(t, fid * 7 + j, 0.05, 126)             # ragged edge
    x = (t - t0) / (t1 - t0)
    w *= min(1.0, x * 4) * min(1.0, (1 - x) * 3)
    k = smoothstep(w, w * 0.45, abs(u - uc))
    if _h(fid, j, 127) > 0.55:                                  # a branch
        tb = t0 + (t1 - t0) * (0.25 + 0.35 * _h(fid, j, 128))
        if t > tb:
            ub = uc + (0.7 if _h(fid, j, 129) > 0.5 else -0.7) * (t - tb)
            wb = w * 0.55 * (1 - smoothstep(tb, tb + 0.3, t))
            if wb > 0:
                k = max(k, smoothstep(wb, wb * 0.45, abs(u - ub)))
    return k


def crystal_shader(ctx):
    fn = ctx['fn']
    t, u, f = (ctx['a'] or (0.5, 0.5, 0.0))[:3]
    fid = int(round(f))
    seed = fid // 16
    tip, rootdeep, sides = CRYS.get(seed, (0.5, 0.32, 6))
    k_f = fid - seed * 16
    d = dot(fn, X_KEY)
    # facet tone from the painted key light: lit facets pale turquoise and
    # near-white, shaded ones periwinkle and blue-violet, glacier blue between
    d += 0.32 * (_h(fid, 0, 116) - 0.5)
    c = ramp([(-1.0, X_DEEP), (-0.5, mix(X_DEEP, X_SAT, 0.5)), (-0.15, X_SAT), (0.15, X_MID),
              (0.45, X_LC), (0.75, X_PALE), (1.0, mix(X_PALE, X_ICE, 0.5))], d)
    lit = d > 0.1
    # variation inside the facet: one long edge catches more light
    edge = u if _h(fid, 0, 111) > 0.5 else 1 - u
    c = mix(c, X_LC if d > -0.2 else X_SAT, smoothstep(0.5, 1.0, edge) * 0.3)
    c = mix(c, X_LAVB if d < 0.2 else X_MID, smoothstep(0.5, 0.0, edge) * 0.18)
    # deeper ice at the root, continuing the ground patch
    c = mix(c, X_DEEP, (1 - smoothstep(0.0, rootdeep, t)) * 0.6)
    c = mix(c, X_DS, (1 - smoothstep(0.0, rootdeep * 0.4, t)) * 0.5)
    if _h(fid, 0, 113) > 0.72:
        c = mix(c, X_TURQ, 0.2 * smoothstep(0.2, 0.6, t))
    # layered internal ice: an embedded pale layer (soft, faint) and, on lit
    # facets, a brighter structure near the surface (crisper)
    kin = _band(t, u, fid, 0, 0.1, 0.38)
    c = mix(c, X_PALE if lit else X_LC, kin * (0.5 if lit else 0.36) * smoothstep(0.08, 0.3, t))
    if lit or _h(fid, 0, 118) > 0.6:
        ksf = _band(t, u, fid, 1, 0.04, 0.2)
        ksf = smoothstep(0.35, 0.75, ksf)
        c = mix(c, X_ICE, ksf * (0.82 if lit else 0.45) * smoothstep(0.1, 0.25, t))
    # a faint fracture on some facets: a straight thin plane
    if _h(fid, 0, 119) > 0.65:
        ta, tb_ = 0.2 + 0.3 * _h(fid, 1, 119), 0.55 + 0.35 * _h(fid, 2, 119)
        ua, ub = _h(fid, 3, 119), _h(fid, 4, 119)
        if ta < t < tb_:
            uf = ua + (ub - ua) * (t - ta) / (tb_ - ta)
            kf = smoothstep(0.018, 0.004, abs(u - uf))
            c = mix(c, X_ICE if lit else X_DEEP, kf * 0.35)
    # exposed tips: paler on some crystals only
    c = mix(c, mix(X_PALE, X_ICE, 0.5 * tip), smoothstep(0.72, 1.0, t) * 0.45 * tip)
    # the edges: both facets meeting at an edge fade into the SAME edge tone
    # (no light seam at the overlap); some edges are a darker blue-violet
    # boundary, the others pale
    for side_u, vert in ((u, k_f), (1 - u, (k_f + 1) % sides)):
        if side_u < 0.1:
            lit_edge = _h(seed, vert, 117) > 0.58
            et = mix(X_LC, X_PALE, 0.5) if lit_edge else mix(X_DEEP, X_DS, 0.3)
            et = mix(et, X_DS, (1 - smoothstep(0.0, rootdeep, t)) * 0.5)
            c = mix(c, et, smoothstep(0.075, 0.0, side_u) * (0.6 if lit_edge else 0.75))
    return c


# ------------------------------------------------------------------ building the sections
def _bshader(ctx):
    s, th = (ctx['a'] or (0.0, 0.0))[:2]
    return bodycol(s, th)


def th_at_height(s, y, th_hint):
    """The angle on the tube's own section at height y, on the same side as
    th_hint: where a bend exposes a dome, the neighbouring tube at the same
    place has this angle, so the dome is painted with it (no lighter oval)."""
    right = (th_hint % (2 * math.pi)) < math.pi
    lo, hi = 0.0, math.pi
    for _ in range(26):
        mid_ = 0.5 * (lo + hi)
        if section(s, mid_)[1] > y:
            lo = mid_
        else:
            hi = mid_
    th = 0.5 * (lo + hi)
    if not right:
        th = 2 * math.pi - th
    # keep the seam side consistent with the hint
    if abs(th - th_hint) > math.pi:
        th += 2 * math.pi if th < th_hint else -2 * math.pi
    return th


def body_section(m, Mb, s0, s1, mid, domes=(True, True)):
    """Body tube from s0 to s1 plus ball-joint domes at both ends. Model z =
    s - mid."""
    rows = int(round((s1 - s0) / ROW_STEP))
    G, A = [], []
    for r in range(rows + 1):
        s = s0 + (s1 - s0) * r / rows
        row, arow = [], []
        for k in range(COLS):
            th = 2 * math.pi * k / COLS
            p, n = surface(s, th)
            row.append((p[0], p[1], p[2] - mid))
            arow.append((s, th))
        G.append(row)
        A.append(arow)
    N = [[surface(A[r][k][0], A[r][k][1])[1] for k in range(COLS)] for r in range(rows + 1)]
    for r in range(rows):
        for k in range(COLS):
            k2 = (k + 1) % COLS
            idx = [(r, k), (r, k2), (r + 1, k2), (r + 1, k)]
            pts = [G[a][b] for a, b in idx]
            vn = [N[a][b] for a, b in idx]
            va = [A[a][b] if not (b == 0 and k2 == 0) else (A[a][b][0], 2 * math.pi) for a, b in idx]
            m.add_out(pts, Mb, (0.0, 0.0, 0.5 * (A[r][k][0] + A[r + 1][k][0]) - mid), vn, va)
    # ball joints: each end continues as a near-sphere about the joint point,
    # so a bend never opens a gap; its texture continues the body's
    # v6c: ONE dome per joint (a sphere about the joint point is unchanged by
    # the neighbour's rotation, so one fills the gap); 5 rings instead of 7
    for sgn, se in ((-1, s0), (1, s1)):
        if not domes[0 if sgn < 0 else 1]:
            continue
        R = Rm(se)
        ring = G[0] if sgn < 0 else G[rows]
        prev = ring
        prev_s = se
        prev_th = [2 * math.pi * k / COLS for k in range(COLS)] + [2 * math.pi]
        steps = (14, 30, 48, 68)
        for i, deg in enumerate(steps + (90,)):
            ph = math.radians(deg)
            sc = math.cos(ph) * 0.995
            off = sgn * R * math.sin(ph)
            # texture position = the axial position (not the arc length): where a bend
            # exposes this dome, the neighbour's tube there has about this s
            ss = se + sgn * R * math.sin(ph)
            if deg == 90:
                tip = (0.0, 0.0, se - mid + off)
                for k in range(COLS):
                    k2 = (k + 1) % COLS
                    tha, thb = 2 * math.pi * k / COLS, 2 * math.pi * (k + 1) / COLS
                    tm = th_at_height(se, 0.0, 0.5 * (tha + thb))
                    m.add_out([prev[k], prev[k2], tip], Mb, (0.0, 0.0, se - mid), None,
                              [(prev_s, prev_th[k]), (prev_s, prev_th[k + 1]), (ss, tm)])
                break
            nxt = []
            for k in range(COLS):
                th = 2 * math.pi * k / COLS
                x, y = section(se, th)
                nxt.append((x * sc, y * sc, se - mid + off))
            nth = [th_at_height(se, nxt[k % COLS][1], 2 * math.pi * k / COLS) for k in range(COLS + 1)]
            for k in range(COLS):
                k2 = (k + 1) % COLS
                m.add_out([prev[k], prev[k2], nxt[k2], nxt[k]], Mb, (0.0, 0.0, se - mid), None,
                          [(prev_s, prev_th[k]), (prev_s, prev_th[k + 1]), (ss, nth[k + 1]), (ss, nth[k])])
            prev, prev_s, prev_th = nxt, ss, nth


def _sp(s, v, mid, lift=0.0):
    p, n = surface(s, sv_to_th(s, v), lift)
    return (p[0], p[1], p[2] - mid), n


def _dirn(n, t, side, a_up, a_back, a_side):
    return norm(add(add(mul(n, a_up), mul(t, -a_back)), mul(side, a_side)))


RISE = 0.55


def formation(m, Mc, s, v, mid, spec, seed0):
    """Crystals rooted at (s, v): spec = list of (ds, dv, up, back, side, L, r,
    profile, sides, flat, tip)."""
    for i, (ds, dv, a, b, c, L, r, prof, sides, flat, tip) in enumerate(spec):
        p, n = _sp(s + ds, v + dv, mid)
        t = (0.0, 0.0, 1.0)
        side = norm(cross(t, n))
        dr = _dirn(n, t, side, a, b, c)
        bend = mul(t, -0.12 * L * b)
        if prof == 'creeper':
            bend = add(mul(n, 0.32 * L), mul(dr, -0.05 * L))
        elif prof != 'mound':
            dr = norm(add(dr, (0.0, RISE, 0.0)))
        crystal(m, p, dr, L, r, Mc[(seed0 + i) % 2], seed0 + i, sides=sides, flat=flat, up_hint=t,
                bend=bend, profile=prof, tip=tip,
                sink={'mound': 0.55, 'creeper': 0.12}.get(prof, 0.2),
                rootdeep={'mound': 0.6, 'creeper': 0.22}.get(prof, 0.3))


# primary: low root mounds that merge into the body, a leader sweeping back,
# a broad short crystal, a narrow one following the leader, one emerging
# sideways, and small angular growths at the root's edges
PRIMARY = [
    # low angular roots (about 38 percent less protrusion than v6b)
    (0.10, 0.05, 1.0, 0.1, 0.1, 0.34, 0.80, 'mound', 7, 0.7, 0.0),
    (-0.42, 0.18, 1.0, 0.3, 0.3, 0.27, 0.56, 'mound', 6, 0.7, 0.0),
    (0.40, 0.28, 1.0, -0.2, 0.4, 0.24, 0.50, 'mound', 6, 0.75, 0.0),
    # the leader: broad root, long straight taper
    (0.0, 0.0, 1.0, 0.55, 0.12, 3.0, 0.46, 'leader', 6, 0.82, 0.9),
    # an elongated flattened blade following it (was a broad gem)
    (0.40, 0.22, 0.9, -0.15, 0.45, 1.75, 0.27, 'blade', 5, 0.6, 0.6),
    (-0.48, -0.08, 1.0, 0.85, -0.22, 2.1, 0.22, 'needle', 5, 0.85, 0.8),
    (-0.10, 0.52, 0.42, 0.28, 1.0, 1.6, 0.26, 'leader', 5, 0.8, 0.6),
    # creepers: run diagonally along the body before rising
    (0.30, 0.45, 0.22, 1.0, 0.6, 1.25, 0.13, 'creeper', 5, 0.6, 0.5),
    (-0.60, -0.25, 0.2, 1.0, -0.5, 1.0, 0.11, 'creeper', 4, 0.6, 0.5),
    (-0.80, 0.30, 0.6, 0.9, 0.3, 0.75, 0.12, 'needle', 4, 0.8, 0.5),
    (0.25, 0.62, 0.45, 0.1, 0.9, 0.48, 0.15, 'small', 5, 0.7, 0.3),
    (-0.30, -0.42, 0.6, 0.4, -0.8, 0.42, 0.13, 'small', 4, 0.7, 0.3),
    (-1.05, 0.22, 0.5, 1.0, 0.1, 0.32, 0.10, 'small', 4, 0.7, 0.5),
]
SECONDARY = [
    (0.0, 0.0, 1.0, 0.2, 0.2, 0.27, 0.52, 'mound', 6, 0.7, 0.0),
    (0.05, 0.0, 1.0, 0.45, 0.2, 1.8, 0.27, 'leader', 6, 0.85, 0.8),
    (0.38, 0.12, 0.8, -0.2, 0.55, 1.15, 0.2, 'blade', 5, 0.6, 0.4),
    (-0.40, 0.18, 0.55, 0.8, 0.6, 0.95, 0.15, 'needle', 5, 0.85, 0.6),
    (-0.30, 0.30, 0.2, 1.0, 0.4, 0.9, 0.10, 'creeper', 4, 0.6, 0.4),
    (0.22, -0.30, 0.6, 0.0, -0.7, 0.38, 0.12, 'small', 4, 0.7, 0.3),
]
OPPOSITE = [
    (0.0, 0.0, 1.0, 0.1, -0.1, 0.20, 0.34, 'mound', 6, 0.7, 0.0),
    (0.0, 0.0, 1.0, 0.4, -0.35, 1.05, 0.20, 'leader', 5, 0.85, 0.7),
    (0.28, -0.1, 0.2, 1.0, -0.5, 0.8, 0.10, 'creeper', 4, 0.6, 0.4),
]


HALF_SECTIONS = [(-4.5 + 1.5 * i, -3.0 + 1.5 * i) for i in range(6)]    # curvature test: 1.5-block sections


def _sections(m_list, names, Mb, Mc):
    out = {}
    for idx, ((s0, s1), nm) in enumerate(zip(m_list, names)):
        mid = 0.5 * (s0 + s1)
        m = SModel()
        body_section(m, Mb, s0, s1, mid, domes=(True, idx == len(m_list) - 1))
        for (rs, rv, _), spec, seed in ((ROOTS[0], PRIMARY, 300), (ROOTS[1], SECONDARY, 340), (ROOTS[2], OPPOSITE, 360)):
            if s0 <= rs < s1:
                formation(m, Mc, rs, rv, mid, spec, seed)
        out[nm] = m
    return out


def models():
    Mb = SMat('p2_body', _bshader, density=64, comp=False)
    Mc = [SMat('p2_ice_a', crystal_shader, density=112, comp=False),
          SMat('p2_ice_b', crystal_shader, density=112, comp=False)]
    out = _sections(SECTIONS, ['rear', 'mid', 'front'], Mb, Mc)
    if os.environ.get('P2_HALF', '1') == '1':
        out.update(_sections(HALF_SECTIONS, [f'h{i}' for i in range(6)], Mb, Mc))
    return out


# ------------------------------------------------------------------ the display split
def light_range(n, spec):
    Q, QI = smesh.rot_mats(spec)
    mn = smesh.mvq(Q, n)
    ax = max(range(3), key=lambda k: abs(mn[k]))
    a3 = [0.0, 0.0, 0.0]
    a3[ax] = 1.0 if mn[ax] > 0 else -1.0
    w = smesh.mvq(QI, a3)
    vals = []
    for k in range(24):
        y = 2 * math.pi * k / 24
        cy, sy = math.cos(y), math.sin(y)
        vals.append(smesh.client_light((cy * w[0] + sy * w[2], w[1], -sy * w[0] + cy * w[2])))
    return min(vals), max(vals)


def client_world_normal(n, mirrored):
    """The world-space normal (section at rest) the client lights a face with,
    for a face with natural normal n, end to end: stored normal (stretched,
    rotated, mirrored), nearest model axis, then the display's normal matrix."""
    Q, QI = smesh.rot_mats(CU)
    m = (n[0], n[1], -n[2]) if mirrored else n
    st = norm(smesh.mvq(Q, (m[0], m[1] * SQ, m[2])))
    if mirrored:
        st = mul(st, -1)
    ax = max(range(3), key=lambda k: abs(st[k]))
    a3 = [0.0, 0.0, 0.0]
    a3[ax] = 1.0 if st[ax] > 0 else -1.0
    w = smesh.mvq(QI, a3)
    w = (w[0], w[1] / SQ, -w[2] if mirrored else w[2])
    return norm(w)


def heading_light(w, pitch=0.0):
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    w = (w[0], cp * w[1] - sp * w[2], sp * w[1] + cp * w[2])
    vals = []
    for k in range(24):
        y = 2 * math.pi * k / 24
        cy, sy = math.cos(y), math.sin(y)
        vals.append(smesh.client_light((cy * w[0] + sy * w[2], w[1], -sy * w[0] + cy * w[2])))
    return min(vals)


def split(m):
    """Each face to the plain or the mirrored display, whichever the client
    lights fully; faces grown 0.008 in their plane so the two displays overlap
    by a hair at their borders (no cracks, no duplicates). Returns the darkest
    face over pitches -30..30."""
    a, b = SModel(), SModel()
    worst = 1.0
    for p in m.polys:
        fn = bmesh.normal_of(p.pts)
        wa, wb = client_world_normal(fn, False), client_world_normal(fn, True)
        mir = heading_light(wb) > heading_light(wa)
        (b if mir else a).polys.append(p)
        w = wb if mir else wa
        worst = min([worst] + [heading_light(w, q) for q in (-30, 0, 30)])
        c = mul(bmesh.add_all(p.pts), 1.0 / len(p.pts))
        p.pts = [add(q, mul(norm(sub(q, c)), 0.008)) for q in p.pts]
    return a, b, worst


def _unstretch_mat(mat, cache={}):
    """The painter hands shaders stored (y-stretched) normals and positions:
    give the shader the true ones."""
    if mat.name not in cache:
        base = mat.shader

        def sh(ctx, base=base):
            c2 = dict(ctx)
            n, fn, p = ctx['n'], ctx['fn'], ctx['p']
            c2['n'] = norm((n[0], n[1] / SQ, n[2]))
            c2['fn'] = norm((fn[0], fn[1] / SQ, fn[2]))
            c2['p'] = (p[0], p[1] * SQ, p[2])
            return base(c2)
        cache[mat.name] = SMat(mat.name + '_s', sh, density=mat.density, comp=False)
    return cache[mat.name]

def _mirror_mat(mat, cache={}):
    if mat.name not in cache:
        base = mat.shader

        def sh(ctx, base=base):
            c2 = dict(ctx)
            n, fn, p = ctx['n'], ctx['fn'], ctx['p']
            c2['n'] = (n[0], n[1], -n[2])
            c2['fn'] = (-fn[0], -fn[1], fn[2])
            c2['p'] = (p[0], p[1], -p[2])
            return base(c2)
        cache[mat.name] = SMat(mat.name + '_m', sh, density=mat.density, comp=False)
    return cache[mat.name]


def _compensated(mat, cache={}):
    """The client lights every face ~0.965: brighten by that, keeping hue."""
    if mat.name not in cache:
        base = mat.shader

        def sh(ctx, base=base):
            c = base(ctx)
            c = tuple(q / CLIENT_LIGHT for q in c[:3])
            mx = max(c)
            if mx > 255:
                c = tuple(q * 255 / mx for q in c)
            return c
        cache[mat.name] = SMat(mat.name, sh, density=mat.density, comp=False)
    return cache[mat.name]


DIAG = os.environ.get('P2_DIAG', '')       # 'grey': uniform neutral texture (Stage A test)


def build(pack):
    ms = models()
    atlas = smesh.SAtlas('borelius_p2')
    ref = f'{NS}:item/borelius_p2'
    built = {}
    Q = smesh.rot_mats(CU)[0]
    grey = SMat('p2_grey', lambda ctx: (200, 200, 200), density=16, comp=False)
    worst_all = 1.0
    for nm, m in ms.items():
        if DIAG == 'grey':
            for p in m.polys:
                p.mat = grey
        else:
            for p in m.polys:
                p.mat = _compensated(p.mat)
        a, b, worst = split(m)
        worst_all = min(worst_all, worst)
        smesh.set_roll(CU)
        QI = smesh.rot_mats(CU)[1]
        mz = lambda v: (v[0], v[1], -v[2])
        mm = SModel()
        for p in b.polys:
            mm.polys.append(smesh.SPoly([mz(q) for q in p.pts], _mirror_mat(p.mat),
                                        [mz(v) for v in p.vn] if p.vn else None, p.va, p.tag))
        for p in a.polys + mm.polys:
            p.mat = _unstretch_mat(p.mat)
        sp = lambda v: smesh.mvq(Q, (v[0], v[1] / SQ, v[2]))                  # stored position
        sn = lambda v: smesh.mvq(Q, norm((v[0], v[1] * SQ, v[2])))            # stored normal

        def tlen(vec):                                                        # stored direction -> true length
            t_ = smesh.mvq(QI, vec)
            return math.sqrt(t_[0] ** 2 + (t_[1] * SQ) ** 2 + t_[2] ** 2)
        for item, mod in ((f'borelius/p2_{nm}_a', a), (f'borelius/p2_{nm}_b', mm)):
            st = mod.transformed(sp, sn)
            st.K = KM
            for p in st.polys:
                p.tlen = tlen
            js, tiles = st.build(ref)
            atlas.add(tiles)
            built[item] = js
    smesh.set_roll(45)
    png = atlas.finish()
    pack.files[f'assets/{NS}/textures/item/borelius_p2.png'] = png
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'previews', 'v6c')
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'TEXTURE_ATLAS_packed.png' if not DIAG else 'TEXTURE_ATLAS_diag.png'), 'wb').write(png)
    for item, js in built.items():
        pack.add_item_model(item, js)
    counts = ', '.join(f'{k.split("/")[1]} {len(v["elements"])}' for k, v in built.items())
    print(f'  p2: {counts}; worst client light {worst_all:.3f}; atlas {atlas.size}, png {len(png)} bytes')


def right_rotation():
    """Quaternion (w, x, y, z) for the display's right rotation R, with
    R * Y180 = Q^-1 (the renderer adds its own 180 deg about y)."""
    QI = smesh.rot_mats(CU)[1]
    Y = ((-1, 0, 0), (0, 1, 0), (0, 0, -1))
    R = [[sum(QI[i][k] * Y[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    tr = R[0][0] + R[1][1] + R[2][2]
    if tr > 0:
        S = math.sqrt(tr + 1) * 2
        return (0.25 * S, (R[2][1] - R[1][2]) / S, (R[0][2] - R[2][0]) / S, (R[1][0] - R[0][1]) / S)
    if R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        S = math.sqrt(1 + R[0][0] - R[1][1] - R[2][2]) * 2
        return ((R[2][1] - R[1][2]) / S, 0.25 * S, (R[0][1] + R[1][0]) / S, (R[0][2] + R[2][0]) / S)
    if R[1][1] > R[2][2]:
        S = math.sqrt(1 + R[1][1] - R[0][0] - R[2][2]) * 2
        return ((R[0][2] - R[2][0]) / S, (R[0][1] + R[1][0]) / S, 0.25 * S, (R[1][2] + R[2][1]) / S)
    S = math.sqrt(1 + R[2][2] - R[0][0] - R[1][1]) * 2
    return ((R[1][0] - R[0][1]) / S, (R[0][2] + R[2][0]) / S, (R[1][2] + R[2][1]) / S, 0.25 * S)


def _check():
    """The mirrored display's real lighting, simulated end to end, for every
    face of every section, against the split's prediction."""
    import random
    Q, QI = smesh.rot_mats(CU)
    Mz = lambda v: (v[0], v[1], -v[2])
    worst = 1.0
    rnd = random.Random(1)
    for _ in range(20000):
        n = norm((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1)))
        # plain: stored Q n, client nearest axis, world = Q^-1 a3
        def lit(stored, back):
            ax = max(range(3), key=lambda k: abs(stored[k]))
            a3 = [0.0, 0.0, 0.0]
            a3[ax] = 1.0 if stored[ax] > 0 else -1.0
            w = back(smesh.mvq(QI, a3))
            vals = []
            for k in range(24):
                y = 2 * math.pi * k / 24
                cy, sy = math.cos(y), math.sin(y)
                vals.append(smesh.client_light((cy * w[0] + sy * w[2], w[1], -sy * w[0] + cy * w[2])))
            return min(vals)
        la = lit(smesh.mvq(Q, n), lambda w: w)
        # mirrored: positions Mz then Q; orientation flips: stored normal = -Q Mz n; world normal = Mz Q^-1 a3
        lb = lit(mul(smesh.mvq(Q, Mz(n)), -1), Mz)
        worst = min(worst, max(la, lb))
        pa = light_range(n, CU)[0]
        pb = light_range((-n[0], -n[1], n[2]), CU)[0]
        assert abs(pa - la) < 1e-9 and abs(pb - lb) < 1e-9, (n, la, pa, lb, pb)
    return worst

if __name__ == '__main__':
    print('right rotation', [round(c, 7) for c in right_rotation()])
    print('simulated worst light over 20000 normals', round(_check(), 4))
