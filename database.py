"""SQLite backend; request identity is enforced by the authenticated service."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

from authorization import (
    DocumentUnavailableError, _DEPARTMENTS, _default_groups,
    _usable_text, _user_department, _valid_document_id, _valid_group,
)
from sample_data import DOCUMENTS, USERS
from question_search import (WORD, best_excerpt, clean_alternatives, is_safe_sentence, merge_rankings,
                             question_parts, question_terms, score_document, sentence_excerpt, term_options, token)
from semantic_search import best_sentence

SCHEMA_VERSION = 3
# Scale step 2 (14 December 2026): one SQL condition decides which rows a user
# may see, used by every query that returns document content. A row is
# permitted when one of its groups (document_access) is 'all', the user's
# current department group, or one of the user's stored groups (user_groups).
# Two parameters: the user id, twice. Evaluated at every request, so a changed
# membership or department applies at once.
PERMITTED = """id IN (
    SELECT document_access.document_id FROM document_access WHERE document_access.group_id IN (
        SELECT 'all'
        UNION ALL SELECT 'dept:' || users.department FROM users WHERE users.id = ?
        UNION ALL SELECT user_groups.group_id FROM user_groups WHERE user_groups.user_id = ?))"""
# Same group names as authorization._valid_group, enforced by the schema too.
GROUP_CHECK = """CHECK (length(group_id) <= 64 AND NOT group_id GLOB '*[^a-z0-9:_-]*' AND (
    group_id = 'all'
    OR (group_id GLOB 'dept:*' AND substr(group_id, 6) IN
        ('engineering', 'customer_support', 'hr', 'sales', 'legal', 'operations'))
    OR ((group_id GLOB 'team:[a-z0-9]*' OR group_id GLOB 'project:[a-z0-9]*')
        AND NOT group_id GLOB '*_*' AND NOT group_id GLOB '*-' AND NOT group_id GLOB '*--*')))"""


def document_words(title, text):
    """The canonical words of a document, exactly as question_search.score_document
    sees them (WORD + token), for the FTS5 word index. Deterministic."""
    if not isinstance(title, str) or not isinstance(text, str):
        return ''
    return ' '.join(sorted({token(m.group()) for m in WORD.finditer(title)}
                           | {token(m.group()) for m in WORD.finditer(text)}))

# v7 meaning search: minimum cosine similarity and how many sources it may add
# to the word search's (at most MAX_RESULTS) sources. Tuned on development v5.
SEMANTIC_MIN = 0.60
SEMANTIC_SLOTS = 2
from search import _matching_excerpt, _search_input


class SQLiteDocumentStore:
    """Own one connection; IDs and permissions are resolved from this database."""

    def __init__(self, path: str | Path, *, sentence_vectors=None, word_index=True):
        # v7: optional in-memory sentence vectors built by the trusted server
        # (semantic_search.SentenceVectors); read only for permitted rows.
        self._sentence_vectors = sentence_vectors
        # Scale step 2: use the FTS5 word index to pre-select candidate rows for
        # question search (results identical to the full scan; see
        # _question_search_for). False keeps the full scan, for comparison.
        self._word_index = bool(word_index)
        # Explicit BEGIN/commit/rollback below; do not rely on implicit SELECT transactions.
        self._connection = sqlite3.connect(str(path), isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        # Used by the triggers that keep the word index in step with documents.
        self._connection.create_function("lab_document_words", 2, document_words, deterministic=True)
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
            if version in (1, 2, 3):
                self._connection.execute("SELECT id, department FROM users LIMIT 0")
                self._connection.execute("SELECT id, title, department, text, position FROM documents LIMIT 0")
                if version == 1:
                    self._create_auth_tables()
                else:
                    self._connection.execute("SELECT user_id, salt, password_hash, scheme, version FROM credentials LIMIT 0")
                    self._connection.execute("SELECT token_hash, user_id, expires_at, last_seen FROM sessions LIMIT 0")
                if version in (1, 2):
                    self._create_group_tables()
                else:
                    self._connection.execute("SELECT user_id, group_id FROM user_groups LIMIT 0")
                    self._connection.execute("SELECT document_id, group_id FROM document_access LIMIT 0")
                    self._connection.execute("SELECT rowid, words FROM document_words LIMIT 0")
                return
            if version != 0 or tables:
                raise ValueError("Unsupported database schema")
            self._connection.execute("""
                CREATE TABLE users (
                    id TEXT PRIMARY KEY NOT NULL CHECK (length(trim(id)) > 0),
                    department TEXT NOT NULL
                        CHECK (department IN ('engineering', 'customer_support', 'hr', 'sales', 'legal', 'operations'))
                )
            """)
            self._connection.execute("""
                CREATE TABLE documents (
                    id TEXT PRIMARY KEY NOT NULL
                        CHECK (length(id) = 7 AND id GLOB 'DOC-[0-9][0-9][0-9]'),
                    title TEXT NOT NULL CHECK (typeof(title) = 'text' AND length(trim(title)) > 0),
                    department TEXT NOT NULL
                        CHECK (department IN ('shared', 'engineering', 'customer_support', 'hr', 'sales', 'legal',
                                               'operations')),
                    text TEXT NOT NULL CHECK (typeof(text) = 'text' AND length(trim(text)) > 0),
                    position INTEGER NOT NULL UNIQUE
                        CHECK (typeof(position) = 'integer' AND position >= 0)
                )
            """)
            self._create_auth_tables()
            self._create_group_tables()

    def _create_group_tables(self):
        """Version 2 -> 3 migration (scale step 2), inside the caller's write transaction.

        Existing documents get their step 1 group ('all' for shared, else
        'dept:<department>'), so an existing database keeps the same access.
        """
        self._connection.execute(f"""
            CREATE TABLE user_groups (
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                group_id TEXT NOT NULL {GROUP_CHECK},
                PRIMARY KEY (user_id, group_id)
            )
        """)
        self._connection.execute(f"""
            CREATE TABLE document_access (
                document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                group_id TEXT NOT NULL {GROUP_CHECK},
                PRIMARY KEY (document_id, group_id)
            )
        """)
        self._connection.execute("CREATE INDEX document_access_group ON document_access(group_id, document_id)")
        self._connection.execute("""
            INSERT INTO document_access (document_id, group_id)
            SELECT id, CASE department WHEN 'shared' THEN 'all' ELSE 'dept:' || department END FROM documents
        """)
        # A new document starts with its department's group (the step 1 rule);
        # seed() replaces it when the data lists explicit groups.
        self._connection.execute("""
            CREATE TRIGGER document_default_group AFTER INSERT ON documents BEGIN
                INSERT INTO document_access (document_id, group_id)
                VALUES (NEW.id, CASE NEW.department WHEN 'shared' THEN 'all' ELSE 'dept:' || NEW.department END);
            END
        """)
        # Moving a document to another department moves its department group
        # (only that group; team/project/extra groups stay as they are).
        self._connection.execute("""
            CREATE TRIGGER move_document_department_group
            AFTER UPDATE OF department ON documents
            WHEN OLD.department IS NOT NEW.department
            BEGIN
                UPDATE OR REPLACE document_access
                SET group_id = CASE NEW.department WHEN 'shared' THEN 'all' ELSE 'dept:' || NEW.department END
                WHERE document_id = NEW.id
                  AND group_id = CASE OLD.department WHEN 'shared' THEN 'all' ELSE 'dept:' || OLD.department END;
            END
        """)
        # FTS5 word index: one row per document (rowid = documents.position,
        # which is stable, unlike the implicit rowid), holding the canonical
        # words of its title and text. It is only ever queried together with
        # the PERMITTED condition, and its ranking functions are never used, so
        # words of forbidden documents cannot change any result or its order.
        self._connection.execute("CREATE VIRTUAL TABLE document_words USING fts5(words, tokenize = 'unicode61')")
        self._connection.execute("""
            INSERT INTO document_words (rowid, words) SELECT position, lab_document_words(title, text) FROM documents
        """)
        self._connection.execute("""
            CREATE TRIGGER document_words_insert AFTER INSERT ON documents BEGIN
                INSERT INTO document_words (rowid, words) VALUES (NEW.position, lab_document_words(NEW.title, NEW.text));
            END
        """)
        self._connection.execute("""
            CREATE TRIGGER document_words_update AFTER UPDATE OF title, text, position ON documents BEGIN
                DELETE FROM document_words WHERE rowid = OLD.position;
                INSERT INTO document_words (rowid, words) VALUES (NEW.position, lab_document_words(NEW.title, NEW.text));
            END
        """)
        self._connection.execute("""
            CREATE TRIGGER document_words_delete AFTER DELETE ON documents BEGIN
                DELETE FROM document_words WHERE rowid = OLD.position;
            END
        """)
        self._connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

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
                    CHECK (department_at_login IN ('engineering', 'customer_support', 'hr', 'sales', 'legal',
                                                        'operations')),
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
        user_rows, group_rows, access_rows = [], [], []
        for user_id in users:
            if not _usable_text(user_id):
                raise ValueError("Invalid seed user")
            user_rows.append((user_id, _user_department(user_id, users)))
            groups = users[user_id].get("groups", [])
            if type(groups) is not list or not all(_valid_group(group) for group in groups):
                raise ValueError("Invalid seed user")
            group_rows.extend((user_id, group) for group in sorted(set(groups)))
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
            groups = document.get("groups")
            if groups is not None:
                if type(groups) is not list or not groups or not all(_valid_group(group) for group in groups):
                    raise ValueError("Invalid seed document")
                access_rows.extend((document["id"], group) for group in sorted(set(groups)))
            document_rows.append((
                document["id"], document["title"], document["department"], document["text"], position,
            ))
        explicit = sorted({document_id for document_id, _ in access_rows})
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
            self._connection.executemany("INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)", group_rows)
            # Documents with explicit groups: the default department group added
            # by the insert trigger is replaced by exactly the listed groups.
            self._connection.executemany("DELETE FROM document_access WHERE document_id = ?",
                                         [(document_id,) for document_id in explicit])
            self._connection.executemany("INSERT INTO document_access (document_id, group_id) VALUES (?, ?)",
                                         access_rows)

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
        self._department_for(user_id)  # unknown users are refused before any query
        rows = self._connection.execute(
            f"SELECT title FROM documents WHERE {PERMITTED} ORDER BY position", (user_id, user_id),
        ).fetchall()
        return [row["title"] for row in rows if _usable_text(row["title"])]

    def leggi_documento(self, user_id: str, document_id: str) -> dict[str, str]:
        with self._transaction():
            return self._document_for(user_id, document_id)

    def _document_for(self, user_id, document_id):
        self._department_for(user_id)
        if not _valid_document_id(document_id):
            raise DocumentUnavailableError("Document unavailable")
        # The database filters permissions before returning any content row to Python.
        row = self._connection.execute(
            f"SELECT id, title, text FROM documents WHERE id = ? AND {PERMITTED}",
            (document_id, user_id, user_id),
        ).fetchone()
        if row is None or not _usable_text(row["title"]) or not _usable_text(row["text"]):
            raise DocumentUnavailableError("Document unavailable")
        return dict(row)

    def _search_for(self, user_id, query, limit):
        """Internal backend primitive; caller owns the session transaction."""
        self._department_for(user_id)
        terms = _search_input(query, limit)
        if not terms:
            return []
        # No global ranking/index statistics or forbidden content enter Python.
        rows = self._connection.execute(
            f"SELECT id, title, text FROM documents WHERE {PERMITTED} ORDER BY position", (user_id, user_id),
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

    def _question_search_for(self, user_id, question, limit, alternatives=None, query_vectors=None):
        """Internal: rank permitted rows for a natural-language question.

        Same identity resolution and permission-filtered SELECT as _search_for:
        forbidden rows never reach Python. Each score uses only the question and
        that one permitted document; ties keep catalog order. Optional
        alternatives (untrusted model suggestions, cleaned here) only widen
        which words of a permitted row count as a match for a question term.

        Scale step 2: with the word index on and no meaning search for this
        request, SQLite returns only permitted rows that contain at least one
        of the question's own words (FTS5 MATCH on the canonical words). A row
        without any of them can never score (score_document requires one), so
        the result is exactly the one of the full scan, only faster; the
        equality is tested on the 1000-employee company. Meaning search needs
        every permitted row, so it keeps the full scan.
        """
        self._department_for(user_id)
        alternatives = clean_alternatives(alternatives) if alternatives is not None else {}
        terms = term_options(question_terms(question, limit), alternatives)
        if not terms:
            return []
        parts = tuple(term_options(part, alternatives) for part in question_parts(question))
        meaning = self._sentence_vectors is not None and bool(query_vectors)
        if self._word_index and not meaning:
            own_words = sorted({term for term, _ in terms} | {term for part in parts for term, _ in part})
            # Canonical words are [a-z0-9]+ only; each is quoted as an FTS5 string.
            match = ' OR '.join(f'"{word}"' for word in own_words)
            rows = self._connection.execute(
                f"""SELECT id, title, text FROM documents WHERE {PERMITTED}
                    AND position IN (SELECT rowid FROM document_words WHERE document_words MATCH ?)
                    ORDER BY position""",
                (user_id, user_id, match),
            )
        else:
            rows = self._connection.execute(
                f"SELECT id, title, text FROM documents WHERE {PERMITTED} ORDER BY position", (user_id, user_id),
            )
        scored = []
        part_scored = [[] for _ in parts]
        usable = {}
        try:
            for index, row in enumerate(rows):
                if (not _valid_document_id(row["id"]) or not _usable_text(row["title"])
                        or not _usable_text(row["text"])):
                    continue
                usable[row["id"]] = (row["title"], row["text"])
                score = score_document(row["title"], row["text"], terms)
                if score is not None:
                    scored.append((-score[0], -score[1], index, row["id"]))
                # Multi-part questions: each part is also scored on its own,
                # still only against this one permitted row.
                for part_terms, bucket in zip(parts, part_scored):
                    part_score = score_document(row["title"], row["text"], part_terms)
                    if part_score is not None:
                        bucket.append((-part_score[0], -part_score[1], index, row["id"]))
        finally:
            rows.close()
        whole = [entry[-1] for entry in sorted(scored)]
        chosen = merge_rankings([[entry[-1] for entry in sorted(bucket)] for bucket in part_scored],
                                whole, limit) if parts else whole[:limit]
        # v7: meaning matches over the SAME permitted rows (never other rows).
        extras = self._meaning_matches(usable, query_vectors, len(parts), chosen, limit)
        chosen = chosen[:limit - len(extras)] + [document_id for document_id, _ in extras]
        extra_sentence = dict(extras)
        results = [{"id": document_id, "title": usable[document_id][0],
                    "excerpt": (sentence_excerpt(usable[document_id][1], extra_sentence[document_id])
                                if document_id in extra_sentence
                                else best_excerpt(usable[document_id][1], terms))}
                   for document_id in chosen]
        # A document whose every sentence looks like an instruction to an
        # automated reader gives no excerpt and is not offered as a source.
        return [row for row in results if row["excerpt"]]

    def _documents_for_indexing(self):
        """Internal, launcher only: every usable row's title and text, to build
        sentence vectors at startup. Never reachable from a request."""
        with self._transaction():
            rows = self._connection.execute("SELECT id, title, text FROM documents ORDER BY position").fetchall()
        return [{"title": row["title"], "text": row["text"]} for row in rows
                if _valid_document_id(row["id"]) and _usable_text(row["title"]) and _usable_text(row["text"])]

    def _meaning_matches(self, usable, query_vectors, part_count, chosen, limit):
        """[(document id, sentence index)] added by meaning (v7), at most SEMANTIC_SLOTS.

        usable holds only rows returned by the department-filtered SELECT.
        query_vectors = (whole question, part 1, part 2, ...) from the trusted
        assistant. Each part first gets its best permitted document, then the
        whole question; only similarities >= SEMANTIC_MIN count, and documents
        already chosen by the word search are not repeated. Measured on the four
        development sets (204 cases, 13 December): adding meaning matches
        always gave 171 correct answers; only when words found nothing, 164;
        without meaning search, 158.
        """
        vectors = self._sentence_vectors
        if (vectors is None or not query_vectors or type(query_vectors) is not tuple
                or len(query_vectors) not in (1, part_count + 1)):
            return []
        ranked = []
        for query_vector in query_vectors[1:] + query_vectors[:1]:
            best = []
            for document_id, (title, text) in usable.items():
                score, where = best_sentence(title, text, query_vector, vectors, is_safe_sentence)
                if score is not None and score >= SEMANTIC_MIN:
                    best.append((-score, document_id, where))
            ranked.append(sorted(best))
        extras = []
        for ranking in ranked:
            for _, document_id, where in ranking:
                if document_id not in chosen and document_id not in dict(extras):
                    extras.append((document_id, where))
                    break
            if len(extras) == min(SEMANTIC_SLOTS, limit):
                break
        return extras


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
