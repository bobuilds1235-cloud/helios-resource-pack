"""Borelius v6d: the creature designed as ONE anatomical master shape
(owner's "organic anatomical reconstruction", 2026-12-14). Rig only.

The body is defined once, for its whole length, by a continuous longitudinal
coordinate s (0 = tail tip, L_BODY = the joint behind the skull) and, at
every s, a cross-section with its own width, its own upper (dorsal) and lower
(ventral) heights and its own shape (fullness, where the widest point sits,
a soft dorsal ridge, a ventral keel near the tail). Each 1.5-block animation
section is then simply CUT from that master surface: neighbouring sections
share their joint ring exactly, so the silhouette is the master shape's and
not a chain of tubes.

Joint filler: one dome per joint, on the head-side section, reaching back
into the tail-side neighbour. Its rings are the NEIGHBOUR's own cross-section
at that place, scaled toward the axis (cos of the dome angle), so in a
straight pose it lies wholly inside the neighbour (no bulge at all), and in a
bend it fills the opening on the outside of the curve.

Rendering uses the verified v6b pipeline from proto2 (two displays per
section, squashed corner-up, every face lit exactly 1.0): all shading is in
the texture, so the neutral "clay" material bakes a fixed key light to show
the form.
"""
import math
import os
import bmesh
import smesh
import proto2 as P2
from bmesh import add, sub, mul, dot, cross, norm, length
from smesh import SModel, SMat, smoothstep

NS = 'helios'
L_BODY = 24.0              # back of the skull to the tail tip (v5: 24 x 0.98 + tail)
SEC = 1.5                  # animation section (provisionally approved 1.5-block architecture)
NSEC = int(round(L_BODY / SEC))
W0 = 1.30                  # max half width (the established 2.6-block body)
H0 = 1.32                  # reference half height (torso: deeper than wide, like the reference)
COLS = 40
ROW = 0.375                # 4 rows per section: the profile changes along every section

# ------------------------------------------------------------------ the master shape
# f = 0 right behind the skull .. 1 at the tail tip. Width, upper height and
# lower height are relative to W0 / H0 and change INDEPENDENTLY.
#        f      width  upper  lower  full   low    ridge  keel
PROF = [(0.000, 0.50, 0.62, 0.53, 0.02, 0.12, 0.05, 0.00),    # behind the skull: the nape, taller than wide
        (0.050, 0.44, 0.52, 0.46, 0.02, 0.12, 0.05, 0.00),    # v6e: the narrow connection (owner's silhouette diagram)
        (0.100, 0.62, 0.76, 0.66, 0.03, 0.10, 0.045, 0.00),   # the neck deepens
        (0.160, 0.90, 1.06, 0.92, 0.05, 0.07, 0.035, 0.00),   # the dorsal line rises first: the shoulders
        (0.215, 1.00, 1.17, 1.06, 0.07, 0.05, 0.03, 0.00),    # shoulder hump: the highest back
        (0.275, 0.97, 1.08, 1.10, 0.08, 0.045, 0.025, 0.00),  # forward torso: the belly hangs lowest just behind
        (0.345, 0.84, 0.88, 0.92, 0.075, 0.045, 0.022, 0.00),
        (0.420, 0.68, 0.68, 0.68, 0.06, 0.045, 0.024, 0.00),  # the torso falls away quickly
        (0.490, 0.55, 0.51, 0.47, 0.05, 0.05, 0.026, 0.01),   # middle body: slender
        (0.560, 0.53, 0.49, 0.45, 0.045, 0.05, 0.028, 0.015),
        (0.630, 0.56, 0.52, 0.49, 0.045, 0.05, 0.03, 0.02),   # a faint second swell (the hips)
        (0.700, 0.52, 0.48, 0.43, 0.04, 0.05, 0.032, 0.025),
        (0.770, 0.44, 0.42, 0.37, 0.03, 0.055, 0.036, 0.03),  # tail transition
        (0.840, 0.33, 0.32, 0.27, 0.02, 0.06, 0.04, 0.04),
        (0.900, 0.23, 0.22, 0.19, 0.01, 0.07, 0.045, 0.045),
        (0.950, 0.15, 0.14, 0.12, 0.0, 0.075, 0.05, 0.05),
        (0.985, 0.08, 0.075, 0.06, 0.0, 0.08, 0.05, 0.05),
        (1.000, 0.04, 0.04, 0.03, 0.0, 0.08, 0.05, 0.05)]


