"""Shared helpers for every Helios model module.

A module adds files to a Pack: item model definitions (assets/helios/items),
models (assets/helios/models/item) and textures. Model geometry is written in
BLOCKS around the model origin; to_units() converts it to model units.
"""
import json, math, struct, zlib

NAMESPACE = 'helios'

def rad(d):
    return d * math.pi / 180

def norm(v):
    l = math.sqrt(sum(a * a for a in v))
    return tuple(a / l for a in v)

def dot(a, b):
    return sum(x * y for x, y in zip(a, b))

# The game's level lighting, as the client applies it to every item and
# block model (com.mojang.blaze3d.platform.Lighting + shaders/include/light.glsl):
# 0.4 ambient + 0.6 x the two fixed world lights. `shade: false` does not
# change this for entities, so it is the floor every pack colour must allow for.
GAME_LIGHT_0 = norm((0.2, 1.0, -0.7))
GAME_LIGHT_1 = norm((-0.2, 1.0, 0.7))

def game_light(n):
    return min(1.0, (max(0.0, dot(GAME_LIGHT_0, n)) + max(0.0, dot(GAME_LIGHT_1, n))) * 0.6 + 0.4)

FACE_NORMALS = {'south': (0, 0, 1), 'north': (0, 0, -1), 'east': (1, 0, 0),
                'west': (-1, 0, 0), 'up': (0, 1, 0), 'down': (0, -1, 0)}


class Atlas:
    """A small texture of flat colour swatches (2x2 texels each)."""

    def __init__(self, name, size=64):
        self.name, self.size, self.grid = name, size, size // 2
        self.swatches = []

    def uv(self, rgba):
        rgba = tuple(int(round(c)) for c in rgba)
        if len(rgba) == 3:
            rgba += (255,)
        if rgba not in self.swatches:
            self.swatches.append(rgba)
        i = self.swatches.index(rgba)
        assert i < self.grid * self.grid, 'atlas full'
        col, row = i % self.grid, i // self.grid
        s = 16 / self.size
        return [round((col * 2 + 0.5) * s, 4), round((row * 2 + 0.5) * s, 4),
                round((col * 2 + 1.5) * s, 4), round((row * 2 + 1.5) * s, 4)]

    def texture_ref(self):
        return f'{NAMESPACE}:item/{self.name}'

    def png(self):
        w = h = self.size
        px = [(255, 255, 255, 255)] * (w * h)
        for i, rgba in enumerate(self.swatches):
            col, row = i % self.grid, i // self.grid
            for dy in range(2):
                for dx in range(2):
                    px[(row * 2 + dy) * w + col * 2 + dx] = rgba
        raw = b''.join(b'\x00' + bytes(c for x in range(w) for c in px[y * w + x]) for y in range(h))
        def chunk(t, d):
            return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


class Pack:
    def __init__(self):
        self.files = {}
        self.models = []

    def add_texture(self, atlas):
        self.files[f'assets/{NAMESPACE}/textures/item/{atlas.name}.png'] = atlas.png()

    def add_item_model(self, item_id, model):
        """item_id like 'rupture/c3' -> item model helios:rupture/c3."""
        for e in model['elements']:
            for a in range(3):
                assert -16 <= e['from'][a] <= 32 and -16 <= e['to'][a] <= 32, (item_id, e)
        self.files[f'assets/{NAMESPACE}/models/item/{item_id}.json'] = json.dumps(model, separators=(',', ':')).encode()
        self.files[f'assets/{NAMESPACE}/items/{item_id}.json'] = json.dumps(
            {'model': {'type': 'minecraft:model', 'model': f'{NAMESPACE}:item/{item_id}'}}).encode()
        self.models.append(f'{NAMESPACE}:{item_id}')
