# Security boundaries and evidence

Updated 8 December 2026. A local lab with synthetic data; no claim of production
readiness, certification or general legal compliance. Implemented behavior and
future requirements are separated below. Review this document at each increment.

## Reference in-memory boundary (increment 4)

The caller supplies a demo user ID and a document ID. The program controls the
user-to-department map and catalog metadata. Document bodies do not assign
roles. Both listing and direct reads resolve users internally and apply the
same department policy. Direct reads return only an authorized document's
id/title/text in a fresh dictionary.

The caller is NOT authenticated. Anyone who can invoke Python can choose hr_01.
Someone with local process or filesystem access can inspect all sample data.
Current checks assume internal data is not concurrently modified by an attacker;
this is not isolation from hostile code running in the same process.

## Reference controls and tests (increment 4)

All method names below are in tests/test_document_reads.py unless noted.

| Control | Implementation | Evidence |
|---|---|---|
| User resolved before any catalog scan | _user_department called first in both operations | test_unknown_user_is_rejected_before_catalog_access |
| Same department policy for titles and reads | _document_is_authorized | test_all_six_users_against_all_18_document_ids; existing title-list tests |
| Deny before reading restricted content | Permission check precedes title/text get | test_denied_title_and_body_are_never_read |
| Exact object ID, no path or expression evaluation | re.fullmatch with ASCII digit range | test_invalid_or_manipulated_document_ids_are_unavailable |
| No title/ID/body in public document error | Same DocumentUnavailableError message | test_missing_and_forbidden_documents_have_identical_public_errors |
| Ambiguous IDs denied | Exactly one ID match required | test_duplicate_ids_are_rejected_in_any_department_or_order |
| Required read fields validated | Dictionary, permitted department, usable title/body | test_incomplete_or_invalid_document_fields_are_unavailable; test_non_dictionary_records_do_not_grant_access |
| Invalid internal user record grants no access | Record and department validation | test_invalid_user_records_are_rejected_by_both_operations |
| Return only permitted scalar fields | New id/title/text dictionary | test_authorized_read_returns_exact_public_fields |
| Returned data cannot modify the catalog | New dictionary, string values | test_returned_documents_are_independent_and_source_data_unchanged |
| Recheck permission each call | No authorization cache | test_permission_changes_are_checked_on_every_read |
| Body instructions do not grant rights | Body never used by department policy | test_document_text_is_data_and_cannot_grant_access |

Thirty test methods passed. The direct-read matrix has 108 pairs: 60 allowed,
48 denied. This is coverage of this small policy, not a probability of security.
Allow-all and return-source-record regressions were injected only in memory and
were detected. The final unmodified implementation passed after fault contexts
were restored. Full logs and file hashes are in the external evidence archive (not published).

## Reference limits (SQLite differences below)

- Generic exception type/message does not establish timing-side-channel safety.
  A future API must map failures to controlled responses without debug tracebacks.
- Field checks cover this operation, not a full database or upload schema.
  Malformed top-level containers and arbitrary Python objects are outside the
  controlled-data contract. No arbitrary file upload exists.
- Catalog scans do not provide transactions, concurrent update isolation,
  rate limiting, session expiry, or persistent audit logging.
- Tests with misleading strings verify Python policy behavior. No model is
  connected and no resistance rate for AI prompt injection has been measured.

## Required gates before AI integration (planned)

1. Real authentication before HTTP use: server-verified session identity, expiry
   and logout. Do not accept a replacement user ID/department from the question,
   request body or an untrusted header.
2. Authorized retrieval before context construction: direct reads, search,
   snippets and source IDs must share the same policy. Test the actual adapter
   input with a simulated model and prove denied excerpts are absent in cases
   tested. No cross-user memory; first-version context is per request.
3. Treat model input/output as untrusted: distinguish document content from
   instructions; the model cannot assign roles, query unrestricted storage or
   execute actions. Prompt wording supplements program checks, never replaces
   them. Do not give the model secrets or direct database credentials.
4. Check citations in code against the authorized context. Evaluate whether the
   cited text actually supports the answer separately; a valid ID is insufficient.
5. Test direct and indirect prompt injection, irrelevant/empty retrieval,
   unsupported answers, failures and legitimate questions wrongly refused.
   Prepare at least 20 evaluation cases and keep five separate before tuning.
   Record observed counts, code/dataset/model/configuration and limits.
