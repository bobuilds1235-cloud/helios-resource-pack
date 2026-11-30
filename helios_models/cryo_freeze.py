"""Cryo / Rupture freeze: the translucent ice cube a frozen player is sealed in.

ONE model per crack stage, helios:cryo/ice_cube_0 (fresh), _1 (small
cracks, 1 s) and _2 (large cracks, 2 s); the server swaps the display's item
between them, so a stage change is one entity update.

Geometry, at true size (16 units = 1 block), centred on the model origin:
- six zero-thickness walls, each with BOTH faces, so the frozen player sees
  the ice from inside and others see the near and far walls through the
  translucency (depth, not a flat box);
- frost rim strips along the four vertical edges (opaque pale ice);
- four small clinging crystals at the base corners.

Texture (64 x 64, one per stage): frosted translucent pale blue with soft
noise and diagonal frost streaks, darker blue edge borders, white
highlights along the upper and left edges, and procedurally drawn cracks
(dark blue line with a white glint) that grow with the stage.
"""
import math, random, struct, zlib
from .common import NAMESPACE

CUBE_W, CUBE_H = 1.35, 2.3          # freeze-cube-width / -height on the server
TEX = 64
SIDE_PX = round(TEX * CUBE_W / CUBE_H)   # side art keeps the wall's aspect: 38 x 64
TOP = (40, 0, 64, 24)                    # top/bottom art region (x1, y1, x2, y2) px
RIM = (40, 28, 48, 36)                   # opaque frost for rims and crystals

WHITE = (242, 251, 255)
PALE = (191, 234, 255)
CYAN = (121, 213, 245)
DARK = (69, 154, 199)

def _png(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))

def _panel(px, x1, y1, x2, y2, rng):
    """Frosted wall art inside the given pixel rectangle."""
    w, h = x2 - x1, y2 - y1
    for y in range(y1, y2):
        for x in range(x1, x2):
            n = rng.uniform(-1, 1)
            # diagonal frost streaks
            streak = 0.5 + 0.5 * math.sin((x - y * 0.55) * 0.55 + rng.uniform(-0.4, 0.4))
            base = _mix(_mix(PALE, CYAN, 0.25), WHITE, 0.2 + 0.3 * streak + 0.08 * n)
            a = int(110 + 38 * streak + 10 * n)
            px[y * TEX + x] = base + (a,)
    # darker blue edges (2 px) with a white highlight just inside the top/left
    for y in range(y1, y2):
        for x in range(x1, x2):
            ex = min(x - x1, x2 - 1 - x)
            ey = min(y - y1, y2 - 1 - y)
            e = min(ex, ey)
            if e == 0:
                px[y * TEX + x] = DARK + (215,)
            elif e == 1:
                px[y * TEX + x] = _mix(DARK, CYAN, 0.5) + (180,)
            elif e == 2 and (y - y1 == 2 or x - x1 == 2):
                px[y * TEX + x] = WHITE + (205,)

def _line(px, region, a, b, rgba, glint):
    x1, y1, x2, y2 = region
    (ax, ay), (bx, by) = a, b
    n = int(max(abs(bx - ax), abs(by - ay))) + 1
    for i in range(n):
        t = i / max(1, n - 1)
        x, y = int(round(ax + (bx - ax) * t)), int(round(ay + (by - ay) * t))
        if x1 + 2 < x < x2 - 2 and y1 + 2 < y < y2 - 2:
            px[y * TEX + x] = rgba
            if glint and x + 1 < x2 - 2:
                px[y * TEX + x + 1] = WHITE + (230,)

def _crack(px, region, start, length, angle, rng, depth):
    """A jagged crack with optional branches."""
    x, y = start
    pts = [(x, y)]
    seg = max(2, length // 4)
    for _ in range(4):
        angle += rng.uniform(-0.7, 0.7)
        x, y = x + math.cos(angle) * seg, y + math.sin(angle) * seg
        pts.append((x, y))
    for i in range(len(pts) - 1):
        _line(px, region, pts[i], pts[i + 1], DARK + (235,), True)
        if depth > 0 and rng.random() < 0.5:
            _crack(px, region, (int(pts[i + 1][0]), int(pts[i + 1][1])), length // 2,
                   angle + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2), rng, depth - 1)

