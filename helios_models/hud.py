"""Helios ability HUD: two decorated progress bars drawn in the action bar.

Everything is one bitmap font, helios:hud. The server sends an action-bar
JSON component in that font, with shadow_color 0 so glyphs get no drop
shadow, and positions the pieces with space glyphs (negative widths move
left). One bar, left to right:

    frame (104 px, pointed end caps, dark recessed interior)
    move back to the interior (x 7)
    strip: n px of fill, made of 1/2/4/8/16/32/64 px segments, each followed
           by a -1 space (a bitmap glyph advances its width + 1), tinted with
           the ability's colour through the text colour (the strip texture is
           grey with a bright top row and a darker bottom row)
    optional edge highlight (1 px) and shine (6 px) glyphs
    move to x 44 and draw the 16 px ability icon over the bar
    move to the end: every bar advances exactly 105 px

The interior is 90 px wide, so a 15-hit recharge moves 6 px per hit and a
50-hit one 1.8 px. Glyph chars (private use area), mirrored in helios_core.sk:
    U+E000..E007  space -1 -2 -4 -8 -16 -32 -64 -128
    U+E010..E017  space +1 +2 +4 +8 +16 +32 +64 +128
    U+E100        frame          U+E110..E116  strip 1,2,4,...,64 px
    U+E118        edge highlight U+E119        shine
    U+E200 + 2i   icon i, U+E201 + 2i its brighter READY variant
Icon order (the index a style registers with heliosRegisterAbilityHud):
    0 rupture  1 brittle  2 singularity  3 wormhole  4 starwand  5 starfall
Append new icons at the end; never reorder.
"""
import json, math
from .common import NAMESPACE

FRAME_W, FRAME_H = 104, 10
X0, INNER_W = 7, 90
ICON = 16
ASCENT = 8                         # frame top sits 8 px above the text baseline
STRIP_ROWS = [255, 228, 206, 194, 168, 122]   # grey, tinted by the text colour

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
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

CLEAR = (0, 0, 0, 0)
OUTLINE = (9, 8, 13)


class Img:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [CLEAR] * (w * h)

    def set(self, x, y, rgb, a=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y * self.w + x] = tuple(rgb[:3]) + (a,)

    def get(self, x, y):
        return self.px[y * self.w + x]

    def outline(self, rgb=OUTLINE):
        """A 1 px dark outline round every opaque pixel (8-neighbour)."""
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.get(x, y)[3] == 0:
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = x + dx, y + dy
                            if 0 <= nx < self.w and 0 <= ny < self.h and self.get(nx, ny)[3] >= 128:
                                add.append((x, y))
                                break
                        else:
                            continue
                        break
        for x, y in add:
            self.set(x, y, rgb)

    def keep_width(self):
        """A bitmap glyph is as wide as its rightmost non-clear column; an
        all-but-invisible pixel pins every icon to its full width."""
        col = self.w - 1
        if all(self.get(col, y)[3] == 0 for y in range(self.h)):
            self.set(col, self.h - 1, (0, 0, 0), 1)

    def png(self):
        return _png(self.w, self.h, self.px)


# ---------------------------------------------------------------------
#  Frame: dark metal, pointed caps, recessed interior
# ---------------------------------------------------------------------
METAL_HI, METAL, METAL_LO, METAL_DK = hexc('8E8BA2'), hexc('5B586C'), hexc('3C3A4A'), hexc('2A2834')
STUD = hexc('B9C3D9')
INNER, INNER_TOP, INNER_BOT = hexc('15131C'), hexc('0C0A11'), hexc('1D1A26')

