"""HTTP adapter tests, synthetic fixtures only; no canonical DB credentials."""

import asyncio
import hashlib
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import authentication
import http_security
from api import create_app
from authentication import AuthenticatedDocumentService
from database import SQLiteDocumentStore, create_demo_database
from http_security import COOKIE_NAME, HOST, ORIGIN, LocalSecurityMiddleware, RequestBudget
from passwords import SCHEME, hash_password
import test_document_reads

PASSWORD = 'Synthetic HTTPS API passphrase'
HEADERS = {'Origin': ORIGIN, 'X-Lab-Request': '1'}


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.credential = hash_password(PASSWORD)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'lab.sqlite3'
        create_demo_database(self.path)
        self.now = 1000.0
        self.monotonic = 1000.0
        self.token = secrets.token_urlsafe(32)
        salt, digest = self.credential
        with SQLiteDocumentStore(self.path) as store:
            for user in ('eng_01', 'eng_02', 'support_01', 'support_02', 'hr_01', 'hr_02'):
                store._connection.execute(
                    'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                    (user, salt, digest, SCHEME),
                )
            store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
                hashlib.sha256(self.token.encode()).hexdigest(), 'eng_01', 'engineering', 1000, 1000, 29800,
            ))
        self.app = create_app(self.path, clock=lambda: self.now, budget_clock=lambda: self.monotonic)
        self.client = self.make_client()
        self.addCleanup(self.client.close)
        self.client.cookies.set(COOKIE_NAME, self.token, domain='127.0.0.1', path='/')

    def make_client(self, peer='127.0.0.1', base_url=ORIGIN):
        return TestClient(self.app, base_url=base_url, headers=HEADERS,
                          client=(peer, 50000), raise_server_exceptions=False)

    def login(self, **extra):
        return self.client.post('/api/login', json={'user_id': 'eng_01', 'password': PASSWORD, **extra})

    def test_login_cookie_attributes_and_no_bearer_in_json(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'authenticated'})
        cookie = response.headers['set-cookie']
        for attribute in (COOKIE_NAME+'=', 'HttpOnly', 'Secure', 'SameSite=strict', 'Path=/', 'Max-Age=28800'):
            self.assertIn(attribute, cookie)
        self.assertNotIn('Domain=', cookie)
        self.assertNotIn(self.client.cookies.get(COOKIE_NAME), response.text)
        with SQLiteDocumentStore(self.path) as store:
            with self.assertRaises(PermissionError):
                AuthenticatedDocumentService(store, clock=lambda: self.now).leggi_documento(self.token, 'DOC-002')

    def test_complete_login_read_search_logout_flow(self):
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(len(self.client.get('/api/documents').json()['titles']), 10)
        document = self.client.get('/api/documents/DOC-002')
        self.assertEqual(document.status_code, 200)
        self.assertEqual(set(document.json()), {'id', 'title', 'text'})
        results = self.client.post('/api/search', json={'query': 'release'}).json()['results']
        self.assertEqual([row['id'] for row in results], ['DOC-002', 'DOC-009', 'DOC-010'])
        self.assertTrue(all(set(row) == {'id', 'title', 'excerpt'} for row in results))
        self.assertEqual(self.client.post('/api/logout', json={}).status_code, 204)
        self.assertEqual(self.client.get('/api/documents').status_code, 401)
        self.assertEqual(self.client.post('/api/logout', json={}).status_code, 204)

    def test_documents_response_names_the_session_user_from_the_server(self):
        # The page shows who is signed in; the name comes from the session, not the browser.
        self.assertEqual(self.login().status_code, 200)
        body = self.client.get('/api/documents').json()
        self.assertEqual(set(body), {'titles', 'user'})
        self.assertEqual(body['user'], {'id': 'eng_01', 'department': 'engineering'})
        self.assertNotIn(self.token, self.client.get('/api/documents').text)
        self.assertEqual(self.client.post('/api/logout', json={}).status_code, 204)
        response = self.client.get('/api/documents')
        self.assertEqual(response.status_code, 401)
        self.assertNotIn('eng_01', response.text)

    def test_all_108_http_read_and_search_pairs_through_real_logins(self):
        with SQLiteDocumentStore(self.path) as store:
            for number in range(1, 19):
                store._connection.execute('UPDATE documents SET text=text || ? WHERE id=?',
                                          (f' HttpMarker{number:03}End', f'DOC-{number:03}'))
        for user, allowed in (('eng_01', test_document_reads.DocumentReadTests.ENGINEERING_IDS),
                              ('eng_02', test_document_reads.DocumentReadTests.ENGINEERING_IDS),
                              ('support_01', test_document_reads.DocumentReadTests.SUPPORT_IDS),
                              ('support_02', test_document_reads.DocumentReadTests.SUPPORT_IDS),
                              ('hr_01', test_document_reads.DocumentReadTests.HR_IDS),
                              ('hr_02', test_document_reads.DocumentReadTests.HR_IDS)):
            self.monotonic += 61  # Server fixture clock, not a request option.
            self.assertEqual(self.client.post('/api/login', json={'user_id': user, 'password': PASSWORD}).status_code, 200)
            for number in range(1, 19):
                self.monotonic += 61
                document_id = f'DOC-{number:03}'
                response = self.client.get('/api/documents/'+document_id)
                with self.subTest(user=user, document_id=document_id):
                    self.assertEqual(response.status_code, 200 if document_id in allowed else 404)
                    if document_id in allowed:
                        self.assertEqual(response.json()['id'], document_id)
                    else:
                        self.assertEqual(response.json(), {'detail': 'Document unavailable'})
                    search = self.client.post('/api/search', json={'query': f'HttpMarker{number:03}End'})
                    self.assertEqual(search.status_code, 200)
                    self.assertEqual([row['id'] for row in search.json()['results']],
                                     [document_id] if document_id in allowed else [])

    def test_forbidden_and_missing_have_identical_http_errors(self):
        denied = self.client.get('/api/documents/DOC-003')
        missing = self.client.get('/api/documents/DOC-999')
        self.assertEqual((denied.status_code, denied.content), (missing.status_code, missing.content))
        self.assertEqual(denied.json(), {'detail': 'Document unavailable'})

    def test_no_session_or_forged_identity_reaches_document_backend(self):
        with patch.object(SQLiteDocumentStore, '_document_for', side_effect=AssertionError('Forbidden backend call')):
            for cookie in ('eng_01', 'hr_01', secrets.token_urlsafe(32), ''):
                self.client.cookies.clear()
                self.client.cookies.set(COOKIE_NAME, cookie, domain='127.0.0.1', path='/')
                response = self.client.get('/api/documents/DOC-003')
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.json(), {'detail': 'Authentication required'})
        self.client.cookies.clear()
        self.assertEqual(self.client.get('/api/documents').status_code, 401)
        self.assertEqual(self.client.post('/api/search', json={'query': 'Friday'}).status_code, 401)

    def test_expiry_and_role_change_apply_at_http_boundary(self):
        self.now = 1900
        self.assertEqual(self.client.get('/api/documents').status_code, 401)
        self.assertIn('Max-Age=0', self.client.get('/api/documents').headers['set-cookie'])
        self.now = 1000
        self.assertEqual(self.login().status_code, 200)
        with SQLiteDocumentStore(self.path) as store:
            store._connection.execute("UPDATE users SET department='hr' WHERE id='eng_01'")
        self.assertEqual(self.client.post('/api/search', json={'query': 'Friday'}).status_code, 401)

    def test_login_errors_are_generic_for_wrong_and_unknown_users(self):
        responses = [self.client.post('/api/login', json={'user_id': user, 'password': 'Wrong synthetic password'})
                     for user in ('eng_01', 'missing_01')]
        self.assertTrue(all(r.status_code == 401 and r.json() == {'detail': 'Invalid credentials'} for r in responses))

    def test_extra_fields_and_invalid_login_types_rejected_before_hash(self):
        bodies = [
            {'user_id': 'eng_01', 'password': PASSWORD, 'department': 'hr'},
            {'user_id': 'eng_01', 'password': PASSWORD, 'is_admin': True},
            {'user_id': 'eng_01', 'password': 'x' * 129},
            {'user_id': 1, 'password': PASSWORD},
            {'user_id': 'eng_01', 'password': False},
        ]
        with patch.object(authentication, 'verify_password', side_effect=AssertionError('Unexpected KDF')):
            for body in bodies:
                self.monotonic += 61
                response = self.client.post('/api/login', json=body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {'detail': 'Invalid request'})
                self.assertNotIn(PASSWORD, response.text)

    def test_search_rejects_identity_overrides_and_invalid_limits(self):
        for body in ({'query': 'Friday', 'user_id': 'hr_01'}, {'query': 'Friday', 'department': 'hr'},
                     {'query': 'release', 'limit': True}, {'query': 'release', 'limit': 11},
                     {'query': 'x' * 257}):
            response = self.client.post('/api/search', json=body)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {'detail': 'Invalid request'})
        self.assertEqual(self.client.post('/api/search', json={'query': ''}).json(), {'results': []})
        self.assertEqual(self.client.post('/api/search', json={'query': 'Friday'}).json(), {'results': []})

    def test_foreign_null_missing_or_similar_origin_rejected_before_hash(self):
        for origin in ('https://evil.example', 'null', ORIGIN+'.evil.example', 'http://127.0.0.1:8443', None):
            request = self.client.build_request('POST', '/api/login', json={'user_id': 'eng_01', 'password': PASSWORD})
            if origin is None:
                del request.headers['origin']
            else:
                request.headers['origin'] = origin
            with patch.object(authentication, 'verify_password', side_effect=AssertionError('Unexpected KDF')):
                response = self.client.send(request)
            self.assertEqual(response.status_code, 403)

    def test_custom_header_and_fetch_metadata_required_for_browser_requests(self):
        request = self.client.build_request('GET', '/api/documents')
        del request.headers['x-lab-request']
        self.assertEqual(self.client.send(request).status_code, 403)
        for fetch_site in ('cross-site', 'same-site'):
            self.assertEqual(self.client.get('/api/documents', headers={'Sec-Fetch-Site': fetch_site}).status_code, 403)
        self.assertEqual(self.client.get('/api/documents', headers={'Sec-Fetch-Site': 'same-origin'}).status_code, 200)

    def test_simple_forms_and_cors_preflights_are_not_allowed(self):
        response = self.client.post('/api/login', content='user_id=eng_01&password=anything',
                                    headers={'Content-Type': 'application/x-www-form-urlencoded'})
        self.assertEqual(response.status_code, 415)
        preflight = self.client.options('/api/login', headers={'Origin': 'https://evil.example',
                                                               'Access-Control-Request-Method': 'POST'})
        self.assertEqual(preflight.status_code, 403)
        self.assertNotIn('access-control-allow-origin', preflight.headers)

    def test_nonloopback_plain_http_and_wrong_host_are_denied(self):
        with self.make_client(peer='192.0.2.10') as client:
            self.assertEqual(client.get('/api/health').status_code, 403)
        with self.make_client(base_url='http://127.0.0.1:8443') as client:
            self.assertEqual(client.get('/api/health').status_code, 403)
        for host in ('evil.example', '127.0.0.1:8443.evil.example', 'localhost:8443'):
            self.assertEqual(self.client.get('/api/health', headers={'Host': host}).status_code, 403)

    def test_forwarded_identity_authorization_and_query_string_are_rejected(self):
        for headers in ({'X-Forwarded-For': '127.0.0.2'}, {'X-Forwarded-Proto': 'https'},
                        {'X-User-Id': 'hr_01'}, {'X-Department': 'hr'}, {'Authorization': 'Bearer '+self.token}):
            self.assertEqual(self.client.get('/api/documents', headers=headers).status_code, 400)
        self.assertEqual(self.client.get('/api/documents?user_id=hr_01').status_code, 400)
        self.assertEqual(self.client.get('/api/documents?token='+self.token).status_code, 400)

    def test_duplicate_security_headers_and_session_cookies_rejected(self):
        response = self.client.get('/api/health', headers=[('Host', HOST), ('Host', HOST)])
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/documents', headers={'Cookie': f'{COOKIE_NAME}={self.token}; {COOKIE_NAME}=other'})
        self.assertEqual(response.status_code, 400)

    def test_oversized_and_chunked_bodies_rejected_before_hash(self):
        with patch.object(authentication, 'verify_password', side_effect=AssertionError('Unexpected KDF')):
            for content in (b'x' * 8193, iter([b'{"password":"', b'x' * 8193, b'"}'])):
                response = self.client.post('/api/login', content=content, headers={'Content-Type': 'application/json'})
                self.assertEqual(response.status_code, 413)
                self.assertEqual(response.json(), {'detail': 'Request body too large'})
                self.assertEqual(response.headers['cache-control'], 'no-store')
            response = self.client.post('/api/login', content=b'{}', headers={'Content-Length': '8193', 'Content-Type': 'application/json'})
            self.assertEqual(response.status_code, 413)

    def test_duplicate_malformed_and_nonfinite_json_are_generic_errors(self):
        for body in ('{"query":"one","query":"two"}', '{"limit":NaN}', '{', '\ud800'):
            content = body.encode('utf-8', errors='surrogatepass')
            response = self.client.post('/api/search', content=content, headers={'Content-Type': 'application/json'})
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json(), {'detail': 'Invalid JSON'})

    def test_transport_metadata_limits_reject_bad_lengths_headers_and_get_body(self):
        self.assertEqual(self.client.get('/api/health', headers={'X-Padding': 'x' * 8192}).status_code, 431)
        self.assertEqual(self.client.get('/' + 'x' * 513).status_code, 400)
        for value in ('-1', 'invalid', '3'):
            response = self.client.post('/api/search', content=b'{}',
                                        headers={'Content-Type': 'application/json', 'Content-Length': value})
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.request('GET', '/api/documents', content=b'body-not-allowed').status_code, 400)

    def test_validation_and_unexpected_errors_never_echo_sensitive_values(self):
        sentinel = 'SyntheticSensitiveSentinel'
        response = self.client.post('/api/login', json={'user_id': 'eng_01', 'password': PASSWORD, sentinel: sentinel})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(sentinel, response.text)
        self.assertNotIn(PASSWORD, response.text)
        with patch.object(SQLiteDocumentStore, '_document_for', side_effect=RuntimeError(sentinel)):
            response = self.client.get('/api/documents/DOC-002')
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {'detail': 'Service unavailable'})
        self.assertNotIn(sentinel, response.text)

    def test_security_headers_on_success_denial_validation_and_server_error(self):
        responses = [self.client.get('/api/health'), self.client.get('/api/documents/DOC-003'),
                     self.client.post('/api/search', json={'query': True})]
        with patch.object(SQLiteDocumentStore, '_document_for', side_effect=RuntimeError('test fault')):
            responses.append(self.client.get('/api/documents/DOC-002'))
        for response in responses:
            self.assertEqual(response.headers['cache-control'], 'no-store')
            self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
            self.assertEqual(response.headers['referrer-policy'], 'no-referrer')
            self.assertEqual(response.headers['x-frame-options'], 'DENY')
            self.assertIn("default-src 'none'", response.headers['content-security-policy'])

    def test_login_ip_budget_is_enforced_before_scrypt_and_expires(self):
        with patch.object(authentication, 'verify_password', return_value=False) as hashing:
            for _ in range(5):
                self.assertEqual(self.login().status_code, 401)
            response = self.login()
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers['retry-after'], '60')
            self.assertEqual(hashing.call_count, 5)
            self.monotonic += 60
            self.assertEqual(self.login().status_code, 401)
            self.assertEqual(hashing.call_count, 6)

    def test_global_login_budget_cannot_be_bypassed_by_another_loopback_peer(self):
        with patch.object(authentication, 'verify_password', return_value=False) as hashing:
            for peer in ('127.0.0.2', '127.0.0.3'):
                with self.make_client(peer=peer) as client:
                    for _ in range(5):
                        self.assertEqual(client.post('/api/login', json={'user_id': 'missing', 'password': PASSWORD}).status_code, 401)
            with self.make_client(peer='127.0.0.4') as client:
                self.assertEqual(client.post('/api/login', json={'user_id': 'missing', 'password': PASSWORD}).status_code, 429)
            self.assertEqual(hashing.call_count, 10)

    def test_general_request_budget_and_hash_concurrency_slot(self):
        self.app.state.login_slots.acquire()
        try:
            with patch.object(authentication, 'verify_password', side_effect=AssertionError('Unexpected KDF')):
                self.assertEqual(self.login().status_code, 429)
        finally:
            self.app.state.login_slots.release()
        for _ in range(29):
            self.assertEqual(self.client.get('/api/health').status_code, 200)
        self.assertEqual(self.client.get('/api/health').status_code, 429)

    def test_no_public_setup_docs_or_unsafe_redirect_routes(self):
        for route in ('/docs', '/openapi.json', '/api/set-password', '/api/documents/'):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 404)
            self.assertNotIn('location', response.headers)
        self.assertEqual(self.client.delete('/api/documents/DOC-002').status_code, 405)

    def test_missing_database_does_not_create_one(self):
        missing = Path(self.directory.name) / 'missing.sqlite3'
        with self.assertRaises(ValueError):
            create_app(missing)
        self.assertFalse(missing.exists())


