"""Starlit: the StarWand (held item), and the star used by Starfall and by
the wand's explosive star.

Everything is textured from one TileAtlas per model: every face look (base
colour + a pixel-art style) gets its own 8x8 tile with real detail (warm edge
highlights, amber recesses, engravings, a navy grip pattern, crystal
gradients). Tiles that carry an animation role are recoloured frame by frame
(12 frames, interpolated .mcmeta), so the wand animates with no server work.

- helios:starlit/wand (+ wand_charged, shown by the client while the wand is
  held in use: the item definition is a condition on minecraft:using_item).
  Upright along +y, three sections:
    handle  octagonal navy grip (each segment = two boxes, 0 and 45 degrees)
            tapering upward, gold engraved bands, a gold pommel with a gem;
    shaft   slender gold, three tapering segments with a gold accent ring and
            four small prongs that hold the crown;
    crown   a stepped (bevelled) five-pointed gold star with amber recesses,
            a warm-white crystal through its centre that pulses gold -> pale
            -> warm white, and a thin orbital ring of 8 segments whose bright
            spot runs round it (animated texture: it reads as rotating).
- helios:starlit/star: the faceted star, about 1 block across, centred,
  facing +z (the server billboards it): stepped bevels from a rich-gold rim
  to pale-gold facets, amber walls between the steps, and a crystalline
  warm-white centre that stands proud of both faces.

Palette: warm white #FFF8E1, pale yellow #FFF1A6, gold #FFD54F, rich gold
#EFB735, amber #D99424, deep navy #14234A, lavender (a touch only).
"""
import json, math, random, struct, zlib
from .common import NAMESPACE

WHITE = (255, 248, 225)
PALE = (255, 241, 166)
GOLD = (255, 213, 79)
RICH = (239, 183, 53)
AMBER = (217, 148, 36)
DEEP = (150, 96, 22)
NAVY = (20, 35, 74)
NAVY_LIT = (44, 66, 128)
LAVENDER = (216, 203, 255)

FRAMES, FRAMETIME = 12, 2          # animated textures: 12 frames, 1.2 s a cycle


def _shade(rgb, k):
    return tuple(max(0, min(255, int(round(c * k)))) for c in rgb)


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _lift(rgb, k):
    """Brighter, keeping the hue: scale towards white once a channel would clip."""
    m = max(rgb)
    if m * k <= 255:
        return _shade(rgb, k)
    s = 255 / m
    extra = k / s - 1
    return tuple(min(255, int(round(c * s + (255 - c * s) * extra * 0.35))) for c in rgb)


def _png(w, h, px):
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------------------
#  Textures
# ---------------------------------------------------------------------------

def _anim(role, f):
    """Per-frame recolour of a role: returns a function rgb -> rgb."""
    if role is None:
        return lambda c: c
    ph = 2 * math.pi * f / FRAMES
    charged = role.startswith('c:')
    r = role[2:] if charged else role
    if r == 'crystal':
        # gold -> pale yellow -> warm white and back
        t = 0.5 + 0.5 * math.sin(ph)
        tint = _mix(GOLD, PALE, min(1, t * 2)) if t < 0.5 else _mix(PALE, WHITE, (t - 0.5) * 2)
        amt = 0.75 if charged else 0.55
        return lambda c: _lift(_mix(c, tint, amt), 1.12 if charged else 1.0)
    if r.startswith('ring'):
        i = int(r[4:])
        wave = max(0.0, math.cos(ph - i * 2 * math.pi / 8)) ** 6
        k = 1.0 + (0.9 if charged else 0.6) * wave
        return lambda c: _lift(c, k)
    if r.startswith('flow'):
        i = int(r[4:])
        wave = max(0.0, math.cos(ph - i * math.pi / 2)) ** 2
        k = 1.0 + (0.45 if charged else 0.22) * wave
        return lambda c: _lift(c, k)
    if r == 'gem':
        k = 1.0 + 0.12 * (0.5 + 0.5 * math.sin(ph + 2))
        return lambda c: _lift(c, k)
    k = 1.0 + (0.14 if charged else 0.06) * (0.5 + 0.5 * math.sin(ph))   # 'star'
    return lambda c: _lift(c, k)


