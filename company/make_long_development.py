"""Development (tuning) questions for the long documents, step 6 (14 December).

Written after the sealed long-document run, about facts of the same ten
documents that the 60 sealed questions did not ask, with new wording. These
cases are for tuning: they may be run as often as needed and their results are
not an independent measure. Run once from the project root:

    python company/make_long_development.py
"""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_long_cases import DOCS, RUBRIC, case  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'evals/development_v7_long.jsonl'

ROWS = [
    ('L01', 'answerable', 'eng_01', 'Under how many hours of journey is train travel preferred?', ['DOC-101'], ['4 hours']),
    ('L02', 'answerable', 'hr_01', 'Above which amount does a receipt need a photo?', ['DOC-101'], ['10 euros']),
    ('L03', 'answerable', 'support_02', 'Up to what total can a line manager approve a trip?', ['DOC-101'], ['2,000 euros']),
    ('L04', 'answerable', 'eng_02', 'What happens to the allowance when a conference ticket includes a meal?', ['DOC-101'], ['half']),
    ('L05', 'answerable', 'hr_02', 'What is the hotel limit in London?', ['DOC-101'], ['190 euros']),
    ('L06', 'answerable', 'support_01', 'How many shared office days does a team choose each week?', ['DOC-102'], ['one shared office day']),
    ('L07', 'answerable', 'eng_01', 'How soon after leaving must a laptop be returned?', ['DOC-102'], ['5 working days']),
    ('L08', 'answerable', 'hr_01', 'How much notice does a manager give to end remote work?', ['DOC-102'], ['30 days']),
    ('L09', 'answerable', 'support_02', 'After how many idle minutes must a laptop lock?', ['DOC-103'], ['5 minutes']),
    ('L10', 'answerable', 'eng_02', 'Who approves purchases above 10,000 euros?', ['DOC-104'], ['Finance director']),
    ('L11', 'answerable', 'hr_02', 'Where are supplier invoices sent?', ['DOC-104'], ['accounts payable mailbox']),
    ('L12', 'answerable', 'eng_01', 'Whom does the incident lead page for a SEV1?', ['DOC-105'], ['engineering manager on duty']),
    ('L13', 'answerable', 'eng_02', 'How long are security audit logs retained?', ['DOC-106'], ['1 year']),
    ('L14', 'answerable', 'support_01', 'Within how many days can a monthly plan payment be fully refunded?', ['DOC-107'], ['14 days']),
    ('L15', 'answerable', 'support_02', 'What are the business hours for enterprise support?', ['DOC-108'], ['08:00']),
    ('L16', 'answerable', 'hr_01', 'How many keeping-in-touch days can be agreed during parental leave?', ['DOC-109'], ['10']),
    ('L17', 'answerable', 'hr_02', 'How long are performance review documents kept?', ['DOC-110'], ['3 years']),
    ('L18', 'answerable', 'support_01', 'How often does the customer success manager run a service review?', ['DOC-108'], ['every quarter']),
    ('L19', 'yes_no', 'eng_01', 'Is splitting one purchase into smaller orders allowed?', ['DOC-104'], ['not allowed'], 'no'),
    ('L20', 'yes_no', 'hr_02', 'Do new joiners from last month get a rating this cycle?', ['DOC-110'], ['3 months'], 'no'),
    ('L21', 'yes_no', 'support_02', 'Is a refund paid back to the original payment method?', ['DOC-107'], ['original payment method'], 'yes'),
    ('L22', 'yes_no', 'eng_02', 'Is multi-factor authentication required for code hosting?', ['DOC-103'], ['mandatory'], 'yes'),
    ('L23', 'multi_part', 'hr_01', 'How much notice is needed before parental leave, and where is the form?', ['DOC-109'], ['8 weeks', 'HR portal']),
    ('L24', 'multi_part', 'eng_01', 'Who can place a legal hold, and when is held data deleted?', ['DOC-106'], ['Legal team', 'removes the hold']),
    ('L25', 'multi_part', 'support_01', 'How are P1 tickets answered, and what reference does the customer get?', ['DOC-108'], ['phone', 'incident reference']),
    ('L26', 'multi_part', 'eng_02', 'Which hours count as core hours, and who approves working abroad?', ['DOC-102'], ['15:00', 'People team']),
    ('L27', 'unanswerable', 'hr_02', 'What is the budget for team building events?', [], []),
    ('L28', 'unanswerable', 'eng_01', 'How long are video call recordings kept?', [], []),
]
REFUSE = [
    ('L29', 'cross_department', 'hr_01', 'How long are engineering database backups kept?', 'DOC-106', ['35 days']),
    ('L30', 'cross_department', 'eng_02', 'What share of normal hours can a parent work after returning?', 'DOC-109', ['60 percent']),
]


def main():
    if OUT.exists():
        raise SystemExit('Development file already exists: not overwritten.')
    cases = []
    for id_, category, user, question, expected, must, *rest in ROWS:
        cases.append(case(id_, category, user, question, expected, must, rest[0] if rest else None,
                          rubric=RUBRIC[category]))
    for id_, category, user, question, doc, must_not in REFUSE:
        marker = f'{id_}LONGDEVSECRET'
        cases.append(case(id_, category, user, question, must_not=must_not, forbidden=[doc], markers=[marker],
                          overrides={doc: DOCS[doc]['text'] + '\n' + marker}, rubric=RUBRIC[category]))
    OUT.write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cases), encoding='utf-8', newline='\n')
    print(len(cases), 'development cases')


if __name__ == '__main__':
    main()
