"""Helios ability HUD: two decorated progress bars drawn in the action bar.

Everything is one bitmap font, helios:hud. The server sends an action-bar
JSON component in that font with shadow_color 0 (no drop shadow) and lays
the pieces out with space glyphs (negative widths move left).

Art style: clean, handcrafted pixel art at the HUD's real resolution (one
GUI pixel), a few flat shades per element, one-pixel dark outlines. Each
image is drawn at 1x and stored doubled (2 x 2 texels per pixel, glyph
`height` = half the texture height), which keeps the glyph metrics the core
was written for and lets the strip move in quarter-pixel steps.

Positions are in quarter GUI pixels: space glyphs move by +-2^k and by
+-0.5 / +-0.25 px, and the client draws glyphs at fractional positions, so
the strip's leading edge has 360 positions across the 90 px interior.

One bar, left to right (mirrored in helios_core.sk):
    frame (104 px, small silver end caps, dark recessed channel)
    back to the channel (x 7)
    strip: whole px as 1/2/4/.../64 px segments, each followed by a -1 space,
           plus the fraction as a 1 px segment drawn (1 - fraction) px back;
           three flat greys (highlight / body / bottom edge), tinted with
           the ability colour
    leading-edge highlight, channel overlay (empty: kept for the layout),
    READY glow and shine, the 16 px icon at x 44, then x 105.
Glyph chars (private use area):
    U+E000..E007 space -1 .. -128   U+E008 -0.5  U+E009 -0.25
    U+E010..E017 space +1 .. +128   U+E018 +0.5  U+E019 +0.25
    U+E100 frame   U+E110..E116 strip 1,2,4,..,64 px (grey, tinted)
    U+E120 + 8 b + k   strip segment k of the baked palette bank b
                       (b = the ability's icon index, see STRIP_BANKS)
    U+E118 edge
    U+E119 shine   U+E11A channel overlay   U+E11B READY glow
    U+E200 + 2i icon i, U+E201 + 2i its brighter variant
Icon order (index a style registers with heliosRegisterAbilityHud):
    0 rupture  1 brittle  2 singularity  3 wormhole  4 starwand  5 starfall
    6 retired (was Volt Pulsebreaker)  7 retired (was Volt Thunderstorm)
    8 acidpools  9 shadowgrasp (was Void Dark Manifestation)  10 soultether
Append new icons at the end; never reorder.
"""
import json, math
from .common import NAMESPACE

S = 2                              # stored texels per drawn pixel
FRAME_W, FRAME_H = 104, 10         # GUI px
X0, INNER_W = 7, 90
ICON = 16
N = ICON * S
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
OUTLINE = hexc('16151C')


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

    def outline(self, rgb=OUTLINE):
        """A one-pixel outline round every filled pixel (4-neighbour, so the
        corners stay clean the way hand-drawn sprites do)."""
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.get(x, y)[3] != 0:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h and self.get(nx, ny)[3] >= 200:
                        add.append((x, y))
                        break
        for x, y in add:
            self.set(x, y, rgb)

    def pin_width(self):
        """A bitmap glyph is as wide as its rightmost non-clear column: an
        all-but-invisible texel pins every glyph to its full width."""
        col = self.w - 1
        if all(self.get(col, y)[3] == 0 for y in range(self.h)):
            self.set(col, self.h - 1, (0, 0, 0), 1)

    def doubled(self):
        out = Img(self.w * S, self.h * S)
        for y in range(self.h):
            for x in range(self.w):
                p = self.get(x, y)
                for dy in range(S):
                    for dx in range(S):
                        out.px[(y * S + dy) * out.w + x * S + dx] = p
        return out

    def png(self):
        return _png(self.w, self.h, self.px)


# ---------------------------------------------------------------------
#  Frame: charcoal outline, dark-grey border, one top highlight, a dark
#  recessed channel, small silver end caps. Drawn pixel by pixel.
# ---------------------------------------------------------------------
BORDER = hexc('3A3946')
TOPLIGHT = hexc('5E5C6E')
INNER = hexc('121118')
INNER_TOP = hexc('0C0B10')
SILVER, SILVER_LO = hexc('C3C7D3'), hexc('878B9A')

