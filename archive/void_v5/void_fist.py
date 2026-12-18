"""Shadow Grasp models (Void ability 1, 2026-12-17 revision): solid shadow
shapes with a thin violet rim light, in the language of the HUD fist icon.

  helios:void/fist   a clenched fist, knuckles toward +z, palm down, thumb on
                     the left (-x); the projectile and the slam
  helios:void/grip   an open hand clamped on a body: palm facing +z, four
                     fingers reaching forward over it and hooking down, thumb
                     below; the latched hand
  helios:void/arm    a shadow forearm one block long along +z (0..1 from the
                     origin), stretched by the script to reach the anchor
  helios:void/pool   a small flat shadow pool, the mark at the cast spot

    make(pack)   adds them (called from void.py)
    py -3 -m helios_models.void_fist sheet.png   texture preview
"""
import json, sys

NS = 'helios'
TEX = 32                      # 4 swatches of 8 x 8 per row
SW = 8

def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

# near-black body, charcoal-violet planes, a thin violet rim, no bright pink
BLACK, DARK, BODY, PLANE = hexc('07050A'), hexc('0E0914'), hexc('150D1E'), hexc('1E1329')
RIM, RIM_HI, SHADE = hexc('4B2681'), hexc('6E3DB8'), hexc('2A1A3D')

def _swatches():
    """name -> 8x8 pixel rows. Row 0 is the face's TOP edge (v = 0)."""
    def fill(c):
        return [[c] * SW for _ in range(SW)]
    s = {}
    # top of the hand: plane colour, the FRONT (south, bottom row) edge lit
    t = fill(PLANE)
    for x in range(SW):
        t[SW - 1][x] = RIM_HI
        t[SW - 2][x] = RIM
    t[0] = [SHADE] * SW
    s['top'] = t
    # front faces (knuckles): dark, lit along the top edge
    f = fill(BODY)
    f[0] = [RIM_HI] * SW
    f[1] = [RIM] * SW
    f[SW - 1] = [BLACK] * SW
    s['front'] = f
    # sides: darker, a faint upper edge
    d = fill(DARK)
    d[0] = [SHADE] * SW
    s['side'] = d
    s['bottom'] = fill(BLACK)
    # the arm: black with one violet line down its length (u centre)
    a = fill(DARK)
    for y in range(SW):
        a[y][3] = RIM
        a[y][4] = RIM
    s['arm'] = a
    s['armside'] = fill(BLACK)
    # the pool: black, a violet rim on its outer edge
    p = fill(BLACK)
    p[0] = [RIM] * SW
    s['poolrim'] = p
    s['pool'] = fill(BLACK)
    return s

ORDER = ['top', 'front', 'side', 'bottom', 'arm', 'armside', 'poolrim', 'pool']

