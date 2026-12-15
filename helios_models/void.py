"""Void style (unpublished until the owner approves).

  * helios:tendril/t1_1 .. t4_5 + texture helios:item/tendril: the hooded
    boss's own tendril segments, exported unchanged from the boss sources by
    HeliosWork/void/voidbuild.py into void_assets/ (shared asset: the same
    20 models serve every Void player; the boss keeps its own copy).
  * helios:void/link, helios:void/link_hot: the Soul Tether chain link.
  * helios:gui/void, darkmanifest, soultether, withering: 32x32 menu sprites
    (HELIOS menus; see helios_config.sk gui-icons).
The HUD icons are in hud.py (icons 9 and 10, strip banks 9 and 10).
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
VEND = os.path.join(HERE, 'void_assets')


def build(pack):
    for base, _dirs, names in os.walk(VEND):
        for n in names:
            fp = os.path.join(base, n)
            rel = os.path.relpath(fp, VEND).replace(os.sep, '/')
            with open(fp, 'rb') as f:
                pack.files[rel] = f.read()
            if rel.startswith('assets/helios/models/item/') and rel.endswith('.json'):
                pack.models.append('helios:' + rel[len('assets/helios/models/item/'):-5])
    try:
        from . import void_gui
    except ImportError:
        return
    void_gui.make(pack)
