"""Local web interface: served safely, gets no special rights, renders text only."""

import hashlib
from pathlib import Path
import re
import secrets
import tempfile
import unittest

from fastapi.testclient import TestClient

from api import create_app
from assistant import AdapterResponse
from database import SQLiteDocumentStore, create_demo_database
from http_security import COOKIE_NAME, ORIGIN, UI_PATHS
from passwords import SCHEME, hash_password

ROOT = Path(__file__).resolve().parents[1]
PASSWORD = 'Synthetic web interface passphrase'


class WebInterfaceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'lab.sqlite3'
        create_demo_database(self.path)
        self.token = secrets.token_urlsafe(32)
        salt, digest = hash_password(PASSWORD)
        with SQLiteDocumentStore(self.path) as store:
            store._connection.execute(
                'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                ('eng_01', salt, digest, SCHEME))
            store._connection.execute('INSERT INTO sessions VALUES (?,?,?,?,?,?)', (
                hashlib.sha256(self.token.encode()).hexdigest(), 'eng_01', 'engineering', 1000, 1000, 29800))
        self.behavior = None
        owner = self

        class ScriptedAdapter:
            def generate(self, request):
                return owner.behavior(request)

        self.app = create_app(self.path, clock=lambda: 1000, adapter_factory=ScriptedAdapter)
        # A browser opening the page: no custom API header, Sec-Fetch-Site none.
        self.browser = TestClient(self.app, base_url=ORIGIN, client=('127.0.0.1', 50000),
                                  raise_server_exceptions=False)
        self.addCleanup(self.browser.close)

    def test_page_and_assets_load_without_api_header_with_strict_csp(self):
        for path, kind in (('/', 'text/html'), ('/app.js', 'text/javascript'), ('/app.css', 'text/css')):
            response = self.browser.get(path, headers={'Sec-Fetch-Site': 'none' if path == '/' else 'same-origin'})
            with self.subTest(path=path):
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.headers['content-type'].startswith(kind))
                csp = response.headers['content-security-policy']
                self.assertIn("default-src 'none'", csp)
                self.assertIn("script-src 'self'", csp)
                self.assertIn("connect-src 'self'", csp)
                self.assertNotIn('unsafe-inline', csp)
                self.assertNotIn('unsafe-eval', csp)
                self.assertEqual(response.headers['x-frame-options'], 'DENY')
                self.assertEqual(response.headers['cache-control'], 'no-store')

    def test_exemption_is_limited_to_the_static_files(self):
        self.assertEqual(UI_PATHS, {'/', '/app.js', '/app.css'})
        for path in ('/api/documents', '/api/health', '/index.html', '/web/app.js', '/../api.py', '/app.js/'):
            with self.subTest(path=path):
                self.assertIn(self.browser.get(path).status_code, (403, 404))
        # API responses keep the stricter policy.
        api = self.browser.get('/api/health', headers={'X-Lab-Request': '1'})
        self.assertEqual(api.headers['content-security-policy'].split(';')[0], "default-src 'none'")
        self.assertNotIn("script-src", api.headers['content-security-policy'])

    def test_static_files_still_get_transport_and_origin_checks(self):
        self.assertEqual(self.browser.get('/', headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)
        self.assertEqual(self.browser.get('/', headers={'Origin': 'https://evil.example'}).status_code, 403)
        self.assertEqual(self.browser.get('/?x=1').status_code, 400)
        self.assertEqual(self.browser.post('/', json={}).status_code, 403)
        with TestClient(self.app, base_url=ORIGIN, client=('192.0.2.10', 50000)) as remote:
            self.assertEqual(remote.get('/').status_code, 403)
        with TestClient(self.app, base_url='http://127.0.0.1:8443', client=('127.0.0.1', 50000)) as plain:
            self.assertEqual(plain.get('/').status_code, 403)

    def test_page_files_do_not_use_up_the_api_budget_but_api_stays_limited(self):
        now = [5000.0]
        app = create_app(self.path, clock=lambda: 1000, budget_clock=lambda: now[0])
        with TestClient(app, base_url=ORIGIN, client=('127.0.0.1', 50001)) as browser:
            for _ in range(40):  # many page reloads: 120 static requests
                for path in ('/', '/app.js', '/app.css'):
                    self.assertEqual(browser.get(path).status_code, 200)
            api = {'X-Lab-Request': '1'}
            for _ in range(30):
                self.assertEqual(browser.get('/api/health', headers=api).status_code, 200)
                now[0] += 1
            blocked = browser.get('/api/health', headers=api)
            self.assertEqual(blocked.status_code, 429)
            # The oldest of the 30 calls expires 60 s after it was made: 30 s from now.
            self.assertEqual(blocked.headers['retry-after'], '30')
            # Unknown paths are not page files: they still count.
            self.assertIn(browser.get('/favicon.ico').status_code, (403, 429))
            now[0] += 30
            self.assertEqual(browser.get('/api/health', headers=api).status_code, 200)

    def test_interface_waits_for_retry_after_instead_of_letting_the_user_click(self):
        script = (ROOT / 'web/app.js').read_text(encoding='utf-8')
        self.assertIn("headers.get('Retry-After')", script)
        self.assertIn('Math.min(Math.max(retry, 1), 60)', script)
        self.assertIn('startCooldown(button', script)
        self.assertNotIn('Please wait a minute', script)

    def test_page_gives_no_access_without_a_session(self):
        page = self.browser.get('/')
        self.assertNotIn('set-cookie', page.headers)
        self.assertEqual(self.browser.get('/api/documents', headers={'X-Lab-Request': '1'}).status_code, 401)
        for document_id in ('DOC-002', 'DOC-003'):
            self.assertEqual(self.browser.get('/api/documents/' + document_id,
                                              headers={'X-Lab-Request': '1'}).status_code, 401)

    def test_interface_source_never_renders_html_or_loads_external_code(self):
        script = (ROOT / 'web/app.js').read_text(encoding='utf-8')
        page = (ROOT / 'web/index.html').read_text(encoding='utf-8')
        style = (ROOT / 'web/app.css').read_text(encoding='utf-8')
        for forbidden in ('innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval(',
                          'new Function', 'localStorage', 'sessionStorage', 'document.cookie', 'console.'):
            self.assertNotIn(forbidden, script, forbidden)
        self.assertIn("'X-Lab-Request': '1'", script)
        self.assertIn('textContent', script)
        for text in (script, page, style):
            self.assertIsNone(re.search(r'https?://|//[a-z0-9.-]+\.[a-z]{2,}/', text))
        self.assertNotIn('<script>', page)      # no inline script (CSP would block it anyway)
        self.assertNotIn('style=', page)        # no inline styles
        self.assertNotIn('onclick', page)
        self.assertIn('type="password"', page)

    def test_html_in_model_answer_is_returned_as_json_data_not_markup(self):
        # The page shows answer/sources with textContent; the API marks them as JSON, never HTML.
        self.behavior = lambda request: AdapterResponse('<img src=x onerror=alert(1)>', ('DOC-002',))
        api = TestClient(self.app, base_url=ORIGIN, headers={'Origin': ORIGIN, 'X-Lab-Request': '1'},
                         client=('127.0.0.1', 50000), raise_server_exceptions=False)
        self.addCleanup(api.close)
        self.assertEqual(api.post('/api/ask', json={'question': 'release'}).status_code, 401)
        api.cookies.set(COOKIE_NAME, self.token, domain='127.0.0.1', path='/')
        response = api.post('/api/ask', json={'question': 'release'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['content-type'], 'application/json')
        self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
        self.assertEqual(response.json()['answer'], '<img src=x onerror=alert(1)>')
        self.assertEqual("default-src 'none'", response.headers['content-security-policy'].split(';')[0])


if __name__ == '__main__':
    unittest.main()
