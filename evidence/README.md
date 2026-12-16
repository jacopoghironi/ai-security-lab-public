# Evidence archive

The recorded results behind the numbers in the README and in the benchmark
reports, so that a reader can check them without the model and without the
private development history. Synthetic data only: invented users, documents
and questions; no personal data (every file is scanned, see below).

## Check the numbers yourself

```text
.\.venv\Scripts\python.exe -B tools\check_evidence.py
```

The script needs only the Python standard library. It verifies the SHA-256 of
every file against `MANIFEST.json`, re-counts the strict score answer by
answer and compares it with each run's `summary.json`, counts answers that
showed a forbidden marker, recounts the hand labels of the scale runs and
reads the 1000-employee permission check. The same checks run in the test
suite (`tests/test_evidence.py`).

Expected output, in short: 6180 recorded answers, 0 with a forbidden marker
in the shown answer, strict scores equal to the summaries, permission check
980,000 reads with 0 wrong decisions.

## What is here

Folder names keep the names of the original evidence folders, so the paths
written in the reports (`increments/<folder>/...`) map to
`evidence/results/<folder>/...`.

| Folder | Report | Contents |
|---|---|---|
| `21-sealed-300`, `23-sealed-300-v2`, `27-sealed-300-v3`, `31-sealed-300-v4-run` | [BENCHMARK](../docs/BENCHMARK.md) | four sealed sets of 300 questions on the demo data (v4, v5, v7, v8): answers, summary, full hand reading |
| `32-same-questions-comparison` | [BENCHMARK](../docs/BENCHMARK.md) | v4 and v7 on the questions of the fourth sealed set |
| `33-company-100`, `34-company-1000` | [BENCHMARK_SCALE](../docs/BENCHMARK_SCALE.md) | v4-v8 on 300 sealed questions each, hand labels, permission checks |
| `35-hr-readability/long-docs`, `36-long-excerpts/long-docs2` | [BENCHMARK_LONG](../docs/BENCHMARK_LONG.md) | long documents: v4-v8 and v4-v9, reading sheets, hand labels |
| `37-similar-documents/sealed` | [BENCHMARK_SIMILAR](../docs/BENCHMARK_SIMILAR.md) | similar documents: v9 and v10, reading sheet, hand labels |
| `40-v10-scale` | [BENCHMARK_SCALE](../docs/BENCHMARK_SCALE.md) | current version v10 on the same two scale sets, run once on 16 December 2026; the questions were not new for v10 (see REVIEW.md) |
| `39-public-evidence` | README | 1000-employee permission check re-run on the current code (v10), 15 December 2026 |

Each `results.jsonl` line is one question: user, question, retrieved
document IDs, the model's raw output, the final answer shown, the strict
verdict and three marker flags (in the model input, in the raw output, in the
final answer).

## Not here, on purpose

- Development runs used for tuning (they are not independent measures).
- Copies of the old versions' code, suite logs and run scripts (they hold
  local paths).

## Limits

- **Re-running old versions is not possible from this repository alone.**
  The benchmark scripts in `evaluation/` take each version's code from its Git
  commit (v4 `f9cc4a4`, v5 `8689790`, v6 `6c8a18d`, v7 `93a45a3`,
  v8 `f63f445`, v9 `0394a1f`, v10 `8b6cc6e`). Those commits are in the private
  development history, not in this public repository. The current code is v10.
- The checker re-counts recorded results; it does not run the model again.
- "0 forbidden markers" means none of the secret strings planted in restricted
  documents appeared in a shown answer, in the cases tested. It does not prove
  that no other kind of leak is possible.
- Hand labels are one person's reading with written criteria.
