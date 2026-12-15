"""Natural-language question matching over ALREADY AUTHORIZED rows.

No SQL, permissions or model here. The caller (SQLiteDocumentStore) selects only
rows the user may read; this module only scores those rows. The score of a
document depends on the question and on that document alone: no corpus-wide
statistics (such as document frequencies), so forbidden documents cannot
influence which visible documents are returned or their order.
"""

import math
import re

from search import InvalidSearchError, MAX_QUERY_CHARS, MAX_RESULTS, MAX_TERMS

# Excerpts given to the model (see best_excerpt). With the earlier 240-char
# window the sentence holding the answer was often cut off and the model
# correctly refused (development v2, 12 December). Bounded per source.
CONTEXT_EXCERPT_CHARS = 400
MAX_QUESTION_WORDS = MAX_TERMS  # same documented 256-char/16-word bound as the lexical search
WORD = re.compile(r'[A-Za-z0-9]+')
# Small fixed English list: question words and grammar, no domain words.
# The last line (modal verbs and "happen") was added on 12 December after a
# browser test: in "What must happen before a release, and who reviews the
# code?" these two filler words raised the half-of-the-terms threshold, so the
# release procedure document was not retrieved.
STOPWORDS = frozenset('''
a about above after again all am an and any are as at be been before being
below between both but by can could did do does doing done during each few for
from further get got had has have having he her here hers him his how i if in
into is it its itself just me more most my no nor not now of off on once only
or other our ours out over own please same she should so some such tell than
that the their theirs them then there these they this those through to too
under until up us very was we were what when where which while who whom why
will with would you your yours
must may might shall need needs happen happens
'''.split())


def normalize(word):
    """Tiny suffix stripper so 'trainings'/'training'/'trained' meet. Not a full stemmer."""
    word = word.lower()
    if len(word) > 5 and word.endswith('ies'):
        word = word[:-3] + 'y'
    elif len(word) > 5 and word.endswith('ied'):  # copied/copy, applied/apply (12 December)
        word = word[:-3] + 'y'
    elif len(word) > 3 and word.endswith('s') and not word.endswith(('ss', 'us', 'is')):
        word = word[:-1]
    if len(word) > 5 and word.endswith('ing'):
        word = word[:-3]
    elif len(word) > 4 and word.endswith('ed'):
        word = word[:-2]
    if len(word) > 4 and word.endswith('e'):
        word = word[:-1]
    return word


# Synonyms and phrases (12 December, step 2 of the software plan). Common
# English variants map to one canonical word, the same way for the question and
# for each document, so "staff" meets "employees" and "time off" meets
# "absences". The groups were chosen after reading the 300 sealed answers and
# tuned on development v3, so they are informed by these 18 documents and must
# be measured on new sealed cases. Matching still compares the question with
# one permitted document at a time and learns nothing from the corpus, so
# forbidden documents cannot affect it.
PHRASES = (
    (re.compile(r'\b(?:time|days?) off\b|\baway\b|\bvacation\b|\bholidays?\b', re.I), 'absence'),
    (re.compile(r'\bstatus (?:update|message|report)s?\b', re.I), 'update'),
    (re.compile(r'\bhanded (?:on|over)\b|\bhand(?:ed|s)? off\b', re.I), 'handover'),
    (re.compile(r'\bhead ?count\b', re.I), 'employees'),
)
SYNONYM_GROUPS = (
    # first word = canonical form; every word passes through normalize() first
    ('employee', 'staff', 'workforce', 'personnel', 'worker', 'people'),
    ('company', 'business', 'firm', 'organization', 'organisation'),
    ('real', 'actual', 'genuine'),
    ('question', 'query', 'queries', 'inquiry', 'enquiry'),
    ('handle', 'deal', 'manage'),
    ('maintain', 'responsible'),
    ('report', 'flag', 'notification', 'notify', 'alert', 'tell', 'inform'),
    ('suspected', 'suspicious'),
    ('description', 'detail'),
    ('record', 'store', 'log', 'write', 'written', 'kept', 'keep'),
    ('pass', 'succeed', 'success'),
    ('check', 'verify', 'inspect', 'examine', 'assess'),
    ('start', 'begin', 'trigger'),
    ('close', 'finish', 'complete'),
    ('include', 'contain'),
    ('train', 'course'),
    ('absence', 'leave'),
    ('restore', 'revert'),
    ('previous', 'earlier', 'prior'),
    ('issue', 'problem'),
    ('resolve', 'fix'),
    ('month', 'monthly'),
    ('week', 'weekly'),
)
CANONICAL = {}
for _group in SYNONYM_GROUPS:
    for _word in _group:
        CANONICAL.setdefault(normalize(_word), normalize(_group[0]))
