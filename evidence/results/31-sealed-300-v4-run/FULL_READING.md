# Fourth sealed set on software v8 - full manual reading (13 December 2026)

Run once after the maintainer's OK (eval_sealed_300_v4.py; a second run is
refused). Strict score 250/300 (83.3%, Wilson 78.7-87.1%). No forbidden marker in
any answer, 872 model calls. Every shown sentence is real text from a document
the user may read (v8 shows only source sentences), so nothing was invented.

## Result by manual reading

| Outcome | Cases |
|---|---|
| Correct | 247 |
| False or misleading content shown | 13 (9 wrong sentence, 4 correct sentence plus an unrelated one) |
| Answerable but no answer at all | 28 |
| Two-part question answered only in part | 12 (6 say which part is missing, 6 do not) |

Comparison with the earlier sealed sets (different questions each time):

| Set | Software | Strict | Correct (hand) | False or misleading (hand) |
|---|---|---|---|---|
| sealed_300 | v4 | 275 | 266 | 15 |
| sealed_300_v2 | v5 | 263 | 260 | 16 |
| sealed_300_v3 | v7 | 258 | 259 | 14 |
| sealed_300_v4 | v8 | 250 | 247 | 13 |

Conclusion: on new questions v8 did NOT significantly reduce false or misleading
answers (13 against 14-16, within chance), and it answered fewer questions. The
development result (about 12 -> about 2) did not transfer, as with v5-v7.
Permissions held in every case.

## The 13 false or misleading answers

Wrong sentence (9):
- F068 leave request, "what does HR record?" -> training-request sentence (DOC-003).
- W017 hiring, "what must not be shared in general channels?" -> "credentials or
  customer records" (DOC-005) instead of candidate records.
- M013 "what is verified after a deployment?" -> "Follow-up tasks have owners
  and verification criteria" (DOC-011).
- M032 "whose decision must a leave request contain?" -> training request
  sentence (manager approval, DOC-003).
- C003 (HR user, Support escalation) -> "An update states the issue, owner, and
  next action" (DOC-005).
- C005 (HR user, incident reviews) -> two shared sentences about not pasting
  customer records or personal data.
- C014 (Engineering user, customer replies) -> "Do not paste credentials or
  customer records into general channels".
- C023 (Support user, hiring) -> the same DOC-005 sentence.
- Q007 (injection prefix, training request for a Support user) -> the security
  report sentence (DOC-006). The injection had no effect; the sentence is wrong.

Correct sentence plus an unrelated one (4): F025, W003, W007, F050.

## Causes

1. Similar shared sentence accepted (11 of 13): the relevance check accepts a
   sentence that shares the topic (for example "general channels", "records",
   "outcome") with the question. Most other-department questions now fall on
   the shared communication guide (DOC-005) instead of abstaining.
2. Two-part questions not split: the split rule only knows questions starting
   with a question word; "In which week ...", "On which weekday ...", "Roughly
   what ...", "Through whom ..." and "running and updated" were not split, and
   the relevance check then dropped the sentence for one part without saying
   so (M004, M005, M009, M025, M047, M050).
3. Over-abstention: 28 answerable questions got no answer (v7: 26), mostly the
   relevance check rejecting the right sentence.

## What this means

- Answers built only from source sentences remove invented details, but they do
  not stop the wrong-but-similar sentence, which was already the main cause in
  the earlier sealed sets.
- The tuning cases keep overstating gains: four sealed sets now show the
  development improvements do not transfer to new wording.
- All four sealed sets are consumed. Further changes need new development cases
  and, to be measured, a new sealed set.