def frame():
    im = Img(FRAME_W, FRAME_H)
    cap = 6                                  # cap width at each end
    for x in range(FRAME_W):
        d = min(x, FRAME_W - 1 - x)          # distance from the nearest tip
        if d < cap - 1:                      # the pointed cap: a diamond
            half = d + 1                     # rows from the middle it covers
            top, bot = 5 - half, 4 + half
            for y in range(max(0, top), min(FRAME_H, bot + 1)):
                edge = y in (max(0, top), min(FRAME_H - 1, bot)) or d == 0
                if edge:
                    im.set(x, y, OUTLINE)
                elif y < 5:
                    im.set(x, y, METAL_HI if y == top + 1 else METAL)
                else:
                    im.set(x, y, METAL_LO if y < bot - 1 else METAL_DK)
            if d == 3:                        # a small silver stud in each cap
                im.set(x, 4, STUD)
                im.set(x, 5, mix(STUD, METAL, 0.5))
            continue
        for y in range(FRAME_H):
            if y in (0, FRAME_H - 1):
                c = OUTLINE
            elif y == 1:
                c = METAL_HI if (x % 12) != 6 else hexc('C6C3D6')   # top edge glints
            elif y == FRAME_H - 2:
                c = METAL_LO
            elif x in (cap - 1, FRAME_W - cap):
                c = OUTLINE
            elif x in (cap, FRAME_W - cap - 1):
                c = METAL if y < 5 else METAL_DK
            else:                             # the recessed interior
                c = INNER_TOP if y == 2 else (INNER_BOT if y == FRAME_H - 3 else INNER)
            im.set(x, y, c)
    # the interior must be exactly X0 .. X0 + INNER_W - 1
    assert im.get(X0, 4)[:3] == INNER and im.get(X0 + INNER_W - 1, 4)[:3] == INNER
    assert im.get(X0 - 1, 4)[:3] != INNER and im.get(X0 + INNER_W, 4)[:3] != INNER
    return im

def strip(w):
    im = Img(w, len(STRIP_ROWS))
    for y, g in enumerate(STRIP_ROWS):
        for x in range(w):
            im.set(x, y, (g, g, g))
    return im

def edge():
    im = Img(1, len(STRIP_ROWS))
    for y in range(len(STRIP_ROWS)):
        im.set(0, y, (255, 255, 255), 235 if 0 < y < 5 else 170)
    return im

def shine():
    im = Img(6, len(STRIP_ROWS))
    for x, a in enumerate([40, 95, 170, 170, 95, 40]):
        for y in range(len(STRIP_ROWS)):
            im.set(x, y, (255, 255, 255), a if y > 0 else min(255, a + 40))
    return im


# ---------------------------------------------------------------------
#  Icons: 16 x 16 pixel art, outlined. Shapes are sampled 4x per pixel
#  and kept where covered more than half, which keeps edges crisp.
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

FROST, PALE, CYAN, ICE, DEEP = (hexc(c) for c in ('F2FBFF', 'BFEAFF', '79D5F5', '459AC7', '286B96'))
GOLD_W, GOLD_P, GOLD, GOLD_R = hexc('FFF8E1'), hexc('FFF1A6'), hexc('FFD54F'), hexc('EFB735')
LAV = hexc('D8CBFF')

def icon_rupture():
    """A curling ice wave breaking to the left."""
    im = Img(ICON, ICON)
    # the wave's spine: up from the base on the right, over the crest, then
    # curling down the left and back in (the lip). It thins toward the lip.
    spine = [(14.6, 14.4), (13.4, 10.0), (12.0, 6.0), (10.0, 3.1), (7.2, 2.0), (4.6, 2.9),
             (3.0, 5.0), (3.2, 7.4), (4.8, 8.4), (6.3, 7.5)]
    lens = [math.dist(spine[i], spine[i + 1]) for i in range(len(spine) - 1)]
    total = sum(lens)
    def nearest(x, y):
        best, along = (1e9, 0), 0.0
        for i in range(len(spine) - 1):
            d, t = seg_dist(x, y, *spine[i], *spine[i + 1])
            if d < best[0]:
                best = (d, (along + t * lens[i]) / total)
            along += lens[i]
        return best
    def width(t):
        return 2.9 * (1 - t) + 0.75 * t
    def body(x, y):
        d, t = nearest(x, y)
        under = 10.6 <= y <= 14.4 and 6.5 <= x <= 15.0 and y >= 14.4 - (x - 6.5) * 0.9
        return d <= width(t) or under
    def colour(x, y):
        d, t = nearest(x, y)
        if d > width(t):
            return DEEP                                    # the body under the crest
        if t > 0.42 and y < 4.2:
            return FROST                                   # foam along the crest
        if t > 0.78:
            return PALE                                    # the falling lip
        if t > 0.42:
            return CYAN if d < width(t) * 0.5 else PALE
        return ICE if y < 11.5 else DEEP
    paint(im, body, colour)
    for x, y in ((1, 9), (2, 11), (8, 0)):                # spray off the lip and crest
        im.set(x, y, FROST)
    im.outline()
    return im

