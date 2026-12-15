"""v9: the Icicle Volley and Rupture ridge models in the body's crystal
material. Same geometry, same names, same sizes (gameplay untouched): only
their five-tone palette moves from the Cryo style's saturated teal-blue to the
v9 crown/mane crystal ramp (v9art.X_RAMP), so the boss's ice and the ice he
throws read as one material.

    py -3 v9abil.py <abs preview dir>
"""
import os, sys
import borelius_icicle as I
import borelius_wave as Wv

# from v9art.X_RAMP (keys 1.0 / 0.55 / 0.05 / -0.6 / -1.0)
V9 = {'FROST': (244, 252, 255), 'PALE': (196, 236, 252), 'CYAN': (130, 196, 242),
      'ICE': (72, 128, 226), 'DEEP': (54, 96, 206)}


def _spike_mats_v9(H, dens):
    """In game (rig, try3) the v8 ridge spikes still read GREY: pale/white
    faces times the game's side shading (~0.6) give grey, while the body's
    saturated cerulean crystals keep their hue. So the ridges now use the
    body's ramp: cerulean base, cyan middle, pale tip; frost only at the tip."""
    key = ('v9', round(H, 1), dens)
    if key in Wv._mats:
        return Wv._mats[key]
    mixc, M = Wv.mixc, Wv.Material
    edge = V9['CYAN']
    out = {
        # side faces are lit at only ~0.5-0.74 and a texel can't exceed 255, so
        # pale tones would come out grey: the body is SATURATED blue, white only
        # at the tips (rig try6: 117, 124, 127 on screen = grey)
        'lit': M(f'wv9_l_{key[1]}', V9['CYAN'], edge=edge, edge_px=1.0, density=dens,
                 paint=Wv.spike_paint(H, V9['ICE'], V9['CYAN'], V9['PALE'])),
        'mid': M(f'wv9_m_{key[1]}', V9['ICE'], edge=edge, edge_px=1.0, density=dens,
                 paint=Wv.spike_paint(H, V9['DEEP'], V9['ICE'], V9['CYAN'])),
        'shade': M(f'wv9_s_{key[1]}', V9['DEEP'], edge=edge, edge_px=1.0, density=dens,
                   paint=Wv.spike_paint(H, (44, 80, 190), V9['DEEP'], V9['ICE'])),
    }
    Wv._mats[key] = out
    return out


def _icicle_materials_v9(lit):
    """Rig try8: the icicles read GREY-SLATE in flight (pale shell at alpha
    132-190 over the sky, times the game's side light). v9: the same layers,
    saturated cerulean like the boss's crystals, less translucent (200-225),
    light-compensated per face; the chosen (lit) icicle stays brighter."""
    mixc, M = I.mixc, I.Material
    P, C, Ic, D, F, W = V9['PALE'], V9['CYAN'], V9['ICE'], V9['DEEP'], V9['FROST'], (255, 255, 255)
    out = {}
    edge = (255, 255, 255, 255) if lit else (220, 244, 255, 240)
    if lit:
        tones = {'lit': (P, 225), 'mid': (mixc(C, P, 0.5), 215), 'shade': (C, 220)}
        streak, streak_a, tipc = W, 250, W
    else:
        tones = {'lit': (mixc(C, P, 0.4), 210), 'mid': (mixc(Ic, C, 0.5), 205), 'shade': (mixc(D, Ic, 0.5), 225)}
        streak, streak_a, tipc = P, 235, F
    for name, (base, alpha) in tones.items():
        out[name] = M(f'ic9_{name}_{int(lit)}', base, edge=edge, edge_px=1.0, density=32,
                      paint=_compensated(I.shell_paint(base, tipc, streak, streak_a, alpha, min(255, alpha + 30))), alpha=alpha)
    if lit:
        out['core'] = M('ic9_core_1', C, density=32, paint=_compensated(I.core_paint(Ic, C, F)))
    else:
        out['core'] = M('ic9_core_0', Ic, density=32, paint=_compensated(I.core_paint(D, Ic, P)))
    out['spur'] = M(f'ic9_spur_{int(lit)}', mixc(C, P, 0.5), edge=edge, edge_px=1.0, density=32,
                    paint=_compensated(lambda ctx: mixc(C, P, 0.5)), alpha=225 if lit else 210)
    return out


def _apply():
    for mod in (I, Wv):
        for k, v in V9.items():
            setattr(mod, k, v)
    Wv.spike_mats = _spike_mats_v9
    I.materials = _icicle_materials_v9


def _light_avg(n):
    """The client's light for a quad (smesh.py, Gate 1): it is lit by the
    NEAREST MODEL AXIS of its normal, averaged over the yaw a Rupture ridge can
    have (it is placed at any heading): up 1.0, sides about 0.62, down 0.4."""
    from helios_models.common import game_light
    import math
    ax = max(range(3), key=lambda k: abs(n[k]))
    w = [0.0, 0.0, 0.0]
    w[ax] = 1.0 if n[ax] > 0 else -1.0
    tot = 0.0
    for k in range(16):
        a = 2 * math.pi * k / 16
        c, s = math.cos(a), math.sin(a)
        tot += game_light((c * w[0] + s * w[2], w[1], -s * w[0] + c * w[2]))
    return tot / 16


def _compensated(paint):
    """Rig try4/try5: the ridges still read dark grey-blue (82, 108, 123 on
    screen against a 155, 197, 241 texture). Item displays are lit per face
    normal by the game (0.4 facing down up to 1.0 facing the light), and
    "shade": false does not change that for items. So, like the body art,
    each texel is pre-brightened by the light its face will get."""
    def p(ctx):
        c = paint(ctx)
        L = max(0.45, _light_avg(ctx['n']))
        # one factor for all three channels, so a capped channel never shifts the hue
        # (try7: per-channel capping turned ICE blue into teal grey)
        k = min(1.0 / L, 255.0 / max(1.0, max(c[0], c[1], c[2])))
        return tuple(c[i] * k for i in range(3)) + tuple(c[3:])
    return p


_spike_paint_v8 = Wv.spike_paint


def build(pack):
    _apply()
    I.build(pack)
    Wv.spike_paint = lambda H, low, mid, top: _compensated(_spike_paint_v8(H, low, mid, top))
    try:
        Wv.build(pack)
    finally:
        Wv.spike_paint = _spike_paint_v8


if __name__ == '__main__':
    _apply()
    d = sys.argv[1]
    sys.argv = [sys.argv[0], os.path.join(d, 'v9_icicle.png')]
    exec(compile(open(I.__file__, encoding='utf-8').read().split("if __name__ == '__main__':")[1].replace('\n    ', '\n'),
                 I.__file__, 'exec'), I.__dict__)
