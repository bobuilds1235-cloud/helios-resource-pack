"""Void style (v7, 2026-12-18).

  * helios:void/pool, blob, splat_0..2, lobe_0..2, lober_0..2, rise_0..1,
    ring: Shadow Grasp's ground shadow and eruption (void_shadow.py)
  * helios:void/chain_core[_e1|_e2|_e3|_x]: the thin dark link core of Soul
    Tether's optional hybrid chain style (sv-style 3; void_chain.py). The
    default chain (style 1) is particles only. The v6 chain_a models are no
    longer built (make() is kept in void_chain.py for reference).
  * helios:gui/void, shadowgrasp, soultether, withering: 32x32 menu sprites
    (HELIOS menus; see helios_config.sk gui-icons)
The HUD icons are in hud.py (9 shadowgrasp, 10 soultether, 11 soultether
breaking; strip banks 9, 10). The Shadow Grasp hand itself is particles (no
pack assets). The v2 fist models and the v5 chain link are archived in
archive/void_v5.
"""


def build(pack):
    from . import void_gui, void_shadow, void_chain
    void_shadow.make(pack)
    void_chain.make_core(pack)
    void_gui.make(pack)