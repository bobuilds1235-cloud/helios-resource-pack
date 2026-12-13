"""Borelius' Frost Breath core: ONE translucent, emissive, animated item
model (helios:borelius/breath), shown by one item display at the mouth.

Shape: thin flat "strips" that all start at the model origin (the mouth) and
run outward inside the breath's cone, one block long (the display is scaled
by breath-range, so the far ends lie on the gameplay sphere). Each strip is a
wedge (cut out of its plate by the texture) and stands at its own angle
round its own line, so the cone has body from every side: dense and bright
where they all meet at the mouth, separate and thin far out.

Texture: 4 strip looks side by side, 16 frames (frametime 1). Streaks of
frost run OUTWARD 8 texels a tick (about 1.1 blocks a tick at scale 18),
white heads and blue tails, over a sparse slower mist; a solid white core at
the mouth, a dithered dissolve at the far end. Pixel art, no gradients
inside a texel, nothing below the client's alpha cut-off.

    py -3 borelius_breath.py <abs preview.png>     texture frames, enlarged
"""
import json, math, random, sys
from . import bmesh

NS = 'helios'
ANGLE = 55.0        # breath-angle: the gameplay cone's full angle
RANGE = 18.0        # breath-range: the display's scale
FRAMES = 16
SHIFT = 8           # texels a frame the streaks travel
MIST_SHIFT = 4      # the mist travels slower (period FW / 2)
FW = 128            # frame: FW x FW
VW = 32             # one strip look: VW x FW
NV = 4

WHITE = (242, 251, 255)
PALE = (191, 234, 255)
CYAN = (121, 213, 245)
BLUE = (69, 154, 199)
DEEP = (40, 107, 150)
LIGHT = (100, 190, 240)


def _h(*k):
    """Deterministic 0..1 hash of small integers."""
    x = 0x9E3779B9
    for v in k:
        x ^= (int(v) + 0x7F4A7C15 + (x << 6) + (x >> 2)) & 0xFFFFFFFF
        x = (x * 0x85EBCA6B) & 0xFFFFFFFF
        x ^= x >> 13
    x = (x * 0xC2B2AE35) & 0xFFFFFFFF
    x ^= x >> 16
    return (x & 0xFFFFFF) / float(0x1000000)


def half_width(t):
    """Half the wedge's width in texels at t = 0 (mouth) .. 1 (far end)."""
    return (VW / 2) * (0.05 + 0.95 * t)


