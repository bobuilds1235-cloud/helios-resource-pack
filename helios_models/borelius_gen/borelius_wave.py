"""Borelius' Wave: the boss-scale Rupture (unpublished, rig only).

  helios:borelius/wave_ridge_a|b|c   one 2.1-block section of the spike ridge:
        a dominant central row of tall tapered spikes (3 to 4.5 blocks),
        smaller crystals leaning away on both sides (1 to 2), fragments at
        the edges (0.5 to 1). 7 blocks wide. Three variants, used in turn.
  helios:borelius/wave_trail_a|b_1|2|3   the frozen scar one section leaves:
        a flat translucent sheet on the ground (pale central strip, jagged
        branching cracks) with a few low crystals at its edges. Stages 1-3
        are the same art fading: bright, dimmer, then only the faint centre.

Model space: blocks at K = 0.25 (shown at scale 4), x across the wave, +z the
way it travels, y = 0 the ground. The front of the wave is the playable
Rupture's own crest model (helios:cryo/wave_a|b), enlarged by the script.

    py -3 borelius_wave.py <abs preview.png>
"""
import math, random, sys
import bmesh
from bmesh import Material, Model, add, sub, mul, norm, cross, dot, lerp
from borelius_icicle import ring, facet, band, cone, mixc, smooth, FROST, PALE, CYAN, ICE, DEEP, WHITE

NS = 'helios'
K = 0.25
SECTION = 2.1
WIDTH = 7.0


# ------------------------------------------------------------------ materials
def spike_paint(H, low, mid, top):
    def paint(ctx):
        f = max(0.0, min(1.0, ctx['p3'][1] / H))
        if f < 0.5:
            c = mixc(low, mid, smooth(f / 0.5))
        else:
            c = mixc(mid, top, smooth((f - 0.5) / 0.5))
        # thin frost striations up the faces
        p = ctx['p3']
        s = (p[0] * 3.1 + p[2] * 2.3 + p[1] * 0.9) % 1.0
        if s < 0.08:
            c = mixc(c, WHITE, 0.45)
        return c
    return paint


_mats = {}

def spike_mats(H, dens):
    """lit / mid / shade for a spike about H tall: deep at the base, saturated
    cyan inside, frost white toward the tip, white ridges."""
    key = (round(H, 1), dens)
    if key in _mats:
        return _mats[key]
    edge = (250, 254, 255)
    out = {
        'lit': Material(f'wv_l_{key[0]}', PALE, edge=edge, edge_px=1.0, density=dens,
                        paint=spike_paint(H, mixc(CYAN, PALE, 0.3), mixc(PALE, FROST, 0.5), WHITE)),
        'mid': Material(f'wv_m_{key[0]}', CYAN, edge=edge, edge_px=1.0, density=dens,
                        paint=spike_paint(H, mixc(CYAN, PALE, 0.25), mixc(PALE, FROST, 0.3), WHITE)),
        'shade': Material(f'wv_s_{key[0]}', ICE, edge=edge, edge_px=1.0, density=dens,
                          paint=spike_paint(H, mixc(ICE, CYAN, 0.7), mixc(CYAN, PALE, 0.55), FROST)),
    }
    _mats[key] = out
    return out


# ------------------------------------------------------------------ geometry
def upspike(m, base, height, radius, lean, mats, sides=5, rot=0.0, flat=0.82):
    """A crystal growing out of the ground: a broad base a little under the
    surface, a shoulder, a long taper to a sharp tip. lean = (x, z) tilt."""
    a = norm((lean[0], 1.0, lean[1]))
    e1 = norm(cross((0, 0, 1), a))
    e2 = cross(a, e1)
    def rg(dist, r, tw):
        c = add(base, mul(a, dist))
        return [add(c, add(mul(e1, math.cos(math.radians(rot + tw + 360.0 * j / sides)) * r),
                           mul(e2, math.sin(math.radians(rot + tw + 360.0 * j / sides)) * r * flat))) for j in range(sides)]
    r0 = rg(-0.2, radius * 0.95, 0)
    r1 = rg(height * 0.24, radius, 8)
    r2 = rg(height * 0.6, radius * 0.5, 20)
    tip = add(base, mul(a, height))
    band(m, r0, r1, mats, split=False)
    band(m, r1, r2, mats, split=True)
    cone(m, r2, tip, mats)