class TransportGuardTests(unittest.TestCase):
    def test_slow_stream_times_out_before_dispatch(self):
        async def run():
            messages = []

            async def downstream(scope, receive, send):
                self.fail('Timed-out request reached endpoint')

            async def receive():
                await asyncio.sleep(1)
                return {'type': 'http.request', 'body': b'{}'}

            async def send(message):
                messages.append(message)

            scope = {'type': 'http', 'method': 'POST', 'path': '/api/login', 'raw_path': b'/api/login',
                     'scheme': 'https', 'client': ('127.0.0.1', 12345), 'query_string': b'',
                     'headers': [(b'host', HOST.encode()), (b'origin', ORIGIN.encode()),
                                 (b'x-lab-request', b'1'), (b'content-type', b'application/json')]}
            with patch.object(http_security, 'BODY_TIMEOUT_SECONDS', 0.02):
                await LocalSecurityMiddleware(downstream, budget=RequestBudget())(scope, receive, send)
            self.assertEqual(messages[0]['status'], 408)
        asyncio.run(run())

    def test_global_general_budget_and_bounded_peer_state(self):
        now = 1000
        budget = RequestBudget(lambda: now)
        for n in range(60):
            self.assertTrue(budget.allow(f'127.0.0.{n+1}'))
        self.assertFalse(budget.allow('127.0.0.100'))
        now += 60
        self.assertTrue(budget.allow('127.0.0.100'))
        self.assertLessEqual(len(budget._windows), 128)
