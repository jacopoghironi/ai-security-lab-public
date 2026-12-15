"""Load the synthetic 100-employee company (scale step 1) for the database.

company/company_100.json is written by company/generate_company.py (fixed
seed). Only the fields the application uses are returned: user -> department,
and document id, title, department and text. The generator's extra fields
(topic, unit, facts), which exist to write evaluation questions, never reach
the database or the model.
"""

import json
from pathlib import Path

from authorization import _DEPARTMENTS, _usable_text, _valid_document_id, _valid_group

COMPANY_FILE = Path(__file__).parent / 'company' / 'company_100.json'
COMPANY_1000_FILE = Path(__file__).parent / 'company' / 'company_1000.json'


def load_company(path=COMPANY_FILE):
    """Return (USERS, DOCUMENTS) with the same shapes as sample_data."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    users = {}
    for user_id, record in data['users'].items():
        if not _usable_text(user_id) or record.get('department') not in _DEPARTMENTS:
            raise ValueError('Invalid company user')
        users[user_id] = {'department': record['department']}
    documents, seen = [], set()
    for record in data['documents']:
        document = {key: record.get(key) for key in ('id', 'title', 'department', 'text')}
        if (not _valid_document_id(document['id']) or document['id'] in seen
                or document['department'] not in ('shared', *_DEPARTMENTS)
                or not _usable_text(document['title']) or not _usable_text(document['text'])):
            raise ValueError('Invalid company document')
        seen.add(document['id'])
        documents.append(document)
    return users, documents


def _groups(value):
    if type(value) is not list or not all(_valid_group(group) for group in value):
        raise ValueError('Invalid company group')
    return sorted(set(value))


def load_company_1000(path=COMPANY_1000_FILE):
    """Scale step 2: (USERS, DOCUMENTS) of the 1000-employee company, with groups.

    Users: {'department', 'groups'} where groups are the extra groups (team,
    projects, second department); 'all' and 'dept:<department>' are implicit.
    Documents: id, title, department, text and 'groups' (who may read it).
    The generator's question-writing fields (team, topic, unit, facts) are dropped.
    """
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    base_users, base_documents = load_company(path)
    users = {user_id: {'department': record['department'], 'groups': _groups(data['users'][user_id].get('groups'))}
             for user_id, record in base_users.items()}
    documents = [{**document, 'groups': _groups(record.get('groups'))}
                 for document, record in zip(base_documents, data['documents'])]
    return users, documents
