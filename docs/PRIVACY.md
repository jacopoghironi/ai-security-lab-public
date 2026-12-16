# Lab data and evaluation record policy

Updated 15 December 2026 (first version 8 December). Synthetic data only. This
describes the controls in place and what was checked; it is not a
legal-compliance certification.

## Application

- No persistent chat history or context cache. HTTP access logs are disabled
  in the supported launcher (`serve.py`: `access_log=False`,
  `log_level='critical'`).
- Password and session hashes live only in the ignored local SQLite file.
  The assistant never chooses or asks for passwords for the canonical
  database; demo screenshots used a temporary copy with random passwords.
- Adapter requests have no credential, user, department or database-handle
  fields: the model receives only the question and excerpts already filtered
  by the permission condition (see [ADAPTER.md](ADAPTER.md)).
- A question may itself contain sensitive text typed by a user: minimal fields
  do not sanitize arbitrary content.

## Local model (in use since 12 December 2026)

- Ollama with `qwen3:4b-instruct` and, from v7, `nomic-embed-text`, on the
  same laptop. No cloud account, no billing, no external fallback
  (`config/local_model.json`: budget 0, no cloud, no fallback, zero retries).
- `serve.py --adapter ollama` refuses to start unless the endpoint is a literal
  loopback address and both model tags resolve to their pinned full digests.
- Checked on 15 December 2026: Ollama listens only on 127.0.0.1:11434; its
  server configuration reports `OLLAMA_DEBUG_LOG_REQUESTS:false`; a search of
  its local server logs for sample evaluation questions found no question
  text (the logs hold request lines, timings and loading messages).
- Not covered: Ollama's own option for cloud models is not switched off at the
  runtime level (`OLLAMA_NO_CLOUD` is not set); the application only calls the
  pinned local models. Ollama has no authentication on loopback, so any local
  process can call it. Local inference does not protect against a compromised
  operating system or Python process and does not encrypt memory.
- The model gets no tools, no automatic web requests, no raw database access
  and no conversation state shared between users.

## Logs

Operational logs exclude passwords, tokens, question and answer text,
excerpts, raw provider errors and personal data. There is no persistent
logging system. HTTP, client or body debug logging is off by default.

## Evaluation records

- Questions, rubrics and seals of every evaluation are synthetic and versioned
  in `evals/`, on purpose, so they can be reviewed. They are not user logs.
- Recorded answers of the sealed runs (synthetic users, questions and
  documents) are published in `evidence/` after an automatic scan for personal
  data and local paths (`tests/test_evidence.py`).
- Development runs, suite logs and copies of old code stay in the private
  evidence archive outside the repository.

## Retention

Model weights may stay on the laptop for offline reuse. Weights, runtime
binaries, keys, SQLite files and local logs stay out of Git (`.gitignore`).
There is no automatic cleanup job: deleting local raw outputs is manual.

## Cloud

No cloud model is used. Before enabling any cloud alternative: check account,
region, terms, data use and retention, the zero-cost constraint and explicit
authorization from the maintainer.
