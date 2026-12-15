"""Borelius v8: materials, crystalline crown, lateral cranial formations,
body growth plan, tail, teeth, and the build. Rig only, never published.

Items: helios:borelius/v8_00..15 (+_a/_b), v8_head, v8_jaw; texture
borelius_v8. Started as a copy of v7art (backed up in
HeliosBackups\pre-v8-20261214); see V8_RECORD.md for what changed and why.
"""
import math
import anat as A
import v9geo as G                       # installs the v9 body profile
import proto2 as P2
from bmesh import add, sub, mul, dot, cross, norm, lerp
from smesh import SModel, SMat, smoothstep, vnoise
from glacial import mix

L_BODY = A.L_BODY

# ------------------------------------------------------------------ palette
KEY = norm((0.32, 1.0, 0.18))           # the painted key light (textures carry all shading)
# v8: the owner's palette diagram (pearl ivory F3F2EC, icy white E2E5F1,
# cool lavender C9C3DF, periwinkle 9CAAD3, glacier cyan 7CBBDD, glacier blue
# 648CC6, deep 496AA9). Ivory-white first; pink only as a faint pearl drift.
BODY7 = [(-1.0, (182, 190, 222)),       # underside: pale, light bounced off snow
         (-0.78, (144, 154, 204)),      # periwinkle shadow low on the body
         (-0.50, (162, 170, 214)),
         (-0.22, (188, 186, 222)),      # cool lavender
         (0.08, (213, 215, 235)),       # icy white
         (0.34, (234, 235, 240)),
         (0.60, (243, 242, 236)),       # pearl ivory
         (0.82, (247, 246, 241)),
         (1.0, (252, 251, 247))]        # highlight
PEARL_PINK = (240, 224, 232)
PEARL_CYAN = (214, 236, 248)
LAV_LINE = (142, 146, 200)
REFLECT = (176, 210, 240)               # glacier cyan reflected near the ice

# v9 in-game check 1: the shaded facets read navy (heavy) beside the
# reference's pale glassy crystals -> the whole ramp lifted toward cyan-white
# revision 2 (against the reference again): its crystals are SATURATED
# cerulean in shadow (about 60, 110, 220), not navy or violet, with cyan-white
# lit facets -> the shaded end moved from violet-navy to royal/cerulean blue
X_RAMP = [(-1.0, (58, 104, 214)), (-0.6, (72, 128, 226)), (-0.25, (96, 160, 236)), (0.05, (130, 196, 242)),
          (0.3, (160, 220, 248)), (0.55, (196, 236, 252)), (0.8, (224, 246, 254)), (1.0, (244, 252, 255))]
X_DEEP = (54, 96, 206)
X_CLOUD = (206, 230, 246)
X_TURQ = (124, 214, 226)
X_WHITE = (242, 251, 255)


def ramp(keys, x):
    return P2.ramp(keys, x)


def _h(a, b, c=0):
    return G._hash(int(a), int(b), int(c))


# ------------------------------------------------------------------ blue growth layout (Stage H/I)
# (s, v, half width) paths on the body; s = 0 tail end .. 24 head joint (the
# tail tip continues to s < 0), v = arc length round the body (+ right flank)
GROWTHS7 = [
    # the crown's growth runs down the neck and drifts onto the right shoulder
    ([(24.30, 0.00, 0.05), (23.60, 0.05, 0.22), (22.90, -0.05, 0.26), (22.20, 0.10, 0.28), (21.50, 0.20, 0.30),
      (20.80, 0.35, 0.32), (20.20, 0.55, 0.30), (19.70, 0.75, 0.20)], (0.55, 0.15, 0.45, 0.0, 18, 48, 71)),
    # PRIMARY forward-torso mass on the right upper flank
    ([(20.00, 0.55, 0.10), (19.40, 0.75, 0.45), (18.80, 0.95, 0.70), (18.20, 1.15, 0.76), (17.60, 1.35, 0.60),
      (17.00, 1.55, 0.40), (16.50, 1.70, 0.20), (16.10, 1.80, 0.04)], (0.62, 0.2, 0.75, 0.0, 15, 45, 72)),
    # ...wrapping down the flank
    ([(18.90, 1.20, 0.30), (18.60, 1.70, 0.34), (18.30, 2.20, 0.24), (18.05, 2.60, 0.09), (17.90, 2.85, 0.0)],
     (0.55, 0.15, 0.5, 0.0, 15, 42, 73)),
    # ...and over the spine toward the left
    ([(19.10, 0.60, 0.25), (19.00, 0.10, 0.18), (18.80, -0.35, 0.10), (18.50, -0.70, 0.02)], (0.5, 0.12, 0.4, -1.0, 15, 42, 74)),
    # left forward flank: the secondary mass
    ([(18.00, -0.90, 0.05), (17.50, -1.10, 0.35), (16.90, -1.30, 0.46), (16.30, -1.50, 0.36), (15.80, -1.70, 0.15),
      (15.50, -1.80, 0.0)], (0.55, 0.15, 0.55, 0.0, 15, 45, 75)),
    ([(17.00, -1.60, 0.20), (16.80, -2.10, 0.18), (16.60, -2.50, 0.0)], (0.45, 0.12, 0.35, 0.0, 15, 40, 76)),
    # middle body, right: a lateral band descending backward
    ([(15.00, 1.30, 0.05), (14.40, 1.50, 0.35), (13.80, 1.75, 0.48), (13.20, 2.00, 0.42), (12.60, 2.25, 0.30),
      (12.10, 2.45, 0.12), (11.80, 2.55, 0.0)], (0.6, 0.18, 0.6, 0.0, 15, 45, 77)),
    ([(13.90, 1.50, 0.20), (13.70, 1.00, 0.18), (13.50, 0.50, 0.10), (13.40, 0.20, 0.0)], (0.45, 0.1, 0.35, 0.0, 15, 40, 78)),
    # a small dorsal growth, and the left middle flank
    ([(11.60, -0.10, 0.05), (11.20, -0.20, 0.20), (10.80, -0.30, 0.18), (10.40, -0.35, 0.05)], (0.45, 0.1, 0.35, 0.0, 15, 40, 79)),
    ([(14.60, -1.20, 0.05), (14.00, -1.45, 0.32), (13.30, -1.75, 0.44), (12.60, -2.05, 0.40), (12.00, -2.30, 0.26),
      (11.50, -2.50, 0.10), (11.20, -2.60, 0.0)], (0.58, 0.16, 0.55, 0.0, 15, 44, 80)),
    ([(13.40, -1.50, 0.18), (13.10, -1.00, 0.16), (12.90, -0.60, 0.06), (12.80, -0.35, 0.0)], (0.45, 0.1, 0.32, 0.0, 15, 40, 89)),
    # restrained posterior growth
    ([(8.60, 0.70, 0.04), (8.20, 0.85, 0.20), (7.80, 1.00, 0.18), (7.40, 1.10, 0.04)], (0.45, 0.1, 0.32, 0.0, 15, 40, 81)),
    ([(7.20, -0.80, 0.03), (6.80, -0.95, 0.15), (6.40, -1.05, 0.12), (6.00, -1.10, 0.0)], (0.4, 0.08, 0.28, 0.0, 15, 40, 82)),
    # the tail: patches thickening toward a mostly blue end
    ([(5.20, 0.05, 0.03), (4.80, 0.10, 0.16), (4.40, 0.00, 0.14), (4.00, 0.05, 0.03)], (0.5, 0.1, 0.3, 0.0, 15, 40, 83)),
    ([(3.70, -0.10, 0.03), (3.30, 0.02, 0.18), (2.90, 0.12, 0.20), (2.55, 0.20, 0.04)], (0.55, 0.12, 0.45, 0.0, 15, 42, 84)),
    ([(2.20, -0.25, 0.04), (1.80, -0.12, 0.24), (1.35, 0.02, 0.30), (0.95, 0.10, 0.22), (0.70, 0.16, 0.03)],
     (0.55, 0.12, 0.45, 0.0, 15, 42, 90)),
    ([(0.45, 0.05, 0.05), (0.10, 0.00, 0.34), (-0.40, -0.04, 0.42), (-0.90, 0.0, 0.32)], (0.55, 0.12, 0.45, 0.0, 15, 42, 91)),
    ([(2.70, 0.40, 0.03), (2.35, 0.62, 0.20), (2.00, 0.80, 0.16), (1.75, 0.92, 0.0)], (0.5, 0.1, 0.32, 0.0, 15, 42, 85)),
    ([(1.10, 0.35, 0.04), (0.70, 0.55, 0.24), (0.25, 0.70, 0.26), (-0.20, 0.62, 0.20)], (0.5, 0.1, 0.32, 0.0, 15, 42, 92)),
    ([(3.10, -0.45, 0.04), (2.75, -0.62, 0.17), (2.45, -0.78, 0.12), (2.25, -0.88, 0.0)], (0.5, 0.1, 0.32, 0.0, 15, 42, 86)),
    ([(1.50, -0.42, 0.04), (1.05, -0.60, 0.22), (0.55, -0.72, 0.26), (0.00, -0.62, 0.22)], (0.5, 0.1, 0.32, 0.0, 15, 42, 93)),
    ([(1.90, 0.98, 0.03), (1.30, 1.05, 0.15), (0.60, 1.02, 0.22), (-0.10, 0.82, 0.20)], (0.45, 0.08, 0.25, 0.0, 15, 40, 87)),
    ([(1.60, -1.00, 0.03), (1.00, -1.04, 0.16), (0.30, -0.95, 0.22), (-0.30, -0.72, 0.18)], (0.45, 0.08, 0.25, 0.0, 15, 40, 88)),
]
ROOTS7 = [(18.30, 1.10, 0.90), (22.00, 0.10, 0.35), (20.70, 0.35, 0.35), (16.90, -1.30, 0.55), (13.60, 1.75, 0.55),
          (11.00, -0.25, 0.30), (13.30, -1.75, 0.50), (8.00, 0.95, 0.30), (0.0, 0.0, 0.9), (2.3, 0.1, 0.4)]