def ridge_model(seed):
    rnd = random.Random(seed)
    m = Model(K)
    # ---- the central ridge: three tall spikes, overlapping, leaning forward
    for i, z in enumerate((-0.7, 0.0, 0.7)):
        h = rnd.uniform(3.2, 4.5) if i != 1 else rnd.uniform(3.9, 4.5)
        x = rnd.uniform(-0.4, 0.4)
        upspike(m, (x, 0, z + rnd.uniform(-0.08, 0.08)), h, rnd.uniform(0.55, 0.72),
                (rnd.uniform(-0.07, 0.07), rnd.uniform(0.12, 0.22)), spike_mats(4.2, 12), sides=5, rot=rnd.uniform(0, 72))
    # a lower partner beside the middle one, so the ridge has volume
    upspike(m, (rnd.choice((-1, 1)) * rnd.uniform(0.55, 0.75), 0, rnd.uniform(-0.4, 0.4)), rnd.uniform(2.2, 2.9), 0.45,
            (rnd.uniform(-0.1, 0.1), 0.2), spike_mats(2.6, 12), sides=4, rot=rnd.uniform(0, 90))
    for side in (-1, 1):
        # ---- inner side crystals: 1 to 2 blocks, angled away from the ridge
        for z in (-0.55, 0.5):
            x = side * rnd.uniform(1.15, 1.9)
            upspike(m, (x, 0, z + rnd.uniform(-0.2, 0.2)), rnd.uniform(1.0, 2.0), rnd.uniform(0.3, 0.42),
                    (side * rnd.uniform(0.3, 0.5), rnd.uniform(0.05, 0.25)), spike_mats(1.6, 14), sides=4, rot=rnd.uniform(0, 90))
        # ---- outer fragments: 0.5 to 1, low and leaning out
        for z in (-0.75, 0.05, 0.8):
            x = side * rnd.uniform(2.35, 3.3)
            upspike(m, (x, 0, z + rnd.uniform(-0.18, 0.18)), rnd.uniform(0.5, 1.0), rnd.uniform(0.2, 0.3),
                    (side * rnd.uniform(0.45, 0.8), rnd.uniform(-0.1, 0.3)), spike_mats(0.8, 16), sides=4, rot=rnd.uniform(0, 90))
    return m


# ------------------------------------------------------------------ the trail
def cracks(seed):
    """Jagged frost cracks running out from the centre, some with a branch.
    Each is a list of connected segments ((x, z), (x, z))."""
    rnd = random.Random(seed)
    segs = []
    half = SECTION / 2
    for side in (-1, 1):
        for i in range(3):
            z = -half + (i + rnd.uniform(0.2, 0.8)) * SECTION / 3
            p = (side * rnd.uniform(0.25, 0.5), z)
            reach = rnd.uniform(2.2, 3.4)
            n = 0
            while abs(p[0]) < reach and n < 6:
                q = (p[0] + side * rnd.uniform(0.45, 0.8), max(-half, min(half, p[1] + rnd.uniform(-0.42, 0.42))))
                segs.append((p, q, abs(q[0])))
                if rnd.random() < 0.4:
                    b = (q[0] + side * rnd.uniform(0.2, 0.45), max(-half, min(half, q[1] + rnd.choice((-1, 1)) * rnd.uniform(0.3, 0.55))))
                    segs.append((q, b, abs(b[0])))
                p = q
                n += 1
    return segs


def seg_dist(px, pz, a, b):
    ax, az = a
    bx, bz = b
    dx, dz = bx - ax, bz - az
    L2 = dx * dx + dz * dz
    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / L2))
    return math.hypot(px - (ax + dx * t), pz - (az + dz * t))


def trail_paint(seed, stage):
    segs = cracks(seed)
    amul = (1.0, 0.62, 0.36)[stage - 1]
    cut = (3.6, 3.0, 1.7)[stage - 1]
    def paint(ctx):
        x, z = ctx['p3'][0], ctx['p3'][2]
        ax = abs(x)
        # the central scar: brightest in the middle, its width wandering
        w = 0.5 + 0.2 * math.sin(z * 3.0 + seed) + 0.1 * math.sin(z * 7.3 + seed * 2)
        col, a = None, 0
        if ax < w:
            k = 1 - ax / w
            col = mixc(PALE, WHITE, k * 0.8)
            a = 110 + 120 * k
        elif ax < w + 0.9 and stage < 3:
            # a thin rime beside it, breaking up outward
            k = 1 - (ax - w) / 0.9
            n = math.sin(x * 23.1 + z * 17.7 + seed) * math.sin(x * 9.3 - z * 31.9)
            if n > 0.55 - 0.5 * k:
                col, a = mixc(CYAN, PALE, 0.5), 70 + 60 * k
        if ax < cut:
            best = 9.0
            for p, q, reach in segs:
                if reach > cut + 0.3:
                    continue
                d = seg_dist(x, z, p, q)
                if d < best:
                    best = d
            if best < 0.04:
                col, a = WHITE, 235
            elif best < 0.095 and a < 150:
                col, a = mixc(CYAN, PALE, 0.4), 150
        if col is None:
            return (0, 0, 0, 0)
        a *= amul
        if a < 30:
            return (0, 0, 0, 0)
        return (col[0], col[1], col[2], a)
    return paint


