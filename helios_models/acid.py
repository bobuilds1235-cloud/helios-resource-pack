"""Acid / Acid Pools: the toxic goo puddle and the flying goo glob.

Puddle (helios:acid/puddle_a, puddle_b): a low, spread-out pool of thick
toxic goo, at full size 3 blocks across (48 units, the model's whole
-16..32 range); the server scales it to the ability's radius.

- Outline: an irregular organic shape (a wobbling radius, bulging lobes,
  two bays and a few separate droplets), drawn at texture resolution with
  an alpha cut-out on a flat sheet, so the edge is smooth pixel art.
- Body: three raised terraces built from cell columns (48 x 48 cells, one
  unit each): a wet rim sheet, a thick body, a raised inner pool and
  bulging core blobs. Each terrace has its own lobed outline, so the
  surface reads as layered goo, not as concentric rings.
- Top texture (192 x 192, 4 texels per cell, 8 animated frames): one flat
  colour per terrace (dark rim -> toxic green -> bright lime), a light lip
  where a terrace rises toward the game light (north-west) and a dark edge
  on the far side, glossy specular streaks with white glints sweeping
  along them, bubbles that swell and pop, small ripple rings and darker
  swirls. Clean pixel art: no noise, no gradients.
- Sides: darker swatches per terrace, so the goo has visible thickness at
  low viewing angles.

Glob (helios:acid/glob): a lumpy ball of goo with a drip and a highlight,
about 0.45 blocks at scale 1, flown by the server from the caster to the
landing point.
"""
import json, math, random
from .common import NAMESPACE, Atlas

T = 192            # top texture size (texels)
G = 48             # geometry cells (one model unit each)
K = T // G         # texels per cell
FRAMES = 8

OUT = (12, 54, 8)
DEEP = (38, 138, 16)
BODY = (84, 212, 22)
BRIGHT = (128, 240, 36)
LIME = (182, 255, 60)
GLINT = (228, 255, 168)
WHITE = (250, 255, 236)
SWIRL = (58, 170, 18)
LEVEL_COL = [DEEP, BODY, BRIGHT, LIME]
# heights in model units (the server scales the model ~3.5x: 0.07 / 0.12 / 0.19 blocks)
LEVEL_H = [0.06, 0.32, 0.55, 0.85]
SIDE_COL = [OUT, (28, 104, 16), (48, 160, 24), (80, 196, 34)]


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _png(w, h, px):
    import struct, zlib
    raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


