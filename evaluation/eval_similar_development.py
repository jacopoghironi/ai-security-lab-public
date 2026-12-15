"""Tuning runs for the optimization round (similar documents): current code, repeatable, not a measure.

Adds the twenty long documents (DOC-101..120) to the 18 demo documents for this
run only (same six users, same department rule), then scores
evals/development_v8_similar.jsonl (or another case file) with eval_strict.

Usage: .venv\\Scripts\\python.exe -B evaluation\\eval_similar_development.py OUTPUT_DIR [CASES]
"""

import _root  # noqa: F401  (project root on sys.path)

import json
from pathlib import Path
import sys

import eval_development
import eval_strict

ROOT = _root.ROOT
LONG = []
for _name in ('long_documents.json', 'long_documents_2.json'):
    LONG += json.loads((ROOT / 'company' / _name).read_text(encoding='utf-8'))['documents']


def main(output_dir, cases_file='evals/development_v8_similar.jsonl'):
    eval_development.DOCUMENTS = eval_development.DOCUMENTS + [
        {key: d[key] for key in ('id', 'title', 'department', 'text')} for d in LONG]
    return eval_strict.main(output_dir, cases_file)


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
