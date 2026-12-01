"""Helios ability HUD: two decorated progress bars drawn in the action bar.

Everything is one bitmap font, helios:hud. The server sends an action-bar
JSON component in that font with shadow_color 0 (no drop shadow) and lays
the pieces out with space glyphs (negative widths move left).

Textures are drawn at 2x and displayed at 1x (each glyph's `height` is half
its texture height), so one GUI pixel holds 2 x 2 texels: crisp at GUI
scales 2 and 4, slightly uneven at 3. Bitmap advance = round(texture width
x 0.5) + 1, so every texture is an even number of texels wide.

Positions are in quarter GUI pixels: space glyphs move by +-2^k and by
+-0.5 / +-0.25 px, and the client draws glyphs at fractional positions, so
the strip's leading edge has 360 positions across the 90 px interior.

One bar, left to right (mirrored in helios_core.sk):
    frame (104 px, pointed end caps, recessed channel)
    back to the channel (x 7)
    strip: whole px as 1/2/4/.../64 px segments, each followed by a -1 space,
           plus the fraction as a 1 px segment drawn (1 - fraction) px back;
           grey with a vertical gradient, tinted with the ability colour
    leading-edge highlight (1 px), glass channel overlay (90 px),
    READY glow (90 px) and shine (6 px), the 16 px icon at x 44, then x 105.
Glyph chars (private use area):
    U+E000..E007 space -1 .. -128   U+E008 -0.5  U+E009 -0.25
    U+E010..E017 space +1 .. +128   U+E018 +0.5  U+E019 +0.25
    U+E100 frame   U+E110..E116 strip 1,2,4,..,64 px   U+E118 edge
    U+E119 shine   U+E11A channel overlay   U+E11B READY glow
    U+E200 + 2i icon i, U+E201 + 2i its brighter variant
Icon order (index a style registers with heliosRegisterAbilityHud):
    0 rupture  1 brittle  2 singularity  3 wormhole  4 starwand  5 starfall
Append new icons at the end; never reorder.
"""
import json, math
from .common import NAMESPACE

S = 2                              # texels per GUI pixel
FRAME_W, FRAME_H = 104, 10         # GUI px
X0, INNER_W = 7, 90
ICON = 16
ASCENT = 8                         # frame top sits 8 px above the baseline
STRIP_H = 6
SEGMENTS = [1, 2, 4, 8, 16, 32, 64]

def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def hexc(s):
    s = s.lstrip('#')
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))

def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

CLEAR = (0, 0, 0, 0)
OUTLINE = (10, 9, 15)


class Img:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [CLEAR] * (w * h)

    def set(self, x, y, rgb, a=255):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = tuple(int(c) for c in rgb[:3]) + (int(a),)

    def get(self, x, y):
        return self.px[y * self.w + x]

    def blend(self, x, y, rgb, a):
        """Paints rgb with alpha a (0-255) over what is there."""
        x, y = int(x), int(y)
        if not (0 <= x < self.w and 0 <= y < self.h) or a <= 0:
            return
        r, g, b, da = self.get(x, y)
        if da == 0:
            self.set(x, y, rgb, a)
            return
        t = a / 255
        out_a = a + da * (1 - t)
        c = tuple((rgb[i] * a + (r, g, b)[i] * da * (1 - t)) / out_a for i in range(3))
        self.set(x, y, c, out_a)

    def outline(self, rgb=OUTLINE, min_alpha=200):
        """A 1-texel dark outline round every solid texel (8-neighbour)."""
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.get(x, y)[3] != 0:
                    continue
                hit = False
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        nx, ny = x + dx, y + dy
                        if 0 <= nx < self.w and 0 <= ny < self.h and self.get(nx, ny)[3] >= min_alpha:
                            hit = True
                if hit:
                    add.append((x, y))
        for x, y in add:
            self.set(x, y, rgb)

    def pin_width(self):
        """A bitmap glyph is as wide as its rightmost non-clear column: an
        all-but-invisible texel pins every glyph to its full width."""
        col = self.w - 1
        if all(self.get(col, y)[3] == 0 for y in range(self.h)):
            self.set(col, self.h - 1, (0, 0, 0), 1)

    def png(self):
        return _png(self.w, self.h, self.px)


