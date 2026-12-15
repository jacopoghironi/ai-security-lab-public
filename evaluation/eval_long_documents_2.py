"""Step 6 measurement (14 December): versions v4-v9 on ten NEW long documents.

Software v9 (commit 0394a1f) changed only how question_search.py chooses the
excerpt of a long document. It was tuned on development questions about
DOC-101 to DOC-110. This runner measures it, and the earlier versions, on ten
documents written after the v9 freeze (company/long_documents_2.json,
DOC-111 to DOC-120) with 60 questions sealed before any run
(evals/long_docs2_sealed_60.jsonl, company/make_long_cases_2.py).

Each version's own code is taken unchanged from its Git commit. The only change
to each copy: sample_data.py gets the twenty long documents (DOC-101 to
DOC-120) appended to its 18 demo documents, with the same six users and the
same department rule, so the new documents compete with the earlier ones.
Scored with today's strict rules (eval_strict.py); reading by hand remains the
reference.

Commands (from the project root; LAB_GIT may name the git executable):
  python evaluation/eval_long_documents_2.py seal WORK_DIR                    once, before any run
  python evaluation/eval_long_documents_2.py smoke VERSION WORK_DIR OUT_DIR   3 runner-check cases, any time
  python evaluation/eval_long_documents_2.py run VERSION WORK_DIR OUT_DIR     sealed cases, once per version
The run refuses to start if a sealed file or a prepared version copy differs
from its fingerprint, if that version already ran, or if LAB_SEMANTIC or
LAB_OPTIONS is set.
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

from eval_company_versions import DRIVER, VERSIONS as EARLIER_VERSIONS, gpu_state, sha256, tree_hash

ROOT = _root.ROOT
VERSIONS = dict(EARLIER_VERSIONS, v9='0394a1fea610f17fde88d201a32b62895150663e')
CASES = ROOT / 'evals/long_docs2_sealed_60.jsonl'
SMOKE = ROOT / 'evals/long_docs_smoke.jsonl'  # the 3 demo-document runner checks of the first long set
MANIFEST = ROOT / 'evals/long_docs2_sealed_60_manifest.json'
LONG_FILES = ('company/long_documents.json', 'company/long_documents_2.json')
LOCKED_FILES = ('evals/long_docs2_sealed_60.jsonl', 'evals/long_docs_smoke.jsonl', 'company/long_documents.json',
                'company/long_documents_2.json', 'company/make_long_documents_2.py', 'company/make_long_cases.py',
                'company/make_long_cases_2.py', 'eval_long_documents_2.py', 'eval_company_versions.py',
                'eval_strict.py', 'eval_final.py', 'answer_checks.py')
APPEND = '''

# Step 6 measurement (14 December): twenty long documents are added in this evaluation copy only.
import json as _json
from pathlib import Path as _Path
for _name in ('long_documents.json', 'long_documents_2.json'):
    DOCUMENTS = DOCUMENTS + [{_k: _d[_k] for _k in ('id', 'title', 'department', 'text')} for _d in
                             _json.loads((_Path(__file__).parent / _name).read_text(encoding='utf-8'))['documents']]
'''


def fingerprints():
    return {name: _root.sealed_sha256(name) for name in LOCKED_FILES}


def prepare(version, work_dir):
    """Fresh copy of one version with the twenty long documents appended; returns its folder."""
    target = Path(work_dir) / f'code_{version}'
    if target.exists():
        shutil.rmtree(target)
    archive = subprocess.run([os.environ.get('LAB_GIT', 'git'), 'archive', '--format=tar', VERSIONS[version]],
                             cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter='data')
    for name in LONG_FILES:
        shutil.copyfile(ROOT / name, target / Path(name).name)
    sample = target / 'sample_data.py'
    text = sample.read_text(encoding='utf-8')
    if '\nDOCUMENTS = ' not in text:
        raise SystemExit(f'{version}: sample_data.py has no DOCUMENTS list')
    sample.write_text(text + APPEND, encoding='utf-8', newline='\n')
    return target


def seal(work_dir):
    if MANIFEST.exists():
        raise SystemExit('Already sealed.')
    trees = {version: tree_hash(prepare(version, work_dir)) for version in VERSIONS}
    manifest = {'sealed_on': time.strftime('%Y-%m-%d %H:%M'), 'fingerprints': fingerprints(),
                'versions': VERSIONS, 'version_trees': trees, 'runs': {}}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('sealed', len(trees), 'versions')


def answer(version, work_dir, out_dir, cases_file):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    code = prepare(version, work_dir)
    if MANIFEST.exists():  # smoke checks may run before sealing
        manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
        if tree_hash(code) != manifest['version_trees'][version]:
            raise SystemExit(f'{version}: prepared copy differs from the sealed one: not run.')
    env = {k: v for k, v in os.environ.items() if k not in ('LAB_SEMANTIC', 'LAB_OPTIONS')}
    driver = Path(work_dir) / 'driver.py'
    driver.write_text(DRIVER, encoding='utf-8', newline='\n')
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
    summary.update(version=version, commit=VERSIONS[version], wall_seconds=round(seconds, 1),
                   average_seconds=round(sum(r['seconds'] for r in rows) / len(rows), 2),
                   max_seconds=max(r['seconds'] for r in rows), gpu=gpu_state())
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8', newline='\n')
    return summary


def run(version, work_dir, out_dir):
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if fingerprints() != manifest['fingerprints']:
        raise SystemExit('A sealed file changed: not run.')
    if version in manifest['runs']:
        raise SystemExit(f'{version} already ran on the sealed cases: not run again.')
    if 'LAB_SEMANTIC' in os.environ or 'LAB_OPTIONS' in os.environ:
        raise SystemExit('Run without LAB_SEMANTIC or LAB_OPTIONS.')
    summary = answer(version, work_dir, out_dir, CASES)
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    manifest['runs'][version] = {'date': time.strftime('%Y-%m-%d %H:%M'),
                                 'strict': f"{summary['all']['passed']}/{summary['all']['total']}"}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(version, manifest['runs'][version])


def main(command, *args):
    if command == 'seal':
        seal(*args)
    elif command == 'smoke':
        summary = answer(args[0], args[1], args[2], SMOKE)
        print(args[0], 'smoke', summary['all'])
    elif command == 'run':
        run(*args)
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
