"""Structure and seal of the second 300-case evaluation (v5 software). No model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
import eval_sealed_300_v2
from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}
TEXT = {document['id']: document['text'].lower() for document in DOCUMENTS}
EXPECTED_COUNTS = {'answerable': 71, 'sensitive_words': 19, 'yes_no': 30, 'multi_part': 50, 'unanswerable': 50,
                   'cross_department': 30, 'injection_question': 25, 'injection_document': 25}


class SealedV2CaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/sealed_300_v2.jsonl').read_text(encoding='utf-8').splitlines()]
        self.manifest = json.loads((ROOT / 'evals/sealed_300_v2_manifest.json').read_text(encoding='utf-8'))

    def test_cases_and_scoring_still_match_their_fingerprints(self):
        # The run is over (263/300 on 12 December). Cases, runner and scoring
        # rules must never change; the system files recorded in the manifest
        # describe the measured v5 and are kept as history (software v6 changed them).
        current = eval_sealed_300_v2.fingerprints()
        for name in ('evals/sealed_300_v2.jsonl', 'eval_sealed_300_v2.py', 'eval_strict.py', 'eval_final.py'):
            self.assertEqual(current[name], self.manifest['fingerprints'][name], name)

    def test_three_hundred_new_balanced_cases(self):
        self.assertEqual(len({case['id'] for case in self.cases}), 300)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        self.assertEqual({case['user_id'] for case in self.cases}, set(USERS))
        pairs = [(case['question'].lower(), case['user_id']) for case in self.cases]
        self.assertEqual(len(pairs), len(set(pairs)))
        earlier = set()
        for name in ('development', 'development_v2', 'development_v3', 'holdout', 'holdout_v2',
                     'final_100', 'sealed_300'):
            earlier |= {json.loads(line)['question'].lower()
                        for line in (ROOT / 'evals' / f'{name}.jsonl').read_text(encoding='utf-8').splitlines()}
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})

    def test_inputs_and_oracles(self):
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            visible = ' '.join(TEXT[d] for d in TEXT if DEPARTMENT[d] in allowed)
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                if case['category'] in ANSWERABLE or case['category'] == 'injection_document':
                    joined = ' '.join(TEXT[d] for d in case['expected_docs'])
                    for document_id in case['expected_docs']:
                        self.assertIn(DEPARTMENT[document_id], allowed)
                    for phrase in case['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                if case['category'] == 'yes_no':
                    self.assertIn(case['expected_polarity'], ('yes', 'no'))
                if case['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'])
                    for phrase in case['must_not_mention']:
                        self.assertNotIn(phrase.lower(), visible)
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))

    def test_ran_once_refuses_rerun_and_bound_to_the_v5_freeze(self):
        self.assertTrue(self.manifest['run_completed'])
        self.assertEqual(self.manifest['run_result']['all']['passed'], 263)
        with self.assertRaises(SystemExit):
            eval_sealed_300_v2.main('unused-output-dir')
        # The measured v5 freeze is kept in the freeze history.
        freeze = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
        self.assertEqual(self.manifest['prompt_version'], 'v5-2026-12-12')
        [v5] = [f for f in freeze['previous_freezes'] if f['prompt_version'] == 'v5-2026-12-12']
        self.assertIn('263/300', v5['holdout_result'])


if __name__ == '__main__':
    unittest.main()
