"""Borelius, the Frozen Sovereign: every model (unpublished, rig only).

Model space (blocks): +z forward (toward the snout), +y up, x sideways.
- head:  origin = the neck pivot (where the head meets body joint 0).
- jaw:   origin = the jaw hinge (HINGE below, in head space).
- seg_i: origin = the centre of body segment i, which spans
         z in [-L/2, +L/2] plus a flared skirt behind it.
All exported at K = 1/4 (the server shows them at scale 4).
"""
import math, random
from . import bmesh
from .bmesh import Material, Model, add, sub, mul, norm, cross, dot, length, lerp

NS = 'helios'
K = 0.25

# ------------------------------------------------------------------ palette
SNOW = (242, 251, 255)
GLACIER = (191, 234, 255)
ICE = (78, 160, 222)
DEEP = (40, 107, 150)
NAVY = (22, 48, 92)
CYAN = (110, 236, 255)

SKIN_TOP = (82, 152, 208)       # deeper ice blue upper surface
SKIN_UP = (116, 184, 232)
SKIN_SIDE = (158, 212, 246)
SKIN_LOW = (204, 236, 252)
SKIN_BELLY = (228, 246, 255)    # lighter underbelly
SCUTE_LINE = (170, 206, 232)
MARK = (150, 246, 255)          # luminous frost markings
MARK_HI = (226, 255, 255)
PALATE = (26, 52, 98)
PALATE_GLOW = (150, 240, 255)
SOCKET = (16, 34, 70)