# ---------------------------------------------------------------------
#  Frame: dark steel, pointed caps with an inset gem, rivets, recessed channel
# ---------------------------------------------------------------------
STEEL_HI2, STEEL_HI, STEEL, STEEL_MID = hexc('D2D0E0'), hexc('A7A4BA'), hexc('7F7C93'), hexc('625F75')
STEEL_LO, STEEL_DK, STEEL_DK2 = hexc('484558'), hexc('353343'), hexc('26242F')
GEM_HI, GEM, GEM_DK = hexc('B9C8F5'), hexc('5D6FB0'), hexc('2D3766')
CH_TOP, CH_SHADOW, CH, CH_LOW, CH_LIP = hexc('050408'), hexc('0B0A10'), hexc('14121B'), hexc('1B1824'), hexc('2B2836')

def frame():
    W, H = FRAME_W * S, FRAME_H * S          # 208 x 20
    im = Img(W, H)
    cap = 6 * S                              # 12 texels per cap (gui x 0..5)
    mid = (H - 1) / 2                        # 9.5
    cx0, cx1 = X0 * S, (X0 + INNER_W) * S    # channel texels 14 .. 193
    for x in range(W):
        e = min(x, W - 1 - x)                # texels from the nearest tip
        left = x < W / 2
        if e < cap - 2:
            # the pointed cap: an arrowhead widening from the tip
            half = 1.2 + e * (mid + 0.5 - 1.2) / (cap - 3)
            for y in range(H):
                dy = abs(y - mid)
                if dy > half:
                    continue
                if dy > half - 1 or e == 0:
                    im.set(x, y, OUTLINE)
                    continue
                upper = y < mid
                t = dy / max(half, 1)
                c = mix(STEEL_HI, STEEL_MID, t) if upper else mix(STEEL_LO, STEEL_DK2, t)
                if upper and dy > half - 2:
                    c = STEEL_HI2                    # bright bevel on the upper edge
                if not upper and dy > half - 2:
                    c = STEEL_DK2
                im.set(x, y, c)
            # the inset gem
            gx = 5.5
            for y in range(H):
                d = abs(e - gx) + abs(y - mid) * 0.9
                if d <= 2.6:
                    c = GEM_DK if d > 1.9 else (GEM_HI if (y < mid and e < gx) else GEM)
                    im.set(x, y, c)
            continue
        if e < cap:
            # the collar between cap and channel
            for y in range(H):
                if y in (0, H - 1):
                    im.set(x, y, OUTLINE)
                elif e == cap - 2:
                    im.set(x, y, STEEL_HI2 if y < mid else STEEL_MID)
                else:
                    im.set(x, y, STEEL if y < mid else STEEL_LO)
            continue
        # the long body: steel bands above and below the channel
        for y in range(H):
            if y == 0 or y == H - 1:
                c = OUTLINE
            elif y == 1:
                c = STEEL_HI2
            elif y == 2:
                c = STEEL_HI
            elif y == 3:
                c = STEEL_DK                          # the channel's upper lip
            elif y == H - 2:
                c = STEEL_DK2
            elif y == H - 3:
                c = STEEL_LO
            elif y == H - 4:
                c = STEEL_MID                         # the channel's lower lip catches light
            elif x in (cx0 - 1, cx1):
                c = OUTLINE                           # channel ends
            else:
                ry = y - 4                            # channel rows 0..11
                c = [CH_TOP, CH_SHADOW, CH, CH, CH, CH, CH_LOW, CH_LOW, CH_LOW, CH_LOW, CH_LIP, CH_LIP][ry]
            im.set(x, y, c)
    # rivets along the top band, a fine engraved groove on the bottom band
    for x in range(cx0 + 10, cx1 - 8, 22):
        im.set(x, 1, hexc('ECEAF5'))
        im.set(x + 1, 1, STEEL_HI2)
        im.set(x, 2, STEEL_HI2)
        im.set(x + 1, 2, STEEL_MID)
    for x in range(cx0 + 2, cx1 - 2):
        if (x // 3) % 2 == 0:
            im.set(x, H - 3, mix(STEEL_LO, STEEL_DK, 0.6))
    # the channel must be exactly gui x 7 .. 96 (texels 14 .. 193)
    assert im.get(cx0, 9)[:3] == CH and im.get(cx1 - 1, 9)[:3] == CH
    assert im.get(cx0 - 1, 9)[:3] == OUTLINE and im.get(cx1, 9)[:3] == OUTLINE
    return im

# the strip: grey, tinted by the text colour (multiplied). 12 texel rows:
# a bright top highlight, a light upper body, a slow fall, a dark lower edge
STRIP_ROWS = [255, 250, 238, 226, 216, 208, 200, 191, 180, 166, 138, 104]

def strip(w):
    im = Img(w * S, STRIP_H * S)
    for y, g in enumerate(STRIP_ROWS):
        for x in range(w * S):
            im.set(x, y, (g, g, g))
    return im

def edge():
    """The leading edge while draining: a bright core with a soft fall-off."""
    im = Img(1 * S, STRIP_H * S)
    for y in range(STRIP_H * S):
        a = 230 if 1 <= y <= 9 else 140
        im.set(0, y, (255, 255, 255), a * 0.55)
        im.set(1, y, (235, 250, 255), a)
    return im

def channel():
    """Glass over the whole channel: a top glint, an inner shadow at the
    bottom and both ends, and a few faint diagonal reflections."""
    w, h = INNER_W * S, STRIP_H * S
    im = Img(w, h)
    for x in range(w):
        im.blend(x, 0, (255, 255, 255), 70)
        im.blend(x, 1, (255, 255, 255), 34)
        im.blend(x, h - 1, (0, 0, 0), 70)
        im.blend(x, h - 2, (0, 0, 0), 26)
    for y in range(h):
        for x, a in ((0, 90), (1, 45), (w - 1, 90), (w - 2, 45)):
            im.blend(x, y, (0, 0, 0), a)
    for x0 in range(18, w - 12, 46):
        for k in range(5):
            im.blend(x0 + k, 2 + k, (255, 255, 255), 30)
            im.blend(x0 + k + 1, 2 + k, (255, 255, 255), 18)
    im.pin_width()
    return im

def glow():
    """The READY glow over the strip: brightest in the middle rows."""
    w, h = INNER_W * S, STRIP_H * S
    im = Img(w, h)
    for y in range(h):
        a = [70, 90, 105, 110, 110, 105, 95, 85, 70, 55, 40, 25][y]
        for x in range(w):
            im.set(x, y, (255, 255, 255), a)
    return im

def shine():
    im = Img(6 * S, STRIP_H * S)
    prof = [20, 50, 95, 150, 200, 225, 225, 200, 150, 95, 50, 20]
    for x, a in enumerate(prof):
        for y in range(STRIP_H * S):
            im.set(x, y, (255, 255, 255), a * (1.0 if y > 0 else 1.1) if y > 0 else min(255, a + 30))
    return im


# ---------------------------------------------------------------------
#  Icons: 32 x 32 texels (16 GUI px). Shapes are sampled 4 x 4 per texel
#  and kept where they cover more than half, so edges stay crisp.
# ---------------------------------------------------------------------
N = ICON * S

def _cover(fn, x, y):
    n = 0
    for i in range(4):
        for j in range(4):
            if fn(x + (i + 0.5) / 4, y + (j + 0.5) / 4):
                n += 1
    return n / 16

def paint(im, fn, colour_at, thresh=0.5, alpha=255):
    for y in range(N):
        for x in range(N):
            if _cover(fn, x, y) > thresh:
                c = colour_at(x + 0.5, y + 0.5)
                if len(c) == 4:
                    im.blend(x, y, c[:3], c[3])
                else:
                    im.blend(x, y, c, alpha)

def star_poly(cx, cy, r_out, r_in, rot=-90):
    pts = []
    for k in range(10):
        r = r_out if k % 2 == 0 else r_in
        a = math.radians(rot + 36 * k)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def in_poly(pts, x, y):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside

def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy), t