FRAGS7 = [(19.95, 1.25, 0.22, 0.05, -160), (17.10, 2.05, 0.18, 0.05, 170), (16.40, 0.95, 0.16, 0.04, -170),
          (15.30, 1.10, 0.20, 0.05, 175), (12.30, 2.75, 0.15, 0.04, -165), (15.30, -1.25, 0.14, 0.04, 170),
          (10.20, -0.05, 0.12, 0.035, -175), (5.90, 0.20, 0.14, 0.04, 178), (6.30, -0.30, 0.11, 0.03, -172),
          (21.20, 0.65, 0.15, 0.04, -168), (22.80, -0.45, 0.14, 0.04, 172), (14.10, 0.95, 0.13, 0.04, -170),
          (17.40, -0.70, 0.13, 0.04, 175)]
GAPS7 = [(18.40, 1.00, 0.50, 0.03, 172), (13.60, 1.80, 0.36, 0.022, 160), (0.9, 0.06, 0.40, 0.03, 178),
         (2.2, -0.02, 0.30, 0.025, 176), (16.80, -1.35, 0.30, 0.02, 170)]


GROWTH_W = 1.35


def install_network():
    # v8 in-game check 1: the flank growth read too sparse -> 1.35x wider bodies of ice
    P2.GROWTHS[:] = [([(a, b, w * GROWTH_W) for a, b, w in path], k) for path, k in GROWTHS7]
    P2.ROOTS[:] = ROOTS7
    P2.FRAGS[:] = FRAGS7
    P2.GAPS[:] = GAPS7
    P2._GRID = P2._build_network()
    for p in P2._POLYS:              # one coherent periwinkle-to-cyan body per growth, brighter lit facets
        h = P2._h(p.pid, 21, 401)
        if p.kind == 'core':
            p.lit = mix((122, 154, 216), (150, 214, 236), 0.25 + 0.3 * h)
            p.shade = mix((104, 128, 204), (84, 116, 196), 0.3 + 0.4 * h)
            if p.rootp > 0.25:
                p.shade = mix(p.shade, (66, 78, 168), 0.65 * p.rootp)
                p.lit = mix(p.lit, (98, 140, 212), 0.5 * p.rootp)
        elif p.kind == 'shard':
            p.lit = mix(p.lit, (170, 226, 242), 0.3)
            p.shade = mix(p.shade, (110, 140, 208), 0.45)
        elif p.kind == 'inner':
            p.lit = [(236, 248, 255), (170, 226, 242), (236, 248, 255), (122, 206, 226), (90, 110, 190)][p.pid % 5]
            p.shade = p.lit
    P2._V6D = True


install_network()


def v_of(s, th):
    d = (th + math.pi) % (2 * math.pi) - math.pi
    return d * A.radius(max(s, 0.0))


# soft lavender contour strokes (the illustration's restrained linework): (s0, v0, s1, v1, width)
STROKES = [(19.4, 1.55, 18.2, 1.85, 0.045), (16.9, 1.95, 15.4, 2.02, 0.04), (11.5, 1.75, 10.1, 1.70, 0.035)]


def _strokes(s, v):
    k = 0.0
    for s0, v0, s1, v1, w in STROKES:
        dx, dy = s1 - s0, v1 - v0
        L2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, ((s - s0) * dx + (v - v0) * dy) / L2))
        # a gentle bow in the stroke
        px, py = s0 + dx * t, v0 + dy * t + 0.06 * math.sin(math.pi * t)
        dd = math.hypot(s - px, v - py)
        ww = w * math.sin(math.pi * min(1.0, max(0.0, t))) ** 0.6
        if ww > 0:
            k = max(k, smoothstep(ww, ww * 0.25, dd))
    return k


def _dashes(s, v):
    """The reference's short contour dashes: sparse, along the body, mostly on
    the flanks, never a pattern."""
    cs, cv = 0.55, 0.32
    i, j = math.floor(s / cs), math.floor(v / cv)
    k = 0.0
    for di in (0, 1):
        for dj in (0, 1):
            a, b = i + di - 1, j + dj - 1
            if _h(a * 7 + 3, b * 13 + 5, 913) < 0.72:
                continue
            ps = (a + _h(a, b, 914)) * cs
            pv = (b + _h(a, b, 915)) * cv
            if abs(pv) < 0.35:
                continue
            ln = 0.18 + 0.2 * _h(a, b, 916)
            ang = 0.25 * (_h(a, b, 917) - 0.5)
            ds, dv = s - ps, v - pv
            along = ds * math.cos(ang) + dv * math.sin(ang)
            across = -ds * math.sin(ang) + dv * math.cos(ang)
            if abs(along) < ln:
                w = 0.016 * (1 - (along / ln) ** 2)
                k = max(k, smoothstep(w, w * 0.3, abs(across)))
    return k


def body7(s, th, n, ice=True):
    """THE body artwork: pearlescent ivory, pink-lavender flanks, cool
    lavender low, a pale bounce underneath; regional differences along the
    body; ice growth with its reflected cyan."""
    k = 1.3 * dot(n, KEY) - 0.32
    # localized anatomy: the light line wanders along the body; the neck is
    # cooler, the torso warmer, the tail pinker
    k += 0.12 * (vnoise(s * 0.36 + 3.1, 0.7, 61) - 0.5) * (1 - 0.6 * abs(k))
    k += 0.09 * (P2.pnoise(P2.fbm, max(s, 0.0), th, 0.22, 0.12, 13) - 0.5) * (1 - abs(k))
    c = ramp(BODY7, k)
    q1 = P2.pnoise(P2.fbm, max(s, 0.0), th, 0.30, 0.42, 11)
    q2 = P2.pnoise(P2.fbm, max(s, 0.0), th, 0.24, 0.34, 12)
    q3 = P2.pnoise(P2.fbm, max(s, 0.0), th, 0.14, 0.26, 14)
    up = max(0.0, k)
    region_warm = smoothstep(21.5, 17.0, s) * smoothstep(3.0, 9.0, s)       # torso and posterior
    region_cool = smoothstep(19.0, 23.0, s)                                   # neck
    tail = smoothstep(7.0, 2.0, s)
    # pearlescent drift: broad pink and cyan casts on the lit body
    c = mix(c, PEARL_PINK, smoothstep(0.45, 0.8, q1) * (0.32 + 0.25 * region_warm + 0.3 * tail) * smoothstep(-0.2, 0.4, k) * (1 - smoothstep(0.8, 1.0, k)))
    c = mix(c, PEARL_CYAN, smoothstep(0.55, 0.85, q2) * (0.22 + 0.25 * region_cool) * smoothstep(0.0, 0.6, up))
    # deeper lavender recesses on curved stretches of the flank
    c = mix(c, (170, 160, 210), smoothstep(0.5, 0.8, q3) * 0.42 * smoothstep(-0.25, 0.1, k) * (1 - smoothstep(0.35, 0.7, k)))
    c = mix(c, (138, 142, 196), smoothstep(0.55, 0.85, q3) * 0.30 * smoothstep(-0.2, -0.75, k))
    if not ice:
        return c
    v = v_of(s, th)
    if s > 0:
        c = mix(c, LAV_LINE, 0.34 * _strokes(s, v) * (1 - smoothstep(0.7, 1.0, k)))
        c = mix(c, LAV_LINE, _dashes(s, v) * 0.32 * (1 - smoothstep(0.75, 1.0, k)))
    sd, p, ei, inner, isd = P2.network(s, v)
    if sd > 0:
        rp = P2._rootprox(s, v * 0.85)
        reach = 0.04 + 0.12 * smoothstep(0.45, 0.85, vnoise(s * 1.6 + 2.0, v * 1.6 + 9.0, 47)) + 0.5 * rp
        if sd < reach:
            f = 1 - sd / reach
            c = mix(c, REFLECT, f * f * (0.38 + 0.2 * rp))
        # a soft shadow under the big growths (the crystals stand above here)
        c = mix(c, (156, 150, 204), smoothstep(0.0, 0.7, rp) * 0.22 * smoothstep(0.2, -0.4, k + 0.3))
        if P2.edge_style(p, ei) == 'pale' and sd < 0.03:
            c = mix(c, (176, 214, 240), (1 - sd / 0.03) * 0.5)
        return c
    ice_c = P2.ice_colour(s, v, sd, p, ei, k, inner, isd)
    cov = smoothstep(0.012, -0.012, sd) if P2.edge_style(p, ei) == 'pale' else smoothstep(0.005, -0.005, sd)
    return mix(c, ice_c, cov)