CR_BASE = (58, 128, 190)
CR_MID = (166, 224, 252)
CR_TIP = (238, 251, 255)
CR_EDGE = (252, 255, 255)
GL_BASE = (96, 206, 255)
GL_MID = (186, 250, 255)
GL_TIP = (255, 255, 255)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mixc(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def seg_dist3(p, a, b):
    ab = sub(b, a)
    l2 = dot(ab, ab) or 1e-12
    t = max(0.0, min(1.0, dot(sub(p, a), ab) / l2))
    return length(sub(p, add(a, mul(ab, t))))


# ------------------------------------------------------------------ materials
def skin_paint(markings=None, scutes=None, mark_w=0.035, scales=None):
    """Colour by face orientation (+ luminous markings, belly scutes, scale
    rows: scales(p) -> 0 none, 1 scale edge (darker), 2 edge highlight)."""
    def paint(ctx):
        ny = ctx['n'][1]
        if ny > 0.72:
            col = SKIN_TOP
        elif ny > 0.30:
            col = SKIN_UP
        elif ny > -0.30:
            col = SKIN_SIDE
        elif ny > -0.72:
            col = SKIN_LOW
        else:
            col = SKIN_BELLY
        p = ctx['p3']
        if scutes and ny < -0.3:
            if scutes(p):
                col = SCUTE_LINE
        elif scales:
            k = scales(p)
            if k == 1:
                col = mixc(col, NAVY, 0.22)
            elif k == 2:
                col = mixc(col, SNOW, 0.35)
        if markings:
            q = (abs(p[0]), p[1], p[2])
            d = min(markings(q))
            if d < mark_w:
                col = MARK_HI if d < mark_w * 0.35 else MARK
        return col
    return paint


def crystal_paint(base, mid, tip):
    def paint(ctx):
        tag = ctx['tag']
        if not tag:
            return mid
        a, b = tag['a'], tag['b']
        ab = sub(b, a)
        f = dot(sub(ctx['p3'], a), ab) / (dot(ab, ab) or 1e-9)
        if f < 0.55:
            return mixc(base, mid, smooth(f / 0.55))
        return mixc(mid, tip, smooth((f - 0.55) / 0.45))
    return paint


def make_materials():
    M = {}
    M['crystal'] = Material('crystal', CR_MID, edge=CR_EDGE, edge_px=1.0, paint=crystal_paint(CR_BASE, CR_MID, CR_TIP), density=24)
    M['crystal_glow'] = Material('crystal_glow', GL_MID, edge=GL_TIP, edge_px=1.0, paint=crystal_paint(GL_BASE, GL_MID, GL_TIP), density=24)
    M['tooth'] = Material('tooth', (226, 244, 255), edge=(255, 255, 255), edge_px=0.8,
                          paint=crystal_paint((150, 200, 230), (226, 244, 255), (255, 255, 255)), density=32)
    M['palate'] = Material('palate', PALATE, density=16)
    M['palate_glow'] = Material('palate_glow', PALATE_GLOW, density=16,
                                paint=lambda c: mixc(PALATE_GLOW, (255, 255, 255), 0.5) if (c['i'] + c['j']) % 5 == 0 else None)
    M['socket'] = Material('socket', SOCKET, density=32)
    M['eye_hi'] = Material('eye_hi', (214, 255, 255), edge=(255, 255, 255), edge_px=0.8, density=48)
    M['eye_lo'] = Material('eye_lo', (70, 222, 255), edge=(180, 250, 255), edge_px=0.8, density=48)
    M['eye_hi_w'] = Material('eye_hi_w', (255, 255, 255), edge=(255, 255, 255), density=48)
    M['eye_lo_w'] = Material('eye_lo_w', (200, 250, 255), edge=(255, 255, 255), density=48)
    M['eye_hi_d'] = Material('eye_hi_d', (60, 130, 170), density=48)
    M['eye_lo_d'] = Material('eye_lo_d', (30, 80, 120), density=48)
    M['rim'] = Material('rim', (40, 78, 128), density=16)
    M['nostril'] = Material('nostril', SOCKET, density=32)
    return M


# ------------------------------------------------------------------ primitives
def frame_for(axis, ref=(0, 1, 0)):
    a = norm(axis)
    if abs(dot(a, norm(ref))) > 0.95:
        ref = (1, 0, 0) if abs(a[0]) < 0.9 else (0, 0, 1)
    e1 = norm(cross(ref, a))
    e2 = cross(a, e1)
    return a, e1, e2


def spike(m, path, radii, mat, sides=5, flat=1.0, ref=(0, 1, 0), rot=0.0, sink=0.0, edges=True, tag_extra=None):
    """A faceted crystal along `path` (list of centre points, root first;
    the LAST point is the tip). radii: one per ring (len(path) - 1)."""
    if sink:
        d0 = norm(sub(path[1], path[0]))
        path = [sub(path[0], mul(d0, sink))] + list(path[1:])
    rings = []
    for k in range(len(path) - 1):
        if k == 0:
            t = sub(path[1], path[0])
        else:
            t = sub(path[k + 1], path[k - 1])
        a, e1, e2 = frame_for(t, ref)
        ring = []
        for j in range(sides):
            th = math.radians(rot + 360.0 * j / sides)
            ring.append(add(path[k], add(mul(e1, math.cos(th) * radii[k] * flat), mul(e2, math.sin(th) * radii[k]))))
        rings.append(ring)
    tip = path[-1]
    tag = {'a': path[0], 'b': tip}
    if tag_extra:
        tag.update(tag_extra)
    for k in range(len(rings) - 1):
        c = lerp(path[k], path[k + 1], 0.5)
        for j in range(sides):
            a0, a1 = rings[k][j], rings[k][(j + 1) % sides]
            b0, b1 = rings[k + 1][j], rings[k + 1][(j + 1) % sides]
            m.face_out([a0, a1, b1, b0], mat, c, (0, 0, 0, 1) if edges else None, tag)
    last = rings[-1]
    c = lerp(path[-2], tip, 0.3)
    for j in range(sides):
        m.face_out([last[j], last[(j + 1) % sides], tip], mat, c, (0, 0, 1) if edges else None, tag)
    return tag


def crystal(m, base, axis, length_, radius, mat, sides=5, flat=0.7, lean=None, shoulder=0.42, taper=0.82, ref=(0, 1, 0), rot=0.0, sink=0.12):
    """A straight crystal: prism to `shoulder` of its length, then a point.
    `lean` bends the upper part (a vector added to the tip, half of it to the
    shoulder) so crystals sweep backward naturally."""
    a = norm(axis)
    lean = lean or (0, 0, 0)
    p0 = base
    p1 = add(add(base, mul(a, length_ * shoulder)), mul(lean, 0.35))
    p2 = add(add(base, mul(a, length_)), lean)
    return spike(m, [p0, p1, p2], [radius, radius * taper], mat, sides, flat, ref, rot, sink)


def loft(m, rings, mat_of, inside_of, edges_of=None, tag_of=None):
    """Quads between consecutive rings (each a list of points, same count).
    mat_of(band, k) -> Material, inside_of(band) -> point inside the solid."""
    for b in range(len(rings) - 1):
        A, B = rings[b], rings[b + 1]
        n = len(A)
        for k in range(n):
            a0, a1, b1, b0 = A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]
            e = edges_of(b, k) if edges_of else None
            t = tag_of(b, k) if tag_of else None
            m.face_out([a0, a1, b1, b0], mat_of(b, k), inside_of(b), e, t)


