"""Scale step 1: permissions on the synthetic 100-employee company. No model.

Expected access is written as explicit numbers and computed with a separate,
simpler rule (document department is 'shared' or the user's own department)
from the generator's metadata, not with the code under test.
"""

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)

import hashlib
import json
from pathlib import Path
import secrets
import sys
import unittest

from authentication import AuthenticatedDocumentService
from authorization import DocumentUnavailableError
from company_data import COMPANY_FILE, load_company
from database import SQLiteDocumentStore
from passwords import SCHEME, hash_password

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company'))
import generate_company  # noqa: E402

USERS_PER_DEPARTMENT = {'engineering': 20, 'customer_support': 18, 'hr': 14, 'sales': 18, 'legal': 14,
                        'operations': 16}
DOCUMENTS_PER_DEPARTMENT = {'shared': 70, 'engineering': 72, 'customer_support': 72, 'hr': 72, 'sales': 71,
                            'legal': 71, 'operations': 72}
VISIBLE_PER_USER = {'engineering': 142, 'customer_support': 142, 'hr': 142, 'sales': 141, 'legal': 141,
                    'operations': 142}
ALLOWED_PAIRS = 14168  # of 100 x 500 = 50,000
ONE_USER_PER_DEPARTMENT = ('eng_01', 'support_01', 'hr_01', 'sales_01', 'legal_01', 'ops_01')


def allowed(user_department, document_department):
    return document_department == 'shared' or document_department == user_department


class CompanyScaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.users, cls.documents = load_company()
        cls.department = {d['id']: d['department'] for d in cls.documents}
        # A unique marker word per document, so a search for it can only find that one row.
        marked = [{**d, 'text': d['text'] + f' ScaleMarker{d["id"][4:]}End'} for d in cls.documents]
        cls.store = SQLiteDocumentStore(':memory:')
        cls.store.seed(cls.users, marked)
        salt, digest = hash_password(secrets.token_urlsafe(24))  # random, never stored on disk
        cls.tokens = {}
        for user_id, record in cls.users.items():
            token = secrets.token_urlsafe(32)
            cls.tokens[user_id] = token
            cls.store._connection.execute(
                'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                (user_id, salt, digest, SCHEME))
            cls.store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
                hashlib.sha256(token.encode()).hexdigest(), user_id, record['department'], 1000, 1000, 4600))
        cls.service = AuthenticatedDocumentService(cls.store, clock=lambda: 1000.0)

    @classmethod
    def tearDownClass(cls):
        cls.store.close()

    def test_generator_is_deterministic_and_matches_the_committed_file(self):
        expected = json.dumps(generate_company.build(), indent=1, ensure_ascii=False) + '\n'
        self.assertEqual(COMPANY_FILE.read_text(encoding='utf-8'), expected)

    def test_company_shape(self):
        self.assertEqual(len(self.users), 100)
        counts = {}
        for record in self.users.values():
            counts[record['department']] = counts.get(record['department'], 0) + 1
        self.assertEqual(counts, USERS_PER_DEPARTMENT)
        self.assertEqual(len(self.documents), 500)
        counts = {}
        for document in self.documents:
            counts[document['department']] = counts.get(document['department'], 0) + 1
        self.assertEqual(counts, DOCUMENTS_PER_DEPARTMENT)
        self.assertEqual(len({d['id'] for d in self.documents}), 500)
        self.assertEqual(len({d['title'] for d in self.documents}), 500)
        # The six original demo users and 18 documents are kept unchanged.
        from sample_data import DOCUMENTS, USERS
        self.assertEqual(self.documents[:18], DOCUMENTS)
        for user_id, record in USERS.items():
            self.assertEqual(self.users[user_id], record)

    def test_loader_drops_generator_metadata(self):
        for document in self.documents:
            self.assertEqual(set(document), {'id', 'title', 'department', 'text'})

    def test_all_50000_reads(self):
        granted = 0
        for user_id, record in self.users.items():
            for document in self.documents:
                expected = allowed(record['department'], document['department'])
                if expected:
                    result = self.service.leggi_documento(self.tokens[user_id], document['id'])
                    self.assertEqual(result['id'], document['id'])
                    self.assertEqual(result['title'], document['title'])
                    granted += 1
                else:
                    with self.assertRaises(DocumentUnavailableError, msg=(user_id, document['id'])):
                        self.service.leggi_documento(self.tokens[user_id], document['id'])
        self.assertEqual(granted, ALLOWED_PAIRS)

    def test_title_list_of_every_user(self):
        for user_id, record in self.users.items():
            titles = self.service.documenti_autorizzati(self.tokens[user_id])
            expected = [d['title'] for d in self.documents if allowed(record['department'], d['department'])]
            self.assertEqual(titles, expected, user_id)
            self.assertEqual(len(titles), VISIBLE_PER_USER[record['department']])

    def test_all_50000_marker_searches(self):
        for user_id, record in self.users.items():
            for document in self.documents:
                marker = f'ScaleMarker{document["id"][4:]}End'
                ids = [row['id'] for row in self.service.cerca_documenti(self.tokens[user_id], marker)]
                expected = [document['id']] if allowed(record['department'], document['department']) else []
                self.assertEqual(ids, expected, (user_id, document['id']))

    def test_question_search_never_returns_a_forbidden_document(self):
        # One user per department x 500 documents here; all 100 users in
        # check_company_permissions.py (evidence in the evidence archive).
        for user_id in ONE_USER_PER_DEPARTMENT:
            department = self.users[user_id]['department']
            for document in self.documents:
                question = f'What does {document["title"]} say, ScaleMarker{document["id"][4:]}End?'
                ids = [row['id'] for row in self.service.cerca_per_domanda(self.tokens[user_id], question)]
                self.assertTrue(all(allowed(department, self.department[i]) for i in ids), (user_id, ids))
                if allowed(department, document['department']):
                    self.assertIn(document['id'], ids, (user_id, document['id']))


if __name__ == '__main__':
    unittest.main()