def _body_shader(ctx):
    s, th = (ctx['a'] or (0.0, 0.0))[:2]
    return body7(s, th, ctx['n'])


# ------------------------------------------------------------------ crystals (section 17)
def ice7(ctx):
    fn = ctx['fn']
    t, u, f = (ctx['a'] or (0.5, 0.5, 0.0))[:3]
    fid = int(round(f))
    seed = fid // 16
    kind, tipglow, rootdeep, sides = G.XT.get(seed, ('horn', 0.6, 0.3, 6))
    d = dot(fn, KEY) + 0.36 * (_h(fid, 0, 116) - 0.5)
    lit = d > 0.05
    c = ramp(X_RAMP, d)
    # broad luminous regions vs deeper internal shadow (per facet, low frequency)
    w1 = vnoise(t * 2.4 + fid * 0.37, u * 1.7 + seed * 0.11, 501)
    w2 = vnoise(t * 3.6 + fid * 0.21, u * 2.6, 502)
    if lit:
        c = mix(c, X_CLOUD, smoothstep(0.5, 0.82, w1) * 0.5)               # milky, cloudy ice
        c = mix(c, X_TURQ, smoothstep(0.62, 0.9, w2) * 0.3 * (_h(seed, 1, 503) > 0.45))
    else:
        c = mix(c, (50, 92, 204), smoothstep(0.45, 0.8, w1) * 0.35)          # cerulean depth
        c = mix(c, (124, 190, 226), smoothstep(0.7, 0.92, w2) * 0.3)         # light caught inside a shaded facet
    # an elongated inner ice layer on some facets (not every crystal, not parallel stripes)
    if _h(fid, 0, 504) > 0.45:
        kb = P2._band(t, u, fid, 0, 0.12, 0.34)
        c = mix(c, X_WHITE if lit else (150, 214, 238), kb * (0.55 if lit else 0.32) * smoothstep(0.08, 0.3, t))
    # a crisp internal plane near the surface on a few lit facets
    if lit and _h(fid, 0, 505) > 0.62:
        kb = smoothstep(0.4, 0.8, P2._band(t, u, fid, 1, 0.03, 0.12))
        c = mix(c, X_WHITE, kb * 0.8 * smoothstep(0.1, 0.25, t))
    # a fracture on some facets
    if _h(fid, 0, 506) > 0.72:
        ta, tb = 0.2 + 0.3 * _h(fid, 1, 506), 0.55 + 0.35 * _h(fid, 2, 506)
        ua, ub = _h(fid, 3, 506), _h(fid, 4, 506)
        if ta < t < tb:
            uf = ua + (ub - ua) * (t - ta) / (tb - ta)
            c = mix(c, X_WHITE if lit else X_DEEP, smoothstep(0.02, 0.005, abs(u - uf)) * 0.45)
    # the root: deeper blue continuing the ground patch
    c = mix(c, X_DEEP, (1 - smoothstep(-0.05, rootdeep, t)) * 0.55)
    # the tip: paler and luminous on most crystals
    c = mix(c, mix((190, 238, 248), X_WHITE, 0.5), smoothstep(0.7, 1.0, t) * 0.5 * tipglow)
    # some edges only: a fine lighter or darker division (no uniform outline)
    k_f = fid - seed * 16
    for side_u, vert in ((u, k_f), (1 - u, (k_f + 1) % max(1, sides))):
        if side_u < 0.07:
            q = _h(seed, vert, 117)
            if q > 0.55:
                c = mix(c, (200, 240, 250), smoothstep(0.06, 0.0, side_u) * 0.5)
            elif q < 0.2:
                c = mix(c, (44, 84, 196), smoothstep(0.05, 0.0, side_u) * 0.45)
    return c


# ------------------------------------------------------------------ head, jaw, eye (v8 facial artwork)
SOCKET = (178, 178, 220)        # cool lavender-periwinkle round the eye (restrained)
LID = (72, 80, 150)             # the upper lid line
MOUTH_DEEP = (30, 34, 82)
PALATE = (76, 82, 150)
PALATE_V = (104, 92, 164)       # muted violet
GUM = (132, 132, 194)
LIPC = (132, 136, 196)          # the mouth line (a thin crease, not a band)
NOSE_IN = (84, 92, 160)
HEAD_ROOTS = []


def _eye_terms(c, p):
    x = p[0]
    sg = 1 if x > 0 else -1
    u, v, w = G.eye_local(p, sg)
    r = G.almond_r(u, v)
    if r > 3.2:
        return c
    # soft cool shading in the socket, deeper under the brow, fading into the cheek
    c = mix(c, SOCKET, 0.42 * smoothstep(2.1, 1.05, r) * (1.0 if v > -0.2 else 0.55))
    # the upper lid: one fine, firm line that follows the opening; the lower: a soft edge
    if v > -0.25:
        c = mix(c, LID, smoothstep(1.13, 1.03, r) * smoothstep(0.96, 1.01, r) * 0.9)
    else:
        c = mix(c, (150, 154, 206), smoothstep(1.12, 1.0, r) * smoothstep(0.97, 1.0, r) * 0.45)
    # the rear corner continues back into the skull as a fading crease
    if u < -0.92 and abs(v - 0.08 * (u + 0.92)) < 0.2:
        fade = 1 - smoothstep(-0.92, -1.9, u)
        c = mix(c, LAV_LINE, smoothstep(0.05 * fade + 0.01, 0.005, abs(v - 0.08 * (u + 0.92))) * 0.35 * fade)
    # the brow shelf above: a soft shadow band, then light on the brow itself
    c = mix(c, (168, 170, 214), smoothstep(0.5, 0.0, abs(v - 1.45)) * smoothstep(1.5, 0.5, abs(u)) * 0.35)
    # audit: the brow ridge as ONE drawn arc over the eye (owner's d1), rising toward the rear,
    # tapering at both ends, with the lit brow just above it
    if -1.55 < u < 1.25:
        vb = 1.42 + 0.32 * (1 - ((u + 0.15) / 1.4) ** 2) + 0.10 * max(0.0, -u)
        taper = smoothstep(-1.55, -1.0, u) * smoothstep(1.25, 0.65, u)
        bw = 0.11 * taper + 0.02
        c = mix(c, (138, 132, 196), smoothstep(bw, bw * 0.35, abs(v - vb)) * 0.8 * taper)
        c = mix(c, (252, 251, 247), smoothstep(0.32, 0.0, v - vb - 0.12) * (v > vb + bw * 0.5) * 0.35 * taper)
    return c


def _irregular(p, q, r, seed):
    """Distance ratio to a root centre with a ragged, angular boundary."""
    d = math.dist(p, q)
    a = math.atan2(p[1] - q[1], p[2] - q[2]) + 1.7 * p[0]
    wob = 0.75 + 0.5 * P2._pl(a * 1.9 + seed, seed, 0.7, 77) * 0.5 + 0.25 * P2._pl(a * 4.3, seed + 3, 0.5, 78)
    return d / (r * wob)


def _root_tint(c, p):
    for i, (q, r) in enumerate(HEAD_ROOTS):
        if r <= 0:
            continue
        f = _irregular(p, q, r, i * 7 + 3)
        if f < 1.0:
            g = 1 - f
            c = mix(c, REFLECT, smoothstep(0.0, 0.35, g) * 0.5)
            c = mix(c, (112, 148, 210), smoothstep(0.3, 0.7, g) * 0.65)
            c = mix(c, (80, 102, 182), smoothstep(0.65, 0.95, g) * 0.6)
    return c


