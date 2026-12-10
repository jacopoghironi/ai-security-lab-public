# State - environment restored, 10 December 2026

Origin: https://github.com/jacopoghironi/ai-security-lab.git
PLAN.md is the ordered completed/remaining-work list. Update it at every task.

Environment restored on 10 December 2026: the previous .venv pointed to an
interpreter bundled with another desktop application that was removed by an
update. A per-user CPython 3.12.10 from python.org now backs a .venv recreated
from requirements.lock.txt (freeze identical to the lock, pip check clean).
Complete suite: 146 passed, 0 failed, 0 skipped (144 application tests plus
the 2 evaluation-input checks). No code, data or database change was needed.

Completed: authorization, six-user/18-document dataset, direct reads, SQLite,
local authentication/sessions, lexical search, local HTTPS FastAPI and now the
offline simulated adapter with validated sources. Final suite: 144 passed,
0 failed, 0 skipped; all 117 previous checks still pass. New targeted run:
27/27. No test failed in this increment. Historical search/API failures and
corrections remain in increments 7/8. Current exact evidence and commit/push
status: the external evidence archive (not published).

## Current application boundary

Supported transport: serve.py on HTTPS 127.0.0.1:8443, one worker, proxy trust
and access logs disabled. Secure/HttpOnly/SameSite Strict host-only cookie,
exact Origin/custom-header/Fetch Metadata checks, no CORS, pre-KDF global/IP
budgets, one concurrent KDF and byte/time/metadata limits. Routes use the
existing authenticated service. HTTP setup and limitations: API.md.

POST /api/ask accepts only question and calls DocumentAssistant. Authenticated
search selects permitted rows before the assistant builds immutable request
context: fixed instructions, question and up to 5 id/title/excerpt records.
No adapter field contains session credentials, role or a database/service handle.
Empty context creates/calls no adapter. Each nonempty request gets a fresh
stateless SimulatedAdapter, which quotes one excerpt and labels it simulated.
No conversation, context cache or shared model memory is stored.

After generation the program rechecks the session and every context document,
then validates bounded answer/unique citation IDs against that exact context.
It constructs public source metadata itself. Invented, forbidden, duplicate,
allowed-but-unretrieved or undeclared DOC references are refused. Revoked or
expired sessions cannot receive an answer in the tested scenarios; changed
source permissions/title/excerpt discard it. Errors and reported timeouts have
generic messages and no retries. Full contract, bounds and limits: ADAPTER.md.

## Evidence and operational state

The new 108-pair matrix observes actual adapter input through real logins;
forbidden-only searches make zero calls. Tests also cover output manipulation,
immutable/minimal context, fresh instances, mid-generation session/document
changes and HTTP 401/409/422/502/503 mapping. Earlier HTTP matrix and live TLS
verification still pass. The temporary HTTPS listener is stopped after tests.

Python 3.12.10 (per-user install) on Windows in .venv; pinned dependencies unchanged. Canonical
SQLite schema 2 still has 6 users/18 synthetic documents, no credentials or
sessions. No canonical password/certificate was set, no OS trust changed, and
no server remains running. Real user-operated provisioning/login remains to be
demonstrated.

The private GitHub repository was verified at f35eb5f (increments 1-10) by a
remote check on 10 December. A cleaned public snapshot is published separately
as ai-security-lab-public; later local commits are pushed only when verified.

## Limits and next step

No real LLM, provider account/SDK/key, paid call, frontend or public deployment.
No real-model prompt-injection or answer-quality evaluation. Citation membership
does not prove relevance, truth or textual support. Post-generation checks do
not provide atomic cancellation through the network send or recall already-sent
provider data. There is no forced termination of a hung arbitrary sync adapter;
a real SDK must have transport deadlines and budgets before use.

Local Python/DB operators remain trusted. No encryption at rest, complete DoS
isolation, independent audit, MFA/recovery/breached-password check, background
retention job or privacy-aware persistent event log is claimed. Rate budgets
are in-memory/single-process. The supported local profile is not public hosting.

Prepared increment 10: concrete EUR 0 proposal in ZERO_COST_MODEL_PROPOSAL.md,
local Ollama + qwen3:4b-instruct, cloud/billing/fallback disabled by design.
Observed hardware: laptop with an 8 GB NVIDIA GPU and 32 GB RAM.
These facts support a plausible candidate, not an actual inference benchmark.
The proposed config is enabled=false and is not consumed by current code.
No runtime/model installation, download, account, key or inference was performed.
Budget EUR 0 supersedes the earlier EUR 10 allowance until the maintainer changes it.

Evaluation preparation: 15 development cases and 5 separate hash-frozen holdout
cases; two input/oracle checks passed. This is not a new complete 146-test run
or model-quality result: the latest full application run is still 144/144 from
increment 9, with application code unchanged. Retention/log policy: PRIVACY.md;
no automatic cleanup implementation is claimed. Evidence for preparation:
the external evidence archive (not published).

Next: controlled local runtime/model setup, full digest/version pin, GPU/memory
check, then JSON parsing, explicit model abstention and actual deadline/budget
checks before activation. Run development cases, freeze config/prompt, then
holdout once. No external paid fallback. Real evaluation and interface/demo follow.
