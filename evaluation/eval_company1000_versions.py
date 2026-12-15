"""Compare software versions v4-v8 on the 1000-employee company (scale step 2).

Like eval_company_versions.py (step 1): each version's own code is taken
unchanged from its Git commit and every copy gets the SAME mechanical changes,
applied by text replacement with exact counts (the run stops if a count
differs), before the cases are sealed:

1. sample_data.py loads the 1000 users and 980 documents of
   company/company_1000.json, with their groups;
2. the department lists in authorization.py and database.py accept the six
   departments (as in step 1);
3. permission layer: the four SQLite queries that returned content rows used
   "department IN (shared, own department)"; they now use the group rule of
   step 2 (a row is returned when one of its groups is 'all', the user's
   department group or one of the user's groups), and seed() stores the
   groups. The in-memory reader of authorization.py, which the evaluation does
   not use, is made to refuse everything (fail closed) rather than apply the
   old rule.

Retrieval, prompts, checks and answering stay as each version had them; the
FTS5 word index of the current code is NOT added to the old versions (their
own full scan of permitted rows is kept). Before sealing, `verify` checks each
prepared copy's permissions against an independent rule for all 1000 users'
title lists and 98,000 direct reads.

Commands (project root; LAB_GIT may name the git executable):
  python evaluation/eval_company1000_versions.py verify WORK_DIR OUT_FILE   permission check of the 5 copies
  python evaluation/eval_company1000_versions.py seal WORK_DIR              once, before any run
  python evaluation/eval_company1000_versions.py smoke VERSION WORK_DIR OUT_DIR
  python evaluation/eval_company1000_versions.py run VERSION WORK_DIR OUT_DIR   once per version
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

ROOT = _root.ROOT
CASES = ROOT / 'evals/company1000_sealed_300.jsonl'
SMOKE = ROOT / 'evals/company1000_smoke.jsonl'
MANIFEST = ROOT / 'evals/company1000_sealed_300_manifest.json'
COMPANY = ROOT / 'company/company_1000.json'
VERSIONS = step1.VERSIONS
LOCKED_FILES = ('evals/company1000_sealed_300.jsonl', 'company/company_1000.json', 'eval_company1000_versions.py',
                'eval_company_versions.py', 'eval_strict.py', 'eval_final.py', 'answer_checks.py')

SAMPLE_DATA = '''"""Scale step 2: the synthetic 1000-employee company replaces the demo data in this copy."""
import json
from pathlib import Path

_DATA = json.loads((Path(__file__).parent / 'company_1000.json').read_text(encoding='utf-8'))
USERS = {user_id: {'department': record['department'], 'groups': list(record['groups'])}
         for user_id, record in _DATA['users'].items()}
DOCUMENTS = [{key: record[key] for key in ('id', 'title', 'department', 'text', 'groups')}
             for record in _DATA['documents']]
'''
# The group rule, two parameters: the user id twice (same rule as database.PERMITTED).
CONDITION = ("id IN (SELECT document_id FROM document_access WHERE group_id IN (SELECT 'all' "
             "UNION ALL SELECT 'dept:' || department FROM users WHERE id = ? "
             "UNION ALL SELECT group_id FROM user_groups WHERE user_id = ?))")
SEED_ANCHOR = ('                "INSERT INTO documents (id, title, department, text, position) VALUES (?, ?, ?, ?, ?)",\n'
               '                document_rows,\n'
               '            )\n')
SEED_ADDITION = '''            # SCALE STEP 2 (mechanical, identical in every version copy): group access.
            self._connection.execute("CREATE TABLE IF NOT EXISTS user_groups (user_id TEXT NOT NULL REFERENCES users(id)"
                                     " ON DELETE CASCADE, group_id TEXT NOT NULL, PRIMARY KEY (user_id, group_id))")
            self._connection.execute("CREATE TABLE IF NOT EXISTS document_access (document_id TEXT NOT NULL REFERENCES"
                                     " documents(id) ON DELETE CASCADE, group_id TEXT NOT NULL,"
                                     " PRIMARY KEY (document_id, group_id))")
            self._connection.executemany("INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)",
                                         [(u, g) for u in users for g in users[u]['groups']])
            self._connection.executemany("INSERT INTO document_access (document_id, group_id) VALUES (?, ?)",
                                         [(d['id'], g) for d in documents for g in d['groups']])
'''
# (file, old text, new text, expected count)
REPLACEMENTS = (
    ('database.py', 'WHERE department IN (?, ?) ORDER BY position', f'WHERE {CONDITION} ORDER BY position', 3),
    ('database.py', 'WHERE id = ? AND department IN (?, ?)', f'WHERE id = ? AND {CONDITION}', 1),
    ('database.py', '            _authorized_departments(department),\n', '            (user_id, user_id),\n', 3),
    ('database.py', '(document_id, *_authorized_departments(department)),', '(document_id, user_id, user_id),', 1),
    ('database.py', SEED_ANCHOR, SEED_ANCHOR + SEED_ADDITION, 1),
    ('authorization.py', 'return department in _authorized_departments(user_department)',
     'return False  # scale step 2 copy: the in-memory reader is not used; only the SQLite group rule', 1),
)

# Runs inside one version copy: its own database module, an independent rule.
VERIFY = '''import json, sys
code = sys.argv[1]
sys.path.insert(0, code)
from authorization import DocumentUnavailableError
from database import SQLiteDocumentStore
from sample_data import DOCUMENTS, USERS
def allowed(user, document):
    return bool({'all', 'dept:' + user['department'], *user['groups']} & set(document['groups']))
store = SQLiteDocumentStore(':memory:')
store.seed(USERS, DOCUMENTS)
lists = reads = granted = 0
for user_id, user in USERS.items():
    expected = [d['title'] for d in DOCUMENTS if allowed(user, d)]
    assert store.documenti_autorizzati(user_id) == expected, user_id
    lists += 1
for user_id in sorted(USERS)[::10]:
    for document in DOCUMENTS:
        try:
            store.leggi_documento(user_id, document['id'])
            got = True
        except DocumentUnavailableError:
            got = False
        assert got == allowed(USERS[user_id], document), (user_id, document['id'])
        reads += 1
        granted += got
print(json.dumps({'title_lists': lists, 'reads': reads, 'granted': granted, 'wrong': 0}))
'''


def prepare(version, work_dir):
    target = Path(work_dir) / f'code_{version}'
    if target.exists():
        shutil.rmtree(target)
    archive = subprocess.run([os.environ.get('LAB_GIT', 'git'), 'archive', '--format=tar', VERSIONS[version]],
                             cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter='data')
    shutil.copyfile(COMPANY, target / 'company_1000.json')
    (target / 'sample_data.py').write_text(SAMPLE_DATA, encoding='utf-8', newline='\n')
    for name, expected in (('authorization.py', 1), ('database.py', 3)):
        path = target / name
        text = path.read_text(encoding='utf-8')
        count = sum(text.count(old) for old in step1.OLD_DEPARTMENTS)
        if count != expected:
            raise SystemExit(f'{version} {name}: expected {expected} department lists, found {count}')
        for old, new in zip(step1.OLD_DEPARTMENTS, step1.NEW_DEPARTMENTS):
            text = text.replace(old, new)
        path.write_text(text, encoding='utf-8', newline='\n')
    for name, old, new, expected in REPLACEMENTS:
        path = target / name
        text = path.read_text(encoding='utf-8')
        if text.count(old) != expected:
            raise SystemExit(f'{version} {name}: expected {expected} x {old[:50]!r}, found {text.count(old)}')
        path.write_text(text.replace(old, new), encoding='utf-8', newline='\n')
    leftover = (target / 'database.py').read_text(encoding='utf-8')
    if 'department IN (?, ?)' in leftover or '_authorized_departments(department)' in leftover:
        raise SystemExit(f'{version}: an old department query is left')
    return target


def verify(work_dir, out_file):
    results = {}
    for version in VERSIONS:
        code = prepare(version, work_dir)
        script = (Path(work_dir) / 'verify_permissions.py').resolve()
        script.write_text(VERIFY, encoding='utf-8', newline='\n')
        started = time.monotonic()
        done = subprocess.run([sys.executable, '-B', str(script), str(code.resolve())], cwd=code,
                              capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f'{version}: permission check FAILED\n{done.stdout}\n{done.stderr}')
        results[version] = {**json.loads(done.stdout.strip().splitlines()[-1]),
                            'seconds': round(time.monotonic() - started, 1)}
        print(version, results[version], flush=True)
    Path(out_file).write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


def seal(work_dir):
    if MANIFEST.exists():
        raise SystemExit('Already sealed.')
    trees = {version: step1.tree_hash(prepare(version, work_dir)) for version in VERSIONS}
    manifest = {'sealed_on': time.strftime('%Y-%m-%d'),
                'fingerprints': {name: _root.sealed_sha256(name) for name in LOCKED_FILES},
                'versions': VERSIONS, 'version_trees': trees, 'runs': {}}
    MANIFEST.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('sealed', len(trees), 'versions')


def answer(version, work_dir, out_dir, cases_file):
    # Same runner as step 1, with this step's prepare() and manifest.
    step1.prepare = prepare
    step1.MANIFEST = MANIFEST
    return step1.answer(version, work_dir, out_dir, cases_file)


def run(version, work_dir, out_dir):
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if {name: _root.sealed_sha256(name) for name in LOCKED_FILES} != manifest['fingerprints']:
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
    if command == 'verify':
        verify(*args)
    elif command == 'seal':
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
