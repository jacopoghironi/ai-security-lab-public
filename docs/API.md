# Local HTTPS API

Increment 9 update: POST /api/ask accepts {"question":"release"} and returns an
explicitly simulated offline answer with validated sources. ADAPTER.md defines
its 200/401/409/422/502/503 outcomes and limits. The existing transport guards
also apply to this route. Current full suite: 144 checks; increment 8 results
below remain the historical HTTP/TLS baseline. No real model is connected.

Increment 8, 8 December 2026. FastAPI adapts the existing authenticated service.
No AI, public deployment or browser interface. The supported launcher serves
only https://127.0.0.1:8443 with TLS, one worker and no reverse-proxy trust.
The canonical database still has no provisioned passwords. Test credentials and
certificates belong to temporary test fixtures, not the canonical database.

## Routes

Every request requires `X-Lab-Request: 1`. POST requests also require exactly
`Origin: https://127.0.0.1:8443` and Content-Type application/json. There is no
CORS allowlist or cross-origin preflight approval. No query strings are accepted:
passwords, tokens, user replacements and search questions do not belong in URLs.

| Method and path | Request | Result |
|---|---|---|
| GET /api/health | No body | {"status":"ok"}; not a database health check |
| POST /api/login | user_id, password | Session cookie; {"status":"authenticated"} |
| POST /api/logout | {} | 204; revoke session and expire cookie; idempotent |
| GET /api/documents | Session cookie | {"titles":[...]} |
| GET /api/documents/DOC-002 | Session cookie | Authorized id/title/text |
| POST /api/search | Session cookie; query, optional limit | {"results":[id/title/excerpt,...]} |
| POST /api/ask | Session cookie; question | Simulated mode/status/answer and validated sources; see ADAPTER.md |

These are JSON endpoints. Opening the address in a browser is not yet a login
page. Swagger/OpenAPI pages, password setup, registration, uploads and password
reset are not public routes. No automatic slash redirects are enabled.

## Set up and run locally

Verified interpreter: the project .venv, Python 3.12.10 on Windows (earlier
increments used 3.12.16). The earlier
core-only instructions use the standard library; HTTP/TLS/tests now need the
pinned dependencies. From the project directory, on a machine with Python 3.12:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
```

The development machine has this environment prepared. The version lock records
the tested packages, including test clients; it is not a vulnerability audit or
a package-signature verification. Linux/other Python versions are not verified.

Only when ready for a real local demonstration, perform operator setup:

```powershell
.\.venv\Scripts\python.exe provision_user.py eng_01
.\.venv\Scripts\python.exe local_tls.py
.\.venv\Scripts\python.exe serve.py
```

The first command asks twice for a new lab-only passphrase with hidden input;
15-128 characters, as in AUTHENTICATION.md. Never supply it on the command line
or in chat. Setup/reset revokes that user's sessions; it grants no new role.
The certificate command refuses to overwrite existing files. It generates an
RSA-3072 self-signed server certificate for IP 127.0.0.1, valid for 30 days, and
an unencrypted local private key in .local/tls. That directory and the SQLite
database are excluded from Git. OS file operators are trusted; chmod does not
establish restrictive NTFS ACLs on Windows. Do not copy the private key to GitHub.
When certificate renewal becomes necessary, stop the server and review the old
files before replacing them; there is no automatic rotation service.

No OS/browser trust store is modified. For a Python client, explicitly trust
this local certificate; do not disable certificate verification. Example after
starting the server, from a separate Python console in the project directory:

```python
from getpass import getpass
import ssl
import httpx

context = ssl.create_default_context(cafile=".local/tls/cert.pem")
headers = {"Origin": "https://127.0.0.1:8443", "X-Lab-Request": "1"}
with httpx.Client(base_url="https://127.0.0.1:8443", verify=context,
                  headers=headers, trust_env=False) as client:
    response = client.post("/api/login", json={"user_id": "eng_01", "password": getpass("Lab password: ")})
    response.raise_for_status()
    results = client.post("/api/search", json={"query": "release"})
    results.raise_for_status()
    print(results.json())
    client.post("/api/logout", json={}).raise_for_status()
