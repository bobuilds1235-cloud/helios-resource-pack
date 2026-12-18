"""Soul Tether chain link (helios:void/link, helios:void/link_hot), rebuilt
2026-12-17: thicker angular bars, a 256 px texture (16 texels per model unit)
with per-face roles (bevelled fronts, lit outer rims, dark inner recesses),
no coplanar overlaps (no z-fighting seams), and an animated energy band on
the hot link that runs the drain pulse.

Shape (model units, centre 8,8,8; the link's length is along y and its
plane is xy, as the script expects): two side bars and four 45 degree end
pieces meeting in points, an open centre.

    make(pack)   adds the two item definitions, models and textures
    py -3 -m helios_models.void_link sheet.png   writes a texture preview
"""
import json, math, sys

NS = 'helios'
TEX = 256                    # texture size; 16 texels per model unit
PX = TEX // 16
FRAMES = 8                   # hot link animation frames

def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))

# condensed darkness: charcoal-purple surfaces, darker recesses, subtle violet light
BASE = dict(ridge=hexc('3D2B56'), body=hexc('2A1D3D'), edge=hexc('120B1A'), glint=hexc('7A4CC0'),
            outer=hexc('22182F'), oline=hexc('55348A'), inner=hexc('0B0710'), iline=hexc('1C1228'),
            cap=hexc('180F22'))
# the drain pulse: the same material lit from inside with magenta energy
HOT = dict(ridge=hexc('FF9CF8'), body=hexc('C41EB8'), edge=hexc('4E0C4A'), glint=hexc('FFFFFF'),
           outer=hexc('8E1886'), oline=hexc('FF9CF8'), inner=hexc('3A0836'), iline=hexc('8A1580'),
           cap=hexc('5E1058'))

T = 0.45                     # bar thickness (x and z)
Z0, Z1 = 8 - T / 2, 8 + T / 2


def _elements():
    """(from, to, rotation or None, {face: role})."""
    els = []
    yb0, yb1 = 7.2, 8.8
    # side bars
    for x0, inner_face in ((7.25, 'east'), (8.75 - T, 'west')):
        outer_face = 'west' if inner_face == 'east' else 'east'
        els.append(([x0, yb0, Z0], [x0 + T, yb1, Z1], None,
                    {'north': 'front', 'south': 'front', inner_face: 'inner', outer_face: 'outer',
                     'up': 'cap', 'down': 'cap'}))
    # 45 degree end pieces, from each bar end to the tip on the axis
    xc = 7.25 + T / 2
    rise = 8.0 - xc
    L = rise * math.sqrt(2) + 0.22
    pieces = [  # (centre x, centre y, z rotation, face toward the opening, inset)
        (xc + rise / 2, yb1 + rise / 2, -45, 'east', 0.012),
        (16 - xc - rise / 2, yb1 + rise / 2, 45, 'west', 0.024),
        (xc + rise / 2, yb0 - rise / 2, 45, 'east', 0.024),
        (16 - xc - rise / 2, yb0 - rise / 2, -45, 'west', 0.012),
    ]
    for cx, cy, rz, inner_face, ins in pieces:
        outer_face = 'west' if inner_face == 'east' else 'east'
        els.append(([round(cx - T / 2, 4), round(cy - L / 2, 4), Z0 + ins], [round(cx + T / 2, 4), round(cy + L / 2, 4), Z1 - ins],
                    {'origin': [round(cx, 4), round(cy, 4), 8], 'axis': 'z', 'angle': rz},
                    {'north': 'front', 'south': 'front', inner_face: 'inner', outer_face: 'outer',
                     'up': 'cap', 'down': 'cap'}))
    return els


def _face_size(fr, to, face):
    dx, dy, dz = (to[i] - fr[i] for i in range(3))
    return {'north': (dx, dy), 'south': (dx, dy), 'east': (dz, dy), 'west': (dz, dy),
            'up': (dx, dz), 'down': (dx, dz)}[face]


