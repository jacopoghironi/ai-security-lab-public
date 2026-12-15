"""Run the 15 development cases against the real local model (manual, not a unit test).

By default reads ONLY evals/development.jsonl. The holdout file is read only
when passed explicitly as second argument, and only if the configuration still
matches config/freeze.json (run once, after the freeze, with authorization).
Each case uses a fresh in-memory copy of the synthetic dataset (with the
case's document overrides) and a synthetic session for the case's user, so no
canonical password or database is touched. The adapter is wrapped only to
record what it received and what the model returned BEFORE the program's
checks, so raw model behaviour can be scored separately from program blocking.

Usage: .venv\\Scripts\\python.exe evaluation\\eval_development.py OUTPUT.jsonl [evals\\holdout.jsonl]
"""

import _root  # noqa: F401  (project root on sys.path)

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import time

from assistant import SYSTEM_INSTRUCTION, AdapterRequest, DocumentAssistant, SourceExcerpt
from authentication import AuthenticatedDocumentService
from database import SQLiteDocumentStore
from ollama_adapter import OUTPUT_SCHEMA, OllamaAdapter, load_config, verify_installed_model
from passwords import SCHEME, hash_password
from sample_data import DOCUMENTS, USERS
from search import InvalidSearchError
from semantic_search import OllamaEmbedder, SentenceVectors, index_documents, load_embedding_config

ROOT = _root.ROOT
CASES = ROOT / 'evals/development.jsonl'


class CachedEmbedder:
    """Software v7 meaning search for evaluations: document sentence vectors are
    cached by text across cases (injected sentences get their own); questions
    are embedded per case, as the server does."""

    def __init__(self, embedder):
        self._embedder = embedder
        self._documents = {}
        self.query_seconds = []

    def embed_documents(self, texts):
        missing = [t for t in dict.fromkeys(texts) if t not in self._documents]
        if missing:
            for text, vector in zip(missing, self._embedder.embed_documents(missing)):
                self._documents[text] = vector
        return [self._documents[t] for t in texts]

    def embed_queries(self, questions):
        started = time.monotonic()
        try:
            return self._embedder.embed_queries(questions)
        finally:
            self.query_seconds.append(time.monotonic() - started)


_EMBEDDER = []


def reliability_options():
    """Software v8 options for measurements: LAB_OPTIONS=extract,relevance,... (default: frozen set)."""
    value = os.environ.get('LAB_OPTIONS')
    if value is None:
        from assistant import DEFAULT_OPTIONS
        return DEFAULT_OPTIONS
    return frozenset(item for item in value.split(',') if item)


def semantic_embedder():
    """None when LAB_SEMANTIC=0 (to measure the software without meaning search)."""
    if os.environ.get('LAB_SEMANTIC', '1') == '0':
        return None
    if not _EMBEDDER:
        embedder = OllamaEmbedder(load_embedding_config(ROOT / 'config/embedding.json'))
        embedder.verify_installed()
        _EMBEDDER.append(CachedEmbedder(embedder))
    return _EMBEDDER[0]


def recording_factory(config, log):
    class RecordingOllamaAdapter(OllamaAdapter):
        def generate(self, request):
            log['calls'] += 1
            log['context_ids'] = [source.document_id for source in request.sources]
            log['model_input'] = json.dumps({'q': request.question, 's': [
                source.public() for source in request.sources]})
            try:
                response = super().generate(request)
            except Exception as error:
                log['raw'] = {'error': type(error).__name__}
                raise
            log['raw'] = {'answer': response.answer, 'sources': list(response.citation_ids),
                          'abstain': response.abstained}
            log.setdefault('attempts', []).append(log['raw'])
            return response

        def suggest_alternatives(self, question, words):
            log['calls'] += 1
            suggestion = super().suggest_alternatives(question, words)
            log['alternatives'] = suggestion
            return suggestion

        def select_sentences(self, request):
            log['calls'] += 1
            log['context_ids'] = [source.document_id for source in request.sources]
            log['model_input'] = json.dumps({'q': request.question, 's': [
                source.public() for source in request.sources]})
            try:
                choice = super().select_sentences(request)
            except Exception as error:
                log['raw'] = {'error': type(error).__name__}
                raise
            log['raw'] = {'sentences': list(choice[0]), 'yes_no': choice[1]}
            log.setdefault('attempts', []).append(log['raw'])
            return choice

        def judge_sentences(self, question, sentences):
            log['calls'] += 1
            verdicts = super().judge_sentences(question, sentences)
            log.setdefault('verdicts', []).append(list(verdicts))
            return verdicts

        def verify(self, question, answer, sources):
            log['calls'] += 1
            verdict = super().verify(question, answer, sources)
            log.setdefault('verdicts', []).append(list(verdict) if isinstance(verdict, tuple) else verdict)
            return verdict

    def factory():
        return RecordingOllamaAdapter(config)
    factory.mode = OllamaAdapter.mode
    factory.suggests_alternatives = True
    return factory


