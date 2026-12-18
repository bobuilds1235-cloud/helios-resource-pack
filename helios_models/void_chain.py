"""Soul Tether v6: a chain of condensed Void energy (owner brief V6, 2026-12-18).

Three link designs (all: length along model y, the ring in the xy plane,
open centre, flat pixel-art material, no metal shading):

  A  broad angular octagon, flattened sides, cut corners
  B  rounded stadium ring of 22.5 degree pieces, slimmer, flowing
  C  chunky octagon: a heavy dark body with a violet inner contour

Each design has energy levels for the health pulse and a fractured state:

  helios:void/chain_<v>         resting: near-black / charcoal purple, a thin
                                violet channel on the inner faces
  helios:void/chain_<v>_e1..e3  the pulse passing: e1 deep violet, e2 light
                                purple, e3 the lavender core
  helios:void/chain_<v>_x       fractured (breaking): one corner piece gone,
                                its neighbours shifted, the channel dimmed

Model units: 16 = 1 block at scale 1. Sizes follow the brief (length
0.45-0.6, width 0.25-0.35, thickness 0.08-0.12 block).
"""
import json, math

NS = 'helios'

def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)

# resting palette (brief section 50) and the pulse palette
REST = dict(edge=hexc('100A19'), body=hexc('211332'), ridge=hexc('382055'), inner=hexc('58318A'), hi=hexc('8050BA'))
LEVELS = {
    '': REST,
    '_e1': dict(edge=hexc('211332'), body=hexc('382055'), ridge=hexc('58318A'), inner=hexc('8C57C9'), hi=hexc('B58AEF')),
    '_e2': dict(edge=hexc('382055'), body=hexc('58318A'), ridge=hexc('8C57C9'), inner=hexc('B58AEF'), hi=hexc('D0B5FF')),
    '_e3': dict(edge=hexc('58318A'), body=hexc('8C57C9'), ridge=hexc('B58AEF'), inner=hexc('E8D9FF'), hi=hexc('FFFFFF')),
    '_x': dict(edge=hexc('0B0712'), body=hexc('1A0F28'), ridge=hexc('2A1840'), inner=hexc('3C2160'), hi=hexc('58318A')),
}
# a 16 x 16 texture of 4 x 4 swatches; front faces use a banded swatch
SW = {'edge': (0, 0), 'body': (4, 0), 'ridge': (8, 0), 'inner': (12, 0), 'front': (0, 4), 'hi': (4, 4)}


def texture(pal):
    img = [pal['edge']] * 256
    for name, (u, v) in SW.items():
        for y in range(4):
            for x in range(4):
                if name == 'front':
                    c = pal['edge'] if x in (0, 3) else (pal['ridge'] if x == 1 else pal['body'])
                else:
                    c = pal[name]
                img[(v + y) * 16 + u + x] = c
    return img


def face(role, rot90=False):
    u, v = SW[role]
    f = {'uv': [u + 0.25, v + 0.25, u + 3.75, v + 3.75], 'texture': '#t'}
    if rot90:
        f['rotation'] = 90
    return f


def bar(cx, cy, L, w, t, ang, inner_dir):
    """A straight bar centred at (cx, cy) in the ring plane, long along y
    before rotating by ang (degrees, a multiple of 22.5) about z. inner_dir:
    which local x side faces the ring's centre ('east' or 'west')."""
    outer = 'west' if inner_dir == 'east' else 'east'
    el = {'from': [round(cx - w / 2, 4), round(cy - L / 2, 4), round(8 - t / 2, 4)],
          'to': [round(cx + w / 2, 4), round(cy + L / 2, 4), round(8 + t / 2, 4)],
          'faces': {'north': face('front'), 'south': face('front'), inner_dir: face('inner'),
                    outer: face('body'), 'up': face('edge'), 'down': face('edge')}}
    if ang:
        el['rotation'] = {'origin': [round(cx, 4), round(cy, 4), 8], 'axis': 'z', 'angle': ang}
    return el


def octagon(a, b, c, w, t, drop=None):
    """Elongated octagon outline: half-length a (y), half-width b (x), corner
    cut c; bars of width w, thickness t. drop: index of a corner to leave out
    (fractured)."""
    els = []
    k = w / 4
    # sides
    for sx in (-1, 1):
        els.append(bar(8 + sx * (b - w / 2), 8, 2 * (a - c) + w * 0.5, w, t, 0, 'east' if sx < 0 else 'west'))
    # ends (long along x: a bar along y rotated would need 90 deg; build it directly)
    for sy in (-1, 1):
        L = 2 * (b - c) + w * 0.5
        y = 8 + sy * (a - w / 2)
        el = {'from': [round(8 - L / 2, 4), round(y - w / 2, 4), round(8 - t / 2, 4)],
              'to': [round(8 + L / 2, 4), round(y + w / 2, 4), round(8 + t / 2, 4)],
              'faces': {'north': face('front', True), 'south': face('front', True),
                        ('down' if sy > 0 else 'up'): face('inner'), ('up' if sy > 0 else 'down'): face('body'),
                        'east': face('edge'), 'west': face('edge')}}
        els.append(el)
    # 45 degree corners
    i = 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            i += 1
            if drop == i:
                continue
            cx = 8 + sx * (b - c / 2 - k)
            cy = 8 + sy * (a - c / 2 - k)
            ang = 45 if sx * sy > 0 else -45
            els.append(bar(cx, cy, (c - w / 2) * math.sqrt(2) + w * 0.55, w * 0.96, t * 0.98, ang, 'east' if sx < 0 else 'west'))
    return els