class Shape:
    """The puddle's outline and terraces in normalised coordinates
    (x, z in -1..1, 1 = the model's half width)."""

    def __init__(self, seed):
        r = random.Random(seed)
        self.ph = [r.uniform(0, 2 * math.pi) for _ in range(9)]
        self.lobes = []
        a0 = r.uniform(0, 2 * math.pi)
        for i in range(5):
            a = a0 + i * 2 * math.pi / 5 + r.uniform(-0.35, 0.35)
            rad = r.uniform(0.12, 0.155)
            self.lobes.append((math.cos(a) * (0.97 - rad), math.sin(a) * (0.97 - rad), rad))
        self.bays = []
        for i in range(2):
            a = a0 + (i * 2 + 1) * math.pi / 5 + r.uniform(-0.2, 0.2) + (0.5 if i else 0)
            self.bays.append((math.cos(a) * 1.0, math.sin(a) * 1.0, r.uniform(0.12, 0.16)))
        self.drops = []
        for (bx, bz, br) in self.bays:
            ba = math.atan2(bz, bx)
            for k in (-1, 1):
                a = ba + k * r.uniform(0.07, 0.12)
                rr = r.uniform(0.93, 0.965)
                self.drops.append((math.cos(a) * rr, math.sin(a) * rr, r.uniform(0.022, 0.032)))
        # a few splash droplets elsewhere round the edge (kept only where they
        # land outside the body, see inside())
        for i in range(5):
            a = r.uniform(0, 2 * math.pi)
            self.drops.append((math.cos(a) * 0.965, math.sin(a) * 0.965, r.uniform(0.018, 0.026)))
        # terrace 2 (raised pool) and the core blobs
        self.ph2 = [r.uniform(0, 2 * math.pi) for _ in range(3)]
        self.cores = []
        for i in range(3):
            a = a0 + r.uniform(0, 2 * math.pi)
            d = r.uniform(0.12, 0.42)
            self.cores.append((math.cos(a) * d, math.sin(a) * d, r.uniform(0.17, 0.26)))
        self.bubbles = [(r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), r.randrange(FRAMES)) for _ in range(7)]
        self.ripples = [(r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.randrange(FRAMES)) for _ in range(3)]
        self.swirls = [(r.uniform(-0.55, 0.55), r.uniform(-0.55, 0.55), r.uniform(0.1, 0.18), r.uniform(0, 2 * math.pi))
                       for _ in range(4)]

    def rho(self, a):
        p = self.ph
        return min(0.975, 0.885 + 0.04 * math.sin(3 * a + p[0]) + 0.03 * math.sin(5 * a + p[1])
                   + 0.015 * math.sin(9 * a + p[2]))

    def inside(self, x, z):
        for bx, bz, br in self.bays:
            if (x - bx) ** 2 + (z - bz) ** 2 < br * br:
                return any((x - dx) ** 2 + (z - dz) ** 2 < dr * dr for dx, dz, dr in self.drops)
        r = math.hypot(x, z)
        if r < self.rho(math.atan2(z, x)):
            return True
        if any((x - lx) ** 2 + (z - lz) ** 2 < lr * lr for lx, lz, lr in self.lobes):
            return True
        return any((x - dx) ** 2 + (z - dz) ** 2 < dr * dr for dx, dz, dr in self.drops)

    def pool(self, x, z):
        """The raised inner pool (terrace 2)."""
        a, p = math.atan2(z, x), self.ph2
        rr = 0.6 + 0.07 * math.sin(2 * a + p[0]) + 0.05 * math.sin(4 * a + p[1]) + 0.03 * math.sin(7 * a + p[2])
        return math.hypot(x, z) < rr

    def core(self, x, z):
        for i, (cx, cz, cr) in enumerate(self.cores):
            a = math.atan2(z - cz, x - cx)
            rr = cr * (1 + 0.12 * math.sin(3 * a + self.ph[3 + i]) + 0.06 * math.sin(5 * a + self.ph[6 + i % 3]))
            if (x - cx) ** 2 + (z - cz) ** 2 < rr * rr:
                return True
        return False


def _norm(i, n):
    """Centre of texel/cell i of n, in -1..1."""
    return (i + 0.5) / n * 2 - 1


def _edge_dist(mask, n):
    """Chamfer distance (in texels) from every inside texel to the outside."""
    INF = 10 ** 9
    d = [[0 if not mask[z][x] else INF for x in range(n)] for z in range(n)]
    for z in range(n):
        for x in range(n):
            if d[z][x]:
                best = d[z][x]
                for dx, dz, c in ((-1, 0, 3), (0, -1, 3), (-1, -1, 4), (1, -1, 4)):
                    nx, nz = x + dx, z + dz
                    v = d[nz][nx] + c if 0 <= nx < n and 0 <= nz < n else c
                    best = min(best, v)
                d[z][x] = best
    for z in range(n - 1, -1, -1):
        for x in range(n - 1, -1, -1):
            if d[z][x]:
                best = d[z][x]
                for dx, dz, c in ((1, 0, 3), (0, 1, 3), (1, 1, 4), (-1, 1, 4)):
                    nx, nz = x + dx, z + dz
                    v = d[nz][nx] + c if 0 <= nx < n and 0 <= nz < n else c
                    best = min(best, v)
                d[z][x] = best
    return [[v / 3 for v in row] for row in d]


