"""Meaning-based matching with a small local embedding model (software v7, 13 December).

An embedding model turns a sentence into a list of numbers (a vector); two
sentences with similar meaning get similar vectors even when they share no
word ("I clicked a weird link" ~ "Report suspected phishing"). Similarity is
the cosine of the angle between two vectors: 1.0 same direction, near 0
unrelated.

Security design:
- Sentence vectors are computed once by the trusted server (index_documents)
  and kept in memory, keyed by the SHA-256 of the exact sentence text. This is
  the same kind of server-side data as the database itself.
- A search looks up vectors only for sentences of rows that the
  department-filtered SELECT already returned, so a forbidden document can
  never be scored, ranked or returned. A sentence without a vector (for example
  text changed after indexing) simply has no meaning score.
- The embedding model receives either a document sentence (indexing, no user)
  or the user's own question (no document, user, department or session).
- Similar is not the same as correct: meaning scores only add candidate
  sources; the answering model, the program's checks and the post-generation
  re-read still decide what is shown.
"""

from dataclasses import dataclass
import hashlib
import ipaddress
import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit

import httpx

from question_search import SENTENCE_END

DIMENSIONS_MAX = 4096
MAX_EMBED_TEXTS = 64
MAX_EMBED_CHARS = 2000


def sentences_of(text):
    return [s for s in SENTENCE_END.split(text.strip()) if s]


def sentence_key(title, sentence):
    """Hash of the exact title and sentence: the title gives the sentence its context."""
    return hashlib.sha256((title + '\n' + sentence).encode('utf-8')).hexdigest()


def embedding_text(title, sentence):
    return title + ': ' + sentence


def _valid_vector(vector, size=None):
    return (type(vector) in (list, tuple) and 0 < len(vector) <= DIMENSIONS_MAX
            and (size is None or len(vector) == size)
            and all(type(x) in (int, float) and math.isfinite(x) for x in vector)
            and any(x != 0 for x in vector))


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))


class SentenceVectors:
    """In-memory sentence vectors of ONE embedding model, keyed by sentence hash."""

    def __init__(self, model):
        self.model = model
        self.size = None
        self._vectors = {}

    def add(self, title, sentence, vector):
        if not _valid_vector(vector, self.size):
            raise ValueError('Invalid sentence vector')
        self.size = len(vector)
        self._vectors[sentence_key(title, sentence)] = tuple(float(x) for x in vector)

    def get(self, title, sentence):
        return self._vectors.get(sentence_key(title, sentence))

    def has(self, title, sentence):
        return sentence_key(title, sentence) in self._vectors

    def __len__(self):
        return len(self._vectors)


def index_documents(vectors, embedder, documents):
    """Trusted server step: vectors for every (title, sentence) of the documents that lacks one."""
    missing = list(dict.fromkeys((d['title'], s) for d in documents for s in sentences_of(d['text'])
                                 if not vectors.has(d['title'], s)))
    for start in range(0, len(missing), MAX_EMBED_TEXTS):
        batch = missing[start:start + MAX_EMBED_TEXTS]
        embedded = embedder.embed_documents([embedding_text(title, s) for title, s in batch])
        for (title, sentence), vector in zip(batch, embedded):
            vectors.add(title, sentence, vector)
    return len(missing)


def best_sentence(title, text, query_vector, vectors, usable=lambda sentence: True):
    """(best cosine, index of that sentence) over the usable sentences of ONE permitted document."""
    best, where = None, None
    for index, sentence in enumerate(sentences_of(text)):
        vector = vectors.get(title, sentence) if usable(sentence) else None
        if vector is not None and len(vector) == len(query_vector):
            score = cosine(query_vector, vector)
            if best is None or score > best:
                best, where = score, index
    return best, where


# --- Local embedding model over Ollama (loopback only, pinned digest) ----------

