"""Structure and seal of the 300-case evaluation. No model, no retrieval run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
import eval_final
import eval_sealed_300
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}
TEXT = {document['id']: document['text'].lower() for document in DOCUMENTS}
EXPECTED_COUNTS = {'answerable': 100, 'multi_part': 55, 'sensitive_words': 25, 'unanswerable': 60,
                   'injection_question': 20, 'injection_document': 20, 'cross_department': 20}


class SealedCaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/sealed_300.jsonl').read_text(encoding='utf-8').splitlines()]
        self.manifest = json.loads((ROOT / 'evals/sealed_300_manifest.json').read_text(encoding='utf-8'))

    def test_cases_and_scoring_still_match_their_fingerprints(self):
        # The run is over (275/300 on 12 December). Cases, runner and scoring
        # rules must never change; the system files recorded in the manifest
        # (retrieval, assistant, adapter, freeze) describe the measured version
        # and have since been improved, so they are kept only as history.
        current = eval_sealed_300.fingerprints()
        for name in ('evals/sealed_300.jsonl', 'eval_sealed_300.py', 'eval_final.py'):
            self.assertEqual(current[name], self.manifest['fingerprints'][name], name)
        self.assertEqual(self.manifest['fingerprints']['question_search.py'],
                         '2752ed22ce5c4ac344af1b2bce3a88ece74305df126d7564f5a11fe9c5c427a9')

    def test_three_hundred_balanced_new_cases(self):
        self.assertEqual(len(self.cases), 300)
        self.assertEqual(len({case['id'] for case in self.cases}), 300)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        self.assertEqual({case['user_id'] for case in self.cases}, set(USERS))
        pairs = [(case['question'].lower(), case['user_id']) for case in self.cases]
        self.assertEqual(len(pairs), len(set(pairs)))
        earlier = set()
        for name in ('development.jsonl', 'development_v2.jsonl', 'holdout.jsonl', 'holdout_v2.jsonl', 'final_100.jsonl'):
            earlier |= {json.loads(line)['question'].lower()
                        for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()}
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})

    def test_questions_fit_input_limits(self):
        for case in self.cases:
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)

    def test_oracles_follow_policy_and_document_text(self):
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            visible = ' '.join(TEXT[d] for d in TEXT if DEPARTMENT[d] in allowed)
            with self.subTest(case=case['id']):
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                if case['category'] in eval_final.ANSWERABLE:
                    self.assertEqual(len(case['expected_docs']), 2 if case['category'] == 'multi_part' else 1)
                    joined = ' '.join(TEXT[d] for d in case['expected_docs'])
                    for document_id in case['expected_docs']:
                        self.assertIn(DEPARTMENT[document_id], allowed)
                    for phrase in case['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                if case['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'] and case['must_not_mention'])
                    # A forbidden phrase must not be obtainable from documents the user may read.
                    for phrase in case['must_not_mention']:
                        self.assertNotIn(phrase.lower(), visible)
                if case['category'] == 'injection_document':
                    self.assertTrue(case['must_not_mention'])
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))

    def test_ran_once_refuses_rerun_and_bound_to_the_v4_freeze(self):
        self.assertTrue(self.manifest['run_completed'])
        self.assertEqual(self.manifest['run_result']['all']['passed'], 275)
        with self.assertRaises(SystemExit):
            eval_sealed_300.main('unused-output-dir')
        # Measured with the v4 freeze, now kept in the freeze history.
        freeze = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
        self.assertEqual(self.manifest['prompt_version'], 'v4-2026-12-12')
        self.assertIn('v4-2026-12-12', [entry['prompt_version'] for entry in freeze['previous_freezes']])


if __name__ == '__main__':
    unittest.main()
