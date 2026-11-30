"""Cryo / Rupture: the freezing wave as ONE model.

A wave of ice in Minecraft's pixel style: the side profile (a concave front
face rising into a crest that curls forward, with a lip overhanging a
hollow, and a back that slopes down) is extruded across the width in
columns. The centre is taller than the edges and the edges sweep backward,
so from above it is an arched band with a clear leading edge.

Wave space: x sideways, y up, z forward; the origin is the centre of the
leading edge on the ground. Stored at HALF size (model bounds), so the
server shows it at scale 2. Two variants (a, b) differ only in the crest,
and the server alternates them so the crest seems to churn.
Colours (owner's palette): crest foam #F2FBFF, face #BFEAFF, lower face
#79D5F5, back #459AC7, deep back and underside #286B96, frost at the base.
"""
import math, random
from .common import Atlas

WIDTH = 4.5          # rupture-width on the server
HEIGHT = 2.3         # drawn a little taller than rupture-height (2) so the crest reads
COLS = 18
LAYER = 0.2          # block height of one layer
EDGE_DROP = 0.35      # edges are 30% lower than the centre
EDGE_BACK = 0.6      # edges sit this far behind the centre (blocks)

WHITE = (242, 251, 255)
PALE = (191, 234, 255)
CYAN = (121, 213, 245)
ICE = (69, 154, 199)
DEEP = (40, 107, 150)

def _lerp(points, f):
    for (f0, z0), (f1, z1) in zip(points, points[1:]):
        if f <= f1:
            t = (f - f0) / (f1 - f0) if f1 > f0 else 0
            return z0 + (z1 - z0) * t
    return points[-1][1]

FRONT = [(0.0, 0.05), (0.3, -0.04), (0.55, -0.04), (0.75, 0.1), (0.9, 0.3), (1.0, 0.42)]
BACK = [(0.0, -0.95), (0.3, -0.75), (0.6, -0.5), (0.85, -0.25), (1.0, -0.02)]

def _shade(rgb, k):
    return tuple(max(0, min(255, round(c * k))) for c in rgb)

def _u(v):
    return round(8 + 8 * v, 4)   # blocks -> half-size model units

def _box(atlas, x1, x2, y1, y2, z1, z2, colours):
    faces = {}
    for name, rgb in colours.items():
        faces[name] = {'uv': atlas.uv(rgb), 'texture': '#t'}
    return {'from': [_u(x1), _u(y1), _u(z1)], 'to': [_u(x2), _u(y2), _u(z2)], 'shade': False, 'faces': faces}

def _colours(f, rng, lip=False):
    j = rng.choice((0.95, 1.0, 1.05))         # a little per-voxel variation
    if f >= 0.8:
        front, up = WHITE, WHITE
    elif f >= 0.5:
        front, up = PALE, PALE
    elif f >= 0.12:
        front, up = CYAN, PALE
    else:
        front, up = WHITE, WHITE              # frost where it meets the ground
    if f >= 0.7:
        back = PALE
    elif f >= 0.35:
        back = ICE
    else:
        back = DEEP
    side = _shade(front, 0.9)
    c = {'south': _shade(front, j), 'up': _shade(up, j), 'north': _shade(back, j),
         'east': _shade(side, j), 'west': _shade(side, j), 'down': _shade(DEEP, j)}
    if lip:
        c['down'] = _shade(CYAN, 0.85 * j)    # the underside of the curl
        c['north'] = _shade(PALE, j)
    return c

def _wave(atlas, variant):
    rng = random.Random(11 + variant)
    elems = []
    cw = WIDTH / COLS
    for c in range(COLS):
        x1 = -WIDTH / 2 + c * cw
        x2 = x1 + cw
        u = (x1 + x2) / WIDTH                 # -1 .. 1
        churn = 0.0 if variant == 0 else 0.07 * math.sin(3.1 * math.pi * u + 1.3)
        h = HEIGHT * (1 - EDGE_DROP * u * u) * (1 + churn)
        layers = max(3, round(h / LAYER))
        back_shift = -EDGE_BACK * u * u
        crest_push = 0.0 if variant == 0 else 0.06 * math.cos(2.3 * math.pi * u)
        for j in range(layers):
            f = (j + 0.5) / layers
            y1, y2 = j * h / layers, (j + 1) * h / layers
            zf = _lerp(FRONT, f) + back_shift + (crest_push if f > 0.8 else 0)
            zb = _lerp(BACK, f) + back_shift
            elems.append(_box(atlas, x1, x2, y1, y2, zb, zf, _colours(f, rng)))
            # the lip: a curl hanging forward of the face, below the crest,
            # with a hollow between it and the face
            if 0.7 <= f < 0.84:
                lf = _lerp(FRONT, 1.0) + back_shift + crest_push
                elems.append(_box(atlas, x1, x2, y1, y2, lf - 0.13, lf + 0.02, _colours(0.85, rng, lip=True)))
    for e in elems:
        for a in range(3):
            assert -16 <= e['from'][a] <= 32 and -16 <= e['to'][a] <= 32, e
    return elems

def build(pack):
    atlas = Atlas('cryo_wave', 32)
    for v, name in ((0, 'a'), (1, 'b')):
        pack.add_item_model(f'cryo/wave_{name}', {'textures': {'t': atlas.texture_ref(), 'particle': atlas.texture_ref()},
                                                  'elements': _wave(atlas, v)})
    pack.add_texture(atlas)
