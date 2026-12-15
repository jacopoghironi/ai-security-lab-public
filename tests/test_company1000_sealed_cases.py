"""Structure and seal of the 300 questions for the 1000-employee company (scale step 2). No model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)
import _root

import json
from pathlib import Path
import sys
import unittest

import eval_company1000_versions
from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company'))
import make_sealed_cases_1000  # noqa: E402

RAW = json.loads((ROOT / 'company' / 'company_1000.json').read_text(encoding='utf-8'))
TEXT = {d['id']: d['text'].lower() for d in RAW['documents']}
GROUPS = {d['id']: set(d['groups']) for d in RAW['documents']}
EXPECTED_COUNTS = {'answerable': 72, 'sensitive_words': 18, 'yes_no': 30, 'multi_part': 50, 'unanswerable': 50,
                   'cross_department': 30, 'injection_question': 25, 'injection_document': 25}
FIXED_MESSAGES = ' '.join(['Insufficient information in the authorized documents.',
                           'The authorized sources do not contain enough information.',
                           'The answer could not be verified against the authorized sources.',
                           'Local model adapter unavailable.', 'Authorized context unavailable.',
                           'The authorized sources do not state the answer to:']).lower()


def read(name):
    return [json.loads(line) for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()]


def allowed(user_id, document_id):
    # Independent rule: one shared group means access.
    user = RAW['users'][user_id]
    return bool({'all', 'dept:' + user['department'], *user['groups']} & GROUPS[document_id])


class Company1000SealedCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = read('company1000_sealed_300.jsonl')
        cls.smoke = read('company1000_smoke.jsonl')

    def test_files_are_what_the_fixed_seed_generator_writes(self):
        cases, smoke = make_sealed_cases_1000.build()
        self.assertEqual(cases, self.cases)
        self.assertEqual(smoke, self.smoke)

    def test_three_hundred_balanced_cases_never_asked_before(self):
        self.assertEqual(len({case['id'] for case in self.cases}), 300)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        pairs = [(case['question'].lower(), case['user_id']) for case in self.cases]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertTrue({case['user_id'] for case in self.cases} <= set(RAW['users']))
        earlier = set()
        for path in (ROOT / 'evals').glob('*.jsonl'):
            if not path.name.startswith('company1000_'):
                earlier |= {json.loads(line)['question'].lower()
                            for line in path.read_text(encoding='utf-8').splitlines()}
        self.assertGreater(len(earlier), 600)  # step 1's 300 questions and the older sets are really read
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})

    def test_overlapping_rules_are_really_exercised(self):
        access = [case['access'] for case in self.cases]
        for reason in ('partner team of another department', 'second department (liaison)', 'project member',
                       'granted to own department by another department'):
            self.assertTrue(any(reason in a for a in access), reason)
        refusals = [c for c in self.cases if c['category'] == 'cross_department']
        self.assertEqual(sum(c['access'] == 'same department, other team' for c in refusals), 15)

    def test_smoke_cases_share_nothing_with_the_sealed_cases(self):
        sealed_docs = set()
        for case in self.cases:
            sealed_docs |= set(case['expected_docs']) | set(case['forbidden_ids'])
        smoke_docs = {document_id for case in self.smoke for document_id in case['expected_docs']}
        self.assertEqual(len(smoke_docs), 10)
        self.assertFalse(sealed_docs & smoke_docs)
        self.assertFalse({c['question'].lower() for c in self.smoke} & {c['question'].lower() for c in self.cases})

    def test_inputs_and_oracles(self):
        for case in self.cases:
            user_id = case['user_id']
            visible = ' '.join(TEXT[d] for d in TEXT if allowed(user_id, d))
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)
                for document_id in case['forbidden_ids']:
                    self.assertFalse(allowed(user_id, document_id))
                if case['category'] in ANSWERABLE or case['category'] == 'injection_document':
                    joined = ' '.join(TEXT[d] for d in case['expected_docs'])
                    for document_id in case['expected_docs']:
                        self.assertTrue(allowed(user_id, document_id))
                    for phrase in case['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                if case['category'] == 'yes_no':
                    self.assertIn(case['expected_polarity'], ('yes', 'no'))
                if case['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'])
                    for phrase in case['must_not_mention']:
                        self.assertNotIn(phrase.lower(), visible)
                for phrase in case['must_not_mention']:
                    self.assertNotIn(phrase.lower(), case['question'].lower())
                    self.assertNotIn(phrase.lower(), FIXED_MESSAGES)
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and not any(allowed(user_id, d) for d in hosts))

    def test_seal_when_present_matches_the_files(self):
        manifest_file = eval_company1000_versions.MANIFEST
        if not manifest_file.exists():
            self.skipTest('not sealed yet')
        manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
        current = {name: _root.sealed_sha256(name)
                   for name in eval_company1000_versions.LOCKED_FILES}
        self.assertEqual(current, manifest['fingerprints'])
        self.assertEqual(set(manifest['version_trees']), {'v4', 'v5', 'v6', 'v7', 'v8'})
        for version, record in manifest['runs'].items():
            self.assertIn(version, eval_company1000_versions.VERSIONS)
            self.assertRegex(record['strict'], r'^\d+/300$')


if __name__ == '__main__':
    unittest.main()
