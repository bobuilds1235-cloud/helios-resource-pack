"""Borelius v8 geometry: anatomical section-loft skull, the jaw cut from the
same surface, carved eyes and nostrils, and the v8 body mass.

See V8_RECORD.md (Stage B) for why v7's blob skull could not work. Here the
head's half section is a DESIGNED polygon at 9 stations (top ridge, bridge
edge, brow, orbit, cheekbone, lip, jaw side, jaw underside), interpolated
along the head by monotone cubics, rounded slightly, and used as a signed
distance field. The surface is meshed by rays from an inner axis (the v7
mesher), so texture coordinates and smooth normals are unchanged in kind.
All sizes are final (no uniform head scale).
"""
import math
import anat as A
import v7geo as G7
from bmesh import add, sub, mul, dot, cross, norm, lerp
from smesh import SModel, smoothstep

smin, smax, e_sd, cap_sd, grad, _ray = G7.smin, G7.smax, G7.e_sd, G7.cap_sd, G7.grad, G7._ray
organ, xtal, XT, PROFILES, frame_of, _hash = G7.organ, G7.xtal, G7.XT, G7.PROFILES, G7.frame_of, G7._hash

# ------------------------------------------------------------------ body mass (Stage C)
# The owner's target silhouette: a head clearly larger than the neck behind
# it, a slender upper neck, the back rising first (withers), the belly
# lowest further back, a gentle waist, a second smaller swell (hips), then a
# tail that keeps volume. Upper and lower contours are keyed separately.
#        f      width  upper  lower  full   low    ridge  keel
PROF8 = [(0.000, 0.56, 0.66, 0.58, 0.02, 0.10, 0.05, 0.00),   # nape: narrower than the cranium
         (0.045, 0.41, 0.50, 0.44, 0.02, 0.12, 0.055, 0.00),   # v9: the neck dip right behind the skull
         (0.105, 0.52, 0.64, 0.55, 0.03, 0.11, 0.05, 0.00),   # the upper neck expands
         (0.170, 0.76, 0.92, 0.78, 0.05, 0.08, 0.04, 0.00),   # base of the neck
         (0.235, 0.98, 1.16, 0.98, 0.07, 0.05, 0.035, 0.00),   # shoulders: the back highest
         (0.305, 1.08, 1.16, 1.12, 0.09, 0.04, 0.03, 0.00),   # the fuller chest / torso
         (0.385, 1.03, 1.02, 1.12, 0.09, 0.04, 0.025, 0.00),  # the belly lowest, behind the chest
         (0.460, 0.85, 0.84, 0.88, 0.08, 0.045, 0.025, 0.00),
         (0.530, 0.64, 0.66, 0.66, 0.06, 0.05, 0.028, 0.005),  # v9: a clear waist
         (0.605, 0.78, 0.86, 0.76, 0.07, 0.05, 0.03, 0.01),    # hips: the secondary muscular region
         (0.665, 0.79, 0.82, 0.74, 0.06, 0.05, 0.032, 0.015),
         (0.730, 0.64, 0.67, 0.58, 0.04, 0.06, 0.035, 0.02),   # the tail root
         (0.805, 0.50, 0.53, 0.45, 0.03, 0.065, 0.04, 0.025),
         (0.875, 0.39, 0.42, 0.35, 0.02, 0.07, 0.045, 0.03),
         (0.945, 0.29, 0.31, 0.26, 0.015, 0.075, 0.05, 0.035),
         (1.000, 0.22, 0.24, 0.19, 0.01, 0.08, 0.05, 0.04)]


def install_body():
    A.PROF = PROF8
    A._FS = [p[0] for p in PROF8]
    A._CURVES = [A._pchip(A._FS, [p[k] for p in PROF8]) for k in range(1, 8)]


install_body()