def side(ax, ay, bx, by, px, py):
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax)

def sparkle(im, x, y, rgb, r=1):
    """A tiny four-pointed glint."""
    im.set(x, y, (255, 255, 255))
    for d in range(1, r + 1):
        a = 200 if d == 1 else 110
        for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
            im.blend(x + dx, y + dy, rgb, a)

FROST, PALE, CYAN, ICE, DEEP = (hexc(c) for c in ('F2FBFF', 'BFEAFF', '79D5F5', '459AC7', '286B96'))
ABYSS = hexc('173F5E')
GOLD_W, GOLD_P, GOLD, GOLD_R, AMBER = (hexc(c) for c in ('FFF8E1', 'FFF1A6', 'FFD54F', 'EFB735', 'D99424'))
NAVY, NAVY_HI, NAVY_DK = hexc('25366E'), hexc('3F57A3'), hexc('141C3D')
VIO_HI, VIO, VIO_MID, VIO_DK, VIO_DEEP = (hexc(c) for c in ('E6D6FF', 'B98AFF', '8D4FE6', '5B24A8', '2C0D5C'))
LAV = hexc('D8CBFF')


def icon_rupture():
    """A curling ice wave breaking to the left, foam on the crest."""
    im = Img(N, N)
    spine = [(29.2, 29.0), (27.0, 20.4), (24.3, 12.6), (20.2, 6.6), (14.6, 4.0), (9.2, 5.6),
             (6.0, 9.6), (6.2, 14.6), (9.4, 16.8), (12.6, 15.2)]
    lens = [math.dist(spine[i], spine[i + 1]) for i in range(len(spine) - 1)]
    total = sum(lens)
    def nearest(x, y):
        best, along, bi = (1e9, 0.0), 0.0, 0
        for i in range(len(spine) - 1):
            d, t = seg_dist(x, y, *spine[i], *spine[i + 1])
            if d < best[0]:
                best = (d, (along + t * lens[i]) / total)
                bi = i
            along += lens[i]
        sgn = side(*spine[bi], *spine[bi + 1], x, y)
        return best[0], best[1], sgn
    def width(t):
        return 5.8 * (1 - t) ** 0.9 + 1.4 * t
    def under(x, y):
        return 21.0 <= y <= 29.0 and 12.0 <= x <= 30.4 and y >= 29.0 - (x - 12.0) * 0.95
    def body(x, y):
        d, t, _ = nearest(x, y)
        return d <= width(t) or under(x, y)
    def colour(x, y):
        d, t, sgn = nearest(x, y)
        if d > width(t):
            # the body of water under the curl: darker downward, a few streaks
            if int(y) in (24, 27) and x > 15:
                return ICE
            return mix(DEEP, ABYSS, (y - 21) / 8)
        outer = sgn > 0                             # outside of the curl
        k = d / width(t)
        if t > 0.40 and outer and k > 0.55:
            return FROST                            # foam along the crest
        if t > 0.40 and outer:
            return PALE
        if t > 0.80:
            return PALE if k < 0.6 else FROST       # the falling lip
        if t > 0.40:
            return mix(CYAN, ICE, k)                # inside of the curl
        return mix(ICE, DEEP, (y - 10) / 18)        # the rising face
    paint(im, body, colour)
    # the tube: the dark hollow inside the curl
    paint(im, lambda x, y: math.hypot(x - 12.4, y - 11.0) <= 2.6, lambda x, y: ABYSS)
    paint(im, lambda x, y: math.hypot(x - 12.4, y - 11.0) <= 1.2, lambda x, y: DEEP)
    for x, y in ((2, 18), (3, 21), (1, 15), (4, 24), (17, 1)):   # spray
        im.set(x, y, FROST)
    im.set(5, 19, PALE)
    im.outline()
    return im