def _pchip(xs, ys):
    """Monotone cubic (Fritsch-Carlson): smooth, never overshoots, so no
    bumps between the anatomical keys."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        x = min(xs[-1], max(xs[0], x))
        i = 0
        while i < n - 2 and x > xs[i + 1]:
            i += 1
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])
    return f


_FS = [p[0] for p in PROF]
_CURVES = [_pchip(_FS, [p[k] for p in PROF]) for k in range(1, 8)]


def params(s):
    f = (L_BODY - s) / L_BODY
    w, hu, hd, full, low, ridge, keel = (c(f) for c in _CURVES)
    return W0 * w, H0 * hu, H0 * hd, full, low, ridge, keel


def shoulder(W):
    return 0.035 * smoothstep(0.45, 1.0, W / W0)


def section(s, th, P=None):
    """Cross-section point (x right, y up) at s; th = 0 the spine, +pi/2 the
    right flank, pi the belly."""
    W, Hu, Hd, full, low, ridge, keel = P or params(s)
    sn, c = math.sin(th), math.cos(th)
    e = 1.0 - 1.5 * full                     # < 1: fuller on the diagonals (broad flanks), never a box
    x = math.copysign(abs(sn) ** e, sn)
    y = math.copysign(abs(c) ** e, c)
    x *= 1.0 - low * c                       # slimmer over the back, fuller low on the flanks
    d = (th + math.pi) % (2 * math.pi) - math.pi
    # a broad, soft flank plane above the widest line (the "shoulder" of the
    # torso, faint on the neck, gone on the tail): no crease, just form
    x *= 1.0 + shoulder(W) * math.exp(-((abs(d) - 1.0) / 0.34) ** 2)
    if y >= 0:
        y = y * Hu + ridge * Hu * math.exp(-(d / 0.42) ** 2)
    else:
        y = y * Hd - keel * Hd * math.exp(-((abs(d) - math.pi) / 0.5) ** 2)
    return W * x, y


def surface(s, th):
    x, y = section(s, th)
    return (x, y, s)


def normal(s, th):
    e = 1e-3
    a = surface(s + e, th)
    b = surface(s - e, th)
    c = surface(s, th + e)
    d = surface(s, th - e)
    n = norm(cross(sub(c, d), sub(a, b)))
    # outward: away from the axis
    p = surface(s, th)
    if dot(n, (p[0], p[1], 0.0)) < 0:
        n = mul(n, -1)
    return n


def radius(s):
    W, Hu, Hd = params(s)[:3]
    return 0.5 * W + 0.25 * (Hu + Hd)


def joints():
    return [L_BODY - SEC * k for k in range(NSEC + 1)]           # head side first


# ------------------------------------------------------------------ cutting the sections
DOME = (18, 38, 58, 76)


def body_section(m, mat, s0, s1, mid, dome_back=True, dome_front=False, tail=False):
    """The master surface between s0 (tail side) and s1 (head side). Model
    z = s - mid."""
    rows = max(1, int(round((s1 - s0) / ROW)))
    ths = [2 * math.pi * k / COLS for k in range(COLS)]
    G, N, A = [], [], []
    for r in range(rows + 1):
        s = s0 + (s1 - s0) * r / rows
        P = params(s)
        G.append([(*section(s, th, P), s - mid) for th in ths])
        N.append([normal(s, th) for th in ths])
        A.append([(s, th) for th in ths])

    def quad(r0, r1, ring_a, ring_b, na, nb, aa, ab, inside):
        for k in range(COLS):
            k2 = (k + 1) % COLS
            pts = [ring_a[k], ring_a[k2], ring_b[k2], ring_b[k]]
            vn = [na[k], na[k2], nb[k2], nb[k]] if na else None
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            va = [(aa, ths[k]), (aa, th2), (ab, th2), (ab, ths[k])]
            m.add_out(pts, mat, inside, vn, va)
    for r in range(rows):
        sa = s0 + (s1 - s0) * r / rows
        sb = s0 + (s1 - s0) * (r + 1) / rows
        quad(r, r + 1, G[r], G[r + 1], N[r], N[r + 1], sa, sb, (0.0, 0.0, 0.5 * (sa + sb) - mid))

    def dome(sj, sgn, ring0):
        """Rings of the NEIGHBOUR's section at s = sj + sgn*d, pulled toward the
        axis by cos(angle): inside the neighbour when straight."""
        R = radius(sj)
        prev, prev_s = ring0, sj
        # the dome is shaded with the OUTER surface's normals: where it shows
        # through a sub-pixel crack at the joint it has the body's own tone
        pn = [normal(sj, th) for th in ths]
        for deg in DOME + (90,):
            ph = math.radians(deg)
            d = R * math.sin(ph)
            ss = sj + sgn * d
            if deg == 90:
                tip = (0.0, 0.0, ss - mid)
                for k in range(COLS):
                    k2 = (k + 1) % COLS
                    th2 = 2 * math.pi if k2 == 0 else ths[k2]
                    m.add_out([prev[k], prev[k2], tip], mat, (0.0, 0.0, sj - mid), [pn[k], pn[k2], pn[k]],
                              [(prev_s, ths[k]), (prev_s, th2), (ss, 0.5 * (ths[k] + th2))])
                return
            sc = math.cos(ph) * 0.985
            P = params(ss)
            nxt = []
            for th in ths:
                x, y = section(ss, th, P)
                nxt.append((x * sc, y * sc, ss - mid))
            nn = [normal(ss, th) for th in ths]
            for k in range(COLS):
                k2 = (k + 1) % COLS
                th2 = 2 * math.pi if k2 == 0 else ths[k2]
                m.add_out([prev[k], prev[k2], nxt[k2], nxt[k]], mat, (0.0, 0.0, sj - mid),
                          [pn[k], pn[k2], nn[k2], nn[k]],
                          [(prev_s, ths[k]), (prev_s, th2), (ss, th2), (ss, ths[k])])
            prev, prev_s, pn = nxt, ss, nn
    if dome_back:
        dome(s0, -1, G[0])
    if dome_front:
        dome(s1, 1, G[rows])
    if tail:                                     # the real tail end: a short closed point
        tip = (0.0, 0.02, s0 - 0.12 - mid)
        for k in range(COLS):
            k2 = (k + 1) % COLS
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            m.add_out([G[0][k], G[0][k2], tip], mat, (0.0, 0.0, s0 + 0.2 - mid), None,
                      [(s0, ths[k]), (s0, th2), (s0 - 0.12, ths[k])])


# ------------------------------------------------------------------ the head (Stage D)
# Head frame: origin = the head joint (the front end of the neck, s = L_BODY),
# z forward along the head, y up, x to the right. The skull reaches back over
# the joint (the occiput hides the neck's front dome), the muzzle ends at the
# nose. The lower jaw is a separate piece hinged under the skull.
#        z      half-w  top    bottom  widest  full   low
HEADP = [(-0.40, 0.64, 0.82, -0.70, 0.03, 0.08, 0.06),    # the nape (blended into the neck, see head_section)
         (0.05, 0.76, 0.95, -0.82, 0.06, 0.12, 0.05),     # throat (no jaw yet)
         (0.45, 0.83, 0.97, -0.52, 0.12, 0.20, 0.04),     # cranial mass; the upper head ends at the lip line from here on
         (0.80, 0.91, 1.00, -0.42, 0.16, 0.22, 0.05),     # cranium and cheekbones: the broadest
         (1.15, 0.87, 0.98, -0.38, 0.17, 0.20, 0.08),     # eyes (brow ridge and socket are sculpted, head_disp)
         (1.45, 0.79, 0.90, -0.36, 0.15, 0.17, 0.12),     # the forehead falls to the stop
         (1.75, 0.70, 0.82, -0.35, 0.11, 0.12, 0.15),     # the muzzle: a trapezoid, flat top planes
         (2.10, 0.61, 0.71, -0.35, 0.08, 0.13, 0.17),
         (2.45, 0.53, 0.61, -0.35, 0.06, 0.13, 0.18),
         (2.80, 0.45, 0.51, -0.34, 0.04, 0.12, 0.18),     # a long straight nasal bridge: a wedge
         (3.05, 0.38, 0.42, -0.33, 0.02, 0.11, 0.16),
         (3.22, 0.30, 0.32, -0.31, 0.0, 0.09, 0.12),      # nose: a narrow wedge tip, not a ball
         (3.32, 0.19, 0.20, -0.29, -0.02, 0.06, 0.08),
         (3.37, 0.06, 0.07, -0.27, -0.04, 0.0, 0.0)]
_HZ = [p[0] for p in HEADP]
_HC = [_pchip(_HZ, [p[k] for p in HEADP]) for k in range(1, 7)]
H_Z0, H_Z1 = HEADP[0][0], HEADP[-1][0]

EYE_Z, EYE_TH, EYE_RZ, EYE_RV = 1.17, 1.10, 0.31, 0.19
EYE_TILT = -0.30          # radians: the front corner lower (a predatory slant)      # eye centre (z, angle), half sizes
HINGE = (0.0, -0.56, 0.45)                                      # jaw pivot in the head frame


def _bump(z, th, z0, th0, rz, rt):
    dth = (th - th0 + math.pi) % (2 * math.pi) - math.pi
    return math.exp(-((z - z0) / rz) ** 2 - (dth / rt) ** 2)


def head_disp(z, th):
    """Sculpted relief on the loft: eye sockets, a brow ridge that overhangs
    the eye and runs back to the horn roots, cheekbones, nostrils."""
    d = 0.0
    for sg in (1, -1):
        e0 = sg * EYE_TH
        d -= 0.085 * _bump(z, th, EYE_Z, e0, 0.36, 0.30)                    # socket: the eye sits IN the skull
        d += 0.11 * _bump(z, th, EYE_Z + 0.06, sg * (EYE_TH - 0.40), 0.32, 0.13)   # brow ridge over the eye
        d += 0.055 * _bump(z, th, EYE_Z - 0.40, sg * (EYE_TH - 0.50), 0.42, 0.13)   # ...running back to the horn
        d += 0.05 * _bump(z, th, 0.86, sg * 1.80, 0.38, 0.30)                # cheekbone below and behind it
        d += 0.04 * _bump(z, th, 0.42, sg * 0.58, 0.40, 0.22)               # horn root pad
        d -= 0.05 * _bump(z, th, 3.16, sg * 0.78, 0.09, 0.12)               # nostril
        d += 0.025 * _bump(z, th, 3.04, sg * 0.6, 0.28, 0.12)               # nostril rim / nasal ridge
    d += 0.03 * _bump(z, th, 1.9, 0.0, 0.8, 0.12)                            # a faint midline ridge on the muzzle
    return d


NAPE_Z = (-0.40, 0.15)     # over this range the head's section blends from the neck's


def head_section(z, th):
    if z < NAPE_Z[1]:
        k = smoothstep(NAPE_Z[0], NAPE_Z[1], z)
        bx, by = section(L_BODY + min(z, 0.0), th)
        g = 0.975 + 0.06 * smoothstep(NAPE_Z[0], NAPE_Z[0] + 0.22, z)   # rim tucked in, then a clear crossing
        bx, by = bx * g, by * g
        hx, hy = _head_section(z, th)
        return bx + (hx - bx) * k, by + (hy - by) * k
    return _head_section(z, th)


def _head_section(z, th):
    w, yt, yb, yw, full, low = (c(z) for c in _HC)
    sn, c = math.sin(th), math.cos(th)
    e = 1.0 - 1.5 * full
    x = math.copysign(abs(sn) ** e, sn)
    y = math.copysign(abs(c) ** e, c)
    x *= 1.0 - low * c
    if y >= 0:
        y = yw + y * (yt - yw)
    else:
        # the underside narrows toward the lip line and flattens into the palate
        x *= 1.0 + 0.12 * c
        y = yw - (-y) ** 0.8 * (yw - yb)
    return w * x, y


def head_point(z, th, disp=True):
    x, y = head_section(z, th)
    p = (x, y, z)
    if disp:
        n = head_normal0(z, th)
        p = add(p, mul(n, head_disp(z, th)))
    return p


def head_normal0(z, th):
    e = 1e-3
    a, b = head_section(z + e, th), head_section(z - e, th)
    c, d = head_section(z, th + e), head_section(z, th - e)
    A, B = (a[0], a[1], z + e), (b[0], b[1], z - e)
    C, D = (c[0], c[1], z), (d[0], d[1], z)
    n = norm(cross(sub(C, D), sub(A, B)))
    x, y = head_section(z, th)
    w, yt, yb, yw = (cc(z) for cc in _HC[:4])
    if dot(n, (x, y - yw, 0.0)) < 0:
        n = mul(n, -1)
    return n


def head_normal(z, th):
    e = 1.5e-3
    a, b = head_point(z + e, th), head_point(z - e, th)
    c, d = head_point(z, th + e), head_point(z, th - e)
    n = norm(cross(sub(c, d), sub(a, b)))
    if dot(n, head_normal0(z, th)) < 0:
        n = mul(n, -1)
    return n


HCOLS = 48


def _head_rows():
    zs, z = [], H_Z0
    while z < H_Z1 - 1e-6:
        zs.append(z)
        dense = (EYE_Z - 0.5 < z < EYE_Z + 0.5) or z > 3.3
        z += 0.085 if dense else 0.16
    zs.append(H_Z1)
    return zs


def head_model(mat, eye_mat=None):
    """Upper head: the sculpted loft, closed at the occiput and the nose."""
    m = SModel()
    zs = _head_rows()
    ths = [2 * math.pi * k / HCOLS for k in range(HCOLS)]
    G = [[head_point(z, th) for th in ths] for z in zs]
    N = [[head_normal(z, th) for th in ths] for z in zs]
    for r in range(len(zs) - 1):
        cen = (0.0, 0.1, 0.5 * (zs[r] + zs[r + 1]))
        for k in range(HCOLS):
            k2 = (k + 1) % HCOLS
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            pts = [G[r][k], G[r][k2], G[r + 1][k2], G[r + 1][k]]
            vn = [N[r][k], N[r][k2], N[r + 1][k2], N[r + 1][k]]
            va = [(zs[r], ths[k]), (zs[r], th2), (zs[r + 1], th2), (zs[r + 1], ths[k])]
            m.add_out(pts, mat, cen, vn, va)
    for r, zc, inside in ((0, H_Z0 - 0.45, (0, 0.05, H_Z0 + 0.3)), (len(zs) - 1, H_Z1 + 0.03, (0, -0.2, H_Z1 - 0.3))):
        ring = G[r]
        yc = sum(q[1] for q in ring) / len(ring)
        tip = (0.0, yc, zc)
        for k in range(HCOLS):
            k2 = (k + 1) % HCOLS
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            # the rear cap is shaded with the rim's outward normals: where a turned
            # head lifts off the neck, the gap shows the body's own tone
            vn = [N[r][k], N[r][k2], N[r][k]] if r == 0 else None
            m.add_out([ring[k], ring[k2], tip], mat, inside, vn, [(zs[r], ths[k]), (zs[r], th2), (zc, ths[k])])
    for sg in (1, -1):
        eye(m, eye_mat or mat, sg)
    return m


def eye_frame(sg):
    th0 = sg * EYE_TH
    E = head_point(EYE_Z, th0)
    n = head_normal(EYE_Z, th0)
    fwd = norm(sub(head_point(EYE_Z + 0.05, th0), head_point(EYE_Z - 0.05, th0)))
    up = norm(cross(fwd, n)) if sg > 0 else norm(cross(n, fwd))
    if up[1] < 0:
        up = mul(up, -1)
    fwd = norm(cross(up, n)) if sg > 0 else norm(cross(n, up))
    if fwd[2] < 0:
        fwd = mul(fwd, -1)
    return E, n, fwd, up


def eye(m, mat, sg):
    """An almond-shaped, slightly domed eye set into the socket; its rim
    tucks under the surrounding surface (the lids). Attributes (u, v) in the
    eye's own ellipse, u along the head (forward +), v up."""
    th0 = sg * EYE_TH
    E = head_point(EYE_Z, th0)
    n = head_normal(EYE_Z, th0)
    fwd = norm(sub(head_point(EYE_Z + 0.05, th0), head_point(EYE_Z - 0.05, th0)))
    up = norm(cross(fwd, n)) if sg > 0 else norm(cross(n, fwd))
    if up[1] < 0:
        up = mul(up, -1)
    fwd = norm(cross(up, n)) if sg > 0 else norm(cross(n, up))
    if fwd[2] < 0:
        fwd = mul(fwd, -1)
    rings = [(0.0, 0.075), (0.35, 0.068), (0.62, 0.052), (0.84, 0.028), (1.0, -0.02)]
    NP = 20

    def almond(phi):
        # pointed at the front and rear corners, fuller above than below
        c, s = math.cos(phi), math.sin(phi)
        r = 1.0 - 0.22 * abs(c) ** 3
        u, v = c * r, s * (1.0 if s > 0 else 0.8)
        return u, v
    prev = None
    for rr, h in rings:
        cur = []
        for k in range(NP):
            phi = 2 * math.pi * k / NP
            u, v = almond(phi)
            u, v = u * rr, v * rr
            pu, pv = u * EYE_RZ, v * EYE_RV                 # slanted in the head, not in the art
            ca, sa = math.cos(EYE_TILT), math.sin(EYE_TILT)
            pu, pv = pu * ca - pv * sa, pu * sa + pv * ca
            p = add(E, add(add(mul(fwd, pu), mul(up, pv)), mul(n, h)))
            cur.append((p, (u, v)))
        if prev is None:
            ctr = (add(E, mul(n, 0.08)), (0.0, 0.0))
            for k in range(NP):
                k2 = (k + 1) % NP
                m.add_out([ctr[0], cur[k][0], cur[k2][0]], mat, add(E, mul(n, -0.2)), None,
                          [ctr[1], cur[k][1], cur[k2][1]])
        else:
            for k in range(NP):
                k2 = (k + 1) % NP
                m.add_out([prev[k][0], prev[k2][0], cur[k2][0], cur[k][0]], mat, add(E, mul(n, -0.2)), None,
                          [prev[k][1], prev[k2][1], cur[k2][1], cur[k][1]])
        prev = cur


