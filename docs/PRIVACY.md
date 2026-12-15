# Lab data and evaluation record policy

Prepared 8 December 2026. Synthetic data only. This records current controls and
planned local-model checks; it is not legal-compliance certification.

Current: no persistent chat history or context cache; access logs disabled in
the supported API launcher. Password/session hashes in the ignored local SQLite
DB; no canonical password provisioned. Adapter requests have no credential,
department or database-handle fields. These controls are described/tested in
AUTHENTICATION.md, API.md and ADAPTER.md. A question may itself contain sensitive
text supplied by a user: minimal fields alone do not sanitize arbitrary content.

Proposed real model: local inference only, cloud disabled, no billing or external
fallback. Explicitly verify runtime version/config, listening address and prompt
logging behavior before use; no such Ollama runtime check has occurred yet.
Only the selected excerpts and question should enter model memory. No tools,
automatic web requests, raw database access or cross-user conversation state.
Local inference does not isolate a compromised OS/Python process or encrypt RAM.

Operational logs: continue to exclude passwords, bearer tokens, question/answer
text, excerpts, raw provider errors and personal data. No new persistent logging
system is implemented. Do not enable HTTP/client/body debug logging by default.

Proposed evaluation exports contain case ID/split, synthetic source IDs, model
digest/runtime version, corpus/prompt/config hashes, measured counts/timings and
rubric decisions. Synthetic expected questions/rubrics live in versioned evals/
and are intentionally reviewable; they are not production user logs. Avoid raw
future user prompts or secrets in exports and Git. Generated raw model outputs,
if retained for manual synthetic-data review, belong to ignored .local/ with an
explicit review decision, not automatic production capture.

Planned retention: delete local raw evaluation/debug outputs after review,
within 30 days; minimized synthetic metrics may be kept with the project.
This is a manual policy, not an implemented automatic cleanup job. Stop/unload
the runtime after the session; model weights may remain for offline reuse.
Keep weights, runtime binaries, keys, SQLite files and local logs out of Git.

Before enabling any cloud alternative, separately verify account/region/terms,
data use/retention, zero-billing constraints and explicit project authorization.
Current proposal selects no cloud account. The permitted new model/API cost is
EUR 0; a quota exhaustion must stop work or use an approved local option.
