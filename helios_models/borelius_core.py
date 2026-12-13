"""The Cryo core Borelius leaves behind (unpublished, rig only).

  helios:borelius/core   a double-pointed six-sided ice crystal, 1.6 long
                         (+y = its longer upper point), two small crystals
                         growing off its lower half

Opaque on purpose: a translucent pale crystal reads grey against the sky.
The "inner energy" is painted: every facet brightens to white toward the
crystal's middle, with thin frost striations.
"""
import math
from . import bmesh
from .bmesh import Material, Model
from .borelius_icicle import (NS, FROST, PALE, CYAN, ICE, WHITE, mixc, smooth, ring, band, cone, spike)

K = 1.0


def glow_paint(base):
    def paint(ctx):
        p = ctx['p3']
        f = abs(p[1] - 0.05) / 0.8
        col = mixc(base, WHITE, 0.6 * smooth(1.0 - f * 1.25))
        ang = math.degrees(math.atan2(p[2], p[0]))
        s = (ang / 60.0 + p[1] * 2.2) % 1.0
        if s < 0.08:
            col = mixc(col, WHITE, 0.7)
        return col
    return paint


def materials():
    M = {}
    tones = {'lit': mixc(PALE, FROST, 0.6), 'mid': mixc(PALE, CYAN, 0.3), 'shade': mixc(CYAN, PALE, 0.2)}
    for name, base in tones.items():
        M[name] = Material(f'core_{name}', base, edge=(255, 255, 255, 255), edge_px=1.0, density=32,
                           paint=glow_paint(base))
    M['side'] = {k: Material(f'core_side_{k}', mixc(b, CYAN, 0.25), edge=(255, 255, 255, 255), edge_px=1.0, density=32)
                 for k, b in tones.items()}
    return M


def core_model():
    M = materials()
    main = {k: M[k] for k in ('lit', 'mid', 'shade')}
    m = Model(K)
    # built upright (+y = the longer upper point): the client shades a quad by
    # the axis its MODEL-space normal is nearest to, so a crystal lying along z
    # and stood up by the display would have one permanently dark side
    def up(pts):
        return [(q[0], q[2], q[1]) for q in pts]
    r1 = up(ring(-0.40, 0.29, 0.29, 0))
    r2 = up(ring(0.26, 0.34, 0.34, 14))
    cone(m, list(reversed(r1)), (0.0, -0.74, 0.0), main)
    band(m, r1, r2, main, rim=True)
    cone(m, r2, (0.0, 0.86, 0.0), main)
    # two smaller crystals leaning out of the lower half
    spike(m, (0.16, -0.42, 0.05), (0.75, 0.55, 0.2), 0.55, 0.1, M['side'], sides=6, rot=10)
    spike(m, (-0.14, -0.38, -0.1), (-0.6, 0.6, -0.45), 0.42, 0.085, M['side'], sides=6, rot=30)
    return m


def build(pack):
    atlas = bmesh.Atlas('borelius_core')
    ref = f'{NS}:item/borelius_core'
    js, tiles = core_model().build(ref)
    atlas.add(tiles)
    pack.files[f'assets/{NS}/textures/item/borelius_core.png'] = atlas.finish()
    pack.add_item_model('borelius/core', js)
    return {'borelius/core': js}
