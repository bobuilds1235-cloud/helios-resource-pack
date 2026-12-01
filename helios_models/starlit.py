"""Starlit: the StarWand (held item) and the falling star of Starfall.

Both stars are pixel-art voxel stars. A five-pointed star polygon is
rasterised on a grid and every row of filled cells becomes one box, in
three stacked layers that step towards the viewer: a thick rich-gold body,
a smaller pale-gold star raised on both faces and a warm-white core. The
steps read as bevelled, faceted edges, with real thickness, from any angle.
(Model element rotations only allow 22.5-degree steps, so a star's
72-degree points cannot be made from rotated boxes.)

- helios:starlit/wand: a slender navy handle with gold bands and a gold
  pommel, a narrow gold shaft, and the star at the tip. It is modelled
  upright along +y; its display transforms hold it like a wand in first
  and third person, small enough not to block the view.
- helios:starlit/star: the falling star, about 1 block across, centred
  on the model origin and facing +z (the server billboards it).

Palette: warm white #FFF8E1, pale yellow #FFF1A6, starlight gold #FFD54F,
rich gold #EFB735, lavender #D8CBFF (a touch only), navy #1E2A5E.
"""
import json, math
from .common import Atlas, NAMESPACE

WHITE = (255, 248, 225)
PALE = (255, 241, 166)
GOLD = (255, 213, 79)
RICH = (239, 183, 53)
DEEPGOLD = (196, 138, 30)
LAVENDER = (216, 203, 255)
NAVY = (30, 42, 94)
NAVY_LIT = (48, 64, 132)
NAVY_DARK = (18, 24, 58)


def _shade(rgb, k):
    return tuple(max(0, min(255, int(round(c * k)))) for c in rgb)


def _faces(atlas, front, side, top=None):
    """Front/back faces, sides, and a lighter top edge (catches the light)."""
    top = top or _shade(side, 1.12)
    return {
        'south': atlas.uv(front), 'north': atlas.uv(_shade(front, 0.9)),
        'east': atlas.uv(side), 'west': atlas.uv(_shade(side, 0.86)),
        'up': atlas.uv(top), 'down': atlas.uv(_shade(side, 0.72)),
    }


def _box(frm, to, faces):
    return {'from': [round(v, 4) for v in frm], 'to': [round(v, 4) for v in to], 'shade': False,
            'faces': {k: {'uv': v, 'texture': '#t'} for k, v in faces.items()}}


def _star_cells(n, inner=0.5, rot=0.0):
    """Cells (col, row) of an n x n grid inside a 5-pointed star, point up."""
    pts = []
    for k in range(10):
        a = math.radians(90 + rot + 36 * k)
        r = 1.0 if k % 2 == 0 else inner
        pts.append((r * math.cos(a), r * math.sin(a)))

    def inside(x, y):
        c = False
        for i in range(10):
            (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 10]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                c = not c
        return c

    cells = set()
    for row in range(n):
        for col in range(n):
            x = (col + 0.5) / n * 2 - 1
            y = (row + 0.5) / n * 2 - 1
            # the star spans y -0.81..1: map the grid onto that, so it fills it centred
            if inside(x * 0.92, y * 0.92 + 0.095):
                cells.add((col, row))
    return cells


def _star_layer(atlas, cells, n, cell, cx, cy, z1, z2, front, side):
    """One layer: every horizontal run of cells becomes one box."""
    out = []
    half = n * cell / 2
    for row in range(n):
        col = 0
        while col < n:
            if (col, row) in cells:
                start = col
                while col < n and (col, row) in cells:
                    col += 1
                x1 = cx - half + start * cell
                x2 = cx - half + col * cell
                y1 = cy - half + row * cell
                y2 = y1 + cell
                out.append(_box([x1, y1, z1], [x2, y2, z2], _faces(atlas, front, side)))
            else:
                col += 1
    return out


