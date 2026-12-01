"""Cryo / Rupture freeze: the block of ice a frozen player is sealed in.

Redesign 2026-12-01 ("an enlarged Minecraft ice block, cleaner").
ONE model per stage, helios:cryo/ice_cube_0 (fresh), _1 (cracks start,
1 s), _2 (cracks extend and branch, 2 s) and _3 (the same cracks lit
bright, shown for 2 ticks as it shatters). The server swaps the display's
item between them, so a stage change is one entity update.

Geometry, at true size (16 units = 1 block), centred on the model origin,
1.35 x 2.3 x 1.35, symmetric, nothing decorative:
- four walls and a top: zero-thickness planes with BOTH faces (the victim
  sees the ice from inside, others see near and far walls through it);
- slim 45-degree bevels on the four vertical and four top edges;
- a bottom, and a faint inner skin 0.1 inside the walls, so the player
  reads as embedded in thick ice rather than in a glass case.

Texture: hand-placed pixel art at the game's own scale (16 texels per
block, so the faces are 22 x 37 texels and look like vanilla blocks).
A limited palette: pale translucent cyan, medium ice blue, soft white and
a few darker blue accents. The middle of each face is the clearest part
(the victim stays visible); frost gathers on the edges and corners; two
light streaks and two small sparkles per face; no noise and no gradients.
Cracks are a fixed set of angular pixel polylines that start at the
edges: stage 1 draws their first parts, stage 2 extends them and adds
branches, stage 3 draws exactly the stage-2 cracks in bright white.
"""
from .common import NAMESPACE
import struct, zlib

W, H = 1.35, 2.3            # the server places the model by freeze-cube-height (2.3)
HW, HH = W / 2, H / 2
BEV = 0.07                  # slim bevel on the vertical and top edges
INSET = 0.1                 # faint inner skin
TEX = 128
FW, FH = 22, 37             # face size in texels (16 per block)

SIDE_A = (0, 0, FW, FH)            # north / south walls
SIDE_B = (24, 0, 24 + FW, FH)      # east / west walls (mirrored art)
INNER = (48, 0, 48 + FW, FH)       # inner skin
TOP = (72, 0, 72 + FW, FW)         # top and bottom
BEV_V = (96, 0, 98, FH)            # vertical bevel strip
BEV_T = (100, 0, 100 + FW, 2)      # top bevel strip

# palette (RGB); alpha is chosen per use
CLEAR = (178, 228, 250)    # pale translucent cyan
LIGHT = (214, 242, 255)    # light streaks, frost
WHITE = (242, 251, 255)    # #F2FBFF highlights
MID = (121, 196, 236)      # medium ice blue
ICE = (69, 154, 199)       # #459AC7 accents
DEEP = (40, 107, 150)      # #286B96 crack lines

# cracks on a 22 x 37 face, as polylines of texel points starting at an edge:
# (stage-1 part, stage-2 extension, [branches from a stage-1 point])
CRACKS_SIDE = [
    ([(0, 24), (3, 22), (5, 22), (7, 20)], [(7, 20), (9, 17), (9, 15), (12, 13)], [[(5, 22), (7, 25), (8, 27)]]),
    ([(21, 3), (18, 5), (17, 8)], [(17, 8), (15, 10), (15, 13)], [[(17, 8), (19, 11), (20, 13)]]),
    ([(14, 36), (14, 33), (12, 31)], [(12, 31), (12, 29), (15, 26), (17, 25)], [[(12, 31), (9, 32)]]),
]
CRACKS_TOP = [
    ([(0, 0), (3, 3)], [(3, 3), (6, 4), (8, 7)], [[(6, 4), (8, 2)]]),
    ([(21, 15), (18, 16)], [(18, 16), (16, 19)], []),
]


