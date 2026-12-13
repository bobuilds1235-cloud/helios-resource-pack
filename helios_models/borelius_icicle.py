"""Borelius' Icicle: the boss-scale Brittle shard (unpublished, rig only).

  helios:borelius/icicle       the crystal, 1.6 blocks long, 0.55 wide
  helios:borelius/icicle_lit   the same crystal with its highlights lit
                               (shown while it is chosen and aimed)
  helios:borelius/icicle_frag_a|b|c   what it breaks into (tip, chunk, sliver)

Model space (blocks, K = 1, shown at scale 1): +z = the tip, like the Brittle
shard. Built the way Brittle is (an opaque spine inside a translucent pale
shell, a small spur crystal leaning off the base), but as a real faceted
mesh: a blunt bevelled rear, a broad six-sided shoulder, then a long taper to
a needle point, the rings turned against each other so the facets run
diagonally. No boxes, no steps.

    py -3 borelius_icicle.py <abs preview.png>
"""
import math, sys
from . import bmesh
from .bmesh import Material, Model, add, sub, mul, norm, cross, dot, length, lerp

NS = 'helios'
K = 1.0

FROST = (242, 251, 255)   # the Cryo palette (same five as Brittle)
PALE = (191, 234, 255)
CYAN = (121, 213, 245)
ICE = (69, 154, 199)
DEEP = (40, 107, 150)
WHITE = (255, 255, 255)

