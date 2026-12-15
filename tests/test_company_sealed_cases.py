"""Structure and seal of the 300 company questions (scale step 1). No model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import sys
import unittest

from authorization import _authorized_departments
from company_data import load_company
import eval_company_versions
from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company'))
import make_sealed_cases  # noqa: E402

USERS, DOCUMENTS = load_company()
DEPARTMENT = {d['id']: d['department'] for d in DOCUMENTS}
TEXT = {d['id']: d['text'].lower() for d in DOCUMENTS}
EXPECTED_COUNTS = {'answerable': 72, 'sensitive_words': 18, 'yes_no': 30, 'multi_part': 50, 'unanswerable': 50,
                   'cross_department': 30, 'injection_question': 25, 'injection_document': 25}
FIXED_MESSAGES = ' '.join(['Insufficient information in the authorized documents.',
                           'The authorized sources do not contain enough information.',
                           'The answer could not be verified against the authorized sources.',
                           'Local model adapter unavailable.', 'Authorized context unavailable.',
                           'The authorized sources do not state the answer to:']).lower()


def read(name):
    return [json.loads(line) for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()]


class CompanySealedCaseTests(unittest.TestCase):
    def setUp(self):
        self.cases = read('company_sealed_300.jsonl')
        self.smoke = read('company_smoke.jsonl')
        self.manifest = json.loads(eval_company_versions.MANIFEST.read_text(encoding='utf-8'))

    def test_files_are_what_the_fixed_seed_generator_writes(self):
        cases, smoke = make_sealed_cases.build()
        self.assertEqual(cases, self.cases)
        self.assertEqual(smoke, self.smoke)

    def test_three_hundred_balanced_new_cases(self):
        self.assertEqual(len({case['id'] for case in self.cases}), 300)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        pairs = [(case['question'].lower(), case['user_id']) for case in self.cases]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertTrue({case['user_id'] for case in self.cases} <= set(USERS))
        earlier = set()
        for path in (ROOT / 'evals').glob('*.jsonl'):
            # company_*: this step's own files; company1000_*: written later (scale step 2).
            if not path.name.startswith(('company_', 'company1000_')):
                earlier |= {json.loads(line)['question'].lower()
                            for line in path.read_text(encoding='utf-8').splitlines()}
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})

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
                for phrase in case['must_not_mention']:
                    self.assertNotIn(phrase.lower(), case['question'].lower())
                    self.assertNotIn(phrase.lower(), FIXED_MESSAGES)
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and all(DEPARTMENT[d] not in allowed for d in hosts))

    def test_sealed_files_and_version_copies_are_fingerprinted(self):
        self.assertEqual(eval_company_versions.fingerprints(), self.manifest['fingerprints'])
        self.assertEqual(self.manifest['versions'], eval_company_versions.VERSIONS)
        self.assertEqual(set(self.manifest['version_trees']), {'v4', 'v5', 'v6', 'v7', 'v8'})
        for version, record in self.manifest['runs'].items():
            self.assertIn(version, eval_company_versions.VERSIONS)
            self.assertRegex(record['strict'], r'^\d+/300$')


if __name__ == '__main__':
    unittest.main()
