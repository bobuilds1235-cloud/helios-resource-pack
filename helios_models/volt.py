"""Volt: the Pulsebreaker pistol (held in both hands) and the Thunderstorm
thunderbolt (held, and thrown as a display).

Clean, handcrafted pixel-art tiles: flat colours, a one-texel lit top row and
a one-texel shaded bottom row, no noise. Only two tile styles animate (an
interpolated 12-frame .mcmeta strip), so the chamber and the bolt move with
no server work:
    energy  the pistol's chamber: deep blue -> pale cyan pulse, a white-cyan
            zig-zag current that shifts every frame, a spark now and then
    bolt    the thunderbolt's faces: a gentle brightness flicker along the
            edges, a steady white core

Models (all item models, namespace helios):
    volt/pistol            idle (item definition; no re-equip dip on swaps)
    volt/pistol_fire       kicked back + up, the chamber at full brightness
    volt/pistol_recoil     halfway back to idle
    volt/bolt              the thrown thunderbolt (tip along +z, centred)
    volt/bolt_held         the bolt in the hand, ready
    volt/bolt_form1|2      the bolt reforming after a throw (small, then larger)
    volt/bolt_spent        the hand right after a throw (bolt gone)
States of one hand share geometry through `parent`; only the display (and
for the fire state the texture) differs. Every item definition sets
hand_animation_on_swap false, so the server can swap states while the item
is held without the vanilla lower-and-raise animation.

Palette: lightning white #E8FAFF, pale cyan #BDF9FF, bright cyan #65E8FF,
electric blue #3399FF, deep blue #2456C7. Pistol: ivory/cream frame, bronze
and brown grip (the reference's cream, bronze, brown and cyan).
"""
import json, math
from .common import NAMESPACE

WHITE = (232, 250, 255)
PALE = (189, 249, 255)
CYAN = (101, 232, 255)
BLUE = (51, 153, 255)
DEEP = (36, 86, 199)
NIGHT = (18, 40, 104)
IVORY = (240, 231, 206)
CREAM = (222, 205, 165)
BRONZE = (176, 122, 60)
BRONZE_DK = (122, 80, 38)
BROWN = (107, 63, 31)
BROWN_LT = (140, 88, 46)

FRAMES, FRAMETIME = 12, 2


def _shade(c, k):
    return tuple(max(0, min(255, int(round(v * k)))) for v in c)


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


# ---------------------------------------------------------------------------
#  Tiles
# ---------------------------------------------------------------------------

# the chamber's current: a fixed zig-zag (x per row of an 8x8 tile) that
# slides one texel sideways per frame step, wrapping round the tile
ZIG = [1, 2, 3, 2, 4, 5, 4, 6]


# the chamber's plasma (reference: pale mint at the frame, bright cyan at the
# muzzle, rounded deep-blue swirls): blobs in a 16x16 tile, (x, y, rx, ry)
BLOBS = [(3.0, 3.0, 2.2, 1.3), (9.5, 2.2, 1.8, 1.1), (6.0, 7.0, 2.6, 1.2), (12.5, 6.5, 1.6, 1.6),
         (3.5, 11.5, 2.0, 1.4), (10.0, 11.0, 2.8, 1.2), (14.2, 14.0, 1.4, 1.0), (7.5, 14.5, 1.6, 0.9)]
MINT = (214, 255, 236)
SWIRL = (46, 139, 214)


def _plasma(t, f, bright, grad):
    ph = 2 * math.pi * f / FRAMES
    pulse = 0.5 + 0.5 * math.sin(ph)
    g = []
    drift = f * 0.5
    for y in range(t):
        row = []
        for x in range(t):
            # along the tile's u: mint (rear) -> cyan (front) when grad, else cyan
            u = x / (t - 1) if grad else 0.75
            base = _mix(MINT, CYAN, min(1, u * 1.25))
            base = _mix(base, PALE, 0.25 * pulse)
            if bright:
                base = _mix(base, WHITE, 0.45)
            c = base
            for bx, by, rx, ry in BLOBS:
                dx = ((x + 0.5 - bx - drift) % t)
                dx = min(dx, t - dx)
                if (dx / rx) ** 2 + ((y + 0.5 - by) / ry) ** 2 <= 1:
                    c = _mix(SWIRL, BLUE, 0.3 * pulse) if not bright else _mix(BLUE, CYAN, 0.5)
            row.append(c)
        g.append(row)
    # a small white arc near the front now and then
    if f % 6 == 3 and grad:
        for x, y in ((t - 3, 3), (t - 2, 4), (t - 3, 5), (t - 2, 6)):
            g[y][x] = WHITE
    return g


