# AI Security Lab — Secure Document Assistant

A local learning lab by Jacopo Ghironi, using only synthetic NebulaDesk data.
Session-authenticated local reads/search, SQLite storage and the representative dataset
are implemented, with a local-only HTTPS FastAPI adapter. The browser interface
and full AI assistant remain planned.

A deterministic offline adapter now exercises authorized context and citation
validation via POST /api/ask. It explicitly labels its result as simulated;
there is no real LLM, provider connection or paid request.

Current budget: EUR 0. The proposed next step is local Ollama + qwen3:4b-instruct,
with cloud disabled and no billing/fallback. [Concrete zero-cost proposal](docs/ZERO_COST_MODEL_PROPOSAL.md)
and [data/evaluation policy](docs/PRIVACY.md). No runtime/model was installed by
this preparation. Fifteen development and five frozen holdout cases are ready
in evals/; their two input/oracle checks passed, without a model evaluation.

Project priorities and completed/remaining work: [general plan](docs/PLAN.md).

## Authorized titles and representative dataset

Six representative demo users and 18 English documents are included. These are
sample identities for the fictional company, not its entire staff. The existing function name
`documenti_autorizzati(user_id)` is retained; its return value is now a new list
of title strings, not document dictionaries or document IDs.

| Demo users | Internal department | Visible documents |
|---|---|---|
| `eng_01`, `eng_02` | `engineering` | 6 shared + 4 Engineering = 10 |
| `support_01`, `support_02` | `customer_support` | 6 shared + 4 Support = 10 |
| `hr_01`, `hr_02` | `hr` | 6 shared + 4 HR = 10 |
| Unknown, empty, or invalid ID | None | `ValueError` |

See [the catalog and access matrix](docs/DATASET.md) for all 18 document titles
and IDs. The catalog contains 6 shared documents and 4 restricted documents per
department. Every demo user is denied the other 8 departmental documents.

The program reads the department from `USERS`. It includes shared documents
and same-department documents, preserving catalog order. Other departments are
excluded. Unknown users are rejected even when the catalog is empty.

A missing or invalid user department is rejected. Missing or unrecognized document
departments and missing or invalid titles are excluded. This is limited validation
of the fields used here, not a complete schema validator: catalog entries and
user records are still program-controlled dictionaries.

The document body is never used to assign permissions. `shared` means shared
among known lab users, not public Internet access. All demo titles and bodies
are in English. There is no model call or paid service.

## Session-authenticated application boundary

Use AuthenticatedDocumentService for protected application operations. It takes
an opaque session token and resolves the user internally; it does not accept a
replacement user ID or department on reads. Raw user-ID-based methods shown
below remain trusted backend/reference operations, not future HTTP endpoints.

```python
from getpass import getpass
from database import SQLiteDocumentStore
from authentication import AuthenticatedDocumentService

with SQLiteDocumentStore("data/lab.sqlite3") as store:
    app = AuthenticatedDocumentService(store)
    token = app.login("eng_01", getpass("Lab password: "))
    document = app.leggi_documento(token, "DOC-002")
    results = app.cerca_documenti(token, "release", limit=5)
    app.logout(token)
```

A trusted local operator must provision the chosen lab-only password first;
none were set by the assistant. See [authentication setup, data flow and limits](docs/AUTHENTICATION.md).
Password hashes use production-cost scrypt; session storage keeps only token
hashes. Login cooldown, logout, idle/absolute expiry and revocation are tested.
The local API now uses Secure/HttpOnly/SameSite Strict cookies, origin/custom
header checks, pre-hash budgets and verified TLS. See [local HTTPS API setup,
routes, tests and limits](docs/API.md). No server remains running after tests.

## Authorized lexical search

`app.cerca_documenti(token, query, limit=5)` returns fresh dictionaries containing
only id, title and excerpt. SQL restricts documents to the session user's allowed
departments before matching or snippet construction. All literal query terms
must match the title/body; results follow catalog order, with at most 10 rows
and 240 characters per excerpt. Blank/no matches return []. Queries cannot
choose identity, grant permissions or inject SQL. This is a lexical baseline,
not semantic search. [Search contract, examples, tests and limits](docs/SEARCH.md).

## Persistent SQLite backend

Initialize the synthetic local database once:

```text
python -B database.py
```

The file data/lab.sqlite3 is excluded from Git and will not be overwritten if it
already exists. For runtime reads, use the SQLite backend:

```python
from database import SQLiteDocumentStore

with SQLiteDocumentStore("data/lab.sqlite3") as store:
    store.documenti_autorizzati("eng_01")
    store.leggi_documento("eng_01", "DOC-002")
```

Both operations resolve identity from the database and filter by the common
permitted-department allowlist. SQL values use bound parameters; catalog order
is preserved. See [SQLite storage and transaction semantics](docs/SQLITE.md).
The standalone in-memory functions below remain reference examples and tests.

## Read an authorized document by ID

