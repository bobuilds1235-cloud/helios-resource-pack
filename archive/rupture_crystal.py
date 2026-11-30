# ARCHIVED: Rupture v3 crystal models (helios:rupture/c*, m*). Not built; kept for rollback.
# To restore, move it back to helios_models/rupture.py.
"""Cryo / Rupture: the erupting ice crystal.

One thick, stepped, asymmetric crystal made of four boxes (body, shoulder,
neck, tip) in crystal space: x sideways, y along the crystal, z forward.
Stored at HALF size (model bounds are -16..32 units); the server scales the
item display by 2 x the crystal's random size, and applies the lean and the
facing as ONE rotation about the base (the model origin).

Colours: the approved look is flat faces coloured by their WORLD normal
against LIGHT. The game multiplies item models by its own lighting, so each
face's texture is pre-divided by that, for 16 facing buckets (22.5 degrees),
normal and mirrored: helios:rupture/c<b> and helios:rupture/m<b>.
"""
import math
from .common import Atlas, FACE_NORMALS, game_light, norm, dot, rad

HEIGHT, BODY_W, BODY_D = 2.8, 0.9, 0.9
SH_W, SH_D, NECK_W, TIP_W, TIP_L = 1.2, 1.05, 0.6, 0.38, 0.4
LEAN_OVERALL = 22.5            # middle of rupture-lean-min/max on the server
LIT = (246, 251, 255)
SHADE = (150, 174, 206)
LIGHT = norm((-0.42, 0.78, -0.46))
BUCKETS = 16
# faces the game lights too dark for their approved colour lean toward ice blue
ICE_TINT = (150 / 206, 174 / 206, 1.0)
ICE_TINT_STRENGTH = 0.45

hx, hz = BODY_D / 2, BODY_W / 2
nw, tw = NECK_W, TIP_W
sx1, sz1, sz2 = hx - SH_D, 0.25 - hz, SH_W - hz
nx1, nz1 = hx - nw, sz2 - nw
tx2 = hx - 0.1
tx1 = tx2 - tw
tz2 = sz2 - 0.06
tz1 = tz2 - tw
LEAN = max(0.0, LEAN_OVERALL - math.degrees(math.atan((tz1 + tz2) / (2 * HEIGHT))))
TOP = (HEIGHT + tz1 * math.sin(rad(LEAN))) / math.cos(rad(LEAN))
y0, y1, y2, y3 = -0.6, 0.36 * TOP, 0.64 * TOP, TOP - TIP_L

# (x1, x2, ya, yb, z1, z2, tone shift, has bottom face)
BOXES = [
    (-hx, hx, y0, y1, -hz, hz, -0.08, False),   # body
    (sx1, hx, y1, y2, sz1, sz2, 0.03, True),    # shoulder
    (nx1, hx, y2, y3, nz1, sz2, 0.0, False),    # neck
    (tx1, tx2, y3, TOP, tz1, tz2, 0.05, False), # tip
]

def _rotx(v, a):
    c, s = math.cos(rad(a)), math.sin(rad(a)); x, y, z = v
    return (x, y * c - z * s, y * s + z * c)

def _roty_mc(v, yaw):  # +z -> (-sin yaw, 0, cos yaw), Minecraft yaw
    a = rad(-yaw); c, s = math.cos(a), math.sin(a); x, y, z = v
    return (x * c + z * s, y, -x * s + z * c)

def _colour(n_local, shift, yaw):
    n = _roty_mc(_rotx(n_local, LEAN), yaw)
    t = min(1, max(0, 0.5 + 0.5 * dot(LIGHT, n) + shift))
    want = [SHADE[i] + (LIT[i] - SHADE[i]) * t for i in range(3)]
    f = game_light(n)
    tex = [c / f for c in want]
    peak = max(tex)
    if peak > 255:
        tex = [c * 255 / peak for c in tex]
        s = min(1.0, (peak / 255 - 1) / 0.8) * ICE_TINT_STRENGTH
        tex = [tex[i] * (1 - s * (1 - ICE_TINT[i])) for i in range(3)]
    return tex

def _u(v):  # blocks -> half-size model units
    return round(8 + 8 * v, 4)

def _model(atlas, mirror, yaw):
    elems = []
    for (xa, xb, ya, yb, za, zb, shift, bottom) in BOXES:
        if mirror:
            xa, xb = -xb, -xa
        faces = {}
        for name in ('south', 'north', 'east', 'west', 'up') + (('down',) if bottom else ()):
            faces[name] = {'uv': atlas.uv(_colour(FACE_NORMALS[name], shift, yaw)), 'texture': '#t'}
        elems.append({'from': [_u(xa), _u(ya), _u(za)], 'to': [_u(xb), _u(yb), _u(zb)],
                      'shade': False, 'faces': faces})
    return {'textures': {'t': atlas.texture_ref(), 'particle': atlas.texture_ref()}, 'elements': elems}

def build(pack):
    atlas = Atlas('rupture_ice', 64)
    for b in range(BUCKETS):
        yaw = b * 360 / BUCKETS
        pack.add_item_model(f'rupture/c{b}', _model(atlas, False, yaw))
        pack.add_item_model(f'rupture/m{b}', _model(atlas, True, yaw))
    pack.add_texture(atlas)
