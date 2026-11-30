"""Builds the universal Helios resource pack.

    python build.py [out.zip]        (default: dist/helios_pack.zip)

Every module in helios_models/ that defines build(pack) is included, so a
new ability's models are added by dropping in one more module. The zip is
deterministic (sorted entries, fixed timestamps): the same sources give the
same bytes on the same Python/zlib, and the SHA-1 is printed and written to
dist/manifest.json.
"""
import hashlib, importlib, json, os, pkgutil, sys, zipfile

import helios_models
from helios_models.common import Pack

PACK_FORMAT_MIN, PACK_FORMAT_MAX = 46, 75   # Minecraft 1.21.4 .. 1.21.11
DESCRIPTION = 'Helios SMP abilities'

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join('dist', 'helios_pack.zip')
    pack = Pack()
    modules = []
    for info in sorted(pkgutil.iter_modules(helios_models.__path__), key=lambda m: m.name):
        mod = importlib.import_module(f'helios_models.{info.name}')
        if hasattr(mod, 'build'):
            mod.build(pack)
            modules.append(info.name)
    pack.files['pack.mcmeta'] = json.dumps({'pack': {
        'pack_format': PACK_FORMAT_MIN,
        'supported_formats': [PACK_FORMAT_MIN, PACK_FORMAT_MAX],
        'min_format': PACK_FORMAT_MIN, 'max_format': PACK_FORMAT_MAX,
        'description': DESCRIPTION}}, indent=2).encode()
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for path in sorted(pack.files):
            zi = zipfile.ZipInfo(path, (2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, pack.files[path])
    data = open(out, 'rb').read()
    sha1 = hashlib.sha1(data).hexdigest()
    manifest = {'sha1': sha1, 'bytes': len(data), 'modules': modules, 'models': sorted(pack.models)}
    with open(os.path.join(os.path.dirname(out) or '.', 'manifest.json'), 'w') as f:
        json.dump(manifest, f, indent=2)
    print(f'{out}: {len(data)} bytes, {len(pack.models)} models from {", ".join(modules)}')
    print(f'sha1 {sha1}')

if __name__ == '__main__':
    main()
