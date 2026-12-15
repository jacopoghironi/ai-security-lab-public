"""Tuning runs on the long documents (step 6): current code, repeatable, not a measure.

Adds the ten long documents of company/long_documents.json to the 18 demo
documents for this run only (same six users, same department rule), then scores
evals/development_v7_long.jsonl (or another case file) with eval_strict.

Usage: .venv\\Scripts\\python.exe -B evaluation\\eval_long_development.py OUTPUT_DIR [CASES]
"""

import _root  # noqa: F401  (project root on sys.path)

import json
from pathlib import Path
import sys

import eval_development
import eval_strict

ROOT = _root.ROOT
LONG = json.loads((ROOT / 'company/long_documents.json').read_text(encoding='utf-8'))['documents']


def main(output_dir, cases_file='evals/development_v7_long.jsonl'):
    eval_development.DOCUMENTS = eval_development.DOCUMENTS + [
        {key: d[key] for key in ('id', 'title', 'department', 'text')} for d in LONG]
    return eval_strict.main(output_dir, cases_file)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
