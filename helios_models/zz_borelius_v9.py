"""Borelius V9 (the raid boss's model, ability looks and the HELIOS menu art).

The generators live in borelius_gen/ (plain folder, not a package: they import
each other by top-level name, so it is put on sys.path here). The module name
starts with zz_ so it runs AFTER the older borelius_* modules and replaces the
items they share (icicle, wave) with the V9 palette.
"""
import os
import sys


def build(pack):
    gen = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'borelius_gen')
    sys.path.insert(0, gen)
    try:
        import borelius_core
        import borelius_breath8
        import borelius_breath9
        import v9art
        import v9abil
        import v9gui
        borelius_core.build(pack)
        borelius_breath8.build(pack)      # the model and animation
        borelius_breath9.build(pack)      # its texture without the grey-green blend
        v9art.build(pack)
        v9abil.build(pack)
        v9gui.build(pack)
    finally:
        sys.path.remove(gen)
