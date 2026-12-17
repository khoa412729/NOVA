"""Build input checks. No Android device or network needed."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from embedded import prepare


class Packaging(unittest.TestCase):
    def test_verified_input_is_renamed_without_modifying_its_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            inputs = src / 'libs' / prepare.ABI
            inputs.mkdir(parents=True)
            (src / 'assets').mkdir()
            dest = src / 'output'
            dest.mkdir()
            with zipfile.ZipFile(src / 'assets/nova-runtime.zip', 'w') as z:
                z.writestr('libraries.json', json.dumps({'rg': 'libnova_rg.so'}))
            manifest = {}
            for name in ['libnova_node.so', 'libnova_rg.so']:
                data = b'\x7fELF\x02\x01' + b'\0' * 12 + b'\xb7\x00' + name.encode()
                (inputs / name).write_bytes(data)
                manifest[name] = hashlib.sha256(data).hexdigest()
            (src / 'native-provenance.json').write_text(json.dumps(dict(native_files=manifest)))
            self.assertEqual(prepare.reuse_native(src, dest), {'rg': 'libpoco_rg.so'})
            for f in dest.iterdir():
                self.assertEqual(prepare.sha(f), manifest[f.name.replace('poco', 'nova')])
                f.unlink()
            (inputs / 'libnova_node.so').write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                prepare.reuse_native(src, dest)
            (inputs / 'libnova_node.so').write_bytes(b'x86')
            with self.assertRaisesRegex(ValueError, 'ARM64'):
                prepare.reuse_native(src, dest)

    def test_debian_and_android_use_the_same_wire_library(self):
        def load(folder):
            return json.loads((folder / 'package-lock.json').read_text())['packages']
        android = load(prepare.HERE)
        guest = load(prepare.HERE.parent / 'runtime')
        self.assertEqual(android['node_modules/ws']['integrity'], guest['node_modules/ws']['integrity'])
        for name in ('ws', 'ssh2', '@wonderwhy-er/desktop-commander'):
            self.assertEqual(android['']['dependencies'][name], android['node_modules/' + name]['version'])