# ------------------------------------------------------------------ crest (Stage D, gray for now)
# Two elongated crystal horns sweep up and back from the top of the cranium,
# supported by smaller formations at the rear skull, the cheeks and the nape.
# Each entry: (z, th on the head, direction (x mirrored), length, radius, profile, bend, seed)
CREST = [
    # (z, th, direction (x mirrored), length, radius, profile, bend, seed, asymmetry: right x (1+a), left x (1-a))
    (0.50, 0.56, (0.36, 0.60, -0.71), 3.0, 0.34, 'broad', (0.0, -0.10, -0.55), 401, 0.08),  # the two great horns
    (0.12, 0.74, (0.40, 0.48, -0.78), 1.6, 0.22, 'broad', (0.0, -0.04, -0.28), 411, -0.1), # supporting fin behind
    (-0.18, 0.40, (0.16, 0.52, -0.84), 1.25, 0.17, 'blade', (0.0, 0.0, -0.2), 421, 0.12),  # nape fin
    (-0.36, 0.86, (0.50, 0.30, -0.81), 0.8, 0.12, 'needle', (0.0, 0.02, -0.1), 426, -0.15),
    (1.30, 0.74, (0.52, 0.48, -0.70), 0.6, 0.10, 'needle', (0.0, 0.0, -0.05), 436, 0.0),  # brow spurs
    (0.70, 1.84, (0.80, 0.02, -0.60), 0.95, 0.16, 'leader', (0.0, 0.05, -0.15), 431, 0.1), # cheek points
    (0.30, 1.30, (0.52, 0.30, -0.80), 0.62, 0.11, 'needle', (0.0, 0.0, -0.08), 441, -0.1), # behind the eye
]