def _streaks(k):
    rng = random.Random(4100 + k)
    out = []
    n = 11
    for j in range(n):
        a = -0.86 + 1.72 * (j + rng.uniform(0.1, 0.9)) / n
        out.append({'a': a, 'p': rng.randrange(FW), 'len': rng.randint(8, 24),
                    'wide': j % 2 == (k % 2), 'tone': (j + k) % 3})
    # a second, shorter run on some lanes, half a period behind
    for j in range(0, n, 2):
        s0 = out[j]
        out.append({'a': s0['a'] + rng.uniform(-0.05, 0.05), 'p': (s0['p'] + FW // 2 + rng.randint(-8, 8)) % FW,
                    'len': rng.randint(6, 12), 'wide': False, 'tone': 2})
    return out


def _fragments(k):
    rng = random.Random(8800 + k)
    return [{'a': rng.uniform(-0.8, 0.8), 'p': rng.randrange(FW)} for _ in range(6)]


def _tone(tone, q):
    # q: 1 = the streak's head (leading end), 0 = the end of its tail
    # bright all the way: a colour darker than the sky behind it reads grey
    if tone == 0:
        steps = ((0.62, WHITE), (0.3, PALE), (-1, CYAN))
    elif tone == 1:
        steps = ((0.75, WHITE), (0.4, PALE), (-1, CYAN))
    else:
        steps = ((0.55, PALE), (-1, CYAN))
    for lim, c in steps:
        if q >= lim:
            return c
    return LIGHT


def frame_variant(k, f):
    """VW x FW RGBA rows of strip look k at frame f (row 0 = the mouth)."""
    px = [[(0, 0, 0, 0)] * VW for _ in range(FW)]
    streaks = _streaks(k)
    for y in range(FW):
        t = (y + 0.5) / FW
        hw = half_width(t)
        env = 1.0 if t < 0.25 else 1.0 - 0.26 * (t - 0.25) / 0.75
        for x in range(VW):
            dx = x + 0.5 - VW / 2
            if abs(dx) > max(hw, 0.6):
                continue
            col, al = None, 0
            # the mouth: a solid bright core that breaks up into the flow
            if t < 0.12:
                q = t / 0.12
                if q < 0.45 or _h(k, x, (y - SHIFT * f) % FW, 3) > 0.22 + 0.4 * q:
                    col = WHITE if q < 0.6 else PALE
                    al = 235 - 70 * q
            # sparse mist, slower than the streaks
            if col is None:
                lane = int((dx / max(hw, 0.6) + 1) * 9.999)
                ym = (y - MIST_SHIFT * f) % (FW // 2)
                if _h(k, lane, ym, 11) < 0.17 * (1.3 - t):
                    col = PALE if _h(k, lane, ym, 12) < 0.6 else WHITE
                    al = 124
            # streaks of frost running outward
            for s in streaks:
                xs = int(math.floor(VW / 2 + s['a'] * hw))
                if x != xs and not (s['wide'] and t > 0.25 and x == xs + 1):
                    continue
                ph = (y - SHIFT * f - s['p']) % FW
                if ph < s['len']:
                    q = ph / float(s['len'] - 1)
                    c2 = _tone(s['tone'], q)
                    a2 = 150 + 105 * q
                    if a2 > al:
                        col, al = c2, a2
            if col is None:
                continue
            # the far end dissolves (a fixed dither the streaks pass under)
            if t > 0.7 and _h(k, x, y, 7) < ((t - 0.7) / 0.3) ** 1.3:
                continue
            px[y][x] = (col[0], col[1], col[2], int(max(52, min(255, al * env))))
    # crystalline fragments: a bright texel with a small plus, carried along
    for fr in _fragments(k):
        yc = (fr['p'] + SHIFT * f) % FW
        tc = (yc + 0.5) / FW
        if tc < 0.14 or tc > 0.88:
            continue
        xc = int(math.floor(VW / 2 + fr['a'] * half_width(tc)))
        for (ox, oy, c, a) in ((0, 0, WHITE, 255), (1, 0, PALE, 200), (-1, 0, PALE, 200), (0, 1, PALE, 200), (0, -1, PALE, 200)):
            x, y = xc + ox, yc + oy
            if 0 <= x < VW and 0 <= y < FW and abs(x + 0.5 - VW / 2) <= half_width((y + 0.5) / FW) + 0.5:
                px[y][x] = (c[0], c[1], c[2], a)
    return px


def texture():
    w, h = FW, FW * FRAMES
    img = [(0, 0, 0, 0)] * (w * h)
    for f in range(FRAMES):
        for k in range(NV):
            rows = frame_variant(k, f)
            for y in range(FW):
                o = (f * FW + y) * w + k * VW
                img[o:o + VW] = rows[y]
    return bmesh.png_bytes(w, h, img), img


def strips():
    """(theta, phi, roll, far width in blocks at scale RANGE, look, mirrored)."""
    rng = random.Random(5)
    out = []
    edge = ANGLE / 2 - 1.5
    rings = [(3.0, 4, 1.7, 'cross'), (8.0, 6, 2.0, 'alt'), (14.0, 8, 2.3, 'alt'), (20.0, 10, 2.6, 'alt'), (edge, 12, 2.8, 'tan')]
    for ri, (theta, n, wfar, mode) in enumerate(rings):
        for j in range(n):
            phi = 360.0 * j / n + ri * 23 + rng.uniform(-6, 6)
            if mode == 'cross':
                roll = 45.0 * j - phi - 90
            elif mode == 'tan':
                roll = rng.uniform(-14, 14)
            else:
                roll = (0 if j % 2 == 0 else 90) + rng.uniform(-20, 20)
            out.append((theta, phi, roll, wfar, (j + ri) % NV, rng.random() < 0.5))
    return out


def model(ref):
    elems = []
    for (theta, phi, roll, wfar, look, mirror) in strips():
        th, ph, ro = math.radians(theta), math.radians(phi), math.radians(roll)
        d = (math.sin(th) * math.sin(ph), math.sin(th) * math.cos(ph), math.cos(th))
        tng = (math.cos(ph), -math.sin(ph), 0.0)
        b = bmesh.cross(d, tng)
        u = bmesh.norm(bmesh.add(bmesh.mul(tng, math.cos(ro)), bmesh.mul(b, math.sin(ro))))
        v = d
        n = bmesh.cross(u, v)
        R = ((u[0], v[0], n[0]), (u[1], v[1], n[1]), (u[2], v[2], n[2]))
        ex, ey, ez = bmesh.euler_of(R)
        c = [8 + 16 * 0.5 * d[i] for i in range(3)]
        hwu = 16 * (wfar / RANGE) / 2
        frm = [c[0] - hwu, c[1] - 8, c[2]]
        to = [c[0] + hwu, c[1] + 8, c[2]]
        s = 16.0 / FW
        u0, u1 = look * VW * s + 0.02, (look + 1) * VW * s - 0.02
        if mirror:
            u0, u1 = u1, u0
        # texture row 0 (the mouth) at the plate's -v end
        uv = [round(u0, 4), 16, round(u1, 4), 0]
        e = {'from': [round(x, 4) for x in frm], 'to': [round(x, 4) for x in to], 'shade': False, 'light_emission': 15,
             'rotation': {'origin': [round(x, 4) for x in c], 'x': round(ex, 4), 'y': round(ey, 4), 'z': round(ez, 4)},
             'faces': {'south': {'uv': uv, 'texture': '#t'}, 'north': {'uv': uv, 'texture': '#t'}}}
        elems.append(e)
    return {'textures': {'t': ref, 'particle': ref}, 'elements': elems}


def build(pack):
    png, _ = texture()
    pack.files[f'assets/{NS}/textures/item/borelius_breath.png'] = png
    pack.files[f'assets/{NS}/textures/item/borelius_breath.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': 1}}).encode()
    pack.add_item_model('borelius/breath', model(f'{NS}:item/borelius_breath'))


if __name__ == '__main__':
    # frames 0, 1 and 8 of the four looks, enlarged 8x on a dark ground
    out = sys.argv[1]
    _, img = texture()
    S, frames = 4, (0, 1, 8)
    W, H = (FW + 2) * len(frames) * S, FW * S
    big = [(18, 24, 38, 255)] * (W * H)
    for fi, f in enumerate(frames):
        for y in range(FW):
            for x in range(FW):
                r, g, b, a = img[(f * FW + y) * FW + x]
                if a == 0:
                    continue
                k = a / 255.0
                c = (int(18 + (r - 18) * k), int(24 + (g - 24) * k), int(38 + (b - 38) * k), 255)
                for yy in range(S):
                    o = (y * S + yy) * W + (fi * (FW + 2) + x) * S
                    big[o:o + S] = [c] * S
    open(out, 'wb').write(bmesh.png_bytes(W, H, big))
    print(out, len(strips()), 'strips')
