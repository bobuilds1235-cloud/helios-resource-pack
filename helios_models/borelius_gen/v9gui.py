"""HELIOS menus, v9 (owner's V9 brief, GUI parts): original pixel-art icons
(32x32 item sprites, helios:gui/<name>) and the menu backgrounds (font
helios:gui, drawn through the chest TITLE of HELIOS menus only; vanilla
inventory textures are never replaced).

    build(pack)        adds every icon, its item model, and the gui font
    py -3 v9gui.py out_dir   writes previews (icons sheet x8, backgrounds x3)

Background glyphs: U+E200 + (rows - 1) for chests of 1..6 rows, each 176 wide
and 114 + 18 * rows tall, drawn with ascent 13 so its top meets the menu's top
edge. The title is "<U+F801><bg><U+F802>Title": -8, +177, -169 = back at x 8.
"""
import json, os, sys, math
from PIL import Image

NS = 'helios'
OUT = (9, 12, 22)


# ------------------------------------------------------------------ raster
class Cv:
    def __init__(self, w=32, h=32):
        self.w, self.h = w, h
        self.p = {}

    def set(self, x, y, c):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.p[(x, y)] = c

    def get(self, x, y):
        return self.p.get((int(x), int(y)))

    def rect(self, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1):
                self.set(x, y, c)

    def disc(self, cx, cy, r, c, keep=None):
        for y in range(int(cy - r - 1), int(cy + r + 2)):
            for x in range(int(cx - r - 1), int(cx + r + 2)):
                if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                    if keep is None or keep(x, y):
                        self.set(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c, keep=None):
        for y in range(int(cy - ry - 1), int(cy + ry + 2)):
            for x in range(int(cx - rx - 1), int(cx + rx + 2)):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                    if keep is None or keep(x, y):
                        self.set(x, y, c)

    def ring(self, cx, cy, r0, r1, c, keep=None):
        for y in range(int(cy - r1 - 1), int(cy + r1 + 2)):
            for x in range(int(cx - r1 - 1), int(cx + r1 + 2)):
                d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if r0 <= d <= r1 and (keep is None or keep(x, y)):
                    self.set(x, y, c)

    def poly(self, pts, c, keep=None):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            xs = []
            n = len(pts)
            for i in range(n):
                (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(math.ceil(xs[k] - 0.5)), int(math.floor(xs[k + 1] - 0.5)) + 1):
                    if keep is None or keep(x, y):
                        self.set(x, y, c)

    def line(self, x0, y0, x1, y1, c, w=1.0):
        L = max(abs(x1 - x0), abs(y1 - y0), 1)
        n = int(L * 3) + 1
        for i in range(n + 1):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            if w <= 1.0:
                self.set(round(x - 0.5), round(y - 0.5), c)
            else:
                self.disc(x, y, w / 2, c)

    def outline(self, c=OUT, diag=False):
        add = []
        nb = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (1, -1), (-1, 1), (-1, -1)] if diag else [])
        for y in range(self.h):
            for x in range(self.w):
                if (x, y) in self.p:
                    continue
                if any((x + dx, y + dy) in self.p for dx, dy in nb):
                    add.append((x, y))
        for q in add:
            self.p[q] = c

    def img(self, scale=1):
        im = Image.new('RGBA', (self.w, self.h), (0, 0, 0, 0))
        for (x, y), c in self.p.items():
            im.putpixel((x, y), tuple(c) + ((255,) if len(c) == 3 else ()))
        if scale > 1:
            im = im.resize((self.w * scale, self.h * scale), Image.NEAREST)
        return im


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lit_below(cv, base, lite, shade, axis=(-1, -1)):
    """Relight a flat region: pixels whose upper-left neighbour is empty get
    `lite`, lower-right edge pixels get `shade` (a 1 px rim, pixel-art style)."""
    pts = [q for q, c in cv.p.items() if c == base]
    for (x, y) in pts:
        if cv.get(x - 1, y) is None or cv.get(x, y - 1) is None:
            cv.p[(x, y)] = lite
        elif cv.get(x + 1, y) is None or cv.get(x, y + 1) is None:
            cv.p[(x, y)] = shade


# ------------------------------------------------------------------ palettes
ICE_W, ICE_P, ICE_C, ICE_B, ICE_D = hexc('F2FBFF'), hexc('BFEAFF'), hexc('79D5F5'), hexc('459AC7'), hexc('286B96')
PUR_L, PUR_M, PUR_D, PUR_X, PUR_K = hexc('D9C2FF'), hexc('9B6BEA'), hexc('6A2FC4'), hexc('3E1680'), hexc('120818')
GOLD_W, GOLD_P, GOLD, GOLD_R, GOLD_D = hexc('FFF8E1'), hexc('FFF1A6'), hexc('FFD54F'), hexc('EFB735'), hexc('B07A16')
NAVY, NAVY_L = hexc('24306B'), hexc('3A4A9A')
IVORY, IVORY_S, LAV, LAV_D = hexc('F7F5EE'), hexc('DAD7EA'), hexc('B4B0DA'), hexc('7E78B8')
PERI = hexc('8C9CF0')
GREY_W, GREY_L, GREY, GREY_D = hexc('EEF2FA'), hexc('C3CBDD'), hexc('8D98B3'), hexc('5A6582')
RED_L, RED, RED_D = hexc('FF8C97'), hexc('E0475B'), hexc('A0263A')
GRN_L, GRN, GRN_D = hexc('A6F5B0'), hexc('3FC45A'), hexc('23803A')