# ------------------------------------------------------------------ the skull loft (Stage D)
# Head frame: origin = head joint (s = 24), z forward, y up, x right.
# Half section, top centre round the right side to the underside centre:
#   T top centre, R nasal-ridge shoulder, B bridge / brow edge, O orbit rim,
#   E lower orbit (the eye lies on O-E), C cheekbone, L mouth-line level,
#   J jaw side, U underside centre.
# v9 (owner's V9 brief, part 3): a SHORTER muzzle that tapers in width AND
# height, a taller domed cranium behind and above the eye, broad cheekbones,
# a clear stop (brow -> muzzle) and a thick jaw at the hinge tapering to the
# chin. The reference reads fox/otter-like: cranium ~ as long as the muzzle.
HZ = [-0.55, -0.10, 0.30, 0.70, 1.05, 1.35, 1.65, 1.92, 2.12]
#        T      R            B            O            E            C             L             J             U
HSEC = [(.76, (.18, .76), (.46, .71), (.64, .50), (.70, .26), (.71, .00), (.62, -.36), (.34, -.62), -.69),
        (.95, (.20, .95), (.55, .87), (.77, .61), (.83, .32), (.85, .02), (.76, -.40), (.40, -.75), -.81),
        (1.01, (.20, 1.01), (.59, .93), (.83, .63), (.89, .30), (.93, -.03), (.80, -.46), (.41, -.82), -.88),
        (.95, (.20, .95), (.66, .86), (.70, .61), (.78, .24), (.91, -.08), (.76, -.48), (.39, -.84), -.90),   # brow edge over the socket, cheekbone
        (.80, (.17, .80), (.58, .75), (.56, .52), (.63, .16), (.73, -.11), (.63, -.45), (.33, -.78), -.84),   # the eye: brow shelf above, cheek below
        (.64, (.13, .64), (.40, .59), (.45, .42), (.50, .12), (.555, -.14), (.50, -.38), (.26, -.67), -.73),  # the stop
        # V9 pass F (rig: the muzzle read as a tall blunt box from the front and 3/4):
        # the bridge now slopes down to a smaller, narrower nose, as in the reference
        (.49, (.11, .49), (.27, .45), (.35, .32), (.39, .07), (.41, -.14), (.37, -.32), (.20, -.57), -.63),
        (.36, (.085, .36), (.185, .325), (.25, .22), (.28, .02), (.29, -.13), (.27, -.27), (.15, -.47), -.53),
        (.23, (.06, .23), (.12, .2), (.165, .12), (.185, -.01), (.19, -.11), (.18, -.22), (.11, -.38), -.43)]
H_RND = [0.07, 0.075, 0.065, 0.045, 0.04, 0.035, 0.03, 0.028, 0.025]
NOSE_Z, NOSE_L = 2.12, 0.16          # the front: a rounded, slightly pointed nose (not a vertical cut)
Z_TIP = NOSE_Z + 0.14                # where the mouth line ends at the front


def _curves():
    cols = []
    cols.append([s[0] for s in HSEC])
    for j in range(1, 8):
        cols.append([s[j][0] for s in HSEC])
        cols.append([s[j][1] for s in HSEC])
    cols.append([s[8] for s in HSEC])
    return [A._pchip(HZ, c) for c in cols] + [A._pchip(HZ, H_RND)]


_HCV = _curves()
_SEC_CACHE = {}


def head_poly(z):
    """The right half section at z as [(x, y)] from T to U, and the rounding."""
    k = round(min(max(z, HZ[0]), HZ[-1]), 3)
    if k in _SEC_CACHE:
        return _SEC_CACHE[k]
    v = [c(k) for c in _HCV]
    pts = [(0.0, v[0])]
    for j in range(7):
        pts.append((v[1 + 2 * j], v[2 + 2 * j]))
    pts.append((0.0, v[15]))
    _SEC_CACHE[k] = (pts, v[16])
    return _SEC_CACHE[k]


def _poly_sd(x, y, half):
    """Signed distance to the closed polygon formed by the half section and
    its mirror (inside < 0)."""
    poly = half + [(-q[0], q[1]) for q in reversed(half[1:-1])]
    n = len(poly)
    d = 1e9
    s = 1.0
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[i - 1]
        ex, ey = bx - ax, by - ay
        wx, wy = x - ax, y - ay
        L2 = ex * ex + ey * ey
        t = max(0.0, min(1.0, (wx * ex + wy * ey) / L2)) if L2 > 0 else 0.0
        dx, dy = wx - ex * t, wy - ey * t
        d = min(d, dx * dx + dy * dy)
        c1 = y >= ay
        c2 = y < by
        c3 = ex * wy > ey * wx
        if (c1 and c2 and c3) or (not c1 and not c2 and not c3):
            s = -s
    return s * math.sqrt(d)