def icon_brittle():
    """A sharp crystal shard, point up-right, two facets."""
    im = Img(ICON, ICON)
    tip, base = (14.2, 1.8), (2.6, 13.6)
    def body(x, y):
        d, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        return d <= 0.35 + 2.4 * (1 - t) ** 0.8 * (1 if t > 0.08 else 0.7)
    def colour(x, y):
        # which side of the spine: the upper-left facet is lit
        side = (tip[0] - base[0]) * (y - base[1]) - (tip[1] - base[1]) * (x - base[0])
        _, t = seg_dist(x, y, base[0], base[1], tip[0], tip[1])
        if side < -2.5:
            return FROST if t > 0.55 else PALE
        if side < 0:
            return PALE if t > 0.4 else CYAN
        return ICE if t > 0.35 else DEEP
    paint(im, body, colour)
    im.outline()
    return im

def icon_singularity():
    """A pitch-black core inside a thin, tilted purple ring."""
    im = Img(ICON, ICON)
    cx, cy, rc = 8.0, 8.0, 4.4
    tilt = math.radians(-14)
    def ring_pos(x, y):
        dx, dy = x - cx, y - cy
        u = dx * math.cos(tilt) + dy * math.sin(tilt)
        v = -dx * math.sin(tilt) + dy * math.cos(tilt)
        return u, v
    def ring(x, y):
        u, v = ring_pos(x, y)
        e = (u / 7.4) ** 2 + (v / 2.6) ** 2
        return 0.62 <= e <= 1.0
    def core(x, y):
        return math.hypot(x - cx, y - cy) <= rc
    # back half of the ring, then the core, then the front half over it
    paint(im, lambda x, y: ring(x, y) and ring_pos(x, y)[1] < 0, lambda x, y: hexc('6A2BC0'))
    # pitch-black core with a thin dark-violet rim, so it reads against the outline
    paint(im, core, lambda x, y: hexc('3F1A78') if math.hypot(x - cx, y - cy) > rc - 0.9 else (3, 2, 6))
    paint(im, lambda x, y: ring(x, y) and ring_pos(x, y)[1] >= 0,
          lambda x, y: hexc('E2CCFF') if ring_pos(x, y)[0] < -3 else hexc('B07CFF'))
    for x, y in ((2, 9), (13, 6)):
        im.set(x, y, hexc('E7D6FF'))
    im.set(10, 11, hexc('FFB25A'))
    im.outline()
    return im