def head_crest(m, mat):
    for sg in (1, -1):
        for z, th, dr, L, r, prof, bend, seed, asym in CREST:
            L = L * (1 + asym * sg)
            base = head_point(z, sg * th)
            d = (sg * dr[0], dr[1], dr[2])
            n = head_normal(z, sg * th)
            P2.crystal(m, base, d, L, r, mat, seed + (0 if sg > 0 else 5), sides=6, flat=0.8,
                       bend=(sg * bend[0], bend[1], bend[2]), sink=0.22, up_hint=n, profile=prof)


#        z      half-w  bottom
JAWP = [(0.12, 0.44, -0.83),     # the rear end tucks into the throat
        (0.62, 0.58, -0.98),     # a defined jaw angle under the cheeks
        (1.10, 0.55, -0.91),
        (1.55, 0.50, -0.83),
        (2.00, 0.45, -0.74),     # a long, straight, strong lower jaw
        (2.45, 0.39, -0.65),
        (2.85, 0.32, -0.57),
        (3.05, 0.24, -0.51),     # the chin sits behind the nose (a slight overbite)
        (3.15, 0.14, -0.47),
        (3.20, 0.04, -0.44)]
_JZ = [p[0] for p in JAWP]
_JC = [_pchip(_JZ, [p[k] for p in JAWP]) for k in (1, 2)]