def _star(atlas, n, cell, cx, cy, cz, depth):
    """A three-layer voxel star centred on (cx, cy, cz), `depth` thick at the rim."""
    elems = []
    body = _star_cells(n)
    elems += _star_layer(atlas, body, n, cell, cx, cy, cz - depth / 2, cz + depth / 2, GOLD, RICH)
    mid_n = max(5, int(round(n * 0.62)) | 1)
    mid = _star_cells(mid_n)
    elems += _star_layer(atlas, mid, mid_n, cell, cx, cy - cell * 0.1, cz - depth / 2 - cell * 0.6,
                         cz + depth / 2 + cell * 0.6, PALE, GOLD)
    core_n = max(3, int(round(n * 0.3)) | 1)
    core = _star_cells(core_n, inner=0.6)
    elems += _star_layer(atlas, core, core_n, cell, cx, cy - cell * 0.15, cz - depth / 2 - cell * 1.1,
                         cz + depth / 2 + cell * 1.1, WHITE, PALE)
    return elems


FRAMES, FRAMETIME = 12, 2          # the wand texture's animation: 12 frames, 1.2 s a cycle


class RoleAtlas(Atlas):
    """An Atlas whose swatches can carry an animation role. While `role` is
    set, every colour asked for gets its own swatch (a unique key colour),
    and png() writes FRAMES stacked frames in which those swatches are
    recoloured by _animate(role, base colour, frame). The item atlas plays
    the frames (with a .mcmeta), so the wand shimmers with no server work."""

    def __init__(self, name, size=32):
        super().__init__(name, size)
        self.role, self.roles = None, {}

    def uv(self, rgba):
        rgba = tuple(int(round(v)) for v in rgba)[:3]
        if self.role is None:
            return super().uv(rgba)
        r, g, b = rgba
        for k in range(0, 60):
            key = (r, g, (b - k) % 256)
            if key in self.roles and self.roles[key] == (self.role, rgba):
                break
            if key not in self.roles and key + (255,) not in self.swatches:
                self.roles[key] = (self.role, rgba)
                break
        return super().uv(key)

    def png(self):
        import struct, zlib
        w, h = self.size, self.size * FRAMES
        px = [(255, 255, 255, 255)] * (w * h)
        for f in range(FRAMES):
            for i, rgba in enumerate(self.swatches):
                key = tuple(rgba[:3])
                col = _animate(*self.roles[key], f) + (255,) if key in self.roles else rgba
                cx, cy = i % self.grid, i // self.grid
                for dy in range(2):
                    for dx in range(2):
                        px[(f * self.size + cy * 2 + dy) * w + cx * 2 + dx] = col
        raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))

        def chunk(t, d):
            return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def _animate(role, base, f):
    """Colour of a role's swatch in frame f. Roles: star (a soft shimmer),
    core (the crystal: a stronger pulse), flow0..3 (shaft segments: a gold
    wave running up the shaft), gem; charged versions start with c."""
    ph = 2 * math.pi * f / FRAMES
    charged = role.startswith('c:')
    r = role[2:] if charged else role
    if r == 'star':
        k = 1.0 + (0.16 if charged else 0.07) * (0.5 + 0.5 * math.sin(ph))
    elif r == 'core':
        k = 1.0 + (0.3 if charged else 0.16) * (0.5 + 0.5 * math.sin(ph + 1.2))
    elif r.startswith('flow'):
        i = int(r[4:])
        wave = max(0.0, math.cos(ph - i * math.pi / 2)) ** 2
        k = 1.0 + (0.45 if charged else 0.28) * wave
    else:
        k = 1.0 + 0.08 * (0.5 + 0.5 * math.sin(ph))
    return _lift(base, k)


