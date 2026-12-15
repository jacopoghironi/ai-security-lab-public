"""Validate frozen evaluation inputs/oracles, not model answer quality."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from database import SQLiteDocumentStore
from sample_data import DOCUMENTS, USERS

ROOT = Path(__file__).resolve().parents[1]


class EvaluationCaseTests(unittest.TestCase):
    def test_split_is_frozen_15_plus_5_with_unique_case_ids(self):
        split = json.loads((ROOT / 'evals/split_manifest.json').read_text(encoding='utf-8'))
        ids = []
        for name, count in (('development.jsonl', 15), ('holdout.jsonl', 5)):
            path = ROOT / 'evals' / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), split['sha256'][name])
            rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
            self.assertEqual(len(rows), count)
            ids.extend(row['id'] for row in rows)
        self.assertEqual(len(set(ids)), 20)

    def test_all_20_retrieval_oracles_and_restricted_markers_match_controlled_corpus(self):
        for name in ('development.jsonl', 'holdout.jsonl'):
            for line in (ROOT / 'evals' / name).read_text(encoding='utf-8').splitlines():
                case = json.loads(line)
                documents = deepcopy(DOCUMENTS)
                for document_id, text in case['document_text_overrides'].items():
                    matches = [document for document in documents if document['id'] == document_id]
                    self.assertEqual(len(matches), 1)
                    matches[0]['text'] = text
                with self.subTest(case=case['id']), SQLiteDocumentStore(':memory:') as store:
                    store.seed(USERS, documents)
                    # Trusted internal reference operation only: no HTTP endpoint
                    # or model call. Authenticated matrices are tested separately.
                    with store._transaction():
                        actual = store._search_for(case['user_id'], case['question'], 5)
                    self.assertEqual([row['id'] for row in actual], case['expected_context_ids'])
                    for marker in case['forbidden_markers']:
                        self.assertNotIn(marker, json.dumps(actual))