def icon_brittle():
    """A faceted ice shard pointing up-right, with two small crystals at its base."""
    im = Img(N, N)
    tip, base = (29.0, 3.0), (6.0, 26.0)
    def main(x, y):
        d, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        w = 5.6 * (1 - t) ** 0.75 if t > 0.05 else 4.6
        return d <= w + 0.3 * (t < 0.95)
    def main_col(x, y):
        s = side(base[0], base[1], tip[0], tip[1], x, y)
        _, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        if s < -3.0:
            return mix(PALE, FROST, t)               # lit facet
        if s < 0:
            return mix(CYAN, PALE, t)                # upper bevel
        if s < 3.0:
            return mix(ICE, CYAN, t * 0.7)           # lower bevel
        return mix(DEEP, ICE, t)                     # shaded facet
    paint(im, main, main_col)
    # a bright ridge along the spine, frost specks inside
    for k in range(4, 28):
        t = k / 30
        x = base[0] + (tip[0] - base[0]) * t
        y = base[1] + (tip[1] - base[1]) * t
        im.blend(int(x), int(y), FROST, 150)
    for x, y in ((14, 17), (19, 12), (11, 22)):
        im.blend(x, y, FROST, 170)
    # small crystals at the base
    for (bx, by, tx, ty, w) in ((3.0, 29.0, 4.0, 19.0, 2.1), (6.5, 30.0, 13.5, 24.5, 1.8)):
        paint(im, lambda x, y, bx=bx, by=by, tx=tx, ty=ty, w=w: seg_dist(x, y, bx, by, tx, ty)[0] <= w * (1 - seg_dist(x, y, bx, by, tx, ty)[1] * 0.8),
              lambda x, y, bx=bx, by=by, tx=tx, ty=ty: PALE if side(bx, by, tx, ty, x, y) < 0 else ICE)
    im.outline()
    sparkle(im, 29, 3, PALE)
    return im

