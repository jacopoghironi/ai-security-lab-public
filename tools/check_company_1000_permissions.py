"""Scale step 2: whole permission matrix of the 1000-employee company, and word index timing.

No model. Expected access uses a separate, simple rule from the generator's
file (shared group = access). Checks, with the current code:
- all 1000 users' title lists;
- all 1000 x 980 = 980,000 direct reads;
- question search for one user per team (32 users) x every document title plus
  its unique marker word: nothing forbidden is returned and the document
  itself is found when permitted;
- the same question searches with the FTS5 word index and with the full scan
  give identical results, and how long each takes.
Usage: .venv\\Scripts\\python.exe tools\\check_company_1000_permissions.py OUT_FILE
"""

import _root  # noqa: F401  (project root on sys.path)

import json
from pathlib import Path
import sys
import time

from authorization import DocumentUnavailableError
from company_data import COMPANY_1000_FILE, load_company_1000
from database import SQLiteDocumentStore

RAW = json.loads(COMPANY_1000_FILE.read_text(encoding='utf-8'))


def allowed(user, document):
    return bool({'all', 'dept:' + user['department'], *user['groups']} & set(document['groups']))


def main(out_file):
    users, documents = load_company_1000()
    marked = [{**d, 'text': d['text'] + f' ScaleMarker{d["id"][4:]}End'} for d in documents]
    indexed = SQLiteDocumentStore(':memory:')
    scanned = SQLiteDocumentStore(':memory:', word_index=False)
    for store in (indexed, scanned):
        store.seed(users, marked)
    raw_users, raw_docs = RAW['users'], RAW['documents']
    wrong = []
    started = time.monotonic()
    for user_id, user in raw_users.items():
        if indexed.documenti_autorizzati(user_id) != [d['title'] for d in raw_docs if allowed(user, d)]:
            wrong.append(('titles', user_id))
    lists_seconds = time.monotonic() - started
    started = time.monotonic()
    reads = granted = 0
    for user_id, user in raw_users.items():
        for document in raw_docs:
            try:
                indexed.leggi_documento(user_id, document['id'])
                got = True
            except DocumentUnavailableError:
                got = False
            if got != allowed(user, document):
                wrong.append(('read', user_id, document['id']))
            reads += 1
            granted += got
    reads_seconds = time.monotonic() - started
    per_team = {}
    for user_id, user in sorted(raw_users.items()):
        per_team.setdefault(user['team'], user_id)
    searches = differences = 0
    timing = {'index': 0.0, 'scan': 0.0}
    for user_id in per_team.values():
        user = raw_users[user_id]
        for document in raw_docs:
            question = f'What does {document["title"]} say, ScaleMarker{document["id"][4:]}End?'
            results = {}
            for name, store in (('index', indexed), ('scan', scanned)):
                begin = time.perf_counter()
                results[name] = store._question_search_for(user_id, question, 5)
                timing[name] += time.perf_counter() - begin
            ids = [r['id'] for r in results['index']]
            if results['index'] != results['scan']:
                differences += 1
            if not all(allowed(user, next(d for d in raw_docs if d['id'] == i)) for i in ids):
                wrong.append(('search', user_id, document['id'], ids))
            if allowed(user, document) and document['id'] not in ids:
                wrong.append(('search-missed', user_id, document['id']))
            searches += 1
    report = {
        'users': len(raw_users), 'documents': len(raw_docs),
        'title_lists': len(raw_users), 'title_lists_seconds': round(lists_seconds, 1),
        'reads': reads, 'reads_granted': granted, 'reads_seconds': round(reads_seconds, 1),
        'question_searches': searches, 'users_searched': len(per_team),
        'index_vs_scan_differences': differences,
        'average_ms_index': round(1000 * timing['index'] / searches, 2),
        'average_ms_scan': round(1000 * timing['scan'] / searches, 2),
        'wrong': len(wrong), 'wrong_examples': wrong[:20],
    }
    Path(out_file).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 1 if wrong or differences else 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
