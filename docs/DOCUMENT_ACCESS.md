# Direct document access - increment 4

This document describes the trusted reference read contract. Current application
requests use the token-based AuthenticatedDocumentService in AUTHENTICATION.md.
Do not expose the reference user-ID function directly through an HTTP API.

Implemented locally on 8 December 2026. Data remains six representative users
and 18 synthetic English documents. No database, HTTP API or AI call is added.

## Public contract

```python
from authorization import leggi_documento, DocumentUnavailableError

release = leggi_documento("eng_01", "DOC-002")
print(release["title"])  # Demo release procedure
print(release["text"])   # Authorized demo procedure body

try:
    leggi_documento("eng_01", "DOC-003")
except DocumentUnavailableError as error:
    print(str(error))  # Document unavailable
```

A successful read returns a new dictionary with only id, title and text strings.
It does not return the source record or internal metadata. IDs must exactly
match DOC- followed by three ASCII digits. Whitespace, extra parameters, paths,
wrong types and alternate Unicode digits are rejected; there is no trimming or
implicit conversion. IDs are catalog keys, not filenames or SQL expressions.

| Request | Result |
|---|---|
| eng_01, DOC-002 | Engineering release document |
| hr_01, DOC-002 | DocumentUnavailableError: Document unavailable |
| eng_01, DOC-003 | Same generic error; no HR title/body returned |
| support_02, DOC-012 | Support escalation document |
| Any known valid user, DOC-001 | Shared welcome document |
| Known valid user, DOC-999 | Same generic document error |
| Unknown/invalid user | ValueError: Unknown user, before catalog access |
| Known user with invalid internal department/record | ValueError: Invalid user department |

## Data flow, in order

1. _user_department validates the ID and obtains the department from USERS.
2. Validate the entire requested document ID, without using it as a file path.
3. Scan only record IDs; exactly one matching dictionary must exist. Duplicate
   IDs are ambiguous and denied, even if one of the duplicates is authorized.
4. _document_is_authorized applies the same shared-or-own-department policy used
   by documenti_autorizzati. A missing/invalid department grants no access.
5. Only after permission succeeds, read and validate title and text. Empty,
   missing or non-string values make this document unavailable.
6. Return a new dictionary with the three permitted fields. All values are
   strings; changing this result cannot mutate the source catalog.

No permission result is cached. Later calls recheck current internal metadata.
The title list continues to validate title plus department; direct reads also
require a unique valid ID and usable body. A broken internal record may therefore
have a listed authorized title but still be unavailable for reading.

## Evidence and limits

30 deterministic methods passed with Python 3.12.16 on Windows, zero skips.
The complete 6-user by 18-ID matrix checks 108 pairs: 60 allowed and 48 denied.
Expected allowed IDs are specified independently of catalog department tags.
Tests check denial before reading title/body, exact public fields, generic
errors, malformed IDs/records, duplicate IDs, current permissions and independent
results. Two in-memory regressions were detected: allowing all departments and
returning the mutable source record. No vulnerable variant was saved to source.

Current evidence lives in the external evidence archive (not published). These tests are
not API security tests or evaluations of an AI model. Authentication is still
missing: a caller can select any known demo ID. A person with Python-process or
filesystem access can read sample_data directly. This module is a local policy
boundary for application code, not a sandbox against the program's operator.
Error messages are generic, but constant-time behavior and an HTTP error handler
have not been implemented. Concurrent metadata changes are not transactional.
See SECURITY.md for the control-to-test map and future AI security gates.
