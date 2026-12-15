"""Borelius v7 geometry (owner's "DEFINITIVE ARTISTIC RECONSTRUCTION", 2026-12-14).

Why a new generator (Stage B diagnosis):
* v6's head was ONE superellipse loft tapering over 3.4 blocks with Gaussian
  bumps of 0.03-0.11 block: at game distance nothing but the taper reads, so
  it looked like a dolphin. Its muzzle was 57 % of the head.
* The jaw was a second tube under it (the "tray").
* The illustration's face depends on things v6 never had: pointed ears, a
  short tapered muzzle, cheeks that frame a large eye, a high cranium.
* The body had ONE swell and a long thin rod of a tail (owner: tadpole/worm).

v7 sculpts the skull as a signed-distance field built from anatomical
volumes (cranium, occiput, throat, cheekbones, muzzle, brow ridges, nasal
bridge, eye sockets, nostrils, mouth line) blended with smooth unions. The
surface is then sampled by rays from an inner axis into the SAME
(z, angle) grid the pipeline already paints, so every face keeps continuous
texture coordinates and smooth (gradient) normals. The lower jaw is its own
sculpted mandible. Ears, lateral fins and crystals are separate lofts rooted
INSIDE the skull. The body keeps the 16 x 1.5 articulation and the master
profile, with a new mass distribution.
"""
import math
import anat as A
from bmesh import add, sub, mul, dot, cross, norm, lerp
from smesh import SModel, smoothstep

# ------------------------------------------------------------------ body mass (Stage C)
#        f      width  upper  lower  full   low    ridge  keel
PROF7 = [(0.000, 0.72, 0.82, 0.78, 0.03, 0.10, 0.05, 0.00),    # behind the (larger) skull
         (0.055, 0.68, 0.79, 0.73, 0.03, 0.10, 0.055, 0.00),   # upper neck: only slightly slimmer (no pinch)
         (0.120, 0.72, 0.84, 0.78, 0.04, 0.09, 0.05, 0.00),    # lower neck widening
         (0.200, 0.81, 0.95, 0.87, 0.05, 0.07, 0.04, 0.00),    # withers: the back rises before the belly
         (0.290, 0.89, 1.02, 0.95, 0.07, 0.05, 0.03, 0.00),    # forward torso
         (0.380, 0.92, 1.03, 1.03, 0.08, 0.045, 0.025, 0.00),  # broadest; the belly hangs lowest a little behind
         (0.470, 0.91, 0.98, 1.02, 0.08, 0.045, 0.025, 0.005),  # middle torso keeps its mass
         (0.560, 0.86, 0.91, 0.92, 0.07, 0.05, 0.028, 0.01),
         (0.650, 0.79, 0.83, 0.80, 0.06, 0.05, 0.03, 0.015),   # posterior body
         (0.735, 0.69, 0.73, 0.67, 0.05, 0.055, 0.034, 0.02),
         (0.815, 0.57, 0.61, 0.54, 0.04, 0.06, 0.038, 0.03),   # tail transition
         (0.885, 0.45, 0.49, 0.42, 0.03, 0.065, 0.042, 0.035),
         (0.945, 0.34, 0.38, 0.31, 0.02, 0.07, 0.045, 0.04),
         (1.000, 0.25, 0.28, 0.22, 0.01, 0.075, 0.05, 0.045)]   # the tail end keeps volume for its crystals


def install_body():
    A.PROF = PROF7
    A._FS = [p[0] for p in PROF7]
    A._CURVES = [A._pchip(A._FS, [p[k] for p in PROF7]) for k in range(1, 8)]


install_body()


# ------------------------------------------------------------------ SDF toolkit
def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def e_sd(p, c, r):
    """Ellipsoid (approximate distance, exact zero set)."""
    qx, qy, qz = (p[0] - c[0]) / r[0], (p[1] - c[1]) / r[1], (p[2] - c[2]) / r[2]
    k0 = math.sqrt(qx * qx + qy * qy + qz * qz)
    k1 = math.sqrt((qx / r[0]) ** 2 + (qy / r[1]) ** 2 + (qz / r[2]) ** 2)
    if k1 < 1e-9:
        return -min(r)
    return k0 * (k0 - 1.0) / k1


