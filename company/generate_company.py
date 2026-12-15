"""Generate the synthetic 100-employee NebulaDesk company (step 1 of the scale plan).

Deterministic: a fixed seed, no network, no model. Run from the project root:
    python company/generate_company.py
It writes company/company_100.json: 100 users in 6 departments and 500
documents (the 18 original demo documents plus 482 generated ones). Each
generated document is built from a topic template and one unit (a service,
office, region, ...); its facts are drawn from small value lists, so many
documents look alike and differ only in their facts. That is deliberate: the
main error of the assistant is choosing a similar but wrong document.

Every name, value and procedure is invented. The 'facts', 'topic' and 'unit'
fields are kept for writing evaluation questions; they are never loaded into
the application database (company_data.load_company drops them).
"""

import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sample_data import DOCUMENTS as DEMO_DOCUMENTS, USERS as DEMO_USERS  # noqa: E402

SEED = 20261213
OUTPUT = Path(__file__).resolve().parent / 'company_100.json'

USER_COUNTS = {'engineering': 20, 'customer_support': 18, 'hr': 14, 'sales': 18, 'legal': 14, 'operations': 16}
USER_PREFIX = {'engineering': 'eng', 'customer_support': 'support', 'hr': 'hr', 'sales': 'sales',
               'legal': 'legal', 'operations': 'ops'}
# Generated documents per department (the 18 demo documents come on top).
DOCUMENT_COUNTS = {'shared': 64, 'engineering': 68, 'customer_support': 68, 'hr': 68, 'sales': 71,
                   'legal': 71, 'operations': 72}

WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
TIMES = ['9:00', '10:30', '11:00', '14:00', '15:30', '16:00']
HOURS = [2, 4, 6, 8, 12, 24, 48]
DAYS = [2, 3, 5, 7, 10, 14, 21, 30]
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']
AMOUNTS = [500, 1000, 2000, 5000, 10000, 25000]
PERCENTS = [5, 10, 15, 20, 25, 30]
YEARS = [2, 3, 5, 7, 10]
COUNTS = [2, 3, 4, 5, 6]
FLOORS = ['ground floor', 'first floor', 'second floor', 'third floor', 'fourth floor']

POOLS = {
    'weekday': WEEKDAYS, 'time': TIMES, 'hours': HOURS, 'days': DAYS, 'month': MONTHS, 'amount': AMOUNTS,
    'percent': PERCENTS, 'years': YEARS, 'count': COUNTS, 'floor': FLOORS,
    'eng_role': ['team lead', 'engineering manager', 'security lead', 'platform lead', 'service owner',
                 'quality lead'],
    'eng_place': ['team wiki', 'release tracker', 'engineering forum', 'service dashboard', 'change log'],
    'eng_tool': ['pager rota', 'alert console', 'status board', 'incident tracker'],
    'support_role': ['shift lead', 'support manager', 'escalation lead', 'account manager', 'quality coach',
                     'regional lead'],
    'support_place': ['ticket queue', 'support wiki', 'knowledge base', 'shift log', 'customer portal'],
    'hr_role': ['HR partner', 'line manager', 'payroll officer', 'HR director', 'people coordinator',
                'country manager'],
    'hr_place': ['HR portal', 'people handbook', 'benefits page', 'onboarding checklist', 'HR service desk'],
    'sales_role': ['sales manager', 'regional director', 'deal desk lead', 'finance partner', 'sales director',
                   'account executive'],
    'sales_place': ['CRM', 'deal room', 'sales wiki', 'pipeline report', 'forecast sheet'],
    'legal_role': ['legal counsel', 'general counsel', 'contract manager', 'privacy officer', 'chief executive',
                   'finance director'],
    'legal_place': ['contract register', 'legal drive', 'signature tool', 'clause library', 'matter tracker'],
    'ops_role': ['office manager', 'IT coordinator', 'facilities lead', 'operations director', 'procurement lead',
                 'asset manager'],
    'ops_place': ['asset register', 'operations portal', 'request form', 'inventory sheet', 'service catalog'],
    'office_role': ['office host', 'reception team', 'site coordinator', 'safety warden', 'building manager'],
}