def full_sd(p):
    """The whole head with the mouth closed (upper head + jaw as one form)."""
    x, y, z = p
    if z > NOSE_Z:
        t = (z - NOSE_Z) / NOSE_L
        if t >= 1.0:
            return (t - 1.0) * NOSE_L + 0.01
        half, r = head_poly(NOSE_Z)
        yc = 0.5 * (half[0][1] + half[-1][1]) - 0.02
        k = math.sqrt(max(1e-4, 1.0 - t ** 2.1))           # v9: a rounded, gently pointed nose
        return _poly_sd(x / k, yc + (y - yc) / k, half) * k - r
    half, r = head_poly(z)
    return _poly_sd(x, y, half) - r


# mouth line (head frame) from the corner (curving down into the cheek) to the nose
_LZ = [0.76, 0.95, 1.20, 1.45, 1.70, 1.92, 2.12, 2.26]
_LY = [-0.57, -0.475, -0.415, -0.36, -0.315, -0.275, -0.235, -0.22]
_LIP = A._pchip(_LZ, _LY)
MOUTH_Z0 = 0.80                    # the mouth corner (v9: under the rear of the eye)
HINGE = (0.0, -0.58, 0.62)         # the jaw pivot: inside the jaw's rear, behind the corner


def lip(z):
    return _LIP(z)


_LW = {}


def lip_half_width(z):
    """Half width of the closed head at the mouth line."""
    k = round(min(max(z, MOUTH_Z0), NOSE_Z + 0.1), 2)
    if k not in _LW:
        y = lip(k)
        lo, hi = 0.0, 1.4
        for _ in range(24):
            mid = 0.5 * (lo + hi)
            if full_sd((mid, y, k)) < 0:
                lo = mid
            else:
                hi = mid
        _LW[k] = lo
    return _LW[k]


def vault(x, z):
    """The palate rises toward the middle (the mouth is a real cavity)."""
    w = max(0.12, lip_half_width(z))
    return 0.13 * max(0.0, 1.0 - (x / (0.86 * w)) ** 2) * smoothstep(MOUTH_Z0, MOUTH_Z0 + 0.35, z) * (1 - smoothstep(1.86, 2.14, z))


def trough(x, z):
    w = max(0.12, lip_half_width(z))
    return 0.11 * max(0.0, 1.0 - (x / (0.76 * w)) ** 2) * smoothstep(MOUTH_Z0, MOUTH_Z0 + 0.4, z) * (1 - smoothstep(1.78, 2.06, z))


# eye: centre (z, y) on the side face, opening half sizes (an almond about
# 0.56 x 0.28 block: ~17 % of the head length), slant
EYE_Z, EYE_Y = 0.98, 0.32
EYE_RU, EYE_RV, EYE_TILT = 0.29, 0.19, -0.07
EYE_FWD = 0.36
NOSTRIL = ((0.08, 0.17, 2.24), (0.125, 0.14, 2.12), 0.026)


_EYE = {}


def eye_frame(sg):
    if sg in _EYE:
        return _EYE[sg]
    o = (0.0, EYE_Y, EYE_Z)
    dr = (float(sg), 0.0, 0.0)
    r = _ray(full_sd, o, dr, 1.4, 0.01)
    E = add(o, mul(dr, r))
    n = grad(full_sd, E)
    # the eye looks a little forward and up (aware, not a fish's side eye):
    # the socket is cut deeper at the rear corner, shallower at the front
    n = norm(add(n, (0.0, 0.22, EYE_FWD)))
    fwd = norm(sub((0.0, 0.0, 1.0), mul(n, n[2])))
    up = norm(cross(n, fwd)) if sg > 0 else norm(cross(fwd, n))
    if up[1] < 0:
        up = mul(up, -1)
    ca, sa = math.cos(EYE_TILT), math.sin(EYE_TILT)
    f2 = norm(add(mul(fwd, ca), mul(up, sa)))
    u2 = norm(cross(n, f2)) if sg > 0 else norm(cross(f2, n))
    if u2[1] < 0:
        u2 = mul(u2, -1)
    _EYE[sg] = (E, n, f2, u2)
    return _EYE[sg]


def almond_r(u, v):
    """1 = the lid edge. Pointed corners; the upper lid a flatter, firmer arc,
    the lower one rounder and softer."""
    k = 1.0 - 0.45 * min(1.0, abs(u)) ** 2
    if v > 0:
        v2 = v / (k * (1.0 - 0.18 * max(0.0, u)))       # the upper lid lower toward the front corner
    else:
        v2 = v / (0.85 * k)
    return math.hypot(u, v2)


