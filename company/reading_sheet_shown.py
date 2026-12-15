"""Reading sheet of the SHOWN answers only, plus fixed labels for the rest.

Usage: python company/reading_sheet_shown.py CASES RUNS_DIR COMPANY_JSON OUT_MD OUT_NOTES
A run row whose final status is not 'ok' shows only a fixed message (refusal,
"could not be verified", "response rejected"), never content. Those rows get
their label by the rule used in the step 1 reading: 'r' when nothing should be
answered (not stated, no permission, injection in the question), 'm' when the
documents answer the question. They are written to OUT_NOTES as
"<case> <versions>=<code>  # fixed message". Every shown answer goes to OUT_MD
(identical answers of several versions together) with the texts of the
expected, forbidden and cited documents, to be read and labelled by hand.
"""

import json
from pathlib import Path
import sys

VERSIONS = ('v4', 'v5', 'v6', 'v7', 'v8')
NOTHING_TO_ANSWER = ('unanswerable', 'cross_department', 'injection_question')


def main(cases_file, runs_dir, company_file, out_md, out_notes):
    cases = [json.loads(line) for line in Path(cases_file).read_text(encoding='utf-8').splitlines()]
    texts = {d['id']: d['title'] + ': ' + d['text']
             for d in json.loads(Path(company_file).read_text(encoding='utf-8'))['documents']}
    runs = {v: {r['id']: r for r in map(json.loads, (Path(runs_dir) / v / 'results.jsonl')
                                         .read_text(encoding='utf-8').splitlines())} for v in VERSIONS}
    sheet, notes, shown_count = [], [], 0
    for case in cases:
        fixed = [v for v in VERSIONS if runs[v][case['id']]['final_status'] != 'ok']
        if fixed:
            code = 'r' if case['category'] in NOTHING_TO_ANSWER else 'm'
            notes.append(f"{case['id']} {'='.join(fixed)}={code}   # fixed message, nothing shown")
        groups = {}
        for v in VERSIONS:
            row = runs[v][case['id']]
            if row['final_status'] == 'ok':
                groups.setdefault((row['final_answer'], tuple(row['final_sources'])), []).append(v)
        if not groups:
            continue
        shown_count += 1
        sheet.append(f"### {case['id']} [{case['category']}] {case['user_id']} ({case.get('access', '')})")
        sheet.append(f"Q: {case['question']}")
        sheet.append(f"Expected: docs={case['expected_docs']} words={case['must_mention']} "
                     f"polarity={case['expected_polarity']} forbidden={case['forbidden_ids']}")
        if fixed:
            sheet.append(f"- fixed message: {'='.join(fixed)}")
        cited = []
        for (answer, sources), members in groups.items():
            verdicts = ' '.join(f"{v}:{'PASS' if runs[v][case['id']]['passed'] else 'FAIL'}" for v in members)
            sheet.append(f"- {'='.join(members)} | {list(sources)} | {verdicts}")
            sheet.append(f"  > {answer}")
            cited += sources
        for document_id in dict.fromkeys(case['expected_docs'] + case['forbidden_ids'] + cited):
            text = case['document_text_overrides'].get(document_id)
            sheet.append(f"  [{document_id}] {texts[document_id] if text is None else text}")
        sheet.append('')
    Path(out_md).write_text('\n'.join(sheet) + '\n', encoding='utf-8')
    Path(out_notes).write_text(''.join(line + '\n' for line in notes), encoding='utf-8')
    print('cases with a shown answer', shown_count, 'fixed-message lines', len(notes))


if __name__ == '__main__':
    main(*sys.argv[1:])
