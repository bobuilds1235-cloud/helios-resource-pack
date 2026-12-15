"""Borelius v9 face pieces (owner's V9 brief, parts 3.3 and 4): the cheek webs
that join the jaws at the mouth corners, a tongue, and the eyelids that blink
(a separate display, so a blink costs one item swap, not a head rebuild).
All in the UNSCALED head frame of v9geo (the art module scales them)."""
import math
import v9geo as G
from bmesh import add, sub, mul, dot, cross, norm, lerp
from smesh import SModel, smoothstep

JAW_MAX = math.radians(36.0)        # the script's jaw-open
Z_WEB_END = 1.40


def _gap(z):
    return 2.0 * max(0.0, z - G.HINGE[2]) * math.sin(JAW_MAX / 2)


def _below(x, y, z, sdf, step=0.01, lim=0.9):
    """How far straight down from (x, y, z) the point stays inside sdf."""
    d = 0.0
    while d < lim and sdf((x, y - d, z)) < 0:
        d += step
    return d


def _above(x, y, z, sdf, step=0.01, lim=0.9):
    d = 0.0
    while d < lim and sdf((x, y + d, z)) < 0:
        d += step
    return d


def web(m, mat, part):
    """part 'head': hangs down from the upper lip; 'jaw': rises from the lower
    lip. Each covers ~half the gap of a fully open mouth; closed, each lies
    inside the other jaw's solid wall. Two-sided: skin outside, mouth inside.
    Points in the head frame (the caller offsets the jaw's by HINGE)."""
    zs = [G.MOUTH_Z0 - 0.03 + 0.05 * i for i in range(int((Z_WEB_END - G.MOUTH_Z0) / 0.05) + 2)]
    rows = 4
    for sg in (1, -1):
        prev = None
        for z in zs:
            x = sg * (G.lip_half_width(max(z, G.MOUTH_Z0)) - 0.075)
            yl = G.lip(max(z, G.MOUTH_Z0))
            taper = (1 - smoothstep(Z_WEB_END - 0.32, Z_WEB_END, z)) * smoothstep(G.MOUTH_Z0 - 0.04, G.MOUTH_Z0 + 0.06, z)
            if part == 'head':
                room = _below(x, yl - 0.02, z, G.jaw_sdf) - 0.04
                depth = max(0.0, min(0.58 * _gap(z) + 0.03, room)) * taper
                col = [(x, yl + 0.02 - depth * r / rows, z) for r in range(rows + 1)]
            else:
                room = _above(x, yl + 0.02, z, G.head_sdf) - 0.04
                depth = max(0.0, min(0.58 * _gap(z) + 0.03, room)) * taper
                col = [(x, yl - 0.02 + depth * r / rows, z) for r in range(rows + 1)]
            if prev is not None:
                for r in range(rows):
                    q = [prev[r], col[r], col[r + 1], prev[r + 1]]
                    cen = mul(add(add(q[0], q[1]), add(q[2], q[3])), 0.25)
                    for side in (1, -1):                       # outside face, then the mouth's side
                        off = (0.0 if side > 0 else -sg * 0.012, 0.0, 0.0)
                        qq = [add(a, off) for a in q]
                        ins = add(cen, (-sg * side * 0.05, 0.0, 0.0))
                        nn = (sg * side, 0.0, 0.0)
                        m.add_out(qq, mat, ins, [nn] * 4, [(side, z, 0.0)] * 4)
            prev = col


def tongue(m, mat):
    """A tongue lying in the jaw's trough: thick, rounded, a soft groove; in
    the head frame (the caller offsets it by HINGE)."""
    z0, z1 = 0.92, 1.80
    nz, nu = 12, 14
    rings = []
    for i in range(nz + 1):
        t = i / nz
        z = z0 + (z1 - z0) * t
        w = 0.21 * (1 - 0.45 * t ** 1.6) * (1 - smoothstep(0.86, 1.0, t) * 0.55)
        h = 0.075 * (1 - 0.35 * t)
        floor = G.lip(z) - 0.006 - G.trough(0.0, z)
        yc = floor - 0.03 + h * 0.4
        ring = []
        for k in range(nu):
            a = math.pi * k / (nu - 1)                 # the upper half only (the floor hides the rest)
            x = -math.cos(a) * w
            y = yc + math.sin(a) * h * (1 - 0.25 * math.exp(-(x / (0.25 * w + 1e-3)) ** 2))   # the groove
            n = norm((-math.cos(a) / max(w, 1e-3), math.sin(a) / h, 0.0))
            ring.append(((x, y, z), n))
        rings.append(ring)
    for i in range(nz):
        for k in range(nu - 1):
            q = [rings[i][k][0], rings[i][k + 1][0], rings[i + 1][k + 1][0], rings[i + 1][k][0]]
            vn = [rings[i][k][1], rings[i][k + 1][1], rings[i + 1][k + 1][1], rings[i + 1][k][1]]
            cen = mul(add(add(q[0], q[1]), add(q[2], q[3])), 0.25)
            m.add_out(q, mat, sub(cen, (0, 0.05, 0)), vn, [(i / nz, k / (nu - 1), 2.0)] * 4)
    # the rounded tip
    last = rings[-1]
    tip = (0.0, last[nu // 2][0][1] - 0.02, z1 + 0.05)
    for k in range(nu - 1):
        q = [last[k][0], last[k + 1][0], tip]
        m.add_out(q, mat, (0.0, tip[1] - 0.05, z1 - 0.03), [last[k][1], last[k + 1][1], (0, 0.4, 0.9)], [(1.0, 0.5, 2.0)] * 3)


def lids(m, mat, mode):
    """mode 'closed': both lids shut (a blink); 'half': the upper lid lowered
    to the middle (focus while charging). A gentle dome over the opening."""
    for sg in (1, -1):
        E, n, f, up = G.eye_frame(sg)
        NU, NV = 18, 12
        vmin = -1.18 if mode == 'closed' else 0.08
        grid = []
        for j in range(NV + 1):
            v = vmin + (1.18 - vmin) * j / NV
            row = []
            for i in range(NU + 1):
                u = -1.22 + 2.44 * i / NU
                r = G.almond_r(u, v)
                rr = min(r, 1.25)
                w = 0.012 + 0.04 * max(0.0, 1.0 - rr * rr)
                if mode == 'half' and j == 0:
                    w += 0.012                                  # the lid's thick lower edge
                p = add(E, add(add(mul(f, u * G.EYE_RU), mul(up, v * G.EYE_RV)), mul(n, w)))
                row.append((p, (u, v), r))
            grid.append(row)
        for j in range(NV):
            for i in range(NU):
                cell = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
                if min(c[2] for c in cell) > 1.12:
                    continue                                    # outside the opening: the skull is there
                q = [c[0] for c in cell]
                cen = mul(add(add(q[0], q[1]), add(q[2], q[3])), 0.25)
                m.add_out(q, mat, sub(cen, mul(n, 0.06)), [n] * 4, [(c[1][0], c[1][1], 1.0 if mode == 'closed' else 2.0) for c in cell])