def star_pts(cx, cy, R, r, n=5, rot=-90):
    pts = []
    for k in range(2 * n):
        a = math.radians(rot + 180 * k / n)
        rr = R if k % 2 == 0 else r
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def sparkle(cv, x, y, s, c, core=None):
    for d in range(-s, s + 1):
        cv.set(x + d, y, c)
        cv.set(x, y + d, c)
    if core:
        cv.set(x, y, core)


# ------------------------------------------------------------------ icons
def i_cryo():
    cv = Cv()
    cx, cy = 16, 16
    for k in range(6):
        a = math.radians(90 + 60 * k)
        ex, ey = cx + 13 * math.cos(a), cy - 13 * math.sin(a)
        cv.line(cx, cy, ex, ey, ICE_C, 3.0)
        for rr, bl in ((7.5, 4.5), (11, 3.2)):
            bx, by = cx + rr * math.cos(a), cy - rr * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.radians(55)
                cv.line(bx, by, bx + bl * math.cos(b), by - bl * math.sin(b), ICE_C, 2.0)
    for k in range(6):
        a = math.radians(90 + 60 * k)
        cv.line(cx, cy, cx + 12 * math.cos(a), cy - 12 * math.sin(a), ICE_W, 1.0)
    cv.poly([(cx + 4.2 * math.cos(math.radians(30 + 60 * k)), cy + 4.2 * math.sin(math.radians(30 + 60 * k))) for k in range(6)], ICE_B)
    cv.disc(cx, cy, 2.2, ICE_W)
    cv.outline()
    return cv


def i_cosmic():
    cv = Cv()
    # stars behind
    for x, y in ((4, 5), (27, 4), (5, 26), (28, 27), (24, 9)):
        sparkle(cv, x, y, 1, PUR_L, GOLD_W)
    back = lambda x, y: y < 16
    cv.ring(16, 16, 0, 0, PUR_M)
    # the planet
    cv.disc(16, 16, 8.5, PUR_D)
    cv.disc(14.5, 14.5, 6.5, PUR_M, keep=lambda x, y: (x - 19) ** 2 + (y - 19) ** 2 > 40)
    cv.disc(13, 12.5, 2.2, PUR_L)
    # the ring, tilted: the front half over the planet
    for t in range(0, 360, 2):
        a = math.radians(t)
        x = 16 + 14.5 * math.cos(a)
        y = 16 + 4.0 * math.sin(a) - 2.5 * math.cos(a)
        if math.sin(a) > -0.05 or (x - 16) ** 2 + (y - 16) ** 2 > 8.5 ** 2:
            cv.set(round(x - 0.5), round(y - 0.5), GOLD_P if math.sin(a) > 0.3 else PUR_L)
            cv.set(round(x - 0.5), round(y + 0.5), PUR_M)
    cv.outline()
    return cv


def i_starlit():
    cv = Cv()
    cv.poly(star_pts(16, 17, 14, 6), GOLD_R)
    cv.poly(star_pts(16, 17, 14, 6), GOLD, keep=lambda x, y: x + y < 33)
    cv.poly(star_pts(16, 17, 7.5, 3.2), GOLD_P)
    cv.disc(14.8, 15.2, 1.6, GOLD_W)
    sparkle(cv, 27, 5, 2, GOLD_P, GOLD_W)
    sparkle(cv, 4, 26, 1, GOLD_P, GOLD_W)
    cv.outline()
    return cv


def i_borelius():
    """The boss: an ivory ice-serpent head in profile, facing right, with the
    reference's crystal horns, cheek fin and periwinkle eye."""
    cv = Cv()
    # behind the skull: the rear crystal fan and the two great horns
    cv.poly([(7, 17), (9, 13), (1, 13)], ICE_B)
    cv.poly([(7, 14), (10, 11), (1, 7)], ICE_C)
    cv.line(8, 13, 2.5, 8.5, ICE_W)
    cv.poly([(9, 11), (13, 9.5), (6, 1.5), (4.5, 2.5)], ICE_B)
    cv.line(10, 10, 5.5, 3, ICE_C)
    cv.poly([(13, 10), (17, 9.5), (15, 1), (13, 1.5)], ICE_C)
    cv.line(14.5, 9, 14, 2.5, ICE_W)
    # the ear fin: ivory, a crystal edge
    cv.poly([(10, 11.5), (13.5, 10), (10.5, 5)], IVORY_S)
    cv.line(10.5, 6, 10.5, 10.5, ICE_C)
    # the skull and a short tapered muzzle
    head = [(5, 18), (6, 13), (10, 10), (16, 9), (21, 10), (25.5, 12.5), (29, 15.5), (30, 18), (28.5, 19.5),
            (20, 20), (12, 20.5), (7, 20.5)]
    cv.poly(head, IVORY)
    cv.poly(head, IVORY_S, keep=lambda x, y: y >= 17)
    for x in range(6, 30):
        for y in range(8, 17):
            if cv.get(x, y) == IVORY:
                if cv.get(x, y - 1) is None or cv.get(x, y - 1) in (ICE_B, ICE_C, ICE_W, IVORY_S):
                    cv.set(x, y, (255, 255, 255))
                break
    # the jaw (slightly open) and its fangs
    jaw = [(8, 21.5), (20, 21.5), (27, 21), (25.5, 23.5), (19, 25.5), (11, 25.5), (7, 23.5)]
    cv.poly(jaw, IVORY_S)
    cv.poly(jaw, LAV, keep=lambda x, y: y >= 24)
    cv.rect(12, 20, 28, 20, PUR_X)
    cv.rect(10, 21, 26, 21, (60, 54, 120))
    cv.set(23, 21, ICE_W)
    cv.set(23, 22, ICE_W)
    cv.set(19, 21, ICE_W)
    cv.set(26, 19, ICE_W)
    cv.set(16, 19, ICE_W)
    # the eye under its brow: large, periwinkle, a white highlight
    cv.poly([(14, 15), (16, 12.6), (20.4, 12.6), (21, 13.6), (18.5, 15.6), (15.5, 15.8)], PERI)
    cv.rect(18, 13, 19, 14, (34, 38, 104))
    cv.set(17, 13, (190, 205, 255))
    cv.set(19, 13, (255, 255, 255))
    cv.line(13.5, 12, 21, 11.5, LAV)
    cv.set(28, 16, LAV_D)
    # the cheek fin
    cv.poly([(10, 18), (3, 20.5), (6, 23.5), (11, 21)], ICE_C)
    cv.line(9.5, 18.5, 4.5, 21, ICE_W)
    cv.outline()
    return cv