JAW_TOP = 0.09      # the jaw's top edge meets the head this far above the head's lowest line


def _lip_w(z):
    """Half width of the upper head at the lip line (the height where the
    jaw's top edge meets it)."""
    top = _HC[2](z) + JAW_TOP
    lo, hi = math.pi / 2, math.pi
    for _ in range(30):
        m_ = 0.5 * (lo + hi)
        if head_section(z, m_)[1] > top:
            lo = m_
        else:
            hi = m_
    return abs(head_section(z, 0.5 * (lo + hi))[0])


def jaw_section(z, th):
    """th 0 = the top (the mouth floor) .. pi = the chin's underside. The top
    corners meet the head's lip line, the sides swell to the jaw's own width
    (its cheeks), the underside is rounded: the jaw continues the head's side."""
    w, yj = (c(z) for c in _JC)
    wl = _lip_w(z)
    top = _HC[2](z) + JAW_TOP
    mid = 0.5 * (top + yj)
    hh = 0.5 * (top - yj)
    sn, c = math.sin(th), math.cos(th)
    # flush with the head's side at the lip line, then a slight inward curve
    # to a rounded underside: one continuous side with the head, no ledge
    wj = min(w, wl) * (0.93 + 0.07 * c)
    x = wj * math.copysign(abs(sn) ** 0.5, sn)
    y = mid + hh * (c ** 0.16 if c > 0 else -((-c) ** 0.85))   # a flat top: the mouth closes tight
    return x, y


