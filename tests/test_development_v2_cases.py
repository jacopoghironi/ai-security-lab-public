"""Structure of the 40 development v2 cases (tuning set). No model, no retrieval run."""

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}
TEXT = {document['id']: document['text'].lower() for document in DOCUMENTS}


class DevelopmentV2CaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/development_v2.jsonl').read_text(encoding='utf-8').splitlines()]

    def test_forty_cases_no_overlap_with_evaluation_sets(self):
        self.assertEqual(len(self.cases), 40)
        self.assertEqual(len({case['id'] for case in self.cases}), 40)
        sealed = set()
        for name in ('holdout.jsonl', 'holdout_v2.jsonl', 'final_100.jsonl', 'development.jsonl'):
            sealed |= {json.loads(line)['question'].lower()
                       for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()}
        self.assertFalse(sealed & {case['question'].lower() for case in self.cases})

    def test_oracles_follow_policy_and_text(self):
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)
                for document_id in case['expected_docs']:
                    self.assertIn(DEPARTMENT[document_id], allowed)
                joined = ' '.join(TEXT[d] for d in case['expected_docs'])
                for phrase in case['must_mention']:
                    self.assertIn(phrase.lower(), joined)
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)


if __name__ == '__main__':
    unittest.main()