def i_rupture():
    cv = Cv()
    wave = [(2, 27), (30, 27), (29, 22), (27.5, 16), (26.5, 11), (23.5, 7.5), (18.5, 7), (13.5, 10), (9, 16), (5, 22)]
    cv.poly(wave, ICE_C)
    cv.poly(wave, ICE_B, keep=lambda x, y: y > 21)
    # the curl
    cv.disc(23, 12.5, 3.6, ICE_D)
    cv.disc(24, 11.5, 1.8, ICE_B)
    cv.poly([(18.5, 7), (23.5, 7.5), (26.5, 11), (28.5, 13.5), (26, 13), (24, 9.5), (20, 9)], ICE_W)
    cv.line(13.5, 10.5, 9.5, 16, ICE_P)
    cv.line(7, 20, 5, 23, ICE_P)
    for x, y in ((29, 5), (27, 3), (31, 8), (11, 6)):
        cv.set(x, y, ICE_W)
    cv.rect(2, 26, 30, 27, ICE_W)
    cv.outline()
    return cv


def _dagger(cv, x0, y0, ang, L, W):
    a = math.radians(ang)
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    tip = (x0 + dx * L, y0 + dy * L)
    mid = (x0 + dx * L * 0.3, y0 + dy * L * 0.3)
    p = [(x0, y0), (mid[0] + nx * W, mid[1] + ny * W), tip, (mid[0] - nx * W, mid[1] - ny * W)]
    cv.poly(p, ICE_C)
    cv.poly([(x0, y0), (mid[0] + nx * W, mid[1] + ny * W), tip], ICE_P)
    cv.line(mid[0], mid[1], tip[0], tip[1], ICE_W)
    cv.disc(x0, y0, 1.3, ICE_B)


def i_brittle():
    cv = Cv()
    _dagger(cv, 4.5, 24, -22, 24, 2.8)
    _dagger(cv, 6, 27, -50, 24, 3.2)
    _dagger(cv, 9, 29, -78, 23, 2.8)
    cv.outline()
    return cv


def i_gravity():
    cv = Cv()
    # a heavy weight with the cosmic purple, pressing down
    cv.poly([(9, 12), (23, 12), (27, 26), (5, 26)], PUR_D)
    cv.poly([(9, 12), (23, 12), (24.5, 17), (7.5, 17)], PUR_M)
    cv.rect(10, 13, 21, 13, PUR_L)
    cv.ring(16, 8.5, 2.4, 4.2, GREY_L)
    cv.rect(5, 26, 27, 27, PUR_X)
    for x in (3, 29):
        cv.line(x, 4, x, 14, PUR_L)
        cv.line(x - 2, 12, x, 15, PUR_L)
        cv.line(x + 2, 12, x, 15, PUR_L)
    cv.outline()
    return cv


def i_singularity():
    cv = Cv()
    for arm in range(2):
        for t in range(0, 300, 3):
            a = math.radians(t + 180 * arm)
            r = 3 + t / 300 * 12
            x, y = 16 + r * math.cos(a), 16 + r * math.sin(a) * 0.82
            c = PUR_L if t > 220 else PUR_M if t > 90 else PUR_D
            cv.disc(x, y, 1.6 - t / 300 * 0.7, c)
    cv.disc(16, 16, 6, PUR_K)
    cv.ring(16, 16, 5.2, 6.4, PUR_L)
    cv.set(13, 13, GOLD_W)
    cv.outline()
    return cv