def jaw_model(mat):
    """Lower jaw in the HINGE frame (origin at the pivot)."""
    m = SModel()
    zs, z = [], JAWP[0][0]
    while z < JAWP[-1][0] - 1e-6:
        zs.append(z)
        z += 0.16
    zs.append(JAWP[-1][0])
    cols = 32
    ths = [2 * math.pi * k / cols for k in range(cols)]
    hp = HINGE
    G = []
    for z in zs:
        G.append([sub((*jaw_section(z, th), z), hp) for th in ths])
    for r in range(len(zs) - 1):
        zc = 0.5 * (zs[r] + zs[r + 1])
        cen = sub((0.0, 0.5 * (_HC[2](zc) + _JC[1](zc)), zc), hp)
        for k in range(cols):
            k2 = (k + 1) % cols
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            m.add_out([G[r][k], G[r][k2], G[r + 1][k2], G[r + 1][k]], mat, cen, None,
                      [(zs[r], ths[k]), (zs[r], th2), (zs[r + 1], th2), (zs[r + 1], ths[k])])
    for r, dz in ((0, -0.08), (len(zs) - 1, 0.04)):
        ring = G[r]
        c = mul(bmesh.add_all(ring), 1.0 / len(ring))
        tip = (c[0], c[1], c[2] + dz)
        for k in range(cols):
            k2 = (k + 1) % cols
            m.add_out([ring[k], ring[k2], tip], mat, sub(c, (0, 0, dz)), None,
                      [(zs[r], ths[k]), (zs[r], ths[k2]), (zs[r], ths[k])])
    return m


# ------------------------------------------------------------------ neutral clay (Stage A)
CLAY_KEY = norm((0.42, 1.0, 0.3))
CLAY_FILL = norm((-0.6, -0.15, -0.4))


def clay(n):
    k = max(0.0, dot(n, CLAY_KEY))
    f = max(0.0, dot(n, CLAY_FILL))
    v = 0.26 + 0.66 * k ** 0.9 + 0.1 * f
    g = int(min(1.0, v) * 228)
    return (g, g, min(255, g + 6))


def _clay_shader(ctx):
    return clay(ctx['n'])


CLAY = SMat('an_clay', _clay_shader, density=32, comp=False)
CLAY_HI = SMat('an_clay_hi', _clay_shader, density=112, comp=False)   # crystals: thin faces need fine texels


