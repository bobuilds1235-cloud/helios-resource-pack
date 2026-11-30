"""Cryo / Brittle: the orbiting ice shard.

A faceted crystal pointing along +z (the item display's facing), centred on
the model origin, at full size (16 units = 1 block). Every segment is turned
45 degrees about z so the cross-section is a diamond, which reads as cut
crystal from any angle. An opaque pale core sits inside a translucent
light-blue shell, the same core-in-glass idea as the old two-display shard,
in one model.

Shards spin and point in every direction, so unlike Rupture the colours are
not pre-compensated for a facing; they are chosen to stay icy under the
game's lighting from any side.
"""
from .common import Atlas

LENGTH = 0.95     # brittle-shard-length on the server
WIDTH = 0.12      # brittle-shard-width on the server

CORE = {'south': (236, 248, 255), 'north': (214, 236, 252), 'up': (226, 243, 255),
        'down': (190, 218, 245), 'east': (206, 230, 252), 'west': (198, 224, 250)}
SHELL_ALPHA = 105
SHELL = {k: (int(r * 0.80), int(g * 0.93), 255, SHELL_ALPHA) for k, (r, g, b) in CORE.items()}

def _u(v):
    return round(8 + 16 * v, 4)

def _segments():
    """(half width, z1, z2, faces to drop) for the core, then the shell."""
    L, W = LENGTH, WIDTH
    zf, zr = 0.5 * L, -0.44 * L    # front tip is longer than the rear
    core = [
        (0.42 * W, -0.28 * L, 0.28 * L, ()),
        (0.30 * W, 0.28 * L, 0.40 * L, ('north',)),
        (0.16 * W, 0.40 * L, zf, ('north',)),
        (0.30 * W, -0.37 * L, -0.28 * L, ('south',)),
        (0.16 * W, zr, -0.37 * L, ('south',)),
    ]
    shell = [
        (0.62 * W, -0.22 * L, 0.24 * L, ()),
        (0.47 * W, 0.24 * L, 0.36 * L, ('north',)),
        (0.47 * W, -0.31 * L, -0.22 * L, ('south',)),
    ]
    return core, shell

def _element(atlas, hw, z1, z2, drop, colours):
    faces = {}
    for name, rgba in colours.items():
        if name in drop:
            continue
        faces[name] = {'uv': atlas.uv(rgba), 'texture': '#t'}
    return {'from': [_u(-hw), _u(-hw), _u(z1)], 'to': [_u(hw), _u(hw), _u(z2)],
            'rotation': {'origin': [8, 8, 8], 'axis': 'z', 'angle': 45},
            'shade': False, 'faces': faces}

def build(pack):
    atlas = Atlas('brittle_shard', 16)
    core, shell = _segments()
    elems = [_element(atlas, *s, CORE) for s in core]
    elems += [_element(atlas, *s, SHELL) for s in shell]
    pack.add_item_model('brittle/shard', {
        'textures': {'t': atlas.texture_ref(), 'particle': atlas.texture_ref()},
        'elements': elems})
    pack.add_texture(atlas)
