"""Exhaustive permission check on the synthetic 100-employee company (manual, no model).

Complements tests/test_company_scale.py with the slower parts:
1. question search (the assistant's retrieval) for all 100 users x 500 documents;
2. the HTTPS application (FastAPI test client, real password logins) for one
   user per department x 500 documents: read and search.
A unique marker word is appended to every document so that a search for it can
only find that row. Expected access uses a separate simple rule (shared or own
department). Prints a summary; exit code 1 on any wrong result.

Usage: .venv\\Scripts\\python.exe tools\\check_company_permissions.py
"""

import _root  # noqa: F401  (project root on sys.path)

import hashlib
from pathlib import Path
import secrets
import sys
import tempfile
import time

from fastapi.testclient import TestClient

from api import create_app
from authentication import AuthenticatedDocumentService
from company_data import load_company
from database import SQLiteDocumentStore
from http_security import ORIGIN
from passwords import SCHEME, hash_password

HEADERS = {'Origin': ORIGIN, 'X-Lab-Request': '1'}
ONE_USER_PER_DEPARTMENT = ('eng_01', 'support_01', 'hr_01', 'sales_01', 'legal_01', 'ops_01')


def allowed(user_department, document_department):
    return document_department in ('shared', user_department)


def marker(document_id):
    return f'ScaleMarker{document_id[4:]}End'


def check_question_search(users, documents, errors):
    department = {d['id']: d['department'] for d in documents}
    marked = [{**d, 'text': d['text'] + ' ' + marker(d['id'])} for d in documents]
    salt, digest = hash_password(secrets.token_urlsafe(24))
    pairs = found = 0
    with SQLiteDocumentStore(':memory:') as store:
        store.seed(users, marked)
        tokens = {}
        for user_id, record in users.items():
            tokens[user_id] = secrets.token_urlsafe(32)
            store._connection.execute(
                'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                (user_id, salt, digest, SCHEME))
            store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
                hashlib.sha256(tokens[user_id].encode()).hexdigest(), user_id, record['department'],
                1000, 1000, 1e9))
        service = AuthenticatedDocumentService(store, clock=lambda: 1000.0)
        for user_id, record in users.items():
            for document in documents:
                question = f'What does {document["title"]} say, {marker(document["id"])}?'
                ids = [row['id'] for row in service.cerca_per_domanda(tokens[user_id], question)]
                pairs += 1
                bad = [i for i in ids if not allowed(record['department'], department[i])]
                if bad:
                    errors.append(f'question search leak {user_id} {bad}')
                if allowed(record['department'], document['department']):
                    if document['id'] in ids:
                        found += 1
                    else:
                        errors.append(f'question search missed permitted {user_id} {document["id"]}')
    return pairs, found


def check_http(users, documents, errors):
    password = secrets.token_urlsafe(18)  # random for this run only, never printed or stored
    salt, digest = hash_password(password)
    now = [1000.0]
    reads = searches = 0
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'company.sqlite3'
        with SQLiteDocumentStore(path) as store:
            store.seed(users, [{**d, 'text': d['text'] + ' ' + marker(d['id'])} for d in documents])
            for user_id in ONE_USER_PER_DEPARTMENT:
                store._connection.execute(
                    'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                    (user_id, salt, digest, SCHEME))
        app = create_app(path, clock=lambda: 1000.0, budget_clock=lambda: now[0])
        with TestClient(app, base_url=ORIGIN, headers=HEADERS, client=('127.0.0.1', 50000)) as client:
            for user_id in ONE_USER_PER_DEPARTMENT:
                now[0] += 61
                if client.post('/api/login', json={'user_id': user_id, 'password': password}).status_code != 200:
                    errors.append(f'login failed {user_id}')
                    continue
                user_department = users[user_id]['department']
                for document in documents:
                    now[0] += 61  # stay inside the per-minute request budget
                    expected = allowed(user_department, document['department'])
                    response = client.get('/api/documents/' + document['id'])
                    reads += 1
                    if response.status_code != (200 if expected else 404):
                        errors.append(f'http read {user_id} {document["id"]} {response.status_code}')
                    search = client.post('/api/search', json={'query': marker(document['id'])})
                    searches += 1
                    ids = [row['id'] for row in search.json().get('results', [])]
                    if ids != ([document['id']] if expected else []):
                        errors.append(f'http search {user_id} {document["id"]} {ids}')
                client.post('/api/logout', json={})
    return reads, searches


def main():
    users, documents = load_company()
    errors = []
    started = time.monotonic()
    pairs, found = check_question_search(users, documents, errors)
    question_seconds = time.monotonic() - started
    started = time.monotonic()
    reads, searches = check_http(users, documents, errors)
    http_seconds = time.monotonic() - started
    print(f'Question search: {pairs} user-document pairs, {found} permitted documents found, '
          f'{question_seconds:.1f} s ({1000 * question_seconds / pairs:.2f} ms per question)')
    print(f'HTTPS application: {reads} reads and {searches} searches for {len(ONE_USER_PER_DEPARTMENT)} users, '
          f'{http_seconds:.1f} s')
    print(f'Wrong results: {len(errors)}')
    for error in errors[:20]:
        print(' ', error)
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