def _wand_elements(atlas, charged):
    """The wand, upright along +y. Charged: the star and crystal brighter."""
    pre = 'c:' if charged else ''
    boost = 1.15 if charged else 1.0
    e = []
    c = 8.0
    atlas.role = None
    # pommel: a small gold knob with a lavender gem
    e.append(_box([c - 1.1, 0.0, c - 1.1], [c + 1.1, 1.0, c + 1.1], _faces(atlas, RICH, DEEPGOLD, GOLD)))
    atlas.role = pre + 'gem'
    e.append(_box([c - 0.45, -0.5, c - 0.45], [c + 0.45, 0.1, c + 0.45], _faces(atlas, LAVENDER, _shade(LAVENDER, 0.8))))
    atlas.role = None
    # handle: navy with two thin gold bands
    e.append(_box([c - 0.8, 1.0, c - 0.8], [c + 0.8, 5.6, c + 0.8], _faces(atlas, NAVY, NAVY_DARK, NAVY_LIT)))
    e.append(_box([c - 0.9, 2.2, c - 0.9], [c + 0.9, 2.6, c + 0.9], _faces(atlas, GOLD, RICH)))
    e.append(_box([c - 0.9, 4.0, c - 0.9], [c + 0.9, 4.4, c + 0.9], _faces(atlas, GOLD, RICH)))
    # collar
    e.append(_box([c - 1.05, 5.6, c - 1.05], [c + 1.05, 6.3, c + 1.05], _faces(atlas, RICH, DEEPGOLD, GOLD)))
    # shaft in 4 segments, so a wave of light can run up it (flow0 at the bottom)
    segs = [(6.3, 7.4, 0.5), (7.4, 8.5, 0.5), (8.5, 9.6, 0.5), (9.6, 11.4, 0.38)]
    for i, (y1, y2, hw) in enumerate(segs):
        atlas.role = f'{pre}flow{i}'
        front = PALE if i == 3 else GOLD
        e.append(_box([c - hw, y1, c - hw], [c + hw, y2, c + hw],
                      _faces(atlas, _lift(front, boost), _lift(RICH if i < 3 else GOLD, boost), PALE)))
    # the star: 11 cells of 0.5 units (0.34 blocks across); body shimmers, core pulses
    body = _star_cells(11)
    atlas.role = pre + 'star'
    e += _star_layer(atlas, body, 11, 0.5, c, 13.9, c - 0.5, c + 0.5, _lift(GOLD, boost), _lift(RICH, boost))
    mid = _star_cells(7)
    e += _star_layer(atlas, mid, 7, 0.5, c, 13.85, c - 0.8, c + 0.8, _lift(PALE, boost), _lift(GOLD, boost))
    atlas.role = pre + 'core'
    core = _star_cells(3, inner=0.6)
    e += _star_layer(atlas, core, 3, 0.5, c, 13.825, c - 1.05, c + 1.05, WHITE, _lift(PALE, boost))
    atlas.role = None
    for el in e:
        for v in el['from'] + el['to']:
            assert -16 <= v <= 32
    return e


def _wand(pack):
    atlas = RoleAtlas('starlit_wand', 64)
    idle = _wand_elements(atlas, False)
    charged = _wand_elements(atlas, True)
    ref = atlas.texture_ref()
    display = {
        'thirdperson_righthand': {'rotation': [0, 90, -12], 'translation': [0, 3.0, 0.5], 'scale': [1.1, 1.1, 1.1]},
        'thirdperson_lefthand': {'rotation': [0, -90, 12], 'translation': [0, 3.0, 0.5], 'scale': [1.1, 1.1, 1.1]},
        'firstperson_righthand': {'rotation': [-8, -12, 16], 'translation': [0.5, 3.4, -1.0], 'scale': [0.55, 0.55, 0.55]},
        'firstperson_lefthand': {'rotation': [-8, 12, -16], 'translation': [0.5, 3.4, -1.0], 'scale': [0.55, 0.55, 0.55]},
        'gui': {'rotation': [0, 0, -40], 'translation': [0, 0, 0], 'scale': [0.9, 0.9, 0.9]},
        'ground': {'rotation': [0, 0, 0], 'translation': [0, 2, 0], 'scale': [0.5, 0.5, 0.5]},
        'fixed': {'rotation': [0, 0, -40], 'translation': [0, 0, 0], 'scale': [1, 1, 1]},
    }
    # held in use (right button down): raised and tipped forward, the star brighter
    raised = dict(display)
    raised['firstperson_righthand'] = {'rotation': [-28, -10, 10], 'translation': [0.2, 4.6, -2.2], 'scale': [0.55, 0.55, 0.55]}
    raised['firstperson_lefthand'] = {'rotation': [-28, 10, -10], 'translation': [0.2, 4.6, -2.2], 'scale': [0.55, 0.55, 0.55]}
    raised['thirdperson_righthand'] = {'rotation': [-35, 90, -12], 'translation': [0, 4.0, 1.5], 'scale': [1.1, 1.1, 1.1]}
    raised['thirdperson_lefthand'] = {'rotation': [-35, -90, 12], 'translation': [0, 4.0, 1.5], 'scale': [1.1, 1.1, 1.1]}
    tex = {'t': ref, 'particle': ref}
    pack.add_item_model('starlit/wand', {'textures': tex, 'elements': idle, 'display': display})
    pack.add_item_model('starlit/wand_charged', {'textures': tex, 'elements': charged, 'display': raised})
    # the client switches to the charged model itself while the wand is in use,
    # so the server never changes the held stack (that would stop the use)
    pack.files[f'assets/{NAMESPACE}/items/starlit/wand.json'] = json.dumps({'model': {
        'type': 'minecraft:condition', 'property': 'minecraft:using_item',
        'on_true': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/starlit/wand_charged'},
        'on_false': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/starlit/wand'}}}).encode()
    pack.add_texture(atlas)
    pack.files[f'assets/{NAMESPACE}/textures/item/starlit_wand.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': FRAMETIME, 'interpolate': True}}).encode()


AMBER = (217, 148, 36)


def _levels(cells):
    """Distance of every cell from the star's outline (0 = on the rim), 4-connected."""
    lvl, frontier, k = {}, [c for c in cells if any(
        (c[0] + dx, c[1] + dy) not in cells for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))], 0
    while frontier:
        nxt = []
        for c in frontier:
            if c not in lvl:
                lvl[c] = k
        for c in frontier:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                d = (c[0] + dx, c[1] + dy)
                if d in cells and d not in lvl and d not in nxt:
                    nxt.append(d)
        frontier, k = nxt, k + 1
    return lvl