L = 1.6
Z0, Z1 = -L / 2, L / 2
# stylised light: facets are coloured by where they face in the crystal's own
# space (it rolls freely, so nothing is pre-compensated for one pose)
LIGHT = norm((0.45, 0.8, 0.15))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def mixc(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ------------------------------------------------------------------ materials
def shell_paint(base, tipc, streak, streak_a, alpha, tip_alpha):
    """Lighter toward the tip, thin diagonal frost striations, a brighter and
    denser point."""
    def paint(ctx):
        p = ctx['p3']
        f = (p[2] - Z0) / L
        col = mixc(base, tipc, smooth((f - 0.3) / 0.7) * 0.8)
        a = alpha + (tip_alpha - alpha) * smooth((f - 0.55) / 0.45)
        ang = math.degrees(math.atan2(p[1], p[0]))
        s = (ang / 120.0 + p[2] * 1.5) % 1.0
        if s < 0.07:
            col, a = mixc(col, streak, 0.6), max(a, streak_a)
        return (col[0], col[1], col[2], a)
    return paint


def core_paint(rear, mid, tipc):
    def paint(ctx):
        f = (ctx['p3'][2] - Z0) / L
        if f < 0.45:
            return mixc(rear, mid, smooth(f / 0.45))
        return mixc(mid, tipc, smooth((f - 0.45) / 0.55))
    return paint


def materials(lit):
    M = {}
    edge = (255, 255, 255, 255) if lit else (246, 253, 255, 240)
    if lit:
        tones = {'lit': (FROST, 205), 'mid': (mixc(PALE, FROST, 0.45), 185), 'shade': (mixc(CYAN, PALE, 0.35), 195)}
        streak, streak_a = WHITE, 250
    else:
        tones = {'lit': (mixc(PALE, FROST, 0.5), 156), 'mid': (mixc(PALE, CYAN, 0.55), 132), 'shade': (mixc(CYAN, ICE, 0.45), 190)}
        streak, streak_a = FROST, 215
    for name, (base, alpha) in tones.items():
        tipc = WHITE if lit else FROST
        M[name] = Material(f'ic_{name}_{int(lit)}', base, edge=edge, edge_px=1.0, density=32,
                           paint=shell_paint(base, tipc, streak, streak_a, alpha, min(255, alpha + 60)), alpha=alpha)
    if lit:
        M['core'] = Material('ic_core_1', CYAN, density=32, paint=core_paint(CYAN, (170, 240, 255), WHITE))
    else:
        M['core'] = Material('ic_core_0', CYAN, density=32, paint=core_paint(ICE, CYAN, FROST))
    M['spur'] = Material(f'ic_spur_{int(lit)}', mixc(PALE, FROST, 0.5), edge=edge, edge_px=1.0, density=32,
                         alpha=205 if lit else 170)
    return M


# ------------------------------------------------------------------ geometry
def ring(z, a, b, twist, n=6, off=(0.0, 0.0)):
    return [(off[0] + a * math.cos(math.radians(twist + 360.0 * j / n)),
             off[1] + b * math.sin(math.radians(twist + 360.0 * j / n)), z) for j in range(n)]


def facet(m, pts, mats, inside, edges=None):
    """One planar facet, wound outward; its material by where it faces."""
    n = bmesh.normal_of(pts)
    cen = mul(bmesh.add_all(pts), 1.0 / len(pts))
    k = len(pts)
    if dot(n, sub(cen, inside)) < 0:
        pts = list(reversed(pts))
        n = mul(n, -1)
        if edges:
            edges = tuple(edges[(k - 2 - j) % k] for j in range(k))
    if isinstance(mats, dict):
        d = dot(n, LIGHT)
        mat = mats['lit'] if d > 0.38 else (mats['mid'] if d > -0.3 else mats['shade'])
    else:
        mat = mats
    m.poly(pts, mat, edges)


def band(m, A, B, mats, rim=False, split=True):
    """Facets between two rings. A twisted band is split into triangles along
    the same diagonal everywhere, so the ridges run one way round the crystal."""
    n = len(A)
    inside = mul(add(bmesh.add_all(A), bmesh.add_all(B)), 1.0 / (2 * n))
    for j in range(n):
        a0, a1, b0, b1 = A[j], A[(j + 1) % n], B[j], B[(j + 1) % n]
        if split:
            # lines: a0-a1 (the ring: a rim where asked) and the long ridge a1-b1;
            # the diagonal a0-b1 shows only as a change of tone between two facets
            facet(m, [a0, a1, b1], mats, inside, (1 if rim else 0, 1, 0))
            facet(m, [a0, b1, b0], mats, inside, (0, 0, 0))
        else:
            facet(m, [a0, a1, b1, b0], mats, inside, (1 if rim else 0, 0, 0, 1))


def cone(m, A, tip, mats, edges=(0, 0, 1)):
    n = len(A)
    inside = lerp(mul(bmesh.add_all(A), 1.0 / n), tip, 0.25)
    for j in range(n):
        facet(m, [A[j], A[(j + 1) % n], tip], mats, inside, edges)


def spike(m, base, axis, length_, radius, mats, sides=4, flat=0.75, rot=0.0, shoulder=0.4):
    a = norm(axis)
    ref = (0, 1, 0) if abs(a[1]) < 0.9 else (1, 0, 0)
    e1 = norm(cross(ref, a))
    e2 = cross(a, e1)
    def rg(c, r):
        return [add(c, add(mul(e1, math.cos(math.radians(rot + 360.0 * j / sides)) * r * flat),
                           mul(e2, math.sin(math.radians(rot + 360.0 * j / sides)) * r))) for j in range(sides)]
    r0 = rg(base, radius * 0.8)
    r1 = rg(add(base, mul(a, length_ * shoulder)), radius)
    tip = add(base, mul(a, length_))
    band(m, r0, r1, mats, split=False)
    cone(m, r1, tip, mats)
    cone(m, list(reversed(r0)), sub(base, mul(a, radius * 0.5)), mats, edges=None)


def icicle_model(lit=False):
    M = materials(lit)
    m = Model(K)
    # ---- the spine first (opaque; the shell is drawn over it): a diamond
    c0 = ring(-0.46, 0.115, 0.085, 0, 4)
    c1 = ring(-0.05, 0.10, 0.07, 22, 4)
    c2 = ring(0.34, 0.05, 0.036, 45, 4)
    cone(m, list(reversed(c0)), (0, 0, -0.68), M['core'], edges=None)
    band(m, c0, c1, M['core'])
    band(m, c1, c2, M['core'])
    cone(m, c2, (0, 0, 0.72), M['core'], edges=None)
    # ---- the shell: blunt bevelled rear, broad shoulder, long tapered point
    apex = (0.03, -0.02, Z0)
    r1 = ring(-0.64, 0.19, 0.14, 0)
    r2 = ring(-0.42, 0.275, 0.20, 6)            # 0.55 across: the broad upper section
    r3 = ring(-0.06, 0.235, 0.165, 22)
    r4 = ring(0.36, 0.125, 0.088, 40)
    tip = (0, 0, Z1)
    cone(m, list(reversed(r1)), apex, M, edges=(1, 0, 0))
    band(m, r1, r2, M)
    band(m, r2, r3, M, rim=True)
    band(m, r3, r4, M)
    cone(m, r4, tip, M)
    # ---- a spur crystal leaning off the shoulder, one side only (as on Brittle)
    spike(m, (0.17, 0.03, -0.46), (0.5, 0.16, 0.85), 0.36, 0.055, M['spur'], sides=4, rot=20)
    return m


def fragment_model(kind):
    M = materials(False)
    frag = {k: M[k].variant(M[k].name + '_f', alpha=min(255, M[k].alpha + 45)) for k in ('lit', 'mid', 'shade')}
    for k in frag:
        base = frag[k].base
        frag[k].paint = (lambda b, al: (lambda ctx: (b[0], b[1], b[2], al)))(base, frag[k].alpha)
    m = Model(K)
    if kind == 'a':
        # the broken-off point
        r0 = ring(-0.24, 0.105, 0.075, 10, 5)
        r1 = ring(-0.04, 0.085, 0.06, 28, 5)
        band(m, r0, r1, frag)
        cone(m, r1, (0.01, 0, 0.30), frag)
        cone(m, list(reversed(r0)), (0.04, 0.03, -0.20), frag, edges=(1, 0, 0))
    elif kind == 'b':
        # an angular chunk of the shoulder
        r0 = ring(-0.15, 0.12, 0.085, 0, 4)
        r1 = ring(0.06, 0.10, 0.11, 35, 4, off=(0.02, 0.01))
        band(m, r0, r1, frag)
        cone(m, r1, (-0.03, 0.02, 0.19), frag)
        cone(m, list(reversed(r0)), (0.02, -0.02, -0.19), frag, edges=(1, 0, 0))
    else:
        # a thin sliver
        r0 = ring(-0.05, 0.085, 0.022, 0, 3)
        cone(m, r0, (0.02, 0, 0.17), frag)
        cone(m, list(reversed(r0)), (-0.02, 0.005, -0.15), frag)
    return m


def all_models():
    return {'borelius/icicle': icicle_model(False), 'borelius/icicle_lit': icicle_model(True),
            'borelius/icicle_frag_a': fragment_model('a'), 'borelius/icicle_frag_b': fragment_model('b'),
            'borelius/icicle_frag_c': fragment_model('c')}


def build(pack):
    atlas = bmesh.Atlas('borelius_icicle')
    ref = f'{NS}:item/borelius_icicle'
    built = {}
    for item_id, m in all_models().items():
        js, tiles = m.build(ref)
        atlas.add(tiles)
        built[item_id] = js
    pack.files[f'assets/{NS}/textures/item/borelius_icicle.png'] = atlas.finish()
    for item_id, js in built.items():
        pack.add_item_model(item_id, js)
    return built


if __name__ == '__main__':
    import render
    from render import Inst, Camera
    from PIL import Image, ImageDraw
    out = sys.argv[1]
    models = all_models()
    ic, lit = models['borelius/icicle'], models['borelius/icicle_lit']
    W, H = 520, 300
    sheet = Image.new('RGB', (W * 3, H * 3), (20, 24, 36))
    d = ImageDraw.Draw(sheet)
    up = render.rot_x(-90)          # tip up (+z -> +y)
    views = [
        ('side', [Inst(ic, R=render.rot_y(90))], Camera('ortho', yaw=0, pitch=0, extent=0.62)),
        ('top', [Inst(ic, R=render.rot_y(90))], Camera('ortho', yaw=0, pitch=89, extent=0.62)),
        ('three-quarter', [Inst(ic, R=render.rot_y(55))], Camera('ortho', yaw=0, pitch=22, extent=0.62)),
        ('from the tip', [Inst(ic)], Camera('ortho', yaw=0, pitch=0, extent=0.32)),
        ('from behind', [Inst(ic)], Camera('ortho', yaw=180, pitch=0, extent=0.32)),
        ('lit (chosen, aiming)', [Inst(lit, R=render.rot_y(90))], Camera('ortho', yaw=0, pitch=0, extent=0.62)),
        ('rolled 90', [Inst(ic, R=bmesh.mm(render.rot_y(90), render.rot_z(90)))], Camera('ortho', yaw=0, pitch=0, extent=0.62)),
        ('fragments a, b, c', [Inst(models['borelius/icicle_frag_a'], R=render.rot_y(70), T=(-0.6, 0, 0)),
                               Inst(models['borelius/icicle_frag_b'], R=render.rot_y(60), T=(0.0, 0, 0)),
                               Inst(models['borelius/icicle_frag_c'], R=render.rot_y(80), T=(0.55, 0, 0))],
         Camera('ortho', yaw=0, pitch=15, extent=0.62)),
        ('beside a player', [Inst(render.player_model(), T=(-0.6, -0.95, 0)), Inst(ic, R=bmesh.mm(render.rot_y(90), render.rot_z(0)), T=(0.75, 0.3, 0))],
         Camera('ortho', yaw=20, pitch=8, extent=1.25)),
    ]
    for i, (name, insts, cam) in enumerate(views):
        im = render.render(insts, cam, W=W, H=H, ss=2, bg=(20, 24, 36))
        sheet.paste(im, ((i % 3) * W, (i // 3) * H))
        d.text(((i % 3) * W + 8, (i // 3) * H + 6), name, fill=(220, 230, 240))
    sheet.save(out)
    n = {k: len(m.polys) for k, m in models.items()}
    print(out, n)