def _tile(base, style, f, bright, t=8):
    if style in ('plasma', 'plasma_g'):
        return _plasma(t, f, bright, style == 'plasma_g')
    g = [[base for _ in range(t)] for _ in range(t)]
    if style == 'flat':
        g[0] = [_mix(base, (255, 255, 255), 0.28) for _ in range(t)]
        g[t - 1] = [_shade(base, 0.78) for _ in range(t)]
        return g
    if style == 'trim':
        # cream frame piece: lit top, bronze lower edge, a darker seam
        g[0] = [_mix(base, (255, 255, 255), 0.35) for _ in range(t)]
        g[t - 2] = [_mix(base, BRONZE, 0.35) for _ in range(t)]
        g[t - 1] = [_mix(base, BRONZE_DK, 0.55) for _ in range(t)]
        return g
    if style == 'grip':
        # brown with two lighter diagonal grooves
        for y in range(t):
            for x in range(t):
                if (x + y) % 4 == 0:
                    g[y][x] = BROWN_LT
        g[t - 1] = [_shade(base, 0.75) for _ in range(t)]
        return g
    if style == 'energy':
        ph = 2 * math.pi * f / FRAMES
        pulse = 0.5 + 0.5 * math.sin(ph)
        body = _mix(DEEP, BLUE, 0.35 + 0.65 * pulse)
        if bright:
            body = _mix(CYAN, PALE, 0.5)
        for y in range(t):
            for x in range(t):
                g[y][x] = _mix(body, NIGHT, 0.25) if y in (0, t - 1) or x in (0, t - 1) else body
        shift = f // 2
        for y in range(1, t - 1):
            x = (ZIG[y] + shift) % (t - 2) + 1
            g[y][x] = WHITE if bright else _mix(CYAN, WHITE, pulse)
            x2 = (ZIG[y] + shift + 3) % (t - 2) + 1
            g[y][x2] = CYAN if not bright else WHITE
        # a short spark every few frames
        if f % 4 == 1:
            g[2][5] = WHITE
            g[3][5] = PALE
        return g
    if style == 'bolt':
        ph = 2 * math.pi * f / FRAMES
        k = 0.92 + 0.08 * math.sin(ph * 2) + (0.12 if f % 5 == 2 else 0)
        lit = _mix(base, WHITE, 0.4)
        for y in range(t):
            for x in range(t):
                c = base
                if y == 0 or x == 0:
                    c = lit
                g[y][x] = _shade(c, k) if base != WHITE else c
        return g
    return g


