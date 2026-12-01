"""Cryo / Rupture freeze: the block of ice a frozen player is sealed in.

ONE model per crack stage, helios:cryo/ice_cube_0 (fresh), _1 (cracks
start, 1 s) and _2 (cracks spread, 2 s); the server swaps the display's
item between them, so a stage change is one entity update.

Geometry, at true size (16 units = 1 block), centred on the model origin,
1.35 x 2.3 x 1.35, no pillars, feet or framing:
- an outer skin of zero-thickness walls with BOTH faces (the victim sees
  the ice from inside, others see near and far walls through it), with
  the four vertical edges and the four top edges cut off by 45-degree
  bevels, so it reads as a worn block of ice, not a glass case;
- an inner skin 0.11 inside, fainter, full of bubbles and frost: two
  layers of translucency read as thick ice without extra entities;
- a dense frosted band around the base where the ice grips the ground;
- five small crystals growing out of the walls and the top at slight
  angles (protrusions, not supports).

Texture (128 x 128, one per stage): translucent pale cyan with smooth
noise, darker blue depths, varying opacity (110-190 of 255), frosted
white edges, diagonal facet highlights, trapped air bubbles and frost
feathers. Cracks are generated ONCE (fixed seeds) as full polylines with
branches; stage 1 draws the first part of each main crack, stage 2 the
whole crack plus its branches and two more: the same block fracturing.
"""
import math, random, struct, zlib
from .common import NAMESPACE

W, H = 1.35, 2.3            # the server places the model by freeze-cube-height (2.3)
HW, HH = W / 2, H / 2
BEV = 0.12                  # bevel on the vertical and top edges
INSET = 0.11                # inner skin
TEX = 128

SIDE = (0, 0, 64, 128)      # outer walls
TOP = (64, 0, 128, 64)      # top face
BEVEL = (64, 64, 80, 128)   # bevel strips (frosty, brighter)
SKIRT = (80, 64, 128, 80)   # frosted base band
INNER = (80, 80, 112, 128)  # inner skin (fainter)
CRYST = (112, 80, 128, 96)  # protrusion crystals

FROST = (242, 251, 255)   # #F2FBFF
PALE = (191, 234, 255)    # #BFEAFF
CYAN = (121, 213, 245)    # #79D5F5
ICE = (69, 154, 199)      # #459AC7
DEEP = (40, 107, 150)     # #286B96