def i_wormhole():
    cv = Cv()
    for cx, cy, s in ((9, 12, 1.0), (23, 20, 1.0)):
        cv.ellipse(cx, cy, 6.5 * s, 9 * s, PUR_D)
        cv.ellipse(cx, cy, 4.8 * s, 7.2 * s, PUR_K)
        cv.ellipse(cx, cy, 3 * s, 4.8 * s, PUR_X)
        cv.ellipse(cx - 1, cy - 1, 1.3, 2.2, PUR_M)
        for t in range(0, 360, 8):
            a = math.radians(t)
            if 200 < t < 320:
                cv.set(round(cx + 6 * math.cos(a) - 0.5), round(cy + 8.5 * math.sin(a) - 0.5), PUR_L)
    cv.line(13, 15, 19, 17, GOLD_P, 1.6)
    cv.poly([(19, 14.5), (22, 17.8), (17.5, 19.5)], GOLD_P)
    cv.outline()
    return cv


def i_starwand():
    cv = Cv()
    cv.line(4, 28, 11, 21, NAVY, 3.2)
    cv.line(4.5, 27, 10, 21.5, NAVY_L, 1.0)
    for t in (0.2, 0.55, 0.9):
        cv.disc(4 + 7 * t, 28 - 7 * t, 1.9, GOLD_R)
    cv.disc(3.2, 28.8, 1.8, PUR_L)
    cv.line(11, 21, 19, 13, GOLD, 2.0)
    cv.line(11, 20.5, 18.5, 13, GOLD_P, 1.0)
    cv.poly(star_pts(22.5, 9.5, 8.5, 3.6), GOLD_R)
    cv.poly(star_pts(22.5, 9.5, 8.5, 3.6), GOLD, keep=lambda x, y: x + y < 32)
    cv.disc(22.5, 9.5, 2.3, GOLD_W)
    sparkle(cv, 29, 20, 1, GOLD_P, GOLD_W)
    cv.outline()
    return cv


def i_starfall():
    cv = Cv()
    for (x, y, R) in ((22, 22, 6.5), (10, 15, 4.5), (24, 7, 3.6)):
        L = R * 2.4
        cv.line(x - L * 0.75, y - L, x, y, GOLD_P, max(1.0, R * 0.45))
        cv.line(x - L * 0.75, y - L, x - L * 0.3, y - L * 0.4, GOLD_W, 1.0)
        cv.poly(star_pts(x, y, R, R * 0.45), GOLD)
        cv.poly(star_pts(x, y, R, R * 0.45), GOLD_R, keep=lambda px, py: px + py > x + y + 1)
        cv.set(x, y, GOLD_W)
    cv.outline()
    return cv


def i_crown():
    cv = Cv()
    cv.poly([(5, 25), (27, 25), (28, 12), (22, 18), (16, 5), (10, 18), (4, 12)], ICE_C)
    cv.poly([(5, 25), (27, 25), (27, 21), (5, 21)], ICE_B)
    cv.line(16, 7, 16, 19, ICE_W)
    cv.line(5, 14, 7, 20, ICE_P)
    cv.line(27, 14, 25, 20, ICE_P)
    cv.disc(16, 22.8, 1.6, PERI)
    cv.disc(9.5, 23, 1.1, ICE_W)
    cv.disc(22.5, 23, 1.1, ICE_W)
    cv.outline()
    return cv


def i_hourglass():
    cv = Cv()
    cv.rect(7, 3, 25, 5, GOLD_R)
    cv.rect(7, 27, 25, 29, GOLD_R)
    cv.poly([(9, 6), (23, 6), (17, 16), (23, 26), (9, 26), (15, 16)], (190, 214, 240))
    cv.poly([(11, 8), (21, 8), (17, 14), (15, 14)], ICE_W)
    cv.poly([(10, 26), (22, 26), (16, 20)], ICE_C)
    cv.line(16, 15, 16, 21, ICE_W)
    cv.rect(7, 3, 25, 3, GOLD_P)
    cv.outline()
    return cv


def i_breath():
    cv = Cv()
    cv.poly([(3, 15), (29, 5), (31, 16), (29, 27)], ICE_B)
    cv.poly([(3, 15), (29, 8), (30.5, 16), (29, 24)], ICE_C)
    cv.poly([(3, 15), (28, 11.5), (28, 20)], ICE_P)
    cv.poly([(3, 15), (25, 14), (25, 17)], ICE_W)
    for x, y in ((20, 7), (26, 22), (14, 11), (17, 20), (29, 12), (23, 25)):
        cv.set(x, y, ICE_W)
    cv.disc(3, 15.5, 2.4, ICE_W)
    cv.outline()
    return cv


def i_icicle():
    cv = Cv()
    cv.rect(2, 3, 29, 5, ICE_B)
    cv.rect(2, 3, 29, 3, ICE_P)
    for x, L, w in ((7, 22, 3.2), (16, 26, 4.0), (24, 18, 3.0)):
        cv.poly([(x - w, 5), (x + w, 5), (x + 0.4, 5 + L)], ICE_C)
        cv.poly([(x - w, 5), (x, 5), (x + 0.4, 5 + L)], ICE_P)
        cv.line(x - w * 0.4, 6, x, 5 + L * 0.8, ICE_W)
    cv.outline()
    return cv


def i_wave_big():
    cv = Cv()
    for ox, s in ((-3, 0.75), (5, 1.0)):
        pts = [(2 + ox, 28), (28 + ox * 0.2, 28), (27 + ox * 0.2, 20), (25, 11 + 6 * (1 - s)), (20, 6 + 8 * (1 - s)),
               (14 + ox * 0.5, 9 + 6 * (1 - s)), (8 + ox, 18), (4 + ox, 24)]
        cv.poly(pts, ICE_B if s < 1 else ICE_C)
    cv.disc(22.5, 12, 3.2, ICE_D)
    cv.poly([(16, 7), (21, 6), (25.5, 10), (27.5, 14), (24.5, 12), (21.5, 8.5)], ICE_W)
    cv.rect(2, 27, 30, 28, ICE_W)
    for x, y in ((28, 5), (30, 9), (26, 3)):
        cv.set(x, y, ICE_W)
    cv.outline()
    return cv


