"""SQLite backend; request identity is enforced by the authenticated service."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

from authorization import (
    DocumentUnavailableError, _DEPARTMENTS, _authorized_departments,
    _usable_text, _user_department, _valid_document_id,
)
from sample_data import DOCUMENTS, USERS
from search import _matching_excerpt, _search_input


class SQLiteDocumentStore:
    """Own one connection; IDs and permissions are resolved from this database."""

    def __init__(self, path: str | Path):
        # Explicit BEGIN/commit/rollback below; do not rely on implicit SELECT transactions.
        self._connection = sqlite3.connect(str(path), isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        try:
            self._initialize_schema()
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def close(self):
        self._connection.close()

    @contextmanager
    def _transaction(self, write=False):
        self._connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
            self._connection.commit()
        except BaseException:
            self._connection.rollback()
            raise

    def _initialize_schema(self):
        with self._transaction(write=True):
            version = self._connection.execute("PRAGMA user_version").fetchone()[0]
            tables = self._connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if version in (1, 2):
                self._connection.execute("SELECT id, department FROM users LIMIT 0")
                self._connection.execute("SELECT id, title, department, text, position FROM documents LIMIT 0")
                if version == 1:
                    self._create_auth_tables()
                else:
                    self._connection.execute("SELECT user_id, salt, password_hash, scheme, version FROM credentials LIMIT 0")
                    self._connection.execute("SELECT token_hash, user_id, expires_at, last_seen FROM sessions LIMIT 0")
                return
            if version != 0 or tables:
                raise ValueError("Unsupported database schema")
            self._connection.execute("""
                CREATE TABLE users (
                    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
                    department TEXT NOT NULL
                        CHECK (department IN ('engineering', 'customer_support', 'hr'))
                )
            """)
            self._connection.execute("""
                CREATE TABLE documents (
                    id TEXT PRIMARY KEY NOT NULL
                        CHECK (length(id) = 7 AND id GLOB 'DOC-[0-9][0-9][0-9]'),
                    title TEXT NOT NULL CHECK (typeof(title) = 'text' AND length(trim(title)) > 0),
                    department TEXT NOT NULL
                        CHECK (department IN ('shared', 'engineering', 'customer_support', 'hr')),
                    text TEXT NOT NULL CHECK (typeof(text) = 'text' AND length(trim(text)) > 0),
                    position INTEGER NOT NULL UNIQUE
                        CHECK (typeof(position) = 'integer' AND position >= 0)
                )
            """)
            self._create_auth_tables()

    def _create_auth_tables(self):
        """Version 1 -> 2 migration, inside the caller's write transaction."""
        self._connection.execute("""
            CREATE TABLE credentials (
                user_id TEXT PRIMARY KEY NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                salt BLOB NOT NULL CHECK (typeof(salt) = 'blob' AND length(salt) = 16),
                password_hash BLOB NOT NULL CHECK (typeof(password_hash) = 'blob' AND length(password_hash) = 32),
                scheme TEXT NOT NULL CHECK (scheme = 'scrypt-v1'),
                version INTEGER NOT NULL CHECK (version > 0),
                failed_attempts INTEGER NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
                locked_until REAL NOT NULL DEFAULT 0 CHECK (locked_until >= 0)
            )
        """)
        self._connection.execute("""
            CREATE TABLE sessions (
                token_hash TEXT PRIMARY KEY NOT NULL CHECK (length(token_hash) = 64),
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                department_at_login TEXT NOT NULL
                    CHECK (department_at_login IN ('engineering', 'customer_support', 'hr')),
                created_at REAL NOT NULL,
                last_seen REAL NOT NULL CHECK (last_seen >= created_at),
                expires_at REAL NOT NULL CHECK (expires_at > created_at)
            )
        """)
        self._connection.execute("CREATE INDEX sessions_user_id ON sessions(user_id)")
        self._connection.execute("""
            CREATE TRIGGER revoke_sessions_on_department_change
            AFTER UPDATE OF department ON users
            WHEN OLD.department IS NOT NEW.department
            BEGIN
                DELETE FROM sessions WHERE user_id = NEW.id;
            END
        """)
        self._connection.execute("PRAGMA user_version = 2")

    def seed(self, users: dict, documents: list):
        """Import controlled demo data once, atomically; never replace existing data."""
        if not isinstance(users, dict) or not isinstance(documents, list):
            raise ValueError("Invalid seed data")
        user_rows = []
        for user_id in users:
            if not _usable_text(user_id):
                raise ValueError("Invalid seed user")
            user_rows.append((user_id, _user_department(user_id, users)))
        document_rows = []
        for position, document in enumerate(documents):
            if (
                not isinstance(document, dict)
                or not _valid_document_id(document.get("id"))
                or document.get("department") not in ("shared", *_DEPARTMENTS)
                or not _usable_text(document.get("title"))
                or not _usable_text(document.get("text"))
            ):
                raise ValueError("Invalid seed document")
            document_rows.append((
                document["id"], document["title"], document["department"], document["text"], position,
            ))
        with self._transaction(write=True):
            user_count = self._connection.execute("SELECT count(*) FROM users").fetchone()[0]
            document_count = self._connection.execute("SELECT count(*) FROM documents").fetchone()[0]
            if user_count or document_count:
                raise ValueError("Database already contains data")
            self._connection.executemany("INSERT INTO users (id, department) VALUES (?, ?)", user_rows)
            self._connection.executemany(
                "INSERT INTO documents (id, title, department, text, position) VALUES (?, ?, ?, ?, ?)",
                document_rows,
            )

    def seed_demo_data(self):
        self.seed(USERS, DOCUMENTS)

    def _department_for(self, user_id):
        if not isinstance(user_id, str):
            raise ValueError("Unknown user")
        row = self._connection.execute(
            "SELECT department FROM users WHERE id = ?", (user_id,),
        ).fetchone()
        users = {user_id: dict(row)} if row is not None else {}
        return _user_department(user_id, users)

    def documenti_autorizzati(self, user_id: str) -> list[str]:
        with self._transaction():
            return self._titles_for(user_id)

    def _titles_for(self, user_id):
        department = self._department_for(user_id)
        rows = self._connection.execute(
            "SELECT title FROM documents WHERE department IN (?, ?) ORDER BY position",
            _authorized_departments(department),
        ).fetchall()
        return [row["title"] for row in rows if _usable_text(row["title"])]

    def leggi_documento(self, user_id: str, document_id: str) -> dict[str, str]:
        with self._transaction():
            return self._document_for(user_id, document_id)

    def _document_for(self, user_id, document_id):
        department = self._department_for(user_id)
        if not _valid_document_id(document_id):
            raise DocumentUnavailableError("Document unavailable")
        # The database filters permissions before returning any content row to Python.
        row = self._connection.execute(
            "SELECT id, title, text FROM documents WHERE id = ? AND department IN (?, ?)",
            (document_id, *_authorized_departments(department)),
        ).fetchone()
        if row is None or not _usable_text(row["title"]) or not _usable_text(row["text"]):
            raise DocumentUnavailableError("Document unavailable")
        return dict(row)

    def _search_for(self, user_id, query, limit):
        """Internal backend primitive; caller owns the session transaction."""
        department = self._department_for(user_id)
        terms = _search_input(query, limit)
        if not terms:
            return []
        # No global ranking/index statistics or forbidden content enter Python.
        rows = self._connection.execute(
            "SELECT id, title, text FROM documents WHERE department IN (?, ?) ORDER BY position",
            _authorized_departments(department),
        )
        results = []
        try:
            for row in rows:
                if (not _valid_document_id(row["id"]) or not _usable_text(row["title"])
                        or not _usable_text(row["text"])):
                    continue
                excerpt = _matching_excerpt(row["title"], row["text"], terms)
                if excerpt is not None:
                    results.append({"id": row["id"], "title": row["title"], "excerpt": excerpt})
                    if len(results) == limit:
                        break
        finally:
            rows.close()
        return results


def create_demo_database(path: str | Path):
    """Create a new demo file; refuse to overwrite any existing file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb"):
        pass
    with SQLiteDocumentStore(path) as store:
        store.seed_demo_data()


if __name__ == "__main__":
    database_path = Path(__file__).parent / "data" / "lab.sqlite3"
    try:
        create_demo_database(database_path)
    except FileExistsError:
        print("Database already exists; existing data was not changed.")
    else:
        print(f"Created synthetic demo database: {database_path}")
