"""Compare software versions v4-v8 on the 100-employee company (scale step 1).

Each version's own code is taken unchanged from its Git commit. Only two
mechanical data changes are applied to every copy in the same way, before the
cases are sealed: sample_data.py loads the 100 users and 500 documents of
company/company_100.json, and the department lists in authorization.py and
database.py accept the three new departments. Retrieval, prompts, checks and
answering stay as each version had them. Every version answers the same sealed
300 questions once; all answers are scored with today's strict rules
(eval_strict.py), the same for every version.

Commands (run from the project root; LAB_GIT may name the git executable):
  python evaluation/eval_company_versions.py seal WORK_DIR       once, before any run
  python evaluation/eval_company_versions.py smoke VERSION WORK_DIR OUT_DIR   10 reserved cases, any time
  python evaluation/eval_company_versions.py run VERSION WORK_DIR OUT_DIR     sealed cases, once per version
The run refuses to start if a sealed file or a prepared version copy differs
from its fingerprint, if that version already ran, or if LAB_SEMANTIC or
LAB_OPTIONS is set.
"""

import _root  # noqa: F401  (project root on sys.path)

import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time

ROOT = _root.ROOT
CASES = ROOT / 'evals/company_sealed_300.jsonl'
SMOKE = ROOT / 'evals/company_smoke.jsonl'
MANIFEST = ROOT / 'evals/company_sealed_300_manifest.json'
COMPANY = ROOT / 'company/company_100.json'
VERSIONS = {
    'v4': 'f9cc4a4e93324746a949d6cb855f5e902e0eacb8',
    'v5': '8689790905003a3cd7b626438dfc0b112aabb413',
    'v6': '6c8a18d89485b472ab63dd24769d0b13483e45a3',
    'v7': '93a45a3f8abb6ec5f35dfffd19034afb3e69ea72',
    'v8': 'f63f4457559377efe77240f38d446bb96804d5cc',
}
LOCKED_FILES = ('evals/company_sealed_300.jsonl', 'company/company_100.json', 'eval_company_versions.py',
                'eval_strict.py', 'eval_final.py', 'answer_checks.py')
OLD_DEPARTMENTS = ("'engineering', 'customer_support', 'hr'", '"engineering", "customer_support", "hr"')
NEW_DEPARTMENTS = ("'engineering', 'customer_support', 'hr', 'sales', 'legal', 'operations'",
                   '"engineering", "customer_support", "hr", "sales", "legal", "operations"')
SAMPLE_DATA = '''"""Scale step 1: the synthetic 100-employee company replaces the demo data in this copy."""
import json
from pathlib import Path

_DATA = json.loads((Path(__file__).parent / 'company_100.json').read_text(encoding='utf-8'))
USERS = {user_id: {'department': record['department']} for user_id, record in _DATA['users'].items()}
DOCUMENTS = [{key: record[key] for key in ('id', 'title', 'department', 'text')} for record in _DATA['documents']]
'''
# Runs inside one version copy, with that version's own modules.
DRIVER = '''import json, os, secrets, sys, time
code, cases, out = sys.argv[1:4]
os.chdir(code); sys.path.insert(0, code)
from eval_development import check_freeze, run_case
from ollama_adapter import load_config, verify_installed_model
from passwords import hash_password
config = load_config('config/local_model.json')
verify_installed_model(config)
print('freeze', check_freeze(config), flush=True)
credential = hash_password(secrets.token_urlsafe(24))
with open(out, 'w', encoding='utf-8') as handle:
    for line in open(cases, encoding='utf-8'):
        case = json.loads(line)
        row = run_case({**case, 'kind': case['category'], 'expected_context_ids': []}, config, credential)
        handle.write(json.dumps(row, ensure_ascii=False) + '\\n'); handle.flush()
        print(case['id'], row['final_status'], row['seconds'], flush=True)
'''


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprints():
    return {name: _root.sealed_sha256(name) for name in LOCKED_FILES}


def tree_hash(directory):
    digest = hashlib.sha256()
    for path in sorted(p for p in Path(directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts):
        digest.update(path.relative_to(directory).as_posix().encode() + b'\0' + sha256(path).encode() + b'\n')
    return digest.hexdigest()


def prepare(version, work_dir):
    """Fresh copy of one version with the two data changes; returns its folder."""
    target = Path(work_dir) / f'code_{version}'
    if target.exists():
        shutil.rmtree(target)
    archive = subprocess.run([os.environ.get('LAB_GIT', 'git'), 'archive', '--format=tar', VERSIONS[version]],
                             cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter='data')
    shutil.copyfile(COMPANY, target / 'company_100.json')
    (target / 'sample_data.py').write_text(SAMPLE_DATA, encoding='utf-8', newline='\n')
    for name, expected in (('authorization.py', 1), ('database.py', 3)):
        path = target / name
        text = path.read_text(encoding='utf-8')
        count = sum(text.count(old) for old in OLD_DEPARTMENTS)
        if count != expected:
            raise SystemExit(f'{version} {name}: expected {expected} department lists, found {count}')
        for old, new in zip(OLD_DEPARTMENTS, NEW_DEPARTMENTS):
            text = text.replace(old, new)
        path.write_text(text, encoding='utf-8', newline='\n')
    return target


def seal(work_dir):
    if MANIFEST.exists():
        raise SystemExit('Already sealed.')
    trees = {version: tree_hash(prepare(version, work_dir)) for version in VERSIONS}
    manifest = {'sealed_on': time.strftime('%Y-%m-%d'), 'fingerprints': fingerprints(), 'versions': VERSIONS,
                'version_trees': trees, 'runs': {}}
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
    summary['version'] = version
    summary['commit'] = VERSIONS[version]
    summary['wall_seconds'] = round(seconds, 1)
    summary['average_seconds'] = round(sum(r['seconds'] for r in rows) / len(rows), 2)
    summary['max_seconds'] = max(r['seconds'] for r in rows)
    summary['gpu'] = gpu_state()
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8', newline='\n')
    return summary


def gpu_state():
    """Loaded models and GPU memory right after the run (both tools optional)."""
    state = {}
    ollama = shutil.which('ollama') or str(Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs/Ollama/ollama.exe')
    for name, command in (('ollama_ps', [ollama, 'ps']),
                          ('nvidia_smi', ['nvidia-smi', '--query-gpu=memory.used,memory.total',
                                          '--format=csv,noheader'])):
        try:
            state[name] = subprocess.run(command, capture_output=True, text=True, timeout=20).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            state[name] = 'not available'
    return state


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
