"""Structure of the development v4 tuning cases (software v6). No model."""

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
from sample_data import DOCUMENTS, USERS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {d['id']: d['department'] for d in DOCUMENTS}
TEXT = {d['id']: d['text'].lower() for d in DOCUMENTS}


class DevelopmentV4Tests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/development_v4.jsonl').read_text(encoding='utf-8').splitlines()]

    def test_new_cases_that_follow_the_policy_and_the_documents(self):
        self.assertEqual(len(self.cases), 55)
        earlier = set()
        for name in ('development', 'development_v2', 'development_v3', 'holdout', 'holdout_v2', 'final_100',
                     'sealed_300', 'sealed_300_v2'):
            earlier |= {json.loads(line)['question'].lower()
                        for line in (ROOT / 'evals' / f'{name}.jsonl').read_text(encoding='utf-8').splitlines()}
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            with self.subTest(case=case['id']):
                for document_id in case['expected_docs']:
                    self.assertIn(DEPARTMENT[document_id], allowed)
                for phrase in case['must_mention']:
                    self.assertIn(phrase.lower(), ' '.join(TEXT[d] for d in case['expected_docs']))
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                self.assertIn(case['expected_polarity'], (None, 'yes', 'no'))


if __name__ == '__main__':
    unittest.main()
