"""Borelius v9 Frost Breath core texture: the v8 breath (borelius_breath8.py,
same model, same name helios:borelius/breath8, same animation), with its
translucency reworked so it no longer turns grey-green over grass.

Why it went grey-green: about 40 % of the v8 texels were pale cyan at alpha
52-140. The client blends a translucent texel linearly with what is behind,
so pale (191, 234, 255) at alpha 0.45 over grass (95, 140, 60) gives
(148, 192, 148): a grey mint. No colour choice survives a 50 % mix with green.

What v9 does instead:
- coverage by DITHER, not by alpha: a texel the v8 art drew at alpha a
  (52..199) is now kept with a probability that rises with a, and every kept
  texel is drawn at alpha >= MIN_A (0.73). Fewer, nearly opaque texels keep
  their own colour over any background; the eye still reads the same density
  falling off toward the edges and the far end. The dither pattern is fixed in
  texture space, so the flow passes under it (as v8's far-end dissolve does).
- the pale tones lean a little toward blue (less green): over grass the
  remaining 27 % mix then lands on pale blue instead of mint.
- the luminous core (alpha >= 200) is unchanged.

    py -3 borelius_breath9.py <abs preview.png>   (preview over 5 backgrounds)
"""
import json, sys
import bmesh
import borelius_breath8 as B8

NS = B8.NS
MIN_A = 186


def _hash(x, y, k):
    n = (x * 73856093) ^ (y * 19349663) ^ (k * 83492791)
    n = (n ^ (n >> 13)) * 1274126177 & 0xffffffff
    return (n & 0xffff) / 65535.0


def _cool(c):
    r, g, b = c
    # less green, keep the brightness: pale cyan -> pale ice blue
    g2 = g - 0.10 * max(0, g - r)
    return (int(min(255, r + 4)), int(g2), int(min(255, b + 2)))


def texture():
    _, img = B8.texture()
    w = B8.FW
    out = []
    for i, (r, g, b, a) in enumerate(img):
        if a == 0:
            out.append((0, 0, 0, 0))
            continue
        x, y = i % w, i // w
        if a < 200:
            # keep with p rising from 0.28 (a 52) to 0.95 (a 199)
            p = 0.28 + 0.67 * (a - 52) / 147.0
            if _hash(x, y % w, 5) > p:
                out.append((0, 0, 0, 0))
                continue
            a = max(MIN_A, a)
        r, g, b = _cool((r, g, b))
        out.append((r, g, b, a))
    return bmesh.png_bytes(w, len(img) // w, out), out


def build(pack):
    png, _ = texture()
    pack.files[f'assets/{NS}/textures/item/borelius_breath8.png'] = png
    pack.files[f'assets/{NS}/textures/item/borelius_breath8.png.mcmeta'] = json.dumps(
        {'animation': {'frametime': 1}}).encode()


def _over(img, w, f, bg):
    rows = []
    for y in range(w):
        row = []
        for x in range(w):
            r, g, b, a = img[(f * w + y) * w + x]
            k = a / 255.0
            row.append(tuple(int(bg[j] + ((r, g, b)[j] - bg[j]) * k) for j in range(3)))
        rows.append(row)
    return rows


if __name__ == '__main__':
    out = sys.argv[1]
    _, old = B8.texture()
    _, new = texture()
    w = B8.FW
    S = 3
    bgs = [(95, 140, 60), (124, 124, 124), (230, 234, 240), (20, 22, 30), (132, 176, 255)]   # grass, stone, snow, night, sky
    W, H = (w + 2) * len(bgs) * S, (w * 2 + 4) * S
    big = [(255, 255, 255)] * (W * H)
    for bi, bg in enumerate(bgs):
        for ri, img in enumerate((old, new)):
            rows = _over(img, w, 0, bg)
            for y in range(w):
                for x in range(w):
                    for yy in range(S):
                        o = ((ri * (w + 4) + y) * S + yy) * W + (bi * (w + 2) + x) * S
                        big[o:o + S] = [rows[y][x]] * S
    open(out, 'wb').write(bmesh.png_bytes(W, H, [(c[0], c[1], c[2], 255) for c in big]))
    print(out, 'top row v8, bottom row v9; backgrounds grass, stone, snow, night, sky')