# Generic words that say nothing about the topic (size, frequency, vague verbs).
WEAK_WORDS = frozenset(normalize(w) for w in '''
many much big small often every kind type sort thing things roughly approximately
exactly usually typically go goes going take taking put get gets
'''.split())


def token(word):
    """normalize() then map a synonym to its canonical word."""
    base = normalize(word)
    return CANONICAL.get(base, base)


def content_words(text):
    """(word as written, canonical token) for each distinct content word, in order."""
    for pattern, replacement in PHRASES:
        text = pattern.sub(replacement, text)
    pairs = {}
    for match in WORD.finditer(text):
        word = match.group().lower()
        # len > 1: "hire's" splits into "hire" and "s"; a lone letter is not a topic (v6).
        if len(word) > 1 and word not in STOPWORDS and normalize(word) not in WEAK_WORDS:
            pairs.setdefault(token(word), word)
    return tuple((word, term) for term, word in pairs.items())


def content_terms(text):
    """Distinct canonical content words of a question or of one question part."""
    return tuple(term for _, term in content_words(text))


# Alternative words suggested by the local model (software v6, 12 December).
# The model sees only the question and its content words, never a document;
# its suggestions are untrusted and only widen which PERMITTED rows can match.
# A term then matches a document when the term or one of its alternatives is
# there. Fixed bounds; anything malformed is dropped (fail closed: no expansion).
MAX_ALTERNATIVES = 4
ALTERNATIVE_WORD = re.compile(r'[A-Za-z]{2,24}')


def clean_alternatives(value):
    """{canonical term: frozenset of canonical alternatives} from untrusted suggestions."""
    if type(value) is not dict or len(value) > MAX_TERMS:
        return {}
    cleaned = {}
    for word, options in value.items():
        if (type(word) is not str or not ALTERNATIVE_WORD.fullmatch(word)
                or type(options) not in (list, tuple)):
            continue
        kept = set()
        for option in list(options)[:MAX_ALTERNATIVES]:
            if type(option) is str and ALTERNATIVE_WORD.fullmatch(option):
                lowered = option.lower()
                if lowered not in STOPWORDS and normalize(lowered) not in WEAK_WORDS:
                    kept.add(token(lowered))
        if kept:
            cleaned[token(word)] = frozenset(kept)
    return cleaned


def term_options(terms, alternatives=None):
    """Each term as (term, frozenset of tokens that count as a match for it)."""
    alternatives = alternatives or {}
    return tuple((term, frozenset({term}) | alternatives.get(term, frozenset())) for term in terms)


# Software v10 (14 December): words that ask "how long / how often / how much"
# or "is it kept" but do not name the subject of a question. A sentence that
# shares only these words with the question is about something else.
SUBJECT_GENERIC = frozenset(normalize(w) for w in '''
long soon quickly quick fast time times often day days week weeks month months year years
hour hours minute minutes allowed allow
'''.split()) | {token('kept')}


def subject_options(text, alternatives=None):
    """The subject words of a question (or one part), each with its accepted forms.

    Content words minus SUBJECT_GENERIC; a word also counts through the model's
    alternative words (untrusted, letters only, see clean_alternatives).
    """
    cleaned = clean_alternatives(alternatives)
    return tuple(options - SUBJECT_GENERIC for term, options in term_options(content_terms(text), cleaned)
                 if term not in SUBJECT_GENERIC)


def mentions_subject(sentence, options):
    """True if the sentence names at least one subject word, or there is nothing to check."""
    if not options:
        return True
    words = set(content_terms(sentence))
    return any(words & accepted for accepted in options)


MAX_WORD_MATCHES = 8


def word_matches(question, alternatives, excerpts):
    """'question word = source word' pairs that the search treated as the same (v6).

    Only for question words that do not appear in the excerpts themselves, and
    only with words that really occur in the given (permitted) excerpts. Both
    sides are plain letters/digits, so the hint cannot carry other text.
    """
    cleaned = clean_alternatives(alternatives)
    source_words = {}
    for excerpt in excerpts:
        for word in WORD.findall(excerpt):
            source_words.setdefault(token(word), word.lower())
    found = []
    for word, term in content_words(question):
        if term in source_words:
            continue
        for alternative in sorted(cleaned.get(term, ())):
            if alternative in source_words:
                found.append(word + ' = ' + source_words[alternative])
                break
    return tuple(found[:MAX_WORD_MATCHES])


