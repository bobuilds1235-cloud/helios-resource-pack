"""Shadow Grasp v4 ground shadow: flat textured surfaces for item displays.

  helios:void/trail_0..2  (v4/v5, NO LONGER BUILT; superseded by lobe_*) one trail SEGMENT (1 x 1 block at scale 1, length
                          along model +z). Near-black core, a soft dark-purple
                          edge band, jagged pixel edges whose profile is
                          periodic in length (segments join seamlessly), a few
                          detached patches, and deep-violet streaks that flow
                          toward -z (the anchor) through 8 animation frames.
  helios:void/pool        the small stationary mark at the anchor
  helios:void/blob        a round jagged shadow (under the captive, under the
                          flying hand, the slam's spreading shadow)

The quads lie in the model's horizontal mid-plane (y = 8), so an item
display's origin is ON the surface. Alpha is 0 or 255 only (cutout).
"""
import json, math

NS = 'helios'
W = 32                       # texture size (px)
FR = 8                       # trail animation frames

CORE = (9, 7, 14, 255)
CORE2 = (14, 10, 22, 255)
EDGE = (24, 15, 38, 255)
EDGE2 = (34, 20, 54, 255)
STREAK = (52, 26, 92, 255)
STREAK2 = (72, 36, 124, 255)
RIM = (62, 32, 108, 255)
CLEAR = (0, 0, 0, 0)