def stadium(r, half, w, t, drop=None):
    """Two half-rings of 22.5 degree pieces joined by straight sides."""
    els = []
    for sx in (-1, 1):
        els.append(bar(8 + sx * (r - w / 2), 8, 2 * half + w * 0.4, w, t, 0, 'east' if sx < 0 else 'west'))
    seg = 2 * (r - w / 2) * math.tan(math.radians(11.25)) + w * 0.55
    n = 0
    for sy in (-1, 1):
        for k in range(1, 8):
            n += 1
            if drop == n:
                continue
            th = math.radians(k * 22.5)
            cx = 8 + (r - w / 2) * math.cos(th)
            cy = 8 + sy * (half + (r - w / 2) * math.sin(th))
            # a piece tangent to the circle (rotations are 22.5 degree steps)
            phi = sy * k * 22.5 + 90
            while phi > 90:
                phi -= 180
            while phi <= -90:
                phi += 180
            inner_y = 'down' if sy > 0 else 'up'
            outer_y = 'up' if sy > 0 else 'down'
            if abs(phi) <= 45:
                el = {'from': [round(cx - seg / 2, 4), round(cy - w / 2, 4), round(8 - t / 2, 4)],
                      'to': [round(cx + seg / 2, 4), round(cy + w / 2, 4), round(8 + t / 2, 4)],
                      'faces': {'north': face('front', True), 'south': face('front', True),
                                inner_y: face('inner'), outer_y: face('body'),
                                'east': face('edge'), 'west': face('edge')}}
                if phi:
                    el['rotation'] = {'origin': [round(cx, 4), round(cy, 4), 8], 'axis': 'z', 'angle': phi}
                els.append(el)
            else:
                a = phi - 90 if phi > 0 else phi + 90
                els.append(bar(cx, cy, seg, w, t, a, 'east' if cx < 8 else 'west'))
    return els


DESIGNS = {
    'a': lambda drop=None: octagon(4.4, 2.75, 1.5, 1.35, 1.5, drop),
    'b': lambda drop=None: stadium(2.55, 1.75, 1.05, 1.3, drop),
    'c': lambda drop=None: octagon(4.1, 2.85, 1.25, 1.85, 1.9, drop),
}


def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def make(pack):
    for lv, pal in LEVELS.items():
        pack.files[f'assets/{NS}/textures/item/void_chain{lv}.png'] = _png(16, 16, texture(pal))
    # the game uses design a (chosen 2026-12-18); b and c stay here for previews
    for v, fn in (('a', DESIGNS['a']),):
        for lv in LEVELS:
            els = fn(drop=2 if lv == '_x' else None)
            if v == 'c' and lv != '_x':
                pass
            name = f'chain_{v}{lv}'
            model = {'textures': {'t': f'{NS}:item/void_chain{lv}', 'particle': f'{NS}:item/void_chain{lv}'},
                     'elements': els}
            pack.files[f'assets/{NS}/models/item/void/{name}.json'] = json.dumps(model).encode()
            pack.files[f'assets/{NS}/items/void/{name}.json'] = json.dumps(
                {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/{name}'}}).encode()

# v7 (2026-12-18): the chain is particles now; style 3 (hybrid) keeps only
# a thin dark core per link: helios:void/chain_core, a slim stadium ring
# 0.4 x 0.22 block, 0.03 thick, near-black with a faint purple inner face.
CORE = dict(edge=hexc('100819'), body=hexc('170D24'), ridge=hexc('241535'), inner=hexc('35204F'), hi=hexc('4A2C6E'))


CORE_LEVELS = {
    '': CORE,
    '_e1': dict(edge=hexc('35204F'), body=hexc('4A2C6E'), ridge=hexc('7541B5'), inner=hexc('8C57C9'), hi=hexc('B68AF5')),
    '_e2': dict(edge=hexc('7541B5'), body=hexc('8C57C9'), ridge=hexc('B68AF5'), inner=hexc('D9BEFF'), hi=hexc('F0E4FF')),
    '_e3': dict(edge=hexc('B68AF5'), body=hexc('D9BEFF'), ridge=hexc('F0E4FF'), inner=hexc('FFFFFF'), hi=hexc('FFFFFF')),
    '_x': dict(edge=hexc('0A0510'), body=hexc('120A1C'), ridge=hexc('1C1029'), inner=hexc('2A1840'), hi=hexc('35204F')),
}


def make_core(pack):
    for lv, pal in CORE_LEVELS.items():
        tex = f'void_chain_core{lv}'
        pack.files[f'assets/{NS}/textures/item/{tex}.png'] = _png(16, 16, texture(pal))
        els = stadium(2.0, 1.6, 0.45, 0.45, drop=(3 if lv == '_x' else None))
        model = {'textures': {'t': f'{NS}:item/{tex}', 'particle': f'{NS}:item/{tex}'}, 'elements': els}
        pack.files[f'assets/{NS}/models/item/void/chain_core{lv}.json'] = json.dumps(model).encode()
        pack.files[f'assets/{NS}/items/void/chain_core{lv}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/chain_core{lv}'}}).encode()