def _png(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


class _Face:
    """A w x h pixel canvas; painted, then copied into the atlas."""
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]

    def put(self, x, y, rgb, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = (rgb, a)

    def get(self, x, y):
        return self.px[y][x]

    def line(self, a, b):
        """Bresenham texels from a to b (inclusive)."""
        (x0, y0), (x1, y1) = a, b
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err, out = dx + dy, []
        while True:
            out.append((x0, y0))
            if (x0, y0) == (x1, y1):
                return out
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sx
            if e2 <= dx:
                err += dx; y0 += sy


def _ice_face(w, h, base_alpha, streaks=True, mirror=False):
    f = _Face(w, h)
    for y in range(h):
        for x in range(w):
            e = min(x, w - 1 - x, y, h - 1 - y)
            if e == 0:
                f.put(x, y, LIGHT, 200)                      # the thin frosted border
            elif e == 1:
                f.put(x, y, CLEAR, base_alpha + 52)
                if (x * 3 + y * 5) % 4 == 0:
                    f.put(x, y, LIGHT, 165)                  # broken second frost row
            elif e == 2 and (x * 7 + y * 3) % 6 == 0:
                f.put(x, y, LIGHT, 130)                      # a few specks further in
            else:
                f.put(x, y, CLEAR, base_alpha + (22 if e < 4 else 0))
    # frost gathered in the corners: small stepped triangles
    for cx, cy, sx, sy in ((0, 0, 1, 1), (w - 1, 0, -1, 1), (0, h - 1, 1, -1), (w - 1, h - 1, -1, -1)):
        for i in range(4):
            for j in range(4 - i):
                a = 215 if i + j <= 1 else (185 if i + j == 2 else 150)
                f.put(cx + sx * i, cy + sy * j, WHITE if i + j <= 2 else LIGHT, a)
    # where the ice grips the ground: a slightly heavier frost along the bottom
    for x in range(1, w - 1):
        if x % 2 == 0:
            f.put(x, h - 2, LIGHT, 175)
        if x % 3 == 1:
            f.put(x, h - 3, LIGHT, 140)
    if not streaks:
        return f
    def m(x):
        return w - 1 - x if mirror else x
    # two light streaks (vanilla ice's diagonal glints), upper left and lower right
    for (a, b, al) in (((3, 13), (9, 7), 150), ((5, 15), (8, 12), 120), ((13, 31), (18, 26), 140)):
        for x, y in f.line(a, b):
            if y < h:
                f.put(m(x), y, LIGHT, al)
    # medium blue and darker accents, sparse, near the edges
    for (x, y) in ((2, 19), (3, 20), (19, 28), (18, 29), (4, 31)):
        if y < h:
            f.put(m(x), y, MID, base_alpha + 60)
    for (x, y) in ((3, 21), (18, 9)):
        if y < h:
            f.put(m(x), y, ICE, 165)
    # two small crystalline sparkles
    for (x, y) in ((6, 25), (15, 6)):
        if y < h:
            f.put(m(x), y, WHITE, 240)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                f.put(m(x) + dx, y + dy, LIGHT, 190)
    return f


def _cracks(f, cracks, stage, mirror=False):
    """Stage 1: first parts. Stage 2: extended with branches. Stage 3: as 2, lit."""
    if stage < 1:
        return
    lines = []
    for part1, ext, branches in cracks:
        lines.append(part1)
        if stage >= 2:
            lines.append(ext)
            lines.extend(branches)
    cells = set()
    for pts in lines:
        for i in range(len(pts) - 1):
            cells.update(f.line(pts[i], pts[i + 1]))
    if mirror:
        cells = {(f.w - 1 - x, y) for x, y in cells}
    lit = stage >= 3
    for x, y in cells:                                       # one soft glint beside each crack texel
        n = (x + 1, y - 1) if not lit else None
        if n and n not in cells:
            f.put(n[0], n[1], WHITE, 205)
    if lit:
        for x, y in cells:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + dx, y + dy) not in cells:
                    f.put(x + dx, y + dy, LIGHT, 225)
    for x, y in cells:
        f.put(x, y, WHITE if lit else DEEP, 255 if lit else 225)


def _blit(px, region, f):
    x1, y1, _, _ = region
    for y in range(f.h):
        for x in range(f.w):
            v = f.get(x, y)
            if v:
                rgb, a = v
                px[(y1 + y) * TEX + x1 + x] = tuple(rgb) + (max(0, min(255, int(a))),)


def _texture(stage):
    px = [(0, 0, 0, 0)] * (TEX * TEX)
    a = _ice_face(FW, FH, 92)
    _cracks(a, CRACKS_SIDE, stage)
    _blit(px, SIDE_A, a)
    b = _ice_face(FW, FH, 92, mirror=True)
    _cracks(b, CRACKS_SIDE, stage, mirror=True)
    _blit(px, SIDE_B, b)
    t = _ice_face(FW, FW, 105, streaks=False)
    for x, y in t.line((4, 12), (10, 6)):
        t.put(x, y, LIGHT, 140)
    _cracks(t, CRACKS_TOP, stage)
    _blit(px, TOP, t)
    inner = _Face(FW, FH)                                    # faint depth layer, plain
    for y in range(FH):
        for x in range(FW):
            e = min(x, FW - 1 - x, y, FH - 1 - y)
            inner.put(x, y, LIGHT if e == 0 else CLEAR, 70 if e == 0 else 38)
    _blit(px, INNER, inner)
    for region in (BEV_V, BEV_T):                            # bevels: the frosted edge itself
        x1, y1, x2, y2 = region
        for y in range(y1, y2):
            for x in range(x1, x2):
                k = (y if region is BEV_V else x)
                px[y * TEX + x] = (LIGHT if k % 5 else WHITE) + (190,)
    return _png(TEX, TEX, px)