def trail_model(seed, stage):
    m = Model(K)
    mat = Material(f'wv_trail_{seed}_{stage}', PALE, density=16, paint=trail_paint(seed, stage), alpha=255)
    hw, hl, y = WIDTH / 2 + 0.1, SECTION / 2, 0.03
    m.face_out([(-hw, y, -hl), (hw, y, -hl), (hw, y, hl), (-hw, y, hl)], mat, (0, -1, 0))
    if stage < 3:
        # low crystals where the ground has partly crystallised (never a second row of spikes)
        rnd = random.Random(seed * 7 + 1)
        k = 1.0 if stage == 1 else 0.62
        for side in (-1, 1):
            for z in (-0.6, 0.45):
                x = side * rnd.uniform(2.3, 3.2)
                upspike(m, (x, 0, z + rnd.uniform(-0.25, 0.25)), rnd.uniform(0.24, 0.4) * k, rnd.uniform(0.1, 0.15) * k,
                        (side * rnd.uniform(0.2, 0.6), rnd.uniform(-0.2, 0.3)), spike_mats(0.35, 20), sides=4, rot=rnd.uniform(0, 90))
    return m


def all_models():
    out = {}
    for name, seed in (('a', 11), ('b', 23), ('c', 37)):
        out[f'borelius/wave_ridge_{name}'] = ridge_model(seed)
    for name, seed in (('a', 3), ('b', 8)):
        for stage in (1, 2, 3):
            out[f'borelius/wave_trail_{name}_{stage}'] = trail_model(seed, stage)
    return out


def build(pack):
    atlas = bmesh.Atlas('borelius_wave')
    ref = f'{NS}:item/borelius_wave'
    built = {}
    for item_id, m in all_models().items():
        js, tiles = m.build(ref)
        atlas.add(tiles)
        built[item_id] = js
    pack.files[f'assets/{NS}/textures/item/borelius_wave.png'] = atlas.finish()
    for item_id, js in built.items():
        pack.add_item_model(item_id, js)
    return built


if __name__ == '__main__':
    import render
    from render import Inst, Camera
    from PIL import Image, ImageDraw
    out = sys.argv[1]
    M = all_models()
    W, H = 640, 400
    sheet = Image.new('RGB', (W * 2, H * 3), (20, 24, 36))
    d = ImageDraw.Draw(sheet)
    names = ['a', 'b', 'c']
    run = [Inst(M[f'borelius/wave_ridge_{names[i % 3]}'], T=(0, 0, (i - 3) * SECTION)) for i in range(7)]
    trail = [Inst(M[f'borelius/wave_trail_{"ab"[i % 2]}_{1 if i > 3 else (2 if i > 1 else 3)}'], T=(0, 0, (i - 3) * SECTION)) for i in range(7)]
    player = Inst(render.player_model(), T=(4.3, 0, 0))
    views = [
        ('seven sections, three-quarter', run + trail + [player], Camera('ortho', yaw=55, pitch=18, center=(0, 1.6, 0), extent=7.5)),
        ('from the side', run + [player], Camera('ortho', yaw=90, pitch=4, center=(0, 2.0, 0), extent=7.5)),
        ('from the front (the cross-section)', [Inst(M['borelius/wave_ridge_a']), player], Camera('ortho', yaw=0, pitch=6, center=(0, 2.0, 0), extent=4.6)),
        ('one section, variant b', [Inst(M['borelius/wave_ridge_b']), Inst(M['borelius/wave_trail_a_1'])], Camera('ortho', yaw=35, pitch=24, center=(0, 1.6, 0), extent=4.6)),
        ('the trail from above: fading 3, 3, 2, 2, 1, 1, 1', trail, Camera('ortho', yaw=90, pitch=89, center=(0, 0, 0), extent=7.6)),
        ('the trail alone, low angle', trail + [player], Camera('ortho', yaw=60, pitch=28, center=(0, 0.4, 0), extent=7.5)),
    ]
    for i, (name, insts, cam) in enumerate(views):
        im = render.render(insts, cam, W=W, H=H, ss=2, bg=(58, 84, 50))
        sheet.paste(im, ((i % 2) * W, (i // 2) * H))
        d.text(((i % 2) * W + 8, (i // 2) * H + 6), name, fill=(235, 240, 245))
    sheet.save(out)
    print(out, {k: len(m.polys) for k, m in M.items()})
