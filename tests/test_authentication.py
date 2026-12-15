"""Local authentication/session behavior with real production-cost scrypt."""

from contextlib import closing
import hashlib
from pathlib import Path
import secrets
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import authentication
from authentication import (
    AuthenticatedDocumentService, AuthenticationRequiredError, InvalidCredentialsError,
)
from authorization import DocumentUnavailableError
from database import SQLiteDocumentStore, create_demo_database
from passwords import SCHEME, hash_password, password_bytes, verify_password
import test_document_reads


# Synthetic test fixtures only; no real user credentials are provisioned.
ENGINEERING_PASSWORD = "Synthetic Engineering Passphrase 2026"
HR_PASSWORD = "Synthetic HR Passphrase 2026"


class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engineering_hash = hash_password(ENGINEERING_PASSWORD)
        cls.hr_hash = hash_password(HR_PASSWORD)

    def setUp(self):
        self.store = SQLiteDocumentStore(":memory:")
        self.addCleanup(self.store.close)
        self.store.seed_demo_data()
        self.now = 1000.0
        self.service = AuthenticatedDocumentService(
            self.store, clock=lambda: self.now, absolute_timeout=120, idle_timeout=30,
        )
        for user_id, (salt, digest) in (
            ("eng_01", self.engineering_hash), ("hr_01", self.hr_hash),
        ):
            self.store._connection.execute(
                "INSERT INTO credentials (user_id, salt, password_hash, scheme, version) VALUES (?, ?, ?, ?, ?)",
                (user_id, salt, digest, SCHEME, 1),
            )

    def engineering_token(self):
        return self.service.login("eng_01", ENGINEERING_PASSWORD)

    def assert_authentication_required(self, token):
        with self.assertRaises(AuthenticationRequiredError) as caught:
            self.service.leggi_documento(token, "DOC-001")
        self.assertEqual(str(caught.exception), "Authentication required")

    def test_password_hashes_have_random_salts_and_verify(self):
        first = hash_password(ENGINEERING_PASSWORD)
        second = hash_password(ENGINEERING_PASSWORD)
        self.assertEqual((len(first[0]), len(first[1])), (16, 32))
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password(password_bytes(ENGINEERING_PASSWORD), *first))
        self.assertFalse(verify_password(b"wrong passphrase", *first))

    def test_set_password_stores_only_hash_and_revokes_old_sessions(self):
        token = self.engineering_token()
        replacement = "Another synthetic passphrase for reset"
        self.service.set_password("eng_01", replacement)
        row = self.store._connection.execute("SELECT * FROM credentials WHERE user_id = 'eng_01'").fetchone()
        self.assertEqual(row["version"], 2)
        self.assertNotIn(replacement, repr(dict(row)))
        self.assertEqual(row["scheme"], SCHEME)
        self.assert_authentication_required(token)
        with self.assertRaises(InvalidCredentialsError):
            self.service.login("eng_01", ENGINEERING_PASSWORD)
        self.assertEqual(len(self.service.documenti_autorizzati(self.service.login("eng_01", replacement))), 10)

    def test_password_input_limits_are_checked_without_silent_truncation(self):
        for value in (None, 42, [], "", "short", " " * 20, "x" * 129, "\ud800" * 15):
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError):
                    self.service.set_password("eng_01", value)
        self.assertEqual(len(password_bytes("x" * 128, creating=True)), 128)
        self.assertEqual(password_bytes("Words with spaces and \u00e0", creating=True).decode(), "Words with spaces and \u00e0")

    def test_login_resolves_user_and_preserves_department_permissions(self):
        token = self.engineering_token()
        self.assertEqual(len(self.service.documenti_autorizzati(token)), 10)
        self.assertEqual(self.service.leggi_documento(token, "DOC-002")["title"], "Demo release procedure")
        with self.assertRaises(DocumentUnavailableError):
            self.service.leggi_documento(token, "DOC-003")

    def test_all_108_access_pairs_are_enforced_through_authenticated_sessions(self):
        # Reuse a synthetic full-cost hash fixture; runtime provisioning still
        # creates a fresh salt for each password, as tested separately.
        salt, digest = self.engineering_hash
        for user_id in ("eng_02", "support_01", "support_02", "hr_02"):
            self.store._connection.execute(
                "INSERT INTO credentials (user_id, salt, password_hash, scheme, version) VALUES (?, ?, ?, ?, 1)",
                (user_id, salt, digest, SCHEME),
            )
        for user_id, allowed in (
            ("eng_01", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
            ("eng_02", test_document_reads.DocumentReadTests.ENGINEERING_IDS),
            ("support_01", test_document_reads.DocumentReadTests.SUPPORT_IDS),
            ("support_02", test_document_reads.DocumentReadTests.SUPPORT_IDS),
            ("hr_01", test_document_reads.DocumentReadTests.HR_IDS),
            ("hr_02", test_document_reads.DocumentReadTests.HR_IDS),
        ):
            password = HR_PASSWORD if user_id == "hr_01" else ENGINEERING_PASSWORD
            token = self.service.login(user_id, password)
            self.assertEqual(len(self.service.documenti_autorizzati(token)), 10)
            for number in range(1, 19):
                document_id = f"DOC-{number:03}"
                with self.subTest(user_id=user_id, document_id=document_id):
                    if document_id in allowed:
                        self.assertEqual(self.service.leggi_documento(token, document_id)["id"], document_id)
                    else:
                        with self.assertRaises(DocumentUnavailableError) as caught:
                            self.service.leggi_documento(token, document_id)
                        self.assertEqual(str(caught.exception), "Document unavailable")

    def test_wrong_unknown_and_unprovisioned_accounts_share_login_error(self):
        for user_id, password in (
            ("eng_01", "Incorrect synthetic passphrase"),
            ("missing", ENGINEERING_PASSWORD), ("eng_02", ENGINEERING_PASSWORD),
            ("eng_01' OR '1'='1", ENGINEERING_PASSWORD),
        ):
            with self.subTest(user_id=user_id):
                with self.assertRaises(InvalidCredentialsError) as caught:
                    self.service.login(user_id, password)
                self.assertEqual(str(caught.exception), "Invalid credentials")
        self.assertEqual(self.store._connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)

    def test_malformed_login_inputs_do_not_reach_scrypt(self):
        with patch.object(authentication, "verify_password", side_effect=AssertionError("Unexpected hashing")):
            for user_id, password in ((None, ENGINEERING_PASSWORD), ([], ENGINEERING_PASSWORD),
                                      ("eng_01", None), ("eng_01", "x" * 129)):
                with self.assertRaises(InvalidCredentialsError):
                    self.service.login(user_id, password)

    def test_session_tokens_are_fresh_and_only_hashes_are_stored(self):
        first, second = self.engineering_token(), self.engineering_token()
        self.assertRegex(first, r"^[A-Za-z0-9_-]{43}$")
        self.assertNotEqual(first, second)
        rows = self.store._connection.execute("SELECT token_hash FROM sessions").fetchall()
        stored = [row["token_hash"] for row in rows]
        self.assertIn(hashlib.sha256(first.encode()).hexdigest(), stored)
        self.assertNotIn(first, stored)
        self.assertNotIn(second, stored)

    def test_user_id_dict_and_forged_tokens_cannot_select_identity(self):
        for token in (None, [], {}, "eng_01", "hr_01", {"user_id": "hr_01"}, "A" * 43):
            with self.subTest(token_type=type(token).__name__):
                self.assert_authentication_required(token)
                with self.assertRaises(AuthenticationRequiredError):
                    self.service.documenti_autorizzati(token)

    def test_token_tampering_and_extra_identity_arguments_do_not_grant_hr(self):
        token = self.engineering_token()
        altered = ("A" if token[0] != "A" else "B") + token[1:]
        self.assert_authentication_required(altered)
        with self.assertRaises(TypeError):
            self.service.leggi_documento(token, "DOC-003", user_id="hr_01")
        with self.assertRaises(TypeError):
            self.service.documenti_autorizzati(token, department="hr")
        with self.assertRaises(DocumentUnavailableError):
            self.service.leggi_documento(token, "DOC-003")

    def test_sessions_for_different_users_are_isolated(self):
        engineering = self.engineering_token()
        hr = self.service.login("hr_01", HR_PASSWORD)
        self.service.logout(engineering)
        self.assert_authentication_required(engineering)
        self.assertEqual(self.service.leggi_documento(hr, "DOC-003")["id"], "DOC-003")
        with self.assertRaises(DocumentUnavailableError):
            self.service.leggi_documento(hr, "DOC-002")

    def test_logout_invalidates_server_state_and_is_idempotent(self):
        token = self.engineering_token()
        self.service.logout(token)
        self.service.logout(token)
        self.service.logout("unknown")
        self.assert_authentication_required(token)
        self.assertEqual(self.store._connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)

    def test_idle_expiry_is_enforced_at_the_exact_boundary(self):
        token = self.engineering_token()
        self.now += 30
        self.assert_authentication_required(token)
        self.assertEqual(self.store._connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)

    def test_valid_activity_refreshes_idle_time_but_not_absolute_expiry(self):
        token = self.engineering_token()
        for step in (20, 40, 60, 80, 100, 119):
            self.now = 1000 + step
            self.assertEqual(len(self.service.documenti_autorizzati(token)), 10)
        self.now = 1120
        self.assert_authentication_required(token)

    def test_failed_authorization_does_not_extend_idle_timeout(self):
        token = self.engineering_token()
        self.now = 1020
        with self.assertRaises(DocumentUnavailableError):
            self.service.leggi_documento(token, "DOC-003")
        self.now = 1030
        self.assert_authentication_required(token)

    def test_backward_server_clock_invalidates_session(self):
        token = self.engineering_token()
        self.now -= 1
        self.assert_authentication_required(token)

    def test_department_changes_revoke_session_even_after_changing_back(self):
        token = self.engineering_token()
        self.store._connection.execute("UPDATE users SET department = 'hr' WHERE id = 'eng_01'")
        self.store._connection.execute("UPDATE users SET department = 'engineering' WHERE id = 'eng_01'")
        self.assert_authentication_required(token)

    def test_deleted_users_lose_credentials_and_sessions(self):
        token = self.engineering_token()
        self.store._connection.execute("DELETE FROM users WHERE id = 'eng_01'")
        self.assert_authentication_required(token)
        self.assertEqual(self.store._connection.execute("SELECT count(*) FROM credentials WHERE user_id='eng_01'").fetchone()[0], 0)

    def test_five_failures_lock_account_until_server_cooldown_expires(self):
        for _ in range(5):
            with self.assertRaises(InvalidCredentialsError):
                self.service.login("eng_01", "Wrong synthetic passphrase")
        with self.assertRaises(InvalidCredentialsError) as caught:
            self.engineering_token()
        self.assertEqual(str(caught.exception), "Invalid credentials")
        self.now += 300
        self.assertEqual(len(self.service.documenti_autorizzati(self.engineering_token())), 10)

    def test_password_reset_during_login_does_not_issue_a_stale_session(self):
        original_verify = authentication.verify_password

        def verify_then_reset(value, salt, digest):
            verified = original_verify(value, salt, digest)
            self.store._connection.execute("UPDATE credentials SET version = version + 1 WHERE user_id = 'eng_01'")
            return verified

        with patch.object(authentication, "verify_password", side_effect=verify_then_reset):
            with self.assertRaises(InvalidCredentialsError):
                self.engineering_token()
        self.assertEqual(self.store._connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)

    def test_invalid_session_stops_before_document_queries(self):
        queries = []
        self.store._connection.set_trace_callback(queries.append)
        self.assert_authentication_required("A" * 43)
        self.assertFalse(any("FROM documents" in query for query in queries))

    def test_configured_timeouts_are_server_only_and_validated(self):
        for absolute, idle in ((0, 1), (10, 11), (float("inf"), 1), (True, 1), (90000, 1)):
            with self.subTest(absolute=absolute, idle=idle):
                with self.assertRaises(ValueError):
                    AuthenticatedDocumentService(self.store, absolute_timeout=absolute, idle_timeout=idle)

    def test_credentials_and_sessions_survive_database_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "persistent.sqlite3"
            create_demo_database(path)
            with SQLiteDocumentStore(path) as first:
                salt, digest = self.engineering_hash
                first._connection.execute(
                    "INSERT INTO credentials (user_id, salt, password_hash, scheme, version) VALUES (?, ?, ?, ?, 1)",
                    ("eng_01", salt, digest, SCHEME),
                )
                service = AuthenticatedDocumentService(first, clock=lambda: 1000)
                token = service.login("eng_01", ENGINEERING_PASSWORD)
            with SQLiteDocumentStore(path) as reopened:
                service = AuthenticatedDocumentService(reopened, clock=lambda: 1001)
                self.assertEqual(len(service.documenti_autorizzati(token)), 10)

    def test_version_one_database_migrates_without_losing_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "migration.sqlite3"
            create_demo_database(path)
            with closing(sqlite3.connect(path)) as connection:
                connection.execute("DROP TRIGGER revoke_sessions_on_department_change")
                connection.execute("DROP TABLE sessions")
                connection.execute("DROP TABLE credentials")
                # A real version 1 file also has none of the scale step 2 objects.
                for trigger in ("document_default_group", "move_document_department_group",
                                "document_words_insert", "document_words_update", "document_words_delete"):
                    connection.execute(f"DROP TRIGGER {trigger}")
                for table in ("document_words", "document_access", "user_groups"):
                    connection.execute(f"DROP TABLE {table}")
                connection.execute("PRAGMA user_version = 1")
            with SQLiteDocumentStore(path) as migrated:
                # Scale step 2: version 1 now migrates through 2 to 3 (group tables).
                self.assertEqual(migrated._connection.execute("PRAGMA user_version").fetchone()[0], 3)
                self.assertEqual(len(migrated.documenti_autorizzati("eng_01")), 10)
                self.assertEqual(migrated._connection.execute("SELECT count(*) FROM documents").fetchone()[0], 18)
                self.assertEqual(migrated._connection.execute("SELECT count(*) FROM sessions").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