def cap_sd(p, a, b, r):
    pa, ba = sub(p, a), sub(b, a)
    h = max(0.0, min(1.0, dot(pa, ba) / dot(ba, ba)))
    return math.dist(p, add(a, mul(ba, h))) - r


class Sweep:
    """A tapering rounded-square tube from A to B in the yz plane (x is the
    head's side axis): section half-sizes w(t), h(t), squareness pw, rounded
    ends of length e0 (back) / e1 (front)."""
    def __init__(self, a, b, w0, w1, h0, h1, pw=2.4, e0=0.4, e1=0.18, g=1.0, dy=0.0):
        self.a, self.b = a, b
        d = sub(b, a)
        self.L = math.sqrt(dot(d, d))
        self.u = mul(d, 1.0 / self.L)
        up = norm(cross(self.u, (1.0, 0.0, 0.0)))
        self.up = up if up[1] > 0 else mul(up, -1)
        self.w0, self.w1, self.h0, self.h1, self.pw, self.e0, self.e1, self.g = w0, w1, h0, h1, pw, e0, e1, g
        self.dy = dy

    def sd(self, p):
        q = sub(p, self.a)
        lz = dot(q, self.u)
        ly = dot(q, self.up)
        lx = p[0]
        t = lz / self.L
        tc = max(0.0, min(1.0, t))
        w = self.w0 + (self.w1 - self.w0) * tc ** self.g
        h = self.h0 + (self.h1 - self.h0) * tc
        ly -= self.dy * math.sin(math.pi * tc)
        pw = self.pw
        qq = (abs(lx) / w) ** pw + (abs(ly) / h) ** pw
        if t > 1:
            qq += ((lz - self.L) / self.e1) ** 2
        elif t < 0:
            qq += (-lz / self.e0) ** 2
        return (qq ** (1.0 / pw) - 1.0) * min(w, h)


# ------------------------------------------------------------------ the skull (Stage D)
# Head frame: origin = head joint (s = 24), z forward, y up, x right.
# (all sizes in blocks; the reference's head is compact: high cranium, short
# tapered muzzle, large eye framed by brow and cheek, pointed ears)
CRANIUM = ((0.0, 0.24, 0.40), (0.84, 0.72, 0.88))
OCCIPUT = ((0.0, 0.10, -0.06), (0.83, 0.86, 0.56))
THROAT = ((0.0, -0.42, 0.18), (0.64, 0.50, 0.62))
CHEEK = ((0.50, -0.18, 0.88), (0.33, 0.40, 0.55))
MUZZLE = Sweep((0.0, 0.0, 0.95), (0.0, -0.17, 2.58), 0.74, 0.23, 0.56, 0.24, pw=2.5, e0=0.5, e1=0.17, g=0.8)
MAXILLA = Sweep((0.0, -0.30, 0.85), (0.0, -0.28, 2.50), 0.62, 0.20, 0.22, 0.12, pw=2.3, e0=0.4, e1=0.15)
BROW = ((0.42, 0.60, 1.40), (0.60, 0.70, 0.70), 0.12)      # ridge over the eye, back toward the ear
NASAL = ((0.0, 0.46, 1.20), (0.0, 0.05, 2.50), 0.10)          # a gently defined bridge
FOREHEAD = ((0.0, 0.82, 0.70), (0.0, 0.50, 1.45), 0.14)       # the central forehead plane
NOSTRIL = ((0.165, 0.02, 2.55), (0.05, 0.04, 0.11))

# mouth line (y in the head frame) from the corner (below and behind the eye) to the nose
_LZ = [0.66, 0.95, 1.30, 1.70, 2.10, 2.45, 2.80]
_LY = [-0.62, -0.555, -0.49, -0.44, -0.405, -0.375, -0.355]
_LIP = A._pchip(_LZ, _LY)
MOUTH_Z0 = 0.70                    # the mouth corner
HINGE = (0.0, -0.50, 0.46)


def lip(z):
    return _LIP(z)


# eye: centre on the skull at (EYE_Z, EYE_TH), opening half sizes, slant
EYE_Z, EYE_TH = 1.08, 1.10
EYE_RU, EYE_RV, EYE_TILT = 0.33, 0.23, -0.22