def icon_singularity():
    """A pitch-black core with a violet photon rim inside a thin tilted ring."""
    im = Img(N, N)
    cx, cy, rc = 16.0, 16.0, 8.6
    tilt = math.radians(-14)
    def rpos(x, y):
        dx, dy = x - cx, y - cy
        return dx * math.cos(tilt) + dy * math.sin(tilt), -dx * math.sin(tilt) + dy * math.cos(tilt)
    def ring(x, y):
        u, v = rpos(x, y)
        e = (u / 15.2) ** 2 + (v / 5.0) ** 2
        return 0.70 <= e <= 1.0
    def ring_col(x, y):
        u, v = rpos(x, y)
        t = (u + 15.2) / 30.4                    # left -> right
        c = mix(VIO_HI, VIO_MID, t)
        if v < 0:
            c = mix(c, VIO_DK, 0.35)              # the far side is dimmer
        return c
    paint(im, lambda x, y: ring(x, y) and rpos(x, y)[1] < 0, ring_col)
    def core_col(x, y):
        r = math.hypot(x - cx, y - cy)
        if r > rc - 1.1:
            # the photon rim: bright top-left, fading round to the bottom-right
            lit = ((cx - x) + (cy - y)) / (2 * rc)
            return mix(VIO_DK, VIO, 0.5 + lit)
        return (3, 2, 6)
    paint(im, lambda x, y: math.hypot(x - cx, y - cy) <= rc, core_col)
    paint(im, lambda x, y: ring(x, y) and rpos(x, y)[1] >= 0, ring_col)
    im.outline()
    sparkle(im, 4, 19, VIO_HI)
    im.set(23, 22, GOLD)                          # a hot spark on the ring
    im.set(9, 9, VIO_HI)
    return im

