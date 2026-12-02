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
    c = 8.0
    e = []
    rx = lambda oy, oz, a: {'origin': [c, oy, oz], 'axis': 'x', 'angle': a}
    rz = lambda oy, oz, a: {'origin': [c, oy, oz], 'axis': 'z', 'angle': a}
    # chamber: sides carry the mint->cyan gradient (west uv reversed so both
    # sides run rear -> front), the muzzle face is full cyan plasma
    g = atlas.uv(CYAN, 'plasma_g', bright)
    gw = [g[2], g[1], g[0], g[3]]
    p = atlas.uv(CYAN, 'plasma', bright)
    e.append(_box([c - 2.8, 6.6, -1.0], [c + 2.8, 13.3, 7.6],
                  {'east': g, 'west': gw, 'north': p, 'south': p, 'up': p, 'down': p}))
    # a slanted lower front (the reference's cut corner): a plasma wedge
    e.append(_box([c - 2.75, 6.1, -0.4], [c + 2.75, 7.7, 3.8],
                  {'east': g, 'west': gw, 'north': p, 'south': p, 'up': p, 'down': p}, rx(6.9, 1.7, 22.5)))
    # cream top slab over the whole length, and the collar round the chamber's back
    slab = _faces(atlas, IVORY, 'trim', side=CREAM, top=IVORY)
    e.append(_box([c - 2.3, 13.2, -1.2], [c + 2.3, 14.5, 12.6], slab))
    col = _faces(atlas, CREAM, 'trim', side=IVORY)
    e.append(_box([c - 2.95, 6.4, 7.4], [c + 2.95, 13.6, 9.0], col))
    # body behind the collar, lavender-grey underside
    body = _faces(atlas, CREAM, 'trim', side=CREAM, bottom=LAVENDER)
    e.append(_box([c - 2.1, 7.6, 8.8], [c + 2.1, 13.3, 12.6], body))
    e.append(_box([c - 1.9, 6.9, 9.0], [c + 1.9, 7.7, 12.6], _faces(atlas, LAVENDER, side=LAVENDER)))
    # the tail: sweeps back, then curls up into a hook
    tail = _faces(atlas, CREAM, 'trim', side=IVORY, bottom=LAVENDER)
    e.append(_box([c - 1.8, 10.0, 12.0], [c + 1.8, 13.2, 15.6], tail, rx(11.6, 12.2, 22.5)))
    e.append(_box([c - 1.35, 9.4, 15.0], [c + 1.35, 11.8, 18.0], tail))
    e.append(_box([c - 0.9, 10.2, 17.4], [c + 0.9, 11.6, 20.2], _faces(atlas, IVORY, 'flat', side=CREAM, bottom=LAVENDER),
                  rx(10.9, 17.6, -45)))
    # three pointed fins along the top (two crossed 45-degree boxes = a spike)
    fin = _faces(atlas, BEIGE, 'flat', side=_mix(BEIGE, BRONZE, 0.45), top=BEIGE)
    for z, s in ((1.8, 1.0), (5.8, 1.05), (9.8, 1.1)):
        y = 14.5
        e.append(_box([c - 0.55, y - s, z - s], [c + 0.55, y + s, z + s], fin, rx(y, z, 45)))
        e.append(_box([c - s * 0.75, y - s * 0.75, z - 0.5], [c + s * 0.75, y + s * 0.75, z + 0.5], fin, rz(y, z, 45)))
    # trigger guard (cream) with the trigger spike (bronze)
    guard = _faces(atlas, CREAM, 'flat', side=IVORY)
    e.append(_box([c - 0.7, 4.4, 5.8], [c + 0.7, 5.3, 9.6], guard))
    e.append(_box([c - 0.7, 4.4, 5.8], [c + 0.7, 7.2, 6.7], guard))
    e.append(_box([c - 0.35, 5.3, 7.4], [c + 0.35, 7.0, 8.0], _faces(atlas, BRONZE, side=BRONZE_DK), rx(6.1, 7.7, 22.5)))
    # grip: two brown segments leaning back, a forward hook at the bottom
    grip = _faces(atlas, BROWN, 'grip', side=BROWN, top=BROWN_LT, bottom=BROWN)
    e.append(_box([c - 1.6, 2.6, 9.2], [c + 1.6, 8.0, 12.8], grip, rx(5.3, 11.0, -22.5)))
    e.append(_box([c - 1.55, -1.8, 10.0], [c + 1.55, 3.4, 13.3], grip, rx(0.8, 11.6, -22.5)))
    e.append(_box([c - 1.5, -2.9, 8.6], [c + 1.5, -1.3, 12.0], grip, rx(-2.1, 10.3, 22.5)))
    # two round cream rivets on each side (octagons: two boxes 0 / 45 about x)
    riv = _faces(atlas, IVORY, 'flat', side=IVORY)
    for ry, rzz in ((6.0, 10.4), (0.4, 12.0)):
        e.append(_box([c - 1.85, ry - 0.7, rzz - 0.7], [c + 1.85, ry + 0.7, rzz + 0.7], riv))
        e.append(_box([c - 1.8, ry - 0.7, rzz - 0.7], [c + 1.8, ry + 0.7, rzz + 0.7], riv, rx(ry, rzz, 45)))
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
    fp_r = {'rotation': [0, 6, 0], 'translation': [1.4, 2.2, -3.0], 'scale': [0.42, 0.42, 0.42]}
    fp_l = {'rotation': [0, 6, 0], 'translation': [1.4, 2.2, -3.0], 'scale': [0.42, 0.42, 0.42]}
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

