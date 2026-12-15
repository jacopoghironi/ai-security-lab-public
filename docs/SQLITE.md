# SQLite storage and data flow

Current schema is version 2 with credentials and sessions; base catalog storage
remains as described below. Application requests must use AuthenticatedDocumentService;
raw user-ID reads below are trusted backend/reference operations. See AUTHENTICATION.md.

Implemented locally on 8 December 2026. Runtime: Python 3.12.16, SQLite 3.53.1,
standard library only. Current priorities and remaining work: PLAN.md.

## Initialize and use

From the canonical project folder, with Python configured:

```text
python -B database.py
```

This creates data/lab.sqlite3 with schema version 1 and synthetic demo data.
An existing file is never overwritten. The exclusive file-creation guard and
the seed method both refuse replacement. A failed initialization may leave the
new schema file, but a failed seed cannot leave a partial user/document import.
Opening an existing store never automatically reseeds it.

```python
from database import SQLiteDocumentStore
from authorization import DocumentUnavailableError

with SQLiteDocumentStore("data/lab.sqlite3") as store:
    titles = store.documenti_autorizzati("eng_01")
    document = store.leggi_documento("eng_01", "DOC-002")
```

The with block closes the connection explicitly through the store. A connection
is owned by one store and uses SQLite's default same-thread restriction. The
operator chooses the database path; it is not an untrusted request parameter.
No API or authentication is added by using this class.

## Tables

| Table | Fields | Main constraints |
|---|---|---|
| users | id, department | Unique non-null ID; one of three departments |
| documents | id, title, department, text, position | Unique exact ASCII document ID; valid department; required text; unique non-negative catalog position |

Position preserves the existing catalog order. Demo source data remains in
sample_data.py for reproducible initialization. The database is the runtime
source for SQLiteDocumentStore; it does not fall back to global USERS when a
lookup fails. The in-memory functions remain a reference for contract tests,
not another project or application instance. Both backends share ID/text
validation, department resolution and the permitted-department allowlist.

## Authorized request, step by step

1. Start an explicit read transaction.
2. Look up the supplied demo user ID in users using a bound parameter.
3. Validate its internal department; unknown users stop before document queries.
4. Construct the shared/own-department allowlist using the common Python helper.
5. Bind document ID and department values to the SQL query. The WHERE clause
   filters permissions before returning any content row to Python.
6. Validate required output fields, return a fresh dict, and commit/close the
   transaction. On failure roll back. Title lists select titles only.

The SQL read uses values separately from SQL syntax:

```sql
SELECT id, title, text FROM documents
WHERE id = ? AND department IN (?, ?)
```

No caller value is concatenated into SQL. A test includes a known user ID that
looks like SQL and verifies literal lookup rather than an expanded condition.
This does not prove that every possible future query is safe; keep this pattern
and its tests when adding search and sessions.

## Transactions and limits

Seed data is validated, then inserted within one write transaction. Duplicate
IDs trigger a constraint error and roll back both tables. Unknown schema versions
or pre-existing unversioned tables are refused rather than silently adopted.
Version 1 opening checks required columns; it does not authenticate the file or
fully audit externally modified constraints. The DB file is trusted local data.

User and document lookups share one explicit read transaction. A request sees
one snapshot; a permission change committed during it applies to the next
request. A two-connection WAL test verifies this behavior. Immediate cancellation
of in-progress reads after revocation is not implemented. WAL is enabled only
inside that test; the demo uses SQLite's default journal mode.

Row-factory tests verify that a forbidden document query returns no content row
to Python. They do not prove that the database engine never reads a disk page
containing restricted data. SQLite does not isolate a person who can directly
open the file; operating-system access and actual authentication remain separate.
No encryption, migration framework, HTTP handler, audit log or AI evaluation is
claimed. .gitignore excludes the binary database; future users recreate it from
schema code and synthetic fixtures.

## Evidence and sources

45 methods passed, no skips. All 30 reference tests still pass. Fifteen new
SQLite methods cover exact title lists, 108 access pairs, persistence, no fallback,
SQL-looking IDs, generic errors, output minimization, constraints, atomic seeding,
no replacement, permission changes and a concurrent snapshot. Logs and hashes:
the external evidence archive (not published). An initial test left its own auxiliary SQLite handle
open on Windows; it was corrected to close explicitly, without weakening checks.

Primary references read 8 December 2026:

- [Python sqlite3: parameter binding and transactions](https://docs.python.org/3.12/library/sqlite3.html)
- [SQLite transaction semantics](https://www.sqlite.org/lang_transaction.html)
- [SQLite table constraints](https://www.sqlite.org/lang_createtable.html)

Next priority: real session identity before an HTTP API. The common security
requirements remain in SECURITY.md; progress is tracked in PLAN.md.