def _head_base(p):
    d = e_sd(p, *CRANIUM)
    d = smin(d, e_sd(p, *OCCIPUT), 0.30)
    d = smin(d, e_sd(p, *THROAT), 0.32)
    d = smin(d, MUZZLE.sd(p), 0.36)
    d = smin(d, MAXILLA.sd(p), 0.25)
    for sg in (1, -1):
        c, r = CHEEK
        d = smin(d, e_sd(p, (sg * c[0], c[1], c[2]), r), 0.26)
        a, b, rr = BROW
        d = smin(d, cap_sd(p, (sg * a[0], a[1], a[2]), (sg * b[0], b[1], b[2]), rr), 0.20)
    a, b, rr = NASAL
    d = smin(d, cap_sd(p, a, b, rr), 0.22)
    a, b, rr = FOREHEAD
    d = smin(d, cap_sd(p, a, b, rr), 0.24)
    return d


_EYE = {}


def eye_frame(sg):
    """(centre on the unsocketed skin, outward normal, forward, up) of the eye."""
    if sg in _EYE:
        return _EYE[sg]
    th = sg * EYE_TH
    o = (0.0, axis_y(EYE_Z), EYE_Z)
    dr = (math.sin(th), math.cos(th), 0.0)
    r = _ray(_head_base, o, dr, 1.6)
    E = add(o, mul(dr, r))
    n = grad(_head_base, E)
    fwd = norm(sub((0.0, 0.0, 1.0), mul(n, n[2])))
    up = norm(cross(n, fwd)) if sg > 0 else norm(cross(fwd, n))
    if up[1] < 0:
        up = mul(up, -1)
    # slant: the front corner lower
    ca, sa = math.cos(EYE_TILT), math.sin(EYE_TILT)
    f2 = norm(add(mul(fwd, ca), mul(up, sa)))
    u2 = norm(cross(n, f2)) if sg > 0 else norm(cross(f2, n))
    if u2[1] < 0:
        u2 = mul(u2, -1)
    _EYE[sg] = (E, n, f2, u2)
    return _EYE[sg]


def _almond_r(u, v):
    """Almond metric in units of the opening (1 = the lid edge): pointed
    corners, the upper lid fuller than the lower."""
    k = 1.0 - 0.42 * min(1.0, abs(u)) ** 2
    v2 = v / (k if v > 0 else 0.78 * k)
    return math.hypot(u, v2)


def eye_local(p, sg):
    E, n, f, up = eye_frame(sg)
    q = sub(p, E)
    return dot(q, f) / EYE_RU, dot(q, up) / EYE_RV, dot(q, n)


def _socket_sd(p, sg):
    u, v, w = eye_local(p, sg)
    r = _almond_r(u, v)
    # a shallow bowl: deepest 0.13 at the centre, opening at r = 1
    depth = 0.13 * max(0.0, 1.0 - r * r) - 0.012
    return max((r - 1.0) * 0.16, -(w + depth) if w < 0.25 else w)


def head_sdf(p):
    d = _head_base(p)
    for sg in (1, -1):
        if abs(p[0]) > 0.2 and p[0] * sg > 0:
            d = smax(d, -_socket_sd(p, sg), 0.05)
        c, r = NOSTRIL
        d = smax(d, -e_sd(p, (sg * c[0], c[1], c[2]), r), 0.03)
    # the mouth: the upper head ends at the lip line in front of the corner
    if p[2] > MOUTH_Z0 - 0.25:
        w = smoothstep(MOUTH_Z0 - 0.2, MOUTH_Z0 + 0.12, p[2])
        cut = lip(min(p[2], 2.8)) - p[1] - 2.0 * (1.0 - w)
        d = smax(d, cut, 0.03)
    return d


def grad(f, p, e=1.2e-3):
    dx = f((p[0] + e, p[1], p[2])) - f((p[0] - e, p[1], p[2]))
    dy = f((p[0], p[1] + e, p[2])) - f((p[0], p[1] - e, p[2]))
    dz = f((p[0], p[1], p[2] + e)) - f((p[0], p[1], p[2] - e))
    return norm((dx, dy, dz))


def _ray(f, o, d, rmax, step=0.03):
    """Outermost crossing of f = 0 along o + r d, r in (0, rmax)."""
    r = rmax
    while r > 0 and f(add(o, mul(d, r))) > 0:
        r -= step
    if r <= 0:
        return 0.01
    lo, hi = r, r + step
    for _ in range(16):
        m = 0.5 * (lo + hi)
        if f(add(o, mul(d, m))) > 0:
            hi = m
        else:
            lo = m
    return 0.5 * (lo + hi)


