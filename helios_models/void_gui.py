"""Void style menu sprites (32x32, helios:gui/<name>), drawn with the v9 GUI
raster (menu_gui.py) so they match the other /styles and /styleconfig icons.

    make(pack)            adds void, shadowgrasp, soultether, withering
    py -3 -m helios_models.void_gui out.png   writes a preview sheet

Called from void.py (this module has no build(), so build.py never runs it
twice).
"""
import json, math, sys

from .menu_gui import Cv, hexc, sparkle, _png, NS

K0, K1, K2 = hexc('0D0912'), hexc('1F1828'), hexc('2F2540')      # charcoal
V0, V1, V2, V3 = hexc('2E1550'), hexc('4A2280'), hexc('6A34A8'), hexc('9A6BD8')  # violet
M0, M1, M2 = hexc('8A0F80'), hexc('E621DB'), hexc('FF9CF8')      # magenta
OUT = (8, 5, 12)


def _curve(pts, n=60):
    """Catmull-Rom through pts, n samples."""
    out = []
    P = [pts[0]] + pts + [pts[-1]]
    segs = len(pts) - 1
    for i in range(n + 1):
        u = i / n * segs
        k = min(int(u), segs - 1)
        t = u - k
        p0, p1, p2, p3 = P[k], P[k + 1], P[k + 2], P[k + 3]
        def cr(a, b, c, d):
            return 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)
        out.append((cr(p0[0], p1[0], p2[0], p3[0]), cr(p0[1], p1[1], p2[1], p3[1])))
    return out


def _tendril(cv, pts, w0, w1, body, lit, tip=M1, tip_from=0.86, n=70):
    """A tapered tendril: discs along a spline, a lit rim on one side, a magenta tip."""
    c = _curve(pts, n)
    for i, (x, y) in enumerate(c):
        t = i / n
        w = w0 + (w1 - w0) * t
        cv.disc(x, y, w / 2, tip if t >= tip_from else body)
    for i, (x, y) in enumerate(c[:-1]):
        t = i / n
        if 0.15 < t < tip_from:
            dx, dy = c[i + 1][0] - x, c[i + 1][1] - y
            L = math.hypot(dx, dy) or 1
            w = (w0 + (w1 - w0) * t) / 2
            cv.set(x - dy / L * (w - 0.6), y + dx / L * (w - 0.6), lit)


def i_void():
    """A shadow tendril coiling round a magenta core (the style icon)."""
    cv = Cv()
    cx, cy = 16, 16
    # back half of the coil
    pts = [(cx + (4 + 9.5 * a / 6.3) * math.cos(a * 1.0 + 2.2), cy + (4 + 9.5 * a / 6.3) * math.sin(a + 2.2) * 0.9)
           for a in [i * 0.35 for i in range(19)]]
    pts.reverse()
    cv.disc(cx, cy, 6.2, V0)
    cv.disc(cx, cy, 4.6, M0)
    cv.disc(cx, cy, 3.2, M1)
    cv.disc(cx - 0.8, cy - 0.8, 1.4, M2)
    _tendril(cv, pts, 5.0, 1.0, K2, V2, tip=M1, tip_from=0.9)
    for x, y in ((5, 6), (26, 25), (27, 7)):
        sparkle(cv, x, y, 1, V3, M2)
    cv.outline(OUT)
    return cv


def _link(cv, cx, cy, ang, c, lit, rx=8.4, ry=5.2, th=2.4, keep=None):
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)
    def hexd(u, v, rx, ry):
        return max(abs(v) / ry, (abs(u) + abs(v) * 0.6) / rx)
    for y in range(32):
        for x in range(32):
            u = (x + 0.5 - cx) * ca + (y + 0.5 - cy) * sa
            v = -(x + 0.5 - cx) * sa + (y + 0.5 - cy) * ca
            if hexd(u, v, rx, ry) <= 1 and hexd(u, v, rx - th, ry - th) > 1:
                if keep is None or keep(x, y):
                    inner = hexd(u, v, rx - th * 0.45, ry - th * 0.45) <= 1
                    cv.set(x, y, lit if (v < 0 and not inner) else c)


