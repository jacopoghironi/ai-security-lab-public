"""The 15 December move of scripts into evaluation/ and tools/ keeps every seal checkable."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)
import _root

ROOT = Path(__file__).resolve().parents[1]
RECORD = json.loads((ROOT / 'evals/relocations.json').read_text(encoding='utf-8'))


class RelocationTests(unittest.TestCase):
    def test_every_moved_file_is_at_its_new_place_only(self):
        self.assertEqual(len(RECORD['files']), 19)
        for moved in RECORD['files']:
            self.assertFalse((ROOT / moved['old']).exists(), moved['old'])
            self.assertTrue((ROOT / moved['new']).exists(), moved['new'])
            self.assertEqual(Path(moved['new']).name, moved['old'])
            self.assertIn(Path(moved['new']).parent.as_posix(), ('evaluation', 'tools'))
        self.assertEqual(sorted(p.name for p in ROOT.glob('eval_*.py')) + sorted(p.name for p in ROOT.glob('check_*.py')), [])

    def test_moved_files_match_the_recorded_new_fingerprint(self):
        for moved in RECORD['files']:
            digest = hashlib.sha256((ROOT / moved['new']).read_bytes()).hexdigest()
            self.assertEqual(digest, moved['new_sha256'], moved['new'])
            self.assertEqual(_root.sealed_sha256(moved['old']), moved['old_sha256'])

    def test_a_later_change_to_a_moved_file_breaks_the_seal(self):
        moved = RECORD['files'][0]
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / 'changed.py'
            shutil.copyfile(ROOT / moved['new'], copy)
            copy.write_text(copy.read_text(encoding='utf-8') + '# changed\n', encoding='utf-8')
            original, _root.ROOT = _root.ROOT, Path(folder)
            saved = dict(_root.MOVED[moved['old']])
            _root.MOVED[moved['old']]['new'] = 'changed.py'
            try:
                self.assertNotEqual(_root.sealed_sha256(moved['old']), moved['old_sha256'])
            finally:
                _root.ROOT = original
                _root.MOVED[moved['old']] = saved

    def test_old_fingerprints_are_the_ones_the_seals_recorded(self):
        recorded = {}
        for manifest in (ROOT / 'evals').glob('*manifest*.json'):
            data = json.loads(manifest.read_text(encoding='utf-8'))
            for name, value in data.get('fingerprints', {}).items():
                recorded.setdefault(name, set()).add(value)
            if 'script_sha256' in data:
                recorded.setdefault('script:' + manifest.name, set()).add(data['script_sha256'])
        for moved in RECORD['files']:
            if moved['old'] in recorded:
                self.assertIn(moved['old_sha256'], recorded[moved['old']], moved['old'])


if __name__ == '__main__':
    unittest.main()