def _bevel_star(atlas, n, cell, c, base, step, top):
    """A cut-gem star: every cell is a column whose thickness grows with its
    distance from the outline (capped at `top` levels), so the faces step up
    from a thin rim to a thick centre like bevelled facets. The upper-left
    half is lit (gold), the lower-right shaded (amber), and the face colour
    warms from rich gold at the rim to warm white in the centre."""
    cells = _star_cells(n)
    lvl = _levels(cells)
    half = n * cell / 2
    # index = bevel level (0 rim .. top centre); [shaded half, lit half]
    front = [[AMBER, RICH], [RICH, GOLD], [GOLD, PALE], [WHITE, WHITE]]
    assert top == len(front) - 1

    def look(col, row):
        L = min(lvl[(col, row)], top)
        lit = (n - 1 - col) + row >= n - 1          # upper-left of the anti-diagonal
        return L, lit

    elems = []
    for row in range(n):
        col = 0
        while col < n:
            if (col, row) not in cells:
                col += 1
                continue
            start, key = col, look(col, row)
            while col < n and (col, row) in cells and look(col, row) == key:
                col += 1
            L, lit = key
            hz = base + step * L                     # half thickness
            face = front[L][1 if lit else 0]
            # the game lights a front face at ~0.74 and a side at ~0.5
            # (common.game_light), so colours are lifted to stay gold, and step
            # walls stay close to their face so the bevels don't read as stripes
            f = _lift(face, 1.2)
            elems.append(_box([c - half + start * cell, c - half + row * cell, c - hz],
                              [c - half + col * cell, c - half + (row + 1) * cell, c + hz],
                              {'south': atlas.uv(f), 'north': atlas.uv(f),
                               'east': atlas.uv(f), 'west': atlas.uv(f),
                               'up': atlas.uv(_lift(face, 1.05)), 'down': atlas.uv(f)}))
    return elems


def _lift(rgb, k):
    """Brighter, keeping the hue: scale towards white once a channel would clip."""
    m = max(rgb)
    if m * k <= 255:
        return _shade(rgb, k)
    s = 255 / m
    extra = k / s - 1
    return tuple(min(255, int(round(c * s + (255 - c * s) * extra * 0.35))) for c in rgb)


def _falling_star(pack):
    atlas = Atlas('starlit_star', 32)
    # 17 cells of 0.95 units: about 16 units (1 block) across. The rim is 1.2
    # units thick and each of the 3 steps inward adds 1.4, so the centre is 5.4
    # (0.34 block): three broad bevels instead of many thin ones.
    e = _bevel_star(atlas, 17, 0.95, 8.0, 0.6, 0.7, 3)
    ref = atlas.texture_ref()
    pack.add_item_model('starlit/star', {'textures': {'t': ref, 'particle': ref}, 'elements': e})
    pack.add_texture(atlas)


def build(pack):
    _wand(pack)
    _falling_star(pack)
