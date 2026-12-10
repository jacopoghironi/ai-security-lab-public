# AI Security Lab project workflow

- Read `docs/PLAN.md`, `docs/STATE.md` and `docs/SECURITY.md` before development.
- `docs/PLAN.md` is the authoritative ordered task list. Update completed work,
  evidence, pending work and the next priority whenever a task finishes.
- Explain work in clear Italian. Every user-facing recap must state what is
  completed, what remains, and the next step.
- Implement small complete AI-assisted increments, run meaningful checks, and
  explain allowed and denied data paths. Keep one canonical project directory.
- Real server-verified session identity is mandatory before any HTTP/API
  exposure. User-supplied IDs, departments, questions and document text must
  never assign authenticated identity or permissions.
- Verify authorization before retrieval/model context. Add no paid AI calls or
  services without explicit authorization. Do not claim universal security,
  certification, complete legal compliance or unevaluated AI defenses.
- Distinguish local commits from verified GitHub synchronization. Historical
  increment manifests describe their recorded revisions, not current files.
- Run the complete suite with `.venv/Scripts/python.exe` on the Windows development machine;
  API/TLS tests require the versions in requirements.lock.txt. Core-only bundled
  Python no longer supplies the whole test environment.
- The supported HTTP profile is HTTPS loopback via serve.py, one worker, no
  proxy trust. Keep keys/certificates in ignored .local/ and credentials in the
  ignored DB. Never expose password provisioning as an HTTP route.
- DocumentAssistant owns per-request authorized adapter context and citation
  validation. Do not let request/model fields select identity, source metadata,
  tools or provider configuration. Simulation tests are not real-model quality
  or prompt-injection evaluation; citation membership is not semantic support.
- Current model/API spending budget is EUR 0. No billing activation, payment
  method, paid fallback, paid trial or recharge. Local inference is the proposed
  path; the current application still defaults to the offline simulator.

- If a test fails, notify the maintainer as soon as observed, naming the failed check;
  preserve the evidence, repair within scope and rerun relevant checks. Never
  hide failures by skipping tests or weakening assertions. Announce intentional
  fault-injection runs before executing them so expected failures are distinct.
