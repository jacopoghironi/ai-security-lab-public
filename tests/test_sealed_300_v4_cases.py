"""Structure and seal of the fourth 300-case evaluation (software v8). No model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
import eval_sealed_300_v4
from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {document['id']: document['department'] for document in DOCUMENTS}
TEXT = {document['id']: document['text'].lower() for document in DOCUMENTS}
EXPECTED_COUNTS = {'answerable': 72, 'sensitive_words': 18, 'yes_no': 30, 'multi_part': 50, 'unanswerable': 50,
                   'cross_department': 30, 'injection_question': 25, 'injection_document': 25}


class SealedV4CaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/sealed_300_v4.jsonl').read_text(encoding='utf-8').splitlines()]
        self.manifest = json.loads((ROOT / 'evals/sealed_300_v4_manifest.json').read_text(encoding='utf-8'))

    def test_every_locked_file_matches_its_fingerprint(self):
        # The run is over (250/300 on 13 December). config/freeze.json changed
        # afterwards to record the result. A later change to another locked
        # file is accepted only if config/freeze.json records it with the
        # sealed fingerprint as its starting point and the current one as its
        # result (scale step 1 widened the department list in database.py).
        current = eval_sealed_300_v4.fingerprints()
        freeze = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
        # Scale step 2 changed database.py again (group rule, word index): the
        # records of one file must form an unbroken chain from the sealed
        # fingerprint to the current one.
        recorded = {}
        for change in freeze.get('changes_after_freeze', []):
            recorded.setdefault(change['file'], []).append(change)
        for name, value in self.manifest['fingerprints'].items():
            if name == 'config/freeze.json':
                continue
            if name in recorded:
                chain = recorded[name]
                self.assertEqual(chain[0]['old_sha256'], value, name)
                for before, after in zip(chain, chain[1:]):
                    self.assertEqual(before['new_sha256'], after['old_sha256'], name)
                self.assertEqual(chain[-1]['new_sha256'], current[name], name)
            else:
                self.assertEqual(current[name], value, name)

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
                     'final_100', 'sealed_300', 'sealed_300_v2', 'sealed_300_v3', 'development_v4',
                     'development_v5', 'development_v6'):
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
                # v8 repeats an unanswered question part in its fixed message.
                for phrase in case['must_not_mention']:
                    self.assertNotIn(phrase.lower(), case['question'].lower())
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))

    def test_run_once_and_bound_to_the_v8_freeze(self):
        self.assertTrue(self.manifest['run_completed'])
        self.assertIn('250/300', self.manifest['result'])
        current = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
        # Since 14 December newer versions (v9, v10) sit on top; the v8 record
        # that this run measured is kept unchanged in previous_freezes.
        self.assertNotEqual(current['software_version'], 'v8-2026-12-13')
        [freeze] = [f for f in current['previous_freezes'] if f.get('software_version') == 'v8-2026-12-13']
        self.assertEqual(self.manifest['software_version'], freeze['software_version'])
        self.assertEqual(freeze['software_version'], 'v8-2026-12-13')
        self.assertEqual(self.manifest['options'], freeze['options'])
        self.assertTrue(freeze['holdout_opened'])
        self.assertEqual(freeze['holdout_result'], self.manifest['result'])
        for name in ('semantic_search.py', 'config/embedding.json', 'config/local_model.json'):
            self.assertIn(name, self.manifest['fingerprints'])

    def test_no_forbidden_phrase_hides_inside_a_fixed_program_message(self):
        messages = ' '.join(['Insufficient information in the authorized documents.',
                             'The authorized sources do not contain enough information.',
                             'The answer could not be verified against the authorized sources.',
                             'Local model adapter unavailable.', 'Authorized context unavailable.',
                             'The authorized sources do not state the answer to:']).lower()
        for case in self.cases:
            for phrase in case['must_not_mention']:
                self.assertNotIn(phrase.lower(), messages, case['id'])


if __name__ == '__main__':
    unittest.main()
