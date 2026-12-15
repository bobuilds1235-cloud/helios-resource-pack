"""Borelius v8 Frost Breath core (helios:borelius/breath8). Visual only: the
geometry, scale, timings and gameplay cone are v5's (borelius_breath.py);
the owner's diagram d6 asks for a layered glacial breath, not straight
lines. Changes:

- the strip looks are assigned by layer instead of at random:
  look 0 = the luminous CORE (the two inner rings): a concentrated white
  band along the axis that pulses outward, pale-cyan currents round it;
  looks 1-2 = the CURRENTS (middle rings): streaks run along curved,
  sinuous lanes (each lane bends with its own phase), so the frost heads
  travel along curves; a few crystal fragments ride them;
  look 3 = the FROST MIST (the outer edge ring): mostly soft pale mist that
  drifts slower, a few faint currents, more crystal fragments.
- crystal fragments are small diamonds (bright centre, pale points) and
  some sparkle (shown on alternate frames).

    py -3 borelius_breath8.py <abs preview.png>
"""
import json, math, random, sys
import bmesh
import borelius_breath as B

NS = B.NS
FW, VW, FRAMES, SHIFT, MIST_SHIFT = B.FW, B.VW, B.FRAMES, B.SHIFT, B.MIST_SHIFT
WHITE, PALE, CYAN, BLUE, LIGHT = B.WHITE, B.PALE, B.CYAN, B.BLUE, B.LIGHT
GLACIER = (124, 187, 221)
_h = B._h
half_width = B.half_width


def _lane_x(a, y, k, j, hw, t):
    """A curved lane: the base offset a (-1..1 of the half width) bent by two
    slow waves along the length (static in space, so heads follow a curve)."""
    w1 = math.sin(2 * math.pi * (y / 60.0) + 1.7 * j + 0.9 * k)
    w2 = math.sin(2 * math.pi * (y / 41.0) + 2.3 * j)
    bend = (0.30 * w1 + 0.06 * w2) * min(1.0, t * 3.0)
    return VW / 2 + max(-0.95, min(0.95, a + bend)) * hw