```python
from authorization import leggi_documento, DocumentUnavailableError

leggi_documento("eng_01", "DOC-002")  # New dict: id, title, text
leggi_documento("eng_01", "DOC-003")  # DocumentUnavailableError: Document unavailable
```

The reader resolves the internal user, validates the entire ID, requires a
unique match, then checks the department before reading title or body. Missing,
forbidden, ambiguous and unusable documents share a generic document error.
A caller's edits to the result cannot change the source catalog. Unknown users
are rejected before scanning the catalog. See [the data flow and contract](docs/DOCUMENT_ACCESS.md)
and [the implemented security controls and remaining AI gates](docs/SECURITY.md).

## Authentication boundary and remaining gates

The authenticated service checks persisted sessions before document access.
The earlier in-memory functions and raw SQLite methods simulate a chosen user;
keep them internal. The API uses the authenticated service and the local HTTP
protections in [API.md](docs/API.md). The supported launcher
binds only to 127.0.0.1 over TLS; public deployment is outside this lab profile.
See [security evidence](docs/SECURITY.md).
Misleading-document-string tests verify program authorization, not an AI model's
resistance to prompt injection. No model is connected.

## Run and inspect

The core remains standard-library Python. The HTTPS API and its tests now need
the pinned dependencies. Python 3.12.10 (python.org, per-user install) on Windows
was verified on 10 December 2026: 146 tests passed. From this folder:

```text
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

On Linux, interpreter paths differ; Linux instructions have not been verified.

In an IDE such as Spyder, open `authorization.py` from this project, set the
working directory to this project folder, and run the file. In its console, inspect:

```python
documenti_autorizzati("eng_01")
documenti_autorizzati("hr_01")
documenti_autorizzati("support_01")
documenti_autorizzati("unknown_01")  # Expected ValueError.
```

This IDE workflow is an instruction to try, not a verified GUI result.

## Verification and learning method

Current simulated-adapter increment: 144 tests passed on 8 December 2026
with Python 3.12.16 on Windows in the project folder.
Both the reference and SQLite backends share validation and the department
allowlist. Separate 108-pair matrices check authenticated reads and search. SQLite tests
also cover persistence, bound parameters, constraints, rollback, output rows and
concurrent snapshot behavior. HTTP tests also check 108 read/search pairs,
CSRF/origin boundaries, pre-KDF limits and a verified live TLS flow. Evidence:
the external evidence archive (not published)
and its test log. Earlier increment logs remain historical evidence.
The first search run had 3 failing tests caused by incorrect fixture assumptions;
these were reported, corrected with unique fixture terms and rerun successfully.
The first API run had one failed chunked-body check; a duplicate middleware
limit was removed, preserving the 8 KiB cap and strengthening error checks.
All final checks pass; original logs are retained.
The new adapter checks passed 27/27 initially and 144/144 in the full suite,
without any failure. They observe actual adapter input for all 108 pairs, reject
out-of-context citations and discard output after tested session/context changes.

Increment 1 was prepared on 7 December and applied on 8 December, with six patch
hashes verified and 13 successful tests before the dataset was expanded. Its
patch, manifest and logs are historical records and must not be reapplied.
See `docs/STATE.md` for current status and remaining limits.

Tests check exact allowed title lists, denial cases, missing metadata, empty
catalogs, source data preservation, and independence between calls. Expected
titles are explicit examples rather than values computed by the same filter.
Both users in each department are checked. Dataset tests also check the reviewed
classification of every ID, the six-user mapping, unique IDs and usable records.
These are checks of the static dataset, not a runtime schema validator.

We define requirements, generate a small complete implementation with AI
assistance, run meaningful tests, review data flow and important choices, and
document limitations. The code is developed with AI assistance and reviewed by
the author, who studies, tests and explains each increment.

Browser interface, real model integration, semantic citation support, AI
evaluations, and persistent logging are planned. Test success is not a general
security guarantee. No public deployment is created here.

Current state: `docs/STATE.md`.

## Offline answer adapter

`DocumentAssistant(service).rispondi(token, "release")` and POST /api/ask build
immutable context from authenticated search. Empty results skip the adapter;
otherwise a fresh stateless simulator quotes one excerpt. The program validates
output/citation bounds and membership in the exact request context, rechecks
session/source validity after generation and builds public sources from server
metadata. No user/department/system/context/provider override is accepted.
[Contract, data flow, examples, evidence and limits](docs/ADAPTER.md).

## Local Git and GitHub

Branch: `main`. Origin:
`https://github.com/jacopoghironi/ai-security-lab.git`.
The local identity uses GitHub's noreply email. See
[local versioning](docs/VERSIONING.md) for staging, commits and pushing.
The external checkpoint report in the external evidence archive (not published)
records the exact local commit and observed remote synchronization outcome.
The first GitHub checkpoint was 3991a82. The latest increment manifest records
the newer local version and its actual remote synchronization status.