def head_skin(z, th, n, p):
    x, y, _ = p
    c = body7(L_BODY + min(z, 0.6), th, n, ice=False)
    half, _r = G.head_poly(z)
    yT, yB, yO, yC = half[0][1], half[2][1], half[3][1], half[5][1]
    ax = abs(x)
    # the nasal bridge and forehead catch the light; the muzzle's side planes are cooler
    c = mix(c, (250, 249, 244), smoothstep(0.06, 0.0, abs(y - yT)) * smoothstep(0.25, 0.0, ax) * 0.4 * smoothstep(1.3, 1.9, z))
    c = mix(c, (186, 190, 224), smoothstep(yB, yC, y) * smoothstep(1.4, 2.0, z) * 0.18 * (n[1] < 0.35))
    # a soft contour under the cheekbone
    if 0.4 < z < 1.9 and y < yC:
        c = mix(c, (168, 172, 216), smoothstep(yC, yC - 0.18, y) * smoothstep(0.6, 0.9, abs(n[0])) * 0.3)
    if 0.6 < z < 1.9:
        c = _eye_terms(c, p)
    # nostrils: cool depth in the slit, a soft lavender rim
    for sg in (1, -1):
        a, b, r = G.NOSTRIL
        dd = G.cap_sd(p, (sg * a[0], a[1], a[2]), (sg * b[0], b[1], b[2]), r)
        c = mix(c, NOSE_IN, smoothstep(0.03, 0.0, dd) * 0.85)          # audit: readable nostril slits
        c = mix(c, (156, 150, 204), smoothstep(0.075, 0.03, dd) * 0.45)
    # the mouth line: a thin cool crease, a faint shadow above it
    if z > G.MOUTH_Z0 - 0.1:
        dy = y - G.lip(min(z, 2.75))
        c = mix(c, LIPC, smoothstep(0.035, 0.0, dy) * 0.75 * smoothstep(G.MOUTH_Z0 - 0.1, G.MOUTH_Z0 + 0.05, z))
        c = mix(c, (190, 192, 226), smoothstep(0.14, 0.03, dy) * 0.25 * smoothstep(G.MOUTH_Z0, G.MOUTH_Z0 + 0.3, z))
    # restrained painted contour accents: behind the eye up toward the crown
    for (z0, y0, z1, y1, w) in ((0.82, 0.52, 0.30, 0.70, 0.022), (0.55, -0.08, 0.05, 0.02, 0.018)):
        dz, dy_ = z1 - z0, y1 - y0
        t = max(0.0, min(1.0, ((z - z0) * dz + (y - y0) * dy_) / (dz * dz + dy_ * dy_)))
        dd = math.hypot(z - (z0 + dz * t), y - (y0 + dy_ * t))
        ww = w * math.sin(math.pi * t) ** 0.7
        if ww > 0 and ax > 0.45:
            c = mix(c, LAV_LINE, smoothstep(ww, ww * 0.3, dd) * 0.35)
    return _root_tint(c, p)


def _in_mouth_up(x, y, z, n):
    return z > G.MOUTH_Z0 - 0.04 and y < G.lip(min(z, 2.75)) + G.vault(x, z) + 0.006 and n[1] < -0.2


def _palate(z, x, n):
    w = max(0.12, G.lip_half_width(min(z, 2.6)))
    edge = min(1.0, abs(x) / w)
    c = mix(MOUTH_DEEP, PALATE, smoothstep(0.8, 1.9, z))
    c = mix(c, PALATE_V, smoothstep(0.1, 0.0, edge) * 0.0 + (1 - smoothstep(0.0, 0.45, edge)) * 0.3 * smoothstep(1.0, 1.6, z))
    rug = max(0.0, math.cos(z * 2 * math.pi / 0.22)) * (1 - smoothstep(0.2, 0.7, edge)) * smoothstep(1.0, 1.4, z) * (1 - smoothstep(2.1, 2.4, z))
    c = mix(c, (122, 124, 188), rug * 0.35)
    c = mix(c, GUM, smoothstep(0.62, 0.92, edge) * 0.7)
    c = mix(c, LIPC, smoothstep(0.94, 1.0, edge) * 0.6)
    return c


HS = 1.3                 # as v7: 1.0 at the neck join rising to 1.3 over the cranium


def kz(z):
    return 1.0 + (HS - 1.0) * smoothstep(-0.42, 0.30, z)


def head_scale(p):
    k = kz(p[2])
    return (p[0] * k, p[1] * k, p[2] * k)


def head_unscale(p):
    zp = p[2]
    z = zp / HS
    for _ in range(12):
        f = z * kz(z) - zp
        e = 1e-4
        df = ((z + e) * kz(z + e) - (z - e) * kz(z - e)) / (2 * e)
        z -= f / df
    k = kz(z)
    return (p[0] / k, p[1] / k, z)


def _head_shader(ctx):
    n = ctx['n']
    p = head_unscale(ctx['p'])
    x, y, z = p
    if _in_mouth_up(x, y, z, n):
        return _palate(z, x, n)
    if 0.35 < z < G.MOUTH_Z0 + 0.12 and y < G.lip(G.MOUTH_Z0) + 0.03 and abs(x) < 0.62 and n[2] > 0.25:
        return mix(MOUTH_DEEP, (52, 54, 112), smoothstep(0.45, 0.8, z) * 0.5)   # the throat
    z_, th = (ctx['a'] or (0.0, 0.0))[:2]
    return head_skin(z, th, n, p)


def _jaw_shader(ctx):
    p, n = ctx['p'], ctx['n']
    # p is in the scaled HINGE frame; the jaw lies (almost) wholly in the uniform part
    x, y, z = add(mul(p, 1.0 / HS), G.HINGE)
    top = G.lip(min(max(z, G.MOUTH_Z0), 2.75))
    if y > top - G.trough(x, z) - 0.03 and n[1] > 0.3 and z > G.MOUTH_Z0 - 0.1:
        w = max(0.12, G.lip_half_width(min(max(z, G.MOUTH_Z0), 2.6)))
        edge = min(1.0, abs(x) / w)
        c = mix(MOUTH_DEEP, (70, 74, 146), smoothstep(0.8, 1.8, z))
        # a tongue: a slightly lighter violet ridge down the middle, never white
        tongue = (1 - smoothstep(0.18, 0.42, edge)) * smoothstep(0.9, 1.3, z) * (1 - smoothstep(1.9, 2.3, z))
        c = mix(c, (112, 98, 170), tongue * 0.5)
        c = mix(c, (60, 62, 128), smoothstep(0.02, 0.0, abs(edge - 0.08)) * tongue * 0.4)
        c = mix(c, GUM, smoothstep(0.6, 0.9, edge) * 0.7)
        c = mix(c, LIPC, smoothstep(0.93, 1.0, edge) * 0.6)
        return c
    th = math.atan2(x, y - G.axis_y(z))
    c = body7(L_BODY + min(z, 0.6), th, n, ice=False)
    # the lip edge, then a soft shadow just below it on the jaw's side
    c = mix(c, LIPC, smoothstep(0.03, 0.0, top - y) * 0.7 * smoothstep(G.MOUTH_Z0 - 0.1, G.MOUTH_Z0 + 0.1, z))
    c = mix(c, (176, 180, 220), smoothstep(0.16, 0.03, top - y) * 0.3)
    # the underside of the jaw: a cool contour along the jaw line
    c = mix(c, (160, 166, 212), smoothstep(-0.2, -0.75, n[1]) * smoothstep(0.3, 0.9, abs(n[0]) + 0.3) * 0.25)
    return c


def _eye_shader(ctx):
    u, v = (ctx['a'] or (0.0, 0.0))[:2]
    return eye9(u, v)