def _texture(stage):
    rng = random.Random(42)          # same frost on every stage; only cracks differ
    px = [(0, 0, 0, 0)] * (TEX * TEX)
    side = (0, 0, SIDE_PX, TEX)
    _panel(px, *side, rng)
    _panel(px, *TOP, rng)
    for y in range(RIM[1], RIM[3]):
        for x in range(RIM[0], RIM[2]):
            px[y * TEX + x] = _mix(WHITE, PALE, rng.uniform(0, 0.6)) + (255,)
    crng = random.Random(7)
    if stage >= 1:   # small cracks starting near the corners
        _crack(px, side, (6, 52), 12, -1.1, crng, 0)
        _crack(px, side, (30, 10), 10, 2.2, crng, 0)
        _crack(px, TOP, (46, 6), 8, 0.7, crng, 0)
    if stage >= 2:   # large branching cracks across the wall
        _crack(px, side, (4, 34), 30, -0.35, crng, 2)
        _crack(px, side, (33, 58), 26, -2.4, crng, 2)
        _crack(px, side, (18, 4), 22, 1.5, crng, 1)
        _crack(px, TOP, (60, 18), 16, -2.5, crng, 1)
    return _png(TEX, TEX, px)

def _uv(region):
    x1, y1, x2, y2 = region
    s = 16 / TEX
    return [round(x1 * s, 4), round(y1 * s, 4), round(x2 * s, 4), round(y2 * s, 4)]

def _u(v):
    return round(8 + 16 * v, 4)

def _model(stage):
    hw, hh = CUBE_W / 2, CUBE_H / 2
    side_uv, top_uv, rim_uv = _uv((0, 0, SIDE_PX, TEX)), _uv(TOP), _uv(RIM)
    tex = '#t'
    def face(uv):
        return {'uv': uv, 'texture': tex}
    elems = []
    # walls: zero thickness, both faces
    for z in (-hw, hw):
        elems.append({'from': [_u(-hw), _u(-hh), _u(z)], 'to': [_u(hw), _u(hh), _u(z)],
                      'shade': False, 'faces': {'north': face(side_uv), 'south': face(side_uv)}})
    for x in (-hw, hw):
        elems.append({'from': [_u(x), _u(-hh), _u(-hw)], 'to': [_u(x), _u(hh), _u(hw)],
                      'shade': False, 'faces': {'east': face(side_uv), 'west': face(side_uv)}})
    for y in (-hh, hh):
        elems.append({'from': [_u(-hw), _u(y), _u(-hw)], 'to': [_u(hw), _u(y), _u(hw)],
                      'shade': False, 'faces': {'up': face(top_uv), 'down': face(top_uv)}})
    # frost rims on the vertical edges
    r = 0.05
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * hw, sz * hw
            elems.append({'from': [_u(x - r), _u(-hh), _u(z - r)], 'to': [_u(x + r), _u(hh), _u(z + r)],
                          'shade': False, 'faces': {k: face(rim_uv) for k in ('north', 'south', 'east', 'west')}})
    # clinging crystals at the base corners, turned 45 degrees
    for i, (sx, sz, s, hgt) in enumerate(((-1, -1, 0.16, 0.42), (1, -1, 0.12, 0.32), (1, 1, 0.18, 0.5), (-1, 1, 0.11, 0.28))):
        cx, cz = sx * (hw + 0.02), sz * (hw + 0.02)
        elems.append({'from': [_u(cx - s), _u(-hh), _u(cz - s)], 'to': [_u(cx + s), _u(-hh + hgt), _u(cz + s)],
                      'rotation': {'origin': [_u(cx), _u(-hh), _u(cz)], 'axis': 'y', 'angle': 45 if i % 2 == 0 else -22.5},
                      'shade': False,
                      'faces': {k: face(rim_uv) for k in ('north', 'south', 'east', 'west', 'up')}})
    ref = f'{NAMESPACE}:item/cryo_ice_cube_{stage}'
    return {'textures': {'t': ref, 'particle': ref}, 'elements': elems}

def build(pack):
    for stage in range(3):
        pack.files[f'assets/{NAMESPACE}/textures/item/cryo_ice_cube_{stage}.png'] = _texture(stage)
        pack.add_item_model(f'cryo/ice_cube_{stage}', _model(stage))
