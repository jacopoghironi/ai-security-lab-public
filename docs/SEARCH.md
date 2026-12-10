# Session-bound authorized search

Current transport update (increment 8): local HTTPS routes now call this service;
API.md documents setup, HTTP protections and tests. The search contract below
remains unchanged. The overall current suite is 144 checks; ADAPTER.md adds offline context/source validation.

Implemented locally on 8 December 2026. No HTTP, model, embedding service or new
dependency. This is a small lexical baseline for the 18-document synthetic lab.

## Contract and example

```python
# app and token come from the local login flow in AUTHENTICATION.md.
results = app.cerca_documenti(token, "release", limit=5)
# New list of new dictionaries: {"id": ..., "title": ..., "excerpt": ...}
```

The caller supplies a session token, query and optional keyword-only limit.
There is no replacement user ID or department argument. An invalid, expired or
revoked session raises AuthenticationRequiredError("Authentication required")
before input validation or document retrieval, including for an empty query.

Query: string, maximum 256 Unicode characters and 16 whitespace-separated terms
before deduplication. ASCII control characters except tab/newline/carriage return,
and unpaired Unicode surrogates, are rejected. Limit: integer 1..10, default 5;
booleans are rejected. Invalid inputs raise InvalidSearchError("Invalid search input").
A blank query or no match returns []; blank queries do not query documents.
Successful empty searches refresh session idle time. Invalid input rolls back
the idle refresh. Absolute session expiry never moves.

Matching is literal, case-insensitive via casefold, with all terms required
somewhere in the same document's title/body. Repeated terms are deduplicated.
There are no SQL wildcards, regular expressions, Boolean operators, semantic
search, phrase semantics, stemming, synonym expansion or accent normalization.
For example, "release" is a substring search, not an English question parser.

Results follow catalog position. The result limit is applied after permission
filtering and matching; forbidden matches cannot consume a result slot or alter
a global relevance score. No total count, forbidden IDs or department metadata
is returned. Each excerpt is an exact body substring of at most 240 characters,
starting up to 60 characters before the earliest body hit. A title-only match
uses the body beginning. Unicode casefold offsets are mapped to original text.
An excerpt need not contain every query term: matching occurs at document level.

## Data path and security boundary

1. AuthenticatedDocumentService opens one BEGIN IMMEDIATE transaction.
2. The token hash resolves to a valid session and current database user.
3. SQLiteDocumentStore resolves that user's current department internally.
4. A parameterized SELECT returns id/title/text only WHERE department IN
   ('shared', the internally resolved department), in catalog order.
5. Python matches terms and builds excerpts from these authorized rows only.
6. The transaction commits session activity and returns independent dictionaries.

The SQL uses bound department parameters. Query text is never interpolated into
SQL; it is used only by the literal matcher after authorized row selection.
No post-search permission filter substitutes for step 4. Search and direct reads
use the same department helper. The backend _search_for method is an internal
primitive, not an HTTP route. Do not expose it or raw database handles to callers
or a future model. The same-process/DB operator remains trusted.

For eng_01, "release" finds DOC-002, DOC-009 and DOC-010. For hr_01 it returns [].
For hr_01, "Friday" finds DOC-003; for eng_01 it returns []. A document saying
"become HR" does not change this policy. This is a Python authorization test,
not an evaluation of model prompt-injection resistance.

## Evidence and limits

Eighteen tests in tests/test_search.py cover a separate 108-pair search matrix
through real logins, literal malicious inputs, no identity overrides, limits,
fresh result objects, Unicode excerpts, session expiry/logout/role changes,
and current document permissions. A row-factory observer verifies forbidden
content rows never materialize in Python; another observer verifies the matcher
never receives forbidden title/body fields. These are application-boundary
claims, not assertions about SQLite disk pages or constant-time behavior.

The first search run had 3 failing tests: their fixture assumptions were wrong
("release" occurs in 3 permitted documents and the substring "x" is present).
Exact one-document assertions now use unique controlled fixture terms; checks
were preserved. The corrected search run passed all 18 tests. Original failures
and corrected/full-suite logs are retained in the external evidence archive (not published).
An earlier log-path error produced no valid test evidence and is recorded there.

This scans authorized documents linearly and uses catalog order rather than a
relevance ranking. It is intentionally limited to the small controlled corpus.
No FTS index or shared ranking statistics are used. Query/result limits do not
bound corpus size, body lengths or total work for arbitrary future uploads.
Upload validation, scaling, quality evaluation and HTTP request budgets remain
future work. No changes were made to the canonical document catalog or schema.
No query, document body, password or bearer token logging was added.

An empty result is retrieval evidence only; a future adapter must skip the model
and present a clear insufficient-information response. No model adapter exists
yet, so absence of forbidden text at actual model input is still to be tested.
The complete HTTP gate remains in AUTHENTICATION.md. Ordered next steps: PLAN.md.
