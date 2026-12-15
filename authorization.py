"""Authorize title lists and direct document reads; demo identities only."""

import re

from sample_data import DOCUMENTS, USERS

# The 6-user demo uses the first three; the synthetic 100-employee company
# (company_data.py, scale step 1, 13 December 2026) adds the last three.
_DEPARTMENTS = ("engineering", "customer_support", "hr", "sales", "legal", "operations")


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
    """The step 1 department rule (documents without explicit groups)."""
    return "shared", user_department


# Scale step 2 (14 December 2026): access by GROUPS, so rules can overlap.
# A user is always in 'all' and 'dept:<department>', plus any extra groups the
# program stored for them (team, project, a second department). A document
# lists the groups that may read it; without a list it keeps the step 1 rule
# ('shared' -> 'all', otherwise 'dept:<its department>'). Access = at least one
# group in common. Group names come from program data only, never from a
# question, a document text or the model. Same rule in SQLite (database.py).
_GROUP = re.compile(r"all|dept:[a-z_]+|team:[a-z0-9]+(?:-[a-z0-9]+)*|project:[a-z0-9]+(?:-[a-z0-9]+)*")


def _valid_group(group: object) -> bool:
    if not isinstance(group, str) or _GROUP.fullmatch(group) is None:
        return False
    return not group.startswith("dept:") or group[5:] in _DEPARTMENTS


def _default_groups(department: str) -> list[str]:
    return ["all"] if department == "shared" else ["dept:" + department]


def _user_groups(user_id: str, users: dict | None = None) -> frozenset:
    users = USERS if users is None else users
    department = _user_department(user_id, users)
    extra = users[user_id].get("groups", ())
    if not isinstance(extra, (list, tuple)) or not all(_valid_group(group) for group in extra):
        raise ValueError("Invalid user groups")
    return frozenset(("all", "dept:" + department, *extra))


def _document_groups(document: dict) -> frozenset:
    groups = document.get("groups")
    if groups is None:
        return frozenset(_default_groups(document.get("department")))
    if not isinstance(groups, (list, tuple)) or not all(_valid_group(group) for group in groups):
        return frozenset()  # malformed: readable by nobody (fail closed)
    return frozenset(groups)


def _valid_document_id(document_id: object) -> bool:
    return isinstance(document_id, str) and re.fullmatch(r"DOC-[0-9]{3}", document_id) is not None


def _usable_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _document_is_authorized(document: object, user_groups: frozenset) -> bool:
    """One group policy for both lists and reads; no body access here."""
    if not isinstance(document, dict) or document.get("department") not in ("shared", *_DEPARTMENTS):
        return False
    return bool(_document_groups(document) & user_groups)


def documenti_autorizzati(user_id: str) -> list[str]:
    """Return shared and same-department titles for a known demo user.

    The caller currently selects a demo ID. A future API must obtain that ID
    from a verified server-side session, not from an untrusted request field.
    """
    user_groups = _user_groups(user_id)

    authorized_titles = []
    for document in DOCUMENTS:
        if _document_is_authorized(document, user_groups):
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
    user_groups = _user_groups(user_id)
    if not _valid_document_id(document_id):
        raise DocumentUnavailableError("Document unavailable")

    matches = []
    for document in DOCUMENTS:
        if isinstance(document, dict) and document.get("id") == document_id:
            matches.append(document)
    if len(matches) != 1:
        raise DocumentUnavailableError("Document unavailable")

    document = matches[0]
    if not _document_is_authorized(document, user_groups):
        raise DocumentUnavailableError("Document unavailable")

    # Read title and body only after permission is established.
    title = document.get("title")
    text = document.get("text")
    if not _usable_text(title) or not _usable_text(text):
        raise DocumentUnavailableError("Document unavailable")

    # All values are strings; a new dictionary is sufficient to isolate callers.
    return {"id": document_id, "title": title, "text": text}