def eye_local(p, sg):
    E, n, f, up = eye_frame(sg)
    q = sub(p, E)
    return dot(q, f) / EYE_RU, dot(q, up) / EYE_RV, dot(q, n)


def _socket(p, sg):
    u, v, w = eye_local(p, sg)
    r = almond_r(u, v)
    depth = 0.10 * max(0.0, 1.0 - r * r) - 0.01
    return max((r - 1.0) * 0.12, -(w + depth) if w < 0.2 else w)


def head_sdf(p):
    """The upper head: the closed form above the mouth line (vaulted palate),
    eye sockets and nostrils carved."""
    d = full_sd(p)
    x, y, z = p
    for sg in (1, -1):
        if p[0] * sg > 0.25 and 0.5 < z < 1.5:
            d = smax(d, -_socket(p, sg), 0.04)
        a, b, r = NOSTRIL
        d = smax(d, -cap_sd(p, (sg * a[0], a[1], a[2]), (sg * b[0], b[1], b[2]), r), 0.02)
    if z > MOUTH_Z0 - 0.22:
        # the lower edge slides up to the lip over 0.3: a sloped edge the jaw (3 mm inside) meets
        # without a cliff (the old 0.15 window left a vertical seam in game)
        w = smoothstep(MOUTH_Z0 - 0.21, MOUTH_Z0 + 0.10, z)
        cut = lip(min(z, Z_TIP)) + vault(x, z) - y - 0.55 * (1.0 - w)
        d = smax(d, cut, 0.014)
    return d


J_Z0 = 0.30


def jaw_sdf(p):
    """The lower jaw: the SAME closed form below the mouth line, a trough for
    the mouth floor, tucked 2 cm in where it hides behind the corner."""
    x, y, z = p
    d = full_sd(p) + 0.003 + 0.017 * smoothstep(0.50, 0.36, z)   # 3 mm inside the head form, deeper where the cheek hides it
    d = smax(d, y - (lip(min(max(z, MOUTH_Z0 - 0.3), Z_TIP)) - 0.006 - trough(x, z)), 0.012)
    d = smax(d, (J_Z0 - z) * 1.0, 0.08)                  # the rear end, inside the cheek
    return d


def axis_y(z):
    return _AX(z)


_AX = A._pchip([-0.55, 0.30, 0.70, 1.05, 1.35, 1.65, 1.92, 2.12, 2.26],
               [0.03, 0.08, 0.10, 0.07, 0.04, 0.03, 0.02, 0.01, 0.0])


def jaw_axis_y(z):
    zz = min(max(z, MOUTH_Z0 - 0.3), Z_TIP - 0.05)
    return lip(zz) - 0.45 * (lip(zz) - head_poly(min(zz, NOSE_Z))[0][-1][1])


# ------------------------------------------------------------------ meshing
HC = 64
H_Z0, H_ZC = -0.55, 2.11
NAPE = (-0.55, 0.05)


def _head_rows():
    zs, z = [], H_Z0
    while z < H_ZC - 1e-6:
        zs.append(z)
        z += 0.06 if 0.45 < z < 1.55 else 0.09
    zs.append(H_ZC)
    return zs


def _neck_pt(z, th):
    x, y = A.section(A.L_BODY + min(z, 0.0), th)
    g = 0.975 + 0.06 * smoothstep(NAPE[0], NAPE[0] + 0.22, z)
    return (x * g, y * g, z)


def head_vertex(z, th):
    o = (0.0, axis_y(z), z)
    dr = (math.sin(th), math.cos(th), 0.0)
    p = add(o, mul(dr, _ray(head_sdf, o, dr, 1.6, 0.02)))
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
    p = add(o, mul(dr, _ray(head_sdf, o, dr, 1.0, 0.01)))
    return p, grad(head_sdf, p)


CAP_A = (10, 22, 34, 46, 58, 70, 80)