class Atlas:
    """One 8x8 tile per (colour, style, bright). Animated if any tile is."""

    def __init__(self, name, size=64, tile=8):
        self.name, self.size, self.t = name, size, tile
        self.keys = []

    def uv(self, base, style='flat', bright=False):
        key = (tuple(base), style, bright)
        if key not in self.keys:
            self.keys.append(key)
        i = self.keys.index(key)
        t = self.t
        per = self.size // t
        assert i < per * per, 'atlas full'
        col, row = i % per, i // per
        s = 16 / self.size
        return [round(col * t * s + 0.05, 4), round(row * t * s + 0.05, 4),
                round((col + 1) * t * s - 0.05, 4), round((row + 1) * t * s - 0.05, 4)]

    def ref(self):
        return f'{NAMESPACE}:item/{self.name}'

    def animated(self):
        return any(k[1] in ('energy', 'bolt', 'plasma', 'plasma_g') for k in self.keys)

    def png(self):
        frames = FRAMES if self.animated() else 1
        w, h = self.size, self.size * frames
        px = [(0, 0, 0, 0)] * (w * h)
        t = self.t
        per = self.size // t
        for f in range(frames):
            for i, (base, style, bright) in enumerate(self.keys):
                ox, oy = (i % per) * t, f * self.size + (i // per) * t
                for y, row in enumerate(_tile(base, style, f, bright, t)):
                    for x, c in enumerate(row):
                        px[(oy + y) * w + ox + x] = tuple(c) + (255,)
        return _png(w, h, px)

    def add_to(self, pack):
        pack.files[f'assets/{NAMESPACE}/textures/item/{self.name}.png'] = self.png()
        if self.animated():
            pack.files[f'assets/{NAMESPACE}/textures/item/{self.name}.png.mcmeta'] = json.dumps(
                {'animation': {'frametime': FRAMETIME, 'interpolate': True}}).encode()


def _box(frm, to, faces, rotation=None):
    e = {'from': [round(v, 4) for v in frm], 'to': [round(v, 4) for v in to], 'shade': False,
         'faces': {k: {'uv': v, 'texture': '#t'} for k, v in faces.items()}}
    if rotation:
        e['rotation'] = rotation
    return e


def _faces(atlas, base, style='flat', bright=False, side=None, top=None, bottom=None):
    f = atlas.uv(base, style, bright)
    s = atlas.uv(side or base, style, bright)
    return {'north': f, 'south': f, 'east': s, 'west': s,
            'up': atlas.uv(top or _mix(side or base, (255, 255, 255), 0.12), style, bright),
            'down': atlas.uv(bottom or _shade(side or base, 0.72), style, bright)}


# ---------------------------------------------------------------------------
#  The pistol, after the owner's reference (HeliosWork/previews/
#  volt_pistol_reference.png). Side profile in the y-z plane, muzzle toward
#  -z (north), thickness along x, centred on x = 8. 1 unit = 1/16 block.
#    chamber  the dominant part: a big rectangular cyan plasma block at the
#             front (mint at the frame, bright cyan at the muzzle, rounded
#             deep-blue swirls that drift)
#    frame    a cream top slab running the whole length over the chamber, a
#             cream collar hugging the chamber's back, the cream body, and a
#             tail that sweeps back and curls up into a hook (lavender-grey
#             underside)
#    fins     three pointed bronze-beige spikes along the top
#    grip     long curved brown grip leaning back, ending in a forward hook,
#             two round cream rivets; a cream trigger guard with a spike
# ---------------------------------------------------------------------------
BEIGE = (204, 186, 146)
LAVENDER = (176, 168, 198)


def _pistol_elements(atlas, bright):
    """v3 (2026-12-01): slimmer, closer to the reference. Muzzle toward -z.
    Chamber: a tall plasma block with a stepped/chamfered lower front, a thin
    cream bezel round its mouth and a bright emitter in it; embedded under
    the cream top strip and hugged at the back by a rounded cream collar.
    Body slim; tail a thin three-piece horn that dips back then curls up;
    three sharp stepped spikes leaning forward; long grip leaning back with a
    forward toe and two round rivets; thin cream trigger loop."""
    c = 8.0
    e = []
    rx = lambda oy, oz, a: {'origin': [c, oy, oz], 'axis': 'x', 'angle': a}
    ry = lambda oy, oz, a: {'origin': [c, oy, oz], 'axis': 'y', 'angle': a}
    g = atlas.uv(CYAN, 'plasma_g', bright)
    gw = [g[2], g[1], g[0], g[3]]
    p = atlas.uv(CYAN, 'plasma', bright)
    pf = {'east': g, 'west': gw, 'north': p, 'south': p, 'up': p, 'down': p}
    # --- chamber (dominant): upper block reaches furthest forward, the lower
    # part steps back, a 45-degree chamfer joins them (the reference's
    # slanted front)
    e.append(_box([c - 2.4, 8.2, -1.6], [c + 2.4, 12.6, 6.4], pf))
    e.append(_box([c - 2.35, 6.4, 0.4], [c + 2.35, 8.4, 6.4], pf))
    e.append(_box([c - 2.3, 7.0, -0.9], [c + 2.3, 8.6, 0.9], pf, rx(7.8, 0.0, 45)))
    # thin cream bezel round the mouth (top + two sides) and the emitter
    bez = _faces(atlas, IVORY, 'flat', side=CREAM, top=IVORY)
    e.append(_box([c - 2.55, 12.3, -1.9], [c + 2.55, 12.9, -0.9], bez))
    e.append(_box([c - 2.6, 8.4, -1.85], [c - 2.25, 12.4, -1.2], bez))
    e.append(_box([c + 2.25, 8.4, -1.85], [c + 2.6, 12.4, -1.2], bez))
    em = atlas.uv(WHITE, 'flat', bright)
    e.append(_box([c - 1.0, 9.4, -1.75], [c + 1.0, 11.4, -1.55],
                  {'north': em, 'south': em, 'east': em, 'west': em, 'up': em, 'down': em}))
    # --- cream top strip over everything, slightly narrower than the chamber
    slab = _faces(atlas, IVORY, 'trim', side=CREAM, top=IVORY)
    e.append(_box([c - 1.9, 12.5, -1.4], [c + 1.9, 13.6, 11.8], slab))
    # --- collar hugging the chamber's back: a box rounded by two 22.5 turns
    col = _faces(atlas, CREAM, 'trim', side=IVORY)
    e.append(_box([c - 2.7, 7.0, 6.1], [c + 2.7, 12.8, 7.7], col))
    e.append(_box([c - 2.65, 6.2, 6.2], [c + 2.65, 7.6, 7.6], col, rx(6.9, 6.9, 22.5)))
    # --- slim body behind it, lavender-grey belly
    body = _faces(atlas, CREAM, 'trim', side=CREAM, bottom=LAVENDER)
    e.append(_box([c - 1.7, 8.4, 7.6], [c + 1.7, 12.6, 11.6], body))
    e.append(_box([c - 1.55, 7.8, 7.6], [c + 1.55, 8.5, 11.0], _faces(atlas, LAVENDER, side=LAVENDER)))
    # round drum under the body, where the grip meets it
    drum = _faces(atlas, CREAM, 'flat', side=IVORY, bottom=LAVENDER)
    e.append(_box([c - 1.5, 6.0, 7.4], [c + 1.5, 8.2, 9.6], drum))
    e.append(_box([c - 1.45, 6.0, 7.4], [c + 1.45, 8.2, 9.6], drum, rx(7.1, 8.5, 45)))
    # --- the tail: a thin horn, back and slightly down, then curling up
    tail = _faces(atlas, CREAM, 'trim', side=IVORY, bottom=LAVENDER)
    e.append(_box([c - 1.35, 10.4, 11.2], [c + 1.35, 12.6, 14.6], tail, rx(11.5, 11.4, 22.5)))
    e.append(_box([c - 1.0, 9.0, 14.0], [c + 1.0, 10.9, 16.9], tail))
    e.append(_box([c - 0.7, 9.4, 16.3], [c + 0.7, 10.6, 18.9], _faces(atlas, IVORY, 'flat', side=CREAM, bottom=LAVENDER),
                  rx(10.0, 16.5, -45)))
    # --- three sharp spikes leaning forward: stepped square prisms turned
    # 45 degrees (a diamond section), each step narrower, a thin needle tip
    fin = _faces(atlas, BEIGE, 'flat', side=_mix(BEIGE, BRONZE, 0.45), top=_mix(BEIGE, (255, 255, 255), 0.3))
    for z in (2.2, 5.6, 9.0):
        y0 = 13.5
        for (h0, h1, s) in ((0.0, 0.9, 0.85), (0.8, 1.6, 0.55), (1.5, 2.3, 0.28)):
            el = _box([c - s, y0 + h0, z - s], [c + s, y0 + h1, z + s], fin, ry(y0, z, 45))
            e.append(el)
    # --- thin cream trigger loop and the trigger spike
    guard = _faces(atlas, CREAM, 'flat', side=IVORY)
    e.append(_box([c - 0.45, 3.4, 4.2], [c + 0.45, 4.1, 8.4], guard))
    e.append(_box([c - 0.45, 3.4, 4.2], [c + 0.45, 6.8, 4.9], guard))
    e.append(_box([c - 0.3, 4.2, 6.2], [c + 0.3, 6.2, 6.8], _faces(atlas, BRONZE, side=BRONZE_DK), rx(5.2, 6.5, 22.5)))
    # --- grip: long, leaning back, slightly narrower toward the bottom, with
    # a forward toe; bronze edge band at the top
    grip = _faces(atlas, BROWN, 'grip', side=BROWN, top=BROWN_LT, bottom=BROWN)
    e.append(_box([c - 1.35, 2.2, 9.2], [c + 1.35, 7.0, 11.9], grip, rx(2.4, 10.6, -22.5)))
    e.append(_box([c - 1.25, -2.2, 9.3], [c + 1.25, 2.6, 11.9], grip, rx(2.4, 10.6, -22.5)))
    e.append(_box([c - 1.2, -3.6, 9.6], [c + 1.2, -2.2, 12.8], grip, rx(-2.9, 12.6, 22.5)))
    e.append(_box([c - 1.45, 6.6, 8.6], [c + 1.45, 7.3, 11.4], _faces(atlas, BRONZE, side=BRONZE_DK)))
    # --- two round rivets each side (octagons)
    riv = _faces(atlas, IVORY, 'flat', side=IVORY)
    for yy, zz in ((5.2, 9.5), (-0.6, 11.75)):
        e.append(_box([c - 1.6, yy - 0.6, zz - 0.6], [c + 1.6, yy + 0.6, zz + 0.6], riv))
        e.append(_box([c - 1.55, yy - 0.6, zz - 0.6], [c + 1.55, yy + 0.6, zz + 0.6], riv, rx(yy, zz, 45)))
    for el in e:
        for v in el['from'] + el['to']:
            assert -16 <= v <= 32, el
    return e


def _pistol(pack):
    atlas = Atlas('volt_pistol', 128, 16)
    idle = _pistol_elements(atlas, False)
    fire = _pistol_elements(atlas, True)
    ref = atlas.ref()
    # held like a pistol: barrel forward, grip down. Iterated on the rig.
    tp_r = {'rotation': [80, 0, 0], 'translation': [0, 1.0, 1.5], 'scale': [0.5, 0.5, 0.5]}
    tp_l = {'rotation': [80, 0, 0], 'translation': [0, 1.0, 1.5], 'scale': [0.5, 0.5, 0.5]}
    fp_r = {'rotation': [0, 2, 0], 'translation': [1.9, 1.3, -2.6], 'scale': [0.37, 0.37, 0.37]}
    fp_l = {'rotation': [0, 2, 0], 'translation': [1.9, 1.3, -2.6], 'scale': [0.37, 0.37, 0.37]}
    common = {
        'gui': {'rotation': [0, 90, 0], 'translation': [0, 0, 0], 'scale': [0.85, 0.85, 0.85]},
        'ground': {'rotation': [0, 0, 0], 'translation': [0, 2, 0], 'scale': [0.5, 0.5, 0.5]},
        'fixed': {'rotation': [0, 90, 0], 'translation': [0, 0, 0], 'scale': [0.9, 0.9, 0.9]},
    }

    def disp(kick, back, up):
        d = dict(common)
        for key, base in (('thirdperson_righthand', tp_r), ('thirdperson_lefthand', tp_l)):
            r = list(base['rotation'])
            t = list(base['translation'])
            r[0] -= kick * 0.6
            t[2] += back * 0.5
            d[key] = {'rotation': r, 'translation': t, 'scale': base['scale']}
        for key, base in (('firstperson_righthand', fp_r), ('firstperson_lefthand', fp_l)):
            r = list(base['rotation'])
            t = list(base['translation'])
            r[0] -= kick
            t[1] += up
            t[2] += back
            d[key] = {'rotation': r, 'translation': t, 'scale': base['scale']}
        return d
    tex = {'t': ref, 'particle': ref}
    pack.files[f'assets/{NAMESPACE}/models/item/volt/pistol.json'] = json.dumps(
        {'textures': tex, 'elements': idle, 'display': disp(0, 0, 0)}, separators=(',', ':')).encode()
    # the fire state: its own elements (the bright chamber), kicked up and back
    pack.files[f'assets/{NAMESPACE}/models/item/volt/pistol_fire.json'] = json.dumps(
        {'textures': tex, 'elements': fire, 'display': disp(14, 1.6, 0.5)}, separators=(',', ':')).encode()
    pack.files[f'assets/{NAMESPACE}/models/item/volt/pistol_recoil.json'] = json.dumps(
        {'parent': f'{NAMESPACE}:item/volt/pistol', 'display': disp(6, 0.7, 0.2)}, separators=(',', ':')).encode()
    # the recoil as one keyframe per tick (held items can't interpolate, so
    # the curve is sampled densely instead): a sharp kick, then an ease-out
    # return. k1 keeps the bright chamber, k2-k4 the idle one.
    keys = [('pistol_k1', 'pistol_fire', 10.5, 1.25, 0.38), ('pistol_k2', 'pistol', 6.5, 0.8, 0.24),
            ('pistol_k3', 'pistol', 3.2, 0.4, 0.12), ('pistol_k4', 'pistol', 1.0, 0.12, 0.04)]
    for name, parent, kick, back, up in keys:
        pack.files[f'assets/{NAMESPACE}/models/item/volt/{name}.json'] = json.dumps(
            {'parent': f'{NAMESPACE}:item/volt/{parent}', 'display': disp(kick, back, up)}, separators=(',', ':')).encode()
    for name in ('pistol', 'pistol_fire', 'pistol_recoil') + tuple(k[0] for k in keys):
        _definition(pack, f'volt/{name}')
    atlas.add_to(pack)


# ---------------------------------------------------------------------------
#  The Airborne cloud: a small flat-topped cumulus ridden under the feet.
#  Centred on x/z 8, its flat top at y 8 (the display's origin), 1.4 blocks
#  wide, rounded and layered below: a core slab, two crossing slabs that
#  round the outline, a few low puffs on the top edge, and two smaller
#  layers underneath. Soft white top, pale blue-grey sides, a cooler
#  underside; flat colours with one light row (no noise).
# ---------------------------------------------------------------------------

def _cloud_png():
    """The cloud sprite, 128 x 48 texels (1.7 x 0.64 blocks), in a 128 x 128
    texture. A flat-topped platform cloud: a level top edge with softly
    rounded ends, a rounded belly built from overlapping puffs (no
    corners), three clean tones (white top, ivory middle, pale blue-grey
    underside) with a 1-texel lighter rim along the top and a cooler rim
    underneath. Cut-out alpha (0 / 255). No noise."""
    W, H = 128, 128
    px = [(0, 0, 0, 0)] * (W * H)
    # puffs (cx, cy, rx, ry) in texels; the top is clipped flat at y 10
    puffs = [(64, 14, 52, 30), (30, 18, 28, 24), (98, 18, 28, 24), (14, 16, 14, 14), (114, 16, 14, 14),
             (46, 24, 22, 22), (82, 24, 22, 22), (64, 26, 26, 21)]
    TOP = 10

    def inside(x, y):
        if y < TOP:
            return False
        # rounded ends of the flat top
        if y < TOP + 6:
            for ex in (12, 116):
                if (x < 12 and ex == 12) or (x > 116 and ex == 116):
                    if (x - ex) ** 2 + (y - (TOP + 6)) ** 2 > 36:
                        return False
        return any(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 for cx, cy, rx, ry in puffs)

    def put(x, y, c):
        px[y * W + x] = tuple(c) + (255,)
    for y in range(48):
        for x in range(W):
            X, Y = x + 0.5, y + 0.5
            if not inside(X, Y):
                continue
            # tone by depth below the top, bending with the belly
            d = (Y - TOP) / 36
            if d < 0.32:
                col = (253, 254, 255)
            elif d < 0.62:
                col = (242, 246, 251)
            else:
                col = (218, 226, 238)
            if not inside(X, Y - 1):
                col = (255, 255, 255)
            elif not inside(X, Y + 1) or not inside(X - 1, Y) or not inside(X + 1, Y):
                col = (204, 214, 229)
            put(x, y, col)
    # top view (0..64, 48..112) and underside (64..128, 48..112): a rounded
    # puffy outline (a core disc and 8 rim puffs), white with one soft band
    # and a light rim; the underside in pale blue-grey
    rim = [(32 + 20.5 * math.cos(math.radians(a)), 32 + 20.5 * math.sin(math.radians(a)), 10.5 if k % 2 else 11.8)
           for k, a in enumerate(range(0, 360, 45))]
    disc = [(32, 32, 24.0)] + rim

    def tin(x, y):
        return any((x - cx) ** 2 + (y - cy) ** 2 <= r * r for cx, cy, r in disc)
    for y in range(64):
        for x in range(64):
            X, Y = x + 0.5, y + 0.5
            if not tin(X, Y):
                continue
            d = math.hypot(X - 32, Y - 32) / 32
            edge = not all(tin(X + dx, Y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            t = (253, 254, 255) if d < 0.62 else (243, 247, 252)
            u = (220, 228, 239) if d < 0.62 else (208, 217, 231)
            if edge:
                t = (228, 235, 245)
                u = (194, 204, 220)
            put(x, 48 + y, t)
            put(64 + x, 48 + y, u)
    return _png(W, H, px)


def _cloud(pack):
    """The Airborne cloud v3 (2026-12-01): ONE billboarded sprite quad (the
    script sets billboard center), so it always faces the viewer: a clean,
    rounded cloud silhouette from every side, no cubes, facets or corners.
    1.7 blocks wide, 0.6 tall; its flat top is at y 8 (the display origin)."""
    ref = f'{NAMESPACE}:item/volt_cloud'
    h = 13.6
    uv = [0, 0, 16, 6]
    uvm = [16, 0, 0, 6]
    el = [{'from': [8 - h, 8 - 8.0, 8], 'to': [8 + h, 8, 8], 'shade': False, 'light_emission': 15,
           'faces': {'south': {'uv': uv, 'texture': '#t'}, 'north': {'uv': uvm, 'texture': '#t'}}}]
    pack.files[f'assets/{NAMESPACE}/models/item/volt/cloud.json'] = json.dumps(
        {'textures': {'t': ref, 'particle': ref}, 'elements': el}, separators=(',', ':')).encode()
    _definition(pack, 'volt/cloud')
    # the companion top disc (not billboarded): seen from above, e.g. by the
    # rider looking down, it is the cloud's rounded top; from the side it is
    # edge-on and the sprite above takes over
    k = 12.4
    top = {'from': [8 - k, 8, 8 - k], 'to': [8 + k, 8, 8 + k], 'shade': False, 'light_emission': 15,
           'faces': {'up': {'uv': [0, 6, 8, 14], 'texture': '#t'}, 'down': {'uv': [8, 6, 16, 14], 'texture': '#t'}}}
    pack.files[f'assets/{NAMESPACE}/models/item/volt/cloud_top.json'] = json.dumps(
        {'textures': {'t': ref, 'particle': ref}, 'elements': [top]}, separators=(',', ':')).encode()
    _definition(pack, 'volt/cloud_top')
    pack.files[f'assets/{NAMESPACE}/textures/item/volt_cloud.png'] = _cloud_png()

def _definition(pack, item_id):
    pack.files[f'assets/{NAMESPACE}/items/{item_id}.json'] = json.dumps({
        'model': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/{item_id}'},
        'hand_animation_on_swap': False}).encode()
    pack.models.append(f'{NAMESPACE}:{item_id}')


# ---------------------------------------------------------------------------
#  The thunderbolt: the classic lightning symbol, rasterised into cells and
#  built as merged row runs whose thickness steps up from the outline to the
#  centre (bevelled facets, one cohesive piece). Length 24 units = 1.5 blocks
#  along +z (tip forward), width about 0.55 block along y, thin along x.
# ---------------------------------------------------------------------------

# (across, along): along 0 = the wide upper end, 24 = the tip
BOLT = [(-0.8, 0.0), (4.4, 0.0), (1.8, 7.5), (4.6, 7.5), (0.6, 15.0), (3.0, 15.0), (-2.6, 24.0),
        (-1.0, 16.6), (-3.4, 16.6), (-0.4, 9.2), (-3.0, 9.2)]


def _inside(pts, x, y):
    c = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def _bolt_elements(atlas):
    cell = 0.5
    cols = int(10.0 / cell) + 1
    rows = int(24.0 / cell)
    x0 = -5.0
    cells = set()
    for r in range(rows):
        for q in range(cols):
            if _inside(BOLT, x0 + (q + 0.5) * cell, (r + 0.5) * cell):
                cells.add((q, r))
    # distance from the outline (4-connected), as in the Starlit star
    lvl, frontier, k = {}, [c for c in cells if any((c[0] + dx, c[1] + dy) not in cells
                                                     for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))], 0
    while frontier:
        nxt = []
        for c in frontier:
            lvl.setdefault(c, k)
        for c in frontier:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                d = (c[0] + dx, c[1] + dy)
                if d in cells and d not in lvl and d not in nxt:
                    nxt.append(d)
        frontier, k = nxt, k + 1
    top = 3
    looks = [CYAN, PALE, WHITE, WHITE]
    e = []
    cx, cy, cz = 8.0, 8.0, 8.0
    for r in range(rows):
        q = 0
        while q < cols:
            if (q, r) not in cells:
                q += 1
                continue
            start, L = q, min(lvl[(q, r)], top)
            while q < cols and (q, r) in cells and min(lvl[(q, r)], top) == L:
                q += 1
            hx = 0.55 + 0.42 * L
            face = looks[L]
            wall = BLUE if L == 0 else _mix(CYAN, BLUE, 0.35)
            f = atlas.uv(face, 'bolt')
            w = atlas.uv(wall, 'bolt')
            # across -> y, along -> z (tip at +z)
            y1, y2 = cy + x0 + start * cell, cy + x0 + q * cell
            z1, z2 = cz - 12 + r * cell, cz - 12 + (r + 1) * cell
            e.append(_box([cx - hx, y1, z1], [cx + hx, y2, z2],
                          {'east': f, 'west': f, 'up': w, 'down': w, 'north': w, 'south': w}))
    return e


def _bolt(pack):
    atlas = Atlas('volt_bolt', 64)
    el = _bolt_elements(atlas)
    ref = atlas.ref()
    tex = {'t': ref, 'particle': ref}
    pack.files[f'assets/{NAMESPACE}/models/item/volt/bolt.json'] = json.dumps(
        {'textures': tex, 'elements': el}, separators=(',', ':')).encode()
    _definition(pack, 'volt/bolt')

    # held: tip forward and down, beside the hand (iterated on the rig)
    def held(s):
        return {
            'thirdperson_righthand': {'rotation': [60, 0, 0], 'translation': [0, 4.0, 1.0], 'scale': [0.75 * s] * 3},
            'thirdperson_lefthand': {'rotation': [60, 0, 0], 'translation': [0, 4.0, 1.0], 'scale': [0.75 * s] * 3},
            'firstperson_righthand': {'rotation': [20, -10, 10], 'translation': [1.0, 4.0, -2.0], 'scale': [0.6 * s] * 3},
            'firstperson_lefthand': {'rotation': [20, 10, -10], 'translation': [1.0, 4.0, -2.0], 'scale': [0.6 * s] * 3},
            'gui': {'rotation': [0, 90, -35], 'translation': [0, 0, 0], 'scale': [0.62 * s] * 3},
            'ground': {'rotation': [0, 0, 0], 'translation': [0, 2, 0], 'scale': [0.4 * s] * 3},
            'fixed': {'rotation': [0, 90, -35], 'translation': [0, 0, 0], 'scale': [0.62 * s] * 3},
        }
    for name, s in (('bolt_held', 1.0), ('bolt_form2', 0.66), ('bolt_form1', 0.33), ('bolt_spent', 0.0)):
        pack.files[f'assets/{NAMESPACE}/models/item/volt/{name}.json'] = json.dumps(
            {'parent': f'{NAMESPACE}:item/volt/bolt', 'display': held(max(s, 0.001))}, separators=(',', ':')).encode()
        _definition(pack, f'volt/{name}')
    atlas.add_to(pack)


def build(pack):
    _pistol(pack)
    _bolt(pack)
    _cloud(pack)
