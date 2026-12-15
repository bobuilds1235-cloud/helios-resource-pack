"""Borelius v9: the reference's clawed limbs (owner's V9 brief, part 6.3).

Four compact limbs, each ONE item model stored relative to its own pivot
(shoulder / hip) in the frame of the body section it hangs from (x right, y up,
z forward = toward the head). The boss script places each limb display on its
section's pose with translation = PIVOT and animates it by a left rotation
about the pivot (like the jaw about its hinge), so the root, sunk into the
body, never shows.

Anatomy (from the reference): thick, short, ferret-like limbs; the upper limb
broad where it leaves the body, a defined elbow / knee, a slimmer lower limb,
a flattened paw with four icy claws; a crystal spur growing back from the
front elbow and a small crystal cluster at the hind heel, rooted in a frost
patch.
"""
import math
import anat as A
import v9geo as G
import v9art as R
from bmesh import add, sub, mul, dot, cross, norm, lerp
from smesh import SModel, SMat, smoothstep, vnoise

# body s of each limb's pivot and where on the section it sits
FRONT_S, HIND_S = 17.05, 9.55
J = A.joints()


def section_of(s):
    for k in range(A.NSEC):
        if J[k + 1] <= s <= J[k]:
            return k, 0.5 * (J[k] + J[k + 1])
    raise ValueError(s)


def pivot(s, front):
    W, Hu, Hd = A.params(s)[:3]
    k, mid = section_of(s)
    return k, (W * (0.58 if front else 0.60), -Hd * (0.42 if front else 0.40), s - mid)


# joints (relative to the pivot) and their section radii (side, front-back)
FRONT = [((-0.45, 0.45, 0.02), 0.30, 0.34),    # sunk in the body (its open end stays hidden)
         ((0.02, 0.00, 0.00), 0.44, 0.50),     # the shoulder, broad
         ((0.14, -0.62, -0.30), 0.34, 0.38),   # the upper arm's muscle
         ((0.18, -1.00, -0.46), 0.25, 0.30),   # the elbow, pointed back
         ((0.20, -1.38, -0.12), 0.20, 0.21),   # the forearm, slimmer
         ((0.22, -1.62, 0.18), 0.17, 0.17)]    # the wrist
HIND = [((-0.45, 0.50, 0.00), 0.36, 0.40),
        ((0.02, 0.00, 0.00), 0.56, 0.62),     # the hip, a big thigh
        ((0.16, -0.50, 0.34), 0.40, 0.44),
        ((0.20, -0.86, 0.42), 0.27, 0.30),    # the knee, forward
        ((0.22, -1.30, -0.10), 0.20, 0.20),   # the hock, back
        ((0.24, -1.56, 0.02), 0.17, 0.17)]
FRONT_PAW = ((0.24, -1.74, 0.42), 0.30, 0.13, 0.34)
HIND_PAW = ((0.26, -1.68, 0.36), 0.30, 0.12, 0.38)
NR = 16
# v9 in-game check 1: the limbs read thin and stiff beside the body ->
# larger, thicker, splayed outward toward the paw (the reference's stance)
SCALE = 1.5           # whole limb
RAD = 1.32            # extra thickness of the limb itself
SPLAY = 0.17          # outward per block below the pivot


def _cr(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * ((2 * p1[i]) + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t2
                        + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t3) for i in range(3))


