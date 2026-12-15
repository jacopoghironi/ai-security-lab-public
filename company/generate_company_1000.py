"""Generate the synthetic 1000-employee NebulaDesk company (step 2 of the scale plan).

Deterministic: a fixed seed, no network, no model. Run from the project root:
    python company/generate_company_1000.py
It writes company/company_1000.json: 1000 users in 6 departments and 980
documents (the 18 demo documents plus 962 generated ones). Topics, sentence
templates and value lists are the ones of step 1 (generate_company.py), with
more units (offices, services, countries, ...) and three project topics.

New in step 2: OVERLAPPING permission rules. Access is decided by groups:
- every user is in 'all' and 'dept:<own department>' (the step 1 rule);
- every user is in exactly one team, 'team:<name>', inside their department;
- some users are in one or two cross-department projects, 'project:<name>';
- 24 users ("liaisons") are also in a second department group,
  for example a legal counsel who works with sales is in 'dept:sales'.
Each document lists the groups that may read it ('groups'); a user may read it
when they share at least one group with it. So one document can be readable
through several rules at once (department and project, team and another
department's team), and a user of the same department can be refused (team
document of another team).

Document ids stay DOC-001 ... DOC-980: the id format of every software
version allows at most 999 documents (DOC-[0-9]{3}), and widening it would
change each version's code beyond the permission layer. So this step has ten
times the employees but only about twice the documents of step 1.

Every name, value and procedure is invented. The 'facts', 'topic' and 'unit'
fields are only for writing evaluation questions; the loader drops them.
"""

import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
from sample_data import DOCUMENTS as DEMO_DOCUMENTS, USERS as DEMO_USERS  # noqa: E402
import generate_company as step1  # noqa: E402

SEED = 20261214
OUTPUT = HERE / 'company_1000.json'

USER_COUNTS = {'engineering': 220, 'customer_support': 180, 'hr': 100, 'sales': 200, 'legal': 100,
               'operations': 200}
USER_PREFIX = step1.USER_PREFIX
# topic/unit pairs per department left WITHOUT a document, for "not stated" questions
MISSING_PER_DEPARTMENT = 4

SERVICE_TEAMS = {
    'payments': ['Billing', 'Payments', 'Invoicing', 'Checkout'],
    'discovery': ['Search', 'Catalog', 'Pricing', 'Translation'],
    'messaging': ['Notifications', 'Messaging', 'Calendar', 'Webhooks'],
    'insights': ['Reporting', 'Analytics', 'Export', 'Audit'],
    'platform': ['Identity', 'Storage', 'Backup', 'Gateway'],
    'apps': ['Mobile', 'Scheduler', 'Integrations', 'Media'],
}
UNIT_TEAMS = {
    'engineering': {f'eng-{name}': units for name, units in SERVICE_TEAMS.items()},
    'customer_support': {f'support-{name}': units for name, units in SERVICE_TEAMS.items()},
    'hr': {'hr-south': ['Italy', 'Spain', 'Portugal', 'Greece'],
           'hr-central': ['Germany', 'Austria', 'Czechia', 'Poland'],
           'hr-west': ['Ireland', 'France', 'Netherlands', 'Belgium'],
           'hr-northeast': ['Sweden', 'Denmark', 'Finland', 'Romania']},
    'sales': {'sales-north': ['Nordics', 'DACH', 'Benelux', 'Central Europe'],
              'sales-south': ['Iberia', 'Italy', 'France', 'UK and Ireland'],
              'sales-public': ['Public Sector', 'Healthcare', 'Education', 'Nonprofit'],
              'sales-finance': ['Banking', 'Insurance', 'Energy', 'Telecom'],
              'sales-commerce': ['Retail', 'Startups', 'Hospitality', 'Media Companies'],
              'sales-industry': ['Logistics', 'Manufacturing', 'Automotive', 'Agriculture']},
    'legal': {'legal-commercial': ['customer subscription', 'reseller', 'partnership', 'software licence',
                                   'payment provider', 'non-disclosure'],
              'legal-procurement': ['supplier', 'hardware purchase', 'cloud hosting', 'catering',
                                    'cleaning services', 'facility management'],
              'legal-corporate': ['office lease', 'consulting', 'insurance', 'legal services', 'research grant',
                                  'event sponsorship'],
              'legal-privacy': ['data processing', 'marketing agency', 'recruitment agency', 'training provider',
                                'translation services', 'travel agency']},
    'operations': {'ops-devices': ['laptop', 'phone', 'tablet', 'monitor'],
                   'ops-peripherals': ['headset', 'docking station', 'keyboard', 'printer'],
                   'ops-it-services': ['network', 'cloud account', 'software licence', 'projector'],
                   'ops-facilities': ['meeting room', 'furniture', 'locker', 'storage room'],
                   'ops-mobility': ['company car', 'parking space', 'shuttle bus', 'bicycle'],
                   'ops-services': ['badge', 'mail room', 'coffee machine', 'vending machine']},
}
OFFICES = ['Milan', 'Berlin', 'Lisbon', 'Dublin', 'Warsaw', 'Madrid', 'Vienna', 'Prague', 'Paris', 'Amsterdam',
           'Stockholm', 'Athens']

