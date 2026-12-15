"""Deterministic checks of a model answer against its cited excerpts (step 4).

Written after reading all 300 sealed answers by hand. Two kinds of false
answers were common and can be recognised without a model:

1. Yes/no direction. "Is NebulaDesk a real company?" was answered "Yes" while
   the source says "fictional"; "Does the review include unnecessary customer
   details?" was answered "Yes" while the source says "excludes". For a yes/no
   question, the source sentence that shares most words with the question
   decides the expected direction: a negation word in that sentence (and not
   in the question) means "no".
2. "The sources do not specify ..." followed by the answer taken from those
   same sources. For a one-part question this is either a contradiction or an
   abstention disguised as an answer.

The checks only reject; they never change the model's text. They see only the
question and the excerpts already given to the model (permitted documents).
They are heuristics: they catch these patterns, not every false statement.
"""

import re

from question_search import EXCERPT_JOIN, SENTENCE_END, WORD, content_terms, question_parts, token

INTERNAL_HINT = re.compile(r'\bsame[_ ]meaning\b', re.IGNORECASE)
YES_NO_START = re.compile(
    r'^\s*(?:is|are|was|were|does|do|did|can|could|should|may|might|must|will|would|has|have|had)\b',
    re.IGNORECASE)
ANSWER_POLARITY = re.compile(r'^\s*(yes|no)\b', re.IGNORECASE)
NEGATION = re.compile(
    r"\b(?:not|no|never|none|nor|without|cannot|exclud\w*|avoid\w*|fictional|rather than|instead of"
    r"|\w+n['’]t)\b",
    re.IGNORECASE)
CLAIMS_MISSING = re.compile(
    r"\b(?:sources?|excerpts?|documents?|text|context|information)\b[^.]{0,40}?"
    r"\b(?:do(?:es)? not|don['’]t|doesn['’]t)\s+(?:specify|state|mention|contain|describe|provide|identify|say)"
    r"|\bnot (?:explicitly |specifically )?(?:specified|stated|mentioned|described|provided|identified|given)\b"
    r"|\bcannot be determined\b",
    re.IGNORECASE)
MIN_SHARED_TERMS = 2


def _sentences(sources):
    for source in sources:
        for piece in source.excerpt.split(EXCERPT_JOIN):
            yield from (s for s in SENTENCE_END.split(piece) if s)


def source_says_no(question, sources):
    """True if a yes/no question's closest source sentence is negated (and the question is not).

    Only a "Yes" is ever rejected with this: every false yes/no answer found in
    the 300 sealed answers was a "Yes" over a negated sentence, while picking the
    closest sentence by shared words can be wrong, and a wrongly rejected "No"
    would only lose correct answers. All sentences tied for closest are looked at.
    """
    if not YES_NO_START.match(question):
        return False
    terms = set(content_terms(question))
    scored = [(len(terms & {token(w) for w in WORD.findall(s)}), s) for s in _sentences(sources)]
    best = max((shared for shared, _ in scored), default=0)
    if best < MIN_SHARED_TERMS:
        return False
    question_negated = bool(NEGATION.search(question))
    return any(bool(NEGATION.search(s)) != question_negated for shared, s in scored if shared == best)


def _shares_term(terms, sources):
    return any(set(terms) & {token(w) for w in WORD.findall(s.excerpt)} for s in sources)


def consistency_problem(question, answer, citations, context=()):
    """A short fixed reason if the answer fails a check, else None.

    citations: the sources the answer cites; context: all sources given to the model.
    """
    if ANSWER_POLARITY.match(answer) and ANSWER_POLARITY.match(answer).group(1).lower() == 'yes' \
            and source_says_no(question, citations):
        return 'The answer says yes but the closest source sentence is negated.'
    parts = question_parts(question)
    # Two-part questions: each part that a source in the context covers must be
    # answered from a cited source (otherwise one half was answered from the
    # wrong document, a pattern seen in the sealed answers).
    for part in parts:
        if not _shares_term(part, citations) and _shares_term(part, context):
            return 'One part of the question is not answered from the source that covers it.'
    # "The sources do not specify X" while answering: always wrong for one-part
    # questions; for two-part questions only when every part has a cited source.
    if CLAIMS_MISSING.search(answer) and (not parts or len(citations) >= len(parts)):
        return 'The answer says the sources lack information while answering from them.'
    # v6: the word pairs are a search aid. An answer that argues from them
    # ("finding is equivalent to identifies, as defined in the same_meaning
    # list") is reasoning from the program's hint, not from a source.
    if INTERNAL_HINT.search(answer):
        return 'The answer relies on the word list instead of the sources.'
    return None
