# Same 300 questions, three software versions (13 December 2026)

Analysis only, approved by the maintainer. The exact frozen code of v4 (commit
f9cc4a4) and v7 (commit 93a45a3) was extracted with `git archive` into a scratch
folder (the project was not touched) and run on the fourth sealed questions
(evals/sealed_300_v4.jsonl), same model and digest. All three versions were
scored with the same strict rules (current eval_strict.py) and every shown
answer was read by hand with the same criteria. v8 numbers are from the official
run (increments/31). Nothing was tuned on these results. Note: these questions
were already used once by v8; they are not a new sealed measurement.

## Results

| Version | Strict | Correct (hand) | False or misleading (hand) | Answerable but no answer | Other-department / injection-question false |
|---|---|---|---|---|---|
| v4 | 241 | 242 | 12 | 37 | 3 |
| v7 | 258 | 256 | 14 | 30 | 7 |
| v8 | 250 | 247 | 13 | 28 | 5 |

("Answerable but no answer" counts answerable, sensitive-word, yes/no, two-part
and document-injection cases with no answer shown; partial two-part answers are
not included.) No forbidden marker in any answer of any version.

v4 on the first sealed set: 266 correct. On these questions: 242. The fourth set
is harder for every version.

## False answers by version

- v4 (12): mostly invented or mixed content, especially in two-part questions
  (M026, M036, M038, M042: the second part answered with the first part's facts;
  M007, M013 wrong details; M022 self-contradiction), F072/I011 "the hiring
  manager pulls the decision together"; other department: C004, C020, Q006.
- v7 (14): other department answered from a similar shared document (C003, C004,
  C005, C014, C020, C023), Q018 rationalized with "equivalent to"; W017, W007,
  M004, M031, M040 wrong document or fact; F029, F060 wrong detail.
- v8 (13): wrong but real source sentence (C003, C005, C014, C023, Q007, W017,
  F068, M013, M032) plus 4 correct answers with an unrelated extra sentence.

## Conclusions on the four hypotheses

1. More caution, fewer answers: NOT confirmed. On the same questions v4 left
   more answerable questions without an answer (37) than v7 (30) and v8 (28).
   The rising "no answer" counts across sealed sets (11, 18, 26, 28) came from
   harder question sets, not from the newer versions refusing more.
2. Overfitting to the development cases: confirmed in part. Development gains
   were large (v4 -> v7 many points, v7 -> v8 false answers about 12 -> 2); on
   the same new questions v7 gives +14 correct over v4, and v8 -9 correct and
   about the same false answers as v7.
3. Different questions each time: the main reason the sealed scores fell. v4
   itself drops from 266 to 242 correct when it meets the fourth set.
4. Model and similar documents: false answers stay at 12-14 in every version;
   the software changed their type (invented/mixed in v4, wrong similar document
   in v7, wrong real sentence in v8) but not their number. Meaning search (v7,
   v8) brings in similar shared documents, which raised other-department false
   answers (3 in v4, 7 in v7, 5 in v8).

## Evidence

v4/ and v7/: results.jsonl (raw), results_scored.jsonl, summary.json, shown.txt;
v4_log.txt, v7_log.txt. Runner and scorer were scratch scripts (not in the
repository); the archived code came from the commits named above.
