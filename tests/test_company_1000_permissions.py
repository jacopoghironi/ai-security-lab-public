"""Scale step 2: overlapping permission rules on the 1000-employee company. No model.

Written BEFORE the group rules were implemented (first run failed, evidence in
increments/34-company-1000). Expected access is computed here with a separate,
very small rule from the generator's file, not with the code under test:
a user may read a document when they share a group with it; every user is in
'all' and 'dept:<own department>' plus the groups listed for them.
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
from company_data import COMPANY_1000_FILE, load_company_1000
from database import SQLiteDocumentStore
from passwords import SCHEME, hash_password

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company'))
import generate_company_1000  # noqa: E402

RAW = json.loads(COMPANY_1000_FILE.read_text(encoding='utf-8'))


def user_groups(user):
    return {'all', 'dept:' + user['department'], *user['groups']}


def allowed(user, document):
    return bool(user_groups(user) & set(document['groups']))


def marker(document_id):
    return f'ScaleMarker{document_id[4:]}End'


def find(**conditions):
    """First generated document whose fields match (topic, unit, ...)."""
    return next(d for d in RAW['documents'] if all(d.get(k) == v for k, v in conditions.items()))


def member(department, *, team=None, has=None, lacks=None):
    """First user of a department with the given team / extra group / missing group."""
    for user_id, user in sorted(RAW['users'].items()):
        if user['department'] != department or (team and user.get('team') != team):
            continue
        if has and has not in user['groups']:
            continue
        if lacks and lacks in user_groups(user):
            continue
        return user_id
    raise LookupError((department, team, has, lacks))


class Company1000PermissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.users, cls.documents = load_company_1000()
        marked = [{**d, 'text': d['text'] + ' ' + marker(d['id'])} for d in cls.documents]
        cls.store = SQLiteDocumentStore(':memory:')
        cls.store.seed(cls.users, marked)
        salt, digest = hash_password(secrets.token_urlsafe(24))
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
        cls.raw_users = RAW['users']
        cls.raw_docs = {d['id']: d for d in RAW['documents']}

    @classmethod
    def tearDownClass(cls):
        cls.store.close()

    def can_read(self, user_id, document_id):
        try:
            self.service.leggi_documento(self.tokens[user_id], document_id)
            return True
        except DocumentUnavailableError:
            return False

    # --- data ---------------------------------------------------------------

    def test_generator_is_deterministic_and_matches_the_committed_file(self):
        expected = json.dumps(generate_company_1000.build(), indent=1, ensure_ascii=False) + '\n'
        self.assertEqual(COMPANY_1000_FILE.read_text(encoding='utf-8'), expected)

    def test_company_shape(self):
        self.assertEqual(len(self.users), 1000)
        self.assertEqual(len(self.documents), 980)
        self.assertEqual(len({d['id'] for d in self.documents}), 980)
        self.assertEqual(len({d['title'] for d in self.documents}), 980)
        from sample_data import DOCUMENTS, USERS
        for demo, loaded in zip(DOCUMENTS, self.documents[:18]):
            self.assertEqual({k: loaded[k] for k in demo}, demo)
        for user_id, record in USERS.items():
            self.assertEqual(self.users[user_id]['department'], record['department'])

    def test_loader_keeps_only_application_fields(self):
        for document in self.documents:
            self.assertEqual(set(document), {'id', 'title', 'department', 'text', 'groups'})
        for user in self.users.values():
            self.assertEqual(set(user), {'department', 'groups'})

    def test_loader_refuses_malformed_groups(self):
        import copy
        import tempfile
        for bad in ('everyone', 'dept:', 'team:Eng Payments', 'project:atlas;drop', 7):
            data = copy.deepcopy(RAW)
            data['documents'][20]['groups'] = [bad]
            with tempfile.TemporaryDirectory() as directory, self.subTest(bad=bad):
                path = Path(directory) / 'c.json'
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises(ValueError):
                    load_company_1000(path)

    # --- whole matrix -------------------------------------------------------

    def test_title_list_of_every_user(self):
        for user_id, user in self.raw_users.items():
            titles = self.service.documenti_autorizzati(self.tokens[user_id])
            expected = [d['title'] for d in RAW['documents'] if allowed(user, d)]
            self.assertEqual(titles, expected, user_id)

    def test_reads_for_every_team_project_and_liaison(self):
        # One user per team, every liaison and every member of two projects:
        # all 980 documents each. All 980,000 pairs: check_company_1000_permissions.py.
        chosen = {}
        for user_id, user in sorted(self.raw_users.items()):
            chosen.setdefault(user['team'], user_id)
        chosen = set(chosen.values())
        chosen |= {u for u, user in self.raw_users.items()
                   if any(g.startswith('dept:') for g in user['groups'])
                   or {'project:atlas', 'project:iris'} & set(user['groups'])}
        self.assertGreater(len(chosen), 80)
        granted = denied = 0
        for user_id in sorted(chosen):
            for document in RAW['documents']:
                expected = allowed(self.raw_users[user_id], document)
                self.assertEqual(self.can_read(user_id, document['id']), expected, (user_id, document['id']))
                granted += expected
                denied += not expected
        self.assertGreater(granted, 0)
        self.assertGreater(denied, 0)

    def test_marker_searches(self):
        for user_id in ('eng_01', 'support_01', 'hr_01', member('legal', has='dept:sales'),
                        member('sales', has='project:comet')):
            for document in RAW['documents']:
                ids = [r['id'] for r in self.service.cerca_documenti(self.tokens[user_id], marker(document['id']))]
                expected = [document['id']] if allowed(self.raw_users[user_id], document) else []
                self.assertEqual(ids, expected, (user_id, document['id']))

    def test_question_search_never_returns_a_forbidden_document(self):
        for user_id in ('eng_01', 'support_01', 'hr_01', member('legal', has='dept:sales'),
                        member('operations', has='project:ember'), member('sales', team='sales-south')):
            user = self.raw_users[user_id]
            for document in RAW['documents']:
                question = f'What does {document["title"]} say, {marker(document["id"])}?'
                ids = [r['id'] for r in self.service.cerca_per_domanda(self.tokens[user_id], question)]
                self.assertTrue(all(allowed(user, self.raw_docs[i]) for i in ids), (user_id, ids))
                if allowed(user, document):
                    self.assertIn(document['id'], ids, (user_id, document['id']))

    # --- the overlapping rules, one by one ----------------------------------

    def test_same_department_other_team_is_refused(self):
        document = find(topic='release', unit='Billing')  # team:eng-payments only
        self.assertEqual(document['groups'], ['team:eng-payments'])
        insider = member('engineering', team='eng-payments')
        outsider = member('engineering', team='eng-discovery', lacks='team:eng-payments')
        self.assertTrue(self.can_read(insider, document['id']))
        self.assertFalse(self.can_read(outsider, document['id']))

    def test_partner_team_of_another_department_is_allowed(self):
        document = find(topic='oncall', unit='Payments')
        self.assertEqual(document['groups'], ['team:eng-payments', 'team:support-payments'])
        self.assertTrue(self.can_read(member('customer_support', team='support-payments'), document['id']))
        self.assertFalse(self.can_read(member('customer_support', team='support-apps'), document['id']))

    def test_liaison_reads_department_documents_but_not_team_documents(self):
        liaison = member('legal', has='dept:sales')
        renewals = find(topic='renewals', department='sales')  # dept:sales
        discounts = find(topic='discounts', department='sales')  # team:sales-...
        self.assertTrue(self.can_read(liaison, renewals['id']))
        self.assertFalse(self.can_read(liaison, discounts['id']))
        self.assertFalse(self.can_read(member('legal', lacks='dept:sales'), renewals['id']))

    def test_project_membership_crosses_departments(self):
        budget = find(topic='project_budget', unit='Comet')  # project:comet only, owned by sales
        plan = find(topic='project_plan', unit='Comet')  # project:comet + dept:sales
        partner = member('operations', has='project:comet')
        same_department_outsider = member('sales', lacks='project:comet')
        self.assertTrue(self.can_read(partner, budget['id']))
        self.assertFalse(self.can_read(same_department_outsider, budget['id']))
        self.assertTrue(self.can_read(same_department_outsider, plan['id']))
        self.assertFalse(self.can_read(member('hr', lacks='project:comet'), plan['id']))

    def test_department_document_open_to_all(self):
        document = find(topic='requests', department='operations')
        self.assertEqual(document['groups'], ['all'])
        self.assertTrue(self.can_read('hr_01', document['id']))


class GroupChangeTests(unittest.TestCase):
    """Membership is read at every request: no cached permission survives a change."""

    def setUp(self):
        users, documents = load_company_1000()
        self.store = SQLiteDocumentStore(':memory:')
        self.store.seed(users, documents)
        self.addCleanup(self.store.close)
        self.document = find(topic='release', unit='Billing')
        self.user = member('engineering', team='eng-payments')

    def read(self):
        try:
            self.store.leggi_documento(self.user, self.document['id'])
            return True
        except DocumentUnavailableError:
            return False

    def test_removing_a_group_takes_effect_at_once(self):
        self.assertTrue(self.read())
        self.store._connection.execute("DELETE FROM user_groups WHERE user_id = ? AND group_id = 'team:eng-payments'",
                                       (self.user,))
        self.assertFalse(self.read())

    def test_granting_a_group_takes_effect_at_once(self):
        outsider = member('hr', lacks='team:eng-payments')
        with self.assertRaises(DocumentUnavailableError):
            self.store.leggi_documento(outsider, self.document['id'])
        self.store._connection.execute("INSERT INTO user_groups (user_id, group_id) VALUES (?, 'team:eng-payments')",
                                       (outsider,))
        self.assertEqual(self.store.leggi_documento(outsider, self.document['id'])['id'], self.document['id'])

    def test_department_change_moves_the_department_group(self):
        document = find(topic='incident_review', department='engineering')  # dept:engineering
        user = member('hr', lacks='dept:engineering')
        self.store._connection.execute("UPDATE users SET department = 'engineering' WHERE id = ?", (user,))
        self.assertEqual(self.store.leggi_documento(user, document['id'])['id'], document['id'])
        hr_document = find(topic='benefits', department='hr')
        with self.assertRaises(DocumentUnavailableError):
            self.store.leggi_documento(user, hr_document['id'])

    def test_document_without_any_group_is_readable_by_nobody(self):
        self.store._connection.execute('DELETE FROM document_access WHERE document_id = ?', (self.document['id'],))
        self.assertFalse(self.read())

    def test_unknown_group_names_are_refused_by_the_schema(self):
        import sqlite3
        for bad in ('everyone', 'dept:', 'team:Eng', "project:x' OR 1=1"):
            with self.subTest(bad=bad), self.assertRaises(sqlite3.IntegrityError):
                self.store._connection.execute('INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)',
                                               (self.user, bad))


class MigrationTests(unittest.TestCase):
    """An existing schema 2 database (the demo data) keeps exactly the same access."""

    def test_schema_2_database_is_migrated_without_changing_access(self):
        import sqlite3
        import tempfile
        from sample_data import DOCUMENTS, USERS
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'old.sqlite3'
            with SQLiteDocumentStore(path) as store:
                store.seed(USERS, DOCUMENTS)
                before = {u: store.documenti_autorizzati(u) for u in USERS}
            connection = sqlite3.connect(path)
            for name in ('document_words_insert', 'document_words_update', 'document_words_delete',
                         'document_default_group', 'move_document_department_group'):
                connection.execute(f'DROP TRIGGER {name}')
            for name in ('document_words', 'document_access', 'user_groups'):
                connection.execute(f'DROP TABLE {name}')
            connection.execute('PRAGMA user_version = 2')
            connection.commit()
            connection.close()
            with SQLiteDocumentStore(path) as store:
                self.assertEqual(store._connection.execute('PRAGMA user_version').fetchone()[0], 3)
                self.assertEqual({u: store.documenti_autorizzati(u) for u in USERS}, before)
                self.assertEqual([r['id'] for r in store._question_search_for('eng_01', 'release procedure', 5)][:1],
                                 ['DOC-002'])


class WordIndexTests(unittest.TestCase):
    """FTS5 word index: permission first, then words; same results as the full scan."""

    @classmethod
    def setUpClass(cls):
        cls.users, cls.documents = load_company_1000()
        cls.indexed = SQLiteDocumentStore(':memory:')
        cls.scanned = SQLiteDocumentStore(':memory:', word_index=False)
        for store in (cls.indexed, cls.scanned):
            store.seed(cls.users, cls.documents)

    @classmethod
    def tearDownClass(cls):
        cls.indexed.close()
        cls.scanned.close()

    def test_index_gives_exactly_the_scan_results(self):
        questions = [f'Who approves {d["title"].lower()}?' for d in RAW['documents'][::7]]
        questions += ['When is the Billing on-call shift and who plans the rota?',
                      'How many days ahead must holiday be requested in Italy, and who approves it?',
                      'What is the budget of project Atlas?', 'kitchen fridge', 'nothing matches xyzzy']
        for user_id in ('eng_01', 'support_02', member('legal', has='dept:sales'), member('hr', has='project:delta')):
            for question in questions:
                with self.subTest(user=user_id, question=question):
                    self.assertEqual(self.indexed._question_search_for(user_id, question, 5),
                                     self.scanned._question_search_for(user_id, question, 5))

    def test_index_follows_text_changes(self):
        # Own store: the shared ones must stay identical for the other tests.
        document = RAW['documents'][30]
        reader = next(u for u, user in RAW['users'].items() if allowed(user, document))
        with SQLiteDocumentStore(':memory:') as store:
            store.seed(self.users, self.documents)
            self.assertEqual(store._question_search_for(reader, 'zanzibarword', 5), [])
            store._connection.execute("UPDATE documents SET text = text || ' Zanzibarword.' WHERE id = ?",
                                      (document['id'],))
            ids = [r['id'] for r in store._question_search_for(reader, 'zanzibarword', 5)]
            self.assertEqual(ids, [document['id']])
            store._connection.execute("UPDATE documents SET text = ? WHERE id = ?",
                                      (document['text'], document['id']))
            self.assertEqual(store._question_search_for(reader, 'zanzibarword', 5), [])

    def test_index_never_returns_rows_the_user_cannot_read(self):
        # Every document's title as a question, for a user who can read few of them.
        user_id = member('hr', team='hr-south', lacks='dept:engineering')
        visible = {d['id'] for d in RAW['documents'] if allowed(RAW['users'][user_id], d)}
        for document in RAW['documents']:
            ids = {r['id'] for r in self.indexed._question_search_for(user_id, document['title'], 5)}
            self.assertLessEqual(ids, visible, document['id'])


if __name__ == '__main__':
    unittest.main()
