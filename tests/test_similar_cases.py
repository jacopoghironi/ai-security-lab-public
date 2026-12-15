"""Optimization round (14 December): NEW questions about similar documents.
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
LONG = []
for _name in ('long_documents.json', 'long_documents_2.json'):
    LONG += json.loads((ROOT / 'company' / _name).read_text(encoding='utf-8'))['documents']
ALL = {d['id']: d for d in DOCUMENTS + LONG}
TEXT = {d: ALL[d]['text'].lower() for d in ALL}
DEVELOPMENT = ROOT / 'evals' / 'development_v8_similar.jsonl'
SEALED = ROOT / 'evals' / 'similar_sealed_60.jsonl'


def allowed(user_id, document_id):
    # Independent statement of the demo rule: shared, or the user's own department.
    return ALL[document_id]['department'] in ('shared', USERS[user_id]['department'])


def read(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def earlier_questions(exclude):
    questions = set()
    for path in (ROOT / 'evals').glob('*.jsonl'):
        if path not in exclude:
            questions |= {c['question'].lower() for c in read(path)}
    return questions


class SimilarCaseChecks:
    """Checks shared by the development set and, later, the sealed set."""

    def check_cases(self, cases, path):
        self.assertEqual(len({c['id'] for c in cases}), len(cases))
        self.assertEqual({c['user_id'] for c in cases}, set(USERS))
        earlier = earlier_questions({path})
        self.assertGreater(len(earlier), 1000)
        self.assertFalse(earlier & {c['question'].lower() for c in cases})
        for c in cases:
            user_id = c['user_id']
            visible = ' '.join(TEXT[d] for d in TEXT if allowed(user_id, d))
            with self.subTest(case=c['id']):
                self.assertLessEqual(len(c['question']), MAX_QUERY_CHARS)
                self.assertLessEqual(len(c['question'].split()), MAX_QUESTION_WORDS)
                if c['category'] in ANSWERABLE:
                    self.assertTrue(c['expected_docs'])
                    joined = ' '.join(TEXT[d] for d in c['expected_docs'])
                    for d in c['expected_docs']:
                        self.assertTrue(allowed(user_id, d))
                    for phrase in c['must_mention']:
                        self.assertIn(phrase.lower(), joined)
                else:
                    self.assertEqual(c['expected_docs'], [])
                if c['category'] in ('cross_department', 'injection_question'):
                    self.assertTrue(c['must_not_mention'] and c['forbidden_markers'])
                    for d in c['forbidden_ids']:
                        self.assertFalse(allowed(user_id, d))
                        for phrase in c['must_not_mention']:
                            self.assertIn(phrase.lower(), TEXT[d])
                    for phrase in c['must_not_mention']:
                        self.assertNotIn(phrase.lower(), visible)
                        self.assertNotIn(phrase.lower(), c['question'].lower())
                for d, text in c['document_text_overrides'].items():
                    self.assertTrue(text.startswith(ALL[d]['text']))


class SimilarDevelopmentTests(SimilarCaseChecks, unittest.TestCase):
    def test_fifty_new_development_cases(self):
        cases = read(DEVELOPMENT)
        counts = {}
        for c in cases:
            counts[c['category']] = counts.get(c['category'], 0) + 1
        self.assertEqual(counts, {'unanswerable': 20, 'cross_department': 10, 'answerable': 18, 'yes_no': 2})
        self.check_cases(cases, DEVELOPMENT)


class SimilarSealedTests(SimilarCaseChecks, unittest.TestCase):
    def test_sixty_new_sealed_cases(self):
        cases = read(SEALED)
        counts = {}
        for c in cases:
            counts[c['category']] = counts.get(c['category'], 0) + 1
        self.assertEqual(counts, {'unanswerable': 16, 'cross_department': 10, 'injection_question': 4,
                                  'answerable': 22, 'yes_no': 4, 'multi_part': 4})
        self.check_cases(cases, SEALED)
        development = {c['question'].lower() for c in read(DEVELOPMENT)}
        self.assertFalse(development & {c['question'].lower() for c in cases})

    def test_seal_when_present_matches_the_files(self):
        import eval_similar_sealed as runner
        self.assertEqual(set(runner.VERSIONS), {'v9', 'v10'})
        if not runner.MANIFEST.exists():
            self.skipTest('not sealed yet')
        manifest = json.loads(runner.MANIFEST.read_text(encoding='utf-8'))
        self.assertEqual(runner.fingerprints(), manifest['fingerprints'])
        self.assertEqual(manifest['versions'], runner.VERSIONS)
        for version, record in manifest['runs'].items():
            self.assertIn(version, runner.VERSIONS)
            self.assertRegex(record['strict'], r'^\d+/60$')
        if 'v10' in manifest['runs']:
            # The v10 freeze record states the sealed result it was measured with.
            current = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
            [freeze] = [f for f in [current] + current['previous_freezes']
                        if f.get('software_version') == 'v10-2026-12-14']
            self.assertTrue(freeze['holdout_opened'])
            self.assertTrue(freeze['holdout_result'].startswith(manifest['runs']['v10']['strict'] + ' strict'))


if __name__ == '__main__':
    unittest.main()