# Each topic: title template, sentence templates, facts (slot -> pool) and, for
# question writing, the words of each fact ('mention' defaults to the value).
TOPICS = {
    'shared': {
        'units': ['Milan', 'Berlin', 'Lisbon', 'Dublin', 'Warsaw', 'Madrid', 'Vienna', 'Prague'],
        'topics': {
            'office_hours': ('{unit} office opening hours', [
                'The {unit} office opens at {time} on working days.',
                'On {weekday} the {unit} office closes early for building maintenance.',
                'Questions about access go to the {office_role}.'],
                {'time': 'time', 'weekday': 'weekday', 'office_role': 'office_role'}),
            'visitors': ('{unit} office visitor rules', [
                'Visitors to the {unit} office are registered by the {office_role} at least {days} days in advance.',
                'A visitor badge is collected at the reception on the {floor}.',
                'Visitors are accompanied by their host at all times.'],
                {'office_role': 'office_role', 'days': 'days', 'floor': 'floor'}),
            'desks': ('{unit} office desk booking', [
                'Desks in the {unit} office are booked up to {days} days ahead.',
                'Quiet desks are on the {floor}.',
                'A desk not used by {time} is released to other colleagues.'],
                {'days': 'days', 'floor': 'floor', 'time': 'time'}),
            'events': ('{unit} office social events', [
                'The {unit} office holds a team breakfast every {weekday}.',
                'The summer party of the {unit} office takes place in {month}.',
                'Event ideas are sent to the {office_role}.'],
                {'weekday': 'weekday', 'month': 'month', 'office_role': 'office_role'}),
            'it_desk': ('{unit} office IT help desk', [
                'The IT help desk in the {unit} office is on the {floor}.',
                'Walk-in help is available every {weekday} from {time}.',
                'Lost laptops are reported within {hours} hours.'],
                {'floor': 'floor', 'weekday': 'weekday', 'time': 'time', 'hours': 'hours'}),
            'safety': ('{unit} office health and safety', [
                'The first aid kit of the {unit} office is kept on the {floor}.',
                'A fire drill is held every year in {month}.',
                'Hazards are reported to the {office_role}.'],
                {'floor': 'floor', 'month': 'month', 'office_role': 'office_role'}),
            'travel': ('Travelling to the {unit} office', [
                'Colleagues visiting the {unit} office book travel at least {days} days in advance.',
                'Guest parking at the {unit} office is limited to {count} cars per day.',
                'The {office_role} shares directions with new visitors.'],
                {'days': 'days', 'count': 'count', 'office_role': 'office_role'}),
            'kitchen': ('{unit} office kitchen and cleaning', [
                'The kitchen of the {unit} office is on the {floor}.',
                'Fridges are emptied every {weekday} afternoon.',
                'Cleaning requests go to the {office_role}.'],
                {'floor': 'floor', 'weekday': 'weekday', 'office_role': 'office_role'}),
        },
    },
    'engineering': {
        'units': ['Billing', 'Search', 'Notifications', 'Reporting', 'Identity', 'Mobile', 'Analytics',
                  'Export', 'Scheduler', 'Integrations', 'Storage', 'Checkout'],
        'topics': {
            'release': ('{unit} service release procedure', [
                'Releases of the {unit} service need approval from the {eng_role}.',
                'Deployments of the {unit} service happen on {weekday} after {time}.',
                'The previous version of {unit} stays ready for {hours} hours after a deployment.',
                'Release notes for {unit} are posted on the {eng_place}.'],
                {'eng_role': 'eng_role', 'weekday': 'weekday', 'time': 'time', 'hours': 'hours',
                 'eng_place': 'eng_place'}),
            'oncall': ('{unit} service on-call rota', [
                'The {unit} on-call shift lasts {days} days.',
                'Alerts for {unit} reach the engineer on call through the {eng_tool}.',
                'An alert for {unit} must be acknowledged within {hours} hours at most.',
                'The {eng_role} plans the {unit} rota.'],
                {'days': 'days', 'eng_tool': 'eng_tool', 'hours': 'hours', 'eng_role': 'eng_role'}),
            'incident_review': ('{unit} service incident review', [
                'Every {unit} incident is reviewed within {days} days.',
                'The {eng_role} chairs the {unit} incident review.',
                'Follow-up tasks from {unit} reviews are tracked on the {eng_place}.'],
                {'days': 'days', 'eng_role': 'eng_role', 'eng_place': 'eng_place'}),
            'access_review': ('{unit} service access review', [
                'Access to the {unit} production systems is reviewed every {month}.',
                'The {eng_role} approves new access to {unit}.',
                'Unused {unit} accounts are removed after {days} days.'],
                {'month': 'month', 'eng_role': 'eng_role', 'days': 'days'}),
            'dependencies': ('{unit} service dependency updates', [
                'Libraries used by {unit} are updated every {weekday}.',
                'A security fix for {unit} is applied within {hours} hours.',
                'The {eng_role} accepts major version upgrades for {unit}.'],
                {'weekday': 'weekday', 'hours': 'hours', 'eng_role': 'eng_role'}),
            'db_changes': ('{unit} service database changes', [
                'Database changes for {unit} are tested on a copy at least {days} days before release.',
                'The {eng_role} reviews every {unit} schema change.',
                'Each {unit} database change has a written undo step on the {eng_place}.'],
                {'days': 'days', 'eng_role': 'eng_role', 'eng_place': 'eng_place'}),
        },
    },
    'customer_support': {
        'units': ['Billing', 'Search', 'Notifications', 'Reporting', 'Identity', 'Mobile', 'Analytics',
                  'Export', 'Scheduler', 'Integrations', 'Storage', 'Checkout'],
        'topics': {
            'triage': ('{unit} support ticket triage', [
                'New {unit} tickets are triaged within {hours} hours.',
                'The {support_role} decides the priority of unclear {unit} tickets.',
                '{unit} tickets wait in the {support_place} until they have an owner.'],
                {'hours': 'hours', 'support_role': 'support_role', 'support_place': 'support_place'}),
            'escalation': ('{unit} support escalation path', [
                '{unit} problems affecting more than {count} customers are escalated to the {support_role}.',
                'An escalated {unit} case receives an update every {hours} hours.',
                'Escalation notes for {unit} are kept in the {support_place}.'],
                {'count': 'count', 'support_role': 'support_role', 'hours': 'hours',
                 'support_place': 'support_place'}),
            'replies': ('{unit} support reply times', [
                'Customers with a {unit} question receive a first reply within {hours} hours.',
                'Replies about {unit} are checked weekly by the {support_role}.',
                'Approved {unit} reply texts are stored in the {support_place}.'],
                {'hours': 'hours', 'support_role': 'support_role', 'support_place': 'support_place'}),
            'credits': ('{unit} service credits for customers', [
                'Service credits for {unit} outages are approved by the {support_role}.',
                'Each {unit} service credit may not exceed {percent} percent of the monthly fee.',
                'Credit requests about {unit} are answered within {days} days.'],
                {'support_role': 'support_role', 'percent': 'percent', 'days': 'days'}),
            'handover': ('{unit} support shift handover', [
                '{unit} shift handovers happen at {time}.',
                'Open {unit} tickets are listed in the {support_place} at handover.',
                'The {support_role} confirms that urgent {unit} tickets have a new owner.'],
                {'time': 'time', 'support_place': 'support_place', 'support_role': 'support_role'}),
            'priority_accounts': ('{unit} priority customer accounts', [
                'Priority customers of {unit} get a named contact, the {support_role}.',
                'Their {unit} tickets are reviewed every {weekday}.',
                'A priority {unit} customer is called back within {hours} hours.'],
                {'support_role': 'support_role', 'weekday': 'weekday', 'hours': 'hours'}),
        },
    },
    'hr': {
        'units': ['Italy', 'Germany', 'Portugal', 'Ireland', 'Poland', 'Spain', 'Austria', 'Czechia'],
        'topics': {
            'leave': ('Annual leave in {unit}', [
                'Employees in {unit} request annual leave at least {days} days in advance.',
                'Leave in {unit} is approved by the {hr_role}.',
                'Unused leave in {unit} expires at the end of {month}.'],
                {'days': 'days', 'hr_role': 'hr_role', 'month': 'month'}),
            'sick_leave': ('Sick leave in {unit}', [
                'Employees in {unit} report sick leave to the {hr_role} before {time}.',
                'A medical certificate is needed in {unit} after {count} days of absence.',
                'Sick leave records for {unit} are kept in the {hr_place}.'],
                {'hr_role': 'hr_role', 'time': 'time', 'count': 'count', 'hr_place': 'hr_place'}),
            'benefits': ('Employee benefits in {unit}', [
                'The yearly wellbeing allowance in {unit} is {amount} euros.',
                'Benefit choices in {unit} are changed every {month}.',
                'Questions about {unit} benefits go to the {hr_role}.'],
                {'amount': 'amount', 'month': 'month', 'hr_role': 'hr_role'}),
            'onboarding': ('Onboarding new hires in {unit}', [
                'New hires in {unit} start on a {weekday}.',
                'The {hr_role} sends the {unit} welcome pack {days} days before the start date.',
                'The {unit} onboarding plan is kept in the {hr_place}.'],
                {'weekday': 'weekday', 'hr_role': 'hr_role', 'days': 'days', 'hr_place': 'hr_place'}),
            'remote_work': ('Remote work in {unit}', [
                'Employees in {unit} may work remotely up to {count} days per week.',
                'Remote work from abroad for {unit} contracts needs approval from the {hr_role}.',
                'The {unit} home office allowance is {amount} euros per year.'],
                {'count': 'count', 'hr_role': 'hr_role', 'amount': 'amount'}),
            'training_budget': ('Training budget in {unit}', [
                'Each employee in {unit} has a training budget of {amount} euros per year.',
                'Training requests in {unit} are approved by the {hr_role}.',
                'Unused {unit} training budget is not carried over after {month}.'],
                {'amount': 'amount', 'hr_role': 'hr_role', 'month': 'month'}),
            'reviews': ('Performance reviews in {unit}', [
                'Performance reviews in {unit} take place every {month}.',
                'The {hr_role} prepares the {unit} review calendar.',
                'Review notes for {unit} are stored in the {hr_place}.'],
                {'month': 'month', 'hr_role': 'hr_role', 'hr_place': 'hr_place'}),
            'relocation': ('Relocation support in {unit}', [
                'Employees moving to {unit} receive a relocation allowance of {amount} euros.',
                'Relocation to {unit} is planned with the {hr_role}.',
                'Temporary housing in {unit} is paid for up to {days} days.'],
                {'amount': 'amount', 'hr_role': 'hr_role', 'days': 'days'}),
            'offboarding': ('Leaving the company in {unit}', [
                'Employees leaving in {unit} return their equipment on their last {weekday}.',
                'The exit interview in {unit} is held by the {hr_role}.',
                'Final pay in {unit} is processed within {days} days.'],
                {'weekday': 'weekday', 'hr_role': 'hr_role', 'days': 'days'}),
        },
    },
    'sales': {
        'units': ['Nordics', 'DACH', 'Iberia', 'UK and Ireland', 'France', 'Benelux', 'Italy',
                  'Central Europe', 'Public Sector', 'Healthcare', 'Retail', 'Startups'],
        'topics': {
            'discounts': ('{unit} sales discount approval', [
                'Discounts up to {percent} percent in {unit} are approved by the {sales_role}.',
                'Larger {unit} discounts are reviewed every {weekday}.',
                'Every {unit} discount is recorded in the {sales_place}.'],
                {'percent': 'percent', 'sales_role': 'sales_role', 'weekday': 'weekday',
                 'sales_place': 'sales_place'}),
            'deal_desk': ('{unit} deal desk review', [
                '{unit} deals above {amount} euros go to the deal desk.',
                'The {sales_role} answers {unit} deal desk requests within {days} days.',
                '{unit} deal desk decisions are filed in the {sales_place}.'],
                {'amount': 'amount', 'sales_role': 'sales_role', 'days': 'days', 'sales_place': 'sales_place'}),
            'renewals': ('{unit} contract renewals', [
                'Renewal talks with {unit} customers start {days} days before the end date.',
                'The {sales_role} owns every {unit} renewal.',
                '{unit} renewal risks are reviewed every {weekday}.'],
                {'days': 'days', 'sales_role': 'sales_role', 'weekday': 'weekday'}),
            'demos': ('{unit} product demo requests', [
                'Demo requests from {unit} prospects are answered within {hours} hours.',
                'The {sales_role} assigns each {unit} demo.',
                '{unit} demos are booked through the {sales_place}.'],
                {'hours': 'hours', 'sales_role': 'sales_role', 'sales_place': 'sales_place'}),
            'territory': ('{unit} sales territory rules', [
                'Each {unit} account has one owner, assigned by the {sales_role}.',
                'Disputed {unit} accounts are settled within {days} days.',
                'The {unit} territory list is updated every {month}.'],
                {'sales_role': 'sales_role', 'days': 'days', 'month': 'month'}),
            'forecast': ('{unit} sales forecast', [
                'The {unit} forecast is submitted every {weekday} before {time}.',
                'The {sales_role} checks the {unit} forecast.',
                '{unit} forecast numbers are kept in the {sales_place}.'],
                {'weekday': 'weekday', 'time': 'time', 'sales_role': 'sales_role', 'sales_place': 'sales_place'}),
        },
    },
    'legal': {
        'units': ['customer subscription', 'reseller', 'supplier', 'partnership', 'consulting',
                  'software licence', 'office lease', 'marketing agency', 'data processing', 'hardware purchase',
                  'event sponsorship', 'recruitment agency'],
        'topics': {
            'review': ('{unit} contracts: legal review', [
                '{unit} contracts are reviewed by the {legal_role}.',
                'The legal review of each {unit} contract takes up to {days} days.',
                'Review comments on {unit} contracts are kept in the {legal_place}.'],
                {'legal_role': 'legal_role', 'days': 'days', 'legal_place': 'legal_place'}),
            'signature': ('{unit} contracts: who may sign', [
                '{unit} contracts up to {amount} euros are signed by the {legal_role}.',
                'Larger {unit} contracts need a second signature.',
                'Signed {unit} contracts are uploaded to the {legal_place}.'],
                {'amount': 'amount', 'legal_role': 'legal_role', 'legal_place': 'legal_place'}),
            'retention': ('{unit} contracts: storage and retention', [
                '{unit} contracts are stored in the {legal_place}.',
                'They are kept for {years} years after they end.',
                'The {legal_role} approves the early deletion of any {unit} contract.'],
                {'legal_place': 'legal_place', 'years': 'years', 'legal_role': 'legal_role'}),
            'amendments': ('{unit} contracts: changes', [
                'Changes to any signed {unit} contract are approved by the {legal_role}.',
                'Change requests for {unit} contracts are answered within {days} days.',
                'Every {unit} contract change is logged in the {legal_place}.'],
                {'legal_role': 'legal_role', 'days': 'days', 'legal_place': 'legal_place'}),
            'renewal_notice': ('{unit} contracts: renewal and notice', [
                'Notice on {unit} contracts is given at least {days} days before it renews.',
                'The {legal_role} keeps the list of upcoming {unit} renewals.',
                '{unit} renewal dates are checked every {month}.'],
                {'days': 'days', 'legal_role': 'legal_role', 'month': 'month'}),
            'templates': ('{unit} contracts: templates', [
                'The approved {unit} contract template is in the {legal_place}.',
                'Departures from the {unit} template need approval from the {legal_role}.',
                'The {unit} template is reviewed every {years} years.'],
                {'legal_place': 'legal_place', 'legal_role': 'legal_role', 'years': 'years'}),
        },
    },
    'operations': {
        'units': ['laptop', 'phone', 'meeting room', 'company car', 'printer', 'network', 'badge',
                  'furniture', 'cloud account', 'software licence', 'mail room', 'storage room'],
        'topics': {
            'requests': ('{unit} requests', [
                '{unit} requests are made through the {ops_place}.',
                'The {ops_role} approves {unit} requests.',
                'Each {unit} request is handled within {days} days.'],
                {'ops_place': 'ops_place', 'ops_role': 'ops_role', 'days': 'days'}),
            'replacement': ('{unit} replacement', [
                'Each {unit} is replaced after {years} years of use.',
                'Faulty {unit} items are reported to the {ops_role}.',
                'Replacement {unit} items are delivered on {weekday}.'],
                {'years': 'years', 'ops_role': 'ops_role', 'weekday': 'weekday'}),
            'inventory': ('{unit} inventory check', [
                'The {unit} inventory is checked every {month}.',
                'The {ops_role} signs the {unit} inventory report.',
                '{unit} records are kept in the {ops_place}.'],
                {'month': 'month', 'ops_role': 'ops_role', 'ops_place': 'ops_place'}),
            'maintenance': ('{unit} maintenance', [
                'Planned {unit} maintenance happens on {weekday} after {time}.',
                'The {ops_role} announces {unit} maintenance {days} days ahead.',
                'Urgent {unit} faults are fixed within {hours} hours.'],
                {'weekday': 'weekday', 'time': 'time', 'ops_role': 'ops_role', 'days': 'days',
                 'hours': 'hours'}),
            'disposal': ('{unit} disposal', [
                'Old {unit} items are collected every {month}.',
                'The {ops_role} confirms that data is erased before {unit} disposal.',
                'Disposal certificates for {unit} items are kept in the {ops_place}.'],
                {'month': 'month', 'ops_role': 'ops_role', 'ops_place': 'ops_place'}),
            'budget': ('{unit} spending limits', [
                'One {unit} purchase may not exceed {amount} euros without approval.',
                'The {ops_role} approves {unit} purchases above that limit.',
                '{unit} spending is reviewed every {month}.'],
                {'amount': 'amount', 'ops_role': 'ops_role', 'month': 'month'}),
        },
    },
}


