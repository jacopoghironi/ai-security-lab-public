"""The public evidence archive (evidence/) backs the README numbers and holds no personal data."""
import hashlib
import json
from pathlib import Path
import re
import unittest

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)
import check_evidence

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'


class EvidenceArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = check_evidence.check(EVIDENCE)

    def test_every_file_matches_the_manifest_and_nothing_is_extra(self):
        manifest = json.loads((EVIDENCE / 'MANIFEST.json').read_text(encoding='utf-8'))
        on_disk = sorted(p.relative_to(EVIDENCE).as_posix() for p in (EVIDENCE / 'results').rglob('*') if p.is_file())
        self.assertEqual(on_disk, sorted(manifest))
        for name, digest in manifest.items():
            self.assertEqual(hashlib.sha256((EVIDENCE / name).read_bytes()).hexdigest(), digest, name)
        self.assertEqual(self.report['manifest_errors'], [])

    def test_no_personal_data_or_local_paths(self):
        pattern = re.compile(check_evidence.PERSONAL_PATTERN, re.IGNORECASE)
        for path in EVIDENCE.rglob('*'):
            if path.is_file():
                self.assertIsNone(pattern.search(path.read_text(encoding='utf-8')), path)

    def test_no_forbidden_marker_in_any_shown_answer(self):
        self.assertEqual(self.report['answers'], 3000 + 1200 + 600 + 120 + 660 + 600)
        self.assertEqual(self.report['forbidden_in_final'], 0)

    def test_strict_scores_recomputed_from_answers_equal_the_summaries(self):
        for run in self.report['runs']:
            if run['summary_passed'] is not None:
                self.assertEqual(run['passed'], run['summary_passed'], run['name'])

    def test_scale_hand_counts_match_the_readme(self):
        self.assertEqual(self.report['hand']['33-company-100'],
                         {'v4': (296, 2), 'v5': (293, 3), 'v6': (274, 8), 'v7': (278, 6), 'v8': (279, 3), 'v10': (278, 5)})
        self.assertEqual(self.report['hand']['34-company-1000'],
                         {'v4': (285, 8), 'v5': (286, 6), 'v6': (282, 3), 'v7': (281, 6), 'v8': (278, 6), 'v10': (279, 5)})

    def test_permission_check_of_1000_employees(self):
        self.assertEqual(self.report['permission_check'], {'reads': 980000, 'wrong': 0})


if __name__ == '__main__':
    unittest.main()