def icon_wormhole():
    """An upright oval portal: bright violet rim, swirling dark centre."""
    im = Img(ICON, ICON)
    cx, cy = 8.0, 8.0
    def oval(x, y, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1
    paint(im, lambda x, y: oval(x, y, 5.4, 7.4),
          lambda x, y: LAV if (x < cx - 2 and y < cy) else hexc('A866FF'))
    paint(im, lambda x, y: oval(x, y, 3.6, 5.6), lambda x, y: hexc('4A1A8E'))
    paint(im, lambda x, y: oval(x, y, 2.2, 3.8), lambda x, y: hexc('1E0838'))
    for x, y in ((7, 5), (8, 6), (9, 8), (8, 10), (6, 9)):   # a faint swirl
        im.set(x, y, hexc('9A62F0'))
    im.set(8, 8, LAV)
    im.outline()
    return im

def icon_starwand():
    """A slender navy wand, gold banded, with a gold star at its tip."""
    im = Img(ICON, ICON)
    navy, band = hexc('22305E'), GOLD_R
    def wand(x, y):
        d, t = seg_dist(x, y, 2.0, 14.0, 9.0, 7.0)
        return d <= 0.95
    def wand_colour(x, y):
        _, t = seg_dist(x, y, 2.0, 14.0, 9.0, 7.0)
        if 0.30 < t < 0.40 or t > 0.86:
            return band
        return navy if t < 0.62 else GOLD
    paint(im, wand, wand_colour)
    pts = star_poly(10.9, 5.0, 4.9, 2.1)
    paint(im, lambda x, y: in_poly(pts, x, y),
          lambda x, y: GOLD_W if math.hypot(x - 10.9, y - 5.0) < 1.3 else (GOLD_P if y < 5.0 else GOLD))
    im.outline()
    return im

def icon_starfall():
    """A star falling down-right with a short tapering trail."""
    im = Img(ICON, ICON)
    sx, sy = 10.2, 10.4
    def trail(x, y):
        d, t = seg_dist(x, y, 1.2, 1.6, sx - 2.4, sy - 2.6)
        return d <= 0.25 + 1.5 * t
    paint(im, trail, lambda x, y: GOLD_P if seg_dist(x, y, 1.2, 1.6, sx, sy)[1] > 0.6 else GOLD_W, 0.45)
    pts = star_poly(sx, sy, 5.0, 2.15, rot=-75)
    paint(im, lambda x, y: in_poly(pts, x, y),
          lambda x, y: GOLD_W if math.hypot(x - sx, y - sy) < 1.4 else (GOLD if y < sy else GOLD_R))
    for x, y in ((3, 6), (6, 2)):
        im.set(x, y, GOLD_P)
    im.outline()
    return im

ICONS = [('rupture', icon_rupture), ('brittle', icon_brittle), ('singularity', icon_singularity),
         ('wormhole', icon_wormhole), ('starwand', icon_starwand), ('starfall', icon_starfall)]

def ready(im):
    """The READY variant: every colour pushed toward white, outline kept."""
    out = Img(im.w, im.h)
    for i, p in enumerate(im.px):
        if p[3] == 0 or p[:3] == OUTLINE or max(p[:3]) < 60:   # outline and black cores stay
            out.px[i] = p
        else:
            out.px[i] = mix(p[:3], (255, 255, 255), 0.32) + (p[3],)
    return out


# ---------------------------------------------------------------------
#  Font
# ---------------------------------------------------------------------
SEGMENTS = [1, 2, 4, 8, 16, 32, 64]

def assets():
    """(path under textures/font/hud, Img) for every texture."""
    out = [('frame', frame()), ('edge', edge()), ('shine', shine())]
    out += [(f'strip_{w}', strip(w)) for w in SEGMENTS]
    for i, (name, fn) in enumerate(ICONS):
        im = fn()
        im.keep_width()
        rd = ready(im)
        rd.keep_width()
        out += [(f'icon_{name}', im), (f'icon_{name}_ready', rd)]
    return out

def font_json():
    adv = {}
    for k in range(8):
        adv[chr(0xE000 + k)] = -(1 << k)
        adv[chr(0xE010 + k)] = 1 << k
    prov = [{'type': 'space', 'advances': adv}]
    def bm(name, char, height, ascent):
        prov.append({'type': 'bitmap', 'file': f'{NAMESPACE}:font/hud/{name}.png',
                     'height': height, 'ascent': ascent, 'chars': [char]})
    bm('frame', chr(0xE100), FRAME_H, ASCENT)
    for k, w in enumerate(SEGMENTS):
        bm(f'strip_{w}', chr(0xE110 + k), len(STRIP_ROWS), ASCENT - 2)
    bm('edge', chr(0xE118), len(STRIP_ROWS), ASCENT - 2)
    bm('shine', chr(0xE119), len(STRIP_ROWS), ASCENT - 2)
    for i, (name, _) in enumerate(ICONS):
        bm(f'icon_{name}', chr(0xE200 + 2 * i), ICON, ASCENT + 3)
        bm(f'icon_{name}_ready', chr(0xE201 + 2 * i), ICON, ASCENT + 3)
    return {'providers': prov}

def build(pack):
    for name, im in assets():
        pack.files[f'assets/{NAMESPACE}/textures/font/hud/{name}.png'] = im.png()
    pack.files[f'assets/{NAMESPACE}/font/hud.json'] = json.dumps(font_json(), indent=1).encode()