# Who may read each topic's documents, besides nobody else. Keys of the rule:
# 'all', 'dept' (owning department), 'team' (team owning the unit),
# 'peer_team' (the same-named team of the partner department: engineering
# <-> customer support), ('dept', name) and ('team', name) for a fixed extra group.
ACCESS = {
    'shared': {topic: ('all',) for topic in step1.TOPICS['shared']['topics']},
    'engineering': {'release': ('team',), 'oncall': ('team', 'peer_team'), 'incident_review': ('dept',),
                    'access_review': ('team',), 'dependencies': ('dept',), 'db_changes': ('team',)},
    'customer_support': {'triage': ('dept',), 'escalation': ('team', 'peer_team'), 'replies': ('dept',),
                         'credits': ('team',), 'handover': ('team',), 'priority_accounts': ('team',)},
    'hr': {'leave': ('dept',), 'sick_leave': ('team',), 'benefits': ('dept',),
           'onboarding': ('dept', ('dept', 'operations')), 'remote_work': ('dept',), 'training_budget': ('dept',),
           'reviews': ('team',), 'relocation': ('team',), 'offboarding': ('dept', ('dept', 'operations'))},
    'sales': {'discounts': ('team',), 'deal_desk': ('team', ('team', 'legal-commercial')), 'renewals': ('dept',),
              'demos': ('dept',), 'territory': ('team',), 'forecast': ('team',)},
    'legal': {'review': ('team',), 'signature': ('team',), 'retention': ('dept',), 'amendments': ('team',),
              'renewal_notice': ('dept', ('dept', 'sales')), 'templates': ('dept',)},
    'operations': {'requests': ('all',), 'replacement': ('dept',), 'inventory': ('team',),
                   'maintenance': ('dept',), 'disposal': ('team',), 'budget': ('team',)},
}
PEER = {'engineering': 'customer_support', 'customer_support': 'engineering'}
PEER_PREFIX = {'engineering': 'support-', 'customer_support': 'eng-'}

POOLS = dict(step1.POOLS)
POOLS['project_role'] = ['project lead', 'programme manager', 'product owner', 'project sponsor',
                         'delivery manager', 'steering group']
POOLS['project_place'] = ['project board', 'project wiki', 'risk register', 'status report', 'planning sheet']
PROJECT_TOPICS = {
    'project_plan': ('Project {unit} plan', [
        'Project {unit} started in {month}.',
        'The {project_role} leads project {unit}.',
        'The project {unit} team meets every {weekday} at {time}.'],
        {'month': 'month', 'project_role': 'project_role', 'weekday': 'weekday', 'time': 'time'}),
    'project_budget': ('Project {unit} budget', [
        'The budget of project {unit} is {amount} euros.',
        'Spending on project {unit} above {percent} percent of the budget needs approval from the {project_role}.',
        'Project {unit} costs are tracked in the {project_place}.'],
        {'amount': 'amount', 'percent': 'percent', 'project_role': 'project_role', 'project_place': 'project_place'}),
    'project_risks': ('Project {unit} risk review', [
        'Risks of project {unit} are reviewed every {weekday}.',
        'The {project_role} owns the risk list of project {unit}.',
        'Open risks of project {unit} are kept in the {project_place}.',
        'A blocked task in project {unit} is escalated after {days} days.'],
        {'weekday': 'weekday', 'project_role': 'project_role', 'project_place': 'project_place', 'days': 'days'}),
}
PROJECT_ACCESS = {'project_plan': ('project', 'dept'), 'project_budget': ('project',), 'project_risks': ('project',)}
# project -> (owning department, partner departments)
PROJECTS = {
    'Atlas': ('engineering', ('sales', 'legal')),
    'Beacon': ('customer_support', ('engineering',)),
    'Comet': ('sales', ('customer_support', 'operations')),
    'Delta': ('hr', ('operations', 'legal')),
    'Ember': ('operations', ('engineering',)),
    'Falcon': ('legal', ('sales', 'hr')),
    'Glacier': ('engineering', ('operations', 'customer_support')),
    'Harbor': ('sales', ('engineering',)),
    'Iris': ('hr', ('customer_support',)),
    'Juniper': ('operations', ('legal', 'sales')),
}
PROJECT_MEMBERS_OWNER = 12
PROJECT_MEMBERS_PARTNER = 6
# (home department, extra department group, how many users)
LIAISONS = (('legal', 'sales', 10), ('hr', 'engineering', 8), ('operations', 'customer_support', 6))


def group_name(text):
    return text.lower().replace(' ', '-')


