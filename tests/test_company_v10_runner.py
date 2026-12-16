"""v10 on the two sealed scale sets (16 December): the runner changes only the data and runs once.

The 300 + 300 questions were sealed on 13-14 December and answered once by
v4-v8. v10 is added by a separate runner, so the sealed runners and their
manifests stay untouched.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (evaluation/ and tools/ on sys.path)
import eval_company_v10 as runner
import eval_company_versions as step1
import eval_company1000_versions as step2

ROOT = Path(__file__).resolve().parents[1]


def _commit_available():
    """The v10 commit exists in the private development history, not in the public snapshot."""
    git = os.environ.get('LAB_GIT') or shutil.which('git')
    if not git:
        return False
    try:
        return subprocess.run([git, 'cat-file', '-e', runner.COMMIT + '^{commit}'], cwd=ROOT,
                              capture_output=True).returncode == 0
    except OSError:
        return False


class CompanyV10RunnerTests(unittest.TestCase):
    def test_uses_the_v10_commit_and_the_sealed_question_sets(self):
        self.assertEqual(runner.COMMIT, '8b6cc6e5f023cb281139446111c872568ef9593f')
        self.assertEqual(runner.COMPANIES['100']['cases'], step1.CASES)
        self.assertEqual(runner.COMPANIES['1000']['cases'], step2.CASES)
        self.assertEqual(runner.COMPANIES['100']['sample_data'], step1.SAMPLE_DATA)
        self.assertEqual(runner.COMPANIES['1000']['sample_data'], step2.SAMPLE_DATA)

    def test_the_sealed_files_of_both_scale_sets_are_unchanged(self):
        for company in ('100', '1000'):
            manifest = json.loads(runner.COMPANIES[company]['manifest'].read_text(encoding='utf-8'))
            self.assertEqual(runner.fingerprints(company), manifest['fingerprints'], company)

    @unittest.skipUnless(_commit_available(), 'needs git and the v10 commit (private history only)')
    def test_prepared_copy_differs_from_the_commit_only_in_the_data(self):
        with tempfile.TemporaryDirectory() as work:
            code = runner.prepare('100', work)
            self.assertEqual((code / 'sample_data.py').read_text(encoding='utf-8'), step1.SAMPLE_DATA)
            self.assertEqual((code / 'company_100.json').read_bytes(), (ROOT / 'company/company_100.json').read_bytes())
            # no other file of the commit was touched: question_search.py is v10's own
            self.assertIn('def mentions_subject', (code / 'question_search.py').read_text(encoding='utf-8'))
            freeze = json.loads((code / 'config/freeze.json').read_text(encoding='utf-8'))
            self.assertEqual(freeze['software_version'], 'v10-2026-12-14')

    def test_run_refuses_without_record_after_a_run_and_with_overrides(self):
        with tempfile.TemporaryDirectory() as folder:
            record = Path(folder) / 'record.json'
            with mock.patch.object(runner, 'RECORD', record):
                with self.assertRaises(SystemExit):
                    runner.run('100', folder, folder)
                record.write_text(json.dumps({'fingerprints': {c: runner.fingerprints(c) for c in ('100', '1000')},
                                              'trees': {}, 'runs': {'100': {'strict': '1/300'}}}), encoding='utf-8')
                with self.assertRaisesRegex(SystemExit, 'already ran'):
                    runner.run('100', folder, folder)
                with mock.patch.dict(os.environ, {'LAB_OPTIONS': 'extract'}):
                    with self.assertRaisesRegex(SystemExit, 'LAB_'):
                        runner.run('1000', folder, folder)

    def test_record_states_that_the_questions_are_not_new_for_v10(self):
        self.assertIn('not new', runner.CAVEAT)


if __name__ == '__main__':
    unittest.main()