def i_soultether():
    """Two interlocked angular links, a bright magenta seam (ability 2)."""
    cv = Cv()
    A, B = (10.5, 21.5), (21.5, 10.5)
    _link(cv, *B, -45, V1, V3)
    # A over B at its upper-left crossing, under it at the lower-right one
    _link(cv, *A, -45, K2, V2, keep=lambda x, y: not (cv.get(x, y) is not None and x > y + 0.5))
    for (x, y) in list(cv.p):
        pass
    cv.disc(16, 16, 2.4, M1)
    cv.disc(15.4, 15.4, 1.0, M2)
    sparkle(cv, 26, 26, 2, M1, M2)
    sparkle(cv, 5, 5, 1, V3, M2)
    cv.outline(OUT)
    return cv


def i_withering():
    """A dark heart withering away, a magenta crack (passive)."""
    cv = Cv()
    def heart(x, y):
        X, Y = (x + 0.5 - 16) / 11.5, -(y + 0.5 - 15) / 11.5
        return (X * X + Y * Y - 0.3) ** 3 - X * X * Y ** 3 * 1.1 <= 0
    for y in range(32):
        for x in range(32):
            if heart(x, y):
                cv.set(x, y, V1 if x + y < 26 else (K2 if y > 20 else V0))
    for x, y in ((9, 8), (10, 7), (8, 9), (11, 7)):
        cv.set(x, y, V3)
    crack = [(16, 9), (14, 13), (18, 16), (15, 20), (17, 24)]
    for i in range(len(crack) - 1):
        cv.line(*crack[i], *crack[i + 1], M1, 1.0)
    cv.set(14, 13, M2)
    cv.set(18, 16, M2)
    # flakes drifting off the lower edge
    for x, y in ((24, 25), (26, 28), (21, 29)):
        cv.set(x, y, V2)
    cv.outline(OUT)
    return cv


def i_shadowgrasp():
    """A clenched shadow fist with trailing darkness (ability 1)."""
    cv = Cv()
    def rr(x0, y0, x1, y1, r, c, shade=None):
        for y in range(32):
            for x in range(32):
                px, py = x + 0.5, y + 0.5
                cx, cy = min(max(px, x0 + r), x1 - r), min(max(py, y0 + r), y1 - r)
                if math.hypot(px - cx, py - cy) <= r:
                    cv.set(x, y, shade(px, py) if shade else c)
    # trailing darkness (left), tapered streaks
    for (y, x0, w) in ((9, 1, 1.4), (15, 0, 2.2), (21, 2, 1.6), (26, 5, 1.0)):
        cv.line(x0, y, 11, y + 1, K1, w)
    cv.line(3, 15, 10, 15, V0, 1.0)
    # wrist and hand body
    rr(8, 21, 21, 31, 1.5, K1)
    rr(6, 10, 27, 26, 3.0, None, lambda x, y: K2 if x > 24 or y > 23.5 else V0)
    # four knuckles: lit tops, shaded right sides, dark gaps
    for i in range(4):
        x0 = 6 + 5.25 * i
        top = 4.0 + (1.6 if i in (0, 3) else 0.0)
        rr(x0, top, x0 + 5.25, 16, 2.4, None,
           lambda x, y, x0=x0, top=top: V3 if (y < top + 2.2 and x < x0 + 3.6) else (K2 if x > x0 + 3.8 else V2))
    # crease and thumb folded across the fingers
    cv.line(6, 16.5, 20, 16.5, OUT, 1.0)
    rr(4.5, 17, 21.5, 22.5, 2.6, None, lambda x, y: V3 if (y < 18.8 and x < 15) else (V2 if y < 20.8 else V1))
    sparkle(cv, 27, 5, 1, V3, M2)
    cv.outline(OUT)
    return cv

ICONS = {'void': i_void, 'shadowgrasp': i_shadowgrasp, 'soultether': i_soultether, 'withering': i_withering}


def make(pack):
    for name, fn in ICONS.items():
        pack.files[f'assets/{NS}/textures/item/gui/{name}.png'] = _png(fn().img())
        pack.files[f'assets/{NS}/models/item/gui/{name}.json'] = json.dumps(
            {'parent': 'minecraft:item/generated', 'textures': {'layer0': f'{NS}:item/gui/{name}'}}).encode()
        pack.files[f'assets/{NS}/items/gui/{name}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/gui/{name}'}}).encode()


if __name__ == '__main__':
    from PIL import Image
    S = 8
    sheet = Image.new('RGBA', (len(ICONS) * (32 * S + 16) + 16, 32 * S + 32), (139, 139, 139, 255))
    for i, fn in enumerate(ICONS.values()):
        sheet.alpha_composite(fn().img(S), (16 + i * (32 * S + 16), 16))
    sheet.save(sys.argv[1])