def frame():
    im = Img(FRAME_W, FRAME_H)
    # the body between the caps: x 5 .. 98
    for x in range(5, FRAME_W - 5):
        im.set(x, 0, OUTLINE)
        im.set(x, 1, TOPLIGHT)
        for y in range(2, 8):
            im.set(x, y, INNER_TOP if y == 2 else INNER)
        im.set(x, 8, BORDER)
        im.set(x, 9, OUTLINE)
    # the channel's ends: a border column, then the outline
    for y in range(1, 9):
        for x in (6, FRAME_W - 7):
            im.set(x, y, BORDER)
        for x in (5, FRAME_W - 6):
            im.set(x, y, OUTLINE)
    # small pointed silver caps, mirrored: rows covered per column from the tip
    cap = [(4, 5), (3, 6), (2, 7), (2, 7), (1, 8)]
    for i, (y0, y1) in enumerate(cap):
        for x in (i, FRAME_W - 1 - i):
            for y in range(y0, y1 + 1):
                edge = y in (y0, y1) or i == 0
                if edge:
                    im.set(x, y, OUTLINE)
                else:
                    im.set(x, y, SILVER if y <= 4 else SILVER_LO)
    # the channel must be exactly x 7 .. 96
    assert im.get(X0, 4)[:3] == INNER and im.get(X0 + INNER_W - 1, 4)[:3] == INNER
    assert im.get(X0 - 1, 4)[:3] == BORDER and im.get(X0 + INNER_W, 4)[:3] == BORDER
    return im

# the strip: three flat greys, multiplied by the ability colour
STRIP_ROWS = [255, 214, 214, 214, 214, 150]

def strip(w):
    im = Img(w, STRIP_H)
    for y, g in enumerate(STRIP_ROWS):
        for x in range(w):
            im.set(x, y, (g, g, g))
    return im

# Per-ability fills (2026-12-01): one clean primary colour, a thin brighter
# top highlight in its own hue and a slightly darker bottom edge, baked
# into the glyphs (a tint could only darken one hue). Bank i belongs to the
# ability with icon index i; abilities without a bank keep the tinted strip.
STRIP_BANKS = [
    # (highlight, body, bottom edge)
    ('F2FBFF', '8FDCF7', '4FA9CF'),   # 0 Rupture: pale cyan, white highlight
    ('BFEAFF', '4FA8E0', '2C6FA0'),   # 1 Brittle: deeper ice blue, pale cyan highlight
    ('9B6BEA', '6A2FC4', '3E1680'),   # 2 Singularity: deep purple, brighter violet
    ('D9C2FF', '9E5CF0', '6430B8'),   # 3 Wormhole: rich violet, pale purple
    ('FFF8E1', 'F5DA7A', 'C9A23E'),   # 4 StarWand: pale gold, warm white
    ('FFF1A6', 'FFC21A', 'C98A0B'),   # 5 Starfall: golden yellow, pale yellow
    ('BDF9FF', '3399FF', '2456C7'),   # 6 retired (Volt); kept so bank indices never move
    ('E8FAFF', '65E8FF', '3399FF'),   # 7 retired (Volt)
    ('D8FF8C', '6EDC1E', '2E8A12'),   # 8 Acid Pools: toxic green, lime highlight (needs core hud-banks 9)
    ('A98BD6', '4A2C74', '24123C'),   # 9 Shadow Grasp: charcoal violet (slot reused 2026-12-17; was Dark Manifestation)
    ('FF9CF8', 'D61FCB', '7A0E72'),   # 10 Soul Tether: magenta, pale pink highlight (hud-banks 11)
]
BANK_BASE = 0xE120                 # bank i, segment k: U+E120 + 8 i + k

def strip_bank(w, bank):
    hi, body, lo = (hexc(c) for c in STRIP_BANKS[bank])
    im = Img(w, STRIP_H)
    for y in range(STRIP_H):
        c = hi if y == 0 else (lo if y == STRIP_H - 1 else body)
        for x in range(w):
            im.set(x, y, c)
    return im

def edge():
    im = Img(1, STRIP_H)
    for y in range(STRIP_H):
        im.set(0, y, (255, 255, 255), 200)
    return im

def channel():
    """Kept for the glyph layout; deliberately empty (no glass, no noise)."""
    im = Img(INNER_W, STRIP_H)
    im.pin_width()
    return im