```

The cookie jar handles the session without printing it. Stop serve.py with
Ctrl+C. No server is left running by the test workflow. A real user-operated
console/browser demonstration is still separate from automated verification.

## HTTP boundary and data flow

1. The launcher binds to 127.0.0.1 only and requires a certificate/private key.
   TLS minimum version is 1.2. Plain HTTP is not an alternate login channel.
2. The ASGI guard checks the loopback peer, HTTPS scheme and exact Host including
   port. Forwarded/proxy and replacement identity headers are rejected.
3. Custom header, exact Origin on writes, optional exact Origin on reads, and
   Fetch Metadata checks reject cross-site/same-site browser requests. SameSite
   cookie policy supplements these checks. This custom-header API approach does
   not use a naive double-submit token or treat a header as authenticated identity.
4. Global/IP budgets run before body parsing and password hashing. Body bytes,
   total receive time, header bytes and path length are bounded. Duplicate
   sensitive headers/cookies, duplicate JSON keys, malformed JSON, unexpected
   fields and strict type errors are refused. User input is never echoed in errors.
5. Login alone takes credentials. Protected routes take the session from the
   __Host-lab_session cookie, then call AuthenticatedDocumentService. No route
   calls the raw user-ID read/search backend or accepts a replacement department.
6. SQLite permission checks and search happen as documented in AUTHENTICATION.md
   and SEARCH.md. Only allowed title/body/ID/excerpts reach the HTTP response.
7. Responses have no-store, no-referrer, nosniff, frame denial and a restrictive
   CSP. JSON content is data; no document text is rendered as HTML here.

Each synchronous endpoint opens/uses/closes its SQLite connection in the same
worker thread. Session/authorization transactions retain their existing semantics.
A role change/logout committed after a request starts affects later requests;
immediate cancellation of an in-progress response is not promised.

## Implemented budgets and session cookie

| Control | Value |
|---|---|
| Session cookie | __Host-lab_session; Secure; HttpOnly; SameSite=Strict; Path=/; no Domain |
| Cookie maximum age | 8 hours; server absolute/idle limits remain authoritative |
| Login budgets | 10/global and 5/IP per rolling 60 seconds; before scrypt |
| General API budgets | 60/global and 30/IP per rolling 60 seconds; GET of the three fixed UI files (`/`, `/app.js`, `/app.css`) is not counted |
| Retry-After on 429 | Seconds until the oldest counted request leaves the window (1-60); 60 if the bounded peer table is full |
| Concurrent login KDFs | 1 per process; extra attempts receive 429 |
| Body | 8192 actual bytes; 3 seconds total receive deadline |
| Application header/path guards | 8192 header name/value bytes; 512 raw path bytes |
| Launcher | 1 worker; concurrency limit 8; backlog 16; keep-alive 3 seconds |
| Uvicorn incomplete HTTP event buffer | 8192 bytes |

Budgets are in memory for one local process, reset on restart and do not claim
distributed, persistent or complete denial-of-service protection. Existing
per-account cooldown remains persistent in SQLite. IP is the socket peer;
X-Forwarded-For cannot choose it. Only the supported launcher/profile is tested;
do not use generic uvicorn commands, extra workers, tunnels or external binding.

The cookie never appears in login JSON, URLs or access logs. Successful login
rotates the cookie and revokes the previous cookie's session. Logout invalidates
server state and clears the browser cookie. Invalid sessions receive 401 and
cookie removal. Known/unknown/wrong login failures share a generic 401; missing
and forbidden documents share the same 404 body. Invalid fields use a generic
422; oversized bodies 413; invalid origins/local transport 403; rate limits 429
with Retry-After. Unexpected application errors return a generic 500. No request
bodies, tokens or exception text are logged by this adapter. Uvicorn access logs
are disabled. A privacy-aware technical event log remains future work.

## Verification, failure history and remaining limits

tests/test_api.py checks a full 108-pair matrix for both HTTP reads and HTTP
search after real login, identity manipulation, CSRF/origins, cookies, generic
errors, limits before KDF, large/chunked/slow bodies, schema validation and session
revocation. Rate-budget tests mock the KDF to count calls; login/integration and
the earlier authentication tests use the real production-cost scrypt profile.
tests/test_local_tls.py checks certificate properties, launcher restrictions and
a live HTTPS login/read/search/logout flow with certificate verification enabled.
The test also rejects the untrusted certificate under default trust and plaintext
HTTP. Temporary listener and files are closed/removed at the end.

Initial API run: one test failed (500 instead of 413 for a chunked large body).
Two body-limit layers conflicted: the framework layer raised before our guard
could handle the stream. The redundant wrapper was removed; one guard now owns
actual byte counting, timeout and controlled JSON responses. The 8192-byte cap
was preserved and tests strengthened to assert JSON/no-store. Corrected API run:
26/26, followed by additional matrix/header checks in the complete suite.
Initial TLS run: 3/3. Logs and current final counts: the external evidence archive (not published).
Final complete suite: 117 passed, 0 failed, 0 skipped (72.276 seconds). This
includes the 87 previous checks, 27 API/transport checks and 3 TLS checks.
The older httpx TestClient deprecation was resolved by installing the framework's
supported httpx2 test client. No warnings were hidden.

This is a local lab API, not a production audit. HTTPS does not encrypt the DB or
isolate a compromised local process. No MFA/recovery/breached-password check,
public deployment, frontend, real model, semantic citation validation, AI defense
evaluation, global certificate trust or full audit/retention system was added.
Protocol/TLS errors generated by the server before ASGI need not have the same
JSON/security headers as application responses. Slow initial headers/handshakes,
workloads beyond the controlled corpus and hostile local operators are not a
complete DoS isolation guarantee. Next steps and priorities: PLAN.md.

## Primary design references read 8 December 2026

- [OWASP CSRF prevention: custom headers, content types, origins and Fetch Metadata](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [FastAPI cookies](https://fastapi.tiangolo.com/advanced/response-cookies/)
- [FastAPI controlled error handlers](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- [FastAPI tests](https://fastapi.tiangolo.com/tutorial/testing/)
- [Uvicorn settings](https://uvicorn.dev/settings/)
- [Cryptography X.509 tutorial](https://cryptography.io/en/latest/x509/tutorial/)

These explain the design; the declared lab controls are tied to the tests above.
