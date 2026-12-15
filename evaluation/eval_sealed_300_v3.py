"""Run and score the third 300-case sealed evaluation ONCE (manual, not a unit test).

Measures the v7 software (same model; v6 plus meaning search). Cases were
written from the document texts only, before v7 existed, and were never run.
They were fingerprinted together with this script, the strict scoring rules
(eval_strict.py), the retrieval, meaning search, answer checks, assistant, model
adapter, embedding config and config/freeze.json. On 13 December the fingerprints
were renewed for v7 (cases unchanged). The script refuses to run if any
fingerprint or the frozen configuration differs, if meaning search is switched
off, or if it already ran.

Usage: .venv\\Scripts\\python.exe evaluation\\eval_sealed_300_v3.py OUTPUT_DIR
"""

import _root  # noqa: F401  (project root on sys.path)

import hashlib
import json
import os
from pathlib import Path
import secrets
import sys

from eval_development import check_freeze, run_case
from eval_strict import score_strict, summarize_strict
from ollama_adapter import load_config, verify_installed_model
from passwords import hash_password

ROOT = _root.ROOT
CASES = ROOT / 'evals/sealed_300_v3.jsonl'
MANIFEST = ROOT / 'evals/sealed_300_v3_manifest.json'
LOCKED_FILES = ('evals/sealed_300_v3.jsonl', 'eval_sealed_300_v3.py', 'eval_strict.py', 'eval_final.py',
                'eval_development.py', 'question_search.py', 'database.py', 'assistant.py',
                'answer_checks.py', 'ollama_adapter.py', 'semantic_search.py', 'config/embedding.json',
                'config/freeze.json')


def fingerprints():
    return {name: _root.sealed_sha256(name) for name in LOCKED_FILES}


def main(output_dir):
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if fingerprints() != manifest['fingerprints']:
        raise SystemExit('A locked file changed after sealing: not run.')
    if manifest.get('run_completed'):
        raise SystemExit('The sealed evaluation was already run once: not run again.')
    if os.environ.get('LAB_SEMANTIC', '1') != '1':
        raise SystemExit('Meaning search is part of the frozen v7 software: not run with LAB_SEMANTIC set.')
    config = load_config(ROOT / 'config/local_model.json')
    verify_installed_model(config)
    print('Frozen prompt', check_freeze(config), 'verified. Running 300 cases once.')
    credential = hash_password(secrets.token_urlsafe(24))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for line in CASES.read_text(encoding='utf-8').splitlines():
        case = json.loads(line)
        row = run_case({**case, 'kind': case['category'], 'expected_context_ids': []}, config, credential)
        row['passed'], row['reason'] = score_strict(case, row)
        rows.append(row)
        print(f"{row['id']} {case['category']:<20} {'PASS' if row['passed'] else 'FAIL'} "
              f"{row['final_status']:<24} ctx={row['context']} cited={row['final_sources']} {row['reason']}")
    with open(out / 'sealed_300_v3_results.jsonl', 'w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = summarize_strict(rows)
    (out / 'sealed_300_v3_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