def _uv(name):
    i = ORDER.index(name)
    x, y = (i % 4) * SW, (i // 4) * SW
    k = 16 / TEX
    # a half-texel inset so filtering never reaches the neighbour swatch
    return [round((x + 0.25) * k, 4), round((y + 0.25) * k, 4), round((x + SW - 0.25) * k, 4), round((y + SW - 0.25) * k, 4)]

def texture():
    sw = _swatches()
    px = [(0, 0, 0, 0)] * (TEX * TEX)
    for i, name in enumerate(ORDER):
        ox, oy = (i % 4) * SW, (i // 4) * SW
        for y in range(SW):
            for x in range(SW):
                px[(oy + y) * TEX + ox + x] = sw[name][y][x] + (255,)
    return px

def box(fr, to, roles=None, rot=None):
    """roles: face -> swatch; default: up top, south front, down bottom, rest side."""
    r = {'up': 'top', 'south': 'front', 'down': 'bottom', 'north': 'side', 'east': 'side', 'west': 'side'}
    if roles:
        r.update(roles)
    el = {'from': [round(v, 3) for v in fr], 'to': [round(v, 3) for v in to],
          'faces': {f: {'uv': _uv(n), 'texture': '#t'} for f, n in r.items()}}
    if rot:
        el['rotation'] = rot
    return el

def fist():
    e = []
    # back of the hand and palm, the main mass
    e.append(box([3.6, 5.6, 1.6], [12.4, 10.6, 9.4]))
    # four curled fingers: knuckle row on top, the middle joints facing
    # forward, the tips tucked under (pinky a little lower and shorter)
    xs = [(3.6, 5.7), (5.85, 7.95), (8.1, 10.2), (10.35, 12.4)]
    for i, (x0, x1) in enumerate(xs):
        dy = -0.4 if i == 3 else 0.0
        dz = -0.4 if i == 3 else 0.0
        e.append(box([x0, 7.4 + dy, 9.2], [x1, 10.9 + dy, 11.6 + dz]))
        e.append(box([x0, 4.4 + dy, 10.4], [x1, 7.8 + dy, 12.8 + dz]))
        e.append(box([x0, 4.0 + dy, 8.2], [x1, 5.6 + dy, 10.6]), )
    # the thumb along the left side, its tip folded across the front
    e.append(box([2.2, 4.4, 5.4], [4.0, 7.2, 10.6]))
    e.append(box([3.8, 3.9, 10.6], [8.4, 6.1, 12.9]))
    # wrist and a short forearm stub tapering back
    e.append(box([5.0, 6.0, -1.6], [11.0, 10.2, 1.8], {'south': 'side'}))
    e.append(box([5.8, 6.6, -4.4], [10.2, 9.6, -1.4], {'south': 'side'}))
    return e

def grip():
    e = []
    # palm plate facing +z (it presses against the body)
    e.append(box([3.0, 3.6, 0.6], [13.0, 12.0, 3.6], {'south': 'side', 'north': 'top'}))
    # four fingers from the upper palm: forward, then hooking down
    xs = [(3.0, 5.3), (5.55, 7.85), (8.1, 10.4), (10.65, 13.0)]
    for i, (x0, x1) in enumerate(xs):
        top = 12.8 if i in (1, 2) else 12.2
        e.append(box([x0, top - 3.0, 3.6], [x1, top, 9.0]))
        e.append(box([x0, top - 5.6, 8.0], [x1, top - 1.2, 11.2]))
        e.append(box([x0, top - 7.4, 9.4], [x1, top - 4.8, 11.8]))
    # the thumb from the lower palm, forward and up
    e.append(box([3.4, 2.4, 3.4], [6.4, 5.0, 9.4]))
    e.append(box([3.4, 3.6, 8.6], [6.4, 7.0, 11.2]))
    # the wrist behind the palm (toward the arm)
    e.append(box([5.0, 5.0, -2.6], [11.0, 10.6, 0.8], {'south': 'side'}))
    return e

def arm():
    # an octagonal shadow beam: two square bars, one turned 45 degrees,
    # from z = 8 to z = 24 (0..1 block from the origin along +z)
    r = {'up': 'arm', 'down': 'armside', 'east': 'armside', 'west': 'armside', 'north': 'armside', 'south': 'armside'}
    a = box([6.0, 6.0, 8.0], [10.0, 10.0, 24.0], r)
    b = box([6.15, 6.15, 8.0], [9.85, 9.85, 24.0], r, {'origin': [8, 8, 8], 'axis': 'z', 'angle': 45})
    return [a, b]

def pool():
    # a flat octagon: a black core and violet-rimmed edge pieces
    e = [box([4.5, 0.0, 4.5], [11.5, 0.4, 11.5], {'up': 'pool', 'south': 'pool', 'north': 'pool', 'east': 'pool', 'west': 'pool'})]
    e.append(box([2.6, 0.0, 5.6], [13.4, 0.3, 10.4], {'up': 'poolrim'}))
    e.append(box([5.6, 0.0, 2.6], [10.4, 0.3, 13.4], {'up': 'poolrim'}))
    return e

MODELS = {'fist': fist, 'grip': grip, 'arm': arm, 'pool': pool}

def make(pack):
    pack.files[f'assets/{NS}/textures/item/void_shadow.png'] = _png(TEX, TEX, texture())
    for name, fn in MODELS.items():
        model = {'textures': {'t': f'{NS}:item/void_shadow', 'particle': f'{NS}:item/void_shadow'}, 'elements': fn()}
        pack.files[f'assets/{NS}/models/item/void/{name}.json'] = json.dumps(model).encode()
        pack.files[f'assets/{NS}/items/void/{name}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/{name}'}}).encode()

def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

if __name__ == '__main__':
    from PIL import Image
    im = Image.new('RGBA', (TEX, TEX)); im.putdata(texture())
    im.resize((TEX * 12, TEX * 12), Image.NEAREST).save(sys.argv[1])