class TileAtlas:
    """One 8x8 tile per (base colour, style, role). Styles:
    plain    fine noise, lit top edge, darker bottom edge
    gold     plain + warm-white highlight on top/left, amber recess bottom/right
    engrave  gold with an engraved amber zigzag band and dotted rims
    grip     navy with a lighter diagonal cross-hatch and tiny gold studs
    crystal  warm-white centre fading to pale edges, two sparkle texels
    facet    a diagonal highlight band across the face (crystal facets)
    recess   amber step wall, darker towards the bottom"""

    def __init__(self, name, size=128, tile=8):
        self.name, self.size, self.tile = name, size, tile
        self.keys = []

    def uv(self, base, style='plain', role=None):
        key = (tuple(base), style, role)
        if key not in self.keys:
            self.keys.append(key)
        i = self.keys.index(key)
        per = self.size // self.tile
        assert i < per * per, 'atlas full'
        col, row = i % per, i // per
        s = 16 / self.size
        t = self.tile
        return [round(col * t * s, 4), round(row * t * s, 4), round((col + 1) * t * s, 4), round((row + 1) * t * s, 4)]

    def ref(self):
        return f'{NAMESPACE}:item/{self.name}'

    def animated(self):
        return any(k[2] for k in self.keys)

    def png(self):
        frames = FRAMES if self.animated() else 1
        w, h = self.size, self.size * frames
        px = [(0, 0, 0, 0)] * (w * h)
        per, t = self.size // self.tile, self.tile
        for f in range(frames):
            for i, (base, style, role) in enumerate(self.keys):
                tint = _anim(role, f)
                ox, oy = (i % per) * t, f * self.size + (i // per) * t
                for y, row in enumerate(_paint(base, style, i, t)):
                    for x, c in enumerate(row):
                        px[(oy + y) * w + ox + x] = tint(c) + (255,)
        return _png(w, h, px)


def _paint(base, style, seed, t):
    rng = random.Random(seed * 7919 + 17)
    g = [[_shade(base, 1 + rng.uniform(-0.035, 0.035)) for _ in range(t)] for _ in range(t)]
    if style == 'grip':
        for y in range(t):
            for x in range(t):
                if (x + y) % 4 == 0 or (x - y) % 4 == 0:
                    g[y][x] = _mix(base, NAVY_LIT, 0.6)
                if (x + y) % 4 == 0 and (x - y) % 4 == 0:
                    g[y][x] = _mix(GOLD, AMBER, 0.3)
        return g
    if style == 'crystal':
        c = (t - 1) / 2
        for y in range(t):
            for x in range(t):
                d = math.hypot(x - c, y - c) / (c * 1.42)
                g[y][x] = _mix(WHITE, PALE, min(1, d * 1.2))
        g[1][2] = g[2][1] = (255, 255, 250)
        g[t - 3][t - 2] = (255, 255, 245)
        return g
    if style == 'facet':
        for y in range(t):
            for x in range(t):
                d = abs((x - y)) / t
                g[y][x] = _lift(g[y][x], 1.0 + 0.22 * max(0, 1 - d * 3))
        g[0] = [_mix(c, WHITE, 0.3) for c in g[0]]
        return g
    if style == 'recess':
        for y in range(t):
            g[y] = [_shade(c, 1.0 - 0.25 * y / (t - 1)) for c in g[y]]
        return g
    # plain / gold / engrave: edge light and shade
    g[0] = [_lift(c, 1.12) for c in g[0]]
    g[t - 1] = [_shade(c, 0.85) for c in g[t - 1]]
    if style in ('gold', 'engrave'):
        g[0] = [_mix(c, WHITE, 0.45) for c in g[0]]
        for y in range(t):
            g[y][0] = _mix(g[y][0], WHITE, 0.25)
            g[y][t - 1] = _mix(g[y][t - 1], AMBER, 0.45)
        g[t - 1] = [_mix(c, AMBER, 0.5) for c in g[t - 1]]
    if style == 'engrave':
        for x in range(t):
            y = 3 + (1 if (x // 2) % 2 else 0)
            g[y][x] = _mix(base, DEEP, 0.55)
            if x % 2 == 0:
                g[1][x] = _mix(g[1][x], DEEP, 0.35)
                g[t - 2][x] = _mix(g[t - 2][x], DEEP, 0.35)
    return g


# ---------------------------------------------------------------------------
#  Geometry helpers
# ---------------------------------------------------------------------------

def _box(frm, to, faces, rotation=None):
    e = {'from': [round(v, 4) for v in frm], 'to': [round(v, 4) for v in to], 'shade': False,
         'faces': {k: {'uv': v, 'texture': '#t'} for k, v in faces.items()}}
    if rotation:
        e['rotation'] = rotation
    return e


def _all(atlas, base, style='plain', role=None, side=None, sstyle=None):
    f = atlas.uv(base, style, role)
    s = atlas.uv(side or base, sstyle or style, role)
    return {'north': f, 'south': f, 'east': s, 'west': s,
            'up': atlas.uv(_lift(side or base, 1.08), sstyle or style, role),
            'down': atlas.uv(_shade(side or base, 0.8), sstyle or style, role)}


def _octa(atlas, c, y1, y2, hw, base, style, role=None):
    """An octagonal prism (a box plus the same box turned 45 degrees about y)."""
    f = _all(atlas, base, style, role)
    return [_box([c - hw, y1, c - hw], [c + hw, y2, c + hw], f),
            _box([c - hw * 0.92, y1, c - hw * 0.92], [c + hw * 0.92, y2, c + hw * 0.92], f,
                 {'origin': [c, (y1 + y2) / 2, c], 'axis': 'y', 'angle': 45})]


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


def _facet_star(atlas, n, cell, cx, cy, cz, base, step, top, role=None, boost=1.0, crystal=True, ck=1.25):
    """A cut-gem star: every cell is a column whose thickness grows with its
    distance from the outline (capped at `top`), so the faces step up from a
    thin rim to a thick centre. Front faces warm from rich gold at the rim to
    pale gold inside (lit upper-left half brighter); the step walls between
    the levels are amber recesses. With `crystal`, a warm-white crystal
    stands proud through the centre. Colours are lifted because the game
    lights front faces at ~0.74 (common.game_light)."""
    cells = _star_cells(n)
    lvl = _levels(cells)
    half = n * cell / 2
    front = [[RICH, GOLD], [GOLD, GOLD], [GOLD, PALE], [PALE, PALE], [PALE, WHITE], [WHITE, WHITE]]

    def look(col, row):
        L = min(lvl[(col, row)], top)
        lit = (n - 1 - col) + row >= n - 1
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
            hz = base + step * L
            face = _lift(front[min(L, len(front) - 1)][1 if lit else 0], 1.2 * boost)
            wall = _lift(AMBER if L < top else RICH, 1.3 * boost)
            st = 'gold' if L == 0 else 'facet'
            f = atlas.uv(face, st, role)
            w = atlas.uv(wall, 'recess', role)
            elems.append(_box([cx - half + start * cell, cy - half + row * cell, cz - hz],
                              [cx - half + col * cell, cy - half + (row + 1) * cell, cz + hz],
                              {'south': f, 'north': f, 'east': w, 'west': w,
                               'up': atlas.uv(_lift(face, 1.05), 'plain', role), 'down': w}))
    if crystal:
        hz = base + step * top + cell * 0.9
        cs = cell * ck
        crys = 'c:crystal' if role and role.startswith('c:') else 'crystal'
        f = atlas.uv(WHITE, 'crystal', crys if role is not None else None)
        elems.append(_box([cx - cs, cy - cs - cell * 0.3, cz - hz], [cx + cs, cy + cs - cell * 0.3, cz + hz],
                          {k: f for k in ('north', 'south', 'east', 'west', 'up', 'down')},
                          {'origin': [cx, cy - cell * 0.3, cz], 'axis': 'z', 'angle': 45}))
    return elems


def _ring(atlas, cx, cy, cz, r, thick, pre):
    """A thin ring of 8 segments in the xy plane round (cx, cy). Each segment's
    texture is phase-shifted, so a bright spot runs round it (it reads as a
    slowly rotating ring)."""
    elems = []
    seg = 2 * math.pi * r / 8 * 1.04
    for i in range(8):
        a = i * 45
        x = cx + r * math.cos(math.radians(a))
        y = cy + r * math.sin(math.radians(a))
        tang = (a + 90) % 180
        f = _all(atlas, PALE, 'gold', f'{pre}ring{i}', side=GOLD)
        if tang == 90:
            elems.append(_box([x - thick / 2, y - seg / 2, cz - thick / 2], [x + thick / 2, y + seg / 2, cz + thick / 2], f))
        else:
            rot = ((tang + 90) % 180) - 90
            elems.append(_box([x - seg / 2, y - thick / 2, cz - thick / 2], [x + seg / 2, y + thick / 2, cz + thick / 2], f,
                              {'origin': [x, y, cz], 'axis': 'z', 'angle': rot} if rot else None))
    return elems


# ---------------------------------------------------------------------------
#  The wand
# ---------------------------------------------------------------------------

def _wand_elements(atlas, charged):
    pre = 'c:' if charged else ''
    c = 8.0
    e = []
    # pommel: gem, engraved gold cap, a thin collar
    e.append(_box([c - 0.45, -0.7, c - 0.45], [c + 0.45, 0.0, c + 0.45], _all(atlas, LAVENDER, 'plain', pre + 'gem')))
    e += _octa(atlas, c, 0.0, 0.9, 1.1, RICH, 'engrave')
    e += _octa(atlas, c, 0.9, 1.2, 0.85, GOLD, 'gold')
    # handle: octagonal navy grip tapering upward, two engraved gold bands
    e += _octa(atlas, c, 1.2, 2.5, 0.82, NAVY, 'grip')
    e += _octa(atlas, c, 2.5, 2.85, 0.92, GOLD, 'engrave')
    e += _octa(atlas, c, 2.85, 4.35, 0.76, NAVY, 'grip')
    e += _octa(atlas, c, 4.35, 4.65, 0.86, GOLD, 'engrave')
    e += _octa(atlas, c, 4.65, 5.7, 0.7, NAVY, 'grip')
    # collar
    e += _octa(atlas, c, 5.7, 6.4, 0.95, RICH, 'engrave')
    # shaft: three tapering gold segments (a light wave runs up them) and an accent ring
    for i, (y1, y2, hw) in enumerate([(6.4, 8.0, 0.5), (8.0, 9.6, 0.42), (9.6, 11.0, 0.35)]):
        e.append(_box([c - hw, y1, c - hw], [c + hw, y2, c + hw], _all(atlas, GOLD, 'gold', f'{pre}flow{i}', side=RICH)))
    e += _octa(atlas, c, 9.45, 9.75, 0.62, PALE, 'gold')
    # crown seat: a small cup and four prongs reaching up to the star
    e += _octa(atlas, c, 11.0, 11.5, 0.75, RICH, 'engrave')
    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        x, z = c + dx * 0.6, c + dz * 0.6
        e.append(_box([x - 0.15, 11.4, z - 0.15], [x + 0.15, 12.3, z + 0.15], _all(atlas, PALE, 'gold', side=RICH)))
    # the crown: a stepped five-pointed star (13 cells of 0.45 units = 0.37 blocks
    # across) with the crystal through its centre, and the thin orbital ring
    cy = 14.4
    e += _facet_star(atlas, 13, 0.45, c, cy, c, 0.28, 0.24, 3, pre + 'star', 1.08 if charged else 1.0, ck=1.9)
    e += _ring(atlas, c, cy - 0.15, c, 3.6, 0.22, pre)
    for el in e:
        for v in el['from'] + el['to']:
            assert -16 <= v <= 32, el
    return e


def _wand(pack):
    atlas = TileAtlas('starlit_wand', 128)
    idle = _wand_elements(atlas, False)
    charged = _wand_elements(atlas, True)
    ref = atlas.ref()
    display = {
        'thirdperson_righthand': {'rotation': [0, 90, -12], 'translation': [0, 3.0, 0.5], 'scale': [1.05, 1.05, 1.05]},
        'thirdperson_lefthand': {'rotation': [0, -90, 12], 'translation': [0, 3.0, 0.5], 'scale': [1.05, 1.05, 1.05]},
        'firstperson_righthand': {'rotation': [-8, -12, 16], 'translation': [0.6, 3.0, -1.0], 'scale': [0.52, 0.52, 0.52]},
        'firstperson_lefthand': {'rotation': [-8, 12, -16], 'translation': [0.6, 3.0, -1.0], 'scale': [0.52, 0.52, 0.52]},
        'gui': {'rotation': [0, 0, -40], 'translation': [-0.5, -0.5, 0], 'scale': [0.82, 0.82, 0.82]},
        'ground': {'rotation': [0, 0, 0], 'translation': [0, 2, 0], 'scale': [0.5, 0.5, 0.5]},
        'fixed': {'rotation': [0, 0, -40], 'translation': [0, 0, 0], 'scale': [0.9, 0.9, 0.9]},
    }
    raised = dict(display)
    raised['firstperson_righthand'] = {'rotation': [-26, -10, 10], 'translation': [0.3, 4.2, -2.0], 'scale': [0.52, 0.52, 0.52]}
    raised['firstperson_lefthand'] = {'rotation': [-26, 10, -10], 'translation': [0.3, 4.2, -2.0], 'scale': [0.52, 0.52, 0.52]}
    raised['thirdperson_righthand'] = {'rotation': [-35, 90, -12], 'translation': [0, 4.0, 1.5], 'scale': [1.05, 1.05, 1.05]}
    raised['thirdperson_lefthand'] = {'rotation': [-35, -90, 12], 'translation': [0, 4.0, 1.5], 'scale': [1.05, 1.05, 1.05]}
    tex = {'t': ref, 'particle': ref}
    pack.add_item_model('starlit/wand', {'textures': tex, 'elements': idle, 'display': display})
    pack.add_item_model('starlit/wand_charged', {'textures': tex, 'elements': charged, 'display': raised})
    # the client shows the charged model by itself while the wand is in use, so
    # the server never swaps the held stack (that stops the use and makes the
    # hand re-equip, a visible dip)
    pack.files[f'assets/{NAMESPACE}/items/starlit/wand.json'] = json.dumps({'model': {
        'type': 'minecraft:condition', 'property': 'minecraft:using_item',
        'on_true': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/starlit/wand_charged'},
        'on_false': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/starlit/wand'}}}).encode()
    pack.files[f'assets/{NAMESPACE}/textures/item/{atlas.name}.png'] = atlas.png()
    pack.files[f'assets/{NAMESPACE}/textures/item/{atlas.name}.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': FRAMETIME, 'interpolate': True}}).encode()


def _star(pack):
    atlas = TileAtlas('starlit_star', 64)
    # 17 cells of 0.95 units: about 1 block across. Rim 1.0 thick, 4 steps of
    # 0.9, centre 8.2 thick including the crystal: sharp points, a solid body.
    e = _facet_star(atlas, 17, 0.95, 8.0, 8.0, 8.0, 0.5, 0.45, 4)
    ref = atlas.ref()
    pack.add_item_model('starlit/star', {'textures': {'t': ref, 'particle': ref}, 'elements': e})
    pack.files[f'assets/{NAMESPACE}/textures/item/{atlas.name}.png'] = atlas.png()


def _bright(atlas, base, style='plain'):
    """Faces for the Bloom: the game lights side faces at about 0.5 and bottoms
    lower still, which turned pale surfaces greyish-beige. Sides and bottoms
    therefore get a gold-shifted, strongly lifted colour (they stay gold in
    shade); the front/back faces keep the base colour."""
    f = atlas.uv(base, style)
    side = atlas.uv(_lift(_mix(base, GOLD, 0.55), 1.45), style)
    return {'north': f, 'south': f, 'east': side, 'west': side,
            'up': atlas.uv(_lift(_mix(base, GOLD, 0.25), 1.2), style),
            'down': atlas.uv(_lift(_mix(base, GOLD, 0.7), 1.6), style)}


# ---------------------------------------------------------------------------
#  The Celestial Bloom: the signature impact, as real geometry
#  Model space: the ground point is (8, 8, 8) (the display's position); the
#  script scales the displays (2 x a visual scale), so 8 units = 1 block at
#  scale 2. States (item models helios:starlit/bloom/<state>):
#    main display:  s0 (seed spike), m1 (bud), m2 (opening), m3 (full crown),
#                   f1 f2 f3 (the crown breaking into star fragments)
#    diag display:  d1 d2 d3, df1 df2 df3 (the other 4 blades, turned 45
#                   degrees by the script; slightly lower and shorter)
#    ring display:  ring, ring_fade (the ground wave; scaled out by the script)
#  Element rotations follow the game: right-handed about the axis (z: x->y,
#  x: y->z, y: z->x), in 22.5-degree steps up to 45.
# ---------------------------------------------------------------------------

C, G = 8.0, 8.0


def _seg(atlas, d, r0, y0, L, th, w, t, base, style):
    """One blade segment in direction d (x+ x- z+ z-), from radial r0 and height
    y0, length L at th degrees above horizontal (0..90 in 22.5 steps), width w
    (horizontal, across the blade) and thickness t. Returns (element, r1, y1)."""
    a, s = d[0], (1 if d[1] == '+' else -1)
    px, pz = (C + s * r0, C) if a == 'x' else (C, C + s * r0)
    py = G + y0
    f = _bright(atlas, base, style)
    if th <= 45:
        if a == 'x':
            x1, x2 = (px, px + L) if s > 0 else (px - L, px)
            frm, to = [x1, py - t / 2, C - w / 2], [x2, py + t / 2, C + w / 2]
            rot = {'origin': [px, py, pz], 'axis': 'z', 'angle': s * th} if th else None
        else:
            z1, z2 = (pz, pz + L) if s > 0 else (pz - L, pz)
            frm, to = [C - w / 2, py - t / 2, z1], [C + w / 2, py + t / 2, z2]
            rot = {'origin': [px, py, pz], 'axis': 'x', 'angle': -s * th} if th else None
    else:
        dl = 90 - th
        if a == 'x':
            frm, to = [px - t / 2, py, C - w / 2], [px + t / 2, py + L, C + w / 2]
            rot = {'origin': [px, py, pz], 'axis': 'z', 'angle': -s * dl} if dl else None
        else:
            frm, to = [C - w / 2, py, pz - t / 2], [C + w / 2, py + L, pz + t / 2]
            rot = {'origin': [px, py, pz], 'axis': 'x', 'angle': s * dl} if dl else None
    r1 = r0 + L * math.cos(math.radians(th))
    y1 = y0 + L * math.sin(math.radians(th))
    return _box(frm, to, f, rot), r1, y1


def _blade(atlas, d, segs, r0=1.5, y0=0.5):
    """A petal: a chain of segments, each a gold plate with a slightly thicker,
    narrower pale plate on it (pale inner surface, richer gold edges); the
    tip segment is pale gold."""
    e, r, y = [], r0, y0
    for i, (L, th, w) in enumerate(segs):
        tip = i == len(segs) - 1
        g, _, _ = _seg(atlas, d, r, y, L, th, w, 0.7, _lift(RICH, 1.2), 'gold')
        p, r1, y1 = _seg(atlas, d, r, y, L, th, w * 0.58, 1.05, _lift(PALE if not tip else GOLD, 1.15), 'facet')
        e += [g, p]
        r, y = r1, y1
    return e


SPIKE = [(0, 3, 2.2), (3, 7, 2.8), (7, 10, 2.4), (10, 13, 1.8), (13, 16, 1.2), (16, 18.5, 0.7), (18.5, 20.5, 0.3)]
ARM = [(0, 2.8, 1.6), (2.8, 3.8, 0.9), (3.8, 4.8, 0.35)]


def _spike(atlas, k):
    """The central four-pointed star rising from the ground: two crossed
    vertical plates tapering to a point (a four-pointed cross-section), four
    short horizontal arms at a third of the height, and a warm-white crystal
    at the heart. Each plate is gold with a pale plate inside it (gold edges).
    k scales the whole spike (the fracture states shrink it)."""
    e = []
    n = len(SPIKE)
    for i, (y1, y2, hw) in enumerate(SPIKE):
        y1, y2, hw = G + y1 * k, G + y2 * k, hw * k
        pale = _lift(WHITE if i < 3 else PALE, 1.1)
        for gold, wk, tk, col, st in ((True, 1.0, 0.55, _lift(GOLD, 1.2), 'gold'), (False, 0.62, 0.95, pale, 'facet')):
            w, t = hw * wk, tk * k
            f = _bright(atlas, col, st)
            e.append(_box([C - w, y1, C - t / 2], [C + w, y2, C + t / 2], f))
            e.append(_box([C - t / 2, y1, C - w], [C + t / 2, y2, C + w], f))
    ay = G + 6.5 * k
    for r1, r2, hy in ARM:
        r1, r2, hy = r1 * k, r2 * k, hy * k
        for gold, hk, tk, col, st in ((True, 1.0, 0.5, _lift(GOLD, 1.2), 'gold'), (False, 0.55, 0.85, _lift(PALE, 1.12), 'facet')):
            h, t = hy * hk, tk * k
            f = _bright(atlas, col, st)
            for s in (1, -1):
                xa, xb = sorted((C + s * r1, C + s * r2))
                e.append(_box([xa, ay - h, C - t / 2], [xb, ay + h, C + t / 2], f))
                e.append(_box([C - t / 2, ay - h, xa], [C + t / 2, ay + h, xb], f))
    cs = 1.3 * k
    cr = _bright(atlas, WHITE, 'crystal')
    e.append(_box([C - cs, G + 4.2 * k, C - cs], [C + cs, G + 8.8 * k, C + cs], cr,
                  {'origin': [C, G + 6.5 * k, C], 'axis': 'y', 'angle': 45}))
    return e


def _fragment(atlas, x, y, z, s):
    """A small four-pointed star fragment: three crossed tapering bars (from
    any side it reads as a four-pointed star), a white heart, gold points."""
    e = []
    gold = _bright(atlas, _lift(GOLD, 1.2), 'gold')
    pale = _bright(atlas, _lift(PALE, 1.15), 'facet')
    white = _bright(atlas, WHITE, 'crystal')
    for ax, L in (('x', 3.0), ('y', 3.6), ('z', 3.0)):
        for hl, hw, f in ((L * s, 0.28 * s, gold), (L * 0.55 * s, 0.6 * s, pale)):
            lo = [x - hw, y - hw, z - hw]
            hi = [x + hw, y + hw, z + hw]
            i = 'xyz'.index(ax)
            lo[i], hi[i] = (x, y, z)[i] - hl, (x, y, z)[i] + hl
            e.append(_box(lo, hi, f))
    c = 0.8 * s
    e.append(_box([x - c, y - c, z - c], [x + c, y + c, z + c], white))
    return e


MAIN_BLADES = {
    'm1': [(6, 90, 3.6), (4, 67.5, 2.8)],
    'm2': [(8, 67.5, 4.8), (7, 45, 4.0), (5, 45, 2.4)],
    'm3': [(8, 67.5, 5.0), (8, 45, 4.4), (8, 22.5, 3.3), (4, 0, 1.5)],
}
DIAG_BLADES = {
    'd1': [(5, 90, 3.2), (3.5, 67.5, 2.5)],
    'd2': [(7, 67.5, 4.2), (6, 45, 3.5), (4, 45, 2.2)],
    'd3': [(7, 67.5, 4.5), (7, 45, 3.9), (7, 22.5, 2.9), (3.5, 0, 1.4)],
}
# fracture: (radial, height, fragment size, spike scale) per state
MAIN_FRAC = {'f1': (13, 11, 1.2, 0.55), 'f2': (18, 15, 0.95, 0.3), 'f3': (22, 14, 0.6, 0)}
DIAG_FRAC = {'df1': (12, 9, 1.05), 'df2': (17, 13, 0.85), 'df3': (21, 12, 0.55)}
DIRS = ('x+', 'x-', 'z+', 'z-')


def _wave_ring(atlas, scale_h=1.0, gaps=(3, 9, 13)):
    """The ground wave: an annulus of 16 arc segments, each a radial profile
    of three boxes: a low rich-gold trailing edge, a gold body and a raised
    pale leading edge with a warm-white top. A few segments are short, so
    the band has small breaks."""
    e = []
    prof = [(6.9, 7.6, 0.35, RICH, RICH), (7.6, 8.2, 0.75, GOLD, GOLD), (8.2, 8.6, 1.3, PALE, WHITE)]
    for i in range(16):
        phi = i * 22.5
        beta = (phi + 90) % 180
        for ra, rb, h, col, top in prof:
            r = (ra + rb) / 2
            L = 2 * math.pi * r / 16 * (0.55 if i in gaps else 1.04)
            wd = rb - ra
            cx = C + r * math.cos(math.radians(phi))
            cz = C + r * math.sin(math.radians(phi))
            hh = h * scale_h
            a_x = (-beta + 90) % 180 - 90
            if abs(a_x) <= 45:
                frm, to, ang = [cx - L / 2, G, cz - wd / 2], [cx + L / 2, G + hh, cz + wd / 2], a_x
            else:
                ang = (90 - beta + 90) % 180 - 90
                frm, to = [cx - wd / 2, G, cz - L / 2], [cx + wd / 2, G + hh, cz + L / 2]
            f = _bright(atlas, _lift(col, 1.2), 'gold')
            f['up'] = atlas.uv(_lift(top, 1.15), 'plain')
            e.append(_box(frm, to, f, {'origin': [cx, G, cz], 'axis': 'y', 'angle': ang} if ang else None))
    return e


def _bloom(pack):
    atlas = TileAtlas('starlit_bloom', 64)
    models = {'s0': _spike(atlas, 1.0)}
    for st, segs in MAIN_BLADES.items():
        e = _spike(atlas, 1.0)
        for d in DIRS:
            e += _blade(atlas, d, segs)
        models[st] = e
    for st, (r, h, s, k) in MAIN_FRAC.items():
        e = _spike(atlas, k) if k else []
        for d in DIRS:
            sx, sz = {'x+': (1, 0), 'x-': (-1, 0), 'z+': (0, 1), 'z-': (0, -1)}[d]
            e += _fragment(atlas, C + sx * r, G + h, C + sz * r, s)
        models[st] = e
    for st, segs in DIAG_BLADES.items():
        e = []
        for d in DIRS:
            e += _blade(atlas, d, segs)
        models[st] = e
    for st, (r, h, s) in DIAG_FRAC.items():
        e = []
        for d in DIRS:
            sx, sz = {'x+': (1, 0), 'x-': (-1, 0), 'z+': (0, 1), 'z-': (0, -1)}[d]
            e += _fragment(atlas, C + sx * r, G + h + (1.5 if d[0] == 'z' else 0), C + sz * r, s)
        models[st] = e
    models['ring'] = _wave_ring(atlas)
    models['ring_fade'] = _wave_ring(atlas, 0.55, (1, 3, 5, 8, 9, 11, 13, 15))
    ref = atlas.ref()
    for st, e in models.items():
        pack.add_item_model(f'starlit/bloom/{st}', {'textures': {'t': ref, 'particle': ref}, 'elements': e})
    pack.files[f'assets/{NAMESPACE}/textures/item/{atlas.name}.png'] = atlas.png()
    return models


def build(pack):
    _wand(pack)
    _star(pack)
    _bloom(pack)
