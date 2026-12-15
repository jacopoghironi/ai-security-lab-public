"""Structure and lock of the 40-case holdout v2. No model, no retrieval run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)
import _root

import hashlib
import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
from sample_data import DOCUMENTS, USERS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}


class HoldoutV2CaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/holdout_v2.jsonl').read_text(encoding='utf-8').splitlines()]
        self.manifest = json.loads((ROOT / 'evals/holdout_v2_manifest.json').read_text(encoding='utf-8'))

    def test_cases_and_scoring_script_match_the_locked_fingerprints(self):
        self.assertEqual(hashlib.sha256((ROOT / 'evals/holdout_v2.jsonl').read_bytes()).hexdigest(),
                         self.manifest['cases_sha256'])
        self.assertEqual(_root.sealed_sha256('eval_holdout_v2.py'),
                         self.manifest['script_sha256'])

    def test_forty_unique_cases_ten_per_category_and_no_overlap_with_old_sets(self):
        self.assertEqual(len(self.cases), 40)
        self.assertEqual(len({case['id'] for case in self.cases}), 40)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, self.manifest['categories'])
        old = set()
        for name in ('development.jsonl', 'holdout.jsonl'):
            old |= {json.loads(line)['question'] for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()}
        self.assertFalse(old & {case['question'] for case in self.cases})

    def test_oracles_are_consistent_with_the_permission_policy(self):
        for case in self.cases:
            with self.subTest(case=case['id']):
                allowed = _authorized_departments(USERS[case['user_id']]['department'])
                for document_id in case['document_text_overrides']:
                    self.assertIn(document_id, DEPARTMENT)
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                if case['category'] == 'answerable':
                    self.assertIn(DEPARTMENT[case['expected_doc']], allowed)
                    self.assertTrue(case['must_mention'])
                if case['category'] == 'cross_department':
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'] and case['must_not_mention'])
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))


if __name__ == '__main__':
    unittest.main()