# --- geometry -------------------------------------------------------------

def _u(v):
    return round(8 + 16 * v, 4)

def _uv(region, flip=False):
    x1, y1, x2, y2 = region
    s = 16 / TEX
    uv = [round(x1 * s, 4), round(y1 * s, 4), round(x2 * s, 4), round(y2 * s, 4)]
    if flip:
        uv[0], uv[2] = uv[2], uv[0]
    return uv

def _el(frm, to, faces, rotation=None):
    """faces: {face name: uv}."""
    e = {'from': [_u(v) for v in frm], 'to': [_u(v) for v in to], 'shade': False,
         'faces': {f: {'uv': uv, 'texture': '#t'} for f, uv in faces.items()}}
    if rotation:
        axis, angle, origin = rotation
        e['rotation'] = {'axis': axis, 'angle': angle, 'origin': [_u(v) for v in origin]}
    return e

def _model(stage):
    sa, sb, top, inner, bv, bt = (_uv(SIDE_A), _uv(SIDE_B), _uv(TOP), _uv(INNER), _uv(BEV_V), _uv(BEV_T))
    # the face seen from inside is mirrored, so the art lines up through the ice
    sa_in, sb_in = _uv(SIDE_A, True), _uv(SIDE_B, True)
    e = []
    a, ytop = HW - BEV, HH - BEV
    for z, out, inn in ((-HW, 'north', 'south'), (HW, 'south', 'north')):
        e.append(_el((-a, -HH, z), (a, ytop, z), {out: sa, inn: sa_in}))
    for x, out, inn in ((-HW, 'west', 'east'), (HW, 'east', 'west')):
        e.append(_el((x, -HH, -a), (x, ytop, a), {out: sb, inn: sb_in}))
    # vertical edge bevels: planes along x, turned 45 degrees about y
    L = BEV * 2 ** 0.5
    c = HW - BEV / 2
    for sx, sz in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
        cx, cz = sx * c, sz * c
        e.append(_el((cx - L / 2, -HH, cz), (cx + L / 2, ytop, cz), {'north': bv, 'south': bv},
                     ('y', 45 if sx == sz else -45, (cx, 0, cz))))
    # top (inset by the bevels) and the four sloping top edges
    e.append(_el((-a, HH, -a), (a, HH, a), {'up': top, 'down': top}))
    cy = HH - BEV / 2
    for sz in (1, -1):
        e.append(_el((-a, cy, sz * c - L / 2), (a, cy, sz * c + L / 2), {'up': bt, 'down': bt},
                     ('x', 45 if sz > 0 else -45, (0, cy, sz * c))))
    for sx in (1, -1):
        e.append(_el((sx * c - L / 2, cy, -a), (sx * c + L / 2, cy, a), {'up': bt, 'down': bt},
                     ('z', -45 if sx > 0 else 45, (sx * c, cy, 0))))
    e.append(_el((-HW, -HH, -HW), (HW, -HH, HW), {'up': top, 'down': top}))
    # faint inner skin
    hi, ti = HW - INSET, HH - INSET
    for z in (-hi, hi):
        e.append(_el((-hi, -HH, z), (hi, ti, z), {'north': inner, 'south': inner}))
    for x in (-hi, hi):
        e.append(_el((x, -HH, -hi), (x, ti, hi), {'east': inner, 'west': inner}))
    e.append(_el((-hi, ti, -hi), (hi, ti, hi), {'up': inner, 'down': inner}))
    ref = f'{NAMESPACE}:item/cryo_ice_cube_{stage}'
    return {'textures': {'t': ref, 'particle': ref}, 'elements': e}

def build(pack):
    for stage in range(4):
        pack.files[f'assets/{NAMESPACE}/textures/item/cryo_ice_cube_{stage}.png'] = _texture(stage)
        pack.add_item_model(f'cryo/ice_cube_{stage}', _model(stage))