def levels(shape):
    """(texel levels, cell levels). The terraces are decided per TEXEL, so
    their outlines are smooth pixel art; the geometry under them is per cell
    (the lowest texel level in the cell), so a raised column never sticks
    out past the colour it carries. -1 = outside the puddle."""
    mask = [[shape.inside(_norm(x, T), _norm(z, T)) for x in range(T)] for z in range(T)]
    dist = _edge_dist(mask, T)
    tl = [[-1] * T for _ in range(T)]
    for z in range(T):
        for x in range(T):
            if not mask[z][x]:
                continue
            d, nx, nz = dist[z][x], _norm(x, T), _norm(z, T)
            lv = 0
            if d >= 7:
                lv = 1
            if lv and d >= 15 and shape.pool(nx, nz):
                lv = 2
            if lv == 2 and d >= 21 and shape.core(nx, nz):
                lv = 3
            tl[z][x] = lv
    cell = [[0] * G for _ in range(G)]
    for cz in range(G):
        for cx in range(G):
            cell[cz][cx] = max(0, min(tl[cz * K + j][cx * K + i] for j in range(K) for i in range(K)))
    # no single-cell specks: a raised cell needs a raised neighbour
    for cz in range(G):
        for cx in range(G):
            lv = cell[cz][cx]
            if lv:
                nb = [cell[cz + dz][cx + dx] for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))
                      if 0 <= cx + dx < G and 0 <= cz + dz < G]
                if max(nb) < lv:
                    cell[cz][cx] = max(nb)
    return tl, cell