# ------------------------------------------------------------------ mouth and eye (Stage D)
MOUTH_DEEP = (22, 30, 62)       # throat
MOUTH = (44, 60, 112)           # palate and floor: dark cool blue
GUM = (96, 118, 182)            # a lighter rim where the teeth sit
LIP = (150, 146, 200)           # v6e: the lip edge, lavender (closed, the mouth line is not a black smile)


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


def _mouth_col(z, n, edge):
    """edge 0 = deep inside .. 1 = at the lip. Clay-lit, darker toward the throat."""
    base = _mix(MOUTH_DEEP, MOUTH, (z - 0.35) / 1.2)
    base = _mix(base, GUM, (edge - 0.62) / 0.16)
    base = _mix(base, LIP, (edge - 0.80) / 0.12)
    base = _mix(base, LIP, (z - 2.75) / 0.25)          # the front of the palate (seen head-on) is lip
    # soft transverse palate ridges, only deep inside
    rid = 0.06 * max(0.0, math.cos(z * 2 * math.pi / 0.26)) * max(0.0, 1 - edge * 1.4)
    k = max(0.0, dot(n, CLAY_KEY))
    lit = 0.62 + 0.38 * k + rid
    return tuple(min(255, int(c * lit)) for c in base)


def _head_shader(ctx):
    p, n = ctx['p'], ctx['n']
    x, y, z = p
    if z > 0.3:
        top = _HC[2](z) + JAW_TOP
        if y < top - 0.004:
            bot = _HC[2](z)
            edge = (y - bot) / max(0.02, top - bot)       # 0 at the palate centre line .. 1 at the lip
            return _mouth_col(z, n, edge)
    return clay(n)


def _jaw_shader(ctx):
    a = ctx['a'] or (1.0, math.pi)
    z, th = a[:2]
    c = math.cos(th)
    if c > 0.42:
        edge = 1.0 - (c - 0.42) / 0.58                  # 1 at the lip corner .. 0 down the middle
        col = _mouth_col(z, ctx['n'], edge)
        # a faint tongue along the middle
        tg = max(0.0, 1 - abs(math.sin(th)) / 0.32) * max(0.0, min(1.0, (2.3 - z) / 0.5)) * 0.25
        return _mix(col, (90, 104, 170), tg)
    return clay(ctx['n'])


EYE_IRIS = (92, 158, 226)
EYE_IN = (150, 206, 246)
EYE_RIM = (136, 138, 222)       # periwinkle
EYE_LID = (40, 46, 92)
EYE_PUPIL = (18, 26, 58)


def _eye_shader(ctx):
    u, v = (ctx['a'] or (0.0, 0.0))[:2]
    r = math.hypot(u, v / 0.95)
    col = _mix(EYE_IN, EYE_IRIS, r / 0.55)
    col = _mix(col, EYE_RIM, (r - 0.55) / 0.3)
    # vertical slit pupil, slightly forward of centre
    pw = 0.085 * max(0.0, 1 - (v / 0.8) ** 2)
    if abs(u - 0.04) < pw:
        col = _mix(col, EYE_PUPIL, 1.0 - abs(u - 0.04) / pw * 0.4)
    # thin dark lid line round the almond
    col = _mix(col, EYE_LID, (r - 0.86) / 0.1)
    # irregular highlight, upper front
    hu, hv = u - 0.30, v - 0.42
    if (hu / 0.15) ** 2 + (hv / 0.1) ** 2 + 0.35 * math.sin(7 * u + 3 * v) < 1.0:
        col = _mix(col, (246, 250, 255), 0.92)
    k = max(0.0, dot(ctx['n'], CLAY_KEY))
    lit = 0.8 + 0.2 * k
    return tuple(min(255, int(c * lit)) for c in col)


TOOTH = (226, 238, 252)


def _tooth_shader(ctx):
    n = ctx['n']
    k = max(0.0, dot(n, CLAY_KEY))
    f = max(0.0, dot(n, CLAY_FILL))
    v = 0.7 + 0.3 * k + 0.08 * f
    return tuple(min(255, int(c * v)) for c in TOOTH)


HEADM = SMat('an_headm', _head_shader, density=112, comp=False)
JAWM = SMat('an_jawm', _jaw_shader, density=112, comp=False)
EYEM = SMat('an_eye', _eye_shader, density=160, comp=False)
TOOTHM = SMat('an_tooth', _tooth_shader, density=112, comp=False)

#           z     L     r     upper?
TEETH_U = [(1.05, 0.15, 0.045), (1.55, 0.18, 0.05), (2.05, 0.2, 0.052), (2.48, 0.28, 0.065), (2.90, 0.17, 0.045)]
TEETH_L = [(1.30, 0.15, 0.045), (1.80, 0.18, 0.05), (2.25, 0.2, 0.05), (2.70, 0.22, 0.055)]


def _jaw_w(z):
    return min(_JC[0](z), _lip_w(z))


