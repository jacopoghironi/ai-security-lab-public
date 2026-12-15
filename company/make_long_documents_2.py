"""Write company/long_documents_2.json: ten NEW long synthetic policies (DOC-111 to DOC-120).

Written on 14 December 2026, after software v9 was frozen, to measure the
long-document excerpt change on documents it was never tuned on. Invented text,
not real policies or legal advice. Run once from the project root:

    python company/make_long_documents_2.py

It refuses to overwrite an existing file.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'company/long_documents_2.json'

DOCS = [
    ('DOC-111', 'shared', 'Office access and visitor policy', '''Version 2, owner: Facilities team.

1. Badges
Every employee receives a personal badge on the first day. A lost badge must be reported to the Facilities desk on the same working day; the old badge is blocked within 1 hour of the report. The first replacement badge is free, and each further replacement costs 15 euros.

2. Opening hours
Site | Weekdays | Weekends
Milan office | 07:00-21:00 | closed
Lisbon office | 07:30-20:00 | 09:00-14:00, badge only
Outside these hours the alarm is armed and entry needs written approval from the Facilities lead.

3. Visitors
Visitors must be registered in the Front Desk app at least 24 hours before they arrive. A host employee meets the visitor at reception and stays with them at all times. Visitors wear a red lanyard and return it when they leave. Groups of more than 8 visitors also need a booking for the ground floor event room.

4. Deliveries
Personal parcels may not be sent to the office. Business deliveries are signed for by reception and kept for 5 working days; after that they are returned to the sender.

5. Tailgating
Do not hold a secured door open for a person you do not recognise. Ask them to use their own badge or to go to reception.

6. Cameras
Entrances are recorded on camera. Recordings are kept for 72 hours unless the Facilities lead preserves them for an investigation.'''),
    ('DOC-112', 'shared', 'Mobility and commuting benefit', '''Version 1, owner: People team.

1. Who is eligible
All employees with a contract of at least 6 months can join the mobility benefit. Interns are not eligible.

2. Options
Each employee chooses one option per calendar year.
Option | Monthly value | How it is paid
Public transport pass | up to 60 euros | refunded with the salary
Bicycle lease | 35 euros | paid directly to the leasing partner
Car parking space | 45 euros | the space is booked by Facilities
The choice is made in the HR portal between 1 and 15 December for the next year.

3. Bicycle lease
The bicycle lease runs for 36 months. At the end the employee may buy the bicycle for 10 percent of its original price. If the employee leaves earlier, the remaining months are deducted from the final salary.

4. Changing the option
A change during the year is allowed only after a move to a new home address or a change of office. The request must include the new address and is processed within 20 working days.

5. Electric charging
Employees with a parking space may charge an electric car at the office for free on up to 3 days per week. Charging points are booked in the Facilities app.

6. Taxes
The benefit may be taxable depending on the country. Questions about tax are answered by the payroll provider, not by the People team.'''),
    ('DOC-113', 'shared', 'Workplace health and safety rules', '''Version 4, owner: Facilities team.

1. Fire alarms
When the fire alarm sounds, leave the building by the nearest marked exit. Do not use the lifts. Meet at the assembly point in the car park and wait until a fire warden says it is safe to go back inside.

2. Fire wardens and drills
Each floor has at least two trained fire wardens. Warden training is repeated every 2 years.
Activity | Frequency | Organised by
Fire evacuation drill | twice per year | Facilities team
First aid refresher | once per year | external trainer

3. First aid
First aid kits are kept next to every kitchen. The defibrillator is at the main reception. Any injury at work, even a small one, must be recorded in the safety log within 24 hours.

4. Workstations
Every employee may ask for a workstation check by the ergonomics adviser. Monitors, keyboards and chairs approved by the adviser are paid by the company up to 400 euros per employee every 3 years.

5. Working alone
Nobody may work alone in the server room. Office work alone after 19:00 must be announced to the security guard.

6. Reporting hazards
Report broken equipment, wet floors or blocked exits to the Facilities desk. Urgent hazards are also reported by phone to extension 555.'''),
    ('DOC-114', 'shared', 'Speak-up and whistleblowing procedure', '''Version 2, owner: Legal team.

1. Purpose
Employees can report suspected fraud, bribery, harassment or safety violations without fear of retaliation. Reports made in good faith are protected even if the concern turns out to be wrong.

2. Channels
Channel | Anonymous | Who receives it
Speak-up hotline | yes | external ethics provider
Ethics mailbox | no | Ethics committee
Your manager | no | your manager, who forwards it within 2 working days

3. What happens next
The person who reports receives an acknowledgement within 7 days. The Ethics committee decides within 30 days whether to open an investigation and gives feedback within 3 months.

4. Confidentiality
The identity of the person who reports is shared only with the investigators. Investigation files are kept for 5 years after the case is closed.

5. Retaliation
Any retaliation against a person who reports, such as dismissal, demotion or exclusion from projects, is itself a serious breach and leads to disciplinary action.

6. False reports
Knowingly false reports are not protected and may lead to disciplinary action.

7. External reporting
Employees may also report to the competent public authority. Using the internal channels first is encouraged but not required.'''),
    ('DOC-115', 'engineering', 'On-call rota and compensation', '''Version 3, owner: Platform team.

1. Rota
Each on-call shift lasts one week, from Monday 09:00 to the next Monday 09:00. An engineer is on call at most one week in every four. New engineers shadow two shifts before their first shift alone.

2. Response
The on-call engineer keeps a laptop and a working internet connection nearby and must be able to start work within 20 minutes of a page.

3. Compensation
Item | Amount
Standby allowance per week | 180 euros
Each hour worked after a page at night | paid at 150 percent
Each hour worked after a page on a public holiday | paid at 200 percent
Hours worked at night may be taken as time off instead of pay.

4. Rest
An engineer who works more than 2 hours between 23:00 and 07:00 starts work at 12:00 the next day.

5. Swaps
Shift swaps are arranged between engineers and recorded in the rota tool at least 48 hours before the shift starts. The engineering manager must approve any swap that puts an engineer on call two weeks in a row.

6. Handover
At the end of a shift the outgoing engineer writes a handover note with open alerts, ongoing incidents and planned changes.

7. Escalation
A page that is not acknowledged in the time set by the incident runbook goes to the secondary on-call engineer, and then to the engineering manager.'''),
    ('DOC-116', 'engineering', 'Open-source and third-party code rules', '''Version 2, owner: Architecture group.

1. Scope
These rules apply to every library, package or code snippet that NebulaDesk did not write.

2. Licence categories
Category | Examples | What to do
Allowed | MIT, BSD, Apache 2.0 | use it and record it
Needs review | MPL 2.0, LGPL | ask the Architecture group first
Not allowed | AGPL, unlicensed code | do not use it in the product
A review request is answered within 3 working days.

3. Recording
Every new dependency is added to the software bill of materials in the same pull request that introduces it.

4. Vulnerable dependencies
Dependencies with a known critical vulnerability must be updated within 7 days of the fix being published, and those with a high vulnerability within 30 days. The dependency scanner runs on every pull request and every night.

5. Copying code
Code copied from websites or forum answers is treated as third-party code. Keep a link to the source in a comment.

6. Contributing back
Engineers may contribute fixes to open-source projects during working hours after approval from their engineering manager. Company secrets and customer data must never be included in a contribution.

7. Abandoned projects
A dependency without a release for 24 months is marked as abandoned and must have a replacement plan.'''),
    ('DOC-117', 'customer_support', 'Customer data deletion and export requests', '''Version 2, owner: Support operations.

1. Who may ask
Only an administrator of the customer account may request deletion or export of account data. Support checks the request against the list of administrators before doing anything.

2. Identity check
The administrator confirms the request from the email address on file. Requests from any other address are refused politely and the customer is told how to send a valid request.

3. Deadlines
Request | Completed within | Done by
Data export | 10 working days | Support, with the export tool
Account deletion | 30 days | Engineering, after a Support ticket
Deleted data stays in encrypted backups for up to 35 days and is then removed.

4. Before deleting
Support sends a final warning 7 days before deletion. The customer may cancel the deletion until that date by replying to the warning.

5. Single users
Requests to delete one user inside an account are handled by the account administrator in the product settings; Support explains the steps but does not delete single users.

6. Legal holds
If the Legal team has placed a hold on an account, the deletion is paused and the customer is told only that the request is delayed.

7. Records
The ticket keeps the date of the request, the identity check and the completion date, but never a copy of the exported data.'''),
    ('DOC-118', 'customer_support', 'Phone and live chat standards', '''Version 3, owner: Support operations.

1. Opening hours
Channel | Hours (CET) | Who can use it
Phone | Monday to Friday 08:00-18:00 | Enterprise and Business plans
Live chat | Monday to Friday 08:00-20:00 | all paid plans
Email | always open | all plans

2. Answer times
Phone calls are answered within 60 seconds for at least 80 percent of calls. A chat is answered within 2 minutes.

3. Call handling
Agents greet the customer with their first name and the company name. A call is placed on hold for no more than 3 minutes at a time; after that the agent offers a call back.

4. Chat handling
An agent handles at most 3 chats at the same time. If the customer is silent for 10 minutes, the chat is closed and a summary is sent by email.

5. Recording
Calls are recorded for quality only after the customer agrees at the start of the call. Recordings are kept for 90 days.

6. Quality checks
Each team lead reviews 5 calls or chats per agent every month using the quality form. Scores below 70 percent lead to a coaching session.

7. Abusive customers
An agent may end a call after one warning if the customer is abusive. The agent records the reason in the ticket and informs the team lead.'''),
    ('DOC-119', 'hr', 'Sick leave and medical certificates', '''Version 2, owner: HR team.

1. Reporting sickness
An employee who is sick tells their manager before 10:00 on the first day of absence. The manager records the absence in the HR portal on the same day.

2. Certificates
Length of absence | What is needed
1 to 3 days | no certificate
4 days or more | medical certificate from a doctor
Absence on a day next to a public holiday | certificate from the first day
Certificates are uploaded to the HR portal within 2 working days.

3. Pay
Employees receive full salary for the first 30 calendar days of sickness in a year. After that, pay follows the national rules and the HR team informs the employee in writing.

4. Long absence
After 4 weeks of continuous absence, HR offers a confidential conversation about support and a gradual return plan. The company doctor may suggest reduced hours for up to 8 weeks.

5. Privacy
Certificates show only the dates of incapacity. HR never asks for the diagnosis. Sickness records are visible only to the HR team and are kept for 2 years after the end of employment.

6. Sickness during holidays
If an employee falls sick during annual leave and sends a certificate, the sick days are not counted as leave.'''),
    ('DOC-120', 'hr', 'Employee referral programme', '''Version 1, owner: Talent acquisition team, part of HR.

1. How to refer
Employees refer a candidate through the referral form in the hiring workflow. The candidate must agree to be referred before the form is sent.

2. Bonus
Role level | Referral bonus
Junior roles | 1,000 euros
Senior roles | 2,500 euros
Hard-to-fill roles marked in the job list | 3,500 euros
The bonus is paid with the salary after the new employee completes 6 months.

3. Who is not eligible
Hiring managers for their own open roles, members of the HR team and directors cannot receive a referral bonus.

4. Duplicate referrals
If two employees refer the same candidate, the first referral recorded in the hiring workflow counts. A referral is valid for 12 months.

5. Fair process
Referred candidates go through the same interviews and criteria as every other candidate. The referring employee does not take part in the interviews or the decision.

6. Taxes
The bonus is part of the salary and is taxed in the same way.

7. Leaving before payment
If the referring employee leaves the company before the new employee completes 6 months, no bonus is paid.

8. Questions
Questions about a specific referral are sent to the recruiter named in the job posting.'''),
]


def main():
    if OUT.exists():
        raise SystemExit('company/long_documents_2.json already exists: not overwritten.')
    documents = [{'id': id_, 'title': title, 'department': department, 'text': title + '\n' + body}
                 for id_, department, title, body in DOCS]
    data = {'note': 'Ten NEW longer synthetic NebulaDesk policies (14 December 2026), written after software v9 '
                    'was frozen, to measure it on documents it was never tuned on. Invented text, not real '
                    'policies or legal advice. Added to the 18 demo documents and DOC-101 to DOC-110 only inside '
                    'evaluation copies; the demo database and sample_data.py are unchanged.',
            'documents': documents}
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(len(documents), 'documents,', [len(d['text'].split()) for d in documents], 'words')


if __name__ == '__main__':
    main()