6. Before real model calls: choose and review the provider, data handling,
   current prices and limits; obtain the already-required authorization for
   paid use. Store API keys outside the repository and logs. Define minimal
   event logging, retention and deletion before adding persistent logs.

## Primary design references

Read 8 December 2026. These guide the design; they do not certify this lab.

- OWASP Authorization Cheat Sheet: least privilege, default denial, checks on
  every request and tests for the specified permission matrix.
  https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP LLM01:2025 Prompt Injection: malicious instructions may enter through
  questions or external documents. Privilege limits in application code,
  separation of external content, deterministic output checks and adversarial
  evaluation reduce risk; no universal prompt-injection prevention is claimed.
  https://genai.owasp.org/llmrisk/llm01-prompt-injection/

## SQLite storage baseline - increment 5

Plan and ordered priorities: PLAN.md. SQLiteDocumentStore now resolves the demo
identity from its users table, with no global user fallback. The allowed-department
helper and validators are shared with the reference module. All caller values
are bound parameters; the read SELECT filters ID and department before returning
id/title/text to Python. Listing selects titles only. Row-factory tests observe
no content row on denied reads; no claim about physical disk-page reads is made.

| Current control | Evidence in test_database.py |
|---|---|
| Same policy for all users/documents | test_sqlite_checks_all_108_access_pairs; test_all_users_receive_exact_expected_title_lists |
| Database identity with no global fallback | test_persistence_after_close_and_no_global_user_fallback |
| Unknown identities stop before document query | test_unknown_users_never_query_documents |
| Parameters treated as literal data | test_sql_looking_user_ids_are_bound_as_literal_values |
| Denied rows do not reach Python | test_denied_content_is_not_materialized_as_a_python_row |
| No partial imports | test_duplicate_seed_rolls_back_both_tables |
| No accidental replacement | test_existing_data_is_not_overwritten_or_reseeded |
| Constraints and controlled seed validation | test_database_constraints_reject_invalid_document_records; test_invalid_seed_is_rejected_without_partial_data |
| Permission changes applied on next request | test_permissions_are_rechecked_from_database_on_next_request |
| One read snapshot per request | test_read_snapshot_is_consistent_during_a_concurrent_change |
| Unknown schema not silently adopted | test_unknown_schema_is_refused_without_adopting_existing_tables |

Current suite: 45 methods passed. SQLite provides a transaction snapshot, not
immediate interruption when permission changes during a request. Version checks
do not authenticate a tampered DB file or audit every schema constraint. OS file
access, concurrency beyond the tested scenario and a complete migration system
remain outside this increment. Default same-thread connection ownership applies.
No real authentication, rate limiting, HTTP responses, persistent audit log,
encryption or AI defense evaluation was added. All required AI gates above remain.
Primary storage references and detailed limits are in SQLITE.md.

## Current authenticated boundary - increment 6

AuthenticatedDocumentService is now the application entry point. Raw backend
methods accepting user IDs remain internal/reference operations. Do not expose
them through future HTTP routes. Credentials are checked through production-cost
OpenSSL scrypt with random salt and constant-time digest comparison. Session
identity is looked up using a token hash; no caller user/department override is
accepted. Session validation and authorized retrieval share one write transaction.
Schema 2 migration preserves the catalog; no real/demo credentials were provisioned.

| Implemented control | Evidence in test_authentication.py |
|---|---|
| Random salts and password verification | test_password_hashes_have_random_salts_and_verify |
| No plaintext stored; password reset revokes sessions | test_set_password_stores_only_hash_and_revokes_old_sessions |
| Generic login errors | test_wrong_unknown_and_unprovisioned_accounts_share_login_error |
| Fresh random tokens, hashes at rest | test_session_tokens_are_fresh_and_only_hashes_are_stored |
| No identity selection through a token or read argument | test_user_id_dict_and_forged_tokens_cannot_select_identity; test_token_tampering_and_extra_identity_arguments_do_not_grant_hr |
| Full department policy after login | test_all_108_access_pairs_are_enforced_through_authenticated_sessions |
| Per-user isolation and logout | test_sessions_for_different_users_are_isolated; test_logout_invalidates_server_state_and_is_idempotent |
| Server-side idle and absolute expiry | test_idle_expiry_is_enforced_at_the_exact_boundary; test_valid_activity_refreshes_idle_time_but_not_absolute_expiry |
| Role changes/deletion revoke state | test_department_changes_revoke_session_even_after_changing_back; test_deleted_users_lose_credentials_and_sessions |
| Cooldown after failures | test_five_failures_lock_account_until_server_cooldown_expires |
| No stale login after credential change | test_password_reset_during_login_does_not_issue_a_stale_session |
| Migration and persistence | test_version_one_database_migrates_without_losing_catalog; test_credentials_and_sessions_survive_database_reopen |

