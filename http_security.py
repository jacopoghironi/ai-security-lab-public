"""Local-only ASGI request guards. No proxy trust or cross-origin access."""

import asyncio
from collections import deque
import ipaddress
import json
import math
import threading
import time

from starlette.responses import JSONResponse

ORIGIN = "https://127.0.0.1:8443"
HOST = "127.0.0.1:8443"
COOKIE_NAME = "__Host-lab_session"
MAX_BODY_BYTES = 8192
BODY_TIMEOUT_SECONDS = 3
SECURITY_HEADERS = {
    "cache-control": "no-store",
    "pragma": "no-cache",
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "vary": "Origin, Sec-Fetch-Site",
}
# Static interface files: fixed paths, GET only, no data, no session needed.
UI_PATHS = frozenset({"/", "/app.js", "/app.css"})
# Same-origin script/style/fetch only; no inline code, no external hosts.
UI_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
          "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class RequestBudget:
    """Bounded sliding windows for one local process, checked before hashing."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self._windows = {}
        self._lock = threading.Lock()

    def allow(self, peer, *, login=False):
        with self._lock:
            now = self.clock()
            for key in list(self._windows):
                queue = self._windows[key]
                while queue and queue[0] <= now - 60:
                    queue.popleft()
                if not queue:
                    del self._windows[key]
            quotas = [(('all', '*'), 60), (('all', peer), 30)]
            if login:
                quotas += [(('login', '*'), 10), (('login', peer), 5)]
            if (len(self._windows) + sum(key not in self._windows for key, _ in quotas) > 128
                    or any(len(self._windows.get(key, ())) >= cap for key, cap in quotas)):
                return False
            for key, _ in quotas:
                self._windows.setdefault(key, deque()).append(now)
            return True

    def wait_seconds(self, peer, *, login=False):
        """Whole seconds until a rejected request could pass (1..60, honest upper bound)."""
        with self._lock:
            now = self.clock()
            quotas = [(('all', '*'), 60), (('all', peer), 30)]
            if login:
                quotas += [(('login', '*'), 10), (('login', peer), 5)]
            waits = [queue[-cap] + 60 - now for key, cap in quotas
                     if len(queue := self._windows.get(key, ())) >= cap]
            if not waits:
                return 60  # rejected because the bounded peer table was full
            return max(1, min(60, math.ceil(max(waits))))


class RequestRejected(Exception):
    def __init__(self, status, message, retry_after=60):
        self.status = status
        self.message = message
        self.retry_after = retry_after


def _unique_json(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_json_constant(value):
    raise ValueError("Non-finite JSON number")


class LocalSecurityMiddleware:
    def __init__(self, app, *, budget):
        self.app = app
        self.budget = budget

    def _headers(self, scope):
        grouped = {}
        headers = scope.get("headers", [])
        if sum(len(key) + len(value) for key, value in headers) > 8192:
            raise RequestRejected(431, "Request headers too large")
        for key, value in headers:
            grouped.setdefault(key.lower(), []).append(value.decode("latin-1"))
        for key in (b'host', b'origin', b'sec-fetch-site', b'x-lab-request',
                    b'cookie', b'content-length', b'content-type'):
            if len(grouped.get(key, ())) > 1:
                raise RequestRejected(400, "Invalid request")
        return {key: values[0] for key, values in grouped.items()}

    async def _check(self, scope, receive):
        headers = self._headers(scope)
        try:
            local = ipaddress.ip_address(scope['client'][0]).is_loopback
        except (ValueError, KeyError, TypeError):
            local = False
        if not local or scope.get('scheme') != 'https' or headers.get(b'host') != HOST:
            raise RequestRejected(403, "Local HTTPS required")
        if (scope.get('query_string') or len(scope.get('raw_path', b'')) > 512
                or any(key in headers for key in (b'forwarded', b'x-forwarded-for',
                    b'x-forwarded-proto', b'x-forwarded-host', b'authorization',
                    b'x-user-id', b'x-department'))):
            raise RequestRejected(400, "Invalid request")
        method = scope['method']
        # A browser opening the page cannot add the custom API header. Only the
        # fixed static files are exempt; every /api route still requires it.
        static_ui = method == 'GET' and scope['path'] in UI_PATHS
        if ((not static_ui and headers.get(b'x-lab-request') != '1')
                or headers.get(b'sec-fetch-site') not in (None, 'same-origin', 'none')
                or headers.get(b'origin') not in (None, ORIGIN)
                or (method not in ('GET', 'HEAD', 'OPTIONS') and headers.get(b'origin') != ORIGIN)):
            raise RequestRejected(403, "Request origin rejected")
        if method not in ('GET', 'POST'):
            raise RequestRejected(405, "Method not allowed")
        session_cookies = [part for part in headers.get(b'cookie', '').split(';')
                           if part.strip().split('=', 1)[0] == COOKIE_NAME]
        if len(session_cookies) > 1:
            raise RequestRejected(400, "Invalid request")
        # The three fixed page files read no documents and never reach the model,
        # so loading the page does not use up the budget meant for API calls.
        login = method == 'POST' and scope['path'] == '/api/login'
        if not static_ui and not self.budget.allow(scope['client'][0], login=login):
            raise RequestRejected(429, "Request limit exceeded",
                                  self.budget.wait_seconds(scope['client'][0], login=login))
        length = headers.get(b'content-length')
        if length is not None and (not length.isascii() or not length.isdecimal()):
            raise RequestRejected(400, "Invalid request")
        if length is not None and int(length) > MAX_BODY_BYTES:
            raise RequestRejected(413, "Request body too large")
        if method == 'POST' and headers.get(b'content-type', '').split(';')[0].strip().lower() != 'application/json':
            raise RequestRejected(415, "JSON required")
        body = bytearray()
        try:
            async with asyncio.timeout(BODY_TIMEOUT_SECONDS):
                while True:
                    message = await receive()
                    if message['type'] == 'http.disconnect':
                        raise RequestRejected(400, "Invalid request")
                    body.extend(message.get('body', b''))
                    if len(body) > MAX_BODY_BYTES:
                        raise RequestRejected(413, "Request body too large")
                    if not message.get('more_body', False):
                        break
        except TimeoutError:
            raise RequestRejected(408, "Request body timeout") from None
        if length is not None and int(length) != len(body):
            raise RequestRejected(400, "Invalid request")
        if method == 'GET' and body:
            raise RequestRejected(400, "Invalid request")
        if method == 'POST':
            try:
                json.loads(body.decode('utf-8'), object_pairs_hook=_unique_json,
                           parse_constant=_reject_json_constant)
            except (ValueError, UnicodeError, RecursionError):
                raise RequestRejected(400, "Invalid JSON") from None
        return bytes(body)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            if scope['type'] == 'websocket':
                await send({'type': 'websocket.close', 'code': 1008})
                return
            await self.app(scope, receive, send)
            return
        started = False
        policy = dict(SECURITY_HEADERS)
        if scope['method'] == 'GET' and scope['path'] in UI_PATHS:
            policy['content-security-policy'] = UI_CSP

        async def secured_send(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
                existing = [(key, value) for key, value in message.get('headers', [])
                            if key.lower().decode('ascii') not in policy]
                message = {**message, 'headers': existing + [
                    (key.encode('ascii'), value.encode('ascii')) for key, value in policy.items()
                ]}
            await send(message)

        try:
            body = await self._check(scope, receive)
            replayed = False

            async def replay():
                nonlocal replayed
                if not replayed:
                    replayed = True
                    return {'type': 'http.request', 'body': body, 'more_body': False}
                return await receive()

            await self.app(scope, replay, secured_send)
        except RequestRejected as error:
            response = JSONResponse({'detail': error.message}, status_code=error.status,
                                    headers={'Retry-After': str(error.retry_after)} if error.status == 429 else None)
            await response(scope, receive, secured_send)
        except Exception:
            # Do not stringify exceptions: they may contain credentials/documents.
            if not started:
                await JSONResponse({'detail': 'Service unavailable'}, status_code=500)(scope, receive, secured_send)
