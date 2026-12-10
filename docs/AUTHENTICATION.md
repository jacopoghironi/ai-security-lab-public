# Local authentication and session boundary

Increment 9 update: the offline assistant also rechecks session/context after
generation; current suite 144. See ADAPTER.md. Results below describe earlier
authentication/HTTP increments. No real model is connected.

Implemented locally on 8 December 2026. Runtime: Python 3.12.16, SQLite 3.53.1,
standard library only. No HTTP, browser login page, real model or paid service.
Progress: PLAN.md. Full evidence: the external evidence archive (not published).

Increment 7 also adds session-bound authorized search via cerca_documenti.
Search uses the same expiry/revocation/identity boundary. Current search contract,
evidence and limits: SEARCH.md; overall current suite: 87 tests. Authentication
results below describe the 69-test increment 6 baseline.

Increment 8 implements a local HTTPS adapter using this service, Secure/HttpOnly
session cookies, CSRF origin/custom-header checks, pre-hash budgets and generic
HTTP errors. Setup, evidence and remaining limits: API.md. Current suite: 117.
The historical "required before HTTP" section below defines the baseline gates;
their local implementation is now described in API.md, not a public deployment.

## Use the authenticated application service

The request boundary is AuthenticatedDocumentService. Its read methods take a
session token, not a user ID or department. SQLiteDocumentStore's raw ID-based
methods remain trusted internal/reference operations. Never connect those raw
methods directly to HTTP routes.

Trusted local operator setup, separate from a login/request:

```python
from getpass import getpass
from database import SQLiteDocumentStore
from authentication import AuthenticatedDocumentService

with SQLiteDocumentStore("data/lab.sqlite3") as store:
    app = AuthenticatedDocumentService(store)
    app.set_password("eng_01", getpass("New lab-only passphrase: "))
```

This setup/reset method is privileged operator code, not an unauthenticated
registration/reset endpoint. Use a new lab-only passphrase; do not send it in
chat or pass it as a command-line argument. No demo passwords were provisioned
by the assistant. Actual interactive console use remains to be demonstrated.

After local provisioning:

```python
with SQLiteDocumentStore("data/lab.sqlite3") as store:
    app = AuthenticatedDocumentService(store)
    token = app.login("eng_01", getpass("Lab password: "))
    app.leggi_documento(token, "DOC-002")  # Allowed Engineering document
    # app.leggi_documento(token, "DOC-003") raises DocumentUnavailableError.
    app.logout(token)
    # Further reads with that token raise AuthenticationRequiredError.
```

Do not print or log the token. Public calls have no replacement user/department
argument. The program resolves identity from the persisted session, checks its
status, then applies the database authorization policy in the same transaction.

## Password handling

Argon2id is not installed. Use Python/OpenSSL hashlib.scrypt with fixed
N=131072, r=8, p=1, 16 random salt bytes and a 32-byte result. This is an OWASP
fallback profile, with about 128 MiB memory cost; maxmem is set to 256 MiB to
permit the operation in this runtime. No weaker test hash profile is used.
Password comparison uses hmac.compare_digest on derived bytes. Salts and hashes
are stored as BLOB fields, with scheme scrypt-v1 and a credential version.
The algorithm is provided by OpenSSL; the lab does not implement a KDF itself.

Provisioning accepts 15-128 characters, Unicode/spaces, without silent truncation;
all-whitespace values and invalid encodings are rejected. Login failures use the
same InvalidCredentialsError message for unknown/unprovisioned users, incorrect
passwords and locked accounts. Unknown valid inputs still perform dummy scrypt
work. This is not a constant-time guarantee for the whole login protocol.

Five failed attempts lock that account for 300 seconds, measured by server time.
Correct login is refused while locked; counters are stored in SQLite. This is
not a global/IP rate limiter. Expensive hashing still needs request-budget
controls before HTTP exposure. No MFA, recovery flow or breached-password
blocklist is implemented in this local increment.

## Sessions and revocation

- Fresh tokens use secrets.token_urlsafe(32), with 256 random bits. Only the
  SHA-256 token hash is stored; the raw bearer token is returned to the caller.
- Default absolute expiry is 8 hours, idle expiry 15 minutes. The server alone
  controls clocks/timeouts. Boundaries are exclusive: at expiry access is denied.
- Successful reads refresh idle time, but never extend absolute expiry. Denied
  document requests do not refresh it. Backward server time invalidates a token.
- Logout removes server state and is idempotent. Password setup/reset revokes
  every session of that user. A department-change trigger does the same, even
  when a department is changed back before another request. User deletion
  cascades to credentials and sessions.
- Credentials are read before hashing and rechecked atomically afterward;
  a concurrent credential-version change prevents stale login success.
- Protected operations serialize session validation and document lookup within
  one write transaction. Logout/role changes committed after a request starts
  affect subsequent requests; immediate cancellation is not promised.
- Expired state is removed when encountered or during later login. No background
  retention job or complete audit log exists yet. The local DB is not encrypted.

## Tests and schema migration

First run: 68 methods passed, no skips. Final run: 69 passed, 0 failures, 0 skips,
including 108 user/document combinations through real authenticated sessions.
Existing 45 methods still pass. Tests use synthetic credentials only, and the
actual production-cost scrypt function. Fixtures reuse full-cost hash results
for setup efficiency; runtime provisioning generates fresh salts independently.

Tests cover wrong/unknown users, forged tokens, identity overrides, cross-user
isolation, logout, exact idle/absolute expiry, clock rollback, department change,
password reset, lockout/cooldown, persistent sessions and a stale-login race.
Schema 1 -> 2 migration is transactional. The canonical DB was upgraded with
all six users and 18 documents unchanged; no credentials or sessions were added.
Credentials/sessions reference users and enforce tested structural constraints.
Version/column checks do not authenticate a tampered file or fully audit schema.

## Required before any HTTP/API

Use this service for every protected route. Design controlled error responses,
TLS/secure transport policy, HttpOnly/SameSite/Secure cookie policy, CSRF checks,
global/IP pre-hash rate limits, request-size limits and tests that a request
cannot replace its identity. Do not send bearer tokens in URLs or application
logs. No server was started in this increment. A Python/DB operator can still
inspect or modify local data; this is not a sandbox against the program owner.

## Primary references read 8 December 2026

- [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [Python hashlib](https://docs.python.org/3.12/library/hashlib.html)
- [Python secrets](https://docs.python.org/3.12/library/secrets.html)

References guide specific design decisions; no production readiness, universal
security, formal audit or legal-compliance certification is claimed.