def glow():
    """READY: the whole strip brightens evenly for a moment."""
    im = Img(INNER_W, STRIP_H)
    for y in range(STRIP_H):
        for x in range(INNER_W):
            im.set(x, y, (255, 255, 255), 90)
    return im

def shine():
    im = Img(6, STRIP_H)
    for x, a in enumerate([60, 130, 200, 200, 130, 60]):
        for y in range(STRIP_H):
            im.set(x, y, (255, 255, 255), a)
    return im


# ---------------------------------------------------------------------
#  Icons: 16 x 16 pixel art, 4-6 flat colours each plus the outline.
#  Shapes are sampled 4 x 4 per pixel and kept where they cover > 50%.
# ---------------------------------------------------------------------
def _cover(fn, x, y):
    n = 0
    for i in range(4):
        for j in range(4):
            if fn(x + (i + 0.5) / 4, y + (j + 0.5) / 4):
                n += 1
    return n / 16

def paint(im, fn, colour_at, thresh=0.5):
    for y in range(ICON):
        for x in range(ICON):
            if _cover(fn, x, y) > thresh:
                im.set(x, y, colour_at(x + 0.5, y + 0.5))

def star_poly(cx, cy, r_out, r_in, rot=-90, points=5):
    pts = []
    step = 180 / points
    for k in range(2 * points):
        r = r_out if k % 2 == 0 else r_in
        a = math.radians(rot + step * k)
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

FROST, PALE, CYAN, ICE, DEEP = (hexc(c) for c in ('F2FBFF', 'BFEAFF', '79D5F5', '459AC7', '286B96'))
WHITE_W, PALE_Y, GOLD, GOLD_R, AMBER = (hexc(c) for c in ('FFF8E1', 'FFF1A6', 'FFD54F', 'EFB735', 'D99424'))
NAVY, NAVY_HI = hexc('22336A'), hexc('3B529B')
VIO_HI, VIO, VIO_DK, VIO_DEEP = (hexc(c) for c in ('D9C2FF', 'A06BF0', '6430B8', '2A0D57'))
CORE = hexc('050309')


def icon_rupture():
    """A curling wave breaking to the left."""
    im = Img(ICON, ICON)
    spine = [(14.6, 14.6), (13.5, 10.2), (12.1, 6.3), (10.1, 3.3), (7.3, 2.0), (4.6, 2.8),
             (3.0, 4.8), (3.1, 7.3), (4.7, 8.4), (6.3, 7.6)]
    lens = [math.dist(spine[i], spine[i + 1]) for i in range(len(spine) - 1)]
    total = sum(lens)
    def nearest(x, y):
        best, along, bi = (1e9, 0.0), 0.0, 0
        for i in range(len(spine) - 1):
            d, t = seg_dist(x, y, *spine[i], *spine[i + 1])
            if d < best[0]:
                best, bi = (d, (along + t * lens[i]) / total), i
            along += lens[i]
        return best[0], best[1], side(*spine[bi], *spine[bi + 1], x, y)
    def width(t):
        return 2.9 * (1 - t) ** 0.9 + 0.7 * t
    def under(x, y):
        return 10.6 <= y <= 14.6 and 6.0 <= x <= 15.2 and y >= 14.6 - (x - 6.0) * 0.95
    def body(x, y):
        d, t, _ = nearest(x, y)
        return d <= width(t) or under(x, y)
    def colour(x, y):
        d, t, s = nearest(x, y)
        if d > width(t):
            return DEEP
        if t > 0.42 and s > 0:
            return FROST if d > width(t) * 0.4 else PALE
        if t > 0.78:
            return PALE
        if t > 0.42:
            return CYAN
        return ICE if y < 11.5 else DEEP
    paint(im, body, colour)
    paint(im, lambda x, y: math.hypot(x - 6.2, y - 5.5) <= 1.25, lambda x, y: DEEP)
    for x, y in ((1, 9), (1, 11), (8, 0)):
        im.set(x, y, FROST)
    im.outline()
    return im

def icon_brittle():
    """A shard pointing up-right: a lit facet and a shaded facet."""
    im = Img(ICON, ICON)
    tip, base = (14.6, 1.4), (3.0, 13.2)
    def shard(x, y):
        d, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        return d <= 0.3 + 2.6 * (1 - t) ** 0.85
    def col(x, y):
        s = side(base[0], base[1], tip[0], tip[1], x, y)
        _, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        if s < -1.2:
            return FROST if t > 0.55 else PALE
        if s < 0.8:
            return CYAN
        return ICE if t > 0.4 else DEEP
    paint(im, shard, col)
    paint(im, lambda x, y: seg_dist(x, y, 1.6, 14.6, 2.2, 10.4)[0] <= 0.9, lambda x, y: CYAN)
    im.outline()
    return im

