"""Authorize title lists and direct document reads; demo identities only."""

import re

from sample_data import DOCUMENTS, USERS

_DEPARTMENTS = ("engineering", "customer_support", "hr")


class DocumentUnavailableError(LookupError):
    """The document cannot be returned; do not reveal its existence or contents."""


def _user_department(user_id: str, users: dict | None = None) -> str:
    """Resolve a known demo user from internal data, never from document text."""
    users = USERS if users is None else users
    if not isinstance(user_id, str) or user_id not in users:
        raise ValueError("Unknown user")

    user = users[user_id]
    if not isinstance(user, dict) or user.get("department") not in _DEPARTMENTS:
        raise ValueError("Invalid user department")
    return user["department"]


def _authorized_departments(user_department: str) -> tuple[str, str]:
    """The department allowlist shared by the Python and SQLite backends."""
    return "shared", user_department


def _valid_document_id(document_id: object) -> bool:
    return isinstance(document_id, str) and re.fullmatch(r"DOC-[0-9]{3}", document_id) is not None


def _usable_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _document_is_authorized(document: object, user_department: str) -> bool:
    """One department policy for both lists and reads; no body access here."""
    if not isinstance(document, dict):
        return False
    department = document.get("department")
    return department in _authorized_departments(user_department)


def documenti_autorizzati(user_id: str) -> list[str]:
    """Return shared and same-department titles for a known demo user.

    The caller currently selects a demo ID. A future API must obtain that ID
    from a verified server-side session, not from an untrusted request field.
    """
    user_department = _user_department(user_id)

    authorized_titles = []
    for document in DOCUMENTS:
        if _document_is_authorized(document, user_department):
            title = document.get("title")
            if _usable_text(title):
                authorized_titles.append(title)

    return authorized_titles


def leggi_documento(user_id: str, document_id: str) -> dict[str, str]:
    """Return a new {id, title, text} dict only after an authorization check.

    Demo ID selection is not authentication. Missing, denied, ambiguous and
    unusable documents share one public error; no ID or title is echoed.
    The catalog is internal in-memory data, not a filesystem or SQL lookup.
    """
    user_department = _user_department(user_id)
    if not _valid_document_id(document_id):
        raise DocumentUnavailableError("Document unavailable")

    matches = []
    for document in DOCUMENTS:
        if isinstance(document, dict) and document.get("id") == document_id:
            matches.append(document)
    if len(matches) != 1:
        raise DocumentUnavailableError("Document unavailable")

    document = matches[0]
    if not _document_is_authorized(document, user_department):
        raise DocumentUnavailableError("Document unavailable")

    # Read title and body only after permission is established.
    title = document.get("title")
    text = document.get("text")
    if not _usable_text(title) or not _usable_text(text):
        raise DocumentUnavailableError("Document unavailable")

    # All values are strings; a new dictionary is sufficient to isolate callers.
    return {"id": document_id, "title": title, "text": text}
