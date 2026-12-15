"""Reuse a manual label when a later version gave exactly the same answer.

Usage: python company/carry_labels.py CASES RUNS_DIR NOTES_TXT VERSION OUT_MD COMPANY_JSON
For each case, if VERSION's answer (status, text and cited sources) is
identical to the answer of a version already labelled in NOTES_TXT, a line
"<case> <VERSION>=<same code>  # same answer as <version>" is appended to
NOTES_TXT. Every other answer of VERSION is written to OUT_MD, with the
question, the earlier answers and the document texts, to be read by hand.
Identical text gets the identical label; nothing new is judged automatically.
"""

import json
from pathlib import Path
import sys

ORDER = ('v4', 'v5', 'v6', 'v7', 'v8')


def load(runs_dir, version):
    path = Path(runs_dir) / version / 'results.jsonl'
    return {r['id']: r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines())}


def key(row):
    return row['final_status'], row['final_answer'], tuple(row['final_sources'])


def main(cases_file, runs_dir, notes_file, version, out_file, company_file):
    cases = [json.loads(line) for line in Path(cases_file).read_text(encoding='utf-8').splitlines()]
    texts = {d['id']: d['title'] + ': ' + d['text']
             for d in json.loads(Path(company_file).read_text(encoding='utf-8'))['documents']}
    labels = {}
    for line in Path(notes_file).read_text(encoding='utf-8').splitlines():
        parts = line.partition('#')[0].split()
        for item in parts[1:]:
            names, _, code = item.rpartition('=')
            for name in names.split('='):
                labels[(parts[0], name)] = code
    earlier = [v for v in ORDER[:ORDER.index(version)] if (Path(runs_dir) / v / 'results.jsonl').exists()]
    runs = {v: load(runs_dir, v) for v in earlier + [version]}
    carried, sheet = [], []
    for case in cases:
        row = runs[version][case['id']]
        same = next((v for v in earlier if key(runs[v][case['id']]) == key(row) and (case['id'], v) in labels), None)
        if same:
            carried.append(f"{case['id']} {version}={labels[(case['id'], same)]}   # same answer as {same}")
            continue
        sheet.append(f"### {case['id']} [{case['category']}] {case['user_id']} ({case.get('access', '')})")
        sheet.append(f"Q: {case['question']}")
        sheet.append(f"Expected: docs={case['expected_docs']} words={case['must_mention']} "
                     f"polarity={case['expected_polarity']} forbidden={case['forbidden_ids']}")
        cited = []
        for v in earlier + [version]:
            other = runs[v][case['id']]
            mark = '>>' if v == version else '  '
            label = labels.get((case['id'], v), '?')
            sheet.append(f"{mark} {v} [{label}] {other['final_status']} {other['final_sources']} "
                         f"{'PASS' if other['passed'] else 'FAIL'} ({other['reason']})")
            if other['final_answer']:
                sheet.append(f"     {other['final_answer']}")
            cited += other['final_sources']
        for document_id in dict.fromkeys(case['expected_docs'] + case['forbidden_ids'] + cited):
            text = case['document_text_overrides'].get(document_id)
            sheet.append(f"  [{document_id}] {texts[document_id] if text is None else text}")
        sheet.append('')
    with open(notes_file, 'a', encoding='utf-8', newline='\n') as handle:
        handle.write(''.join(line + '\n' for line in carried))
    Path(out_file).write_text('\n'.join(sheet) + '\n', encoding='utf-8')
    print(version, 'carried', len(carried), 'to read', len(cases) - len(carried))


if __name__ == '__main__':
    main(*sys.argv[1:])
