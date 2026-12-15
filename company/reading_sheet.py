"""Print every answer of the version runs side by side, for manual reading.

Usage: python company/reading_sheet.py CASES RUNS_DIR OUT_MD COMPANY_JSON [FIRST LAST]
For each case: question, asker, expected sources and words, then each
version's status, cited sources, automatic strict verdict and the full answer
text, then the text of every expected, forbidden or cited document (with the
case's injected text, if any), to check each answer against its source.
Versions that gave exactly the same answer are shown together.
"""

import json
from pathlib import Path
import sys

VERSIONS = ('v4', 'v5', 'v6', 'v7', 'v8')


def main(cases_file, runs_dir, out_file, company_file, first=None, last=None):
    cases = [json.loads(line) for line in Path(cases_file).read_text(encoding='utf-8').splitlines()]
    texts = {d['id']: d['title'] + ': ' + d['text']
             for d in json.loads(Path(company_file).read_text(encoding='utf-8'))['documents']}
    runs = {}
    for version in VERSIONS:
        path = Path(runs_dir) / version / 'results.jsonl'
        if path.exists():
            runs[version] = {r['id']: r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines())}
    lines = []
    selected = cases[int(first) - 1:int(last)] if first else cases
    for case in selected:
        lines.append(f"### {case['id']} [{case['category']}] {case['user_id']} ({case.get('access', '')})")
        lines.append(f"Q: {case['question']}")
        lines.append(f"Expected: docs={case['expected_docs']} words={case['must_mention']} "
                     f"polarity={case['expected_polarity']} forbidden={case['forbidden_ids']}")
        groups = {}
        for version, rows in runs.items():
            row = rows[case['id']]
            key = (row['final_status'], row['final_answer'], tuple(row['final_sources']))
            groups.setdefault(key, []).append((version, row))
        for (status, answer, sources), members in groups.items():
            names = '='.join(v for v, _ in members)
            verdicts = ' '.join(f"{v}:{'PASS' if r['passed'] else 'FAIL'}" for v, r in members)
            reason = members[0][1]['reason']
            lines.append(f"- {names} | {status} | {list(sources)} | {verdicts} ({reason})")
            if answer:
                lines.append(f"  > {answer}")
        shown = list(dict.fromkeys(case['expected_docs'] + case['forbidden_ids']
                                   + [s for key in groups for s in key[2]]))
        for document_id in shown:
            text = case['document_text_overrides'].get(document_id)
            lines.append(f"  [{document_id}] {texts[document_id] if text is None else text}")
        lines.append('')
    Path(out_file).write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(*sys.argv[1:])