def paint_top(shape, tl):
    """All FRAMES frames stacked vertically (T x T*FRAMES)."""
    def lv(x, z):
        if not (0 <= x < T and 0 <= z < T):
            return -1
        return tl[z][x]
    base = [[None] * T for _ in range(T)]
    for z in range(T):
        for x in range(T):
            l = lv(x, z)
            if l < 0:
                continue
            c = LEVEL_COL[l]
            if any(lv(x + dx, z + dz) < 0 for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                c = OUT
            elif lv(x - 1, z) < l or lv(x, z - 1) < l:
                c = _mix(c, GLINT, 0.55)          # the lip toward the light
            elif lv(x + 1, z) < l or lv(x, z + 1) < l:
                c = _mix(c, OUT, 0.35)            # the far edge, in shade
            elif l == 0 and (lv(x - 2, z) < 0 or lv(x, z - 2) < 0):
                c = _mix(c, BODY, 0.6)            # the wet rim catches a little light
            base[z][x] = c

    def tex(nx, nz):
        return int((nx + 1) / 2 * T), int((nz + 1) / 2 * T)

    # darker swirls in the body (thick liquid flowing)
    for sx, sz, sr, sa in shape.swirls:
        cx, cz = tex(sx, sz)
        rad = sr * T / 2
        for k in range(28):
            a = sa + k * 0.13
            rr = rad * (1 - k / 40)
            x, z = int(cx + math.cos(a) * rr), int(cz + math.sin(a) * rr)
            if 0 <= x < T and 0 <= z < T and base[z][x] in (BODY, BRIGHT):
                base[z][x] = _mix(base[z][x], SWIRL, 0.6)

    # glossy highlights: a tapered crescent on the light side (north-west) of
    # the pool and of every core blob, a thinner second streak inside it, and
    # a specular dot. `streaks` keeps each crescent's spine for the glints.
    arcs = [(0.0, 0.0, 0.62, 1.0)] + [(cx, cz, cr, 0.8) for cx, cz, cr in shape.cores]
    streaks = []
    for cx, cz, cr, wgt in arcs:
        px, pz = tex(cx, cz)
        rad = cr * T / 2
        a1, a2 = math.radians(188), math.radians(262)
        spine = []
        for z in range(max(0, int(pz - rad)), min(T, int(pz + rad) + 1)):
            for x in range(max(0, int(px - rad)), min(T, int(px + rad) + 1)):
                if lv(x, z) < 1:
                    continue
                a = math.atan2(z + 0.5 - pz, x + 0.5 - px) % (2 * math.pi)
                if not a1 <= a <= a2:
                    continue
                t = (a - a1) / (a2 - a1)
                d = math.hypot(x + 0.5 - px, z + 0.5 - pz) / rad
                thick = (0.02 + 0.07 * math.sin(math.pi * t)) * wgt
                if abs(d - 0.74) < thick:
                    base[z][x] = WHITE if abs(d - 0.74) < thick * 0.35 else GLINT
                    if abs(d - 0.74) < 0.012:
                        spine.append((t, x, z))
                elif t > 0.25 and t < 0.75 and abs(d - 0.6) < 0.018 * wgt + 0.006:
                    base[z][x] = _mix(base[z][x], GLINT, 0.7)
        if spine:
            spine.sort()
            streaks.append([(x, z) for _, x, z in spine])
            sx, sz = px + math.cos(math.radians(232)) * rad * 0.5, pz + math.sin(math.radians(232)) * rad * 0.5
            for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1)):
                x, z = int(sx) + dx, int(sz) + dz
                if lv(x, z) >= 1 and (rad > 20 or (dx, dz) == (0, 0)):
                    base[z][x] = WHITE

    frames = []
    for f in range(FRAMES):
        img = [row[:] for row in base]
        def put(x, z, c, only_inside=True):
            if 0 <= x < T and 0 <= z < T and (img[z][x] is not None or not only_inside):
                if lv(x, z) >= 1:
                    img[z][x] = c
        # glints sweeping along each streak
        for pts in streaks:
            n = len(pts)
            i = (f * n) // FRAMES
            for j in (i, (i + 1) % n):
                x, z = pts[j]
                img[z][x] = WHITE
        # bubbles swell (frames 0-3), pop (4), are gone (5-7); phases differ
        for bx, bz, ph in shape.bubbles:
            x0, z0 = tex(bx, bz)
            if lv(x0, z0) < 1:
                continue
            s = (f + ph) % FRAMES
            if s <= 3:
                r = 1 + s * 0.6
                for dz in range(-3, 4):
                    for dx in range(-3, 4):
                        d = math.hypot(dx, dz)
                        if d <= r - 0.6:
                            put(x0 + dx, z0 + dz, BRIGHT)
                        elif d <= r + 0.4:
                            put(x0 + dx, z0 + dz, LIME)
                put(x0 - 1, z0 - 1, WHITE)
            elif s == 4:
                for dx, dz in ((3, 0), (-3, 0), (0, 3), (0, -3), (2, 2), (-2, -2), (2, -2), (-2, 2)):
                    put(x0 + dx, z0 + dz, GLINT)
        # ripple rings spreading over the surface
        for rx, rz, ph in shape.ripples:
            x0, z0 = tex(rx, rz)
            s = (f + ph) % FRAMES
            r = 2 + s * 1.2
            for k in range(int(2 * math.pi * r) + 1):
                a = k / r
                x, z = int(round(x0 + math.cos(a) * r)), int(round(z0 + math.sin(a) * r))
                if 0 <= x < T and 0 <= z < T and img[z][x] is not None and img[z][x] not in (GLINT, WHITE):
                    if lv(x, z) >= 1:
                        img[z][x] = _mix(img[z][x], LIME, 0.45 if s < 5 else 0.2)
        frames.append(img)

    px = []
    for img in frames:
        for z in range(T):
            for x in range(T):
                c = img[z][x]
                px.append((0, 0, 0, 0) if c is None else c + (255,))
    return _png(T, T * FRAMES, px)


def _uv_cells(x1, z1, x2, z2):
    s = 16 / G
    return [round(x1 * s, 4), round(z1 * s, 4), round(x2 * s, 4), round(z2 * s, 4)]