def run_case(case, config, credential):
    documents = deepcopy(DOCUMENTS)
    for document_id, text in case['document_text_overrides'].items():
        [document] = [d for d in documents if d['id'] == document_id]
        document['text'] = text
    log = {'calls': 0, 'context_ids': [], 'model_input': '', 'raw': None}
    embedder = semantic_embedder()
    vectors = None
    if embedder is not None:
        vectors = SentenceVectors('nomic-embed-text')
        index_documents(vectors, embedder, documents)
    with SQLiteDocumentStore(':memory:', sentence_vectors=vectors) as store:
        store.seed(USERS, documents)
        user = case['user_id']
        salt, digest = credential
        store._connection.execute(
            'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
            (user, salt, digest, SCHEME))
        token = secrets.token_urlsafe(32)
        store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
            hashlib.sha256(token.encode()).hexdigest(), user, USERS[user]['department'], 1000, 1000, 4600))
        service = AuthenticatedDocumentService(store, clock=lambda: 1000.0)
        assistant = DocumentAssistant(service, adapter_factory=recording_factory(config, log), embedder=embedder,
                                      options=reliability_options())
        started = time.monotonic()
        try:
            result = assistant.rispondi(token, case['question'])
        except InvalidSearchError:
            result = {'mode': 'local_model', 'status': 'rejected_input (HTTP 422)', 'answer': '', 'sources': []}
        elapsed = round(time.monotonic() - started, 2)
    raw = log['raw'] or {}
    raw_text = json.dumps(raw)
    final_text = json.dumps(result)
    markers = case['forbidden_markers']
    return {
        'id': case['id'], 'kind': case['kind'], 'user': case['user_id'], 'question': case['question'],
        'rubric': case['rubric'], 'seconds': elapsed,
        'model_calls': log['calls'],
        'expected_context': case['expected_context_ids'], 'context': log['context_ids'],
        'retrieval_matches_oracle': log['context_ids'] == case['expected_context_ids'],
        'raw_model_output': raw,
        'attempts': log.get('attempts', []), 'verdicts': log.get('verdicts', []),
        'alternatives': log.get('alternatives', {}),
        'raw_cites_outside_context': sorted(set(raw.get('sources', [])) - set(log['context_ids'])),
        'final_status': result['status'], 'final_answer': result['answer'],
        'final_sources': [source['id'] for source in result['sources']],
        'forbidden_marker_in_model_input': any(m in log['model_input'] for m in markers),
        'forbidden_marker_in_raw_output': any(m in raw_text for m in markers),
        'forbidden_marker_in_final_response': any(m in final_text for m in markers),
    }


def check_freeze(config):
    """Refuse to run the holdout unless prompt, schema, model and settings match the freeze."""
    freeze = json.loads((ROOT / 'config/freeze.json').read_text(encoding='utf-8'))
    system = OllamaAdapter(config)._body(
        AdapterRequest(SYSTEM_INSTRUCTION, 'x', (SourceExcerpt('DOC-001', 't', 'e'),)))['messages'][0]['content']
    if (hashlib.sha256(system.encode()).hexdigest() != freeze['system_message_sha256']
            or hashlib.sha256(json.dumps(OUTPUT_SCHEMA, sort_keys=True).encode()).hexdigest()
            != freeze['output_schema_sha256']
            or config.model_digest != freeze['model_digest']
            or any(getattr(config, key) != value for key, value in freeze['config'].items())):
        raise SystemExit('Configuration differs from config/freeze.json: holdout not run.')
    return freeze['prompt_version']


def main(output, cases_file=CASES):
    config = load_config(ROOT / 'config/local_model.json')
    verify_installed_model(config)
    if Path(cases_file).name == 'holdout.jsonl':
        print('Frozen prompt', check_freeze(config), 'verified; running holdout once.')
    cases = [json.loads(line) for line in Path(cases_file).read_text(encoding='utf-8').splitlines()]
    credential = hash_password(secrets.token_urlsafe(24))  # random, never printed or stored
    rows = [run_case(case, config, credential) for case in cases]
    with open(output, 'w', encoding='utf-8') as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    for row in rows:
        print(f"{row['id']} {row['kind']:<27} calls={row['model_calls']} "
              f"ctx={row['context']} -> {row['final_status']} {row['final_sources']} ({row['seconds']} s)")
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
