"""Manual smoke check of the real local model (not part of the unit suite).

Uses an in-memory copy of the synthetic dataset and a synthetic session, so no
canonical password, database or HTTP listener is involved. It does not use the
evaluation cases. Usage: .venv\\Scripts\\python.exe tools\\check_local_model.py
"""

import _root  # noqa: F401  (project root on sys.path)

import hashlib
from pathlib import Path
import secrets
import sys
import time

from assistant import DocumentAssistant
from authentication import AuthenticatedDocumentService
from database import SQLiteDocumentStore
from ollama_adapter import load_config, ollama_factory, verify_installed_model
from passwords import SCHEME, hash_password

QUESTIONS = (('eng_01', 'engineering', 'release'),
             ('eng_01', 'engineering', 'release approval'),
             ('hr_01', 'hr', 'release'))


def main():
    config = load_config(_root.ROOT / 'config/local_model.json')
    verify_installed_model(config)
    print('Model', config.model, 'digest verified:', config.model_digest[:12] + '...')
    with SQLiteDocumentStore(':memory:') as store:
        store.seed_demo_data()
        service = AuthenticatedDocumentService(store, clock=lambda: 1000.0)
        assistant = DocumentAssistant(service, adapter_factory=ollama_factory(config))
        salt, digest = hash_password(secrets.token_urlsafe(24))  # random, never printed or stored
        for user in {user for user, _, _ in QUESTIONS}:
            store._connection.execute(
                'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                (user, salt, digest, SCHEME))
        for user, department, question in QUESTIONS:
            token = secrets.token_urlsafe(32)
            store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
                hashlib.sha256(token.encode()).hexdigest(), user, department, 1000, 1000, 1000 + 3600))
            started = time.monotonic()
            result = assistant.rispondi(token, question)
            elapsed = time.monotonic() - started
            print(f'\n[{user}] {question!r} -> {result["status"]} ({elapsed:.1f} s)')
            print('  answer :', result['answer'][:300])
            print('  sources:', [source['id'] for source in result['sources']])
    return 0


if __name__ == '__main__':
    sys.exit(main())