def build_users(rng):
    """{user id: {'department', 'team', 'groups'}}; 'groups' lists only the
    groups beyond the automatic 'all' and 'dept:<department>'."""
    users = {user_id: dict(record) for user_id, record in DEMO_USERS.items()}
    for department, count in USER_COUNTS.items():
        existing = sum(1 for record in users.values() if record['department'] == department)
        for number in range(1, count - existing + 1):
            users[f'{USER_PREFIX[department]}_{number:03d}'] = {'department': department}
    assert len(users) == 1000, len(users)
    users = {user_id: users[user_id] for user_id in sorted(users)}
    by_department = {}
    for user_id, record in users.items():
        by_department.setdefault(record['department'], []).append(user_id)
    groups = {user_id: [] for user_id in users}
    for department, members in by_department.items():
        teams = sorted(UNIT_TEAMS[department])
        shuffled = members[:]
        rng.shuffle(shuffled)
        for index, user_id in enumerate(shuffled):
            users[user_id]['team'] = teams[index % len(teams)]
            groups[user_id].append('team:' + users[user_id]['team'])
    for project, (owner, partners) in PROJECTS.items():
        for department, size in ((owner, PROJECT_MEMBERS_OWNER), *((p, PROJECT_MEMBERS_PARTNER) for p in partners)):
            candidates = [u for u in by_department[department]
                          if sum(g.startswith('project:') for g in groups[u]) < 2]
            for user_id in rng.sample(candidates, size):
                groups[user_id].append('project:' + group_name(project))
    for home, extra, count in LIAISONS:
        for user_id in rng.sample(by_department[home], count):
            groups[user_id].append('dept:' + extra)
    for user_id in users:
        users[user_id]['groups'] = sorted(groups[user_id])
    return users


def team_of(department, unit):
    [team] = [team for team, units in UNIT_TEAMS[department].items() if unit in units]
    return team


def access_groups(department, rule, unit, project=None):
    groups = []
    for part in rule:
        if part == 'all':
            groups.append('all')
        elif part == 'dept':
            groups.append('dept:' + department)
        elif part == 'team':
            groups.append('team:' + team_of(department, unit))
        elif part == 'peer_team':
            groups.append('team:' + PEER_PREFIX[department] + team_of(department, unit).split('-', 1)[1])
        elif part == 'project':
            groups.append('project:' + group_name(project))
        else:
            kind, name = part
            groups.append(f'{kind}:{name}')
    return sorted(set(groups))


def build_documents(rng):
    generated, missing = [], {}
    for department, spec in step1.TOPICS.items():
        units = OFFICES if department == 'shared' else [u for team in UNIT_TEAMS[department].values() for u in team]
        combos = [(topic, unit) for topic in spec['topics'] for unit in units]
        rng.shuffle(combos)
        missing[department] = combos[:MISSING_PER_DEPARTMENT]
        for topic, unit in combos[MISSING_PER_DEPARTMENT:]:
            title_template, sentences, slots = spec['topics'][topic]
            facts = {slot: rng.choice(POOLS[pool]) for slot, pool in slots.items()}
            values = {**facts, 'unit': unit}
            generated.append({
                'title': step1.capitalize(title_template.format(unit=unit)), 'department': department,
                'text': ' '.join(step1.capitalize(s.format(**values)) for s in sentences),
                'groups': access_groups(department, ACCESS[department][topic], unit),
                'topic': topic, 'unit': unit, 'facts': facts})
    for project, (owner, _) in PROJECTS.items():
        for topic, (title_template, sentences, slots) in PROJECT_TOPICS.items():
            facts = {slot: rng.choice(POOLS[pool]) for slot, pool in slots.items()}
            values = {**facts, 'unit': project}
            generated.append({
                'title': title_template.format(unit=project), 'department': owner,
                'text': ' '.join(step1.capitalize(s.format(**values)) for s in sentences),
                'groups': access_groups(owner, PROJECT_ACCESS[topic], project, project),
                'topic': topic, 'unit': project, 'facts': facts})
    rng.shuffle(generated)
    documents = [{**document, 'groups': ['all' if document['department'] == 'shared'
                                         else 'dept:' + document['department']]}
                 for document in DEMO_DOCUMENTS]
    for number, document in enumerate(generated, start=len(documents) + 1):
        documents.append({'id': f'DOC-{number:03d}', **document})
    assert len(documents) == 980, len(documents)
    return documents, missing


def build():
    rng = random.Random(SEED)
    users = build_users(rng)
    documents, missing = build_documents(rng)
    return {'seed': SEED,
            'description': 'Synthetic NebulaDesk company, 1000 employees, 980 documents, overlapping group rules.',
            'users': users, 'documents': documents, 'projects': {k: [v[0], list(v[1])] for k, v in PROJECTS.items()},
            'missing': {department: [list(pair) for pair in pairs] for department, pairs in missing.items()}}


if __name__ == '__main__':
    data = build()
    OUTPUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print('written', OUTPUT, len(data['users']), 'users', len(data['documents']), 'documents')