def axis_y(z):
    if z < 0.70:
        return 0.06
    return 0.06 + (-0.13 - 0.06) * smoothstep(0.70, 2.40, z)


# ------------------------------------------------------------------ meshing the skull
HC = 56
H_Z0, H_ZC = -0.42, 2.40           # rear rim / where the front cap starts
NAPE = (-0.42, 0.12)


def _head_rows():
    zs, z = [], H_Z0
    while z < H_ZC - 1e-6:
        zs.append(z)
        z += 0.07 if 0.55 < z < 1.65 else 0.11
    zs.append(H_ZC)
    return zs


def _neck_pt(z, th):
    x, y = A.section(A.L_BODY + min(z, 0.0), th)
    g = 0.975 + 0.06 * smoothstep(NAPE[0], NAPE[0] + 0.22, z)
    return (x * g, y * g, z)


def head_vertex(z, th):
    o = (0.0, axis_y(z), z)
    dr = (math.sin(th), math.cos(th), 0.0)
    p = add(o, mul(dr, _ray(head_sdf, o, dr, 1.7)))
    n = grad(head_sdf, p)
    if z < NAPE[1]:
        k = smoothstep(NAPE[0], NAPE[1], z)
        b = _neck_pt(z, th)
        bn = A.normal(A.L_BODY + min(z, 0.0), th)
        p = lerp(b, p, k)
        n = norm(lerp(bn, n, k))
    return p, n


def cap_vertex(a_deg, th):
    o = (0.0, axis_y(H_ZC), H_ZC)
    a = math.radians(a_deg)
    dr = (math.sin(th) * math.cos(a), math.cos(th) * math.cos(a), math.sin(a))
    p = add(o, mul(dr, _ray(head_sdf, o, dr, 1.2)))
    return p, grad(head_sdf, p)


CAP_A = (9, 18, 27, 36, 46, 56, 66, 76)


def head_model(mat, eye_mat):
    m = SModel()
    zs = _head_rows()
    ths = [2 * math.pi * k / HC for k in range(HC)]
    G, N, Z = [], [], []
    for z in zs:
        row = [head_vertex(z, th) for th in ths]
        G.append([q[0] for q in row])
        N.append([q[1] for q in row])
        Z.append(z)
    # the front cap: rays fanning forward from the last axis point
    for a in CAP_A:
        row = [cap_vertex(a, th) for th in ths]
        G.append([q[0] for q in row])
        N.append([q[1] for q in row])
        Z.append(H_ZC + 0.01 * a)                  # attribute z only (keeps rows ordered)
    for r in range(len(G) - 1):
        za, zb = Z[r], Z[r + 1]
        cen = (0.0, axis_y(min(G[r][0][2], H_ZC)), 0.5 * (G[r][0][2] + G[r + 1][0][2]))
        for k in range(HC):
            k2 = (k + 1) % HC
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            pts = [G[r][k], G[r][k2], G[r + 1][k2], G[r + 1][k]]
            vn = [N[r][k], N[r][k2], N[r + 1][k2], N[r + 1][k]]
            va = [(G[r][k][2], ths[k]), (G[r][k2][2], th2), (G[r + 1][k2][2], th2), (G[r + 1][k][2], ths[k])]
            m.add_out(pts, mat, _inside_of(pts, cen), vn, va)
    # nose tip
    o = (0.0, axis_y(H_ZC), H_ZC)
    tipp = add(o, mul((0.0, 0.0, 1.0), _ray(head_sdf, o, (0.0, 0.0, 1.0), 1.2)))
    tn = grad(head_sdf, tipp)
    last = len(G) - 1
    for k in range(HC):
        k2 = (k + 1) % HC
        th2 = 2 * math.pi if k2 == 0 else ths[k2]
        m.add_out([G[last][k], G[last][k2], tipp], mat, o, [N[last][k], N[last][k2], tn],
                  [(G[last][k][2], ths[k]), (G[last][k2][2], th2), (tipp[2], ths[k])])
    # the rear rim: tucked into the neck (hidden), shaded with the rim's normals
    ring = G[0]
    yc = sum(q[1] for q in ring) / len(ring)
    tip = (0.0, yc, H_Z0 - 0.45)
    for k in range(HC):
        k2 = (k + 1) % HC
        th2 = 2 * math.pi if k2 == 0 else ths[k2]
        m.add_out([ring[k], ring[k2], tip], mat, (0.0, 0.05, H_Z0 + 0.3), [N[0][k], N[0][k2], N[0][k]],
                  [(H_Z0, ths[k]), (H_Z0, th2), (H_Z0 - 0.45, ths[k])])
    for sg in (1, -1):
        eye(m, eye_mat, sg)
    return m