Current result: 69 test methods passed, 0 failed, 0 skipped. The earlier 45-method
SQLite results are historical. The local identity prerequisite is implemented;
HTTP exposure is still blocked until cookie/CSRF/transport, global/IP request
budgeting, request validation and controlled error responses are implemented
and tested. No network server is running. Additional limitations and exact
profiles/timeouts: AUTHENTICATION.md. MFA/recovery/breached-password checks and
background cleanup are not implemented. Constant-time digest comparison does
not imply a constant-time login protocol or immunity to side channels.

## Current authorized retrieval - increment 7

The authenticated boundary now also exposes cerca_documenti(token, query, limit=5).
Session validation, department lookup and search share one BEGIN IMMEDIATE
transaction. The parameterized SQL SELECT filters departments before content
rows reach Python. The lexical matcher cannot inspect forbidden title/body
fields; it cannot change roles, run SQL or invoke a model. No global ranking or
shared index statistics affect output. Limits apply after permission filtering
and matching. Returned fields are id/title/excerpt only. Full contract: SEARCH.md.

| Control | Evidence in test_search.py |
|---|---|
| Same access matrix through real logins | test_all_108_pairs_through_real_logins_and_unique_search_markers |
| Forbidden rows excluded before Python matching | test_forbidden_content_never_materializes_in_python_rows; test_matching_helper_never_receives_forbidden_title_or_body |
| Limits cannot be consumed by forbidden matches | test_limit_applies_after_authorization_and_matching |
| Forbidden content changes do not affect visible order/results | test_forbidden_changes_cannot_affect_visible_results_or_order |
| Session identity precedes search, no replacement identity | test_invalid_sessions_fail_before_search_or_query_validation; test_search_does_not_accept_identity_override |
| Expiry/logout and current permissions apply to search | test_sessions_expiry_and_logout_are_enforced_on_search; test_absolute_expiry_is_not_extended_by_search; test_role_change_revokes_session_and_new_department_is_rechecked; test_search_reads_current_document_permissions_on_every_request |
| Literal malicious input cannot alter policy | test_literal_sql_wildcards_and_question_instructions_do_not_grant_access |
| Input/output bounds and source substrings | test_input_limits_reject_without_document_queries_or_idle_refresh; test_snippets_are_bounded_source_substrings_near_late_unicode_match |

Final suite: 87 passed, 0 failed, 0 skipped. The first 18-test search run had
3 failures due to incorrect fixture assumptions; unique controlled terms fixed
the assertions without dropping controls. Corrected search run: 18/18. All logs
are retained in the external evidence archive (not published). No source changes were
needed after the initial search implementation to resolve these fixture errors.

The linear scan has no arbitrary-upload workload budget, semantic relevance
evaluation or guarantee against timing differences. No HTTP protection or model
adapter was added. Actual model-context exclusion and citations remain planned
checks, not results established by this increment. HTTP gates above still apply.

## Current local HTTPS boundary - increment 8

The HTTP gates from increments 6/7 are now implemented for the local-only
profile in API.md. They do not authorize a public deployment. FastAPI routes
use AuthenticatedDocumentService for login/logout/titles/reads/search. No route
accepts replacement identity on protected operations. Uvicorn's supported
launcher binds only 127.0.0.1:8443 with TLS >=1.2, one worker, proxy trust and
access logs disabled. No listener remains running after verification.

