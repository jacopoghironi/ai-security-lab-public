"""The supported launcher binds HTTPS to loopback only, with one worker."""

from pathlib import Path
import ssl

import uvicorn

from api import create_app


def tls_context(config, default_factory):
    context = default_factory()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def main():
    root = Path(__file__).parent
    cert, key = root / '.local/tls/cert.pem', root / '.local/tls/key.pem'
    if not cert.is_file() or not key.is_file():
        raise SystemExit('First run: python local_tls.py. No server started.')
    app = create_app(root / 'data/lab.sqlite3')
    print('Local API: https://127.0.0.1:8443. Stop with Ctrl+C. No public listener.')
    uvicorn.run(app, host='127.0.0.1', port=8443, workers=1, proxy_headers=False,
                ssl_certfile=str(cert), ssl_keyfile=str(key), ssl_context_factory=tls_context,
                access_log=False, log_level='critical', server_header=False,
                limit_concurrency=8, backlog=16, timeout_keep_alive=3,
                h11_max_incomplete_event_size=8192)


if __name__ == '__main__':
    main()