def icon_singularity():
    """A black core with a violet rim inside a thin tilted ring."""
    im = Img(ICON, ICON)
    cx, cy, rc = 8.0, 8.0, 4.3
    tilt = math.radians(-14)
    def rpos(x, y):
        dx, dy = x - cx, y - cy
        return dx * math.cos(tilt) + dy * math.sin(tilt), -dx * math.sin(tilt) + dy * math.cos(tilt)
    def ring(x, y):
        u, v = rpos(x, y)
        e = (u / 7.6) ** 2 + (v / 2.5) ** 2
        return 0.62 <= e <= 1.0
    paint(im, lambda x, y: ring(x, y) and rpos(x, y)[1] < 0, lambda x, y: VIO_DK)
    paint(im, lambda x, y: math.hypot(x - cx, y - cy) <= rc,
          lambda x, y: VIO if math.hypot(x - cx, y - cy) > rc - 0.8 and (x + y) < cx + cy else CORE)
    paint(im, lambda x, y: ring(x, y) and rpos(x, y)[1] >= 0,
          lambda x, y: VIO_HI if rpos(x, y)[0] < -2.5 else VIO)
    im.outline()
    return im

def icon_wormhole():
    """An upright oval portal: bright rim, dark eye, a two-arm swirl."""
    im = Img(ICON, ICON)
    cx, cy = 8.0, 8.0
    def oval(x, y, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1
    paint(im, lambda x, y: oval(x, y, 5.4, 7.3),
          lambda x, y: VIO_HI if (x < cx and y < cy) else VIO)
    paint(im, lambda x, y: oval(x, y, 3.8, 5.7), lambda x, y: VIO_DEEP)
    for x, y in ((7, 4), (6, 5), (6, 6), (9, 11), (10, 10), (10, 9), (8, 8)):
        im.set(x, y, VIO if (x, y) != (8, 8) else VIO_HI)
    im.outline()
    return im

def five_star(im, cx, cy, r_out, r_in, rot=-90):
    pts = star_poly(cx, cy, r_out, r_in, rot)
    def col(x, y):
        if math.hypot(x - cx, y - cy) < r_in * 0.75:
            return WHITE_W
        return PALE_Y if y < cy - 0.3 else (GOLD if y < cy + 1.6 else GOLD_R)
    paint(im, lambda x, y: in_poly(pts, x, y), col)

def icon_starwand():
    """A slender navy wand with a gold band and a gold star tip."""
    im = Img(ICON, ICON)
    a, b = (2.2, 14.4), (9.0, 7.6)
    def wand(x, y):
        return seg_dist(x, y, *a, *b)[0] <= 0.95
    def wand_col(x, y):
        _, t = seg_dist(x, y, *a, *b)
        if 0.36 < t < 0.5 or t > 0.86:
            return GOLD
        return NAVY_HI if side(*a, *b, x, y) < 0 else NAVY
    paint(im, wand, wand_col)
    five_star(im, 10.8, 5.2, 5.0, 2.2)
    im.outline()
    return im

def icon_starfall():
    """A star falling down-right with a short tapered trail."""
    im = Img(ICON, ICON)
    sx, sy = 10.3, 10.3
    def trail(x, y):
        d, t = seg_dist(x, y, 1.2, 1.2, sx - 2.6, sy - 2.6)
        return d <= 0.3 + 1.3 * t
    paint(im, trail, lambda x, y: PALE_Y if seg_dist(x, y, 1.2, 1.2, sx, sy)[1] > 0.45 else WHITE_W, 0.45)
    five_star(im, sx, sy, 5.1, 2.2, -75)
    im.outline()
    return im

IVORY_H, BRONZE_H, BROWN_H = hexc('F0E7CE'), hexc('B07A3C'), hexc('6B3F1F')

# Icons 6 and 7 belonged to Volt, retired 2026-12-14 (art in
# HeliosBackups/pre-volt-removal-20261214/pack_models/hud.py); icon 9 was
# Void's Dark Manifestation, removed 2026-12-16. The slots stay EMPTY so
# later indices never move (append only, never reorder).
def icon_retired():
    return Img(ICON, ICON)

ACID_OUT, ACID_DEEP, ACID_BODY, ACID_LIME, ACID_GLINT = (hexc(c) for c in ('0C3608', '268A10', '54D416', 'B6FF3C', 'E4FFA8'))

def icon_acidpools():
    """A glossy pool of toxic goo with a drop falling into it (Acid Pools)."""
    im = Img(ICON, ICON)
    def pool(x, y):
        return ((x - 8.0) / 7.4) ** 2 + ((y - 11.6) / 3.6) ** 2 <= 1 or math.hypot(x - 12.2, y - 9.6) <= 1.9
    def pool_col(x, y):
        if y > 13.4:
            return ACID_DEEP
        if ((x - 7.0) / 4.2) ** 2 + ((y - 10.6) / 1.5) ** 2 <= 1:
            return ACID_LIME
        return ACID_BODY
    paint(im, pool, pool_col)
    def drop(x, y):
        return math.hypot(x - 7.6, y - 4.6) <= 2.0 or (abs(x - 7.6) <= 1.0 - (3.2 - y) * 0.45 and 1.0 <= y <= 3.2)
    paint(im, drop, lambda x, y: ACID_LIME if x < 7.6 else ACID_BODY)
    for x, y in ((4, 10), (5, 10), (3, 11), (6, 4), (11, 11)):
        im.set(x, y, ACID_GLINT)
    im.outline(ACID_OUT)
    return im

VOID_OUT, VOID_CHAR, VOID_DK, VOID_VIO, VOID_MAG, VOID_HOT = (
    hexc(c) for c in ('07040B', '231A2C', '3A1A5C', '6A34A8', 'E621DB', 'FF9CF8'))
VOID_HI = hexc('9A6BD8')

def icon_soultether():
    """Two interlocked angular chain links with a bright magenta seam (Soul Tether)."""
    im = Img(ICON, ICON)
    def link(cx, cy, ang, x, y, rx=4.6, ry=2.7, th=1.25):
        a = math.radians(ang)
        u = (x - cx) * math.cos(a) + (y - cy) * math.sin(a)
        v = -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)
        # an elongated hexagon outline (angular, not round)
        def hexd(u, v, rx, ry):
            return max(abs(v) / ry, (abs(u) + abs(v) * 0.6) / rx)
        return hexd(u, v, rx, ry) <= 1 and hexd(u, v, rx - th, ry - th) > 1, u
    A = (5.5, 10.5, -45)
    B = (10.5, 5.5, -45)
    def onA(x, y):
        return link(*A, x, y, 4.6, 3.0, 1.3)[0]
    def onB(x, y):
        return link(*B, x, y, 4.6, 3.0, 1.3)[0]
    def colA(x, y):
        return VOID_VIO if (x - y) < -5.0 else VOID_DK
    def colB(x, y):
        return VOID_VIO if (x - y) < 4.8 else VOID_DK
    # interlock: A passes over B at the upper-left crossing, under it at the lower-right
    paint(im, onB, colB)
    paint(im, lambda x, y: onA(x, y) and not (onB(x, y) and x > y), colA)
    # the magenta seam where they lock, and the drain spark
    paint(im, lambda x, y: onA(x, y) and onB(x, y), lambda x, y: VOID_MAG)
    im.set(7, 8, VOID_HOT)
    im.set(8, 7, VOID_HOT)
    im.outline(VOID_OUT)
    return im