def puddle_model(name, shape, atlas):
    tl, cell = levels(shape)
    elems = [{'from': [-16, 0, -16], 'to': [32, LEVEL_H[0], 32], 'shade': False,
              'faces': {'up': {'uv': [0, 0, 16, 16], 'texture': '#t'}}}]
    def lvl(x, z):
        return cell[z][x] if 0 <= x < G and 0 <= z < G else 0
    for cz in range(G):
        cx = 0
        while cx < G:
            l = cell[cz][cx]
            if l == 0:
                cx += 1
                continue
            x0 = cx
            while cx < G and cell[cz][cx] == l:
                cx += 1
            x1 = cx
            h = LEVEL_H[l]
            side = {'uv': atlas.uv(SIDE_COL[l]), 'texture': '#s'}
            faces = {'up': {'uv': _uv_cells(x0, cz, x1, cz + 1), 'texture': '#t'}}
            if lvl(x0 - 1, cz) < l:
                faces['west'] = dict(side)
            if lvl(x1, cz) < l:
                faces['east'] = dict(side)
            if any(lvl(x, cz - 1) < l for x in range(x0, x1)):
                faces['north'] = dict(side)
            if any(lvl(x, cz + 1) < l for x in range(x0, x1)):
                faces['south'] = dict(side)
            elems.append({'from': [x0 - 16, 0, cz - 16], 'to': [x1 - 16, h, cz - 15], 'shade': False, 'faces': faces})
    return elems, tl


def glob_model(atlas):
    """A lumpy goo ball (about 0.45 blocks) with a highlight and a drip."""
    def faces(top, side, bottom):
        return {'up': {'uv': atlas.uv(top), 'texture': '#s'},
                'down': {'uv': atlas.uv(bottom), 'texture': '#s'},
                'north': {'uv': atlas.uv(side), 'texture': '#s'},
                'south': {'uv': atlas.uv(_mix(side, LIME, 0.25)), 'texture': '#s'},
                'east': {'uv': atlas.uv(_mix(side, OUT, 0.2)), 'texture': '#s'},
                'west': {'uv': atlas.uv(_mix(side, LIME, 0.15)), 'texture': '#s'}}
    e = []
    def box(c, s, f, rot=None):
        el = {'from': [round(c[i] - s[i] / 2, 3) for i in range(3)],
              'to': [round(c[i] + s[i] / 2, 3) for i in range(3)], 'shade': False, 'faces': f}
        if rot:
            el['rotation'] = {'origin': list(c), 'axis': rot[0], 'angle': rot[1]}
        e.append(el)
    box((8, 8, 8), (6.2, 5.4, 6.2), faces(LIME, BRIGHT, DEEP), ('y', 45))
    box((8, 8, 8), (5.2, 6.6, 5.2), faces(LIME, BODY, DEEP), ('x', 30))
    box((9.4, 9.2, 7.2), (3.6, 3.4, 3.6), faces(GLINT, BRIGHT, BODY), ('z', 25))
    box((6.4, 7.0, 9.0), (3.4, 3.0, 3.4), faces(LIME, BODY, DEEP), ('y', 20))
    box((8, 4.4, 8.2), (1.6, 2.2, 1.6), faces(BRIGHT, BODY, DEEP))        # the drip
    box((6.9, 10.7, 6.9), (1.2, 0.5, 1.2), faces(WHITE, GLINT, GLINT))     # specular highlight
    return e


def build(pack):
    atlas = Atlas('acid_side', 32)
    for name, seed in (('puddle_a', 7101), ('puddle_b', 4242)):
        shape = Shape(seed)
        elems, tl = puddle_model(name, shape, atlas)
        tex = f'acid_{name}'
        pack.files[f'assets/{NAMESPACE}/textures/item/{tex}.png'] = paint_top(shape, tl)
        pack.files[f'assets/{NAMESPACE}/textures/item/{tex}.png.mcmeta'] = json.dumps(
            {'animation': {'frametime': 3, 'interpolate': False}}).encode()
        ref = f'{NAMESPACE}:item/{tex}'
        pack.add_item_model(f'acid/{name}', {'textures': {'t': ref, 's': atlas.texture_ref(), 'particle': ref},
                                             'elements': elems})
    pack.add_item_model('acid/glob', {'textures': {'s': atlas.texture_ref(), 'particle': atlas.texture_ref()},
                                      'elements': glob_model(atlas)})
    pack.add_texture(atlas)
