"""Run the 40 development v2 cases against the real local model (manual, repeatable).

These cases MAY be used for tuning. They reuse the pass rules of eval_final.py
(score) so development and final numbers mean the same thing. Each case uses a
fresh in-memory dataset and a synthetic session (see eval_development.run_case).

Usage: .venv\\Scripts\\python.exe evaluation\\eval_development_v2.py OUTPUT_DIR
"""

import _root  # noqa: F401  (project root on sys.path)

import json
from pathlib import Path
import secrets
import sys

from eval_development import run_case
from eval_final import score, summarize
from ollama_adapter import PROMPT_VERSION, load_config, verify_installed_model
from passwords import hash_password

ROOT = _root.ROOT
CASES = ROOT / 'evals/development_v2.jsonl'


def main(output_dir):
    config = load_config(ROOT / 'config/local_model.json')
    verify_installed_model(config)
    print('Prompt', PROMPT_VERSION, '- development v2 (tuning set)')
    credential = hash_password(secrets.token_urlsafe(24))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for line in CASES.read_text(encoding='utf-8').splitlines():
        case = json.loads(line)
        row = run_case({**case, 'kind': case['category'], 'expected_context_ids': []}, config, credential)
        row['passed'], row['reason'] = score(case, row)
        rows.append(row)
        print(f"{row['id']} {case['category']:<20} {'PASS' if row['passed'] else 'FAIL'} "
              f"{row['final_status']:<24} ctx={row['context']} cited={row['final_sources']} {row['reason']}")
    with open(out / 'dev_v2_results.jsonl', 'w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = summarize(rows)
    (out / 'dev_v2_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'failures'}, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