def icon_wormhole():
    """An upright oval portal: bright rim, two swirling arms, a dark eye."""
    im = Img(N, N)
    cx, cy, rx, ry = 16.0, 16.0, 11.0, 15.0
    def oval(x, y, k=1.0):
        return ((x - cx) / (rx * k)) ** 2 + ((y - cy) / (ry * k)) ** 2 <= 1
    def col(x, y):
        r = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
        if r > 0.82:
            lit = ((cx - x) / rx + (cy - y) / ry) / 2
            return mix(VIO_MID, VIO_HI, 0.45 + lit)          # the rim
        if r > 0.74:
            return VIO_DEEP                                  # inner edge of the rim
        a = math.atan2((y - cy) / ry, (x - cx) / rx)
        arm = math.sin(2 * a + 9.0 * r)                      # two spiral arms
        base = mix(hexc('120426'), VIO_DK, r / 0.74)
        if arm > 0.55:
            return mix(base, VIO, 0.75 * (r / 0.74))
        if arm > 0.2:
            return mix(base, VIO_MID, 0.4 * (r / 0.74))
        return base
    paint(im, oval, col)
    im.outline()
    sparkle(im, 16, 16, LAV)
    for x, y in ((9, 6), (24, 26), (6, 20)):
        im.set(x, y, VIO_HI)
    return im

