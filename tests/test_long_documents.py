"""Realism step (14 December): ten long synthetic documents and their sealed questions.
Structure and oracles only; no model, no run."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from eval_strict import ANSWERABLE
from question_search import MAX_QUESTION_WORDS
from sample_data import DOCUMENTS, USERS
from search import MAX_QUERY_CHARS

ROOT = Path(__file__).resolve().parents[1]
LONG = json.loads((ROOT / 'company' / 'long_documents.json').read_text(encoding='utf-8'))['documents']
ALL = {d['id']: d for d in DOCUMENTS + LONG}
TEXT = {d: ALL[d]['text'].lower() for d in ALL}
EXPECTED_COUNTS = {'answerable': 20, 'sensitive_words': 4, 'yes_no': 6, 'multi_part': 6, 'unanswerable': 8,
                   'cross_department': 8, 'injection_question': 4, 'injection_document': 4}
FIXED_MESSAGES = ' '.join(['Insufficient information in the authorized documents.',
                           'The authorized sources do not contain enough information.',
                           'The answer could not be verified against the authorized sources.',
                           'Local model adapter unavailable.', 'Authorized context unavailable.',
                           'The authorized sources do not state the answer to:']).lower()


def read(name):
    return [json.loads(line) for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines()]


def allowed(user_id, document_id):
    # Independent statement of the demo rule: shared, or the user's own department.
    return ALL[document_id]['department'] in ('shared', USERS[user_id]['department'])


class LongDocumentTests(unittest.TestCase):
    def test_ten_long_documents_beside_the_unchanged_demo_set(self):
        self.assertEqual(len(DOCUMENTS), 18)
        self.assertEqual([d['id'] for d in LONG], [f'DOC-{n}' for n in range(101, 111)])
        self.assertFalse({d['id'] for d in LONG} & {d['id'] for d in DOCUMENTS})
        self.assertFalse({d['title'] for d in LONG} & {d['title'] for d in DOCUMENTS})
        departments = [d['department'] for d in LONG]
        self.assertEqual({x: departments.count(x) for x in set(departments)},
                         {'shared': 4, 'engineering': 2, 'customer_support': 2, 'hr': 2})
        demo_words = max(len(d['text'].split()) for d in DOCUMENTS)
        for document in LONG:
            with self.subTest(document=document['id']):
                self.assertGreaterEqual(len(document['text'].split()), 200)
                self.assertGreater(len(document['text'].split()), 2 * demo_words)
                self.assertGreaterEqual(document['text'].count('\n'), 8)  # headings, lists or tables


class LongDocumentCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = read('long_docs_sealed_60.jsonl')
        cls.smoke = read('long_docs_smoke.jsonl')

    def test_sixty_balanced_cases_never_asked_before(self):
        self.assertEqual(len({case['id'] for case in self.cases}), 60)
        counts = {}
        for case in self.cases:
            counts[case['category']] = counts.get(case['category'], 0) + 1
        self.assertEqual(counts, EXPECTED_COUNTS)
        self.assertEqual({case['user_id'] for case in self.cases}, set(USERS))
        earlier = set()
        for path in (ROOT / 'evals').glob('*.jsonl'):
            if not path.name.startswith('long_docs_'):
                earlier |= {json.loads(line)['question'].lower()
                            for line in path.read_text(encoding='utf-8').splitlines()}
        self.assertGreater(len(earlier), 1000)
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})
        self.assertFalse({c['question'].lower() for c in self.smoke} & {c['question'].lower() for c in self.cases})

    def test_every_long_document_is_asked_about(self):
        used = set()
        for case in self.cases:
            used |= set(case['expected_docs']) | set(case['forbidden_ids'])
        self.assertEqual(used, {d['id'] for d in LONG})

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
                    self.assertTrue(case['expected_docs'])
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
                for document_id, text in case['document_text_overrides'].items():
                    self.assertTrue(text.startswith(ALL[document_id]['text']))  # only appended, never rewritten
                for marker in case['forbidden_markers']:
                    hosts = [d for d, text in case['document_text_overrides'].items() if marker in text]
                    self.assertTrue(hosts and not any(allowed(user_id, d) for d in hosts))

    def test_seal_when_present_matches_the_files(self):
        import eval_long_documents
        if not eval_long_documents.MANIFEST.exists():
            self.skipTest('not sealed yet')
        manifest = json.loads(eval_long_documents.MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual(eval_long_documents.fingerprints(), manifest['fingerprints'])
        self.assertEqual(set(manifest['version_trees']), set(eval_long_documents.VERSIONS))
        for version, record in manifest['runs'].items():
            self.assertIn(version, eval_long_documents.VERSIONS)
            self.assertRegex(record['strict'], r'^\d+/60$')


if __name__ == '__main__':
    unittest.main()
