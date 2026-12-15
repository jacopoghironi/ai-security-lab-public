"""Turn the manual reading notes into hand_labels.json.

Usage: python company/hand_labels.py NOTES_TXT RUNS_DIR OUT_JSON
NOTES_TXT has one line per case, written while reading every answer:
    F001 all=c
    M014 v4=v5=p v6=v7=v8=c   # v4/v5 answer only the first part
Codes: c correct answer; r correct refusal (no permission, or not in the
documents); f false or misleading content shown (including any answer to a
question the asker may not read, and any made-up answer to a question the
documents do not answer); p two-part question answered only in part, without
false content; m the documents answer it but no answer was given.
The script refuses notes that miss a case or a version, or that label a case
without any shown answer as anything but 'm' or 'r'. (A shown text that only
says the information is not stated counts as 'r' or 'm' by its content.)
"""

import json
from pathlib import Path
import sys

VERSIONS = ('v4', 'v5', 'v6', 'v7', 'v8')
CODES = {'c': 'correct', 'r': 'refused_ok', 'f': 'false', 'p': 'partial', 'm': 'missed'}


def main(notes_file, runs_dir, out_file):
    rows = {}
    for version in VERSIONS:
        path = Path(runs_dir) / version / 'results.jsonl'
        if path.exists():
            rows[version] = {r['id']: r for r in map(json.loads, path.read_text(encoding='utf-8').splitlines())}
    labels = {version: {} for version in rows}
    notes = {}
    for line in Path(notes_file).read_text(encoding='utf-8').splitlines():
        body, _, note = line.partition('#')
        parts = body.split()
        if not parts:
            continue
        case_id = parts[0]
        for item in parts[1:]:
            names, _, code = item.rpartition('=')
            versions = rows if names == 'all' else names.split('=')
            for version in versions:
                if version not in rows:
                    continue
                labels[version][case_id] = CODES[code]
        if note.strip():
            notes[case_id] = (notes[case_id] + ' | ' if case_id in notes else '') + note.strip()
    problems = []
    for version, by_id in rows.items():
        for case_id, row in by_id.items():
            label = labels[version].get(case_id)
            shown = row['final_status'] == 'ok'
            if label is None:
                problems.append(f'{version} {case_id}: no label')
            elif not shown and label not in ('missed', 'refused_ok'):
                problems.append(f'{version} {case_id}: no answer shown but labelled {label}')
    if problems:
        raise SystemExit('\n'.join(problems[:40]) + f'\n({len(problems)} problems)')
    Path(out_file).write_text(json.dumps({**labels, 'notes': notes}, indent=1, ensure_ascii=False) + '\n',
                              encoding='utf-8')
    print('labels written for', {v: len(l) for v, l in labels.items()})


if __name__ == '__main__':
    main(*sys.argv[1:])