@dataclass(frozen=True, slots=True)
class EmbeddingConfig:
    model: str
    model_digest: str
    endpoint: str = 'http://127.0.0.1:11434/api/embed'
    timeout_seconds: float = 30.0
    query_prefix: str = 'search_query: '
    document_prefix: str = 'search_document: '

    def __post_init__(self):
        if not (type(self.model) is str and re.fullmatch(r'[a-z0-9][a-z0-9._:/-]{0,99}', self.model)):
            raise ValueError('Invalid model name')
        if not (type(self.model_digest) is str and re.fullmatch(r'[0-9a-f]{64}', self.model_digest)):
            raise ValueError('A full 64-hex model digest is required')
        parts = urlsplit(self.endpoint) if type(self.endpoint) is str else None
        try:
            loopback = parts is not None and ipaddress.ip_address(parts.hostname or '').is_loopback
            port = parts.port if parts is not None else None
        except ValueError:
            loopback, port = False, None
        if (not loopback or parts.scheme != 'http' or port is None or parts.path != '/api/embed'
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError('Endpoint must be a literal loopback /api/embed URL')
        if type(self.timeout_seconds) not in (int, float) or not 0.05 <= self.timeout_seconds <= 120:
            raise ValueError('Invalid timeout')

    @property
    def tags_url(self):
        return self.endpoint.rsplit('/api/', 1)[0] + '/api/tags'


EMBED_CONFIG_KEYS = frozenset({'enabled', 'budget_eur', 'cloud_allowed', 'model', 'model_digest', 'endpoint',
                               'timeout_seconds', 'query_prefix', 'document_prefix', 'note'})


def load_embedding_config(path):
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if type(data) is not dict or set(data) != EMBED_CONFIG_KEYS:
        raise ValueError('Unexpected embedding configuration keys')
    if data['enabled'] is not True or data['cloud_allowed'] is not False or data['budget_eur'] != 0:
        raise ValueError('Embedding profile is not enabled within the EUR 0 rules')
    return EmbeddingConfig(model=data['model'], model_digest=data['model_digest'], endpoint=data['endpoint'],
                           timeout_seconds=data['timeout_seconds'], query_prefix=data['query_prefix'],
                           document_prefix=data['document_prefix'])


class OllamaEmbedder:
    def __init__(self, config, *, transport=None):
        if type(config) is not EmbeddingConfig:
            raise TypeError('EmbeddingConfig required')
        self._config = config
        self._transport = transport

    def _client(self):
        return httpx.Client(transport=self._transport, trust_env=False, follow_redirects=False,
                            timeout=self._config.timeout_seconds)

    def verify_installed(self):
        with self._client() as client:
            response = client.get(self._config.tags_url)
        models = response.json().get('models') if response.status_code == 200 else None
        for entry in models or []:
            if type(entry) is dict and entry.get('name') in (self._config.model, self._config.model + ':latest'):
                if entry.get('digest') != self._config.model_digest:
                    raise ValueError('Installed embedding model digest does not match the pinned digest')
                return
        raise ValueError('Embedding model is not installed')

    def _embed(self, texts):
        if (type(texts) is not list or not 1 <= len(texts) <= MAX_EMBED_TEXTS
                or any(type(t) is not str or not 0 < len(t) <= MAX_EMBED_CHARS for t in texts)):
            raise ValueError('Invalid embedding input')
        with self._client() as client:
            response = client.post(self._config.endpoint, json={'model': self._config.model, 'input': texts})
        if response.status_code != 200 or len(response.content) > 4 * 1024 * 1024:
            raise ValueError('Embedding call failed')
        vectors = response.json().get('embeddings')
        if (type(vectors) is not list or len(vectors) != len(texts)
                or not all(_valid_vector(v, len(vectors[0]) if vectors else None) for v in vectors)):
            raise ValueError('Invalid embedding output')
        return vectors

    def embed_documents(self, sentences):
        return self._embed([self._config.document_prefix + s for s in sentences])

    def embed_queries(self, questions):
        return self._embed([self._config.query_prefix + q for q in questions])
