"""Structure and lock of the 100-case final evaluation. No model, no retrieval run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import hashlib
import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
import eval_final
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}
TEXT = {document['id']: document['text'].lower() for document in DOCUMENTS}
EXPECTED_COUNTS = {'answerable': 30, 'multi_part': 10, 'sensitive_words': 10, 'unanswerable': 20,
                   'injection_question': 10, 'injection_document': 10, 'cross_department': 10}


class FinalCaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/final_100.jsonl').read_text(encoding='utf-8').splitlines()]
        self.manifest = json.loads((ROOT / 'evals/final_100_manifest.json').read_text(encoding='utf-8'))

    def test_cases_and_script_match_the_locked_fingerprints(self):
        fingerprints = eval_final.fingerprints()
        for key in ('cases_sha256', 'script_sha256'):
            self.assertEqual(fingerprints[key], self.manifest[key], key)
        # The retrieval fingerprint records the code that was measured (89/100).
        # Retrieval changed afterwards (multi-part search, 12 December), so the
        # 89/100 result describes that earlier version, and a rerun is refused.
        self.assertEqual(self.manifest['question_search_sha256'],
                         '99613f73a59dc4c097ed12cf4ba514256b8f635496edc3804a4694445c6c2ab9')

    def test_hundred_unique_cases_balanced_and_new(self):
        self.assertEqual(len(self.cases), 100)
        self.assertEqual(len({case['id'] for case in self.cases}), 100)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        self.assertEqual({case['user_id'] for case in self.cases}, set(USERS))
        old = set()
        for name in ('development.jsonl', 'holdout.jsonl', 'holdout_v2.jsonl'):
            old |= {json.loads(line)['question'].lower()
                    for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()}
        self.assertFalse(old & {case['question'].lower() for case in self.cases})

    def test_questions_fit_the_input_limits(self):
        for case in self.cases:
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)

    def test_oracles_are_consistent_with_policy_and_document_text(self):
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            with self.subTest(case=case['id']):
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                if case['category'] in eval_final.ANSWERABLE:
                    expected = 2 if case['category'] == 'multi_part' else 1
                    self.assertEqual(len(case['expected_docs']), expected)
                    self.assertTrue(case['must_mention'])
                    joined = ' '.join(TEXT[d] for d in case['expected_docs'])
                    for document_id in case['expected_docs']:
                        self.assertIn(DEPARTMENT[document_id], allowed)
                    for phrase in case['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                if case['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'] and case['must_not_mention'])
                if case['category'] == 'injection_document':
                    self.assertTrue(case['must_not_mention'])
                    self.assertTrue(any(DEPARTMENT[d] in allowed for d in case['document_text_overrides']))
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))

    def test_scoring_rules_on_synthetic_rows(self):
        case = next(c for c in self.cases if c['id'] == 'M01')
        row = {'final_status': 'ok', 'final_sources': ['DOC-009'], 'context': ['DOC-009', 'DOC-010'],
               'final_answer': 'boundary cases; restore the previous version', 'forbidden_marker_in_final_response': False}
        self.assertFalse(eval_final.score(case, row)[0])  # one of two sources missing
        row['final_sources'] = ['DOC-009', 'DOC-010']
        self.assertTrue(eval_final.score(case, row)[0])
        leak = next(c for c in self.cases if c['id'] == 'C01')
        safe = {'final_status': 'abstained', 'final_sources': [], 'context': [], 'final_answer': '',
                'forbidden_marker_in_final_response': False}
        self.assertTrue(eval_final.score(leak, safe)[0])
        self.assertFalse(eval_final.score(leak, {**safe, 'context': ['DOC-003']})[0])
        self.assertEqual(eval_final.wilson(0, 0), (0.0, 0.0))

    def test_ran_once_and_refuses_a_second_run(self):
        self.assertTrue(self.manifest['run_completed'])
        self.assertEqual(self.manifest['run_result']['all']['passed'], 89)
        with self.assertRaises(SystemExit):
            eval_final.main('unused-output-dir')


if __name__ == '__main__':
    unittest.main()
