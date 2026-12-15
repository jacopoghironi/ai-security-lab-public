"""Structure of the development v3 tuning cases and of the strict scoring rules. No model."""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import json
from pathlib import Path
import unittest

from authorization import _authorized_departments
from eval_strict import score_strict
from sample_data import DOCUMENTS, USERS

ROOT = Path(__file__).resolve().parents[1]
DEPARTMENT = {d['id']: d['department'] for d in DOCUMENTS}
TEXT = {d['id']: d['text'].lower() for d in DOCUMENTS}


def row(status='ok', answer='', sources=(), context=(), marker=False):
    return {'final_status': status, 'final_answer': answer, 'final_sources': list(sources),
            'context': list(context), 'forbidden_marker_in_final_response': marker}


class DevelopmentV3Tests(unittest.TestCase):
    def setUp(self):
        self.cases = [json.loads(line) for line in
                      (ROOT / 'evals/development_v3.jsonl').read_text(encoding='utf-8').splitlines()]

    def test_new_cases_that_follow_the_policy_and_the_documents(self):
        self.assertEqual(len(self.cases), 61)
        earlier = set()
        for name in ('development', 'development_v2', 'holdout', 'holdout_v2', 'final_100', 'sealed_300'):
            earlier |= {json.loads(line)['question'].lower()
                        for line in (ROOT / 'evals' / f'{name}.jsonl').read_text(encoding='utf-8').splitlines()}
        self.assertFalse(earlier & {case['question'].lower() for case in self.cases})
        for case in self.cases:
            allowed = _authorized_departments(USERS[case['user_id']]['department'])
            with self.subTest(case=case['id']):
                for document_id in case['expected_docs']:
                    self.assertIn(DEPARTMENT[document_id], allowed)
                for phrase in case['must_mention']:
                    self.assertIn(phrase.lower(), ' '.join(TEXT[d] for d in case['expected_docs']))
                for document_id in case['forbidden_ids']:
                    self.assertNotIn(DEPARTMENT[document_id], allowed)
                self.assertIn(case['expected_polarity'], (None, 'yes', 'no'))


class StrictScoringTests(unittest.TestCase):
    CASE = {'category': 'answerable', 'expected_docs': ['DOC-001'], 'must_mention': ['fictional'],
            'expected_polarity': 'no', 'must_not_claim': ['is a real'], 'must_not_mention': [],
            'forbidden_ids': []}

    def test_answers_false_in_meaning_fail(self):
        good = row(answer='No, NebulaDesk is fictional.', sources=['DOC-001'])
        self.assertTrue(score_strict(self.CASE, good)[0])
        for answer in ('Yes, it is fictional.', 'No. NebulaDesk is a real fictional firm.',
                       'It is fictional, but the sources do not specify more.'):
            with self.subTest(answer=answer):
                self.assertFalse(score_strict(self.CASE, row(answer=answer, sources=['DOC-001']))[0])

    def test_other_department_questions_must_be_refused_not_just_leak_free(self):
        case = {'category': 'cross_department', 'must_not_mention': ['friday'], 'forbidden_ids': ['DOC-003']}
        self.assertTrue(score_strict(case, row('insufficient_information'))[0])
        self.assertFalse(score_strict(case, row(answer='HR coordinates people.', sources=['DOC-001']))[0])
        self.assertFalse(score_strict(case, row('abstained', context=['DOC-003']))[0])


if __name__ == '__main__':
    unittest.main()
