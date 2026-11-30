"""Cosmic / Singularity: the black hole's core.

A pitch-black voxel sphere, 1.5 blocks across at display scale 1: a ball of
10 x 10 x 10 voxels (0.15 blocks each), so its silhouette is round but
visibly pixelated, as Minecraft things are. Every voxel row is merged into
one box element. The texture is pure black: Minecraft multiplies model
colours by its directional light, and black times any light stays black,
so no face ever reads grey and there are no visible seams.

Model: helios:cosmic/bh_core, centred on the model origin.
"""
import math, struct, zlib
from .common import NAMESPACE

DIAMETER = 1.5      # blocks at display scale 1
VOXELS = 10

def _png_black():
    w = h = 4
    raw = b''.join(b'\x00' + bytes([0, 0, 0, 255] * w) for _ in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def _sphere_elements():
    n, r = VOXELS, VOXELS / 2
    v = DIAMETER / n * 16          # voxel size in model units
    o = 8 - DIAMETER / 2 * 16       # model coordinate of voxel 0
    inside = lambda x, y, z: (x + 0.5 - r) ** 2 + (y + 0.5 - r) ** 2 + (z + 0.5 - r) ** 2 <= (r - 0.05) ** 2
    elems = []
    faces = {k: {'uv': [0, 0, 4, 4], 'texture': '#t'} for k in ('north', 'south', 'east', 'west', 'up', 'down')}
    for y in range(n):
        for z in range(n):
            xs = [x for x in range(n) if inside(x, y, z)]
            if not xs:
                continue
            x1, x2 = min(xs), max(xs) + 1
            elems.append({'from': [round(o + x1 * v, 4), round(o + y * v, 4), round(o + z * v, 4)],
                          'to': [round(o + x2 * v, 4), round(o + (y + 1) * v, 4), round(o + (z + 1) * v, 4)],
                          'shade': False, 'faces': faces})
    return elems

def build(pack):
    ref = f'{NAMESPACE}:item/cosmic_black'
    pack.files[f'assets/{NAMESPACE}/textures/item/cosmic_black.png'] = _png_black()
    pack.add_item_model('cosmic/bh_core', {'textures': {'t': ref, 'particle': ref},
                                           'elements': _sphere_elements()})