def _spline(joints, per=6):
    P = [j[0] for j in joints]
    P = [sub(mul(P[0], 2), P[1])] + P + [sub(mul(P[-1], 2), P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        for k in range(per):
            t = k / per
            a = joints[i - 1]
            b = joints[i]
            rx = a[1] + (b[1] - a[1]) * smoothstep(0, 1, t)
            rz = a[2] + (b[2] - a[2]) * smoothstep(0, 1, t)
            out.append((_cr(P[i - 1], P[i], P[i + 1], P[i + 2], t), rx, rz, (i - 1 + t) / (len(joints) - 1)))
    out.append((joints[-1][0], joints[-1][1], joints[-1][2], 1.0))
    return out


def loft(m, mat, joints, tag):
    pts = _spline(joints)
    rings, nrm, attrs = [], [], []
    prev_ex = None
    for i, (c, rx, rz, t) in enumerate(pts):
        a = pts[max(0, i - 1)][0]
        b = pts[min(len(pts) - 1, i + 1)][0]
        d = norm(sub(b, a))
        ex = norm(sub((1.0, 0.0, 0.0), mul(d, d[0])))           # the limb's side axis stays to the outside
        if prev_ex and dot(ex, prev_ex) < 0:
            ex = mul(ex, -1)
        prev_ex = ex
        ey = norm(cross(d, ex))
        ring, nr = [], []
        for k in range(NR):
            ph = 2 * math.pi * k / NR
            # a slightly flattened inner face, a fuller outer one (muscle)
            bulge = 1.0 + 0.10 * max(0.0, math.cos(ph))
            x, y = rx * math.cos(ph) * bulge, rz * math.sin(ph)
            ring.append(add(c, add(mul(ex, x), mul(ey, y))))
            nr.append(norm(add(mul(ex, math.cos(ph) / rx), mul(ey, math.sin(ph) / rz))))
        rings.append(ring)
        nrm.append(nr)
        attrs.append(t)
    for i in range(len(rings) - 1):
        for k in range(NR):
            k2 = (k + 1) % NR
            q = [rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]]
            vn = [nrm[i][k], nrm[i][k2], nrm[i + 1][k2], nrm[i + 1][k]]
            cen = mul(add(add(q[0], q[1]), add(q[2], q[3])), 0.25)
            ins = sub(cen, mul(norm(add(vn[0], vn[2])), 0.05))
            u0, u1 = k / NR, (k + 1) / NR
            m.add_out(q, mat, ins, vn, [(attrs[i], u0, tag), (attrs[i], u1, tag), (attrs[i + 1], u1, tag), (attrs[i + 1], u0, tag)])
    return rings[-1], pts[-1][0]


def paw(m, mat, c, rx, ry, rz, tag):
    """A flattened, slightly wedge-shaped paw (narrower at the heel)."""
    nl, nu = 9, 16
    rings = []
    for i in range(nl + 1):
        a = -math.pi / 2 + math.pi * i / nl
        ring = []
        for k in range(nu):
            b = 2 * math.pi * k / nu
            x = rx * math.cos(a) * math.cos(b)
            z = rz * math.cos(a) * math.sin(b)
            y = ry * math.sin(a)
            if z < 0:
                x *= 0.8                                         # the heel narrower
            y -= 0.04 * max(0.0, -math.sin(a)) * (1 - abs(math.cos(b)))
            n = norm((math.cos(a) * math.cos(b) / rx, math.sin(a) / ry, math.cos(a) * math.sin(b) / rz))
            ring.append((add(c, (x, y, z)), n))
        rings.append(ring)
    for i in range(nl):
        for k in range(nu):
            k2 = (k + 1) % nu
            q = [rings[i][k][0], rings[i][k2][0], rings[i + 1][k2][0], rings[i + 1][k][0]]
            vn = [rings[i][k][1], rings[i][k2][1], rings[i + 1][k2][1], rings[i + 1][k][1]]
            t = 1.0 + 0.1 * i / nl
            m.add_out(q, mat, c, vn, [(t, k / nu, tag), (t, (k + 1) / nu, tag), (t, (k + 1) / nu, tag), (t, k / nu, tag)])


def claws(m, c, rx, ry, rz, seed, front):
    for i, xo in enumerate((-0.66, -0.22, 0.22, 0.66)):
        ln = (0.30, 0.38, 0.40, 0.33)[i] * (1.0 if front else 0.92)
        base = add(c, (xo * rx, -0.2 * ry, rz * (0.82 - 0.22 * abs(xo))))
        d = norm((xo * 0.35, -0.45, 1.0))
        G.xtal(m, R.ICEM_HI, base, d, ln, 0.13, 0.11, 'tooth', seed + i, curve=(0.0, -0.35, 0.0), hint=(0, 1, 0),
               sides=5, tipglow=0.9, rootdeep=0.35)


def limb_model(front):
    m = SModel()
    LM = LIMB_MATS[front]
    joints = FRONT if front else HIND
    pc, prx, pry, prz = FRONT_PAW if front else HIND_PAW
    joints = [(j[0], j[1] * RAD, j[2] * RAD) for j in joints]
    loft(m, LM, joints, 0.0)
    paw(m, LM, pc, prx, pry, prz, 0.0)
    claws(m, pc, prx, pry, prz, 960 if front else 980, front)
    if front:
        # the elbow spur of the reference: one strong crystal sweeping back and up,
        # a smaller one beside it, rooted in the elbow's frost patch
        e = FRONT[3][0]
        G.xtal(m, R.ICEM_HI, add(e, (0.12, 0.05, -0.18)), (0.25, 0.42, -1.0), 1.30, 0.34, 0.22, 'blade', 951,
               curve=(0.0, 0.18, -0.1), hint=(1, 0, 0), sides=6, twist=0.2, tipglow=0.85, rootdeep=0.3)
        G.xtal(m, R.ICEM_HI, add(e, (0.18, 0.18, -0.08)), (0.55, 0.55, -0.75), 0.70, 0.22, 0.15, 'shard', 952,
               curve=(0.0, 0.1, -0.1), hint=(1, 0, 0), sides=5, tipglow=0.8, rootdeep=0.3)
        G.xtal(m, R.ICEM_HI, add(FRONT[2][0], (0.30, 0.10, -0.05)), (0.9, 0.35, -0.4), 0.45, 0.20, 0.13, 'shard', 953,
               curve=(0.0, 0.0, -0.1), hint=(0, 1, 0), sides=5, tipglow=0.7, rootdeep=0.3)
        LIMB_ROOTS[True] = [(add(e, (0.14, 0.08, -0.14)), 0.34), (add(FRONT[2][0], (0.3, 0.1, -0.05)), 0.2)]
    else:
        # the heel cluster: three crystals raking up and back from the hock
        h = HIND[4][0]
        G.xtal(m, R.ICEM_HI, add(h, (0.10, 0.04, -0.14)), (0.15, 0.70, -0.75), 0.95, 0.28, 0.18, 'spire', 971,
               curve=(0.0, 0.05, -0.12), hint=(1, 0, 0), sides=6, tipglow=0.85, rootdeep=0.3)
        G.xtal(m, R.ICEM_HI, add(h, (0.16, -0.04, -0.10)), (0.55, 0.45, -0.70), 0.70, 0.22, 0.15, 'blade', 972,
               curve=(0.0, 0.05, -0.08), hint=(1, 0, 0), sides=5, tipglow=0.8, rootdeep=0.3)
        G.xtal(m, R.ICEM_HI, add(h, (0.02, 0.10, -0.12)), (-0.25, 0.85, -0.55), 0.55, 0.18, 0.13, 'shard', 973,
               curve=(0.0, 0.0, -0.1), hint=(1, 0, 0), sides=5, tipglow=0.8, rootdeep=0.3)
        G.xtal(m, R.ICEM_HI, add(HIND[2][0], (0.36, 0.12, 0.0)), (0.85, 0.45, -0.3), 0.55, 0.24, 0.14, 'shard', 974,
               curve=(0.0, 0.0, -0.1), hint=(0, 1, 0), sides=5, tipglow=0.7, rootdeep=0.3)
        LIMB_ROOTS[False] = [(add(h, (0.1, 0.05, -0.12)), 0.30), (add(HIND[2][0], (0.36, 0.12, 0.0)), 0.22)]
    # v9 offline check 1: the limbs read thin and short beside a 2.9-block torso
    LIMB_ROOTS[front] = [((q[0] * SCALE + SPLAY * max(0.0, -q[1] * SCALE), q[1] * SCALE, q[2] * SCALE), r * SCALE)
                         for q, r in LIMB_ROOTS[front]]
    return m.transformed(lambda q: (q[0] * SCALE + SPLAY * max(0.0, -q[1] * SCALE), q[1] * SCALE, q[2] * SCALE))


LIMB_ROOTS = {True: [], False: []}


def _limb_shader(ctx, front):
    n = ctx['n']
    p = ctx['p']
    p = (abs(p[0]), p[1], p[2])
    t, u = (ctx['a'] or (0.5, 0.5, 0))[:2]
    s = FRONT_S if front else HIND_S
    # the body's own palette and light, so the limb reads as the same skin
    c = R.body7(s - 0.6 * min(t, 1.0), 2.2 + 0.8 * u, n, ice=False)
    # paws and claws' roots: a cooler periwinkle; a lavender crease at the joints
    c = R.mix(c, (176, 182, 226), smoothstep(0.82, 1.02, t) * 0.45)
    c = R.mix(c, (150, 150, 206), smoothstep(0.035, 0.0, abs(t - 0.6)) * 0.25 * (n[2] < 0.2))
    # short painted strokes along the limb (the reference's linework)
    if 0.25 < t < 0.9:
        q = vnoise(t * 9.0, u * 6.0, 311)
        if q > 0.78:
            c = R.mix(c, R.LAV_LINE, (q - 0.78) * 2.4 * 0.45)
    for root, r in LIMB_ROOTS[front]:
        d = math.dist(p, root)
        if d < r * 1.6:
            g = 1 - d / (r * 1.6)
            c = R.mix(c, R.REFLECT, smoothstep(0.0, 0.4, g) * 0.5)
            c = R.mix(c, (112, 148, 210), smoothstep(0.35, 0.8, g) * 0.6)
    return c


LIMB_MATS = {True: SMat('v9_limb_f', lambda c: _limb_shader(c, True), density=72, comp=False),
             False: SMat('v9_limb_h', lambda c: _limb_shader(c, False), density=72, comp=False)}


def mirror(m):
    """The left limb: x mirrored, winding and normals kept outward."""
    out = SModel()
    from smesh import SPoly
    for p in m.polys:
        pts = [(-q[0], q[1], q[2]) for q in reversed(p.pts)]
        vn = [(-v[0], v[1], v[2]) for v in reversed(p.vn)] if p.vn else None
        va = list(reversed(p.va)) if p.va else p.va
        out.polys.append(SPoly(pts, p.mat, vn, va, p.tag))
    return out


def models():
    fr = limb_model(True)
    hr = limb_model(False)
    return {'v9_limb_fr': fr, 'v9_limb_fl': mirror(fr), 'v9_limb_hr': hr, 'v9_limb_hl': mirror(hr)}


def attach_info():
    kf, pf = pivot(FRONT_S, True)
    kh, ph = pivot(HIND_S, False)
    return {'front': (kf, pf), 'hind': (kh, ph)}


if __name__ == '__main__':
    print(attach_info())