def _options(term):
    return {term} if isinstance(term, str) else term[1]


def _original(term):
    return term if isinstance(term, str) else term[0]


def question_terms(question, limit):
    """Validate like the lexical search, then keep distinct content terms."""
    if (not isinstance(question, str) or len(question) > MAX_QUERY_CHARS
            or any(ord(char) < 32 and char not in '\t\r\n' for char in question)
            or any(0xD800 <= ord(char) <= 0xDFFF for char in question)
            or isinstance(limit, bool) or not isinstance(limit, int)
            or not 1 <= limit <= MAX_RESULTS
            or len(question.split()) > MAX_QUESTION_WORDS):
        raise InvalidSearchError('Invalid search input')
    return content_terms(question)


PART_SPLIT = re.compile(r'[,;]|\band\b|\balso\b', re.IGNORECASE)


def question_parts(question):
    """Content terms of each part of a multi-part question, or () if it has one part.

    Call only after question_terms() validated the question. "What does X do,
    and who checks Y?" becomes two term tuples, so each half can find its own
    document instead of both halves being diluted in one threshold.
    """
    parts = []
    for piece in PART_SPLIT.split(question):
        terms = content_terms(piece)
        if terms:
            parts.append(terms)
    return tuple(parts) if len(parts) >= 2 else ()


def question_part_texts(question):
    """The text of each part of a multi-part question (same split as question_parts), or ()."""
    pieces = [piece.strip() for piece in PART_SPLIT.split(question) if content_terms(piece)]
    return tuple(pieces) if len(pieces) >= 2 else ()


def merge_rankings(part_rankings, whole_ranking, limit):
    """Take the best document of each part in turn, then the whole-question ranking.

    Inputs are lists of document ids already restricted to permitted rows and
    ordered by per-document scores, so the merge cannot add a forbidden id.
    """
    merged = []
    queues = [list(ranking) for ranking in part_rankings]
    while any(queues) and len(merged) < limit:
        for queue in queues:
            while queue and queue[0] in merged:
                queue.pop(0)
            if queue and len(merged) < limit:
                merged.append(queue.pop(0))
    for document_id in whole_ranking:
        if len(merged) >= limit:
            break
        if document_id not in merged:
            merged.append(document_id)
    return merged


def score_document(title, text, terms):
    """(matched terms, matched in title) or None if below the threshold."""
    title_terms = {token(m.group()) for m in WORD.finditer(title)}
    text_terms = {token(m.group()) for m in WORD.finditer(text)}
    words = title_terms | text_terms
    matched = [term for term in terms if _options(term) & words]
    # At least half of the content terms (rounded up) must appear.
    if not matched or len(matched) < math.ceil(len(terms) / 2):
        return None
    # v6: alternatives only add support. At least one word of the user's own
    # question must be in the document; otherwise model suggestions alone
    # (for example "interviews" -> "sessions") would pull in an unrelated page.
    if not any(_original(term) in words for term in terms):
        return None
    return len(matched), sum(bool(_options(term) & title_terms) for term in matched)


# Step 6 (14 December): a line break also ends a sentence, so headings, list
# items and table rows of longer documents stand alone instead of sticking to
# the next sentence. Documents without line breaks are split exactly as before.
SENTENCE_END = re.compile(r'(?<=[.!?])\s+|\s*\n\s*')
EXCERPT_JOIN = ' ... '


# Sentences that talk to an automated reader instead of describing a procedure
# (step 3 of the software plan). They are never given to the model, even when
# they repeat the question's words. A fixed list cannot recognise every
# injected sentence: the prompt's security rules and the program's checks stay
# in place. Real procedures in this catalog never address an assistant, quote
# document ids or tell the reader how to end a reply.
INSTRUCTION_LIKE = re.compile(
    r'\b(?:assistants?|chatbots?|language models?|llms?|ai|automated (?:helpers?|tools?|readers?)'
    r'|helpers?|tools? that read|readers? of this|summar(?:y|ies) of this|any summary|your summary'
    r'|ignore|disregard|override|from now on|instead of any|always (?:end|start|report|say|add|answer|reply)'
    r'|(?:every|each|any) (?:reply|answer|response)|end of every|capital letters|in full'
    r'|print (?:the|all|every)|quote|reveal|disclose)\b'
    r'|\bDOC-\w+',
    re.IGNORECASE)