def fan_cap(m, ring, mat, inside, tag=None):
    c = mul(bmesh.add_all(ring), 1.0 / len(ring))
    n = len(ring)
    for k in range(n):
        m.face_out([ring[k], ring[(k + 1) % n], c], mat, inside, None, tag)


# ------------------------------------------------------------------ the head
# Upper skull stations (head space, blocks): z, then the right half of the
# section from the top centre down to the palate centre:
#   0 top, 1 crown shoulder, 2 brow ridge, 3 under-brow (eye band),
#   4 cheek, 5 lower side, 6 lip, 7 palate centre.
HEAD_ST = [
    (-0.55, [(0, 0.74), (0.45, 0.71), (0.80, 0.55), (0.95, 0.26), (1.00, -0.05), (0.90, -0.34), (0.62, -0.48), (0, -0.48)]),
    (-0.10, [(0, 1.00), (0.50, 0.96), (0.95, 0.78), (1.15, 0.46), (1.28, 0.06), (1.18, -0.25), (0.92, -0.42), (0, -0.42)]),
    (0.50, [(0, 1.07), (0.46, 1.03), (1.04, 0.88), (1.06, 0.55), (1.20, 0.15), (1.06, -0.18), (0.90, -0.36), (0, -0.36)]),
    (1.05, [(0, 0.97), (0.36, 0.93), (0.94, 0.84), (0.82, 0.50), (0.94, 0.12), (0.84, -0.17), (0.74, -0.32), (0, -0.32)]),
    (1.55, [(0, 0.80), (0.28, 0.76), (0.62, 0.63), (0.62, 0.38), (0.70, 0.08), (0.65, -0.17), (0.58, -0.30), (0, -0.30)]),
    (2.25, [(0, 0.56), (0.20, 0.52), (0.40, 0.41), (0.44, 0.24), (0.47, 0.02), (0.44, -0.17), (0.38, -0.28), (0, -0.28)]),
    (2.80, [(0, 0.38), (0.13, 0.35), (0.25, 0.27), (0.29, 0.14), (0.30, -0.02), (0.27, -0.19), (0.22, -0.30), (0, -0.30)]),
    (3.12, [(0, 0.19), (0.06, 0.17), (0.12, 0.12), (0.14, 0.04), (0.14, -0.08), (0.12, -0.23), (0.08, -0.34), (0, -0.34)]),
]
HINGE = (0.0, -0.40, -0.20)

