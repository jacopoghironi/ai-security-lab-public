"""Local authentication/session boundary. No HTTP, cookies or public signup."""

import hashlib
import hmac
import math
import re
import secrets
import time

from database import SQLiteDocumentStore
from passwords import SCHEME, hash_password, password_bytes, verify_password


class InvalidCredentialsError(ValueError):
    """Generic login failure; do not identify missing users or lock state."""


class AuthenticationRequiredError(PermissionError):
    """A valid active session is required for this operation."""


class AuthenticatedDocumentService:
    """Resolve identity from an opaque session; never accept a replacement user ID."""

    def __init__(self, store: SQLiteDocumentStore, *, clock=time.time,
                 absolute_timeout=8 * 60 * 60, idle_timeout=15 * 60):
        for value in (absolute_timeout, idle_timeout):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError("Invalid session timeout")
        if absolute_timeout > 24 * 60 * 60 or idle_timeout > absolute_timeout:
            raise ValueError("Invalid session timeout")
        self._store = store
        self._clock = clock
        self._absolute_timeout = absolute_timeout
        self._idle_timeout = idle_timeout
        self._dummy_salt = secrets.token_bytes(16)

    def _now(self):
        now = self._clock()
        if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now) or now < 0:
            raise ValueError("Invalid server clock")
        return now

    @staticmethod
    def _token_hash(token):
        if not isinstance(token, str) or re.fullmatch(r"[A-Za-z0-9_-]{43}", token) is None:
            return None
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    @staticmethod
    def _valid_credential(row):
        return (
            row is not None and row["scheme"] == SCHEME
            and isinstance(row["salt"], bytes) and len(row["salt"]) == 16
            and isinstance(row["password_hash"], bytes) and len(row["password_hash"]) == 32
        )

    def set_password(self, user_id: str, password: str):
        """Trusted local operator setup/reset; never expose as an unauthenticated route."""
        # Confirm the target exists before doing expensive hashing.
        with self._store._transaction():
            self._store._department_for(user_id)
        salt, digest = hash_password(password)
        with self._store._transaction(write=True):
            self._store._department_for(user_id)
            self._store._connection.execute("""
                INSERT INTO credentials (user_id, salt, password_hash, scheme, version)
                VALUES (?, ?, ?, ?, 1)
                ON CONFLICT(user_id) DO UPDATE SET
                    salt = excluded.salt, password_hash = excluded.password_hash,
                    scheme = excluded.scheme, version = credentials.version + 1,
                    failed_attempts = 0, locked_until = 0
            """, (user_id, salt, digest, SCHEME))
            self._store._connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    def login(self, user_id: str, password: str) -> str:
        try:
            value = password_bytes(password)
            if not isinstance(user_id, str) or not 1 <= len(user_id) <= 128:
                raise ValueError
        except ValueError:
            raise InvalidCredentialsError("Invalid credentials") from None
        with self._store._transaction():
            observed = self._store._connection.execute(
                "SELECT * FROM credentials WHERE user_id = ?", (user_id,),
            ).fetchone()
        valid_record = self._valid_credential(observed)
        salt = observed["salt"] if valid_record else self._dummy_salt
        digest = observed["password_hash"] if valid_record else bytes(32)
        matches = verify_password(value, salt, digest)
        token = None
        # Recheck credentials/lock state atomically after hashing, not before.
        with self._store._transaction(write=True):
            now = self._now()
            current = self._store._connection.execute(
                "SELECT * FROM credentials WHERE user_id = ?", (user_id,),
            ).fetchone()
            unchanged = (
                valid_record and self._valid_credential(current)
                and current["version"] == observed["version"]
                and hmac.compare_digest(current["password_hash"], observed["password_hash"])
                and hmac.compare_digest(current["salt"], observed["salt"])
            )
            if unchanged and current["locked_until"] <= now:
                if matches:
                    department = self._store._department_for(user_id)
                    self._store._connection.execute(
                        "UPDATE credentials SET failed_attempts = 0, locked_until = 0 WHERE user_id = ?", (user_id,),
                    )
                    self._store._connection.execute(
                        "DELETE FROM sessions WHERE expires_at <= ? OR last_seen <= ?", (now, now - self._idle_timeout),
                    )
                    token = secrets.token_urlsafe(32)
                    self._store._connection.execute("""
                        INSERT INTO sessions (token_hash, user_id, department_at_login, created_at, last_seen, expires_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (self._token_hash(token), user_id, department, now, now, now + self._absolute_timeout))
                else:
                    failures = current["failed_attempts"] + 1
                    locked_until = now + 300 if failures >= 5 else 0
                    if failures >= 5:
                        failures = 0
                    self._store._connection.execute(
                        "UPDATE credentials SET failed_attempts = ?, locked_until = ? WHERE user_id = ?",
                        (failures, locked_until, user_id),
                    )
        if token is None:
            raise InvalidCredentialsError("Invalid credentials")
        return token

    def _session_user(self, token, now):
        digest = self._token_hash(token)
        if digest is None:
            return None
        row = self._store._connection.execute("""
            SELECT s.user_id, s.department_at_login, s.created_at, s.last_seen, s.expires_at,
                   u.department
            FROM sessions AS s JOIN users AS u ON u.id = s.user_id
            JOIN credentials AS c ON c.user_id = u.id
            WHERE s.token_hash = ?
        """, (digest,)).fetchone()
        if row is None:
            return None
        if (
            now < row["last_seen"] or now < row["created_at"]
            or now >= row["expires_at"] or now - row["last_seen"] >= self._idle_timeout
            or row["department_at_login"] != row["department"]
        ):
            self._store._connection.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))
            return None
        self._store._connection.execute("UPDATE sessions SET last_seen = ? WHERE token_hash = ?", (now, digest))
        return row["user_id"]

    def logout(self, token: str):
        """Idempotent server-side invalidation; disclose no session existence."""
        digest = self._token_hash(token)
        if digest is not None:
            with self._store._transaction(write=True):
                self._store._connection.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))

    def documenti_autorizzati(self, session_token: str) -> list[str]:
        with self._store._transaction(write=True):
            user_id = self._session_user(session_token, self._now())
            result = self._store._titles_for(user_id) if user_id is not None else None
        if result is None:
            raise AuthenticationRequiredError("Authentication required")
        return result

    def documenti_e_utente(self, session_token: str) -> dict:
        """Titles plus the session's own user ID and department, read in one
        transaction from the server-side session; used only for display."""
        with self._store._transaction(write=True):
            user_id = self._session_user(session_token, self._now())
            titles = self._store._titles_for(user_id) if user_id is not None else None
            row = self._store._connection.execute(
                "SELECT department FROM users WHERE id = ?", (user_id,)).fetchone() if titles is not None else None
        if titles is None or row is None:
            raise AuthenticationRequiredError("Authentication required")
        return {'titles': titles, 'user': {'id': user_id, 'department': row['department']}}

    def leggi_documento(self, session_token: str, document_id: str) -> dict[str, str]:
        with self._store._transaction(write=True):
            user_id = self._session_user(session_token, self._now())
            result = self._store._document_for(user_id, document_id) if user_id is not None else None
        if result is None:
            raise AuthenticationRequiredError("Authentication required")
        return result

    def cerca_documenti(self, session_token: str, query: str, *, limit: int = 5) -> list[dict[str, str]]:
        """Search permitted title/body text using identity from the session only."""
        with self._store._transaction(write=True):
            user_id = self._session_user(session_token, self._now())
            result = self._store._search_for(user_id, query, limit) if user_id is not None else None
        if result is None:
            raise AuthenticationRequiredError("Authentication required")
        return result

    def cerca_per_domanda(self, session_token: str, question: str, *, limit: int = 5,
                          alternatives=None, query_vectors=None) -> list[dict[str, str]]:
        """Natural-language retrieval for the assistant; same session/permission path as search.

        alternatives: optional untrusted word suggestions (see question_search);
        they never change who the user is or which rows the SELECT returns.
        query_vectors: optional meaning vectors of the question (v7), computed
        by the trusted assistant; compared only with permitted rows.
        """
        with self._store._transaction(write=True):
            user_id = self._session_user(session_token, self._now())
            result = (self._store._question_search_for(user_id, question, limit, alternatives, query_vectors)
                      if user_id is not None else None)
        if result is None:
            raise AuthenticationRequiredError("Authentication required")
        return result
