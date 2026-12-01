"""Cryo / Brittle: the orbiting ice shard, an ice dagger.

ONE cohesive crystal pointing along +z (the item display's facing), centred
on the model origin, at full size (16 units = 1 block; the server scales
it, brittle-model-scale). Built from two layers:

- an opaque core that is the dagger's spine: a thick, blunt rear, a long
  body tapering in steps to a needle tip. Every core segment is turned 45
  degrees about z, so the cross-section is a diamond. The colour runs from
  deep ice blue at the base to frost white at the tip;
- a translucent pale shell around the body, alternating 45-degree and
  0-degree segments so the cross-section is roughly octagonal: eight
  facets that catch the light as the shard rolls. The darker core shows
  through it, which gives depth;
- one small spur crystal leaning off the base and a slightly raised front
  shell, for a natural, slightly asymmetric silhouette.

Every face gets its own 8 x 8 texture tile (128 x 128 texture): its base
colour with fine noise, a frost-white highlight along one long edge, a
darker edge opposite and a few frost specks. "Lit" facets (up, east) are
brighter than "shaded" ones (down, west), and the step ledges facing the
tip are near-white highlights. Shards spin freely, so the lighting is
stylised rather than pre-compensated for one facing.
"""
import random
from .common import NAMESPACE

TEX, TILE = 128, 8

FROST = (242, 251, 255)   # #F2FBFF
PALE = (191, 234, 255)    # #BFEAFF
CYAN = (121, 213, 245)    # #79D5F5
ICE = (69, 154, 199)      # #459AC7
DEEP = (40, 107, 150)     # #286B96

def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


class Tiles:
    """One 8 x 8 tile per distinct (colour, alpha, style) face look."""

    def __init__(self):
        self.keys, self.px = [], [(0, 0, 0, 0)] * (TEX * TEX)

    def uv(self, rgb, alpha, style):
        key = (rgb, alpha, style)
        if key not in self.keys:
            self.keys.append(key)
            self._paint(len(self.keys) - 1, rgb, alpha, style)
        i = self.keys.index(key)
        per = TEX // TILE
        col, row = i % per, i // per
        s = 16 / TEX
        return [round(col * TILE * s, 4), round(row * TILE * s, 4),
                round((col + 1) * TILE * s, 4), round((row + 1) * TILE * s, 4)]

    def _paint(self, i, rgb, alpha, style):
        per = TEX // TILE
        ox, oy = (i % per) * TILE, (i // per) * TILE
        rng = random.Random(1000 + i)
        for y in range(TILE):
            for x in range(TILE):
                c = _mix(rgb, FROST if rng.random() < 0.5 else DEEP, rng.uniform(0, 0.06))
                a = alpha
                if style == 'facet':
                    if x == 0:                      # frost-white highlight edge
                        c, a = _mix(c, FROST, 0.7), max(alpha, 235)
                    elif x == TILE - 1:             # darker far edge
                        c = _mix(c, DEEP, 0.25)
                    elif x == 1:
                        c = _mix(c, FROST, 0.25)
                elif style == 'ledge':              # step facing the tip: a bright rim
                    c, a = _mix(c, FROST, 0.55), max(alpha, 225)
                self.px[(oy + y) * TEX + ox + x] = c + (a,)
        if style == 'facet':                        # a few frost specks inside
            for _ in range(3):
                x, y = rng.randrange(2, TILE - 1), rng.randrange(TILE)
                c = self.px[(oy + y) * TEX + ox + x]
                self.px[(oy + y) * TEX + ox + x] = _mix(c[:3], FROST, 0.6) + (max(c[3], 220),)

    def png(self):
        return _png(TEX, TEX, self.px)


def _u(v):
    return round(8 + 16 * v, 4)

# Spine (opaque): half width, z from, z to, base colour. Rear -> tip.
CORE = [
    (0.030, -0.44, -0.38, DEEP),
    (0.052, -0.38, -0.22, _mix(DEEP, ICE, 0.5)),
    (0.058, -0.22, 0.06, ICE),
    (0.045, 0.06, 0.24, _mix(ICE, CYAN, 0.6)),
    (0.030, 0.24, 0.36, CYAN),
    (0.017, 0.36, 0.44, _mix(CYAN, PALE, 0.6)),
    (0.007, 0.44, 0.50, FROST),
]
# Shell (translucent): half width, z from, z to, z-rotation, y offset, base colour, alpha
SHELL = [
    (0.050, -0.40, -0.32, 45, 0.0, PALE, 130),
    (0.074, -0.32, 0.08, 45, 0.0, _mix(PALE, CYAN, 0.2), 92),
    (0.062, -0.30, 0.06, 0, 0.0, _mix(PALE, CYAN, 0.4), 84),
    (0.058, 0.08, 0.27, 45, 0.004, PALE, 98),
    (0.047, 0.08, 0.25, 0, 0.004, _mix(PALE, CYAN, 0.2), 88),
    (0.038, 0.27, 0.39, 45, 0.004, _mix(PALE, FROST, 0.4), 115),
    (0.021, 0.39, 0.47, 45, 0.0, FROST, 140),
]

def _faces(tiles, rgb, alpha, opaque):
    lit, shade = _mix(rgb, FROST, 0.18), _mix(rgb, DEEP, 0.18)
    a = 255 if opaque else alpha
    return {
        'up': tiles.uv(lit, a, 'facet'),
        'east': tiles.uv(_mix(lit, rgb, 0.5), a, 'facet'),
        'down': tiles.uv(shade, a, 'facet'),
        'west': tiles.uv(_mix(shade, rgb, 0.5), a, 'facet'),
        'south': tiles.uv(rgb, a, 'ledge'),            # faces the tip (+z)
        'north': tiles.uv(_mix(rgb, DEEP, 0.35), a, 'plain'),
    }

def _element(frm, to, uvs, rotation=None):
    e = {'from': frm, 'to': to, 'shade': False,
         'faces': {k: {'uv': v, 'texture': '#t'} for k, v in uvs.items()}}
    if rotation:
        e['rotation'] = rotation
    return e

def build(pack):
    tiles = Tiles()
    elems = []
    for hw, z1, z2, rgb in CORE:
        elems.append(_element([_u(-hw), _u(-hw), _u(z1)], [_u(hw), _u(hw), _u(z2)],
                              _faces(tiles, rgb, 255, True),
                              {'origin': [8, 8, 8], 'axis': 'z', 'angle': 45}))
    for hw, z1, z2, rot, dy, rgb, alpha in SHELL:
        frm = [_u(-hw), _u(-hw + dy), _u(z1)]
        to = [_u(hw), _u(hw + dy), _u(z2)]
        rotation = {'origin': [8, _u(dy), 8], 'axis': 'z', 'angle': rot} if rot else None
        elems.append(_element(frm, to, _faces(tiles, rgb, alpha, False), rotation))
    # a small spur crystal leaning off the base (one side only: natural asymmetry)
    elems.append(_element([_u(0.045), _u(-0.018), _u(-0.25)], [_u(0.081), _u(0.018), _u(-0.04)],
                          _faces(tiles, _mix(PALE, FROST, 0.5), 170, False),
                          {'origin': [_u(0.045), 8, _u(-0.25)], 'axis': 'y', 'angle': 22.5}))
    ref = f'{NAMESPACE}:item/brittle_shard'
    pack.add_item_model('brittle/shard', {'textures': {'t': ref, 'particle': ref}, 'elements': elems})
    pack.files[f'assets/{NAMESPACE}/textures/item/brittle_shard.png'] = tiles.png()