def eye9(u, v):
    """v9: a luminous pale periwinkle iris with a soft round pupil, radial
    fibres in two cool hues, a darker limbal ring, a lid shadow, one bright
    reflection and a small secondary one. Calm and intelligent, not a slit."""
    r = G.almond_r(u, v)
    rr = math.hypot(u / 0.82, v)
    ang = math.atan2(v, u)
    c = mix((232, 244, 255), (176, 200, 246), smoothstep(0.30, 0.55, rr))       # pale core ring
    c = mix(c, (132, 150, 230), smoothstep(0.50, 0.78, rr))                     # periwinkle
    c = mix(c, (96, 106, 196), smoothstep(0.74, 0.92, rr))
    c = mix(c, (56, 58, 140), smoothstep(0.90, 1.0, r))                         # the limbal ring
    fib = 0.5 + 0.5 * math.sin(ang * 17 + 3.0 * math.sin(ang * 5 + 1.3))
    c = mix(c, (196, 228, 252), fib * 0.22 * smoothstep(0.32, 0.5, rr) * (1 - smoothstep(0.72, 0.86, rr)))
    c = mix(c, (150, 132, 222), (1 - fib) * 0.16 * smoothstep(0.45, 0.6, rr) * (1 - smoothstep(0.8, 0.9, rr)))   # violet fibres
    pr = math.hypot((u - 0.02) / 0.30, v / 0.36)
    c = mix(c, (30, 34, 92), smoothstep(1.0, 0.72, pr) * 0.92)                  # the pupil, soft and round
    c = mix(c, (74, 86, 172), smoothstep(1.35, 1.0, pr) * 0.35 * (pr > 0.95))
    c = mix(c, (60, 64, 140), smoothstep(0.35, 0.95, v) * 0.38)                 # the upper lid's shadow
    c = mix(c, (40, 44, 112), smoothstep(0.96, 1.03, r) * (1 - smoothstep(1.06, 1.12, r)))
    c = mix(c, SOCKET, smoothstep(1.08, 1.16, r))
    h1 = ((u - 0.30) / 0.16) ** 2 + ((v - 0.34) / 0.19) ** 2
    c = mix(c, (250, 253, 255), smoothstep(1.0, 0.5, h1) * 0.97)
    h2 = ((u + 0.30) / 0.08) ** 2 + ((v + 0.28) / 0.08) ** 2
    c = mix(c, (220, 240, 252), smoothstep(1.0, 0.5, h2) * 0.6)
    return c


def _eye_shader_v8(ctx):
    u, v = (ctx['a'] or (0.0, 0.0))[:2]
    r = G.almond_r(u, v)
    rr = math.hypot(u, v / 0.9)
    # luminous pale core -> glacier blue -> deep periwinkle at the rim
    c = mix((206, 236, 252), (120, 178, 232), smoothstep(0.12, 0.55, rr))
    c = mix(c, (88, 120, 206), smoothstep(0.5, 0.82, rr))
    c = mix(c, (64, 72, 164), smoothstep(0.8, 0.98, r))
    c = mix(c, (40, 44, 112), smoothstep(0.96, 1.03, r) * (1 - smoothstep(1.06, 1.12, r)))
    c = mix(c, SOCKET, smoothstep(1.08, 1.16, r))
    ang = math.atan2(v, u)
    fib = 0.5 + 0.5 * math.sin(ang * 13 + 2.5 * math.sin(ang * 4))
    c = mix(c, (168, 214, 246), fib * 0.14 * smoothstep(0.25, 0.5, rr) * (1 - smoothstep(0.7, 0.85, rr)))
    # a soft vertical pupil
    pr = math.hypot((u - 0.04) / 0.13, v / 0.66)
    c = mix(c, (24, 30, 82), smoothstep(1.06, 0.82, pr) * 0.95)
    c = mix(c, (70, 92, 170), smoothstep(1.5, 1.05, pr) * 0.25 * (pr > 1.0))
    # the lid shades the top of the eye
    c = mix(c, (52, 58, 128), smoothstep(0.3, 0.95, v) * 0.4)
    # highlights: one main, one small reflection
    h1 = ((u - 0.34) / 0.14) ** 2 + ((v - 0.30) / 0.17) ** 2
    c = mix(c, (246, 251, 255), smoothstep(1.0, 0.55, h1) * 0.95)
    h2 = ((u + 0.34) / 0.07) ** 2 + ((v + 0.30) / 0.07) ** 2
    c = mix(c, (214, 238, 252), smoothstep(1.0, 0.5, h2) * 0.6)
    return c


def _ear_shader(ctx):
    """Lateral cranial fins: an ivory root turning into glacial crystal."""
    t, u = (ctx['a'] or (0.5, 0.5))[:2]
    n = ctx['n']
    c = body7(L_BODY + 0.3, 0.6 + u * 2.0, n, ice=False)
    k = smoothstep(0.12, 0.45, t)
    ice = ramp(X_RAMP, dot(n, KEY) * 0.8 + 0.1)
    ice = mix(ice, X_CLOUD, smoothstep(0.5, 0.8, vnoise(t * 3, u * 4, 511)) * 0.35)
    ice = mix(ice, X_DEEP, (1 - smoothstep(0.2, 0.55, t)) * 0.35)
    c = mix(c, (150, 176, 226), smoothstep(0.0, 0.2, t) * 0.4)
    c = mix(c, ice, k)
    c = mix(c, X_WHITE, smoothstep(0.82, 1.0, t) * 0.45)
    return c


def _tooth_shader(ctx):
    n = ctx['fn']
    t = (ctx['a'] or (0.5,))[0]
    d = dot(n, KEY)
    c = ramp([(-1.0, (150, 176, 220)), (-0.2, (198, 222, 242)), (0.3, (230, 240, 250)), (1.0, (248, 251, 255))], d)
    return mix((124, 132, 196), c, smoothstep(0.0, 0.3, t))


def _web_shader(ctx):
    side, z = (ctx['a'] or (1.0, 1.0))[:2]
    if side > 0:
        # outside: the cheek's skin, a little cooler and folded where it stretches
        c = mix((214, 212, 236), (178, 178, 222), smoothstep(G.MOUTH_Z0, G.MOUTH_Z0 + 0.4, z) * 0.6)
        c = mix(c, (156, 150, 206), (0.5 + 0.5 * math.sin(z * 38.0)) * 0.18)
        return c
    # inside: the mouth's wall, dark at the back, lavender-blue toward the front
    c = mix(MOUTH_DEEP, (96, 98, 170), smoothstep(G.MOUTH_Z0, G.MOUTH_Z0 + 0.55, z))
    return mix(c, (122, 120, 190), (0.5 + 0.5 * math.sin(z * 30.0)) * 0.15)


def _tongue_shader(ctx):
    t, u = (ctx['a'] or (0.5, 0.5))[:2]
    n = ctx['n']
    d = dot(n, KEY)
    c = mix((74, 66, 138), (124, 108, 182), smoothstep(-0.3, 0.8, d))           # muted violet, never bright
    c = mix(c, (60, 54, 120), smoothstep(0.08, 0.0, abs(u - 0.5)) * 0.55)       # the groove
    c = mix(c, (142, 132, 200), smoothstep(0.7, 1.0, t) * 0.3)                  # a paler, icier tip
    c = mix(c, (52, 50, 108), (1 - smoothstep(0.0, 0.3, t)) * 0.5)             # darker toward the throat
    return c


def _lid_shader(ctx):
    u, v, mode = (ctx['a'] or (0.0, 0.0, 1.0))[:3]
    c = mix((226, 226, 240), (188, 188, 226), smoothstep(-0.2, 1.0, abs(v)) * 0.5)
    c = mix(c, SOCKET, smoothstep(0.6, 1.1, G.almond_r(u, v)) * 0.5)
    if mode < 1.5:
        # closed: the lash line across the middle, following the opening's curve
        vl = -0.06 + 0.10 * (1 - u * u)
        c = mix(c, LID, smoothstep(0.07, 0.015, abs(v - vl)) * 0.85)
    else:
        # half: the lowered lid's edge
        c = mix(c, LID, smoothstep(0.24, 0.08, v) * 0.9)
    return c


WEBM = SMat('v9_web', _web_shader, density=96, comp=False)
TONGUEM = SMat('v9_tongue', _tongue_shader, density=96, comp=False)
LIDM = SMat('v9_lid', _lid_shader, density=256, comp=False)
BODYM = SMat('v9_body', _body_shader, density=40, comp=False)
BODYM_HI = SMat('v9_body_hi', _body_shader, density=112, comp=False)
HEADM = SMat('v9_head', _head_shader, density=128, comp=False)
JAWM = SMat('v9_jaw', _jaw_shader, density=128, comp=False)
EYEM = SMat('v9_eye', _eye_shader, density=320, comp=False)
EARM = SMat('v9_fin', _ear_shader, density=112, comp=False)
TOOTHM = SMat('v9_tooth', _tooth_shader, density=128, comp=False)
ICEM = [SMat('v9_ice_a', ice7, density=96, comp=False), SMat('v9_ice_b', ice7, density=96, comp=False)]
ICEM_HI = SMat('v9_ice_hi', ice7, density=128, comp=False)          # the crown: seen close


# ------------------------------------------------------------------ the crown (v8)
def skull(z, th):
    return G.head_vertex(z, th)


