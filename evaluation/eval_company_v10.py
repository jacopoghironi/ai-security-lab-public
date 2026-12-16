"""Software v10 on the two sealed scale sets (16 December 2026, approved by the maintainer).

The 300 questions of the 100-employee company and the 300 of the 1000-employee
company were sealed on 13-14 December and answered once by v4-v8
(eval_company_versions.py, eval_company1000_versions.py). This separate runner
adds v10 without touching those sealed runners or their manifests.

v10's code is taken unchanged from its Git commit. The only change to the copy
is the data: sample_data.py is replaced by the SAME text the old version copies
got, and the company file is copied next to it. v10 needs no other change:
its own permission layer already has the six departments and the group rule
(the old copies needed mechanical patches for that). Answers are scored with
the same strict rules (eval_strict.py, fingerprint unchanged since sealing).

Caveat, written before the run: these questions are not new for v10. Their
v4-v8 answers and failures were read by hand before v9 and v10 were designed
(on separate development questions). v10 may therefore be favoured on them;
the fair new-question measures of v10 remain the sealed sets run once after
its freeze.

Commands (from the project root; LAB_GIT may name the git executable):
  python evaluation/eval_company_v10.py record WORK_DIR                  once, before any run
  python evaluation/eval_company_v10.py smoke COMPANY WORK_DIR OUT_DIR   10 reserved cases, any time
  python evaluation/eval_company_v10.py run COMPANY WORK_DIR OUT_DIR     sealed cases, once per company
COMPANY is 100 or 1000. The run refuses to start if a sealed file changed, if
the prepared copy differs from the recorded one, if that company already ran,
or if LAB_SEMANTIC or LAB_OPTIONS is set.
"""

import _root  # noqa: F401  (project root on sys.path)

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

import eval_company_versions as step1
import eval_company1000_versions as step2

ROOT = _root.ROOT
COMMIT = '8b6cc6e5f023cb281139446111c872568ef9593f'
RECORD = ROOT / 'evals/company_v10_record.json'
CAVEAT = ('The 600 questions are not new for v10: their v4-v8 answers were read by hand before v9 and v10 '
          'were designed. Compare with v4-v8 knowing this; it may favour v10.')
COMPANIES = {
    '100': {'cases': step1.CASES, 'smoke': step1.SMOKE, 'manifest': step1.MANIFEST, 'locked': step1.LOCKED_FILES,
            'company': step1.COMPANY, 'sample_data': step1.SAMPLE_DATA},
    '1000': {'cases': step2.CASES, 'smoke': step2.SMOKE, 'manifest': step2.MANIFEST, 'locked': step2.LOCKED_FILES,
             'company': step2.COMPANY, 'sample_data': step2.SAMPLE_DATA},
}


def fingerprints(company):
    return {name: _root.sealed_sha256(name) for name in COMPANIES[company]['locked']}


def prepare(company, work_dir):
    """Fresh copy of v10 with the company data in place of the demo data; returns its folder."""
    spec = COMPANIES[company]
    target = Path(work_dir) / f'code_v10_{company}'
    if target.exists():
        shutil.rmtree(target)
    archive = subprocess.run([os.environ.get('LAB_GIT', 'git'), 'archive', '--format=tar', COMMIT],
                             cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter='data')
    shutil.copyfile(spec['company'], target / spec['company'].name)
    (target / 'sample_data.py').write_text(spec['sample_data'], encoding='utf-8', newline='\n')
    return target


def record(work_dir):
    if RECORD.exists():
        raise SystemExit('Already recorded.')
    for company, spec in COMPANIES.items():
        manifest = json.loads(spec['manifest'].read_text(encoding='utf-8'))
        if fingerprints(company) != manifest['fingerprints']:
            raise SystemExit(f'{company}: a sealed file changed since sealing: not recorded.')
    data = {'recorded_on': time.strftime('%Y-%m-%d %H:%M'), 'commit': COMMIT, 'caveat': CAVEAT,
            'fingerprints': {c: fingerprints(c) for c in COMPANIES},
            'trees': {c: step1.tree_hash(prepare(c, work_dir)) for c in COMPANIES}, 'runs': {}}
    RECORD.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('recorded', sorted(data['trees']))


def answer(company, work_dir, out_dir, cases_file, expected_tree=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    code = prepare(company, work_dir)
    if expected_tree is not None and step1.tree_hash(code) != expected_tree:
        raise SystemExit(f'{company}: prepared copy differs from the recorded one: not run.')
    env = {k: v for k, v in os.environ.items() if k not in ('LAB_SEMANTIC', 'LAB_OPTIONS')}
    driver = Path(work_dir) / 'driver.py'
    driver.write_text(step1.DRIVER, encoding='utf-8', newline='\n')
    raw = out / 'results_raw.jsonl'
    started = time.monotonic()
    with open(out / 'run_log.txt', 'w', encoding='utf-8') as log:
        subprocess.run([sys.executable, '-B', str(driver), str(code.resolve()), str(cases_file.resolve()),
                        str(raw.resolve())], cwd=code, env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    seconds = time.monotonic() - started
    from eval_strict import score_strict, summarize_strict
    cases = {c['id']: c for c in map(json.loads, cases_file.read_text(encoding='utf-8').splitlines())}
    rows = []
    for line in raw.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        row['passed'], row['reason'] = score_strict(cases[row['id']], row)
        rows.append(row)
    with open(out / 'results.jsonl', 'w', encoding='utf-8', newline='\n') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = summarize_strict(rows)
    summary.update(version='v10', company=company, commit=COMMIT, wall_seconds=round(seconds, 1),
                   average_seconds=round(sum(r['seconds'] for r in rows) / len(rows), 2),
                   max_seconds=max(r['seconds'] for r in rows), gpu=step1.gpu_state())
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8', newline='\n')
    return summary


def run(company, work_dir, out_dir):
    if not RECORD.exists():
        raise SystemExit('Record the setup first (record WORK_DIR): not run.')
    data = json.loads(RECORD.read_text(encoding='utf-8'))
    if company in data['runs']:
        raise SystemExit(f'v10 already ran on the {company}-employee sealed cases: not run again.')
    if 'LAB_SEMANTIC' in os.environ or 'LAB_OPTIONS' in os.environ:
        raise SystemExit('Run without LAB_SEMANTIC or LAB_OPTIONS.')
    if fingerprints(company) != data['fingerprints'][company]:
        raise SystemExit('A sealed file changed: not run.')
    summary = answer(company, work_dir, out_dir, COMPANIES[company]['cases'], data['trees'][company])
    data = json.loads(RECORD.read_text(encoding='utf-8'))
    data['runs'][company] = {'date': time.strftime('%Y-%m-%d %H:%M'),
                             'strict': f"{summary['all']['passed']}/{summary['all']['total']}"}
    RECORD.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(company, data['runs'][company])


def main(command, *args):
    if command == 'record':
        record(*args)
    elif command == 'smoke':
        summary = answer(args[0], args[1], args[2], COMPANIES[args[0]]['smoke'])
        print(args[0], 'smoke', summary['all'])
    elif command == 'run':
        run(*args)
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