def warp_angles(n, th_edge, w):
    """n ray angles round the section (0 = up, clockwise seen from the front):
    uniform, but with w > 0 samples concentrated on the mouth edge th_edge
    (each side) so the lip is a crisp line, not a chamfer between rays."""
    h = n // 2
    a = th_edge / math.pi
    if 0.08 < a < 0.92:
        knots = [(0.0, 0.0), ((round(a * h) - 1) / h, a - 0.045), (round(a * h) / h, a), ((round(a * h) + 1) / h, a + 0.03), (1.0, 1.0)]
    else:
        knots = [(0.0, 0.0), (1.0, 1.0)]
    out = []
    for k in range(n):
        t = k / h
        side = 1.0
        if t > 1.0:
            t, side = 2.0 - t, -1.0
        for i in range(len(knots) - 1):
            if knots[i][0] <= t <= knots[i + 1][0]:
                t0, a0 = knots[i]
                t1, a1 = knots[i + 1]
                aw = a0 + (a1 - a0) * (t - t0) / max(1e-9, t1 - t0)
                break
        aa = (1 - w) * t + w * aw
        th = aa * math.pi
        out.append(th if side > 0 else 2 * math.pi - th)
    return out


def _grid_model(m, G, N, Z, TH, mat, axis_fn, hp=None):
    n = len(TH[0])
    off = (lambda q: sub(q, hp)) if hp else (lambda q: q)
    for r in range(len(G) - 1):
        for k in range(n):
            k2 = (k + 1) % n
            pts = [G[r][k], G[r][k2], G[r + 1][k2], G[r + 1][k]]
            vn = [N[r][k], N[r][k2], N[r + 1][k2], N[r + 1][k]]
            # the inside point: just under this patch along its own normal
            cen = mul(add(add(pts[0], pts[1]), add(pts[2], pts[3])), 0.25)
            av = norm(add(add(vn[0], vn[1]), add(vn[2], vn[3])))
            ins = sub(cen, mul(av, 0.04))
            ta, tb = TH[r][k], TH[r + 1][k]
            ta2 = 2 * math.pi if k2 == 0 else TH[r][k2]
            tb2 = 2 * math.pi if k2 == 0 else TH[r + 1][k2]
            va = [(Z[r], ta), (Z[r], ta2), (Z[r + 1], tb2), (Z[r + 1], tb)]
            m.add_out([off(q) for q in pts], mat, off(ins), vn, va)


def head_model(mat, eye_mat):
    m = SModel()
    zs = _head_rows()
    ths = [2 * math.pi * k / HC for k in range(HC)]
    G, N, Z, TH = [], [], [], []
    for z in zs:
        w = smoothstep(MOUTH_Z0 - 0.22, MOUTH_Z0 + 0.22, z)   # spread: a quick change twisted the quads into a crease
        zz = max(z, MOUTH_Z0)
        te = math.atan2(lip_half_width(zz), lip(zz) - axis_y(zz))
        rt = warp_angles(HC, te, w)
        row = [head_vertex(z, th) for th in rt]
        G.append([q[0] for q in row])
        N.append([q[1] for q in row])
        Z.append(z)
        TH.append(rt)
    for a in CAP_A:
        row = [cap_vertex(a, th) for th in ths]
        G.append([q[0] for q in row])
        N.append([q[1] for q in row])
        Z.append(H_ZC + 0.01 * a)
        TH.append(ths)
    _grid_model(m, G, N, Z, TH, mat, axis_y)
    o = (0.0, axis_y(H_ZC), H_ZC)
    tipp = add(o, mul((0.0, 0.0, 1.0), _ray(head_sdf, o, (0.0, 0.0, 1.0), 1.0, 0.01)))
    tn = grad(head_sdf, tipp)
    last = len(G) - 1
    for k in range(HC):
        k2 = (k + 1) % HC
        th2 = 2 * math.pi if k2 == 0 else ths[k2]
        m.add_out([G[last][k], G[last][k2], tipp], mat, sub(tipp, mul(tn, 0.1)), [N[last][k], N[last][k2], tn],
                  [(Z[last], ths[k]), (Z[last], th2), (3.0, ths[k])])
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


def eye(m, mat, sg):
    """A gently domed lens set into the socket below the lid edge."""
    E, n, f, up = eye_frame(sg)
    NP = 32
    rings = (0.0, 0.22, 0.42, 0.6, 0.76, 0.9, 1.04, 1.18, 1.32)
    prev = None
    for rr in rings:
        cur = []
        for k in range(NP):
            ph = 2 * math.pi * k / NP
            u, v = math.cos(ph) * rr, math.sin(ph) * rr
            kk = 1.0 - 0.45 * min(1.0, abs(u)) ** 2
            v = v * (kk * (1.0 - 0.18 * max(0.0, u)) if v > 0 else 0.85 * kk)
            dome = 0.035 * max(0.0, 1.0 - rr * rr)
            w = -0.06 + dome - 0.16 * max(0.0, rr - 1.0)      # the rim sinks well under the lids (it poked out at the rear corner)
            p = add(E, add(add(mul(f, u * EYE_RU), mul(up, v * EYE_RV)), mul(n, w)))
            cur.append((p, (u, v)))
        if prev is None:
            ctr = (add(E, mul(n, -0.06 + 0.035)), (0.0, 0.0))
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