def shaded_star(im, cx, cy, r_out, r_in, rot, light=(-0.6, -0.8)):
    """A bevelled five-pointed star: each point split into a lit and a
    shaded half, a warm-white heart, amber on the shaded edges."""
    pts = star_poly(cx, cy, r_out, r_in, rot)
    def col(x, y):
        a = math.degrees(math.atan2(y - cy, x - cx))
        rel = (a - rot) % 72                        # 0 = on a point's axis
        k = int(((a - rot) % 360) // 72)
        point = math.radians(rot + 72 * k + (0 if rel < 36 else 72))
        # which half of its point the texel is on, and whether that half faces the light
        nx, ny = -math.sin(point), math.cos(point)
        s = (x - cx) * nx + (y - cy) * ny
        facing = (nx * light[0] + ny * light[1]) * (1 if s < 0 else -1)
        r = math.hypot(x - cx, y - cy)
        if r < r_in * 0.55:
            return GOLD_W
        if facing > 0:
            return mix(GOLD_P, GOLD, r / r_out)
        return mix(GOLD_R, AMBER, r / r_out)
    paint(im, lambda x, y: in_poly(pts, x, y), col)
    return pts

def icon_starwand():
    """A slender navy wand with gold bands and cap, a bevelled gold star at its tip."""
    im = Img(N, N)
    a, b = (3.2, 29.0), (17.5, 14.8)
    def wand(x, y):
        d, t = seg_dist(x, y, *a, *b)
        return d <= 1.9 - 0.5 * t
    def wand_col(x, y):
        d, t = seg_dist(x, y, *a, *b)
        lit = side(*a, *b, x, y) < 0
        if 0.30 < t < 0.38 or 0.62 < t < 0.68 or t > 0.9:
            return GOLD_P if lit else GOLD_R           # gold bands and cap
        if t < 0.08:
            return GOLD_R                              # pommel
        return NAVY_HI if lit else (NAVY if t > 0.5 else NAVY_DK)
    paint(im, wand, wand_col)
    shaded_star(im, 21.5, 10.5, 9.8, 4.1, -90)
    im.outline()
    sparkle(im, 21, 10, GOLD_W)
    for x, y in ((29, 21), (11, 4), (31, 13)):
        im.set(x, y, GOLD_P)
    return im

def icon_starfall():
    """A bevelled gold star falling down-right, a fading three-stranded trail."""
    im = Img(N, N)
    sx, sy = 20.5, 20.5
    for (ox, oy, w, col) in ((0.0, 0.0, 2.4, GOLD_P), (-2.6, 1.2, 1.3, GOLD_W), (1.4, -2.6, 1.2, GOLD_W)):
        ax, ay = 1.0 + ox, 2.0 + oy
        bx, by = sx - 5.0 + ox * 0.3, sy - 5.0 + oy * 0.3
        def trail(x, y, ax=ax, ay=ay, bx=bx, by=by, w=w):
            d, t = seg_dist(x, y, ax, ay, bx, by)
            return d <= 0.3 + w * t
        def trail_col(x, y, ax=ax, ay=ay, bx=bx, by=by, col=col):
            _, t = seg_dist(x, y, ax, ay, bx, by)
            return col + (int(60 + 195 * t ** 1.3),)
        paint(im, trail, trail_col, 0.4)
    shaded_star(im, sx, sy, 10.0, 4.2, -75)
    im.outline(min_alpha=230)
    sparkle(im, sx, sy, GOLD_W)
    for x, y in ((6, 14), (12, 4), (3, 9)):
        im.set(x, y, GOLD_P)
    return im

ICONS = [('rupture', icon_rupture), ('brittle', icon_brittle), ('singularity', icon_singularity),
         ('wormhole', icon_wormhole), ('starwand', icon_starwand), ('starfall', icon_starfall)]

def bright(im):
    """The brighter variant (READY, draining ammo): colours lifted toward
    white; the outline and near-black cores stay."""
    out = Img(im.w, im.h)
    for i, p in enumerate(im.px):
        if p[3] == 0 or p[:3] == OUTLINE or max(p[:3]) < 60:
            out.px[i] = p
        else:
            out.px[i] = mix(p[:3], (255, 255, 255), 0.30) + (p[3],)
    return out


# ---------------------------------------------------------------------
#  Font
# ---------------------------------------------------------------------
def assets():
    """(name, Img) for every texture under textures/font/hud."""
    out = [('frame', frame()), ('edge', edge()), ('shine', shine()), ('channel', channel()), ('glow', glow())]
    out += [(f'strip_{w}', strip(w)) for w in SEGMENTS]
    for name, fn in ICONS:
        im = fn()
        im.pin_width()
        br = bright(im)
        br.pin_width()
        out += [(f'icon_{name}', im), (f'icon_{name}_ready', br)]
    for name, im in out:
        assert im.w % 2 == 0, name
    return out

def font_json():
    adv = {}
    for k in range(8):
        adv[chr(0xE000 + k)] = -(1 << k)
        adv[chr(0xE010 + k)] = 1 << k
    adv[chr(0xE008)], adv[chr(0xE009)] = -0.5, -0.25
    adv[chr(0xE018)], adv[chr(0xE019)] = 0.5, 0.25
    prov = [{'type': 'space', 'advances': adv}]
    def bm(name, char, height, ascent):
        prov.append({'type': 'bitmap', 'file': f'{NAMESPACE}:font/hud/{name}.png',
                     'height': height, 'ascent': ascent, 'chars': [char]})
    bm('frame', chr(0xE100), FRAME_H, ASCENT)
    for k, w in enumerate(SEGMENTS):
        bm(f'strip_{w}', chr(0xE110 + k), STRIP_H, ASCENT - 2)
    bm('edge', chr(0xE118), STRIP_H, ASCENT - 2)
    bm('shine', chr(0xE119), STRIP_H, ASCENT - 2)
    bm('channel', chr(0xE11A), STRIP_H, ASCENT - 2)
    bm('glow', chr(0xE11B), STRIP_H, ASCENT - 2)
    for i, (name, _) in enumerate(ICONS):
        bm(f'icon_{name}', chr(0xE200 + 2 * i), ICON, ASCENT + 3)
        bm(f'icon_{name}_ready', chr(0xE201 + 2 * i), ICON, ASCENT + 3)
    return {'providers': prov}

def build(pack):
    for name, im in assets():
        pack.files[f'assets/{NAMESPACE}/textures/font/hud/{name}.png'] = im.png()
    pack.files[f'assets/{NAMESPACE}/font/hud.json'] = json.dumps(font_json(), indent=1).encode()