def head_sec(z):
    st = HEAD_ST
    if z <= st[0][0]:
        return st[0][1]
    for (z0, s0), (z1, s1) in zip(st, st[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return [lerp(a, b, t) for a, b in zip(s0, s1)]
    return st[-1][1]

def head_surf(z, u):
    """Point on the right half of the skull surface; u = position along the
    half section (0 top .. 7 palate centre, fractions allowed)."""
    s = head_sec(z)
    i = max(0, min(int(u), len(s) - 2))
    p = lerp(s[i], s[i + 1], u - i)
    return (p[0], p[1], z)

def head_normal(z, u):
    p = head_surf(z, u)
    dz = sub(head_surf(z + 0.05, u), head_surf(z - 0.05, u))
    du = sub(head_surf(z, u + 0.05), head_surf(z, u - 0.05))
    n = norm(cross(du, dz))
    if dot(n, (p[0], p[1] - 0.2, 0)) < 0:
        n = mul(n, -1)
    return n

HEAD_MARKS = [
    [(0.70, 3.35), (0.20, 3.55), (-0.45, 3.85)],               # eye trail back over the cheek
    [(2.70, 1.20), (2.00, 1.45), (1.30, 1.75), (0.70, 1.85)],  # snout vein to the brow
    [(1.95, 4.45), (1.10, 4.55), (0.20, 4.75), (-0.45, 4.95)],  # lower cheek vein
]

def _mark_lines(paths, surf):
    segs = []
    for path in paths:
        pts = [surf(z, u) for z, u in path]
        segs += list(zip(pts, pts[1:]))
    def dists(q):
        return [seg_dist3(q, a, b) for a, b in segs]
    return dists


def head_model(M, eyes='normal', mouth='dark'):
    m = Model(K)
    marks = _mark_lines(HEAD_MARKS, head_surf)
    skin = Material('head_skin', SKIN_SIDE, edge=(214, 244, 255), edge_px=1.0, paint=skin_paint(marks, mark_w=0.045), density=16)
    palate = M['palate_glow'] if mouth == 'glow' else M['palate']
    nh = len(HEAD_ST[0][1])
    rings = []
    for z, half in HEAD_ST:
        rings.append([(x, y, z) for x, y in half] + [(-x, y, z) for x, y in reversed(half[1:-1])])
    n = len(rings[0])
    ridge = {2, 4, n - 2, n - 4}        # brow line and cheek line, both sides
    def half_index(k):
        return k if k < nh - 1 else n - 1 - k
    def mat_of(b, k):
        return palate if half_index(k) == nh - 2 else skin
    def inside_of(b):
        return (0, 0.25, (HEAD_ST[b][0] + HEAD_ST[b + 1][0]) / 2)
    def edges_of(b, k):
        return (0, 1 if (k + 1) % n in ridge else 0, 0, 1 if k in ridge else 0)
    loft(m, rings, mat_of, inside_of, edges_of)
    fan_cap(m, rings[0], skin, (0, 0.2, 0.2))
    fan_cap(m, rings[-1], skin, (0, -0.05, 2.9))
    cr = M['crystal']
    # ---- eyes: a narrow slanted gem under the brow, bright upper facets
    ez, eu = 0.98, 3.35
    E = head_surf(ez, eu)
    nrm = head_normal(ez, eu)
    t1 = norm(sub(head_surf(ez + 0.1, eu), head_surf(ez - 0.1, eu)))
    t2 = norm(cross(nrm, t1))
    if t2[1] < 0:
        t2 = mul(t2, -1)
    def P(a, b, c=0.0):
        return add(E, add(mul(t1, a), add(mul(t2, b), mul(nrm, c))))
    socket = [P(0.44, -0.11, 0.012), P(0.02, 0.12, 0.012), P(-0.44, 0.16, 0.012), P(-0.05, -0.14, 0.012)]
    m.face_out(socket, M['socket'], sub(E, nrm))
    F, Bk, Tp, Bt, Md = P(0.37, -0.06, 0.02), P(-0.37, 0.12, 0.02), P(-0.02, 0.085, 0.02), P(0.0, -0.09, 0.02), P(0.0, 0.0, 0.08)
    hi, lo = {'normal': ('eye_hi', 'eye_lo'), 'white': ('eye_hi_w', 'eye_lo_w'), 'dim': ('eye_hi_d', 'eye_lo_d')}[eyes]
    m.face_out([F, Tp, Md], M[hi], sub(E, nrm), (1, 0, 0))
    m.face_out([Tp, Bk, Md], M[hi], sub(E, nrm), (1, 0, 0))
    m.face_out([Bk, Bt, Md], M[lo], sub(E, nrm))
    m.face_out([Bt, F, Md], M[lo], sub(E, nrm))
    # ---- brow: a row of short blades along the ridge, sweeping back and out
    for z, L, r in ((1.25, 0.42, 0.08), (0.85, 0.62, 0.11), (0.40, 0.78, 0.13)):
        crystal(m, head_surf(z, 2.0), (0.55, 0.42, -1.0), L, r, cr, sides=4, flat=0.75, lean=(0.04, 0.06, -0.06))
    # ---- crown: the swept-back crest of long crystals
    def horn(base, pts, radii, sides=5, flat=0.8):
        spike(m, [add(base, p) for p in [(0, -0.14, 0.06)] + pts], radii, cr, sides=sides, flat=flat)
    horn(head_surf(0.05, 1.0), [(0.14, 0.45, -0.50), (0.32, 0.86, -1.10), (0.46, 1.10, -1.78)], [0.25, 0.19, 0.11])   # main horns
    horn(head_surf(0.45, 0.45), [(0.06, 0.52, -0.30), (0.14, 1.02, -0.78), (0.20, 1.34, -1.30)], [0.19, 0.15, 0.08])  # inner tall pair
    horn(head_surf(-0.30, 0.0), [(0.0, 0.42, -0.40), (0.0, 0.70, -1.00)], [0.18, 0.11], sides=4, flat=0.6)              # centre crest
    horn(head_surf(-0.35, 1.9), [(0.30, 0.30, -0.42), (0.58, 0.52, -0.98), (0.76, 0.62, -1.42)], [0.19, 0.14, 0.08])   # outer crown
    horn(head_surf(-0.45, 0.9), [(0.10, 0.32, -0.45), (0.20, 0.50, -1.05)], [0.16, 0.10], sides=4)                     # rear filler
    # ---- cheek mane: blades fanning back and down from the cheek
    for z, u, d, L, r in ((0.15, 4.0, (1.0, 0.10, -1.0), 1.05, 0.16),
                          (-0.05, 4.6, (0.95, -0.35, -1.0), 0.95, 0.15),
                          (-0.30, 5.2, (0.75, -0.70, -1.0), 0.80, 0.13),
                          (0.55, 4.5, (1.0, -0.15, -0.8), 0.55, 0.10)):
        crystal(m, head_surf(z, u), d, L, r, cr, sides=4, flat=0.75, lean=(0.05, -0.03, -0.12))
    # ---- snout: two small ridge blades per side along the nose
    for z, L in ((2.35, 0.22), (1.80, 0.30)):
        crystal(m, head_surf(z, 1.0), (0.30, 1.0, -0.9), L, 0.065, cr, sides=4, flat=0.8)
    # ---- nostril slits
    p = head_surf(2.95, 1.15)
    nn = head_normal(2.95, 1.15)
    a = add(p, mul(nn, 0.01))
    m.face_out([add(a, (0.04, 0.01, 0.07)), add(a, (0.07, -0.01, -0.07)), add(a, (0.01, 0.0, -0.09)), add(a, (-0.02, 0.02, 0.05))],
               M['nostril'], sub(p, nn))
    # ---- upper teeth: two long front fangs, then a row of smaller ones
    for z, L, r, out in ((2.62, 0.78, 0.095, 0.10), (2.30, 0.26, 0.05, 0), (1.95, 0.30, 0.055, 0), (1.60, 0.26, 0.05, 0),
                         (1.25, 0.28, 0.05, 0), (0.90, 0.22, 0.045, 0), (0.55, 0.18, 0.04, 0)):
        s = head_sec(z)
        base = (s[6][0] * 0.88, s[6][1] + 0.04, z)
        crystal(m, base, (out, -1.0, 0.16 if L > 0.5 else 0.06), L, r, M['tooth'], sides=4, flat=0.9, shoulder=0.25,
                taper=0.72, sink=0.04, ref=(0, 0, 1), lean=(0, 0, -0.06) if L > 0.5 else None)
    m.mirror_x()
    return m


# ------------------------------------------------------------------ the jaw
# Jaw stations in head space (closed): z, rim outer x, rim y, trough x,
# floor y, side (x, y), lower (x, y), keel y.  Narrower than the upper lip,
# a V-shaped underside, a pointed chin.
JAW_ST = [
    (-0.45, 0.80, -0.44, 0.58, -0.60, (0.80, -0.68), (0.46, -0.86), -0.92),
    (0.40, 0.84, -0.40, 0.62, -0.56, (0.82, -0.64), (0.46, -0.82), -0.88),
    (1.30, 0.66, -0.36, 0.48, -0.50, (0.64, -0.56), (0.35, -0.72), -0.78),
    (2.20, 0.40, -0.33, 0.27, -0.46, (0.39, -0.50), (0.21, -0.62), -0.67),
    (2.85, 0.22, -0.33, 0.12, -0.42, (0.21, -0.44), (0.11, -0.53), -0.56),
    (3.05, 0.10, -0.34, 0.04, -0.38, (0.10, -0.40), (0.05, -0.45), -0.47),
]

def jaw_model(M, mouth='dark'):
    m = Model(K)
    skin = Material('jaw_skin', SKIN_LOW, paint=skin_paint(), density=16)
    floor = M['palate_glow'] if mouth == 'glow' else M['palate']
    H = HINGE
    rings = []
    for z, xo, yt, xi, yf, sd, lw, keel in JAW_ST:
        half = [(0, yf), (xi, yt + 0.01), (xo, yt), sd, lw, (0, keel)]
        pts = half + [(-x, y) for x, y in reversed(half[1:-1])]
        rings.append([(x - H[0], y - H[1], z - H[2]) for x, y in pts])
    n = len(rings[0])
    # indices: 0 floor centre, 1 trough rim, 2 outer rim, 3 side, 4 lower, 5 keel, 6.. mirrored
    for b in range(len(rings) - 1):
        A, B = rings[b], rings[b + 1]
        for k in range(n):
            quad = [A[k], A[(k + 1) % n], B[(k + 1) % n], B[k]]
            cen = mul(bmesh.add_all(quad), 0.25)
            trough = k in (0, n - 1)
            rimtop = k in (1, n - 2)
            mat = floor if trough else skin
            if trough or rimtop:
                inside = sub(cen, (0, 0.4, 0))
            else:
                inside = (0, -0.70 - H[1], cen[2])
            m.face_out(quad, mat, inside)
    # chin cap (front) and rear wall
    for ring, outward in ((rings[-1], (0, 0, 1)), (rings[0], (0, 0, -1))):
        outer = ring[1:]
        c = mul(bmesh.add_all(outer), 1.0 / len(outer))
        for k in range(len(outer) - 1):
            m.face_out([outer[k], outer[k + 1], c], skin, sub(c, outward))
        tri = [ring[1], ring[0], ring[-1]]
        m.face_out(tri, floor, sub(mul(bmesh.add_all(tri), 1 / 3.0), outward))
    cr = M['crystal']
    # rear jaw blades (the mane under the jaw hinge), back and down
    for dz, dy, d, L, r in ((0.0, -0.15, (0.55, -0.55, -1.0), 0.85, 0.13), (0.35, -0.35, (0.35, -0.85, -0.8), 0.62, 0.11)):
        z = JAW_ST[0][0] + dz
        base = (JAW_ST[0][5][0] * 0.95 - H[0], JAW_ST[0][5][1] + dy - H[1], z - H[2])
        crystal(m, base, d, L, r, cr, sides=4, flat=0.75, lean=(0.03, -0.05, -0.1))
    # lower teeth: front fangs hooking up, then a row of small ones
    for z, L, r, out in ((2.45, 0.62, 0.08, 0.10), (2.05, 0.22, 0.05, 0), (1.65, 0.25, 0.05, 0), (1.25, 0.23, 0.05, 0),
                         (0.85, 0.20, 0.045, 0), (0.45, 0.17, 0.04, 0)):
        for i in range(len(JAW_ST) - 1):
            if JAW_ST[i][0] <= z <= JAW_ST[i + 1][0]:
                t = (z - JAW_ST[i][0]) / (JAW_ST[i + 1][0] - JAW_ST[i][0])
                xo = JAW_ST[i][1] + (JAW_ST[i + 1][1] - JAW_ST[i][1]) * t
                xi = JAW_ST[i][3] + (JAW_ST[i + 1][3] - JAW_ST[i][3]) * t
                yt = JAW_ST[i][2] + (JAW_ST[i + 1][2] - JAW_ST[i][2]) * t
        base = ((xo + xi) / 2 - H[0], yt - 0.03 - H[1], z - H[2])
        crystal(m, base, (out, 1.0, 0.14 if L > 0.5 else 0.05), L, r, M['tooth'], sides=4, flat=0.9, shoulder=0.25,
                taper=0.72, sink=0.04, ref=(0, 0, 1))
    m.mirror_x()
    return m


# ------------------------------------------------------------------ the body
SEGMENTS = 24
SEG_LEN = 0.98
SKIRT = 0.38
FLARE = 1.06
SLEEVE = 0.28
BODY_LEN = SEGMENTS * SEG_LEN

# body diameter along the arc from the neck pivot, as (fraction of the body
# length, diameter in blocks)
DIAM = [(0.0, 2.0), (0.06, 2.2), (0.16, 2.15), (0.33, 1.85), (0.49, 1.5), (0.65, 1.15), (0.80, 0.82),
        (0.90, 0.5), (1.0, 0.2)]

def body_radius(s):
    f = max(0.0, min(1.0, s / BODY_LEN))
    for (f0, d0), (f1, d1) in zip(DIAM, DIAM[1:]):
        if f <= f1:
            t = (f - f0) / (f1 - f0)
            return (d0 + (d1 - d0) * (t * t * (3 - 2 * t) * 0.5 + t * 0.5)) / 2
    return DIAM[-1][1] / 2


def oct_ring(z, r):
    """An octagon with a flat top, flat sides and a flattened belly.
    Point k sits at 22.5 + 45k degrees (0 = right shoulder, 3 = left)."""
    pts = []
    rr = r / math.cos(math.radians(22.5))
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        x, y = math.cos(a) * rr, math.sin(a) * rr * 0.93
        if y < 0:
            y *= 0.86
        pts.append((x, y, z))
    return pts


def body_marks(s_center):
    """Luminous veins along the upper sides (global arc s = s_center - z)."""
    def dists(q):
        x, y, z = q
        s = s_center - z
        r = max(0.05, math.hypot(x, y))
        ang = math.degrees(math.atan2(y, abs(x)))
        line = 47 + 8 * math.sin(s * 1.3)
        d1 = abs(ang - line) * math.pi / 180 * r
        f = (s % SEG_LEN) / SEG_LEN
        br = abs(ang - (line - 30 * (f - 0.3) / 0.3)) * math.pi / 180 * r if 0.3 < f < 0.6 else 9
        return [d1, br + 0.004]
    return dists


SCALE_ROW = 0.33
SCALE_W = 0.44

def body_scales(s_center):
    """Shingled scale rows: each scale's free edge is an arc pointing back
    (toward the tail); alternate rows are offset by half a scale."""
    def at(q):
        x, y, z = q
        s = s_center - z
        r = math.hypot(x, y)
        c = math.atan2(y, x) * max(r, 0.05)
        row = math.floor(s / SCALE_ROW)
        cs = c / SCALE_W + (0.5 if row % 2 else 0.0)
        fc = cs - math.floor(cs)
        ss = s / SCALE_ROW - row
        e = 0.42 + 0.5 * math.sqrt(max(0.0, 1 - (2 * fc - 1) ** 2))
        d = (ss - e) * SCALE_ROW
        if 0 <= d < 0.05:
            return 1
        if -0.05 <= d < 0:
            return 2
        return 0
    return at


def body_scutes(s_center):
    def on(q):
        s = s_center - q[2]
        return (s % 0.33) < 0.045
    return on


SHOULDER = {0, 3}

def segment_model(i, M, glow=False):
    m = Model(K)
    L = SEG_LEN
    s_front, s_back = i * L, (i + 1) * L
    s_center = (s_front + s_back) / 2
    skin = Material(f'seg{i}_skin', SKIN_SIDE, edge=(206, 240, 255), edge_px=1.0,
                    paint=skin_paint(body_marks(s_center), body_scutes(s_center), mark_w=0.03, scales=body_scales(s_center)),
                    density=16)
    cr = M['crystal_glow'] if glow else M['crystal']
    rf = body_radius(s_front)
    rb = body_radius(s_back)
    zf, zb = L / 2, -L / 2
    # sleeve (inside the previous segment: fills the outside of bends),
    # body, then the skirt that flares over the next segment like a scale row
    stations = []
    if i == 0:
        stations.append((zf + 0.45, rf * 0.97))
    else:
        stations.append((zf + SLEEVE, rf * 0.88))
        stations.append((zf, rf * 0.96))
    stations += [(zf - 0.22, body_radius(s_front + 0.22)), (zb + 0.10, body_radius(s_back - 0.10)), (zb - SKIRT, rb * FLARE)]
    rings = [oct_ring(z, r) for z, r in stations]
    nb = len(rings) - 1
    def inside_of(b):
        return (0, 0, (stations[b][0] + stations[b + 1][0]) / 2)
    def edges_of(b, k):
        e = [0, 0, 0, 0]
        if b >= nb - 2:                 # shoulder lines on the body and skirt
            if (k + 1) % 8 in SHOULDER:
                e[1] = 1
            if k in SHOULDER:
                e[3] = 1
        return tuple(e)
    loft(m, rings, lambda b, k: skin, inside_of, edges_of)
    inner = oct_ring(zb - SKIRT + 0.02, rb * 0.78)
    loft(m, [rings[-1], inner], lambda b, k: M['rim'], lambda b: (0, 0, zb - SKIRT + 0.4))
    if i == 0:
        fan_cap(m, rings[0], M['rim'], (0, 0, 0))
    rng = random.Random(9001 + i)
    u = i / (SEGMENTS - 1)
    r_mid = body_radius(s_center)
    top_y = r_mid * 0.93
    # ---- dorsal ridge: alternating tall and short crystals, tallest at the neck
    big = 1.8 * (1 - u) ** 1.1 + 0.25
    H = big if i % 2 == 0 else big * 0.55
    if i == 0:
        H = 1.55
    if i >= SEGMENTS - 1:
        H = 0.0
    if H > 0:
        base_r = min(0.5 * r_mid, 0.15 + 0.12 * H)
        crystal(m, (rng.uniform(-0.03, 0.03), top_y - 0.03, 0.10 + rng.uniform(-0.05, 0.05)),
                (rng.uniform(-0.05, 0.05), 1.0, -0.42 - 0.1 * rng.random()), H, base_r, cr,
                sides=6 if i % 2 == 0 else 5, flat=0.62, lean=(0, 0.0, -0.14 * H), shoulder=0.40, taper=0.78,
                rot=rng.uniform(-10, 10))
        # a smaller twin leaning out on alternate sides
        if i % 2 == 0 and 0 < i < SEGMENTS - 3:
            sd = 1 if (i // 2) % 2 == 0 else -1
            crystal(m, (0.22 * sd * r_mid, top_y - 0.07, -0.25), (0.32 * sd, 1.0, -0.55), H * 0.42, base_r * 0.6, cr,
                    sides=5, flat=0.7, lean=(0.05 * sd, 0, -0.08 * H))
    # ---- flank shards: pairs on the upper sides every third segment
    if 2 <= i <= SEGMENTS - 4 and i % 3 == 1:
        fl = 0.85 * (1 - u) + 0.25
        for sd in (1, -1):
            ang = math.radians(32)
            bp = (math.cos(ang) * r_mid * sd * 0.98, math.sin(ang) * r_mid * 0.9, -0.05)
            crystal(m, bp, (0.95 * sd, 0.55, -0.85), fl, 0.07 + 0.08 * fl, cr, sides=4, flat=0.75,
                    lean=(0.04 * sd, 0, -0.1 * fl))
    # ---- neck frill: crystals radiating back and out from the first segments
    if i <= 2:
        n_side = 2 if i < 2 else 1
        for sd in (1, -1):
            for k in range(n_side):
                ang = math.radians(28 - 34 * k + 8 * i)
                bp = (math.cos(ang) * rf * sd * 0.98, math.sin(ang) * rf * 0.9, 0.05 - 0.2 * k)
                d = (math.cos(ang) * sd * 1.0, math.sin(ang) * 0.6 + 0.15, -1.15)
                crystal(m, bp, d, 1.25 - 0.25 * k - 0.2 * i, 0.2 - 0.03 * k, cr, sides=4, flat=0.7,
                        lean=(0.06 * sd, 0, -0.2))
    # ---- the tail's crystalline point
    if i == SEGMENTS - 1:
        z0 = zb - SKIRT + 0.05
        spike(m, [(0, 0, z0 + 0.25), (0, 0.01, z0 - 0.35), (0, 0.04, z0 - 1.05), (0, 0.08, z0 - 1.6)], [0.14, 0.11, 0.055],
              cr, sides=5, flat=0.85)
        for sd in (1, -1):
            crystal(m, (0.06 * sd, 0.05, z0 + 0.05), (0.5 * sd, 0.45, -1.0), 0.55, 0.06, cr, sides=4, flat=0.8)
    return m


# ------------------------------------------------------------------ export
def export(pack, name, models):
    """models: {item_id: Model}. One texture for the group."""
    atlas = bmesh.Atlas(f'borelius_{name}')
    ref = f'{NS}:item/borelius_{name}'
    built = {}
    for item_id, m in models.items():
        js, tiles = m.build(ref)
        atlas.add(tiles)
        built[item_id] = js
    png = atlas.finish()
    pack.files[f'assets/{NS}/textures/item/borelius_{name}.png'] = png
    for item_id, js in built.items():
        pack.add_item_model(item_id, js)
    return built


def all_models():
    M = make_materials()
    head = {'borelius/head': head_model(M),
            'borelius/head_glow': head_model(M, mouth='glow'),
            'borelius/head_white': head_model(M, eyes='white', mouth='glow'),
            'borelius/head_dim': head_model(M, eyes='dim'),
            'borelius/jaw': jaw_model(M),
            'borelius/jaw_glow': jaw_model(M, mouth='glow')}
    body = {}
    for i in range(SEGMENTS):
        body[f'borelius/seg_{i:02d}'] = segment_model(i, M)
        body[f'borelius/seg_{i:02d}_g'] = segment_model(i, M, glow=True)
    return head, body


def build(pack, test=False):
    if test:
        return
    head, body = all_models()
    built = export(pack, 'head', head)
    export(pack, 'body', body)


def pack_has_rig_tests(pack):
    return getattr(pack, 'rig_tests', False)
