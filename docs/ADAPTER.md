# Simulated adapter and validated sources

Increment 9, 8 December 2026. A deterministic, offline adapter now exercises the
retrieval-to-answer boundary. It is not an LLM and measures no real-model quality
or prompt-injection resistance. No SDK, key, paid request or new dependency.

## Use and HTTP contract

```python
from assistant import DocumentAssistant

# service is AuthenticatedDocumentService; token comes from local login.
result = DocumentAssistant(service).rispondi(token, "release")
```

POST /api/ask accepts only {"question":"release"} under the existing HTTPS,
cookie, Origin/custom-header and budget rules in API.md. It accepts no identity,
source list, system instruction, adapter/provider choice or conversation history.
Question validation/retrieval uses the existing lexical-search contract, not
natural-language understanding: all literal terms must match the title/body.

Example success:

```json
{
  "mode": "simulated",
  "status": "ok",
  "answer": "Simulated extract (not an AI answer): ...",
  "sources": [{"id": "DOC-002", "title": "Demo release procedure", "excerpt": "..."}]
}
```

The default adapter quotes the first retrieved excerpt and cites its ID. It
does not synthesize answers, decide permissions, call tools or access storage.
Its mode and text explicitly identify the simulation. Source fields are plain
JSON data; a future frontend must render text safely, not execute HTML/Markdown.

| Outcome | HTTP | Public status | Behavior |
|---|---|---|---|
| Valid answer/citations | 200 | ok | Answer plus original server-selected cited sources |
| Empty/absent/forbidden-only retrieval | 200 | insufficient_information | No adapter instance or call; empty sources |
| Unusable context metadata | 503 | context_unavailable | No adapter instance/call or context details |
| Adapter error/reported timeout | 503 | adapter_unavailable | Generic message, no retry/exception text |
| Invalid output/citation | 502 | invalid_adapter_response | Entire answer discarded; empty sources |
| Context changed during generation | 409 | context_changed | Entire answer discarded; empty sources |
| Missing/expired/revoked session | 401 | Existing API authentication error | No answer; cookie removed |
| Invalid body/question | 422 | Existing API validation error | No adapter call |

## Actual data path

1. The existing authenticated search resolves the session and database role,
   then SQL selects permitted rows before text matching or excerpt creation.
2. DocumentAssistant builds a bounded immutable tuple of SourceExcerpt objects
   containing only document_id/title/excerpt. Session credentials, user ID,
   department, database handles and unfiltered catalog are not request fields.
3. If context is empty, the assistant returns insufficiency immediately.
4. A fresh adapter instance receives AdapterRequest(instructions, question,
   sources). Fixed server instructions and untrusted question/document fields
   are separate. No write transaction is held across generation. The default
   adapter is stateless; the service stores no conversation or context cache.
5. After generation, the program rechecks the session and every context document,
   including uncited ones. Revoked sessions cannot receive the answer. Changed
   permissions, missing documents, changed titles or missing original excerpt
   cause the answer to be discarded.
6. The output must match AdapterResponse with bounded nonblank answer and a tuple
   of unique source IDs belonging to this exact request context. An otherwise
   permitted document outside this retrieval is also an invalid citation.
7. DOC-like references in answer text must belong to the declared citations.
   The server builds public source metadata from its original immutable context,
   never from adapter-provided titles, text, URLs or document lookups by output ID.

Request fields are immutable strings/tuples/frozen dataclasses. Titles are at
most 160 characters, excerpts 240, sources 5: at most 2035 source-field characters.
Question bounds remain 256 characters/16 whitespace terms. Output is at most
2000 characters with 1..context-size unique citations. Empty/control/surrogate
output and wrong field types are rejected. Oversized context metadata fails
closed instead of silently expanding the model payload. These are character
bounds, not provider token/cost estimates.

The post-generation checks reduce stale-response exposure; they do not cancel
already-sent data or promise atomic revocation through the final network send.
The excerpt/title are rechecked, not a document-wide content version. Changes
outside the excerpt can remain compatible. The adapter input was permitted at
the retrieval snapshot; later revocation cannot recall a future provider's input.

## Tests and limits

tests/test_assistant.py observes actual adapter requests for all 108 independent
user/document pairs through real logins, including denied-only/no-match searches
that make zero calls. Other tests cover immutable/minimal context, fresh instances
per user/request, output bounds, invented/forbidden/allowed-but-unretrieved IDs,
duplicate/inline citations, source metadata, no retries, HTTP error mapping,
and logout/expiry/role/document changes during generation. Callbacks assert no
SQLite transaction is held while the adapter runs. Tests use synthetic data,
not the canonical credentials. Error and timeout fixtures are expected failures
of the fake adapter, checked by passing tests, not hidden test failures.

Initial targeted run: 27 passed, 0 failed, 0 skipped. Full suite and hashes:
the external evidence archive (not published). Historical API/search failures remain
in their own increment logs and are not rewritten.
Final complete suite: 144 passed, 0 failed, 0 skipped, in 82.404 seconds. No
test failure occurred in either run of this increment.

Citation membership does not establish that the answer is true, relevant or
supported by the cited text. The DOC-reference scan is conservative and may
reject legitimate document text containing references outside the context.
It is not a universal detector of fake visual citations, secrets or injections.
Document/question instructions are treated as data by this program, but no real
LLM has been evaluated. Do not equate these deterministic controls with a model
attack-resistance score or general certification.

The test-injection adapter_factory is trusted Python configuration, never a
request option. It is for offline adapters in this increment, not a provider
activation mechanism. Arbitrary hostile Python in this process is not isolated.
Adapter-reported timeouts are handled; the orchestrator cannot safely kill an
arbitrary hung synchronous callable. A real adapter needs verified SDK/network
deadlines, request/output/token/cost budgets and failure behavior before use.

Next: review model/provider, data handling and current costs/limits; prepare
evaluation cases (at least 20, with 5 held out before tuning) and privacy rules.
Only then enable any explicitly authorized paid calls. No provider was selected
or account connected here. API.md and PLAN.md describe the remaining project.

Design references read 8 December 2026:

- [OWASP LLM prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
- [OWASP LLM01: prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)

These motivate separation, least privilege and output validation; tests above
establish only the specified program behavior.