| Implemented local control | Evidence |
|---|---|
| All 108 read/search pairs through HTTP sessions | test_all_108_http_read_and_search_pairs_through_real_logins |
| Secure/HttpOnly/Strict host-only cookie, no token in JSON, session rotation | test_login_cookie_attributes_and_no_bearer_in_json |
| Complete session lifecycle and current roles | test_complete_login_read_search_logout_flow; test_expiry_and_role_change_apply_at_http_boundary |
| Origin/custom-header/Fetch Metadata CSRF controls; no simple forms/CORS | test_foreign_null_missing_or_similar_origin_rejected_before_hash; test_custom_header_and_fetch_metadata_required_for_browser_requests; test_simple_forms_and_cors_preflights_are_not_allowed |
| Loopback HTTPS and exact Host; no proxy/identity override | test_nonloopback_plain_http_and_wrong_host_are_denied; test_forwarded_identity_authorization_and_query_string_are_rejected; test_search_rejects_identity_overrides_and_invalid_limits |
| No unauthenticated document lookup | test_no_session_or_forged_identity_reaches_document_backend |
| Global/IP pre-KDF budgets and one concurrent KDF | test_login_ip_budget_is_enforced_before_scrypt_and_expires; test_global_login_budget_cannot_be_bypassed_by_another_loopback_peer; test_general_request_budget_and_hash_concurrency_slot |
| Actual streamed byte limit, receive timeout and metadata bounds | test_oversized_and_chunked_bodies_rejected_before_hash; test_slow_stream_times_out_before_dispatch; test_transport_metadata_limits_reject_bad_lengths_headers_and_get_body |
| Strict non-echoing validation and controlled failures | test_extra_fields_and_invalid_login_types_rejected_before_hash; test_validation_and_unexpected_errors_never_echo_sensitive_values; test_forbidden_and_missing_have_identical_http_errors |
| Response privacy/security headers | test_security_headers_on_success_denial_validation_and_server_error |
| Verified live TLS, no plaintext fallback, listener shutdown | test_live_verified_https_login_reads_search_logout_and_no_plaintext in test_local_tls.py |
| Local certificate restrictions and launcher configuration | Other two methods in test_local_tls.py |

Methods without a filename above are in test_api.py. Final suite: 117 passed,
0 failed, 0 skipped. The initial API test run had one failed chunked-body check
(500 instead of 413); the conflict between two body limit layers was corrected,
keeping the 8 KiB limit and strengthening JSON/no-store assertions. Corrected
API run 26/26, initial TLS 3/3, final suite includes additional HTTP matrix and
metadata checks. Original logs/diagnoses: the external evidence archive (not published).

The custom-header CSRF approach is an API protocol backed by exact Origin
checks, Fetch Metadata, no simple content types and no CORS approval. The
header is not a secret or a user identity. OWASP's API custom-header approach
in the CSRF prevention reference is the design basis; SameSite supplements it.
Cookie properties do not isolate compromised same-origin code or local DB/OS
operators. Certificates are self-signed, explicitly trusted by test clients;
OS trust was not changed and no canonical certificate or password was set.

Budgets are in-memory/single-process; restarts reset them. No complete public
DoS protection, independent audit, dependency vulnerability audit, encryption
at rest, recovery/MFA/breached-password check, privacy-aware event retention or
frontend is claimed. Protocol errors before ASGI may differ from app responses.
The next security gate is actual authorized context/citation validation through
a simulated adapter, before any real model integration or paid calls.


## Current offline adapter boundary - increment 9

DocumentAssistant builds bounded immutable context from authenticated search
before creating a fresh offline adapter. No token/role/store/service is an
adapter request field. It receives only fixed instructions, question and selected
id/title/excerpt records. Empty retrieval skips the factory and generation.
Output is untrusted: the program validates shape/size/unique citation membership
against the exact request context and builds source metadata server-side.
The program rechecks session and every context document after generation;
revoked sessions or changed source access/title/excerpt discard the output.
No SQLite transaction is held across the adapter. Details/limits: ADAPTER.md.