def _png(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

class _Noise:
    """Smooth value noise on a coarse grid (bilinear, smoothstep)."""
    def __init__(self, seed, cell):
        self.rng, self.cell, self.grid = random.Random(seed), cell, {}
    def _g(self, i, j):
        if (i, j) not in self.grid:
            self.grid[(i, j)] = self.rng.random()
        return self.grid[(i, j)]
    def __call__(self, x, y):
        fx, fy = x / self.cell, y / self.cell
        i, j = int(math.floor(fx)), int(math.floor(fy))
        tx, ty = fx - i, fy - j
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        a = self._g(i, j) + (self._g(i + 1, j) - self._g(i, j)) * tx
        b = self._g(i, j + 1) + (self._g(i + 1, j + 1) - self._g(i, j + 1)) * tx
        return a + (b - a) * ty

def _put(px, x, y, rgb, a):
    if 0 <= x < TEX and 0 <= y < TEX:
        px[y * TEX + x] = tuple(rgb) + (int(max(0, min(255, a))),)

def _ice(px, region, seed, alpha_lo, alpha_hi, frost_bottom):
    """Translucent crystalline ice inside a pixel rectangle."""
    x1, y1, x2, y2 = region
    w, h = x2 - x1, y2 - y1
    n1, n2 = _Noise(seed, 9), _Noise(seed + 1, 5)
    rng = random.Random(seed + 2)
    for y in range(y1, y2):
        for x in range(x1, x2):
            a, b = n1(x, y), n2(x, y)
            c = _mix(PALE, CYAN, 0.15 + 0.5 * a)
            depth = max(0.0, (a - 0.55) * 2.2)          # darker blue depths
            c = _mix(c, ICE, depth * 0.7)
            c = _mix(c, DEEP, max(0.0, depth - 0.6) * 0.6)
            c = _mix(c, FROST, 0.12 * b)
            al = alpha_lo + (alpha_hi - alpha_lo) * (0.35 * a + 0.65 * depth)
            if frost_bottom:                            # frost creeping up from the ground
                f = (y - (y2 - h * 0.16)) / (h * 0.16)
                if f > 0:
                    c, al = _mix(c, FROST, 0.55 * f + 0.15 * b), al + 50 * f
            _put(px, x, y, c, al)
    # diagonal facet highlights: two bands at ~60 degrees
    for k, (off, width) in enumerate(((0.22, 2), (0.63, 1))):
        for y in range(y1, y2):
            cx = x1 + int(w * off + (y - y1) * 0.55) % max(1, w)
            for d in range(width):
                x = x1 + (cx - x1 + d) % w
                c = px[y * TEX + x]
                _put(px, x, y, _mix(c[:3], FROST, 0.35), c[3] + 28)
    # trapped air bubbles
    for _ in range(max(6, w * h // 160)):
        x, y = rng.randrange(x1 + 3, x2 - 3), rng.randrange(y1 + 3, y2 - 3)
        _put(px, x, y, FROST, 215)
        if rng.random() < 0.35:
            _put(px, x + 1, y, _mix(FROST, PALE, 0.4), 190)
            _put(px, x, y + 1, _mix(FROST, PALE, 0.4), 190)
    # frost feathers: short forked strokes
    for _ in range(max(2, w * h // 900)):
        x, y = rng.uniform(x1 + 4, x2 - 4), rng.uniform(y1 + 4, y2 - 4)
        ang = rng.uniform(0, 2 * math.pi)
        for s in range(rng.randint(4, 8)):
            xi, yi = int(x), int(y)
            if x1 < xi < x2 - 1 and y1 < yi < y2 - 1:
                c = px[yi * TEX + xi]
                _put(px, xi, yi, _mix(c[:3], FROST, 0.45), c[3] + 25)
            x, y = x + math.cos(ang), y + math.sin(ang)
            ang += rng.uniform(-0.5, 0.5)
    # frosted white edges
    for y in range(y1, y2):
        for x in range(x1, x2):
            e = min(x - x1, x2 - 1 - x, y - y1, y2 - 1 - y)
            if e < 3 and w > 24:   # narrow strips (bevels) keep their ice look
                c = px[y * TEX + x]
                t = (0.8, 0.5, 0.25)[e]
                _put(px, x, y, _mix(c[:3], FROST, t), max(c[3], (235, 210, 185)[e]))

def _frost_fill(px, region, seed, alpha):
    x1, y1, x2, y2 = region
    n = _Noise(seed, 3)
    for y in range(y1, y2):
        for x in range(x1, x2):
            v = n(x, y)
            _put(px, x, y, _mix(_mix(PALE, FROST, 0.45 + 0.5 * v), CYAN, 0.12 * (1 - v)), alpha + 25 * v)

# --- cracks: generated once, drawn partially per stage --------------------

def _polyline(rng, start, angle, step, n):
    pts, (x, y) = [start], start
    for _ in range(n):
        angle += rng.uniform(-0.55, 0.55)
        x, y = x + math.cos(angle) * step, y + math.sin(angle) * step
        pts.append((x, y))
    return pts, angle

def _crack_set():
    """[(region, main polyline, [branch polylines with their start index])]"""
    out = []
    specs = [  # region, start, angle, step, segments, seed
        (SIDE, (8, 104), -1.0, 5.0, 10, 11),
        (SIDE, (56, 30), 2.3, 4.6, 9, 12),
        (SIDE, (30, 6), 1.45, 5.2, 11, 13),
        (TOP, (70, 8), 0.75, 4.2, 9, 14),
        (SIDE, (5, 52), -0.2, 4.4, 8, 15),     # stage 2 only
        (TOP, (122, 56), -2.4, 4.0, 8, 16),    # stage 2 only
    ]
    for region, start, ang, step, n, seed in specs:
        rng = random.Random(seed)
        main, _ = _polyline(rng, start, ang, step, n)
        branches = []
        for i in range(2, n, 3):
            a = math.atan2(main[i + 1][1] - main[i][1], main[i + 1][0] - main[i][0])
            b, _ = _polyline(rng, main[i], a + rng.choice((-1, 1)) * rng.uniform(0.7, 1.2), step * 0.7, 4)
            branches.append((i, b))
        out.append((region, main, branches))
    return out

CRACKS = _crack_set()

def _seg(px, region, a, b, width):
    x1, y1, x2, y2 = region
    (ax, ay), (bx, by) = a, b
    n = int(max(abs(bx - ax), abs(by - ay))) + 1
    for i in range(n + 1):
        t = i / max(1, n)
        x, y = int(round(ax + (bx - ax) * t)), int(round(ay + (by - ay) * t))
        if x1 + 1 <= x < x2 - 1 and y1 + 1 <= y < y2 - 1:
            _put(px, x, y, DEEP, 245)
            if width > 1 and x + 1 < x2 - 1:
                _put(px, x + 1, y, _mix(DEEP, ICE, 0.5), 235)
            if y - 1 > y1:                              # white glint just above the crack
                c = px[(y - 1) * TEX + x]
                if c[:3] != DEEP:
                    _put(px, x, y - 1, FROST, 238)

def _draw_cracks(px, stage):
    if stage < 1:
        return
    for k, (region, main, branches) in enumerate(CRACKS):
        if stage == 1 and k >= 4:
            continue
        upto = len(main) - 1 if stage >= 2 else max(3, int((len(main) - 1) * 0.5))
        for i in range(upto):
            _seg(px, region, main[i], main[i + 1], 2 if stage >= 2 and i < upto * 0.6 else 1)
        for start, b in branches:
            if start < upto:     # stage 1: the first branch just starts; stage 2: all, full length
                for i in range(len(b) - 1 if stage >= 2 else 1):
                    _seg(px, region, b[i], b[i + 1], 1)

def _texture(stage):
    px = [(0, 0, 0, 0)] * (TEX * TEX)
    _ice(px, SIDE, 101, 110, 190, True)
    _ice(px, TOP, 202, 120, 185, False)
    _ice(px, BEVEL, 303, 130, 185, True)     # ice like the walls (no white "pillars")
    _frost_fill(px, SKIRT, 404, 215)
    _ice(px, INNER, 505, 45, 95, False)
    _frost_fill(px, CRYST, 606, 175)
    _draw_cracks(px, stage)
    return _png(TEX, TEX, px)

# --- geometry -------------------------------------------------------------

def _u(v):
    return round(8 + 16 * v, 4)

def _uv(region):
    x1, y1, x2, y2 = region
    s = 16 / TEX
    return [round(x1 * s, 4), round(y1 * s, 4), round(x2 * s, 4), round(y2 * s, 4)]

def _el(frm, to, faces, uv, rotation=None):
    e = {'from': [_u(v) for v in frm], 'to': [_u(v) for v in to], 'shade': False,
         'faces': {f: {'uv': uv, 'texture': '#t'} for f in faces}}
    if rotation:
        axis, angle, origin = rotation
        e['rotation'] = {'axis': axis, 'angle': angle, 'origin': [_u(v) for v in origin]}
    return e

def _model(stage):
    side, top, bev, skirt, inner, cryst = (_uv(r) for r in (SIDE, TOP, BEVEL, SKIRT, INNER, CRYST))
    e = []
    a, ytop = HW - BEV, HH - BEV
    # outer walls (both faces), shortened by the bevels
    for z in (-HW, HW):
        e.append(_el((-a, -HH, z), (a, ytop, z), ('north', 'south'), side))
    for x in (-HW, HW):
        e.append(_el((x, -HH, -a), (x, ytop, a), ('east', 'west'), side))
    # vertical edge bevels: planes along x, turned 45 degrees about y
    L = BEV * math.sqrt(2)
    c = HW - BEV / 2
    for sx, sz in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
        cx, cz = sx * c, sz * c
        ang = 45 if sx == sz else -45
        e.append(_el((cx - L / 2, -HH, cz), (cx + L / 2, ytop, cz), ('north', 'south'), bev,
                     ('y', ang, (cx, 0, cz))))
    # top face (inset) and the four top edge bevels
    e.append(_el((-a, HH, -a), (a, HH, a), ('up', 'down'), top))
    cy = HH - BEV / 2
    for sz in (1, -1):    # along x, sloping at the +z / -z edge: turned about x
        e.append(_el((-a, cy, sz * c - L / 2), (a, cy, sz * c + L / 2), ('up', 'down'), bev,
                     ('x', 45 if sz > 0 else -45, (0, cy, sz * c))))
    for sx in (1, -1):    # along z, sloping at the +x / -x edge: turned about z
        e.append(_el((sx * c - L / 2, cy, -a), (sx * c + L / 2, cy, a), ('up', 'down'), bev,
                     ('z', -45 if sx > 0 else 45, (sx * c, cy, 0))))
    # bottom
    e.append(_el((-HW, -HH, -HW), (HW, -HH, HW), ('up', 'down'), top))
    # frosted band around the base (just outside the walls)
    hb, sk = HW + 0.01, 0.2
    for z in (-hb, hb):
        e.append(_el((-a, -HH, z), (a, -HH + sk, z), ('north', 'south'), skirt))
    for x in (-hb, hb):
        e.append(_el((x, -HH, -a), (x, -HH + sk, a), ('east', 'west'), skirt))
    for sx, sz in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
        cx, cz = sx * (c + 0.007), sz * (c + 0.007)
        e.append(_el((cx - L / 2, -HH, cz), (cx + L / 2, -HH + sk, cz), ('north', 'south'), skirt,
                     ('y', 45 if sx == sz else -45, (cx, 0, cz))))
    # inner skin (fainter): depth
    hi, ti = HW - INSET, HH - INSET - 0.04
    for z in (-hi, hi):
        e.append(_el((-hi, -HH, z), (hi, ti, z), ('north', 'south'), inner))
    for x in (-hi, hi):
        e.append(_el((x, -HH, -hi), (x, ti, hi), ('east', 'west'), inner))
    e.append(_el((-hi, ti, -hi), (hi, ti, hi), ('up', 'down'), inner))
    # crystals growing out of the walls and the top (leaning outward)
    allf = ('north', 'south', 'east', 'west', 'up', 'down')
    for (x, y, z, s, h, axis, ang) in (
            (-0.32, -HH, HW - 0.03, 0.055, 0.34, 'x', 22.5),
            (0.25, -HH, -HW + 0.03, 0.045, 0.26, 'x', -22.5),
            (HW - 0.03, -0.05, 0.22, 0.045, 0.24, 'z', -22.5),
            (-HW + 0.03, -HH, -0.2, 0.06, 0.38, 'z', 22.5),
            (0.18, HH - 0.02, -0.16, 0.05, 0.2, 'y', 45)):
        e.append(_el((x - s, y, z - s), (x + s, y + h, z + s), allf, cryst, (axis, ang, (x, y, z))))
    ref = f'{NAMESPACE}:item/cryo_ice_cube_{stage}'
    return {'textures': {'t': ref, 'particle': ref}, 'elements': e}

def build(pack):
    for stage in range(3):
        pack.files[f'assets/{NAMESPACE}/textures/item/cryo_ice_cube_{stage}.png'] = _texture(stage)
        pack.add_item_model(f'cryo/ice_cube_{stage}', _model(stage))
