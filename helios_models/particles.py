"""Helios-owned sprites for the coloured particles every Helios effect is
built from: dust, dust_color_transition and trail.

Why: many PvP resource packs (for example ones that hide smoke and
explosions) replace minecraft:textures/particle/generic_0..7 with blank
images. Dust, dust colour transition and trail draw with exactly those
sprites, so on those clients every coloured Helios shape disappears. This
module points the three particle types at sprites in the helios namespace.
The server pack has the highest priority, so the shapes show for everyone,
while the player's pack still hides vanilla smoke, clouds and explosions.

Look: crisp pixel squares in keeping with Minecraft. A dust particle walks
its sprite list from first to last over its life, so the squares shrink
from 8 to 2 texels before vanishing. Sprites are white; the particle's own
colour tints them.
"""
import struct, zlib, json
from .common import NAMESPACE

def _png(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def _square(side, size=8, edge_alpha=215):
    """A centred white square of `side` texels; its outer ring slightly softer."""
    px = [(0, 0, 0, 0)] * (size * size)
    lo = (size - side) // 2
    hi = lo + side
    for y in range(lo, hi):
        for x in range(lo, hi):
            edge = side > 2 and (x in (lo, hi - 1) or y in (lo, hi - 1))
            px[y * size + x] = (255, 255, 255, edge_alpha if edge else 255)
    return _png(size, size, px)

# frame index -> square side; frame 7 is shown first (largest)
DUST_SIDES = {0: 2, 1: 2, 2: 4, 3: 4, 4: 6, 5: 6, 6: 8, 7: 8}

def build(pack):
    for k, side in DUST_SIDES.items():
        pack.files[f'assets/{NAMESPACE}/textures/particle/dust_{k}.png'] = _square(side)
    pack.files[f'assets/{NAMESPACE}/textures/particle/trail.png'] = _square(3, edge_alpha=255)
    dust = {'textures': [f'{NAMESPACE}:dust_{k}' for k in range(7, -1, -1)]}
    for name in ('dust', 'dust_color_transition'):
        pack.files[f'assets/minecraft/particles/{name}.json'] = json.dumps(dust, indent=2).encode()
    pack.files['assets/minecraft/particles/trail.json'] = json.dumps({'textures': [f'{NAMESPACE}:trail']}, indent=2).encode()