def upper_teeth(m, mat):
    for sg in (1, -1):
        for i, (z, L, r) in enumerate(TEETH_U):
            top = _HC[2](z) + JAW_TOP
            x = sg * (_jaw_w(z) - 0.085)
            base = (x, top + 0.03, z)
            P2.crystal(m, base, (-sg * 0.12, -1.0, -0.22), L + 0.03, r, mat, 600 + i + (0 if sg > 0 else 20),
                       sides=4, flat=0.9, sink=0.0, up_hint=(0, 0, 1), profile='needle')


def lower_teeth(m, mat):
    for sg in (1, -1):
        for i, (z, L, r) in enumerate(TEETH_L):
            top = _HC[2](z) + JAW_TOP
            x = sg * (_jaw_w(z) - 0.085)
            base = sub((x, top - 0.03, z), HINGE)
            P2.crystal(m, base, (-sg * 0.1, 1.0, 0.18), L + 0.03, r, mat, 640 + i + (0 if sg > 0 else 20),
                       sides=4, flat=0.9, sink=0.0, up_hint=(0, 0, 1), profile='needle')


def body_models(mat=CLAY):
    out = {}
    J = joints()
    for k in range(NSEC):
        s1, s0 = J[k], J[k + 1]
        m = SModel()
        body_section(m, mat, s0, s1, 0.5 * (s0 + s1), dome_back=(k < NSEC - 1), dome_front=(k == 0),
                     tail=(k == NSEC - 1))
        out[f'an_{k:02d}'] = m
    return out


def cylinder_models(mat=CLAY):
    """The CURRENT construction for comparison: v6c's near-constant tube
    (proto2's profile and section), cut into the same 16 x 1.5 sections with
    v6c's end domes."""
    out = {}
    for k in range(NSEC):
        s1 = 12.0 - SEC * k
        s0 = s1 - SEC
        m = SModel()
        P2.body_section(m, mat, s0, s1, 0.5 * (s0 + s1), domes=(True, k == 0))
        out[f'cy_{k:02d}'] = m
    return out


# ------------------------------------------------------------------ building (proto2's verified pipeline)
def build_items(pack, models, texname, prefix='borelius/'):
    atlas = smesh.SAtlas(texname)
    ref = f'{NS}:item/{texname}'
    built = {}
    Q = smesh.rot_mats(P2.CU)[0]
    QI = smesh.rot_mats(P2.CU)[1]
    worst_all = 1.0
    for nm, m in models.items():
        for p in m.polys:
            p.mat = P2._compensated(p.mat)
        a, b, worst = P2.split(m)
        worst_all = min(worst_all, worst)
        smesh.set_roll(P2.CU)
        mz = lambda v: (v[0], v[1], -v[2])
        mm = SModel()
        for p in b.polys:
            mm.polys.append(smesh.SPoly([mz(q) for q in p.pts], P2._mirror_mat(p.mat),
                                        [mz(v) for v in p.vn] if p.vn else None, p.va, p.tag))
        for p in a.polys + mm.polys:
            p.mat = P2._unstretch_mat(p.mat)
        sp = lambda v: smesh.mvq(Q, (v[0], v[1] / P2.SQ, v[2]))
        sn = lambda v: smesh.mvq(Q, norm((v[0], v[1] * P2.SQ, v[2])))

        def tlen(vec):
            t_ = smesh.mvq(QI, vec)
            return math.sqrt(t_[0] ** 2 + (t_[1] * P2.SQ) ** 2 + t_[2] ** 2)
        for item, mod in ((f'{prefix}{nm}_a', a), (f'{prefix}{nm}_b', mm)):
            st = mod.transformed(sp, sn)
            st.K = P2.KM
            for p in st.polys:
                p.tlen = tlen
            js, tiles = st.build(ref)
            atlas.add(tiles)
            built[item] = js
    smesh.set_roll(45)
    png = atlas.finish()
    pack.files[f'assets/{NS}/textures/item/{texname}.png'] = png
    for item, js in built.items():
        pack.add_item_model(item, js)
    n_el = sum(len(v['elements']) for v in built.values())
    print(f'  {texname}: {len(built)} items, {n_el} elements; worst client light {worst_all:.3f}; '
          f'atlas {atlas.size}, png {len(png)} bytes')
    return built


def build(pack):
    ms = body_models()
    ms['an_head'] = head_model(HEADM, EYEM)      # the face is close to the camera: fine texels
    head_crest(ms['an_head'], CLAY_HI)
    upper_teeth(ms['an_head'], TOOTHM)
    ms['an_jaw'] = jaw_model(JAWM)
    lower_teeth(ms['an_jaw'], TOOTHM)
    ms.update(cylinder_models())
    build_items(pack, ms, 'borelius_an_clay')


if __name__ == '__main__':
    for s in (24, 22.5, 20, 17, 13, 9, 6, 3, 1, 0):
        W, Hu, Hd = params(s)[:3]
        print(f's {s:5.1f}  width {2 * W:.2f}  upper {Hu:.2f}  lower {Hd:.2f}  height {Hu + Hd:.2f}')


