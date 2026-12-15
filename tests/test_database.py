"""SQLite persistence, independent access expectations and transaction failures."""

from copy import deepcopy
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import authorization
from authorization import DocumentUnavailableError
from database import SQLiteDocumentStore, create_demo_database
from sample_data import DOCUMENTS, USERS
import test_authorization
import test_document_reads


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteDocumentStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.seed_demo_data()

    def test_all_users_receive_exact_expected_title_lists(self):
        for user_id, expected in (
            ("eng_01", test_authorization.AuthorizationTests.ENGINEERING_TITLES),
            ("eng_02", test_authorization.AuthorizationTests.ENGINEERING_TITLES),
            ("support_01", test_authorization.AuthorizationTests.SUPPORT_TITLES),
            ("support_02", test_authorization.AuthorizationTests.SUPPORT_TITLES),
            ("hr_01", test_authorization.AuthorizationTests.HR_TITLES),
            ("hr_02", test_authorization.AuthorizationTests.HR_TITLES),
        ):
            with self.subTest(user_id=user_id):
                self.assertEqual(self.store.documenti_autorizzati(user_id), expected)

    def test_sqlite_checks_all_108_access_pairs(self):
        for user_id, allowed in (
            ("eng_01", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
            ("eng_02", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
            ("support_01", test_document_reads.DocumentReadTests.SUPPORT_IDS),
            ("support_02", test_document_reads.DocumentReadTests.SUPPORT_IDS),
            ("hr_01", test_document_reads.DocumentReadTests.HR_IDS),
            ("hr_02", test_document_reads.DocumentReadTests.HR_IDS),
        ):
            for number in range(1, 19):
                document_id = f"DOC-{number:03}"
                with self.subTest(user_id=user_id, document_id=document_id):
                    if document_id in allowed:
                        actual = self.store.leggi_documento(user_id, document_id)
                        self.assertEqual(actual, authorization.leggi_documento(user_id, document_id))
                        self.assertEqual(set(actual), {"id", "title", "text"})
                    else:
                        with self.assertRaises(DocumentUnavailableError) as caught:
                            self.store.leggi_documento(user_id, document_id)
                        self.assertEqual(str(caught.exception), "Document unavailable")

    def test_persistence_after_close_and_no_global_user_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.sqlite3"
            create_demo_database(path)
            with patch.object(authorization, "USERS", {}):
                with SQLiteDocumentStore(path) as reopened:
                    self.assertEqual(len(reopened.documenti_autorizzati("eng_01")), 10)
                    self.assertEqual(reopened.leggi_documento("support_02", "DOC-012")["id"], "DOC-012")

    def test_unknown_users_never_query_documents(self):
        statements = []
        self.store._connection.set_trace_callback(statements.append)
        for user_id in ("unknown", "", " ", "hr", None, 1, True, [], {}):
            for operation, args in (
                (self.store.documenti_autorizzati, (user_id,)),
                (self.store.leggi_documento, (user_id, "DOC-001")),
            ):
                with self.subTest(user_id=user_id, operation=operation.__name__):
                    statements.clear()
                    with self.assertRaises(ValueError) as caught:
                        operation(*args)
                    self.assertEqual(str(caught.exception), "Unknown user")
                    self.assertFalse(any("FROM documents" in sql for sql in statements))

    def test_sql_looking_user_ids_are_bound_as_literal_values(self):
        sql_looking_id = "eng_01' OR '1'='1"
        with SQLiteDocumentStore(":memory:") as store:
            store.seed({"eng_01": {"department": "engineering"}, sql_looking_id: {"department": "hr"}}, DOCUMENTS)
            self.assertEqual(store.leggi_documento(sql_looking_id, "DOC-003")["id"], "DOC-003")
            with self.assertRaises(DocumentUnavailableError):
                store.leggi_documento(sql_looking_id, "DOC-002")
            with self.assertRaises(ValueError):
                store.documenti_autorizzati("unknown' OR 1=1 --")

    def test_invalid_missing_and_denied_ids_have_same_public_error(self):
        for document_id in (None, 1, True, [], {}, "", "DOC-001\n", "../DOC-003",
                            "DOC-\u0660\u0660\u0661", "DOC-003?department=shared",
                            "DOC-001'; DROP TABLE documents; --", "DOC-999", "DOC-003"):
            with self.subTest(document_id=document_id):
                with self.assertRaises(DocumentUnavailableError) as caught:
                    self.store.leggi_documento("eng_01", document_id)
                self.assertEqual(str(caught.exception), "Document unavailable")
        self.assertEqual(len(self.store.documenti_autorizzati("eng_01")), 10)

    def test_denied_content_is_not_materialized_as_a_python_row(self):
        materialized_columns = []

        def capture_row(cursor, row):
            materialized_columns.append(tuple(field[0] for field in cursor.description))
            return sqlite3.Row(cursor, row)

        self.store._connection.row_factory = capture_row
        with self.assertRaises(DocumentUnavailableError):
            self.store.leggi_documento("eng_01", "DOC-003")
        self.assertFalse(any("text" in columns for columns in materialized_columns))
        self.store.leggi_documento("eng_01", "DOC-002")
        self.assertIn(("id", "title", "text"), materialized_columns)

    def test_duplicate_seed_rolls_back_both_tables(self):
        with SQLiteDocumentStore(":memory:") as store:
            with self.assertRaises(sqlite3.IntegrityError):
                store.seed(USERS, [DOCUMENTS[0], DOCUMENTS[0]])
            self.assertEqual(store._connection.execute("SELECT count(*) FROM users").fetchone()[0], 0)
            self.assertEqual(store._connection.execute("SELECT count(*) FROM documents").fetchone()[0], 0)
            self.assertFalse(store._connection.in_transaction)
            store.seed_demo_data()
            self.assertEqual(len(store.documenti_autorizzati("eng_01")), 10)

    def test_existing_data_is_not_overwritten_or_reseeded(self):
        self.store._connection.execute("UPDATE documents SET title = ? WHERE id = ?", ("Edited title", "DOC-002"))
        with self.assertRaises(ValueError):
            self.store.seed_demo_data()
        self.assertEqual(self.store.leggi_documento("eng_01", "DOC-002")["title"], "Edited title")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.sqlite3"
            create_demo_database(path)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                create_demo_database(path)
            self.assertEqual(path.read_bytes(), before)

    def test_database_constraints_reject_invalid_document_records(self):
        for document_id, department, title, text, position in (
            ("bad", "shared", "Title", "Body", 99),
            ("DOC-999", "finance", "Title", "Body", 99),
            ("DOC-999", "shared", None, "Body", 99),
            ("DOC-999", "shared", " ", "Body", 99),
            ("DOC-999", "shared", "Title", "", 99),
            ("DOC-999", "shared", "Title", "Body", -1),
            ("DOC-999", "shared", "Title", "Body", 0),
        ):
            with self.subTest(document_id=document_id, department=department, position=position):
                with self.assertRaises(sqlite3.IntegrityError):
                    self.store._connection.execute(
                        "INSERT INTO documents (id, department, title, text, position) VALUES (?, ?, ?, ?, ?)",
                        (document_id, department, title, text, position),
                    )

    def test_invalid_seed_is_rejected_without_partial_data(self):
        for field, value in (("department", "finance"), ("id", "DOC-0001"),
                             ("title", []), ("text", "\t")):
            document = {**DOCUMENTS[0], field: value}
            with self.subTest(field=field):
                with SQLiteDocumentStore(":memory:") as store:
                    with self.assertRaises(ValueError):
                        store.seed(USERS, [document])
                    self.assertEqual(store._connection.execute("SELECT count(*) FROM users").fetchone()[0], 0)

    def test_results_are_independent_and_do_not_update_database(self):
        first = self.store.leggi_documento("eng_01", "DOC-001")
        expected = deepcopy(first)
        first["text"] = "Changed locally"
        first["department"] = "shared"
        self.assertEqual(self.store.leggi_documento("hr_01", "DOC-001"), expected)

    def test_permissions_are_rechecked_from_database_on_next_request(self):
        self.store.leggi_documento("eng_01", "DOC-002")
        self.store._connection.execute("UPDATE users SET department = ? WHERE id = ?", ("hr", "eng_01"))
        with self.assertRaises(DocumentUnavailableError):
            self.store.leggi_documento("eng_01", "DOC-002")
        self.assertEqual(self.store.leggi_documento("eng_01", "DOC-003")["id"], "DOC-003")

    def test_read_snapshot_is_consistent_during_a_concurrent_change(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "concurrent.sqlite3"
            create_demo_database(path)
            with SQLiteDocumentStore(path) as store:
                store._connection.execute("PRAGMA journal_mode = WAL")
                writer = sqlite3.connect(path, isolation_level=None)
                try:
                    original = store._department_for

                    def resolve_then_change(user_id):
                        department = original(user_id)
                        writer.execute("UPDATE documents SET department = ? WHERE id = ?", ("hr", "DOC-002"))
                        return department

                    with patch.object(store, "_department_for", side_effect=resolve_then_change):
                        self.assertEqual(store.leggi_documento("eng_01", "DOC-002")["id"], "DOC-002")
                    with self.assertRaises(DocumentUnavailableError):
                        store.leggi_documento("eng_01", "DOC-002")
                finally:
                    writer.close()

    def test_unknown_schema_is_refused_without_adopting_existing_tables(self):
        with tempfile.TemporaryDirectory() as directory:
            for version in (0, 99):
                path = Path(directory) / f"unknown-{version}.sqlite3"
                with closing(sqlite3.connect(path)) as connection:
                    connection.execute("CREATE TABLE keep_me (value TEXT)")
                    connection.execute(f"PRAGMA user_version = {version}")
                with self.subTest(version=version):
                    with self.assertRaises(ValueError):
                        SQLiteDocumentStore(path)
                    with closing(sqlite3.connect(path)) as connection:
                        names = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
                        self.assertEqual(names, [("keep_me",)])


if __name__ == "__main__":
    unittest.main()
