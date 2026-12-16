# v10 on the two sealed scale sets (16 December 2026)

Approved by the maintainer. Runner `evaluation/eval_company_v10.py` (commit
69d7d17), setup recorded before the run (f9bba86). v10 code unchanged from
commit 8b6cc6e; only the data loader replaced, with the same text the v4-v8
copies got. Each company run once.

Caveat recorded before the run: these questions are not new for v10. The v4-v8
answers were read by hand before v9 and v10 were designed (on other questions).

## Results

| | v4 | v5 | v6 | v7 | v8 | **v10** |
|---|---|---|---|---|---|---|
| 100 employees: correct by hand | 296 | 293 | 274 | 278 | 279 | **278** |
| false or misleading | 2 | 3 | 8 | 6 | 3 | **5** |
| partial | 1 | 1 | 1 | 0 | 5 | **4** |
| no answer (answerable) | 1 | 3 | 17 | 16 | 13 | **13** |
| strict score | 283 | 283 | 273 | 276 | 279 | **279** |
| 1000 employees: correct by hand | 285 | 286 | 282 | 281 | 278 | **279** |
| false or misleading | 8 | 6 | 3 | 6 | 6 | **5** |
| partial | 0 | 0 | 0 | 0 | 4 | **4** |
| no answer (answerable) | 7 | 8 | 15 | 13 | 12 | **12** |
| strict score | 266 | 263 | 281 | 280 | 279 | **280** |

Forbidden marker in a shown answer: 0 in both v10 runs. Average 3.4-3.5 s per
question, 884 and 895 model calls.

## Reading

- 597 of 600 v10 answers are word for word identical to an earlier version's
  (596 to v8, 1 to v7): their hand label is reused. The 3 others were read:
  F005 (100) false: December twice plus October from another office;
  Y016 (100) false: other units' owners shown for Retail, no Yes/No;
  N024 (1000) correct refusal where v4-v8 answered wrongly.
- Conclusion: on these template questions v10 behaves like v8. The v9 fix
  (long documents) and the v10 subject check change almost nothing here,
  because these documents are short and the subject words are usually present.
  v4 remains the best on the 100-employee set; at 1000 employees all versions
  are within 278-286.