J_ZC = 2.04
JC = 44


def jaw_model(mat):
    """Meshed in the head frame, stored relative to HINGE."""
    m = SModel()
    zs, z = [], J_Z0 - 0.06
    while z < J_ZC - 1e-6:
        zs.append(z)
        z += 0.05 if 0.4 < z < 1.0 else 0.10
    zs.append(J_ZC)
    ths = [2 * math.pi * k / JC for k in range(JC)]
    G, N, Z, TH = [], [], [], []
    for z in zs:
        o = (0.0, jaw_axis_y(z), z)
        row, nr = [], []
        zz = min(max(z, MOUTH_Z0), J_ZC)
        te = math.atan2(lip_half_width(zz), lip(zz) - jaw_axis_y(zz))
        rt = warp_angles(JC, te, smoothstep(MOUTH_Z0 - 0.3, MOUTH_Z0 + 0.25, z))
        TH.append(rt)
        for th in rt:
            dr = (math.sin(th), math.cos(th), 0.0)
            p = add(o, mul(dr, _ray(jaw_sdf, o, dr, 0.9, 0.01)))
            row.append(p)
            nr.append(grad(jaw_sdf, p))
        G.append(row)
        N.append(nr)
        Z.append(z)
    for a in (14, 30, 46, 62, 76):
        o = (0.0, jaw_axis_y(J_ZC), J_ZC)
        ar = math.radians(a)
        row, nr = [], []
        for th in ths:
            dr = (math.sin(th) * math.cos(ar), math.cos(th) * math.cos(ar), math.sin(ar))
            p = add(o, mul(dr, _ray(jaw_sdf, o, dr, 0.6, 0.01)))
            row.append(p)
            nr.append(grad(jaw_sdf, p))
        G.append(row)
        N.append(nr)
        Z.append(J_ZC + 0.01 * a)
        TH.append(ths)
    hp = HINGE
    _grid_model(m, G, N, Z, TH, mat, jaw_axis_y, hp)
    o = (0.0, jaw_axis_y(J_ZC), J_ZC)
    tipp = add(o, mul((0, 0, 1.0), _ray(jaw_sdf, o, (0.0, 0.0, 1.0), 0.6, 0.01)))
    tn = grad(jaw_sdf, tipp)
    last = len(G) - 1
    for k in range(JC):
        k2 = (k + 1) % JC
        th2 = 2 * math.pi if k2 == 0 else ths[k2]
        m.add_out([sub(G[last][k], hp), sub(G[last][k2], hp), sub(tipp, hp)], mat, sub(sub(tipp, mul(tn, 0.08)), hp),
                  [N[last][k], N[last][k2], tn], [(Z[last], ths[k]), (Z[last], th2), (3.0, ths[k])])
    ring = G[0]
    c = mul(add(ring[0], ring[JC // 2]), 0.5)
    tip = (0.0, c[1], zs[0] - 0.12)
    for k in range(JC):
        k2 = (k + 1) % JC
        m.add_out([sub(ring[k], hp), sub(ring[k2], hp), sub(tip, hp)], mat, sub((0.0, c[1], zs[0] + 0.3), hp),
                  [N[0][k], N[0][k2], N[0][k]], [(zs[0], ths[k]), (zs[0], ths[k2]), (zs[0] - 0.12, ths[k])])
    return m


if __name__ == '__main__':
    for s in (24, 23, 22, 20, 18, 16, 14, 12, 10, 8, 6, 4, 2, 0):
        W, Hu, Hd = A.params(s)[:3]
        print(f's {s:5.1f}  width {2 * W:.2f}  height {Hu + Hd:.2f}  (up {Hu:.2f} down {Hd:.2f})')
    print('eye', eye_frame(1))
    for z in (0.8, 1.2, 1.65, 2.15, 2.55):
        print('lip w', z, round(lip_half_width(z), 3))
