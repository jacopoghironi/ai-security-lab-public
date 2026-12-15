"""Certificate and live loopback HTTPS checks; listener always stopped."""

import contextlib
from datetime import timedelta
import io
import ipaddress
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from cryptography import x509
import httpx
import uvicorn

from api import create_app
from database import SQLiteDocumentStore, create_demo_database
from http_security import HOST, ORIGIN
from local_tls import create_local_certificate
from passwords import SCHEME, hash_password
import serve


class LocalTLSTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.root = Path(cls.directory.name)
        cls.cert, cls.key = create_local_certificate(cls.root / '.local/tls')
        cls.path = cls.root / 'data/lab.sqlite3'
        create_demo_database(cls.path)
        cls.password = 'Synthetic live TLS passphrase'
        salt, digest = hash_password(cls.password)
        with SQLiteDocumentStore(cls.path) as store:
            store._connection.execute(
                'INSERT INTO credentials (user_id,salt,password_hash,scheme,version) VALUES (?,?,?,?,1)',
                ('eng_01', salt, digest, SCHEME),
            )

    def test_self_signed_local_certificate_and_no_overwrite(self):
        certificate = x509.load_pem_x509_certificate(self.cert.read_bytes())
        self.assertEqual(certificate.subject, certificate.issuer)
        self.assertEqual(certificate.public_key().key_size, 3072)
        self.assertEqual(certificate.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
                         .get_values_for_type(x509.IPAddress), [ipaddress.ip_address('127.0.0.1')])
        self.assertFalse(certificate.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
        self.assertLessEqual(certificate.not_valid_after_utc-certificate.not_valid_before_utc,
                             timedelta(days=30, minutes=5))
        original_key = self.key.read_bytes()
        with self.assertRaises(FileExistsError):
            create_local_certificate(self.root / '.local/tls')
        self.assertEqual(self.key.read_bytes(), original_key)

    def test_supported_launcher_pins_local_tls_single_worker_and_no_proxy_logs(self):
        with patch.object(serve, '__file__', str(self.root / 'serve.py')):
            with patch.object(serve.uvicorn, 'run') as run, contextlib.redirect_stdout(io.StringIO()):
                serve.main()
        options = run.call_args.kwargs
        self.assertEqual((options['host'], options['port'], options['workers']), ('127.0.0.1', 8443, 1))
        self.assertFalse(options['proxy_headers'])
        self.assertFalse(options['access_log'])
        self.assertFalse(options['server_header'])
        self.assertEqual(options['limit_concurrency'], 8)
        self.assertEqual(options['ssl_context_factory'], serve.tls_context)
        context = serve.tls_context(None, lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER))
        self.assertGreaterEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_live_verified_https_login_reads_search_logout_and_no_plaintext(self):
        app = create_app(self.path)
        config = uvicorn.Config(app, host='127.0.0.1', port=0, proxy_headers=False,
                                ssl_certfile=str(self.cert), ssl_keyfile=str(self.key),
                                ssl_context_factory=serve.tls_context,
                                access_log=False, log_level='critical', server_header=False)
        server = uvicorn.Server(config)
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
        listener.listen(8)
        worker = threading.Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and worker.is_alive() and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertTrue(server.started, 'Loopback TLS listener did not start')
            context = ssl.create_default_context(cafile=str(self.cert))
            headers = {'Host': HOST, 'Origin': ORIGIN, 'X-Lab-Request': '1'}
            with httpx.Client(base_url=f'https://127.0.0.1:{port}', verify=context,
                              headers=headers, trust_env=False, timeout=5) as client:
                self.assertEqual(client.get('/api/health').status_code, 200)
                self.assertEqual(client.post('/api/login', json={'user_id': 'eng_01', 'password': self.password}).status_code, 200)
                self.assertEqual(client.get('/api/documents/DOC-002').status_code, 200)
                self.assertEqual(client.get('/api/documents/DOC-003').status_code, 404)
                self.assertEqual([row['id'] for row in client.post('/api/search', json={'query': 'release'}).json()['results']],
                                 ['DOC-002', 'DOC-009', 'DOC-010'])
                self.assertEqual(client.post('/api/logout', json={}).status_code, 204)
                self.assertEqual(client.get('/api/documents').status_code, 401)
            with self.assertRaises(httpx.HTTPError):
                httpx.get(f'https://127.0.0.1:{port}/api/health', trust_env=False, timeout=2)
            with self.assertRaises(httpx.HTTPError):
                httpx.get(f'http://127.0.0.1:{port}/api/health', trust_env=False, timeout=2)
        finally:
            server.should_exit = True
            worker.join(timeout=5)
            listener.close()
        self.assertFalse(worker.is_alive(), 'Test HTTPS listener remained running')
