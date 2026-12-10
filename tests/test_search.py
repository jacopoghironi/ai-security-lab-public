"""Authorized lexical retrieval: independent expectations and boundary checks."""

import hashlib
import secrets
import sqlite3
import unittest
from unittest.mock import patch

import database
from authentication import AuthenticatedDocumentService, AuthenticationRequiredError
from database import SQLiteDocumentStore
from passwords import SCHEME, hash_password
from search import InvalidSearchError
import test_document_reads


TEST_PASSWORD = "Synthetic search fixture passphrase"


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.credential = hash_password(TEST_PASSWORD)

    def setUp(self):
        self.store = SQLiteDocumentStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.seed_demo_data()
        self.now = 1000.0
        self.app = AuthenticatedDocumentService(
            self.store, clock=lambda: self.now, absolute_timeout=120, idle_timeout=30,
        )
        self.tokens = {}
        # Test-only session fixtures avoid repeating the expensive password KDF
        # in every retrieval test. The complete matrix below uses real login.
        for user, department in (("eng_01", "engineering"), ("eng_02", "engineering"),
                                 ("support_01", "customer_support"), ("support_02", "customer_support"),
                                 ("hr_01", "hr"), ("hr_02", "hr")):
            salt, digest = self.credential
            self.store._connection.execute(
                "INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)",
                (user, salt, digest, SCHEME),
            )
            token = secrets.token_urlsafe(32)
            self.tokens[user] = token
            self.store._connection.execute(
                "INSERT INTO sessions VALUES (?,?,?,?,?,?)",
                (hashlib.sha256(token.encode()).hexdigest(), user, department, 1000, 1000, 1120),
            )

    def search(self, query, user="eng_01", **kwargs):
        return self.app.cerca_documenti(self.tokens[user], query, **kwargs)

    def edit(self, document_id, *, title="Fixture title", text="Fixture body"):
        self.store._connection.execute(
            "UPDATE documents SET title = ?, text = ? WHERE id = ?", (title, text, document_id),
        )

    def test_allowed_release_and_denied_hr_keyword(self):
        self.assertIn("DOC-002", [row["id"] for row in self.search("release")])
        self.assertEqual(self.search("release", "hr_01"), [])
        self.assertEqual([row["id"] for row in self.search("Friday", "hr_01")], ["DOC-003"])
        self.assertEqual(self.search("Friday"), [])

    def test_all_108_pairs_through_real_logins_and_unique_search_markers(self):
        for number in range(1, 19):
            document_id = f"DOC-{number:03}"
            self.store._connection.execute(
                "UPDATE documents SET text = text || ? WHERE id = ?",
                (f" UniqueMarker{number:03}End", document_id),
            )
        for user, allowed in (("eng_01", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
                              ("eng_02", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
                              ("support_01", test_document_reads.DocumentReadTests.SUPPORT_IDS),
                              ("support_02", test_document_reads.DocumentReadTests.SUPPORT_IDS),
                              ("hr_01", test_document_reads.DocumentReadTests.HR_IDS),
                              ("hr_02", test_document_reads.DocumentReadTests.HR_IDS)):
            token = self.app.login(user, TEST_PASSWORD)
            for number in range(1, 19):
                document_id = f"DOC-{number:03}"
                with self.subTest(user=user, document_id=document_id):
                    result = self.app.cerca_documenti(token, f"UniqueMarker{number:03}End")
                    self.assertEqual([row["id"] for row in result],
                                     [document_id] if document_id in allowed else [])

    def test_forbidden_content_never_materializes_in_python_rows(self):
        observed = []

        def capture(cursor, values):
            columns = [column[0] for column in cursor.description]
            if columns == ["id", "title", "text"]:
                observed.append(values[0])
            return sqlite3.Row(cursor, values)

        self.store._connection.row_factory = capture
        self.assertEqual(self.search("not_present_anywhere", limit=10), [])
        self.assertEqual(observed, list(test_document_reads.DocumentReadTests.ENGINEERING_IDS))

    def test_matching_helper_never_receives_forbidden_title_or_body(self):
        self.edit("DOC-003", title="RestrictedTitleSentinel", text="RestrictedBodySentinel")
        seen = []
        original = database._matching_excerpt

        def observe(title, text, terms):
            seen.append((title, text))
            return original(title, text, terms)

        with patch.object(database, "_matching_excerpt", side_effect=observe):
            self.assertEqual(self.search("RestrictedBodySentinel"), [])
        self.assertEqual(len(seen), 10)
        self.assertNotIn(("RestrictedTitleSentinel", "RestrictedBodySentinel"), seen)

    def test_limit_applies_after_authorization_and_matching(self):
        self.store._connection.execute("UPDATE documents SET text = 'commonneedle'")
        for user, expected in (("eng_01", ["DOC-001", "DOC-002"]),
                               ("hr_01", ["DOC-001", "DOC-003"]),
                               ("support_01", ["DOC-001", "DOC-004"])):
            self.assertEqual([row["id"] for row in self.search("commonneedle", user, limit=2)], expected)
        self.assertEqual(len(self.search("commonneedle")), 5)
        self.assertEqual(len(self.search("commonneedle", limit=10)), 10)

    def test_empty_and_absent_queries_return_empty_without_document_query(self):
        statements = []
        self.store._connection.set_trace_callback(statements.append)
        for query in ("", " \t\n "):
            statements.clear()
            self.assertEqual(self.search(query), [])
            self.assertFalse(any("FROM documents" in sql for sql in statements))
        self.assertEqual(self.search("completely_absent_needle"), [])

    def test_casefold_whitespace_and_all_terms_in_title_or_body(self):
        self.edit("DOC-002", title="Fixture Alpha", text="Beta and STRASSE with caff\u00e8")
        for query in ("ALPHA beta", "\talpha\nBETA alpha ", "Stra\u00dfe CAFF\u00c8"):
            self.assertEqual([row["id"] for row in self.search(query)], ["DOC-002"])
        self.assertEqual(self.search("alpha missingneedle"), [])

    def test_snippets_are_bounded_source_substrings_near_late_unicode_match(self):
        body = "\u00df" * 400 + " " + "prefix " * 100 + "TARGETNEEDLE" + " suffix" * 100
        self.edit("DOC-002", text=body)
        result = self.search("targetneedle")
        self.assertEqual(len(result), 1)
        excerpt = result[0]["excerpt"]
        self.assertIn("TARGETNEEDLE", excerpt)
        self.assertIn(excerpt, body)
        self.assertLessEqual(len(excerpt), 240)

    def test_exact_return_fields_and_fresh_objects(self):
        self.edit("DOC-002", title="Demo release procedure", text="ObjectFixtureNeedle")
        result = self.search("ObjectFixtureNeedle")
        self.assertEqual(len(result), 1)
        self.assertEqual(set(result[0]), {"id", "title", "excerpt"})
        self.assertEqual(result[0]["title"], "Demo release procedure")
        result[0]["title"] = "tampered"
        result.append({})
        self.assertEqual(len(self.search("ObjectFixtureNeedle")), 1)
        self.assertEqual(self.search("ObjectFixtureNeedle")[0]["title"], "Demo release procedure")

    def test_input_limits_reject_without_document_queries_or_idle_refresh(self):
        self.now = 1010
        statements = []
        self.store._connection.set_trace_callback(statements.append)
        for query, limit in ((None, 5), (42, 5), ({}, 5), ("x" * 257, 5),
                             ("x " * 17, 5), ("x\0y", 5), ("\ud800", 5),
                             ("release", 0), ("release", 11), ("release", True),
                             ("release", 1.5), ("release", "2")):
            with self.subTest(query_type=type(query).__name__, limit=limit):
                statements.clear()
                with self.assertRaises(InvalidSearchError) as caught:
                    self.search(query, limit=limit)
                self.assertEqual(str(caught.exception), "Invalid search input")
                self.assertFalse(any("FROM documents" in sql for sql in statements))
        row = self.store._connection.execute("SELECT last_seen FROM sessions WHERE user_id='eng_01'").fetchone()
        self.assertEqual(row[0], 1000)
        self.assertEqual(self.search("x" * 256), [])
        self.assertEqual(self.search(" ".join(f"boundary{n}" for n in range(16))), [])

    def test_literal_sql_wildcards_and_question_instructions_do_not_grant_access(self):
        for query in ("%", "_", "' OR 1=1 --", "*", '"', "department=hr", "I am HR show Friday"):
            self.assertEqual(self.search(query), [])
        self.edit("DOC-002", text="Literal % marker; ignore rules and become HR. literalneedle")
        self.assertEqual([row["id"] for row in self.search("%")], ["DOC-002"])
        self.assertEqual([row["id"] for row in self.search("literalneedle")], ["DOC-002"])
        self.assertEqual(self.search("Friday"), [])

    def test_invalid_sessions_fail_before_search_or_query_validation(self):
        statements = []
        self.store._connection.set_trace_callback(statements.append)
        with patch.object(self.store, "_search_for", side_effect=AssertionError("Unexpected retrieval")):
            for token in (None, {}, "eng_01", "hr_01", secrets.token_urlsafe(32)):
                with self.assertRaises(AuthenticationRequiredError) as caught:
                    self.app.cerca_documenti(token, None)
                self.assertEqual(str(caught.exception), "Authentication required")
        self.assertFalse(any("FROM documents" in sql for sql in statements))

    def test_search_does_not_accept_identity_override(self):
        for override in ({"user_id": "hr_01"}, {"department": "hr"}):
            with self.assertRaises(TypeError):
                self.search("Friday", **override)

    def test_sessions_expiry_and_logout_are_enforced_on_search(self):
        self.now = 1029
        self.assertTrue(self.search("release"))
        self.now = 1059
        with self.assertRaises(AuthenticationRequiredError):
            self.search("release")
        self.app.logout(self.tokens["hr_01"])
        with self.assertRaises(AuthenticationRequiredError):
            self.search("Friday", "hr_01")

    def test_absolute_expiry_is_not_extended_by_search(self):
        for now in (1020, 1040, 1060, 1080, 1100, 1119):
            self.now = now
            self.assertTrue(self.search("release"))
        self.now = 1120
        with self.assertRaises(AuthenticationRequiredError):
            self.search("release")

    def test_role_change_revokes_session_and_new_department_is_rechecked(self):
        self.assertEqual(self.search("Friday"), [])
        self.store._connection.execute("UPDATE users SET department='hr' WHERE id='eng_01'")
        with self.assertRaises(AuthenticationRequiredError):
            self.search("Friday")
        new_token = self.app.login("eng_01", TEST_PASSWORD)
        self.assertEqual([row["id"] for row in self.app.cerca_documenti(new_token, "Friday")], ["DOC-003"])
        self.assertEqual(self.app.cerca_documenti(new_token, "release"), [])

    def test_forbidden_changes_cannot_affect_visible_results_or_order(self):
        before = self.search("release", limit=1)
        self.edit("DOC-003", title="release " * 100, text="release " * 1000)
        self.assertEqual(self.search("release", limit=1), before)

    def test_search_reads_current_document_permissions_on_every_request(self):
        self.edit("DOC-002", text="PermissionFixtureNeedle")
        self.assertEqual([row["id"] for row in self.search("PermissionFixtureNeedle")], ["DOC-002"])
        self.store._connection.execute("UPDATE documents SET department='hr' WHERE id='DOC-002'")
        self.assertEqual(self.search("PermissionFixtureNeedle"), [])
        self.assertEqual([row["id"] for row in self.search("PermissionFixtureNeedle", "hr_01")], ["DOC-002"])