def _inside_of(pts, cen):
    """A point just inside the surface patch (for the outward winding test)."""
    return cen


# ------------------------------------------------------------------ the eye (Stage E)
def eye(m, mat, sg):
    """A gently domed eye lens set INTO the socket: its rim lies below the
    lid edge, so the skull's own socket walls are the lids. Attributes (u, v)
    in the opening's units (1 = the lid edge)."""
    E, n, f, up = eye_frame(sg)
    NP = 28
    rings = (0.0, 0.3, 0.55, 0.78, 0.95, 1.12, 1.3)
    prev = None
    for rr in rings:
        cur = []
        for k in range(NP):
            ph = 2 * math.pi * k / NP
            u, v = math.cos(ph) * rr, math.sin(ph) * rr
            # follow the almond so the lens fills the opening evenly
            kk = 1.0 - 0.42 * min(1.0, abs(u)) ** 2
            v = v * (kk if v > 0 else 0.78 * kk)
            dome = 0.045 * max(0.0, 1.0 - rr * rr)
            w = -0.075 + dome - 0.06 * max(0.0, rr - 1.0)
            p = add(E, add(add(mul(f, u * EYE_RU), mul(up, v * EYE_RV)), mul(n, w)))
            cur.append((p, (u, v)))
        if prev is None:
            ctr = (add(E, mul(n, -0.075 + 0.045)), (0.0, 0.0))
            for k in range(NP):
                k2 = (k + 1) % NP
                m.add_out([ctr[0], cur[k][0], cur[k2][0]], mat, add(E, mul(n, -0.5)), None,
                          [ctr[1], cur[k][1], cur[k2][1]])
        else:
            for k in range(NP):
                k2 = (k + 1) % NP
                m.add_out([prev[k][0], prev[k2][0], cur[k2][0], cur[k][0]], mat, add(E, mul(n, -0.5)), None,
                          [prev[k][1], prev[k2][1], cur[k2][1], cur[k][1]])
        prev = cur


# ------------------------------------------------------------------ the lower jaw (Stage E)
MANDIBLE = Sweep((0.0, -0.68, 0.40), (0.0, -0.52, 2.42), 0.58, 0.18, 0.34, 0.15, pw=2.2, e0=0.35, e1=0.16, g=0.9)
JAW_ANGLE = ((0.42, -0.62, 0.62), (0.30, 0.36, 0.46))


_JBZ = [0.35, 0.85, 1.35, 1.85, 2.25, 2.50, 2.62]
_JBY = [-1.00, -0.95, -0.87, -0.77, -0.68, -0.60, -0.55]
_JB = A._pchip(_JBZ, _JBY)
_JW = {}


def jaw_w(z):
    """The jaw's half width follows the face's width at the lip line, so the
    side of the head continues into the jaw (no narrow tray under a wide head)."""
    k = round(min(max(z, MOUTH_Z0), 2.62), 2)
    if k not in _JW:
        _JW[k] = 0.95 * lip_half_width(k)
    return _JW[k]


def jaw_sdf(p):
    x, y, z = p
    zc = min(max(z, 0.35), 2.62)
    w = jaw_w(zc)
    top = lip(max(zc, MOUTH_Z0)) - 0.008 - 0.03 * math.exp(-(x / (0.5 * w)) ** 2) * smoothstep(0.9, 1.3, zc)
    bot = _JB(zc)
    yc, h = 0.5 * (top + bot), 0.5 * (top - bot)
    # flat top (the mouth closes tight), rounded flanks, a full underside
    py = (y - yc) / h
    qq = (abs(x) / w) ** 2.3 + (abs(py) ** (6.0 if py > 0 else 2.2))
    if z > 2.62:
        qq += ((z - 2.62) / 0.13) ** 2
    elif z < 0.35:
        qq += ((0.35 - z) / 0.32) ** 2
    d = (qq ** (1 / 2.3) - 1.0) * min(w, h)
    for sg in (1, -1):
        c, r = JAW_ANGLE
        d = smin(d, e_sd(p, (sg * c[0], c[1], c[2]), r), 0.22)
    d = smax(d, y - top, 0.02)
    return d