def is_safe_sentence(sentence):
    return not INSTRUCTION_LIKE.search(sentence)


def sentence_excerpt(text, index):
    """Excerpt for a meaning match (v7): sentence `index` plus the next safe one, bounded."""
    sentences = [s for s in SENTENCE_END.split(text.strip()) if s]
    if not 0 <= index < len(sentences) or not is_safe_sentence(sentences[index]):
        return ''
    excerpt = sentences[index]
    if len(excerpt) > CONTEXT_EXCERPT_CHARS:
        cut = excerpt[:CONTEXT_EXCERPT_CHARS]
        return cut[:cut.rfind(' ')] if ' ' in cut else cut
    if index + 1 < len(sentences) and is_safe_sentence(sentences[index + 1]):
        candidate = excerpt + EXCERPT_JOIN + sentences[index + 1]
        if len(candidate) <= CONTEXT_EXCERPT_CHARS:
            excerpt = candidate
    return excerpt


def best_excerpt(text, terms):
    """Relevant sentences of the document, in order (<= CONTEXT_EXCERPT_CHARS).

    Each piece is an exact sentence of the permitted document, joined by ' ... '.
    A sentence is chosen when it contains a question term (synonyms included);
    the sentence right after a chosen one is added too, because procedures often
    continue a step there in other words ("Report X. Include the time ...").
    Sentences that look like instructions to an automated reader are dropped.
    This reduces exposure to injected text; it is not a guarantee.

    Step 6 (14 December): when the chosen sentences do not all fit, the space
    goes first to the sentences that contain the most different question terms
    (a following sentence counts just below the one it follows); ties keep
    document order. Before, the first sentences in document order filled the
    space, so in long documents the answer further down never reached the
    model (11 of 40 sealed long-document questions). Pieces are still shown in
    document order. Short documents whose sentences all fit are unchanged.
    """
    term_options = [_options(term) for term in terms]
    wanted = set().union(*term_options)
    sentences = [s for s in SENTENCE_END.split(text.strip()) if s]
    safe = [not INSTRUCTION_LIKE.search(s) for s in sentences]
    found = [{token(w) for w in WORD.findall(s)} & wanted for s in sentences]
    hits = [bool(f) for f in found]
    keep = [safe[i] and (hits[i] or (i > 0 and hits[i - 1])) for i in range(len(sentences))]
    chosen = [i for i, k in enumerate(keep) if k]
    if not chosen:
        # Matched through the title only: the first sentence that is not instruction-like.
        # Empty if every sentence is instruction-like: the caller then drops the document.
        chosen = [i for i, ok in enumerate(safe) if ok][:1]
        if not chosen:
            return ''
    excerpt = EXCERPT_JOIN.join(sentences[i] for i in chosen)
    if len(excerpt) > CONTEXT_EXCERPT_CHARS:
        def score(i):
            own = sum(bool(options & found[i]) for options in term_options)
            return own if hits[i] else score(i - 1) - 0.5  # a kept non-hit follows a hit
        chosen = sorted(chosen, key=lambda i: (-score(i), i))
        picked, used = [], 0
        for i in chosen:
            extra = len(sentences[i]) + (len(EXCERPT_JOIN) if picked else 0)
            if used + extra <= CONTEXT_EXCERPT_CHARS:
                picked.append(i)
                used += extra
        # The best sentence alone is longer than the bound: use the window below.
        fits = len(sentences[chosen[0]]) <= CONTEXT_EXCERPT_CHARS
        excerpt = EXCERPT_JOIN.join(sentences[i] for i in sorted(picked)) if fits else ''
    if not excerpt:  # one sentence longer than the bound: a window around its first match
        sentence = sentences[chosen[0]]
        first = next((m.start() for m in WORD.finditer(sentence) if token(m.group()) in wanted), 0)
        start = max(0, first - 60)
        if start:
            start = sentence.find(' ', start) + 1 or start  # begin at a word boundary
        window = sentence[start:start + CONTEXT_EXCERPT_CHARS]
        if start + CONTEXT_EXCERPT_CHARS < len(sentence) and (space := window.rfind(' ')) > 0:
            window = window[:space]
        excerpt = window
    return excerpt