def capitalize(text):
    return text[0].upper() + text[1:]


def mention(slot, value):
    """The words an answer must contain for a fact (used by the question generator)."""
    if slot == 'hours':
        return f'{value} hours'
    if slot == 'days':
        return f'{value} days'
    if slot == 'years':
        return f'{value} years'
    if slot == 'percent':
        return f'{value} percent'
    if slot == 'amount':
        return f'{value}'
    if slot == 'count':
        return f'{value}'
    return str(value)


def build_users():
    users = dict(DEMO_USERS)
    for department, count in USER_COUNTS.items():
        prefix = USER_PREFIX[department]
        for number in range(1, count + 1):
            users.setdefault(f'{prefix}_{number:02d}', {'department': department})
    assert len(users) == 100, len(users)
    return {user_id: users[user_id] for user_id in sorted(users)}


def build_documents():
    rng = random.Random(SEED)
    generated = []
    missing = {}
    for department, spec in TOPICS.items():
        combos = [(topic, unit) for topic in spec['topics'] for unit in spec['units']]
        rng.shuffle(combos)
        chosen = combos[:DOCUMENT_COUNTS[department]]
        for topic, unit in chosen:
            title_template, sentences, slots = spec['topics'][topic]
            facts = {slot: rng.choice(POOLS[pool]) for slot, pool in slots.items()}
            values = {**facts, 'unit': unit}
            text = ' '.join(capitalize(sentence.format(**values)) for sentence in sentences)
            title = capitalize(title_template.format(unit=unit))
            generated.append({'title': title, 'department': department, 'text': text,
                              'topic': topic, 'unit': unit, 'facts': facts})
        missing[department] = combos[DOCUMENT_COUNTS[department]:]
    rng.shuffle(generated)
    documents = [dict(document) for document in DEMO_DOCUMENTS]
    for number, document in enumerate(generated, start=len(documents) + 1):
        documents.append({'id': f'DOC-{number:03d}', **document})
    assert len(documents) == 500
    return documents, missing


def build():
    documents, missing = build_documents()
    return {'seed': SEED, 'description': 'Synthetic NebulaDesk company, 100 employees, 500 documents.',
            'users': build_users(), 'documents': documents,
            # topic/unit pairs that no document covers (for "not stated" questions)
            'missing': {department: [list(pair) for pair in pairs] for department, pairs in missing.items()}}


if __name__ == '__main__':
    data = build()
    OUTPUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print('written', OUTPUT, len(data['users']), 'users', len(data['documents']), 'documents')