def _cloud(pack):
    atlas = Atlas('volt_cloud', 64)
    top = (250, 252, 255)
    side = (232, 240, 250)
    under = (204, 214, 230)
    puff = _faces(atlas, side, top=top, bottom=under)
    boxes = [
        ([-0.5, 4.6, 0.5], [16.5, 8.0, 15.5]),
        ([-3.0, 5.0, 3.0], [19.0, 7.8, 13.0]),
        ([2.0, 5.0, -2.5], [14.0, 7.8, 18.5]),
        ([-1.5, 6.6, 3.0], [5.5, 8.6, 10.5]),
        ([10.5, 6.6, 6.5], [17.0, 8.5, 14.5]),
        ([4.0, 6.5, -1.5], [11.0, 8.45, 5.0]),
        ([6.0, 6.6, 11.5], [13.0, 8.55, 17.5]),
        ([-1.0, 3.4, 3.5], [6.5, 5.2, 12.5]),
        ([9.5, 3.4, 3.5], [17.0, 5.2, 12.5]),
        ([1.5, 2.6, 1.5], [14.5, 4.8, 14.5]),
        ([4.0, 1.4, 4.0], [12.0, 2.8, 12.0]),
    ]
    el = [_box(a, b, puff) for a, b in boxes]
    # six rounded lobes round the rim (each a box turned 45 degrees about y),
    # so the outline bulges like a cumulus instead of a stepped disc
    for k, (r, h) in enumerate([(8.6, 2.9), (9.2, 2.5), (8.4, 3.1), (9.0, 2.6), (8.7, 2.8), (9.3, 2.4)]):
        a = math.radians(30 + 60 * k)
        cx, cz = 8 + r * math.cos(a), 8 + r * math.sin(a)
        s = 3.2 if k % 2 == 0 else 2.7
        el.append(_box([cx - s, 7.7 - h, cz - s], [cx + s, 7.7, cz + s], puff,
                       {'origin': [cx, 6, cz], 'axis': 'y', 'angle': 45}))
    # a few soft bumps on the top, kept low so it stays flat to stand on
    for cx, cz, s in ((3.5, 6.0, 2.2), (12.5, 10.5, 2.0), (8.5, 1.5, 1.8)):
        el.append(_box([cx - s, 7.6, cz - s], [cx + s, 8.7, cz + s], puff,
                       {'origin': [cx, 8, cz], 'axis': 'y', 'angle': 45}))
    ref = atlas.ref()
    pack.files[f'assets/{NAMESPACE}/models/item/volt/cloud.json'] = json.dumps(
        {'textures': {'t': ref, 'particle': ref}, 'elements': el}, separators=(',', ':')).encode()
    _definition(pack, 'volt/cloud')
    atlas.add_to(pack)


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
BOLT = [(-0.4, 0.0), (4.0, 0.0), (1.1, 9.6), (3.6, 9.6), (-2.5, 24.0), (-1.1, 13.6), (-4.0, 13.6)]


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
    cell = 0.6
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
    looks = [BLUE, CYAN, PALE, WHITE]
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
            wall = _mix(looks[max(0, L - 1)], DEEP, 0.35)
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