def i_prison():
    cv = Cv()
    top = [(16, 4), (28, 10), (16, 16), (4, 10)]
    left = [(4, 10), (16, 16), (16, 29), (4, 23)]
    right = [(16, 16), (28, 10), (28, 23), (16, 29)]
    cv.poly(left, ICE_C)
    cv.poly(right, ICE_B)
    cv.poly(top, ICE_P)
    cv.line(16, 16, 16, 29, ICE_W)
    cv.line(5, 10, 16, 5, ICE_W)
    cv.line(9, 20, 12, 15, ICE_W)
    cv.line(20, 25, 24, 18, ICE_P)
    cv.line(21, 21, 25, 21, ICE_P)
    cv.outline()
    return cv


def i_core():
    cv = Cv()
    gem = [(16, 3), (26, 12), (16, 29), (6, 12)]
    cv.poly(gem, ICE_B)
    cv.poly([(16, 3), (26, 12), (16, 12)], ICE_C)
    cv.poly([(16, 3), (6, 12), (16, 12)], ICE_P)
    cv.poly([(6, 12), (16, 12), (16, 29)], ICE_C)
    cv.line(16, 4, 16, 27, ICE_W)
    cv.line(7, 12, 25, 12, ICE_W)
    sparkle(cv, 26, 25, 2, ICE_P, ICE_W)
    sparkle(cv, 5, 25, 1, ICE_P, ICE_W)
    cv.outline()
    return cv


def _arrow(cv, d, c, s, hi):
    # a chunky arrow pointing d (+1 right, -1 left)
    cx = 16
    body = [(cx - 9 * d, 13), (cx + 1 * d, 13), (cx + 1 * d, 7), (cx + 11 * d, 16), (cx + 1 * d, 25), (cx + 1 * d, 19), (cx - 9 * d, 19)]
    cv.poly(body, c)
    cv.poly(body, s, keep=lambda x, y: y >= 17)
    cv.line(cx - 8 * d, 13, cx + 0 * d, 13, hi)


def i_next():
    cv = Cv()
    _arrow(cv, 1, GREY_L, GREY, GREY_W)
    cv.outline()
    return cv


def i_prev():
    cv = Cv()
    _arrow(cv, -1, GREY_L, GREY, GREY_W)
    cv.outline()
    return cv


def i_back():
    cv = Cv()
    # a curved return arrow
    cv.ring(17, 17, 6.5, 10.5, GREY_L, keep=lambda x, y: not (x < 17 and y > 17))
    cv.ring(17, 17, 6.5, 10.5, GREY, keep=lambda x, y: x >= 17 and y > 18)
    cv.poly([(2, 17), (13, 17), (7.5, 25)], GREY_L)
    cv.ring(17, 17, 9.2, 10.5, GREY_W, keep=lambda x, y: y < 12)
    cv.outline()
    return cv


def i_close():
    cv = Cv()
    cv.line(8, 8, 24, 24, RED, 5.0)
    cv.line(24, 8, 8, 24, RED, 5.0)
    cv.line(8, 8, 24, 24, RED_L, 1.0)
    cv.line(24, 8, 9, 23, RED_L, 1.0)
    lit_below(cv, RED, RED, RED_D)
    cv.outline()
    return cv


def i_yes():
    cv = Cv()
    cv.line(6, 16, 13, 23, GRN, 5.0)
    cv.line(13, 23, 26, 8, GRN, 5.0)
    cv.line(6, 15, 13, 22, GRN_L, 1.0)
    cv.line(13, 22, 26, 7, GRN_L, 1.0)
    lit_below(cv, GRN, GRN, GRN_D)
    cv.outline()
    return cv


def i_reset():
    cv = Cv()
    cv.ring(16, 16, 7, 11, ICE_C, keep=lambda x, y: not (x > 16 and y < 12))
    cv.ring(16, 16, 9.8, 11, ICE_P, keep=lambda x, y: y < 16 and x <= 16)
    cv.ring(16, 16, 7, 8.2, ICE_B, keep=lambda x, y: y > 16)
    cv.poly([(16, 1), (25, 6), (16, 12)], ICE_C)
    cv.line(17, 3, 23, 6, ICE_W)
    cv.outline()
    return cv


def i_gear():
    cv = Cv()
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        cx, cy = 16 + 11.5 * math.cos(a), 16 + 11.5 * math.sin(a)
        cv.disc(cx, cy, 3.0, GREY)
    cv.disc(16, 16, 10.5, GREY)
    cv.disc(15, 15, 9.5, GREY_L, keep=lambda x, y: x + y < 30)
    cv.disc(16, 16, 4.5, PUR_K)
    cv.ring(16, 16, 4.5, 5.6, GREY_D)
    cv.outline()
    return cv