def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def trail(variant):
    """W x (W * FR) animated strip; row v = position along the length."""
    ph = [0.0, 2.1, 4.2][variant]
    frames = []
    for f in range(FR):
        img = [CLEAR] * (W * W)
        for v in range(W):
            t = v / W
            # half-width in px, periodic in t (joins the next segment)
            # a gentle swell (periodic, so segments join) and a jagged,
            # non-repeating pixel edge, different on each side
            half = 11.5 + 0.8 * math.sin(2 * math.pi * t + ph)
            # the edge steps every 3 rows (pixel-art jags, not a comb)
            blk = v // 3
            jl = ((blk * 7 + variant * 5) * 2654435761 >> 7) % 5 - 2
            jr = ((blk * 11 + variant * 3) * 2246822519 >> 9) % 5 - 2
            if v in (0, W - 1):
                jl = jr = 0
            left, right = 16 - half - jl * 0.8, 16 + half + jr * 0.8
            for u in range(W):
                c = u + 0.5
                if left <= c <= right:
                    dist = min(c - left, right - c)
                    if dist < 1.6:
                        col = EDGE2 if (u + v) % 5 == 0 else EDGE
                    elif dist < 3.2:
                        col = CORE2
                    else:
                        col = CORE
                    img[v * W + u] = col
            # detached patches just outside the edges (stable, few)
            for (pu, pv, sz) in ((2, 5, 2), (29, 12, 1), (3, 21, 1), (28, 27, 2), (1, 15, 1), (30, 2, 1)):
                if pv <= (v + 3 * variant) % W < pv + sz:
                    for du in range(sz):
                        uu = (pu + du + variant * 2) % W
                        if img[v * W + uu] == CLEAR:
                            img[v * W + uu] = EDGE
        # streaks flowing toward v = 0 (model -z, the anchor end)
        for (su, length, col) in ((12, 5, STREAK), (19, 4, STREAK), (15, 3, STREAK2)):
            head = (W - 1 - (f * W // FR) - su * 3) % W
            for k in range(length):
                vv = (head + k) % W
                if img[vv * W + su][3] and img[vv * W + su] != EDGE:
                    img[vv * W + su] = col
        frames.append(img)
    return [p for fr in frames for p in fr]


def round_shadow(rim, seed):
    """A round jagged shadow, near-black, optional thin violet rim."""
    img = [CLEAR] * (W * W)
    for y in range(W):
        for x in range(W):
            dx, dy = x + 0.5 - 16, y + 0.5 - 16
            a = math.atan2(dy, dx)
            r = math.hypot(dx, dy)
            R = 12.6 + 1.3 * math.sin(5 * a + seed) + 0.8 * math.sin(9 * a + seed * 2)
            if r <= R:
                if rim and R - r < 1.0:
                    img[y * W + x] = RIM
                elif R - r < 2.2:
                    img[y * W + x] = EDGE
                elif r < 5:
                    img[y * W + x] = CORE
                else:
                    img[y * W + x] = CORE2 if (x * 7 + y * 3) % 11 == 0 else CORE
    # a few detached specks
    for (x, y) in ((2, 15), (29, 9), (25, 29), (6, 4)):
        img[y * W + x] = EDGE
    return img


def _flat(tex):
    face = {'uv': [0, 0, 16, 16], 'texture': '#t'}
    return {'textures': {'t': f'{NS}:item/{tex}', 'particle': f'{NS}:item/{tex}'},
            'elements': [{'from': [0, 8, 0], 'to': [16, 8.02, 16], 'faces': {'up': face, 'down': face}}]}


def make(pack):
    # (the v4/v5 trail_0..2 segments were replaced by the v6 lobes)
    for name, rim, seed in (('pool', True, 1.3), ('blob', False, 2.7)):
        tex = f'void_{name}'
        pack.files[f'assets/{NS}/textures/item/{tex}.png'] = _png(W, W, round_shadow(rim, seed))
        pack.files[f'assets/{NS}/models/item/void/{name}.json'] = json.dumps(_flat(tex)).encode()
        pack.files[f'assets/{NS}/items/void/{name}.json'] = json.dumps({'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/{name}'}}).encode()
    make_v5(pack)
    make_v6(pack)


# ---------------------------------------------------------------- v5 ----
# helios:void/splat_0..2  broad irregular shadow shapes (racing wave under
#                         the flying hand, the eruption's spreading darkness).
#                         Elongated along +z, jagged pixel edges, deep-violet
#                         veins flowing toward -z (8 frames).
# helios:void/rise_0..1   a short living-shadow formation for the eruption:
#                         a stepped blade that rises and curls outward (+z),
#                         near-black with a violet rim on its leading edge.
SPLAT_SEEDS = [(0.0, 3.1), (1.7, 5.3), (3.9, 2.2)]


def splat(variant):
    s1, s2 = SPLAT_SEEDS[variant]
    # a few overlapping lobes (one shape that looks like several flowing
    # into one another)
    lobes = [(16, 13 + variant, 10.5, 11.5), (16 + 4 * math.sin(s1), 21, 7.5, 8.0),
             (16 - 4 * math.sin(s2), 7 + variant, 6.5, 6.0), (16 + 6 * math.cos(s1 + s2), 16, 5.0, 7.0)]
    frames = []
    for f in range(FR):
        img = [CLEAR] * (W * W)
        for y in range(W):
            for x in range(W):
                best = 9.0
                for (cx, cy, rx, ry) in lobes:
                    dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                    a = math.atan2(dy, dx)
                    rr = math.hypot(dx, dy) / (1 + 0.12 * math.sin(5 * a + s1 + 3 * variant) + 0.07 * math.sin(11 * a + s2))
                    best = min(best, rr)
                # jag the edge in 2 px steps
                jag = (((x // 2) * 7 + (y // 2) * 13 + variant * 5) * 2654435761 >> 8) % 7 / 40.0
                if best <= 1.0 - jag:
                    edge = 1.0 - jag - best
                    if edge < 0.10:
                        col = EDGE2 if (x + y) % 4 == 0 else EDGE
                    elif edge < 0.22:
                        col = CORE2
                    else:
                        col = CORE
                    img[y * W + x] = col
        # veins flowing toward y = 0 (model -z, behind the hand)
        for (su, length, col) in ((13, 5, STREAK), (18, 4, STREAK), (16, 3, STREAK2), (10, 3, STREAK)):
            head = (W - 1 - (f * W // FR) - su * 5 - variant * 4) % W
            for k in range(length):
                vv = (head + k) % W
                p = img[vv * W + su]
                if p[3] and p in (CORE, CORE2):
                    img[vv * W + su] = col
        # specks thrown off the edge
        for (px, py) in ((3 + variant, 9), (28, 18 - variant), (6, 27), (25 + variant, 4)):
            if img[py * W + px] == CLEAR:
                img[py * W + px] = EDGE
        frames.append(img)
    return [p for fr in frames for p in fr]


RISE_TEX = 16
RCOL = {'core': (8, 6, 14, 255), 'side': (16, 10, 25, 255), 'edge': (28, 16, 45, 255),
        'rim': (48, 23, 76, 255), 'hot': (81, 38, 138, 255)}
RSW = {'core': (0, 0), 'side': (4, 0), 'edge': (8, 0), 'rim': (12, 0), 'hot': (0, 4), 'spec': (4, 4)}


def rise_texture():
    img = [RCOL['core']] * (RISE_TEX * RISE_TEX)
    for name, (u, v) in RSW.items():
        for y in range(4):
            for x in range(4):
                if name == 'spec':
                    c = RCOL['side'] if (x + y) % 3 else RCOL['edge']
                else:
                    c = RCOL[name]
                    # a single darker pixel row keeps flat swatches from
                    # reading as plastic
                    if name in ('side', 'edge') and y == 3:
                        c = RCOL['core']
                img[(v + y) * RISE_TEX + u + x] = c
    return img


def _face(sw):
    u, v = RSW[sw]
    return {'uv': [u + 0.5, v + 0.5, u + 3.5, v + 3.5], 'texture': '#t'}


def rise_model(variant):
    # (x0, y0, z0, x1, y1, z1) stacked, each shifted forward (+z): it rises
    # from the ground and curls outward
    if variant == 0:
        segs = [(4.5, 8, 4.5, 11.5, 13, 11.5), (5.2, 13, 5.8, 10.8, 17, 12.6), (5.9, 17, 7.6, 10.1, 20.5, 13.8),
                (6.6, 20.5, 9.6, 9.4, 23, 14.8), (7.2, 23, 11.8, 8.8, 24.4, 16.4)]
    else:
        segs = [(5.0, 8, 5.0, 11.0, 14, 11.0), (5.6, 14, 6.2, 10.4, 19, 11.8), (6.3, 19, 7.8, 9.7, 23, 12.8),
                (6.9, 23, 9.6, 9.1, 26, 13.6), (7.4, 26, 11.4, 8.6, 27.6, 15.0)]
    els = []
    n = len(segs)
    for i, (x0, y0, z0, x1, y1, z1) in enumerate(segs):
        top = i >= n - 2
        faces = {'north': _face('core'), 'east': _face('side'), 'west': _face('side'),
                 'south': _face('rim' if i >= 1 else 'edge'),
                 'up': _face('hot' if i == n - 1 else ('rim' if top else 'edge')), 'down': _face('core')}
        els.append({'from': [x0, y0, z0], 'to': [x1, y1, z1], 'faces': faces})
    # two short side flames at the base (the formation is not a lone spike)
    els.append({'from': [2.5, 8, 6.5], 'to': [5.0, 11.5, 9.5], 'rotation': {'angle': 22.5, 'axis': 'z', 'origin': [5, 8, 8]},
                'faces': {k: _face('side' if k in ('east', 'west') else ('edge' if k == 'up' else 'core')) for k in ('north', 'south', 'east', 'west', 'up', 'down')}})
    els.append({'from': [11.0, 8, 6.5], 'to': [13.5, 10.5, 9.5], 'rotation': {'angle': -22.5, 'axis': 'z', 'origin': [11, 8, 8]},
                'faces': {k: _face('side' if k in ('east', 'west') else ('edge' if k == 'up' else 'core')) for k in ('north', 'south', 'east', 'west', 'up', 'down')}})
    return {'textures': {'t': f'{NS}:item/void_rise', 'particle': f'{NS}:item/void_rise'}, 'elements': els}


def make_v5(pack):
    for v in range(3):
        name = f'void_splat_{v}'
        pack.files[f'assets/{NS}/textures/item/{name}.png'] = _png(W, W * FR, splat(v))
        pack.files[f'assets/{NS}/textures/item/{name}.png.mcmeta'] = json.dumps({'animation': {'frametime': 2, 'interpolate': False}}).encode()
        pack.files[f'assets/{NS}/models/item/void/splat_{v}.json'] = json.dumps(_flat(name)).encode()
        pack.files[f'assets/{NS}/items/void/splat_{v}.json'] = json.dumps({'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/splat_{v}'}}).encode()
    pack.files[f'assets/{NS}/textures/item/void_rise.png'] = _png(RISE_TEX, RISE_TEX, rise_texture())
    for v in range(2):
        pack.files[f'assets/{NS}/models/item/void/rise_{v}.json'] = json.dumps(rise_model(v)).encode()
        pack.files[f'assets/{NS}/items/void/rise_{v}.json'] = json.dumps({'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/rise_{v}'}}).encode()

# ---------------------------------------------------------------- v6 ----
# helios:void/lobe_0..2   a trail segment shaped as a tapered lobe (pointed
#                         soft ends), laid with heavy overlap so neighbours
#                         merge into one continuous flowing outline; jagged
#                         pixel edges; deep-violet veins flowing toward -z
# helios:void/lober_0..2  the same lobes with the flow reversed (toward +z)
# helios:void/ring        a flat violet shock ring (clean edge) for the
#                         capture and the eruption's secondary wave
LFR = 16                                     # animation frames (1 tick each)


def lobe(variant, reverse):
    ph = [0.0, 2.3, 4.1][variant]
    frames = []
    for f in range(LFR):
        img = [CLEAR] * (W * W)
        for v in range(W):
            t = (v + 0.5) / W
            env = math.sin(math.pi * t) ** 0.55             # pointed soft ends
            half = (6.0 + 9.5 * env) * (1 + 0.07 * math.sin(2 * math.pi * t * 1.5 + ph))
            blk = v // 2
            jl = ((blk * 7 + variant * 5) * 2654435761 >> 7) % 5 - 2
            jr = ((blk * 11 + variant * 3) * 2246822519 >> 9) % 5 - 2
            left, right = 16 - half - jl * 0.7, 16 + half + jr * 0.7
            for u in range(W):
                c = u + 0.5
                if left <= c <= right:
                    dist = min(c - left, right - c)
                    if dist < 1.4:
                        col = EDGE2 if (u * 3 + v) % 7 == 0 else EDGE
                    elif dist < 3.0:
                        col = CORE2
                    else:
                        col = CORE
                    img[v * W + u] = col
        # broad veins drifting through the darkness (one direction)
        for (su, length, col, sp) in ((11, 7, STREAK, 1), (16, 5, STREAK2, 2), (20, 6, STREAK, 1), (14, 3, STREAK, 2)):
            step = (f * W * sp) // LFR
            head = ((W - 1 - step - su * 3 - variant * 5) % W) if not reverse else ((step + su * 3 + variant * 5) % W)
            for k in range(length):
                vv = (head + k) % W if not reverse else (head - k) % W
                p = img[vv * W + su]
                if p in (CORE, CORE2):
                    img[vv * W + su] = col
        frames.append(img)
    return [p for fr in frames for p in fr]


def ring_texture():
    S = 64
    img = [CLEAR] * (S * S)
    for y in range(S):
        for x in range(S):
            dx, dy = x + 0.5 - 32, y + 0.5 - 32
            r = math.hypot(dx, dy)
            a = math.atan2(dy, dx)
            jag = 0.9 * math.sin(7 * a) + 0.6 * math.sin(13 * a + 1.3)
            if 27.0 + jag * 0.5 <= r <= 31.0:
                img[y * S + x] = (120, 59, 191, 255) if r < 29.6 else (81, 38, 138, 255)
            elif 25.2 + jag <= r < 27.0 + jag * 0.5:
                img[y * S + x] = (48, 23, 76, 255) if (x + y) % 3 else (28, 16, 45, 255)
    return S, img


def make_v6(pack):
    for v in range(3):
        for rev, nm in ((False, 'lobe'), (True, 'lober')):
            name = f'void_{nm}_{v}'
            pack.files[f'assets/{NS}/textures/item/{name}.png'] = _png(W, W * LFR, lobe(v, rev))
            pack.files[f'assets/{NS}/textures/item/{name}.png.mcmeta'] = json.dumps({'animation': {'frametime': 1, 'interpolate': False}}).encode()
            pack.files[f'assets/{NS}/models/item/void/{nm}_{v}.json'] = json.dumps(_flat(name)).encode()
            pack.files[f'assets/{NS}/items/void/{nm}_{v}.json'] = json.dumps({'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/{nm}_{v}'}}).encode()
    S, img = ring_texture()
    pack.files[f'assets/{NS}/textures/item/void_ring.png'] = _png(S, S, img)
    pack.files[f'assets/{NS}/models/item/void/ring.json'] = json.dumps(_flat('void_ring')).encode()
    pack.files[f'assets/{NS}/items/void/ring.json'] = json.dumps({'model': {'type': 'minecraft:model', 'model': f'{NS}:item/void/ring'}}).encode()

if __name__ == '__main__':
    import sys
    from PIL import Image
    out = Image.new('RGBA', (W * 6 + 50, W * 3 + 20), (90, 130, 70, 255))
    for v in range(3):
        im = Image.new('RGBA', (W, W * FR)); im.putdata(trail(v))
        out.alpha_composite(im.crop((0, 0, W, W)).resize((W * 2, W * 2), Image.NEAREST), (10 + v * (W * 2 + 6), 10))
    for i, (rim, seed) in enumerate(((True, 1.3), (False, 2.7))):
        im = Image.new('RGBA', (W, W)); im.putdata(round_shadow(rim, seed))
        out.alpha_composite(im.resize((W * 2, W * 2), Image.NEAREST), (10 + (3 + i) * (W * 2 + 6), 10))
    out.resize((out.size[0] * 2, out.size[1] * 2), Image.NEAREST).save(sys.argv[1])
