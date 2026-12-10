"""Bounded literal search helpers; no SQL, model or permission decisions here."""

MAX_QUERY_CHARS = 256
MAX_TERMS = 16
MAX_RESULTS = 10
EXCERPT_CHARS = 240


class InvalidSearchError(ValueError):
    """The search input is outside the documented local contract."""


def _search_input(query, limit):
    if (
        not isinstance(query, str) or len(query) > MAX_QUERY_CHARS
        or any(ord(char) < 32 and char not in "\t\r\n" for char in query)
        or any(0xD800 <= ord(char) <= 0xDFFF for char in query)
        or isinstance(limit, bool) or not isinstance(limit, int)
        or not 1 <= limit <= MAX_RESULTS
    ):
        raise InvalidSearchError("Invalid search input")
    words = query.split()
    if len(words) > MAX_TERMS:
        raise InvalidSearchError("Invalid search input")
    return tuple(dict.fromkeys(word.casefold() for word in words))


def _matching_excerpt(title, text, terms):
    folded_text = text.casefold()
    haystack = title.casefold() + "\n" + folded_text
    if not all(term in haystack for term in terms):
        return None
    positions = [position for term in terms if (position := folded_text.find(term)) >= 0]
    first = min(positions, default=0)
    # Casefold can expand a character (e.g. sharp s -> ss). Translate its offset
    # back to the original text so the excerpt is an exact source substring.
    folded_offset = 0
    original_offset = 0
    for index, char in enumerate(text):
        if folded_offset + len(char.casefold()) > first:
            original_offset = index
            break
        folded_offset += len(char.casefold())
    start = max(0, original_offset - 60)
    return text[start:start + EXCERPT_CHARS]