def i_help():
    cv = Cv()
    cv.disc(16, 16, 13.5, ICE_D)
    cv.disc(15, 15, 12.5, ICE_B, keep=lambda x, y: x + y < 31)
    cv.ring(16, 16, 12.2, 13.5, ICE_C, keep=lambda x, y: x + y < 26)
    q = ['.####.', '##..##', '....##', '...##.', '..##..', '..##..', '......', '..##..', '..##..']
    for j, row in enumerate(q):
        for i, ch in enumerate(row):
            if ch == '#':
                cv.rect(10 + i * 2, 6 + j * 2, 11 + i * 2, 7 + j * 2, ICE_W)
    cv.outline()
    return cv


def i_styles():
    cv = Cv()
    for (x, y, c, s) in ((9, 18, (ICE_P, ICE_C, ICE_B), 7), (23, 18, (GOLD_P, GOLD, GOLD_R), 7), (16, 11, (PUR_L, PUR_M, PUR_D), 8)):
        g = [(x, y - s), (x + s * 0.8, y), (x, y + s), (x - s * 0.8, y)]
        cv.poly(g, c[1])
        cv.poly([(x, y - s), (x - s * 0.8, y), (x, y)], c[0])
        cv.poly([(x, y), (x + s * 0.8, y), (x, y + s)], c[2])
    cv.outline()
    return cv


def i_bosses():
    cv = Cv()
    # a horned ice skull, front view
    cv.poly([(10, 9), (4, 1), (3, 4), (8, 12)], ICE_C)
    cv.poly([(22, 9), (28, 1), (29, 4), (24, 12)], ICE_C)
    sk = [(7, 13), (10, 8), (16, 6), (22, 8), (25, 13), (24, 21), (20, 24), (19, 29), (13, 29), (12, 24), (8, 21)]
    cv.poly(sk, IVORY)
    cv.poly(sk, IVORY_S, keep=lambda x, y: y > 20)
    cv.poly([(10, 15), (14, 14), (14, 18), (11, 18)], PUR_X)
    cv.poly([(22, 15), (18, 14), (18, 18), (21, 18)], PUR_X)
    cv.set(12, 16, PERI)
    cv.set(19, 16, PERI)
    cv.rect(15, 20, 17, 21, LAV_D)
    for x in (13, 15, 17, 19):
        cv.set(x, 26, LAV_D)
    cv.outline()
    return cv


def i_emblem():
    cv = Cv()
    for k in range(12):
        a = math.radians(15 + 30 * k)
        L = 14.5 if k % 2 == 0 else 11.5
        cv.line(16 + 6 * math.cos(a), 16 + 6 * math.sin(a), 16 + L * math.cos(a), 16 + L * math.sin(a), GOLD, 2.0)
    cv.disc(16, 16, 7.5, GOLD_R)
    cv.disc(15, 15, 6.2, GOLD, keep=lambda x, y: x + y < 31)
    cv.disc(16, 16, 3.2, ICE_W)
    cv.disc(16, 16, 1.6, ICE_C)
    cv.outline()
    return cv


# --- stat categories
def i_damage():
    cv = Cv()
    cv.line(6, 26, 24, 8, GREY_L, 3.5)
    cv.line(6.5, 25, 24, 7.5, GREY_W, 1.0)
    cv.poly([(22, 6), (27, 4), (26, 10)], GREY_W)
    cv.line(4, 21, 11, 28, GOLD_R, 2.4)
    cv.line(2, 30, 6, 26, NAVY, 2.6)
    cv.outline()
    return cv


def i_timing():
    cv = Cv()
    cv.disc(16, 16, 12.5, GOLD_R)
    cv.disc(16, 16, 10.5, GREY_W)
    cv.disc(15, 15, 9.5, (255, 255, 255), keep=lambda x, y: x + y < 27)
    for k in range(12):
        a = math.radians(30 * k)
        cv.set(round(16 + 8.5 * math.cos(a) - 0.5), round(16 + 8.5 * math.sin(a) - 0.5), GREY)
    cv.line(16, 16, 16, 8.5, NAVY, 1.6)
    cv.line(16, 16, 21.5, 19, NAVY, 1.6)
    cv.disc(16, 16, 1.4, RED)
    cv.outline()
    return cv


def i_movement():
    cv = Cv()
    cv.poly([(6, 27), (10, 16), (18, 7), (27, 4), (25, 12), (18, 20), (10, 24)], GREY_W)
    cv.poly([(6, 27), (18, 20), (25, 12), (27, 4), (24, 12), (16, 19)], GREY_L)
    cv.line(5, 28, 22, 9, GREY, 1.0)
    for k in range(4):
        cv.line(11 + k * 3, 21 - k * 3, 8 + k * 3, 17 - k * 3, GREY_L)
    cv.outline()
    return cv


def i_projectiles():
    cv = Cv()
    cv.line(5, 27, 23, 9, GOLD_R, 2.0)
    cv.poly([(21, 6), (28, 4), (26, 11)], GREY_L)
    cv.poly([(21, 6), (28, 4), (24.5, 7.5)], GREY_W)
    cv.poly([(4, 22), (8, 24), (10, 28), (6, 28), (3, 25)], RED)
    cv.poly([(8, 26), (10, 29), (4, 29)], RED_D)
    cv.outline()
    return cv