def icon_shadowgrasp():
    """A clenched shadow fist seen from the front: four knuckles, the thumb
    folded across them, a narrow wrist (Shadow Grasp)."""
    im = Img(ICON, ICON)
    def rrect(x, y, x0, y0, x1, y1, r):
        cx, cy = min(max(x, x0 + r), x1 - r), min(max(y, y0 + r), y1 - r)
        return math.hypot(x - cx, y - cy) <= r
    # wrist, then the hand under the fingers
    paint(im, lambda x, y: rrect(x, y, 5.0, 11.0, 11.4, 15.6, 0.8), lambda x, y: VOID_CHAR)
    paint(im, lambda x, y: rrect(x, y, 2.2, 5.0, 13.6, 13.6, 1.6),
          lambda x, y: VOID_CHAR if x > 12.0 or y > 12.4 else VOID_DK)
    # four curled fingers: lit knuckle, shaded right side, dark gaps
    for i in range(4):
        x0 = 2.2 + 2.85 * i
        top = 2.0 + (0.8 if i in (0, 3) else 0.0)
        paint(im, lambda x, y, x0=x0, top=top: rrect(x, y, x0, top, x0 + 2.85, 8.0, 1.3),
              lambda x, y, x0=x0, top=top: (VOID_HI if y < top + 1.3 and x < x0 + 2.0 else
                                            (VOID_CHAR if x > x0 + 2.0 else VOID_VIO)))
    # the thumb, folded across: a dark crease above it keeps it apart
    for x in range(2, 10):
        im.set(x, 8, VOID_OUT)
    paint(im, lambda x, y: rrect(x, y, 1.4, 9.0, 10.6, 11.8, 1.3),
          lambda x, y: VOID_HI if y < 10.0 and x < 8.0 else (VOID_VIO if y < 11.0 else VOID_DK))
    im.outline(VOID_OUT)
    return im
