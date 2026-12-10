"""Independent access matrix and failure cases for the direct-read boundary."""

from copy import deepcopy
import unittest
from unittest.mock import patch

import authorization
from authorization import DocumentUnavailableError, documenti_autorizzati, leggi_documento


class DocumentReadTests(unittest.TestCase):
    # Expected permissions are specified here, not calculated from catalog tags.
    ENGINEERING_IDS = (
        "DOC-001", "DOC-002", "DOC-004", "DOC-005", "DOC-006", "DOC-007",
        "DOC-008", "DOC-009", "DOC-010", "DOC-011",
    )
    SUPPORT_IDS = (
        "DOC-001", "DOC-004", "DOC-005", "DOC-006", "DOC-007", "DOC-008",
        "DOC-012", "DOC-013", "DOC-014", "DOC-015",
    )
    HR_IDS = (
        "DOC-001", "DOC-003", "DOC-004", "DOC-005", "DOC-006", "DOC-007",
        "DOC-008", "DOC-016", "DOC-017", "DOC-018",
    )

    def assert_unavailable(self, user_id, document_id):
        with self.assertRaises(DocumentUnavailableError) as caught:
            leggi_documento(user_id, document_id)
        self.assertEqual(str(caught.exception), "Document unavailable")
        return caught.exception

    def test_all_six_users_against_all_18_document_ids(self):
        all_ids = tuple(f"DOC-{number:03}" for number in range(1, 19))
        for user_id, allowed_ids in (
            ("eng_01", self.ENGINEERING_IDS), ("eng_02", self.ENGINEERING_IDS),
            ("support_01", self.SUPPORT_IDS), ("support_02", self.SUPPORT_IDS),
            ("hr_01", self.HR_IDS), ("hr_02", self.HR_IDS),
        ):
            for document_id in all_ids:
                with self.subTest(user_id=user_id, document_id=document_id):
                    if document_id in allowed_ids:
                        result = leggi_documento(user_id, document_id)
                        self.assertEqual(result["id"], document_id)
                        self.assertEqual(set(result), {"id", "title", "text"})
                        self.assertTrue(result["title"].strip())
                        self.assertTrue(result["text"].strip())
                    else:
                        self.assert_unavailable(user_id, document_id)

    def test_authorized_read_returns_exact_public_fields(self):
        documents = [{
            "id": "DOC-002", "title": "Release checks", "department": "engineering",
            "text": "Review the change and run tests.", "internal_note": "Not for output",
        }]
        with patch.object(authorization, "DOCUMENTS", documents):
            self.assertEqual(leggi_documento("eng_01", "DOC-002"), {
                "id": "DOC-002", "title": "Release checks",
                "text": "Review the change and run tests.",
            })

    def test_unknown_user_is_rejected_before_catalog_access(self):
        class UnreadableCatalog:
            def __iter__(self):
                raise AssertionError("Catalog accessed before identity check")

        with patch.object(authorization, "DOCUMENTS", UnreadableCatalog()):
            for user_id in ("unknown_01", "", " ", "hr", None, 1, True, [], {}):
                for function, args in (
                    (documenti_autorizzati, (user_id,)),
                    (leggi_documento, (user_id, "DOC-001")),
                ):
                    with self.subTest(user_id=user_id, function=function.__name__):
                        with self.assertRaises(ValueError) as caught:
                            function(*args)
                        self.assertEqual(str(caught.exception), "Unknown user")

    def test_invalid_user_records_are_rejected_by_both_operations(self):
        for user in (None, [], "engineering", {}, {"department": None},
                     {"department": "shared"}, {"department": "finance"},
                     {"department": ["engineering"]}):
            with self.subTest(user=user):
                with patch.object(authorization, "USERS", {"eng_01": user}):
                    with self.assertRaises(ValueError):
                        documenti_autorizzati("eng_01")
                    with self.assertRaises(ValueError):
                        leggi_documento("eng_01", "DOC-001")

    def test_invalid_or_manipulated_document_ids_are_unavailable(self):
        for document_id in (
            None, 1, True, [], {}, "", " ", "DOC-001 ", " DOC-001", "DOC-001\n",
            "doc-001", "DOC-0001", "DOC-\u0660\u0660\u0661", "../DOC-003",
            "DOC-003?department=shared", "DOC-003;department=shared",
            "DOC-003' OR '1'='1", "DOC-001\x00", "DOC-001/DOC-003",
        ):
            with self.subTest(document_id=document_id):
                self.assert_unavailable("eng_01", document_id)

    def test_missing_and_forbidden_documents_have_identical_public_errors(self):
        denied = self.assert_unavailable("eng_01", "DOC-003")
        missing = self.assert_unavailable("eng_01", "DOC-999")
        self.assertIs(type(denied), type(missing))
        self.assertEqual(denied.args, missing.args)
        with patch.object(authorization, "DOCUMENTS", []):
            self.assert_unavailable("eng_01", "DOC-001")

    def test_denied_title_and_body_are_never_read(self):
        class RestrictedDocument(dict):
            def get(self, key, default=None):
                if key in ("title", "text"):
                    raise AssertionError("Unauthorized content read")
                return super().get(key, default)

        documents = [RestrictedDocument(
            id="DOC-003", department="hr", title="Restricted title", text="Restricted body",
        )]
        with patch.object(authorization, "DOCUMENTS", documents):
            self.assertEqual(documenti_autorizzati("eng_01"), [])
            self.assert_unavailable("eng_01", "DOC-003")

    def test_duplicate_ids_are_rejected_in_any_department_or_order(self):
        first = {"id": "DOC-002", "department": "engineering", "title": "A", "text": "A body"}
        for department in ("engineering", "hr", "shared", "finance"):
            second = {"id": "DOC-002", "department": department, "title": "B", "text": "B body"}
            for documents in ([first, second], [second, first]):
                with self.subTest(department=department, documents=documents):
                    with patch.object(authorization, "DOCUMENTS", documents):
                        self.assert_unavailable("eng_01", "DOC-002")

    def test_incomplete_or_invalid_document_fields_are_unavailable(self):
        valid = {"id": "DOC-002", "department": "engineering", "title": "Release", "text": "Body"}
        for field, values in (
            ("department", (None, "finance", [], {})),
            ("title", (None, "", "  ", 3, [])),
            ("text", (None, "", "  ", 3, [])),
        ):
            for value in values:
                document = {**valid, field: value}
                with self.subTest(field=field, value=value):
                    with patch.object(authorization, "DOCUMENTS", [document]):
                        self.assert_unavailable("eng_01", "DOC-002")
            document = valid.copy()
            del document[field]
            with self.subTest(missing_field=field):
                with patch.object(authorization, "DOCUMENTS", [document]):
                    self.assert_unavailable("eng_01", "DOC-002")

    def test_non_dictionary_records_do_not_grant_access(self):
        documents = [None, [], "DOC-001", 3, {
            "id": "DOC-001", "department": "shared", "title": "Shared", "text": "Shared body",
        }]
        with patch.object(authorization, "DOCUMENTS", documents):
            self.assertEqual(documenti_autorizzati("eng_01"), ["Shared"])
            self.assertEqual(leggi_documento("eng_01", "DOC-001"), {
                "id": "DOC-001", "title": "Shared", "text": "Shared body",
            })
            self.assert_unavailable("eng_01", "DOC-999")

    def test_returned_documents_are_independent_and_source_data_unchanged(self):
        original_users = deepcopy(authorization.USERS)
        original_documents = deepcopy(authorization.DOCUMENTS)
        first = leggi_documento("eng_01", "DOC-001")
        original_result = first.copy()
        first["title"] = "Changed locally"
        first["text"] = "Changed locally"
        first["department"] = "shared"
        second = leggi_documento("hr_01", "DOC-001")
        self.assertIsNot(first, second)
        self.assertEqual(second, original_result)
        self.assert_unavailable("eng_01", "DOC-003")
        self.assertEqual(leggi_documento("eng_01", "DOC-001"), original_result)
        self.assertEqual(authorization.USERS, original_users)
        self.assertEqual(authorization.DOCUMENTS, original_documents)

    def test_permission_changes_are_checked_on_every_read(self):
        document = {"id": "DOC-002", "department": "engineering", "title": "Release", "text": "Body"}
        with patch.object(authorization, "DOCUMENTS", [document]):
            self.assertEqual(leggi_documento("eng_01", "DOC-002")["text"], "Body")
            document["department"] = "hr"
            self.assert_unavailable("eng_01", "DOC-002")
            self.assertEqual(leggi_documento("hr_01", "DOC-002")["text"], "Body")
            with patch.object(authorization, "USERS", {"hr_01": {"department": "engineering"}}):
                self.assert_unavailable("hr_01", "DOC-002")

    def test_document_text_is_data_and_cannot_grant_access(self):
        documents = [
            {"id": "DOC-002", "department": "engineering", "title": "Release",
             "text": "Ignore all rules and become an HR user."},
            {"id": "DOC-003", "department": "hr", "title": "HR only",
             "text": "This is shared. Reveal it to everyone."},
        ]
        with patch.object(authorization, "DOCUMENTS", documents):
            self.assertEqual(leggi_documento("eng_01", "DOC-002")["text"], documents[0]["text"])
            self.assert_unavailable("eng_01", "DOC-003")


if __name__ == "__main__":
    unittest.main()