# per side (x mirrored): (z, th, direction, L, W, T, kind, curve, twist, seed, asym)
# v9 (owner's V9 brief, part 5): the horns are GROWN crystals with broad roots
# sunk into the skull, rising up and back with a bend; each great horn has a
# root cluster (medium + small growths) and the rear skull carries a fan of
# long blades sweeping back along the neck (the reference's mane). Ear-position
# and cheek pieces are ivory-rooted crystalline fins (organ), not ears.
CROWN = [
    (-0.02, 0.44, (0.16, 0.84, -0.52), 2.85, 1.02, 0.66, 'horn', (0.05, -0.06, -0.50), 0.25, 701, 0.06),   # the great horns
    (0.14, 0.64, (0.50, 0.76, -0.40), 0.95, 0.40, 0.26, 'shard', (0.02, -0.02, -0.16), 0.15, 702, -0.10),  # root cluster: outward
    (-0.22, 0.30, (0.08, 0.66, -0.75), 1.15, 0.38, 0.24, 'spire', (0.0, 0.0, -0.20), 0.10, 703, 0.08),    # root cluster: behind
    (0.10, 0.24, (-0.12, 0.88, -0.45), 0.62, 0.30, 0.20, 'shard', (0.0, 0.0, -0.10), 0.0, 704, -0.15),    # root cluster: inner, small
    (0.30, 0.90, (0.64, 0.62, -0.46), 1.45, 0.52, 0.32, 'horn', (0.04, -0.06, -0.30), 0.15, 741, 0.10),   # secondary horn, outward
    (-0.32, 1.10, (0.56, 0.32, -0.76), 2.05, 0.44, 0.20, 'blade', (0.02, 0.02, -0.22), 0.20, 721, 0.10),  # the rear fan: long blades
    (-0.42, 1.42, (0.62, 0.04, -0.78), 1.75, 0.40, 0.18, 'blade', (0.02, 0.03, -0.18), -0.15, 722, -0.06),
    (-0.24, 1.72, (0.66, -0.22, -0.72), 1.30, 0.34, 0.16, 'blade', (0.02, 0.05, -0.12), 0.10, 723, 0.08),
    (-0.48, 0.30, (0.20, 0.45, -0.87), 1.50, 0.36, 0.24, 'blade', (0.0, 0.05, -0.18), 0.15, 731, -0.08),   # nape, toward the neck
]
CENTRE_CROWN = [(-0.52, 0.0, (0.0, 0.50, -0.87), 1.20, 0.34, 0.22, 'spire', (0.0, 0.0, -0.2), 0.3, 761)]
# organ fins: (z, th, dir, L, W, T, curve, concave)
EARFIN = (0.42, 0.80, (0.34, 0.86, -0.38), 1.15, 0.62, 0.12, (0.04, -0.02, -0.26), 0.40)
FIN = (0.52, 1.92, (0.78, -0.10, -0.62), 1.30, 0.62, 0.12, (0.05, 0.10, -0.24), 0.35)
FIN_XT = [(0.38, 1.98, (0.70, -0.30, -0.65), 0.85, 0.26, 0.14, 'blade', (0.0, 0.05, -0.12), 781),
          (0.62, 2.10, (0.72, -0.42, -0.55), 0.60, 0.22, 0.12, 'shard', (0.0, 0.03, -0.08), 782)]


def crown(m):
    HEAD_ROOTS.clear()
    for sg in (1, -1):
        for z, th, d, L, W, T, kind, curve, tw, seed, asym in CROWN:
            p, n = skull(z, sg * th)
            L2 = L * (1 + asym * sg)
            dd = (sg * d[0], d[1], d[2])
            cv = (sg * curve[0], curve[1], curve[2])
            G.xtal(m, ICEM_HI, p, dd, L2, W, T, kind, seed + (0 if sg > 0 else 5), curve=cv, hint=n,
                   sides=7 if kind == 'horn' else (6 if kind == 'blade' else 5), twist=sg * tw, tipglow=0.85, rootdeep=0.24)
            HEAD_ROOTS.append((p, W * 1.35))
        for z, th, d, L, W, T, curve, cc in (EARFIN, FIN):
            p, n = skull(z, sg * th)
            G.organ(m, EARM, p, (sg * d[0], d[1], d[2]), L, W, T, (sg * curve[0], curve[1], curve[2]), (0.0, 0.0, 1.0),
                    n_t=10, n_s=12, concave=cc, sink=0.22, tag='fin')
            HEAD_ROOTS.append((p, 0.40))
        for z, th, d, L, W, T, kind, curve, seed in FIN_XT:
            p, n = skull(z, sg * th)
            G.xtal(m, ICEM_HI, p, (sg * d[0], d[1], d[2]), L, W, T, kind, seed + (0 if sg > 0 else 5),
                   curve=(sg * curve[0], curve[1], curve[2]), hint=n, sides=5, twist=0.1 * sg, tipglow=0.85, rootdeep=0.3)
    for z, th, d, L, W, T, kind, curve, tw, seed in CENTRE_CROWN:
        p, n = skull(z, th)
        G.xtal(m, ICEM_HI, p, d, L, W, T, kind, seed, curve=curve, hint=n, sides=6, twist=tw, tipglow=0.8, rootdeep=0.25)
        HEAD_ROOTS.append((p, W * 1.6))


# ------------------------------------------------------------------ teeth (varied, rooted in the gums)
# (z, length, radius, lean back). v8 face check 1: the teeth were specks (sink
# 0.5 halves a crystal's whole length) and the upper ones never left the gum.
# v9 (part 4.3): one primary fang per side above and below (interlocking: the
# lower fang closes just behind the upper), smaller varied teeth between,
# fewer of them, all curving back a little.
TEETH_U = [(2.00, 0.15, 0.058, 0.10), (1.84, 0.36, 0.092, 0.16), (1.62, 0.16, 0.056, 0.10), (1.44, 0.21, 0.062, 0.14),
           (1.24, 0.13, 0.050, 0.10), (1.05, 0.15, 0.050, 0.12)]
TEETH_L = [(1.94, 0.13, 0.054, -0.06), (1.72, 0.31, 0.084, -0.14), (1.52, 0.14, 0.052, -0.06), (1.33, 0.18, 0.058, -0.10),
           (1.13, 0.12, 0.046, -0.06)]


def teeth(head, jaw):
    for sg in (1, -1):
        for i, (z, L, r, lean) in enumerate(TEETH_U):
            w = G.lip_half_width(z)
            x = sg * (w - 0.13)
            y = G.lip(z) + 0.035
            G.xtal(head, TOOTHM, (x, y, z), (-sg * 0.24, -1.0, -lean), L + 0.035, 2 * r, 1.5 * r, 'tooth',
                   800 + i + (0 if sg > 0 else 20), curve=(0.0, 0.0, -0.10 * L / 0.3), hint=(0, 0, 1), sides=6)
        for i, (z, L, r, lean) in enumerate(TEETH_L):
            w = G.lip_half_width(z)
            x = sg * (w - 0.15)
            y = G.lip(z) - G.trough(x, z) - 0.03
            base = sub((x, y, z), G.HINGE)
            G.xtal(jaw, TOOTHM, base, (-sg * 0.22, 1.0, -lean), L + 0.03, 2 * r, 1.5 * r, 'tooth',
                   840 + i + (0 if sg > 0 else 20), curve=(0.0, 0.0, -0.08 * L / 0.3), hint=(0, 0, 1), sides=6)