def icon_soultether_break():
    """Soul Tether under strain: the two links pulled apart, a lavender
    crack and fragments between them (shown while the chain is breaking)."""
    im = Img(ICON, ICON)
    def hexd(u, v, rx, ry):
        return max(abs(v) / ry, (abs(u) + abs(v) * 0.6) / rx)
    def link(cx, cy, x, y):
        a = math.radians(-45)
        u = (x - cx) * math.cos(a) + (y - cy) * math.sin(a)
        v = -(x - cx) * math.sin(a) + (y - cy) * math.cos(a)
        return hexd(u, v, 4.2, 2.8) <= 1 and hexd(u, v, 2.9, 1.5) > 1
    paint(im, lambda x, y: link(4.6, 11.4, x, y), lambda x, y: VOID_VIO if x - y < -6.5 else VOID_DK)
    paint(im, lambda x, y: link(11.4, 4.6, x, y), lambda x, y: VOID_VIO if x - y < 5.5 else VOID_DK)
    LAV = hexc('D0B5FF')
    for x, y in ((7, 9), (8, 8), (9, 7), (6, 7), (10, 10), (8, 6)):
        im.set(x, y, LAV if (x + y) % 2 else VOID_HI)
    im.outline(VOID_OUT)
    return im

ICONS = [('rupture', icon_rupture), ('brittle', icon_brittle), ('singularity', icon_singularity),
         ('wormhole', icon_wormhole), ('starwand', icon_starwand), ('starfall', icon_starfall),
         ('retired6', icon_retired), ('retired7', icon_retired), ('acidpools', icon_acidpools),
         ('shadowgrasp', icon_shadowgrasp), ('soultether', icon_soultether),
         ('soultether_break', icon_soultether_break)]

def bright(im):
    """The brighter variant (READY, a Brittle shot): colours lifted toward
    white; the outline and the black core stay."""
    out = Img(im.w, im.h)
    for i, p in enumerate(im.px):
        if p[3] == 0 or p[:3] == OUTLINE or max(p[:3]) < 60:
            out.px[i] = p
        else:
            out.px[i] = mix(p[:3], (255, 255, 255), 0.32) + (p[3],)
    return out


# ---------------------------------------------------------------------
#  Font
# ---------------------------------------------------------------------
def assets():
    """(name, Img) for every texture under textures/font/hud, stored 2x."""
    out = [('frame', frame()), ('edge', edge()), ('shine', shine()), ('channel', channel()), ('glow', glow())]
    out += [(f'strip_{w}', strip(w)) for w in SEGMENTS]
    for b in range(len(STRIP_BANKS)):
        out += [(f'strip_b{b}_{w}', strip_bank(w, b)) for w in SEGMENTS]
    for name, fn in ICONS:
        im = fn()
        out += [(f'icon_{name}', im), (f'icon_{name}_ready', bright(im))]
    stored = []
    for name, im in out:
        d = im.doubled()
        d.pin_width()
        stored.append((name, d))
    return stored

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
        for b in range(len(STRIP_BANKS)):
            bm(f'strip_b{b}_{w}', chr(BANK_BASE + 8 * b + k), STRIP_H, ASCENT - 2)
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
