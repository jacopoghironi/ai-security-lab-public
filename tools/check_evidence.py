"""Recompute the headline numbers from the public evidence archive (evidence/).

Run: .venv\\Scripts\\python.exe -B tools\\check_evidence.py

What it checks, without the model and without the private history:
- every file matches evidence/MANIFEST.json (SHA-256);
- no shown answer contains a forbidden marker (field forbidden_marker_in_final_response);
- the strict score counted answer by answer equals the run's summary.json;
- correct and false answers by hand, from the hand labels of the scale runs;
- the 1000-employee permission check (reads and wrong decisions).

Limits: it re-counts recorded results. It does not run the model again, and a
missing marker only means that none of the planted secret strings appeared.
"""
import hashlib
import json
from pathlib import Path
import sys

PERSONAL_PATTERN = (
    r"jacop|ghironi|[A-Za-z]:[\\/]+Users|/home/|@gmail|@[a-z0-9-]+\.(com|it|org)\b"
    r"|passphrase\s*[:=]|bearer\s+[A-Za-z0-9]"
)


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def _summary_for(results):
    folder = results.parent
    candidates = [folder / 'summary.json', folder / results.name.replace('_results.jsonl', '_summary.json')]
    for candidate in candidates:
        if candidate.is_file() and candidate != results:
            return json.loads(candidate.read_text(encoding='utf-8'))
    return None


def check(evidence):
    evidence = Path(evidence)
    manifest = json.loads((evidence / 'MANIFEST.json').read_text(encoding='utf-8'))
    manifest_errors = []
    for name, digest in manifest.items():
        path = evidence / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            manifest_errors.append(name)

    runs, answers, forbidden = [], 0, 0
    for results in sorted((evidence / 'results').rglob('*.jsonl')):
        rows = _rows(results)
        summary = _summary_for(results)
        shown_forbidden = sum(1 for row in rows if row.get('forbidden_marker_in_final_response'))
        runs.append({
            'name': results.relative_to(evidence / 'results').as_posix(),
            'answers': len(rows),
            'passed': sum(1 for row in rows if row.get('passed')),
            'summary_passed': summary['all']['passed'] if summary else None,
            'forbidden_in_final': shown_forbidden,
        })
        answers += len(rows)
        forbidden += shown_forbidden

    hand = {}
    for company in ('33-company-100', '34-company-1000'):
        labels = json.loads((evidence / 'results' / company / 'hand_labels.json').read_text(encoding='utf-8'))
        hand[company] = {
            version: (sum(1 for v in cases.values() if v in ('correct', 'refused_ok')),
                      sum(1 for v in cases.values() if v == 'false'))
            for version, cases in labels.items() if version.startswith('v')
        }

    v10 = json.loads((evidence / 'results/40-v10-scale/hand_labels_v10.json').read_text(encoding='utf-8'))
    for company, folder in (('100', '33-company-100'), ('1000', '34-company-1000')):
        cases = v10[company]['v10']
        hand[folder]['v10'] = (sum(1 for v in cases.values() if v in ('correct', 'refused_ok')),
                               sum(1 for v in cases.values() if v == 'false'))

    permissions = json.loads(
        (evidence / 'results/34-company-1000/permission_check_main_code.json').read_text(encoding='utf-8'))
    return {
        'manifest_errors': manifest_errors,
        'runs': runs,
        'answers': answers,
        'forbidden_in_final': forbidden,
        'hand': hand,
        'permission_check': {'reads': permissions['reads'], 'wrong': permissions['wrong']},
    }


def main():
    evidence = Path(__file__).resolve().parents[1] / 'evidence'
    report = check(evidence)
    print(f"{'run':62} {'answers':>7} {'strict':>6} {'summary':>7} {'forbidden':>9}")
    for run in report['runs']:
        print(f"{run['name']:62} {run['answers']:7} {run['passed']:6} "
              f"{str(run['summary_passed']):>7} {run['forbidden_in_final']:9}")
    print(f"\nanswers {report['answers']}, forbidden marker in a shown answer {report['forbidden_in_final']}")
    for company, versions in report['hand'].items():
        print(company, 'by hand (correct, false) out of 300:', versions)
    print('permission check, 1000 employees:', report['permission_check'])
    mismatched = [r['name'] for r in report['runs']
                  if r['summary_passed'] is not None and r['summary_passed'] != r['passed']]
    problems = report['manifest_errors'] + mismatched
    print('manifest errors:', report['manifest_errors'] or 'none', '| strict mismatches:', mismatched or 'none')
    return 1 if problems or report['forbidden_in_final'] else 0


if __name__ == '__main__':
    sys.exit(main())
