# AI Security Lab — details

**English** · [Italiano](DETAILS.it.md) · back to the [README](../README.md)

## Security by design

- **Identity and permissions come from the session, never from the question,
  a document or the model.** The model never receives the user, role or
  groups; it only sees excerpts already filtered by SQL.
- **Group-based access that scales.** Each user belongs to their department,
  a team, projects and sometimes a second department; each document lists the
  groups that may read it. One permission condition is part of every SQL query
  that returns content, evaluated on every request, so a removed membership
  takes effect at once. Group names come only from program data and are
  checked in Python and by SQLite (fail closed).
- **Fast search without leaking.** An SQLite FTS5 word index narrows the
  search, always together with the permission condition. Its ranking (bm25) is
  deliberately not used, because it is computed over forbidden documents too.
  The result is identical to a full scan (31,360 searches compared, 0
  differences).
- **Prompt injection is treated as data.** Injected text in questions and in
  documents is part of every sealed test; in the cases evaluated it never
  changed access, and no planted secret marker appeared in a shown answer.
  This is evidence for those cases, not proof that no leak is possible.
- **Answers are checked by the program.** Citations must belong to the exact
  context of the request; the session is re-checked after generation; v8 shows
  only verbatim sentences from permitted documents.
- **Local web hardening:** loopback-only TLS, Secure/HttpOnly/SameSite=Strict
  cookies, origin and CSRF header checks, request and login budgets, scrypt
  password hashes, hashed session tokens with idle/absolute expiry and revocation.

Details: [security](SECURITY.md), [API](API.md),
[authentication](AUTHENTICATION.md), [search](SEARCH.md),
[model adapter](ADAPTER.md), [privacy and evaluation data](PRIVACY.md).

## How it was measured

- **Sealed tests:** sets of 300 new questions, fingerprinted together with
  every file that decides the result before any run, run exactly once. The
  runner refuses a second run.
- **Tests written before the code:** the 1000-employee permission tests were
  written first and failed on the old code (evidence kept), then passed.
- **Reading by hand:** every answer shown to a user was read and labelled
  (correct, correct refusal, false, partial, missed), because automatic scoring
  passes some misleading answers and fails some correct ones.
- **Every number has a source file.** The recorded answers of the sealed runs
  are public in [evidence/](../evidence/README.md), with
  `tools/check_evidence.py` to re-count them; missing measurements are marked
  "not available", never estimated. Re-running old versions (v4-v9) needs
  their Git commits, which are in the private development history only.

## What I learned (the honest part)

I tried five ways to make the same small model more reliable through software
alone: better keyword retrieval and prompt (v4), answer checks with a retry
(v5), model-suggested synonyms (v6), meaning-based search with a local
embedding model (v7), and answers built only from source sentences picked by the
model and checked by a second call (v8).

- **Access control held at scale; accuracy is the limit.** No planted secret
  marker in any shown answer of any run, but every version still gives some false answers built from
  permitted documents that look similar (another service, office or contract
  type).
- **The simplest versions degrade most with scale.** From 500 to 980 documents
  v4 and v5 drop from 283 to 266 and 263 (strict score) and their false answers
  rise from 2-3 to 8 and 6. v6-v8 stay at 279-281.
- **v8 is the most stable but too cautious.** 279/300 in both companies and
  perfect on injection and permission questions, but it abstains on about half
  of the yes/no questions.
- **Speed costs accuracy checks.** v4 answers in about 0.6 s with ~250 model
  calls per 300 questions; v6-v8 take 3.5-4.2 s and ~800-900 calls.
- **Longer documents expose the next weakness.** On ten realistic policies
  (sections, tables, exceptions) permissions held in all 300 answers, but the
  right sentence reached the model in only 11 of 40 cases: the program fills
  its 400-character excerpt with sentences in document order, so the answer
  further down never arrives. The careful versions then abstain; the freest one
  (v4) answers more but also errs more. Software v9 fixes this (split at line
  breaks, keep the sentences that match the most question words): on ten NEW
  policies and 60 new sealed questions it scores 52/60 against 29/60 for v8,
  with the same security results and no invented facts when read by hand
  (2 answers false or misleading, 3 incomplete). 60 questions are still few.
- **A program check for the most common false answer.** v10 shows a source
  sentence only if it names the subject of the question, so "call recordings
  are kept 90 days" is no longer shown for "how long are refund records kept?".
  On 60 new sealed questions: false answers 2 -> 1, no correct answer lost
  (54/60 against 53/60). One question out of 60: it shows the check works on
  its target, not a significant drop; the remaining error (right subject,
  wrong aspect) needs another kind of check.
- **Development gains did not always transfer** to new questions, and the
  software changed the kind of error more than the number.

## Data (all synthetic)

- **Demo:** six users in three departments and 18 short English documents
  ([catalog and access matrix](DATASET.md)).
- **Scale step 1:** 100 employees in 6 departments, 500 documents.
- **Scale step 2:** 1000 employees, 32 teams, 10 cross-department projects,
  24 liaisons with a second department, 980 documents with overlapping access
  rules. Generated with a fixed seed.

## Limits

- Synthetic English documents: the scale sets are template-based; the ten
  twenty longer policies are closer to real ones but still invented and short
  compared with real handbooks.
- At most 999 documents: the document ID format is fixed in every version.
- One small local model, one laptop, one run per version and data set; a
  difference of a few cases out of 300 is not significant, and the 500 and 1000
  results use different question sets.
- Reading by hand was done by one person with written criteria.
- Passing tests and valid citations do not prove general security or semantic
  correctness. No public deployment: the server binds only to 127.0.0.1.

## Repository map

Where to start reading the code: `authorization.py` (who may read what) →
`database.py` (the permission condition inside every SQL query) →
`authentication.py` (sessions) → `question_search.py` (search over permitted
rows only) → `assistant.py` and `answer_checks.py` (what the model receives and
how its answer is checked) → `api.py` and `http_security.py` (the local web
server).

| Area | Files |
|---|---|
| Access control and data | `authorization.py`, `database.py`, `sample_data.py`, `company_data.py` |
| Sign-in and sessions | `authentication.py`, `passwords.py`, `provision_user.py` |
| Search | `search.py`, `question_search.py`, `semantic_search.py` |
| Assistant and local model | `assistant.py`, `answer_checks.py`, `ollama_adapter.py`, `tools/check_local_model.py`, `config/` |
| Web server and page | `api.py`, `http_security.py`, `local_tls.py`, `serve.py`, `web/` |
| Measurement scripts and manual checks | `evaluation/`, `tools/` |
| Automated tests | `tests/` (375 tests) |
| Evaluations | `evaluation/eval_*.py` (one runner per question set), `evals/` (questions and seals), `tools/check_company*_permissions.py`, `company/` (synthetic companies and reading tools) |
| Reports and demo | `docs/` (`docs/demo` screenshots, `docs/benchmark` charts) |
| Recorded results | `evidence/` (answers and hand readings of the sealed runs), `tools/check_evidence.py` |

The evaluation runners moved to `evaluation/` on 15 December 2026. Each sealed
runner had recorded the fingerprints of its own file and of the files it uses;
`evals/relocations.json` records every file's fingerprint before and after the
move, so the seals stay checkable and any later change still breaks them
(`tests/test_relocations.py`).

## Project documents

Plan and history of every step (in Italian): [PLAN.md](PLAN.md) ·
Storage: [SQLITE.md](SQLITE.md) ·
Document reads: [DOCUMENT_ACCESS.md](DOCUMENT_ACCESS.md).