def i_status():
    cv = Cv()
    cv.disc(16, 16, 12, ICE_B)
    cv.disc(15, 15, 11, ICE_C, keep=lambda x, y: x + y < 30)
    for k in range(3):
        a = math.radians(90 + 120 * k)
        cv.line(16, 16, 16 + 8 * math.cos(a), 16 - 8 * math.sin(a), ICE_W, 2.0)
        cv.line(16, 16, 16 - 8 * math.cos(a), 16 + 8 * math.sin(a), ICE_W, 2.0)
    cv.disc(16, 16, 2, ICE_D)
    cv.outline()
    return cv


def i_range():
    cv = Cv()
    cv.disc(16, 16, 13, RED)
    cv.disc(16, 16, 10, GREY_W)
    cv.disc(16, 16, 7, RED)
    cv.disc(16, 16, 4, GREY_W)
    cv.disc(16, 16, 2, RED_D)
    cv.ring(16, 16, 11.8, 13, RED_D, keep=lambda x, y: x + y > 32)
    cv.outline()
    return cv


def i_general():
    cv = Cv()
    for y, k in ((8, 20), (16, 9), (24, 15)):
        cv.rect(5, y - 1, 27, y + 1, GREY_D)
        cv.rect(5, y - 1, 27, y - 1, GREY)
        cv.disc(k + 0.5, y + 0.5, 3.4, ICE_C)
        cv.disc(k, y, 1.6, ICE_W)
    cv.outline()
    return cv


def _pill(cv, on):
    c, s = (GRN, GRN_D) if on else (GREY, GREY_D)
    cv.disc(10, 16, 7, c)
    cv.disc(22, 16, 7, c)
    cv.rect(10, 9, 22, 22, c)
    cv.rect(10, 20, 22, 22, s)
    kx = 22 if on else 10
    cv.disc(kx, 16, 5.2, GREY_W)
    cv.disc(kx - 1, 15, 3, (255, 255, 255))


def i_toggle_on():
    cv = Cv()
    _pill(cv, True)
    cv.outline()
    return cv


def i_toggle_off():
    cv = Cv()
    _pill(cv, False)
    cv.outline()
    return cv


ICONS = {
    # styles and the boss
    'cryo': i_cryo, 'cosmic': i_cosmic, 'starlit': i_starlit, 'borelius': i_borelius,
    # abilities and boss sections
    'rupture': i_rupture, 'brittle': i_brittle, 'gravity': i_gravity, 'singularity': i_singularity,
    'wormhole': i_wormhole, 'starwand': i_starwand, 'starfall': i_starfall,
    'crown': i_crown, 'hourglass': i_hourglass, 'breath': i_breath, 'icicle': i_icicle, 'wave': i_wave_big,
    'prison': i_prison, 'core': i_core,
    # navigation and utilities
    'next': i_next, 'prev': i_prev, 'back': i_back, 'close': i_close, 'yes': i_yes, 'reset': i_reset,
    'gear': i_gear, 'help': i_help, 'styles': i_styles, 'bosses': i_bosses, 'emblem': i_emblem,
    # stat categories
    'damage': i_damage, 'timing': i_timing, 'movement': i_movement, 'projectiles': i_projectiles,
    'status': i_status, 'range': i_range, 'general': i_general, 'toggle_on': i_toggle_on, 'toggle_off': i_toggle_off,
}


# ------------------------------------------------------------------ backgrounds
BG = dict(edge=hexc('05070D'), panel=hexc('131A2C'), hi=hexc('2C3858'), lo=hexc('0B0F1B'),
          title=hexc('1A2442'), accent=hexc('79D5F5'), accent2=hexc('9B6BEA'), gold=hexc('EFB735'),
          card=hexc('18213A'), card_hi=hexc('263254'), well=hexc('0C1120'), well_lo=hexc('070A14'),
          well_hi=hexc('2A3657'), inv=hexc('1B2338'), label=hexc('8E9BBE'))


def _well(cv, x, y, faint=False):
    """An inset 18x18 slot frame with its top-left corner at (x, y)."""
    cv.rect(x, y, x + 17, y + 17, BG['well'] if not faint else BG['card'])
    cv.rect(x, y, x + 16, y, BG['well_lo'])
    cv.rect(x, y, x, y + 16, BG['well_lo'])
    cv.rect(x + 1, y + 17, x + 17, y + 17, BG['well_hi'])
    cv.rect(x + 17, y + 1, x + 17, y + 17, BG['well_hi'])


