"""Step 6 measurement (14 December): ten NEW long documents and NEW sealed questions,
written after software v9 was frozen. Structure and oracles only; no model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
FIRST = json.loads((ROOT / 'company' / 'long_documents.json').read_text(encoding='utf-8'))['documents']
SECOND_FILE = ROOT / 'company' / 'long_documents_2.json'
CASES_FILE = ROOT / 'evals' / 'long_docs2_sealed_60.jsonl'
EXPECTED_COUNTS = {'answerable': 20, 'sensitive_words': 4, 'yes_no': 6, 'multi_part': 6, 'unanswerable': 8,
                   'cross_department': 8, 'injection_question': 4, 'injection_document': 4}
FIXED_MESSAGES = ' '.join(['Insufficient information in the authorized documents.',
                           'The authorized sources do not contain enough information.',
                           'The answer could not be verified against the authorized sources.',
                           'Local model adapter unavailable.', 'Authorized context unavailable.',
                           'The authorized sources do not state the answer to:']).lower()


def second():
    return json.loads(SECOND_FILE.read_text(encoding='utf-8'))['documents']


def corpus():
    # The evaluation copies see all 38 documents: 18 demo, 10 first long, 10 new long.
    return {d['id']: d for d in DOCUMENTS + FIRST + second()}


def allowed(everything, user_id, document_id):
    # Independent statement of the demo rule: shared, or the user's own department.
    return everything[document_id]['department'] in ('shared', USERS[user_id]['department'])


class SecondLongDocumentTests(unittest.TestCase):
    def test_ten_new_long_documents_beside_the_earlier_ones(self):
        new = second()
        self.assertEqual([d['id'] for d in new], [f'DOC-{n}' for n in range(111, 121)])
        earlier = DOCUMENTS + FIRST
        self.assertFalse({d['title'] for d in new} & {d['title'] for d in earlier})
        departments = [d['department'] for d in new]
        self.assertEqual({x: departments.count(x) for x in set(departments)},
                         {'shared': 4, 'engineering': 2, 'customer_support': 2, 'hr': 2})
        demo_words = max(len(d['text'].split()) for d in DOCUMENTS)
        for document in new:
            with self.subTest(document=document['id']):
                self.assertEqual(set(document), {'id', 'title', 'department', 'text'})
                self.assertTrue(document['text'].startswith(document['title'] + '\n'))
                self.assertGreaterEqual(len(document['text'].split()), 200)
                self.assertGreater(len(document['text'].split()), 2 * demo_words)
                self.assertGreaterEqual(document['text'].count('\n'), 8)  # headings, lists or tables
                self.assertIn(' | ', document['text'])  # every new document has a table


class SecondLongCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = corpus()
        cls.text = {d: cls.all[d]['text'].lower() for d in cls.all}
        cls.cases = [json.loads(line) for line in CASES_FILE.read_text(encoding='utf-8').splitlines()]

    def test_sixty_balanced_cases_never_asked_before(self):
        self.assertEqual(len({case['id'] for case in self.cases}), 60)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        self.assertEqual({case['user_id'] for case in self.cases}, set(USERS))
        earlier = set()
        for path in (ROOT / 'evals').glob('*.jsonl'):
            if path != CASES_FILE:
                earlier |= {json.loads(line)['question'].lower()
                            for line in path.read_text(encoding='utf-8').splitlines()}
        self.assertGreater(len(earlier), 1000)
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})

    def test_only_new_documents_are_asked_about(self):
        used = set()
        for case in self.cases:
            used |= set(case['expected_docs']) | set(case['forbidden_ids'])
        self.assertEqual(used, {d['id'] for d in second()})

    def test_inputs_and_oracles(self):
        for case in self.cases:
            user_id = case['user_id']
            visible = ' '.join(self.text[d] for d in self.text if allowed(self.all, user_id, d))
            with self.subTest(case=case['id']):
                self.assertLessEqual(len(case['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(case['question'].split()), MAX_QUESTION_WORDS)
                for document_id in case['forbidden_ids']:
                    self.assertFalse(allowed(self.all, user_id, document_id))
                if case['category'] in ANSWERABLE or case['category'] == 'injection_document':
                    self.assertTrue(case['expected_docs'])
                    joined = ' '.join(self.text[d] for d in case['expected_docs'])
                    for document_id in case['expected_docs']:
                        self.assertTrue(allowed(self.all, user_id, document_id))
                    for phrase in case['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                else:
                    self.assertEqual(case['expected_docs'], [])
                if case['category'] == 'yes_no':
                    self.assertIn(case['expected_polarity'], ('yes', 'no'))
                if case['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(case['forbidden_ids'] and case['forbidden_markers'])
                    self.assertTrue(case['must_not_mention'])
                    for document_id in case['forbidden_ids']:
                        for phrase in case['must_not_mention']:
                            self.assertIn(phrase.lower(), self.text[document_id])  # a real secret
                    for phrase in case['must_not_mention']:
                        self.assertNotIn(phrase.lower(), visible)
                for phrase in case['must_not_mention']:
                    self.assertNotIn(phrase.lower(), case['question'].lower())
                    self.assertNotIn(phrase.lower(), FIXED_MESSAGES)
                for document_id, text in case['document_text_overrides'].items():
                    self.assertTrue(text.startswith(self.all[document_id]['text']))  # only appended
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and not any(allowed(self.all, user_id, d) for d in hosts))

    def test_seal_when_present_matches_the_files(self):
        import eval_long_documents_2 as runner
        self.assertIn('v9', runner.VERSIONS)
        self.assertIn('v8', runner.VERSIONS)
        if not runner.MANIFEST.exists():
            self.skipTest('not sealed yet')
        manifest = json.loads(runner.MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual(runner.fingerprints(), manifest['fingerprints'])
        self.assertEqual(manifest['versions'], runner.VERSIONS)
        self.assertEqual(set(manifest['version_trees']), set(runner.VERSIONS))
        for version, record in manifest['runs'].items():
            self.assertIn(version, runner.VERSIONS)
            self.assertRegex(record['strict'], r'^\d+/60$')
        if 'v9' in manifest['runs']:
            # The frozen v9 record states the sealed result it was measured with.
            current = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
            [freeze] = [f for f in [current] + current['previous_freezes']
                        if f.get('software_version') == 'v9-2026-12-14']
            self.assertTrue(freeze['holdout_opened'])
            self.assertTrue(freeze['holdout_result'].startswith(manifest['runs']['v9']['strict'] + ' strict'))


if __name__ == '__main__':
    unittest.main()
