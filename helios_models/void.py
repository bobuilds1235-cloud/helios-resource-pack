"""Void style.

  * helios:void/link, helios:void/link_hot: the Soul Tether chain link
    (void_assets/).
  * helios:gui/void, soultether, withering: 32x32 menu sprites (HELIOS
    menus; see helios_config.sk gui-icons).
The HUD icon is in hud.py (icon 10, strip bank 10; 9 is a retired slot).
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