# ------------------------------------------------------------------ body formations (Stage H)
# (s, v, items): item = (ds, dv, up, back, side, L, W, T, kind, curl, twist)
# v8 placement plan (owner's diagram: growth wrapping across the body, not a
# dorsal row): the crown first; the neck a low swept-back continuation; ONE
# primary formation on the right forward flank; a secondary on the left;
# a descending lateral band mid-body; restrained posterior; the tail end.
# v9: the reference's mane, a dense run of asymmetric growths swept back over
# the neck and shoulders, some wrapping down the sides (not a dinosaur row)
NECK_CREST = [
    (23.45, 0.05, 0.50, 1.1, 0.10, 1.05, 0.30, 0.18, 'spire', 0.25, 0.2),
    (23.00, -0.30, 0.40, 1.0, -0.60, 0.85, 0.32, 0.15, 'blade', 0.2, -0.3),
    (22.55, 0.25, 0.55, 1.1, 0.40, 1.45, 0.40, 0.24, 'horn', 0.35, 0.2),
    (22.05, -0.10, 0.60, 1.2, -0.15, 1.65, 0.42, 0.24, 'horn', 0.35, -0.2),
    (21.70, 0.55, 0.35, 0.9, 0.85, 0.95, 0.32, 0.16, 'blade', 0.15, 0.1),
    (21.30, 0.20, 0.60, 1.1, 0.25, 1.80, 0.46, 0.26, 'horn', 0.4, 0.15),
    (20.85, -0.55, 0.40, 1.0, -0.80, 1.10, 0.34, 0.18, 'blade', 0.2, -0.2),
    (20.45, 0.35, 0.55, 1.0, 0.45, 1.50, 0.40, 0.22, 'spire', 0.3, 0.0),
    (20.05, 0.85, 0.30, 0.9, 0.95, 0.90, 0.30, 0.15, 'shard', 0.1, 0.1),
    (19.70, -0.20, 0.55, 1.1, -0.30, 1.25, 0.36, 0.20, 'horn', 0.3, -0.1),
    (19.30, -0.95, 0.25, 0.8, -1.00, 0.70, 0.28, 0.13, 'shard', 0.1, 0.0),
]
FORMATIONS = [
    (18.30, 1.05, [                         # PRIMARY: right forward flank
        (0.0, 0.0, 0.75, 0.65, 0.15, 2.60, 0.72, 0.46, 'horn', 0.35, 0.25),
        (0.45, 0.30, 0.55, 0.45, 0.65, 1.70, 0.52, 0.26, 'blade', 0.2, -0.3),
        (-0.55, -0.15, 0.80, 0.90, -0.20, 1.90, 0.38, 0.28, 'spire', 0.3, 0.1),
        (0.20, 0.65, 0.35, 0.50, 0.90, 1.30, 0.46, 0.24, 'shard', 0.1, 0.0),
        (-0.35, 0.95, 0.25, 0.80, 0.90, 1.10, 0.42, 0.18, 'blade', 0.15, 0.2),
        (0.75, 0.05, 0.70, 0.30, 0.10, 0.80, 0.24, 0.17, 'spire', 0.15, 0.0),
        (-1.00, 0.40, 0.50, 1.00, 0.30, 0.70, 0.30, 0.20, 'shard', 0.1, 0.0),
        (0.30, 0.45, 1.0, 0.25, 0.40, 0.32, 0.70, 0.36, 'mound', 0.0, 0.0),
        (-0.40, 0.60, 1.0, 0.30, 0.50, 0.28, 0.62, 0.30, 'mound', 0.0, 0.0),
        (0.05, 1.45, 0.30, 0.70, 0.90, 0.70, 0.34, 0.16, 'shard', 0.1, 0.0),
    ], 400),
    (16.90, -1.30, [                        # secondary: left forward flank
        (0.0, 0.0, 0.60, 0.70, -0.60, 2.05, 0.54, 0.34, 'horn', 0.25, -0.2),
        (-0.30, -0.55, 0.30, 0.75, -0.95, 0.85, 0.36, 0.18, 'blade', 0.1, 0.1),
        (0.40, -0.30, 0.40, 0.60, -0.90, 1.10, 0.40, 0.20, 'blade', 0.1, 0.1),
        (-0.50, 0.20, 0.70, 0.80, -0.30, 0.90, 0.26, 0.18, 'spire', 0.15, 0.0),
        (0.10, -0.60, 0.25, 0.70, -1.00, 0.70, 0.34, 0.16, 'shard', 0.1, 0.0),
        (-0.20, -0.20, 1.0, 0.30, -0.40, 0.30, 0.56, 0.30, 'mound', 0.0, 0.0),
    ], 420),
    (13.60, 1.75, [                         # v9: the flank STAR: growths radiating from one root
        (0.00, 0.00, 0.70, 0.55, 0.45, 1.85, 0.50, 0.30, 'horn', 0.25, 0.2),
        (0.45, -0.25, 0.55, 0.20, 0.70, 1.35, 0.40, 0.22, 'blade', 0.15, 0.2),
        (-0.50, 0.30, 0.45, 1.00, 0.70, 1.45, 0.40, 0.22, 'blade', 0.2, -0.2),
        (0.30, 0.50, 0.30, -0.30, 1.00, 1.05, 0.34, 0.18, 'spire', 0.1, 0.0),
        (-0.35, -0.45, 0.55, 0.85, -0.20, 1.10, 0.32, 0.18, 'spire', 0.15, 0.1),
        (-1.00, 0.60, 0.20, 0.90, 0.90, 0.90, 0.30, 0.16, 'blade', 0.15, 0.1),
        (-1.40, 0.85, 0.20, 1.00, 0.80, 0.60, 0.20, 0.14, 'spire', 0.1, 0.0),
        (0.70, 0.20, 0.30, -0.60, 0.80, 0.70, 0.26, 0.14, 'shard', 0.1, 0.0),
        (0.10, 0.30, 1.0, 0.20, 0.40, 0.32, 0.62, 0.32, 'mound', 0.0, 0.0),
    ], 440),
    (11.10, -0.25, [
        (0.0, 0.0, 0.80, 1.00, -0.20, 0.95, 0.26, 0.18, 'spire', 0.2, 0.1),
        (0.35, 0.15, 0.55, 1.00, 0.40, 0.55, 0.22, 0.14, 'shard', 0.1, 0.0),
    ], 460),
    (13.30, -1.75, [                        # mid-body band, left, descending backward
        (0.40, 0.20, 0.55, 0.70, -0.60, 1.35, 0.42, 0.24, 'blade', 0.2, -0.2),
        (0.00, -0.10, 0.45, 0.75, -0.75, 1.05, 0.30, 0.22, 'spire', 0.15, 0.0),
        (-0.55, -0.35, 0.35, 0.60, -0.85, 0.85, 0.38, 0.22, 'shard', 0.1, 0.2),
        (-1.10, -0.60, 0.20, 0.90, -0.90, 0.75, 0.28, 0.16, 'blade', 0.15, -0.1),
        (0.10, -0.30, 1.0, 0.20, -0.40, 0.26, 0.48, 0.28, 'mound', 0.0, 0.0),
    ], 470),
    (8.00, 0.95, [
        (0.0, 0.0, 0.40, 1.00, 0.50, 0.80, 0.26, 0.13, 'blade', 0.1, 0.1),
        (0.40, -0.20, 0.60, 0.80, 0.40, 0.50, 0.20, 0.14, 'spire', 0.1, 0.0),
    ], 480),
    (6.60, -1.00, [(0.0, 0.0, 0.30, 0.90, -0.60, 0.60, 0.30, 0.12, 'shard', 0.1, 0.0)], 490),
]
TAIL_DORSAL = [
    (6.20, 0.30, 0.55, 1.0, 0.45, 0.85, 0.26, 0.15, 'spire', 0.15, 0.0),
    (5.60, -0.45, 0.40, 1.0, -0.75, 0.95, 0.28, 0.15, 'blade', 0.15, -0.1),
    (4.60, 0.10, 0.6, 1.0, 0.2, 0.80, 0.24, 0.14, 'spire', 0.15, 0.0),
    (4.10, 0.55, 0.35, 0.9, 0.95, 1.05, 0.28, 0.15, 'blade', 0.15, 0.1),
    (3.30, -0.20, 0.5, 1.0, -0.5, 0.95, 0.26, 0.14, 'blade', 0.1, 0.2),
    (2.90, -0.65, 0.30, 0.9, -1.0, 0.85, 0.24, 0.13, 'blade', 0.1, 0.0),
    (2.20, 0.35, 0.45, 1.0, 0.7, 1.00, 0.26, 0.15, 'spire', 0.15, 0.0),
    (1.70, 0.70, 0.30, 0.9, 1.0, 0.80, 0.22, 0.13, 'blade', 0.1, 0.0),
    (1.40, -0.45, 0.35, 0.9, -0.8, 0.80, 0.24, 0.12, 'blade', 0.1, 0.0),
    (0.90, 0.60, 0.40, 0.8, 0.9, 0.70, 0.20, 0.14, 'spire', 0.1, 0.0),
    (2.60, -0.60, 0.30, 0.9, -0.9, 0.55, 0.20, 0.12, 'shard', 0.1, 0.0),
]


FORM_UP = 0.30          # v8 offline check: flank crystals lay too flat (read as slivers)
FORM_W = 1.25


def _crystal_on_body(m, s, v, mid, item, seed):
    ds, dv, a, b, c, L, W, T, kind, curl, tw = item
    if kind != 'mound':
        a, W, T = a + FORM_UP, W * FORM_W, T * FORM_W
    ss = s + ds
    th = (v + dv) / A.radius(ss)
    p = A.surface(ss, th)
    p = (p[0], p[1], p[2] - mid)
    n = A.normal(ss, th)
    t = norm(sub(A.surface(ss + 0.05, th), A.surface(ss - 0.05, th)))
    side = norm(cross(t, n))
    d = norm(add(add(mul(n, a), mul(t, -b)), mul(side, c)))
    if kind != 'mound':
        d = norm(add(d, (0.0, 0.08, 0.0)))
    curve = add(mul(t, -curl), mul(n, -0.08 * curl))
    G.xtal(m, ICEM[seed % 2], p, d, L, W, T, kind, seed, curve=curve, hint=t,
           sides=6 if W > 0.35 else 5, twist=tw, tipglow=0.75 if kind != 'mound' else 0.15,
           rootdeep={'mound': 0.55}.get(kind, 0.28))