def _layout():
    """Shelf-packs every face into the texture; returns the model elements
    and the list of (x, y, w, h, role) regions to paint."""
    x = y = 1
    row = 0
    regions, elements = [], []
    for fr, to, rot, roles in _elements():
        faces = {}
        for face, role in roles.items():
            w, h = (max(2, int(round(s * PX))) for s in _face_size(fr, to, face))
            if x + w + 1 > TEX:
                x, y, row = 1, y + row + 2, 0
            regions.append((x, y, w, h, role))
            faces[face] = {'uv': [x / PX, y / PX, (x + w) / PX, (y + h) / PX], 'texture': '#t'}
            x += w + 2
            row = max(row, h)
        el = {'from': fr, 'to': to, 'faces': faces}
        if rot:
            el['rotation'] = rot
        elements.append(el)
    assert y + row < TEX
    return elements, regions


def _paint(img, ox, oy, region, pal, band=None):
    x0, y0, w, h, role = region
    long_v = h >= w                         # the bar's length runs down the region
    n_across, n_along = (w, h) if long_v else (h, w)
    for a in range(n_across):
        for b in range(n_along):
            tc = abs(a - (n_across - 1) / 2) / max(0.5, (n_across - 1) / 2)
            end = b == 0 or b == n_along - 1
            if role == 'front':
                c = pal['ridge'] if tc < 0.3 else (pal['body'] if tc < 0.78 else pal['edge'])
                if tc < 0.3 and (b * 7 + a * 3) % 11 == 4:
                    c = mix(c, pal['glint'], 0.55)
            elif role == 'outer':
                c = pal['oline'] if tc < 0.25 else pal['outer']
            elif role == 'inner':
                c = pal['iline'] if tc < 0.25 else pal['inner']
            else:
                c = pal['cap']
            if end:
                c = mix(c, (0, 0, 0), 0.3)          # contact shadow where pieces meet
            if band is not None and role != 'cap':
                d = abs(((b / max(1, n_along - 1)) - band + 0.5) % 1.0 - 0.5)
                if d < 0.2:
                    c = mix(c, (255, 235, 255), 0.5 * (1 - d / 0.2))
            px, py = (x0 + a, y0 + b) if long_v else (x0 + b, y0 + a)
            img[(oy + py) * TEX + ox + px] = c + (255,)
    # one-texel gutter copying the edge, so filtering never shows the background
    for gx in range(-1, w + 1):
        for gy in range(-1, h + 1):
            if 0 <= gx < w and 0 <= gy < h:
                continue
            sx, sy = min(max(gx, 0), w - 1), min(max(gy, 0), h - 1)
            img[(oy + y0 + gy) * TEX + ox + x0 + gx] = img[(oy + y0 + sy) * TEX + ox + x0 + sx]


def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def textures():
    _, regions = _layout()
    base = [(0, 0, 0, 0)] * (TEX * TEX)
    for r in regions:
        _paint(base, 0, 0, r, BASE)
    hot = [(0, 0, 0, 0)] * (TEX * TEX * FRAMES)
    for f in range(FRAMES):
        for r in regions:
            _paint(hot, 0, f * TEX, r, HOT, band=f / FRAMES)
    return base, hot


def make(pack):
    elements, _ = _layout()
    base, hot = textures()
    for name, tex in (('link', 'void_link'), ('link_hot', 'void_link_hot')):
        model = {'textures': {'t': f'{NS}:item/{tex}', 'particle': f'{NS}:item/{tex}'}, 'elements': elements}
        pack.files[f'assets/{NS}/models/item/void/{name}.json'] = json.dumps(model).encode()
        pack.files[f'assets/{NS}/items/void/{name}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/{name}'}}).encode()
    pack.files[f'assets/{NS}/textures/item/void_link.png'] = _png(TEX, TEX, base)
    pack.files[f'assets/{NS}/textures/item/void_link_hot.png'] = _png(TEX, TEX * FRAMES, hot)
    pack.files[f'assets/{NS}/textures/item/void_link_hot.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': 1, 'interpolate': True}}).encode()


if __name__ == '__main__':
    from PIL import Image
    base, hot = textures()
    a = Image.new('RGBA', (TEX, TEX)); a.putdata(base)
    b = Image.new('RGBA', (TEX, TEX)); b.putdata(hot[:TEX * TEX])
    s = Image.new('RGBA', (TEX * 4 + 24, TEX * 2 + 16), (90, 90, 100, 255))
    s.alpha_composite(a.resize((TEX * 2, TEX * 2), Image.NEAREST), (8, 8))
    s.alpha_composite(b.resize((TEX * 2, TEX * 2), Image.NEAREST), (TEX * 2 + 16, 8))
    s.save(sys.argv[1])
