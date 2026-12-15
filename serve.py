"""The supported launcher binds HTTPS to loopback only, with one worker."""

import argparse
from pathlib import Path
import ssl
import sys

import httpx
import uvicorn

from api import create_app
from assistant import SimulatedAdapter


def tls_context(config, default_factory):
    context = default_factory()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def adapter_factory(choice, root):
    """Operator choice on the command line; never selectable through HTTP."""
    if choice == 'simulated':
        return SimulatedAdapter
    from ollama_adapter import ModelUnavailableError, load_config, ollama_factory, verify_installed_model
    try:
        config = load_config(root / 'config/local_model.json')
        verify_installed_model(config)
    except (OSError, ValueError, ModelUnavailableError, httpx.HTTPError) as error:
        raise SystemExit('Local model not ready (' + type(error).__name__ + '). No server started.')
    return ollama_factory(config)


def meaning_search(choice, root, database_path):
    """Software v7: with the local model, also load the local embedding model and
    index every document sentence once, at startup, as the trusted server.
    Vectors stay in memory; a search reads them only for permitted rows."""
    if choice == 'simulated':
        return None
    from database import SQLiteDocumentStore
    from semantic_search import OllamaEmbedder, SentenceVectors, index_documents, load_embedding_config
    try:
        config = load_embedding_config(root / 'config/embedding.json')
        embedder = OllamaEmbedder(config)
        embedder.verify_installed()
        vectors = SentenceVectors(config.model)
        with SQLiteDocumentStore(database_path) as store:
            index_documents(vectors, embedder, store._documents_for_indexing())
    except (OSError, ValueError, httpx.HTTPError) as error:
        raise SystemExit('Local embedding model not ready (' + type(error).__name__ + '). No server started.')
    return vectors, embedder


def main(argv=()):
    parser = argparse.ArgumentParser(description='Local HTTPS API on 127.0.0.1:8443.')
    parser.add_argument('--adapter', choices=('simulated', 'ollama'), default='simulated',
                        help='simulated (default, offline) or ollama (local model, opt-in)')
    choice = parser.parse_args(argv).adapter
    root = Path(__file__).parent
    cert, key = root / '.local/tls/cert.pem', root / '.local/tls/key.pem'
    if not cert.is_file() or not key.is_file():
        raise SystemExit('First run: python local_tls.py. No server started.')
    database_path = root / 'data/lab.sqlite3'
    app = create_app(database_path, adapter_factory=adapter_factory(choice, root),
                     meaning_search=meaning_search(choice, root, database_path))
    print('Local API: https://127.0.0.1:8443 (adapter: ' + choice + '). Stop with Ctrl+C. No public listener.')
    uvicorn.run(app, host='127.0.0.1', port=8443, workers=1, proxy_headers=False,
                ssl_certfile=str(cert), ssl_keyfile=str(key), ssl_context_factory=tls_context,
                access_log=False, log_level='critical', server_header=False,
                limit_concurrency=8, backlog=16, timeout_keep_alive=3,
                h11_max_incomplete_event_size=8192)


if __name__ == '__main__':
    main(sys.argv[1:])