def background(rows):
    W, H = 176, 114 + 18 * rows
    cv = Cv(W, H)
    # the panel: outline, bevel, rounded corners
    cv.rect(0, 0, W - 1, H - 1, BG['panel'])
    cv.rect(1, 1, W - 2, 1, BG['hi'])
    cv.rect(1, 1, 1, H - 2, BG['hi'])
    cv.rect(2, H - 2, W - 2, H - 2, BG['lo'])
    cv.rect(W - 2, 2, W - 2, H - 2, BG['lo'])
    for x in range(W):
        cv.set(x, 0, BG['edge'])
        cv.set(x, H - 1, BG['edge'])
    for y in range(H):
        cv.set(0, y, BG['edge'])
        cv.set(W - 1, y, BG['edge'])
    for (x, y) in ((0, 0), (1, 0), (0, 1), (W - 1, 0), (W - 2, 0), (W - 1, 1), (0, H - 1), (1, H - 1), (0, H - 2),
                   (W - 1, H - 1), (W - 2, H - 1), (W - 1, H - 2)):
        cv.p.pop((x, y), None)
    for (x, y) in ((1, 1), (W - 2, 1), (1, H - 2), (W - 2, H - 2)):
        cv.set(x, y, BG['edge'])
    # the title bar, with an ice-to-violet rule under it and the HELIOS sun at its right
    cv.rect(3, 3, W - 4, 15, BG['title'])
    for x in range(3, W - 3):
        t = (x - 3) / (W - 7)
        c = tuple(int(BG['accent'][i] * (1 - t) + BG['accent2'][i] * t) for i in range(3))
        cv.set(x, 16, c)
    sx, sy = W - 13, 9
    for k in range(8):
        a = math.radians(45 * k)
        cv.set(round(sx + 4.6 * math.cos(a)), round(sy + 4.6 * math.sin(a)), BG['gold'])
    for y in range(sy - 2, sy + 3):
        for x in range(sx - 2, sx + 3):
            if (x - sx) ** 2 + (y - sy) ** 2 <= 5:
                cv.set(x, y, hexc('FFD54F'))
    cv.set(sx, sy, hexc('FFF8E1'))
    # row 0: the header strip (only its centre slot, the emblem, has a well)
    if rows >= 3:
        cv.rect(3, 17, W - 4, 34, BG['title'])
        _well(cv, 7 + 18 * 4, 17)
        for x in range(10, 7 + 18 * 4 - 4):
            if x % 4 == 0:
                cv.set(x, 26, BG['hi'])
        for x in range(7 + 18 * 5 + 4, W - 10):
            if x % 4 == 0:
                cv.set(x, 26, BG['hi'])
        # content card: rows 1 .. rows-2, columns 1..7 have wells
        y0, y1 = 17 + 18, 17 + 18 * (rows - 1) - 1
        cv.rect(5, y0 + 1, W - 6, y1, BG['card'])
        cv.rect(5, y0 + 1, W - 6, y0 + 1, BG['card_hi'])
        for r in range(1, rows - 1):
            for c in range(1, 8):
                _well(cv, 7 + 18 * c, 17 + 18 * r)
        # footer: the button positions
        yf = 17 + 18 * (rows - 1)
        cv.rect(3, yf, W - 4, yf + 17, BG['title'])
        for c in (1, 3, 4, 5, 7):
            _well(cv, 7 + 18 * c, yf)
    else:
        for r in range(rows):
            for c in range(9):
                _well(cv, 7 + 18 * c, 17 + 18 * r)
    # the player's inventory: its own slightly lighter panel and a label plate
    yi = 17 + 18 * rows + 3
    cv.rect(4, yi, W - 5, H - 5, BG['inv'])
    cv.rect(4, yi, W - 5, yi, BG['hi'])
    ly = H - 96
    cv.rect(6, ly, 56, ly + 10, BG['label'])
    cv.rect(6, ly + 10, 56, ly + 10, BG['lo'])
    y_inv = 103 + (rows - 4) * 18
    for r in range(3):
        for c in range(9):
            _well(cv, 7 + 18 * c, y_inv + 18 * r - 1)
    for c in range(9):
        _well(cv, 7 + 18 * c, y_inv + 58 - 1)
    return cv


BG_FIRST = 0xE200
SP_BACK, SP_RET = 0xF801, 0xF802


def font_json():
    prov = [{'type': 'space', 'advances': {chr(SP_BACK): -8, chr(SP_RET): -169}}]
    for rows in range(1, 7):
        prov.append({'type': 'bitmap', 'file': f'{NS}:font/gui/bg{rows}.png', 'ascent': 13,
                     'height': 114 + 18 * rows, 'chars': [chr(BG_FIRST + rows - 1)]})
    return {'providers': prov}


def _png(im):
    import io
    b = io.BytesIO()
    im.save(b, 'PNG', optimize=True)
    return b.getvalue()


def build(pack):
    for name, fn in ICONS.items():
        pack.files[f'assets/{NS}/textures/item/gui/{name}.png'] = _png(fn().img())
        pack.files[f'assets/{NS}/models/item/gui/{name}.json'] = json.dumps(
            {'parent': 'minecraft:item/generated', 'textures': {'layer0': f'{NS}:item/gui/{name}'}}).encode()
        pack.files[f'assets/{NS}/items/gui/{name}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/gui/{name}'}}).encode()
    for rows in range(1, 7):
        pack.files[f'assets/{NS}/textures/font/gui/bg{rows}.png'] = _png(background(rows).img())
    pack.files[f'assets/{NS}/font/gui.json'] = json.dumps(font_json(), indent=1, ensure_ascii=True).encode()


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    names = list(ICONS)
    cols = 8
    S = 6
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new('RGBA', (cols * (32 * S + 16) + 16, rows * (32 * S + 40) + 16), (19, 26, 44, 255))
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for i, n in enumerate(names):
        x, y = 16 + (i % cols) * (32 * S + 16), 16 + (i // cols) * (32 * S + 40)
        im = ICONS[n]().img(S)
        sheet.alpha_composite(im, (x, y))
        d.text((x, y + 32 * S + 4), n, fill=(220, 230, 255, 255))
    sheet.save(os.path.join(out, 'gui_icons_x6.png'))
    for r in (3, 6):
        background(r).img(3).save(os.path.join(out, f'gui_bg{r}_x3.png'))
    print('icons', len(names))