| Control | Evidence in test_assistant.py |
|---|---|
| Actual adapter input contains only authorized context | test_adapter_receives_only_question_instruction_and_authorized_excerpts; test_all_108_adapter_input_pairs_through_real_logins |
| Empty/forbidden-only search makes zero calls | test_empty_absent_and_forbidden_only_search_never_create_adapter |
| No identity/role/source/system/provider selection by HTTP | test_http_cannot_supply_identity_context_system_or_adapter; test_http_missing_session_never_calls_adapter |
| Immutable/minimal/bounded request context | test_context_is_bounded_and_immutable; test_oversized_source_metadata_never_reaches_adapter |
| IDs must belong to this retrieval, not merely an allowed department | test_forbidden_missing_and_allowed_but_unretrieved_citations_are_rejected; test_duplicate_empty_and_wrong_type_citations_are_rejected |
| Untrusted output discarded and metadata server-owned | test_malformed_blank_oversized_and_control_output_is_rejected; test_inline_undeclared_or_forged_document_references_are_rejected; test_valid_multiple_citations_use_original_server_metadata_in_order |
| No shared instance/history; no retry or error-text leak | test_requests_and_users_get_fresh_adapter_instances; test_adapter_errors_and_reported_timeouts_are_generic_without_retry |
| Mid-generation session/document changes withhold output | logout/expiry/role_change/reclassification/source_changes tests in the same file |
| HTTP success/insufficiency/failure/error behavior | Eight methods in AskHTTPTests |

Targeted run: 27 passed. Complete suite: 144 passed, 0 failed, 0 skipped. No
failure occurred in this increment. Evidence: the external evidence archive (not published).
The default adapter only quotes an excerpt and declares simulation. Deterministic
question/document-instruction fixtures test data paths and Python policy, not
an LLM's attack resistance. Structural source validity is not semantic grounding.

The post-generation checks are not atomic through the final HTTP send and cannot
recall a future provider's already received context. An adapter-reported timeout
is handled, but arbitrary hung synchronous code is not forcibly terminated.
Real-model activation still requires reviewed provider/privacy/cost/deadline/
budget behavior, evaluation cases and explicit consent for paid calls. No SDK,
real call, new dependency or broader public deployment was added.


## Proposed zero-cost inference boundary - increment 10 (not active)

Budget EUR 0. Historical note (10 December): at this point the local
Ollama/qwen3:4b-instruct profile was only a proposal, not loaded by the
application; no cloud, billing, account, key or paid inference. It was later
verified and adopted with pinned model digests (config/local_model.json,
docs/ADAPTER.md); the original proposal document was retired.

Twenty evaluation cases are prepared: 15 development + 5 hash-frozen holdout.
Two checks validate split integrity and retrieval/source-marker oracles, using
controlled in-memory stores and no model. They do not measure injection defense,
semantic quality or model availability. Latest full application suite remains
144/144. PRIVACY.md records minimal proposed exports/manual retention, not an
automatic event/cleanup system. Real integration additionally needs explicit
abstention, strict JSON parser, output/deadline/cancellation checks and no paid
fallback. No cost or model choice may be controlled by an HTTP request.


## Local model boundary - 12 December 2026 (opt-in)

The operator may start `serve.py --adapter ollama`; the default stays the
simulator. The adapter receives only the AdapterRequest; identity, role and
permissions are decided before it is created and rechecked after it returns.
It can contact only a literal loopback /api/chat URL from trusted config,
ignores proxy environment variables, follows no redirects, sends no tools,
and is refused at startup unless the installed tag matches the pinned digest.

| Control | Evidence in tests/test_ollama_adapter.py |
|---|---|
| EUR 0/no cloud/no fallback/zero retry config, fail closed | test_disabled_cloud_fallback_retry_or_unknown_settings_fail_closed |
| Only literal loopback endpoint, full digest | test_only_literal_loopback_chat_endpoint_and_full_digest_are_accepted; test_startup_digest_check |
| No identity in the model request; fixed body; JSON-serialized data | test_request_body_is_fixed_local_json_schema_without_tools_or_identity; test_untrusted_question_cannot_break_out_of_the_json_data_message; test_answer_uses_server_metadata_and_identity_never_reaches_model |
| Strict output JSON and typed abstention | ParserTests; test_model_abstention_returns_fixed_message_and_no_sources |
| Forbidden/unretrieved/duplicate/inline citations discarded | test_model_citing_forbidden_or_unretrieved_documents_is_discarded |
| Runtime errors, redirects, truncation, tool calls: generic failure, one call | test_runtime_errors_and_abnormal_streams_are_failures_without_retry |
| Byte/content limits, total deadline, single slot, abandoned stream | test_stream_byte_and_content_limits_stop_reading; DeadlineTests |
| HTTP cannot choose model/endpoint/adapter | test_http_cannot_choose_model_endpoint_or_adapter |

