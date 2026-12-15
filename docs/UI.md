# Local web interface - 12 December 2026

A small English page for the local demo: sign in, see the titles you may
access, ask a question, read the answer with its sources, see a clear message
when there is not enough information, sign out. Plain HTML, CSS and JavaScript
served by the existing FastAPI app; no framework, npm, CDN or external request.

## Files

| File | Role |
|---|---|
| web/index.html | Page structure: sign-in form, question box, result area |
| web/app.css | Appearance only |
| web/app.js | Calls the existing API with fetch and shows results with textContent |
| api.py | Serves the three files from the fixed web/ folder at `/`, `/app.js`, `/app.css` |
| http_security.py | Exempts only those three GET paths from the custom API header and gives them their own CSP |

## Run the demo

```text
.\.venv\Scripts\python.exe local_tls.py                 # once
.\.venv\Scripts\python.exe provision_user.py eng_01     # type a lab-only passphrase (15+ chars)
.\.venv\Scripts\python.exe provision_user.py hr_01      # optional second user
.\.venv\Scripts\python.exe serve.py                     # simulator, or: serve.py --adapter ollama
```

Open https://127.0.0.1:8443/ on the same computer. The certificate is
self-signed: the browser warns until you trust `.local/tls/cert.pem` or accept
the warning for this local address. Do not trust it system-wide on a shared PC.
Try eng_01 with "What is needed before a release?" and hr_01 with
"How do I request training?"; ask eng_01 about HR topics to see that nothing
from HR documents appears.

## Data path and security

- The page has no rights of its own. The session cookie is HttpOnly (the
  script cannot read it); every API call is checked on the server exactly as
  before. Reloading the page asks `/api/documents`: 401 shows the sign-in form.
- Since 14 December the page shows "Signed in as <user> (<department>
  department)". The name comes from the server: GET `/api/documents` returns
  the titles plus `user: {id, department}`, read in the same transaction from
  the server-side session (`documenti_e_utente`). It is display only; the page
  still decides nothing, and a 401 shows no user name.
- The exemption from `X-Lab-Request` applies only to GET of the three fixed
  files. Loopback, HTTPS, exact Host, no query string, Origin and Fetch
  Metadata checks still apply to them. Since 12 December these three files no
  longer count against the request budget: during the first browser test a few
  page loads plus normal questions used up the 30/minute budget. They read no
  documents and never reach the model. Every other path, including unknown
  ones such as `/favicon.ico`, still counts. All `/api` routes keep every
  previous protection, the same budgets and the strict `default-src 'none'`
  policy.
- A 429 now carries the real number of seconds until the next request can pass
  (`Retry-After`, 1-60). The page disables the button and counts down instead
  of inviting more clicks. The countdown is convenience only; the server limit
  is the protection.
- Page CSP: `default-src 'none'; script-src 'self'; style-src 'self';
  connect-src 'self'; frame-ancestors 'none'; base-uri 'none';
  form-action 'none'`. No inline script or style, no external hosts.
- Model answers, titles and excerpts are inserted with `textContent`, never as
  HTML. Only an `ok` answer is displayed; other statuses show fixed text.
- The script stores nothing (no localStorage, no cookies of its own, no
  console logging); the password field is cleared after each attempt.

## Evidence

tests/test_web_ui.py (6 checks): files served with strict CSP and no API
header; exemption limited to the three paths; transport/origin checks still
apply to them; the page grants no access without a session; the sources contain
no HTML-injection sinks, external URLs, storage or logging; HTML in a model
answer is returned as JSON data with nosniff. Full suite 186/186.

Live check on 12 December with a temporary server (scratch database and
certificate, synthetic passwords, real local model): page and assets served
with the page CSP; eng_01 got an answer citing DOC-002, an abstention for an
unanswerable question and an abstention for an HR question; hr_01 got an answer
citing DOC-007/DOC-003/DOC-016; after sign-out `/api/documents` returned 401.
The server was stopped afterwards.

Not verified: the page rendered in a real browser. The available browser pane
refused the self-signed certificate (as it should), so the JavaScript display
logic was checked by reading and by the static tests, not by clicking.