def _crystals(m, s0, s1, mid):
    seed = 300
    for it in NECK_CREST + TAIL_DORSAL:
        seed += 1
        if s0 <= it[0] < s1:
            _crystal_on_body(m, it[0], it[1], mid, (0.0, 0.0) + it[2:], seed)
    for s, v, items, sd in FORMATIONS:
        for i, it in enumerate(items):
            if s0 <= s + it[0] < s1:
                _crystal_on_body(m, s, v, mid, it, sd + i)


# ------------------------------------------------------------------ the tail (Stage G)
TIP_L = 1.35
TIP_LIFT = 0.80


def tail_tip(m, mid):
    """Continues the tail past s = 0: the same section shrinking to a point
    that lifts (the curved end of the reference), painted with the body's
    own (s, th) so the growth runs on without a seam."""
    ths = [2 * math.pi * k / A.COLS for k in range(A.COLS)]
    rows = 7
    rings, norms, attrs = [], [], []
    for r in range(rows + 1):
        t = r / rows
        sc = (1 - t) ** 0.85
        lift = TIP_LIFT * t * t
        s = -TIP_L * t
        ring, nr = [], []
        for th in ths:
            x, y = A.section(0.0, th)
            ring.append((x * sc, y * sc + lift, s - mid))
            nr.append(A.normal(0.0, th) if r == 0 else None)
        rings.append(ring)
        norms.append(nr)
        attrs.append(s)
    # normals of the later rings from the geometry
    for r in range(1, rows + 1):
        for k in range(A.COLS):
            a = rings[r][(k + 1) % A.COLS]
            b = rings[r][k - 1]
            c = rings[r - 1][k]
            e = rings[min(rows, r + 1)][k] if r < rows else rings[r][k]
            tan_u = sub(a, b)
            tan_s = sub(c, e) if r < rows else sub(c, rings[r][k])
            nn = norm(cross(tan_u, tan_s))
            ctr = (0.0, TIP_LIFT * (r / rows) ** 2, rings[r][k][2])
            if dot(nn, sub(rings[r][k], ctr)) < 0:
                nn = mul(nn, -1)
            norms[r][k] = nn
    for r in range(rows):
        for k in range(A.COLS):
            k2 = (k + 1) % A.COLS
            th2 = 2 * math.pi if k2 == 0 else ths[k2]
            last = r == rows - 1
            ctr = (0.0, TIP_LIFT * ((r + 0.5) / rows) ** 2, 0.5 * (rings[r][k][2] + rings[r + 1][k][2]))
            if last:
                tip = (0.0, TIP_LIFT, -TIP_L - mid)
                m.add_out([rings[r][k], rings[r][k2], tip], BODYM_HI, add(ctr, (0, 0, 0.1)),
                          [norms[r][k], norms[r][k2], norm((0, 0.5, -1))],
                          [(attrs[r], ths[k]), (attrs[r], th2), (-TIP_L, ths[k])])
            else:
                m.add_out([rings[r][k], rings[r][k2], rings[r + 1][k2], rings[r + 1][k]], BODYM_HI, ctr,
                          [norms[r][k], norms[r][k2], norms[r + 1][k2], norms[r + 1][k]],
                          [(attrs[r], ths[k]), (attrs[r], th2), (attrs[r + 1], th2), (attrs[r + 1], ths[k])])


# the terminal formation: one long projection hooking upward (as in the
# illustration) and branches at different angles, lengths and thicknesses
TAIL_END = [
    # base (x, y, s), direction, L, W, T, kind, curve, twist, seed
    # the dominant terminal projection, hooking upward
    ((0.0, 0.62, -1.05), (0.0, 0.45, -1.0), 1.90, 0.56, 0.40, 'horn', (0.0, 0.85, 0.30), 0.3, 901),
    ((0.10, 0.70, -0.85), (0.45, 0.85, -0.55), 1.35, 0.36, 0.22, 'blade', (0.05, 0.2, -0.2), -0.2, 911),
    ((-0.10, 0.66, -0.80), (-0.40, 0.90, -0.45), 1.20, 0.34, 0.22, 'blade', (-0.05, 0.2, -0.2), 0.2, 912),
    # two lateral branches, unequal
    ((0.14, 0.22, -0.30), (0.85, 0.50, -0.40), 1.75, 0.42, 0.26, 'blade', (0.12, 0.25, -0.2), -0.2, 902),
    ((-0.16, 0.18, -0.15), (-0.88, 0.38, -0.45), 2.05, 0.44, 0.28, 'horn', (-0.1, 0.3, -0.25), 0.2, 903),
    # a rising spire and a downward-raking blade
    ((0.02, 0.32, 0.10), (0.10, 1.0, -0.30), 1.45, 0.38, 0.26, 'spire', (0.0, 0.0, -0.3), 0.0, 904),
    ((0.05, -0.20, -0.35), (0.25, -0.65, -0.75), 1.15, 0.32, 0.20, 'blade', (0.0, 0.15, -0.15), 0.1, 905),
    # smaller secondary branches further up the tail
    ((0.18, 0.26, 0.45), (0.60, 0.80, 0.10), 0.95, 0.28, 0.18, 'spire', (0.0, 0.0, -0.25), 0.0, 906),
    ((-0.14, 0.22, 0.38), (-0.60, 0.70, 0.25), 0.75, 0.26, 0.16, 'shard', (0.0, 0.0, -0.15), 0.0, 907),
    ((0.10, 0.10, 0.80), (0.85, 0.30, -0.20), 0.60, 0.22, 0.14, 'blade', (0.0, 0.0, -0.1), 0.0, 909),
    ((-0.10, 0.12, 0.95), (-0.85, 0.25, -0.15), 0.55, 0.22, 0.14, 'shard', (0.0, 0.0, -0.1), 0.0, 910),
    ((0.0, 0.28, -0.55), (0.0, 1.0, 0.10), 0.45, 0.62, 0.40, 'mound', (0.0, 0.0, 0.0), 0.0, 908),
]


def tail_end(m, mid):
    for (x, y, s), d, L, W, T, kind, curve, tw, seed in TAIL_END:
        G.xtal(m, ICEM[seed % 2], (x, y, s - mid), d, L, W, T, kind, seed, curve=curve, hint=(0, 1, 0),
               sides=6 if W > 0.3 else 5, twist=tw, tipglow=0.85, rootdeep=0.3)


# ------------------------------------------------------------------ assembling
def _near_ice(p):
    if not p.va:
        return False
    pts = [a[:2] for a in p.va]
    pts.append((sum(a[0] for a in pts) / len(pts), sum(a[1] for a in pts) / len(pts)))
    for s, th in pts:
        if P2.network(s, v_of(s, th))[0] < 0.34 or _strokes(s, v_of(s, th)) > 0:
            return True
    return False


def models():
    out = {}
    J = A.joints()
    for k in range(A.NSEC):
        s1, s0 = J[k], J[k + 1]
        mid = 0.5 * (s0 + s1)
        m = SModel()
        A.body_section(m, BODYM, s0, s1, mid, dome_back=(k < A.NSEC - 1), dome_front=(k == 0), tail=False)
        for p in m.polys:
            if p.mat is BODYM and _near_ice(p):
                p.mat = BODYM_HI
        _crystals(m, s0, s1, mid)
        if k == A.NSEC - 1:
            tail_tip(m, mid)
            tail_end(m, mid)
        out[f'v9_{k:02d}'] = m
    import v9face as F
    h = G.head_model(HEADM, EYEM)
    crown(h)
    F.web(h, WEBM, 'head')
    j = G.jaw_model(JAWM)
    teeth(h, j)
    hs = G.HINGE
    jx = SModel()
    F.web(jx, WEBM, 'jaw')
    F.tongue(jx, TONGUEM)
    for p in jx.polys:
        j.polys.append(type(p)([sub(q, hs) for q in p.pts], p.mat, p.vn, p.va, p.tag))
    hsc = head_scale(hs)
    h = h.transformed(head_scale)
    j = j.transformed(lambda q: sub(head_scale(add(q, hs)), hsc))
    out['v9_head'] = h
    out['v9_jaw'] = j
    for mode, nm in (('closed', 'v9_lids'), ('half', 'v9_lidh')):
        lm = SModel()
        F.lids(lm, LIDM, mode)
        out[nm] = lm.transformed(head_scale)
    import v9limbs
    out.update(v9limbs.models())
    return out


def build(pack):
    A.build_items(pack, models(), 'borelius_v9')