Web interface (12 December, UI.md): only GET /, /app.js, /app.css skip the
custom header; all other checks apply; page CSP allows same-origin script,
style and fetch only. Evidence: tests/test_web_ui.py. After the first browser
test, those three fixed files no longer count against the request budget; all
API and unknown paths still do, with an exact Retry-After (1-60 s). Evidence:
test_page_files_do_not_use_up_the_api_budget_but_api_stays_limited.

Question retrieval (12 December, SEARCH.md): `cerca_per_domanda` reuses the
session transaction and department-filtered SELECT; scores use only the
question and one permitted document. Evidence in tests/test_question_search.py:
test_all_108_pairs_with_unique_markers_in_a_natural_question,
test_forbidden_rows_never_reach_python_or_the_scorer,
test_forbidden_changes_cannot_change_visible_results_or_order,
test_session_is_checked_before_question_validation.

Prompt v4 and retrieval tuning (12 December): multi-part retrieval
keeps the department-filtered SELECT and per-row scoring; sentence excerpts
reduce, but do not remove, exposure to injected text (a matching injected
sentence still reaches the model). Post-generation recheck verifies every
excerpt sentence. Evidence: test_two_part_questions_never_cross_departments,
test_excerpt_keeps_the_answer_sentence_and_drops_unrelated_sentences,
test_change_to_one_sentence_of_a_multi_sentence_excerpt_is_detected.

Not claimed: model answer quality, semantic grounding, prompt-injection
resistance (not yet evaluated), authentication of the Ollama port (any local
process can use it), or immediate termination of a runtime that sends nothing
(the worker ends at its 60 s read timeout while the caller has already returned).

## v5 additions (12 December)

- Instruction-like sentences in permitted documents are not given to the model
  (question_search.INSTRUCTION_LIKE). Defence in depth only: the prompt rules,
  citation validation and post-generation recheck remain.
- Answers are checked against their own cited excerpts before being shown;
  failing answers are retried once and then withheld (`unverified`). The checks
  see no identity, session or forbidden document.
- Synonym matching still scores one permitted row at a time after the
  department-filtered SELECT; tests check that synonym questions never return
  another department's documents.
- Software v6: the search-help call sends the model only the question and its
  key words (never documents, user, department or session). Its suggestions
  are untrusted, validated twice and can only widen matching inside rows the
  department-filtered SELECT already returned; a document must also contain
  one of the user's own words. Tests try suggestions pointing at HR-only words
  for every user. With the local model the adapter is created even when the
  first search finds nothing, but only the search-help call is made: no
  generation ever runs without permitted sources.


## v8 answering (13 December)

- The two new model calls receive only the question and sentences already in
  the permitted excerpts; no identity, role, department or forbidden text.
- The model returns numbers and booleans only; displayed text is copied by the
  program from permitted excerpts, so model output cannot add text to answers.
- Strict parsers: malformed sentence choice -> invalid response; malformed
  relevance verdicts -> every sentence rejected (fails closed).
- Same limits as before for each call: loopback endpoint, pinned digest, total
  deadline (per call, so up to three per question part), one slot.

## v7 meaning search (13 December)

- The embedding model runs only on 127.0.0.1 (literal loopback /api/embed URL,
  no proxy, no redirects, pinned digest checked at startup). EUR 0, no cloud.
- Sentence vectors are built by the launcher from the database, kept in memory
  only, and read during a request only for rows returned by the
  department-filtered SELECT. A test gives every sentence of every department
  a perfect similarity and checks that each user still receives only permitted
  documents.
- The embedding model receives either a document sentence (startup, no user)
  or the user's question text (no identity). Query vectors come from the
  trusted assistant code, never from the HTTP request; meaning search cannot be
  selected over HTTP.
- An embedding failure means no meaning search for that question, not an error
  and not a wider search.
- Limits: vectors are not encrypted in memory (same process that holds the
  database connection); meaning similarity can still pick a plausible but
  wrong permitted document, which the answer checks may or may not catch.

## Scale: groups and 1000 employees (14 December 2026)

Group-based access (team, project, second department) for the 1000-employee
synthetic company is described in docs/SCALE.md: the same permission
condition is in every SQL query that returns document content, group names
come only from program data and are checked in Python and by SQLite. Checks:
980,000 user-document pairs with 0 wrong; 0 secret markers shown in 3000
model answers (docs/BENCHMARK_SCALE.md). A passed check is evidence, not a
proof of general security.