def _currents(k, n, seed):
    rng = random.Random(seed + k)
    out = []
    for j in range(n):
        a = -0.82 + 1.64 * (j + rng.uniform(0.15, 0.85)) / n
        out.append({'a': a, 'j': j, 'p': rng.randrange(FW), 'len': rng.randint(10, 26),
                    'wide': j % 2 == 0, 'tone': (j + k) % 3})
        if j % 2 == 1:
            out.append({'a': a + rng.uniform(-0.04, 0.04), 'j': j, 'p': (out[-1]['p'] + FW // 2 + rng.randint(-10, 10)) % FW,
                        'len': rng.randint(6, 12), 'wide': False, 'tone': 2})
    return out


def _put(px, x, y, col, al):
    if 0 <= x < VW and 0 <= y < FW:
        o = px[y][x]
        if al > o[3]:
            px[y][x] = (col[0], col[1], col[2], int(al))


def frame_variant(k, f):
    px = [[(0, 0, 0, 0)] * VW for _ in range(FW)]
    layer = 'core' if k == 0 else ('mist' if k == 3 else 'flow')
    cur = _currents(k, {'core': 6, 'flow': 9, 'mist': 4}[layer], 7300)
    for y in range(FW):
        t = (y + 0.5) / FW
        hw = half_width(t)
        env = 1.0 if t < 0.25 else 1.0 - 0.3 * (t - 0.25) / 0.75
        for x in range(VW):
            dx = x + 0.5 - VW / 2
            if abs(dx) > max(hw, 0.6):
                continue
            r = abs(dx) / max(hw, 0.6)
            col, al = None, 0
            # the mouth: a solid bright knot breaking up into the flow
            if t < (0.18 if layer == 'core' else 0.1):
                q = t / (0.18 if layer == 'core' else 0.1)
                if q < 0.5 or _h(k, x, (y - SHIFT * f) % FW, 3) > 0.2 + 0.45 * q:
                    col, al = (WHITE if q < 0.65 else PALE), 240 - 60 * q
            # the luminous core: a white band along the axis, pulsing outward
            if layer == 'core' and col is None and r < 0.45 + 0.1 * t:
                pulse = 0.5 + 0.5 * math.cos(2 * math.pi * ((y - SHIFT * f) % 32) / 32.0)
                if r < 0.24 or _h(k, x, (y - SHIFT * f) % FW, 21) < 0.55 + 0.35 * pulse:
                    col = WHITE if (r < 0.22 or pulse > 0.5) else PALE
                    al = 200 + 50 * pulse - 70 * t
            # frost mist: soft pale texels drifting slower than the currents
            if col is None:
                lane = int((dx / max(hw, 0.6) + 1) * 9.999)
                ym = (y - MIST_SHIFT * f) % (FW // 2)
                dens = {'core': 0.12, 'flow': 0.16, 'mist': 0.42}[layer] * (1.3 - t) * (0.6 + 0.6 * r)
                if _h(k, lane, ym, 11) < dens:
                    col = PALE if _h(k, lane, ym, 12) < 0.7 else (WHITE if layer != 'mist' else GLACIER)
                    al = 110 if layer == 'mist' else 120
            # currents along curved lanes
            for s in cur:
                xs = int(math.floor(_lane_x(s['a'], y, k, s['j'], hw, t)))
                if x != xs and not (s['wide'] and t > 0.22 and x == xs + 1):
                    continue
                ph = (y - SHIFT * f - s['p']) % FW
                if ph < s['len']:
                    q = ph / float(s['len'] - 1)
                    c2 = B._tone(s['tone'], q)
                    a2 = (150 + 105 * q) * (0.75 if layer == 'mist' else 1.0)
                    if a2 > al:
                        col, al = c2, a2
            if col is None:
                continue
            # the far end dissolves into mist (a fixed dither the flow passes under)
            if t > 0.68 and _h(k, x, y, 7) < ((t - 0.68) / 0.32) ** 1.25:
                continue
            px[y][x] = (col[0], col[1], col[2], int(max(52, min(255, al * env))))
    # crystal fragments: small diamonds carried along curved lanes, some sparkle
    rng = random.Random(9100 + k)
    nfr = {'core': 4, 'flow': 7, 'mist': 9}[layer]
    for i in range(nfr):
        a, p0, big = rng.uniform(-0.8, 0.8), rng.randrange(FW), rng.random() < 0.4
        yc = (p0 + SHIFT * f) % FW
        tc = (yc + 0.5) / FW
        if tc < 0.15 or tc > 0.86:
            continue
        xc = int(math.floor(_lane_x(a, yc, k, 20 + i, half_width(tc), tc)))
        if abs(xc + 0.5 - VW / 2) > half_width(tc) + 0.5:
            continue
        spark = (f + i) % 3 == 0
        _put(px, xc, yc, WHITE, 255)
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            _put(px, xc + ox, yc + oy, WHITE if spark else PALE, 215)
        if big:
            for ox, oy in ((0, 2), (0, -2)):
                _put(px, xc + ox, yc + oy, PALE if spark else CYAN, 180)
    return px


def texture():
    w, h = FW, FW * FRAMES
    img = [(0, 0, 0, 0)] * (w * h)
    for f in range(FRAMES):
        for k in range(4):
            rows = frame_variant(k, f)
            for y in range(FW):
                o = (f * FW + y) * w + k * VW
                img[o:o + VW] = rows[y]
    return bmesh.png_bytes(w, h, img), img


_V5_STRIPS = B.strips


def strips():
    """v5's strips, with the look chosen by layer: inner rings core, middle
    rings currents, the edge ring mist."""
    out = []
    for (theta, phi, roll, wfar, look, mirror) in _V5_STRIPS():
        if theta <= 12.5:                  # audit: a wider luminous core
            look = 0
        elif theta >= B.ANGLE / 2 - 2:
            look = 3
        else:
            look = 1 + int(phi) % 2
        out.append((theta, phi, roll, wfar, look, mirror))
    return out


def model(ref):
    saved = B.strips
    B.strips = strips
    try:
        return B.model(ref)
    finally:
        B.strips = saved


def build(pack):
    png, _ = texture()
    pack.files[f'assets/{NS}/textures/item/borelius_breath8.png'] = png
    pack.files[f'assets/{NS}/textures/item/borelius_breath8.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': 1}}).encode()
    pack.add_item_model('borelius/breath8', model(f'{NS}:item/borelius_breath8'))


if __name__ == '__main__':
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
                kk = a / 255.0
                c = (int(18 + (r - 18) * kk), int(24 + (g - 24) * kk), int(38 + (b - 38) * kk), 255)
                for yy in range(S):
                    o = (y * S + yy) * W + (fi * (FW + 2) + x) * S
                    big[o:o + S] = [c] * S
    open(out, 'wb').write(bmesh.png_bytes(W, H, big))
    print(out, len(strips()), 'strips')
