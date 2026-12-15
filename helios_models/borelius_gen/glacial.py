"""Borelius v5 glacial material system (owner's definitive reference,
spec/ref_PRIMARY_glacial_dragon.png).

Body surface coordinates are GLOBAL: a = arc length from the neck (blocks),
th = angle round the body (0 = spine, pi = belly). Every pattern is a function
of (a, th), so markings and ice patches run continuously across the 24
articulated segments instead of restarting per segment.

Two palettes: 'white' (the drawing: pearl-white body, blue ice growths) and
'blue' (the written spec: glacier-blue body, pale belly). Same patterns.
"""
import math
from smesh import hexc, vnoise, smoothstep, _h
from bmesh import dot, norm

KEY = norm((0.30, 0.88, 0.45))
FILL = norm((-0.55, 0.25, -0.6))


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def sc(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def soft_light(n):
    """Soft, mostly ambient form light (the spec forbids strongly directional
    painted light): wrap key + sky + a little fill."""
    w = max(0.0, (dot(n, KEY) + 0.55) / 1.55)
    return 0.62 + 0.30 * w * w + 0.08 * (0.5 + 0.5 * n[1]) + 0.04 * max(0.0, dot(n, FILL))


PALETTES = {
    'white': {
        'lit': hexc('F4F6FC'), 'mid': hexc('E4E2F2'), 'shade': hexc('C9CCE8'), 'deepshade': hexc('A9B2DC'),
        'belly': hexc('F2EEF6'), 'bellyshade': hexc('D8D4EC'),
        'mark': hexc('9DCCF0'), 'markhi': hexc('D9F1FF'), 'line': hexc('B8BCDC'),
        'ice_deep': hexc('2A5FB8'), 'ice': hexc('3F86DA'), 'ice_lit': hexc('6FB6F2'), 'ice_hi': hexc('CDEFFF'),
        'ice_edge': hexc('2B4E9A'),
        'cr_deep': hexc('3A78D0'), 'cr_mid': hexc('7CC6F4'), 'cr_lit': hexc('BFEBFF'), 'cr_hi': hexc('F2FCFF'),
    },
    'blue': {
        'lit': hexc('64B5E0'), 'mid': hexc('387FB3'), 'shade': hexc('245783'), 'deepshade': hexc('173A60'),
        'belly': hexc('D5EAF7'), 'bellyshade': hexc('9DC6E6'),
        'mark': hexc('9DDCF2'), 'markhi': hexc('D5F4FF'), 'line': hexc('2E6A9A'),
        'ice_deep': hexc('1C4C8C'), 'ice': hexc('43CCF2'), 'ice_lit': hexc('9DDCF2'), 'ice_hi': hexc('EEFFFF'),
        'ice_edge': hexc('173A60'),
        'cr_deep': hexc('245783'), 'cr_mid': hexc('43CCF2'), 'cr_lit': hexc('9DDCF2'), 'cr_hi': hexc('EEFFFF'),
    },
}

# ------------------------------------------------------------------ layout
# Ice patches the crystals grow from. Filled in by register_patch() while the
# models are built (the crystal positions decide them), so geometry and
# texture always agree. (a, th, size, seed)
PATCHES = []
SPINE_END = 23.0     # the dorsal ice band runs from the neck to here (blocks)


def register_patch(a, th, size, seed):
    PATCHES.append((a, th, size, seed))


def _wrap(th):
    while th > math.pi:
        th -= 2 * math.pi
    while th < -math.pi:
        th += 2 * math.pi
    return th


def jag(phi, seed, lobes=7):
    """Star-like jagged radius factor 0.45..1.05 for a patch outline."""
    v = 0.0
    for k in range(3):
        f = lobes * (k + 1)
        v += math.cos(phi * f + _h(seed, k, 3) * 6.283) * (0.5 / (k + 1))
    v = 0.5 + 0.5 * v / 0.92
    return 0.45 + 0.6 * v ** 1.6


def ice_cover(a, th, R):
    """0..1 ice coverage and a depth value (1 at a patch centre)."""
    best, depth = 0.0, 0.0
    s = R * _wrap(th)          # arc distance from the spine
    # dorsal band: irregular, wider near the neck, broken into islands further back
    if a < SPINE_END:
        u = a / SPINE_END
        w = R * (0.52 - 0.22 * u) * (0.6 + 0.6 * vnoise(a * 1.7, 0.3, 21))
        w *= 0.65 + 0.55 * jag(a * 2.1, 77, 3)
        gate = smoothstep(0.30, 0.42, vnoise(a * 0.55, 5.0, 23)) if a > 9 else 1.0
        if w > 0 and gate > 0:
            c = smoothstep(w + 0.02, w - 0.03, abs(s)) * gate
            if c > best:
                best, depth = c, max(0.0, 1 - abs(s) / max(w, 1e-3))
    # frost tongues spreading down the flanks from the dorsal band
    if a < SPINE_END + 1.5:
        ak = round(a / 0.9)
        for kk in (ak - 1, ak, ak + 1):
            for sg in (1, -1):
                hsd = _h(kk, sg + 5, 71)
                if hsd < 0.35:
                    continue
                ac = kk * 0.9 + (hsd - 0.5) * 0.5
                u = min(1.0, ac / SPINE_END)
                w0 = R * (0.40 - 0.2 * u)
                ln = R * (0.35 + 0.75 * _h(kk, sg, 72)) * (1.15 - 0.6 * u)
                sd = sg * s - w0 * 0.8
                if sd < 0 or sd > ln:
                    continue
                f = sd / ln
                bend = (_h(kk, sg, 73) - 0.5) * 0.9
                centre = ac + bend * sd + 0.06 * math.sin(sd * 9.0 + kk)
                width = 0.22 * (1.15 - 0.5 * u) * (1 - f) ** 1.3 * (0.8 + 0.4 * jag(sd * 3.0, kk, 2))
                dd = abs(a - centre)
                c = smoothstep(width + 0.02, width - 0.03, dd)
                if c > best:
                    best, depth = c, max(0.0, 0.6 * (1 - f))
    for pa, pth, size, seed in PATCHES:
        da = a - pa
        if abs(da) > size * 1.3:
            continue
        ds = R * _wrap(th - pth)
        d = math.hypot(da, ds)
        if d > size * 1.3:
            continue
        phi = math.atan2(ds, da)
        r = size * jag(phi, seed)
        c = smoothstep(r + 0.02, r - 0.03, d)
        if c > best:
            best, depth = c, max(0.0, 1 - d / r)
    return best, depth


def markings(a, th):
    """Long flowing frost currents along the body: 0..1 intensity."""
    v = 0.0
    for k, (th0, amp, f, ph, a0, a1) in enumerate((
            (0.95, 0.22, 0.31, 0.4, 0.5, 15.0),
            (-0.95, 0.22, 0.31, 2.1, 0.5, 15.0),
            (1.55, 0.18, 0.43, 1.2, 3.0, 20.5),
            (-1.55, 0.18, 0.43, 3.9, 3.0, 20.5),
            (1.25, 0.25, 0.22, 4.4, 11.0, 23.0),
            (-1.25, 0.25, 0.22, 0.7, 11.0, 23.0))):
        if a < a0 - 0.5 or a > a1 + 0.5:
            continue
        taper = smoothstep(a0 - 0.5, a0 + 2.0, a) * (1 - smoothstep(a1 - 2.5, a1 + 0.5, a))
        centre = th0 + amp * math.sin(a * f * 2 * math.pi / 3.0 + ph) + 0.05 * math.sin(a * 1.9 + k)
        width = 0.055 * (0.6 + 0.4 * math.sin(a * 0.9 + k * 1.7)) * taper
        if width <= 0:
            continue
        d = abs(_wrap(th - centre))
        v = max(v, smoothstep(width, width * 0.25, d) * taper)
        # a thin branch now and then
        if _h(int(a * 0.8), k, 9) > 0.72:
            fa = (a * 0.8) % 1.0
            bc = centre + (0.25 if th0 > 0 else -0.25) * fa
            v = max(v, 0.6 * smoothstep(width * 0.6, 0.0, abs(_wrap(th - bc))) * smoothstep(0.0, 0.3, fa) * (1 - fa))
    return v


def make_body_shader(P, belly_mat=False):
    def sh(ctx):
        n = ctx['n']
        a, th = ctx['a'][0], ctx['a'][1]
        p = ctx['p']
        R = max(0.2, math.hypot(p[0], p[1]))
        ny = n[1]
        k = soft_light(n)
        # base glacial gradient by the normal
        if ny > 0.2:
            alb = mix(P['mid'], P['lit'], (ny - 0.2) / 0.8)
        elif ny > -0.45:
            alb = mix(P['shade'], P['mid'], (ny + 0.45) / 0.65)
        else:
            alb = mix(P['belly'] if belly_mat else P['shade'], P['bellyshade'], 0.3)
        # belly: pale, wraps the lower body with a soft edge
        bw = smoothstep(-0.25, -0.62, ny)
        alb = mix(alb, P['belly'], bw)
        # large soft belly divisions: faint shaded bands, one per ~1.3 blocks
        if bw > 0.2:
            fa = (a / 1.3) % 1.0
            alb = mix(alb, P['bellyshade'], bw * 0.55 * smoothstep(0.86, 0.98, fa) * (1 - smoothstep(0.98, 1.0, fa)))
        # cloudy internal ice: very low-frequency colour drift
        cl = vnoise(a * 0.45, th * 1.3, 31)
        alb = mix(alb, P['deepshade'], (cl - 0.5) * 0.25 * (1 - bw))
        c = sc(alb, k)
        # flowing frost markings
        mk = markings(a, th) * (1 - bw * 0.8)
        if mk > 0:
            c = mix(c, sc(mix(P['mark'], P['markhi'], 0.3 + 0.4 * ny), k * 1.04), mk * 0.85)
        # sparse fine dashes (the drawing's short contour strokes)
        if ny < 0.3 and bw < 0.4:
            h = _h(int(a * 2.2), int((th + 4) * 4.0), 41)
            if h > 0.86:
                fa = (a * 2.2) % 1.0
                ft = ((th + 4) * 4.0) % 1.0
                if 0.2 < fa < 0.55 and abs(ft - 0.5) < 0.035:
                    c = mix(c, sc(P['line'], k), 0.55)
        # ice patches the crystals grow from
        cov, depth = ice_cover(a, th, R)
        if cov > 0:
            ice = mix(P['ice'], P['ice_deep'], smoothstep(0.1, 0.8, depth) * 0.75)
            ice = mix(ice, P['ice_lit'], max(0.0, ny) * 0.35)
            # streaky highlights inside the ice (glassy)
            st = vnoise(a * 5.0 + th * 2.0, th * 9.0, 51)
            ice = mix(ice, P['ice_hi'], smoothstep(0.74, 0.9, st) * 0.7)
            ice = sc(ice, 0.85 + 0.2 * k)
            # crisp darker rim at the patch edge
            rim = smoothstep(0.0, 0.35, cov) * (1 - smoothstep(0.35, 0.9, cov))
            ice = mix(ice, P['ice_edge'], rim * 0.6)
            c = mix(c, ice, smoothstep(0.0, 0.25, cov))
        return c
    return sh


def make_ice_crystal_shader(P, glow=False, tone=0.0):
    """Dorsal / cheek / tail crystals: saturated cyan interior, pale lit facets,
    deep shadow facets, selective bright edges."""
    deep, mid, lit, hi = P['cr_deep'], P['cr_mid'], P['cr_lit'], P['cr_hi']

    def sh(ctx):
        fn = ctx['fn']
        at = ctx['a'] or (0.5, 0.0)
        t, u = at[0], at[1]
        d = dot(fn, KEY)
        if d > 0.35:
            c = mix(lit, hi, (d - 0.35) / 0.65 * 0.75)
        elif d > -0.25:
            c = mix(mid, lit, (d + 0.25) / 0.6)
        else:
            c = mix(deep, mid, (d + 1.0) / 0.75)
        c = mix(c, deep, (1 - smoothstep(0.0, 0.25, t)) * 0.55)       # deep at the root
        c = mix(c, hi, smoothstep(0.75, 1.0, t) * 0.35)                 # pale tip
        # internal fracture streaks along the crystal
        f = vnoise(u * 7.0 + 2.0, t * 3.0, 61 + int(tone * 10))
        c = mix(c, hi, smoothstep(0.78, 0.92, f) * 0.5)
        ed = ctx.get('ed')
        if ed is not None and d > 0.1 and ed < 0.018:
            c = mix(c, hi, 0.8)
        if glow:
            c = mix(c, (170, 245, 255), 0.4 + 0.3 * t)
        return c
    return sh


# ------------------------------------------------------------------ head
def make_face_shader(P, spots):
    """Smooth glacial face: white with soft lavender-blue shading, a faint
    cooler tone in the socket and under the jaw line, jagged ice patches where
    the crest and cheek crystals grow (spots: [(centre, radius, seed)])."""
    def sh(ctx):
        n, p = ctx['n'], ctx['p']
        ap = (abs(p[0]), p[1], p[2])
        ny = n[1]
        k = soft_light(n)
        if ny > 0.2:
            alb = mix(P['mid'], P['lit'], (ny - 0.2) / 0.8)
        elif ny > -0.45:
            alb = mix(P['shade'], P['mid'], (ny + 0.45) / 0.65)
        else:
            alb = mix(P['shade'], P['bellyshade'], 0.5)
        # cooler socket round the eye
        d_eye = math.sqrt(((ap[0] - 1.14) / 0.30) ** 2 + ((ap[1] - 0.64) / 0.22) ** 2 + ((ap[2] - 0.92) / 0.34) ** 2)
        alb = mix(alb, P['deepshade'], max(0.0, 1 - d_eye) * 0.45)
        # nostril
        d_n = math.sqrt(((ap[0] - 0.17) / 0.07) ** 2 + ((ap[1] - 0.20) / 0.05) ** 2 + ((ap[2] - 2.48) / 0.08) ** 2)
        alb = mix(alb, P['ice_edge'], max(0.0, 1 - d_n) * 0.9)
        c = sc(alb, k)
        for cen, rad, seed in spots:
            dx, dy, dz = ap[0] - cen[0], ap[1] - cen[1], ap[2] - cen[2]
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d > rad * 1.2:
                continue
            phi = math.atan2(dy, dz) + 0.7 * math.atan2(dx, 1.0)
            r = rad * jag(phi, seed, 6)
            cov = smoothstep(r + 0.02, r - 0.03, d)
            if cov <= 0:
                continue
            depth = max(0.0, 1 - d / r)
            ice = mix(P['ice'], P['ice_deep'], depth * 0.7)
            ice = mix(ice, P['ice_lit'], max(0.0, ny) * 0.35)
            st = vnoise(p[2] * 6.0 + p[1] * 3.0, p[0] * 6.0, 52)
            ice = mix(ice, P['ice_hi'], smoothstep(0.74, 0.9, st) * 0.6)
            ice = mix(ice, P['ice_edge'], smoothstep(0.0, 0.3, cov) * (1 - smoothstep(0.3, 0.8, cov)) * 0.6)
            c = mix(c, sc(ice, 0.85 + 0.2 * k), smoothstep(0.0, 0.25, cov))
        return c
    return sh


def make_eye_shader(P):
    """Organic glowing eye: bright cyan-white centre, cyan iris, a deep blue
    rim and a small white catch-light (radial attribute r 0..1)."""
    core, iris, rim = (238, 255, 255), (85, 217, 255), (26, 70, 140)

    def sh(ctx):
        r = (ctx['a'] or (1.0,))[0]
        p = ctx['p']
        if r < 0.38:
            c = mix(core, iris, r / 0.38)
        elif r < 0.82:
            c = mix(iris, (52, 160, 235), (r - 0.38) / 0.44)
        else:
            c = mix((52, 160, 235), rim, (r - 0.82) / 0.18)
        return c
    return sh


def horn_shader(ctx):
    """Pale ivory-blue ice horn: facet shading, frost at the root, no bands."""
    fn = ctx['fn']
    t, u = (ctx['a'] or (0.5, 0.0))[:2]
    d = dot(fn, KEY)
    if d > 0.3:
        c = mix((214, 232, 246), (246, 252, 255), (d - 0.3) / 0.7)
    elif d > -0.3:
        c = mix((160, 196, 226), (214, 232, 246), (d + 0.3) / 0.6)
    else:
        c = mix((104, 146, 196), (160, 196, 226), (d + 1.0) / 0.7)
    f = vnoise(u * 6.0 + 1.0, t * 4.0, 81)
    c = mix(c, (120, 190, 240), smoothstep(0.7, 0.9, f) * 0.35)        # faint internal streaks
    c = mix(c, (90, 150, 220), (1 - smoothstep(0.0, 0.2, t)) * 0.45)   # cooler root
    return c


def make_mouth_shader(glow):
    def sh(ctx):
        n, p = ctx['n'], ctx['p']
        depth = smoothstep(2.3, -0.4, p[2])
        if glow:
            return mix((70, 160, 230), (200, 252, 255), depth)
        c = mix((40, 70, 120), (10, 18, 38), depth)
        v = vnoise(p[0] * 4.0, p[2] * 3.0, 91)
        return mix(c, (70, 140, 200), smoothstep(0.75, 0.95, v) * 0.35 * (1 - depth))
    return sh