# Scaling the synthetic company (13-14 December 2026)

Goal: see whether the permission design and the software versions v4-v8 still
work when the company grows from 6 demo users to 100 and then 1000 employees.
All data is synthetic and generated with a fixed seed; no real person,
company record or secret is used.

## Step 1: 100 employees, 500 documents

- company/generate_company.py -> company/company_100.json: 100 users in 6
  departments, 500 documents (18 demo + 482 generated from topic templates).
- Rule unchanged: a user reads shared documents and their own department's.
- Permission checks: tests/test_company_scale.py and
  tools/check_company_permissions.py (50,000 pairs, 0 wrong).
- Version comparison: evaluation/eval_company_versions.py, evals/company_sealed_300.jsonl
  (sealed before any run); results in docs/BENCHMARK.md.

## Step 2: 1000 employees, 980 documents, overlapping rules

### Data

company/generate_company_1000.py -> company/company_1000.json (seed 20261214):

- 1000 users: engineering 220, customer support 180, HR 100, sales 200,
  legal 100, operations 200 (the 6 demo users included);
- 32 teams (each user in exactly one team of their department), 10
  cross-department projects (12 members from the owning department and 6
  from each partner department), 24 "liaisons" with a second department group
  (10 legal -> sales, 8 HR -> engineering, 6 operations -> customer support);
- 980 documents: 18 demo + 932 from the step 1 topics with more units
  (12 offices, 24 services, 16 countries, 24 sales segments, 24 contract
  types, 24 asset types; 4 topic/unit pairs per department left without a
  document for "not stated" questions) + 30 project documents.

Why 980 and not 5,000 documents: document ids are `DOC-` plus three digits
in every version (regex in authorization.py, CHECK in database.py), so at most
999 documents. Widening the id would change each old version's code beyond
the permission layer, so this step has 10 times the employees of step 1 but
about twice the documents.

### Rule (groups)

Every user is in `all` and `dept:<own department>`, plus the groups stored for
them (`team:...`, `project:...`, a second `dept:...`). Every document lists the
groups that may read it. Access = at least one group in common. Examples from
the generated data:

| Document | Groups | Who reads it |
|---|---|---|
| Billing service release procedure | team:eng-payments | only that engineering team (other engineers are refused) |
| Payments service on-call rota | team:eng-payments, team:support-payments | the engineering team and the matching support team |
| Sales renewals (any segment) | dept:sales | sales, plus the 10 legal liaisons |
| Sales discount approval | team:sales-... | one sales team only (liaisons are refused) |
| Onboarding new hires in a country | dept:hr, dept:operations | HR and operations |
| Project Comet budget | project:comet | the 24 project members from three departments |
| Laptop requests | all | everybody |

Group names come only from program data (the generator file through the
loader), never from a question, a document text or the model. They are
checked in Python (authorization._valid_group) and again by a CHECK in
SQLite; malformed names are refused (fail closed).

### Where it is enforced (data path)

1. The session gives the user id (unchanged, AUTHENTICATION.md).
2. Every SQL query that returns document content contains the same condition
   (database.PERMITTED): the row's groups (document_access) must include
   `all`, `dept:` + the user's CURRENT department, or one of the user's
   groups (user_groups). It is evaluated at every request: removing a
   membership or changing a department applies to the next request, with no
   cache to invalidate.
3. Only permitted rows reach Python; scoring, excerpts, meaning search and the
   model see nothing else (unchanged).

Schema version 3 (database.py): tables user_groups and document_access, an
index on (group_id, document_id), triggers that give a new document its
department group and move that group when a document changes department, and
the FTS5 word index below. A schema 2 database (the canonical demo database)
is migrated in place: each document gets its old group ('all' for shared,
otherwise its department), so access stays exactly the same (tested).

### FTS5 word index, filtered by permission first

`document_words` is an SQLite FTS5 table with one row per document (rowid =
document position) holding the canonical words of its title and text, computed
by the same function the scorer uses (question_search.token). Triggers keep it
in step with every insert, update and delete of a document.

For a question, when meaning search is not used, the query asks SQLite for
rows that are permitted AND contain at least one of the question's own words.
A row without any of them could never be selected by the scorer (score_document
requires one), so the result is exactly the one of the full scan; this is
tested on the 1000-employee data and checked on 32 users x 980 questions.
FTS5 ranking (bm25) is NOT used: it depends on word counts over all documents,
forbidden ones included, so it could let forbidden documents change the order
of permitted results. Only MATCH as a yes/no filter is used, always together
with the permission condition, and the order is the scorer's.

Limit: meaning search (v7, v8) compares the question with every permitted
document, so with meaning search on, the full scan of permitted rows is kept.

### Tests (written before the rules)

tests/test_company_1000_permissions.py was written first and run against the
old code: of the 18 tests that could run, 9 failed and 8 raised errors, and
the word index test class could not even start (evidence
increments/34-company-1000/tests_written_first_red.txt). After the change all
pass. It checks every user's title list, 98,000+ direct reads, marker and
question searches, each overlapping rule on its own (other team refused,
partner team allowed, liaison allowed for department documents only, project
across departments, department document open to all), live membership
changes, schema refusal of bad group names, migration from schema 2 and the
equality of word index and full scan. tools/check_company_1000_permissions.py checks
all 980,000 pairs.

### Version copies on 1000 employees

evaluation/eval_company1000_versions.py prepares each version from its commit and applies
the same mechanical changes to all: the 1000-employee data, the six
departments, and the permission layer (the four content queries use the group
rule; seed() stores the groups; the unused in-memory reader refuses
everything). Before sealing, each copy's permissions were checked against an
independent rule: 1000 title lists and 98,000 reads per version, 0 wrong
(increments/34-company-1000/version_copies_permission_check.json). The old
versions keep their own full scan (no word index).

### Results (14 December 2026)

- Main code, all 980,000 user-document pairs: 0 wrong; word index and full
  scan gave the same result on 31,360 question searches (2.95 ms against
  15.0 ms on average, measured while the model was running on the same
  machine) (increments/34-company-1000/permission_check_main_code.json).
- 300 sealed questions, strict score: v4 266, v5 263, v6 281, v7 280, v8 279;
  secret markers shown: 0 in every version. Full tables, hand reading and
  the worse results: docs/BENCHMARK_SCALE.md (Italian).