def jaw_axis_y(z):
    return lip(max(z, MOUTH_Z0)) - 0.17


J_Z0, J_ZC = 0.34, 2.40
JC = 40


def jaw_model(mat):
    m = SModel()
    zs, z = [], J_Z0
    while z < J_ZC - 1e-6:
        zs.append(z)
        z += 0.12
    zs.append(J_ZC)
    ths = [2 * math.pi * k / JC for k in range(JC)]
    G, N = [], []
    for z in zs:
        o = (0.0, jaw_axis_y(z), z)
        row, nr = [], []
        for th in ths:
            dr = (math.sin(th), math.cos(th), 0.0)
            p = add(o, mul(dr, _ray(jaw_sdf, o, dr, 1.0, 0.02)))
            row.append(p)
            nr.append(grad(jaw_sdf, p))
        G.append(row)
        N.append(nr)
    for a in (12, 26, 40, 54, 68, 80):
        o = (0.0, jaw_axis_y(J_ZC), J_ZC)
        ar = math.radians(a)
        row, nr = [], []
        for th in ths:
            dr = (math.sin(th) * math.cos(ar), math.cos(th) * math.cos(ar), math.sin(ar))
            p = add(o, mul(dr, _ray(jaw_sdf, o, dr, 0.8, 0.02)))
            row.append(p)
            nr.append(grad(jaw_sdf, p))
        G.append(row)
        N.append(nr)
    hp = HINGE
    for r in range(len(G) - 1):
        cen = (0.0, jaw_axis_y(min(G[r][0][2], J_ZC)), 0.5 * (G[r][0][2] + G[r + 1][0][2]))
        for k in range(JC):
            k2 = (k + 1) % JC
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            pts = [G[r][k], G[r][k2], G[r + 1][k2], G[r + 1][k]]
            m.add_out([sub(q, hp) for q in pts], mat, sub(cen, hp), [N[r][k], N[r][k2], N[r + 1][k2], N[r + 1][k]],
                      [(pts[0][2], ths[k]), (pts[1][2], th2), (pts[2][2], th2), (pts[3][2], ths[k])])
    o = (0.0, jaw_axis_y(J_ZC), J_ZC)
    tipp = add(o, mul((0, 0, 1.0), _ray(jaw_sdf, o, (0.0, 0.0, 1.0), 0.8, 0.02)))
    tn = grad(jaw_sdf, tipp)
    last = len(G) - 1
    for k in range(JC):
        k2 = (k + 1) % JC
        th2 = 2 * math.pi if k2 == 0 else ths[k2]
        m.add_out([sub(G[last][k], hp), sub(G[last][k2], hp), sub(tipp, hp)], mat, sub(o, hp),
                  [N[last][k], N[last][k2], tn], [(G[last][k][2], ths[k]), (G[last][k2][2], th2), (tipp[2], ths[k])])
    ring = G[0]
    c = mul(add(add(ring[0], ring[JC // 2]), (0, 0, 0)), 0.5)
    tip = (0.0, c[1], J_Z0 - 0.2)
    for k in range(JC):
        k2 = (k + 1) % JC
        m.add_out([sub(ring[k], hp), sub(ring[k2], hp), sub(tip, hp)], mat, sub((0.0, c[1], J_Z0 + 0.3), hp),
                  [N[0][k], N[0][k2], N[0][k]], [(J_Z0, ths[k]), (J_Z0, ths[k2]), (J_Z0 - 0.2, ths[k])])
    return m


def lip_half_width(z):
    """Half width of the upper head just above the lip line."""
    y = lip(z) + 0.02
    lo, hi = 0.0, 1.4
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        if head_sdf((mid, y, z)) < 0:
            lo = mid
        else:
            hi = mid
    return lo


# ------------------------------------------------------------------ lofted organs and crystals
def frame_of(d, hint):
    d = norm(d)
    h = hint if abs(dot(norm(hint), d)) < 0.95 else (1.0, 0.0, 0.0)
    ex = norm(cross(h, d))
    ey = cross(d, ex)
    return d, ex, ey


def _hash(a, b, c=0):
    x = (a * 374761393 + b * 668265263 + c * 2147483647) & 0xffffffff
    x = ((x ^ (x >> 13)) * 1274126177) & 0xffffffff
    return ((x ^ (x >> 16)) & 0xffff) / 65535.0


def organ(m, mat, base, d, L, W, T, curve, hint, n_t=9, n_s=12, concave=0.55, tip_bend=0.0, sink=0.18, tag=None):
    """A skin organ (ear, lateral fin): a curved spine, a leaf section that is
    convex at the back and dished at the front, a broad root sunk into the
    skull, a sharp tip. Smooth normals. Attributes (t, u): t 0 root .. 1 tip,
    u = position round the section (0..1, < 0.5 = the front face)."""
    d0, ex, ey = frame_of(d, hint)

    def spine(t):
        tt = t * (1 + sink) - sink
        return add(add(base, mul(d0, tt * L)), mul(curve, max(0.0, tt) ** 2 * L))

    def width(t):
        if t < 0.0:
            return 1.08
        return (1.0 + 0.18 * math.sin(min(1.0, t / 0.35) * math.pi * 0.5) * (1 - t)) * (1 - t) ** 0.85

    ts = [k / (n_t - 1) for k in range(n_t)]
    rings = []
    for t in ts:
        c = spine(t)
        tn = norm(sub(spine(min(1.0, t + 0.02)), spine(max(0.0, t - 0.02))))
        ax = norm(sub(ex, mul(tn, dot(ex, tn))))
        ay = cross(tn, ax)
        w = W * width(t)
        tk = T * width(t) ** 0.7
        ring = []
        for j in range(n_s):
            ph = 2 * math.pi * j / n_s
            x = 0.5 * w * math.cos(ph)
            y = 0.5 * tk * math.sin(ph)
            if math.sin(ph) > 0:                         # the dished front face
                y -= concave * tk * math.sin(ph) ** 2 * (1 - abs(math.cos(ph)) ** 2)
            ring.append(add(c, add(mul(ax, x), mul(ay, y))))
        rings.append((t, c, ring, ax, ay, w, tk))
    tipp = add(spine(1.0), mul(rings[-1][4], tip_bend))
    # normals from the surface itself, oriented like the undished section's
    NR = []
    for i, (t, c, ring, ax, ay, w, tk) in enumerate(rings):
        a_ = rings[max(0, i - 1)][2]
        b_ = rings[min(len(rings) - 1, i + 1)][2]
        nr = []
        for j in range(n_s):
            ph = 2 * math.pi * j / n_s
            tu = sub(ring[(j + 1) % n_s], ring[j - 1])
            ts = sub(b_[j], a_[j]) if i < len(rings) - 1 else sub(tipp, a_[j])
            nn = norm(cross(tu, ts))
            nom = add(mul(ax, math.cos(ph) / max(w, 1e-3)), mul(ay, math.sin(ph) / max(tk, 1e-3)))
            if dot(nn, nom) < 0:
                nn = mul(nn, -1)
            nr.append(nn)
        NR.append(nr)
    for i in range(len(rings) - 1):
        t0, c0, R0 = rings[i][:3]
        t1, c1, R1 = rings[i + 1][:3]
        last = i == len(rings) - 2
        for j in range(n_s):
            j2 = (j + 1) % n_s
            u0, u1 = j / n_s, (j + 1) / n_s
            nn = [NR[i][j], NR[i][j2], NR[i + 1][j2], NR[i + 1][j]]
            # winding from the oriented normals (the dished front lies behind the
            # spine, so the spine is no inside point there; a wrong winding is culled)
            pts = [R0[j], R0[j2], tipp] if last else [R0[j], R0[j2], R1[j2], R1[j]]
            cen = mul(add(add(pts[0], pts[1]), pts[2]), 1.0 / 3)
            avn = norm(add(add(nn[0], nn[1]), add(nn[2], nn[3])))
            ins = sub(cen, mul(avn, 0.05))
            if last:
                m.add_out(pts, mat, ins, nn[:3], [(t0, u0), (t0, u1), (1.0, 0.5 * (u0 + u1))], tag)
            else:
                m.add_out(pts, mat, ins, nn, [(t0, u0), (t0, u1), (t1, u1), (t1, u0)], tag)


XT = {}         # seed -> (kind, tipglow, rootdeep)
PROFILES = {
    # t: width factor (thickness follows with its own power); designed shapes, not scaled copies
    'horn':   ((-0.14, 1.32), (0.0, 1.12), (0.10, 1.0), (0.24, 0.93), (0.40, 0.80), (0.56, 0.64), (0.70, 0.48),
               (0.82, 0.33), (0.92, 0.18), (1.0, 0.0)),
    'blade':  ((-0.14, 1.25), (0.0, 1.05), (0.14, 1.10), (0.30, 1.04), (0.46, 0.90), (0.62, 0.70), (0.76, 0.48),
               (0.88, 0.26), (1.0, 0.0)),
    'spire':  ((-0.14, 1.3), (0.0, 1.0), (0.18, 0.84), (0.38, 0.66), (0.58, 0.47), (0.76, 0.29), (0.90, 0.13),
               (1.0, 0.0)),
    'shard':  ((-0.16, 1.2), (0.0, 1.05), (0.20, 1.12), (0.40, 0.98), (0.62, 0.64), (0.82, 0.30), (1.0, 0.0)),
    'mound':  ((-0.25, 1.15), (0.0, 1.0), (0.35, 0.72), (0.70, 0.34), (1.0, 0.0)),
    'tooth':  ((-0.1, 1.0), (0.0, 1.0), (0.3, 0.8), (0.65, 0.45), (1.0, 0.0)),
}


def xtal(m, mat, base, d, L, W, T, kind, seed, curve=(0.0, 0.0, 0.0), hint=(0, 1, 0), sides=6, twist=0.0,
         tipglow=0.7, rootdeep=0.3, sink=1.0):
    """A designed crystal: a curved axis, an irregular polygon section of
    width W and thickness T whose facets keep their own widths along the
    length, a flared root sunk below the surface, a profile per kind, an
    off-centre tip. Flat facets (no smoothing). Attributes (t, u, facet id)."""
    XT[seed] = (kind, tipglow, rootdeep, sides)
    d0, ex, ey = frame_of(d, hint)
    prof = PROFILES[kind]
    step = 2 * math.pi / sides
    ang = [k * step + (_hash(seed, k, 1) - 0.5) * 0.6 * step for k in range(sides)]
    rad = [0.78 + 0.44 * _hash(seed, k, 2) for k in range(sides)]
    tipo = ((_hash(seed, 3, 3) - 0.5) * 0.25 * W, (_hash(seed, 4, 3) - 0.5) * 0.25 * T)

    def spine(t):
        p = add(base, mul(d0, t * L))
        return add(p, mul(curve, max(0.0, t) ** 2 * L))
    rings = []
    for t, wf in prof:
        tt = t * sink
        c = spine(tt)
        if wf <= 0:
            rings.append((tt, None, add(c, add(mul(ex, tipo[0]), mul(ey, tipo[1])))))
            continue
        tw = twist * max(0.0, tt)
        cw, sw = math.cos(tw), math.sin(tw)
        ax = add(mul(ex, cw), mul(ey, sw))
        ay = add(mul(ey, cw), mul(ex, -sw))
        ring = []
        for k in range(sides):
            a = ang[k] + 0.12 * math.sin(3.1 * tt + 2 * k + seed)
            rr = rad[k] * (1 + 0.1 * math.sin(4.3 * tt + k * 1.7 + seed * 0.3))
            ring.append(add(c, add(mul(ax, 0.5 * W * wf * rr * math.cos(a)),
                                   mul(ay, 0.5 * T * wf ** 0.9 * rr * math.sin(a)))))
        rings.append((tt, ring, c))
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


if __name__ == '__main__':
    for s in (24, 22.5, 21, 19, 17, 14, 11, 8, 5, 3, 1.5, 0):
        W, Hu, Hd = A.params(s)[:3]
        print(f's {s:5.1f}  width {2 * W:.2f}  height {Hu + Hd:.2f}  (up {Hu:.2f} down {Hd:.2f})')
    for sg in (1,):
        print('eye', eye_frame(sg))
    print('nose tip z', add((0, axis_y(H_ZC), H_ZC), mul((0, 0, 1), _ray(head_sdf, (0, axis_y(H_ZC), H_ZC), (0, 0, 1), 1.2))))
