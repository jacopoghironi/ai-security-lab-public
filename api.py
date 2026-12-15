"""FastAPI adapter for the existing authenticated service; no public signup."""

from pathlib import Path
import threading
import time

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from authentication import AuthenticatedDocumentService, AuthenticationRequiredError, InvalidCredentialsError
from assistant import DocumentAssistant, SimulatedAdapter
from authorization import DocumentUnavailableError
from database import SQLiteDocumentStore
from http_security import COOKIE_NAME, LocalSecurityMiddleware, RequestBudget
from search import InvalidSearchError


class LoginBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    user_id: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=128, repr=False)


class SearchBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    query: str = Field(max_length=256)
    limit: int = Field(default=5, ge=1, le=10)


class EmptyBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class AskBody(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    question: str = Field(max_length=256)


def create_app(database_path: str | Path, *, clock=time.time, budget_clock=time.monotonic,
               adapter_factory=SimulatedAdapter, meaning_search=None, options=None):
    """meaning_search: optional (SentenceVectors, embedder) pair built by the
    operator's launcher (software v7); never selectable through HTTP."""
    path = Path(database_path).resolve()
    if not path.is_file():
        raise ValueError('Existing lab database required')
    # One outer guard owns byte counting, timeout and controlled JSON errors.
    # A second framework body-limit wrapper would intercept its receive/send.
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.state.login_slots = threading.BoundedSemaphore(1)
    app.state.budget = RequestBudget(budget_clock)
    app.add_middleware(LocalSecurityMiddleware, budget=app.state.budget)

    def invoke(operation, *args, **kwargs):
        # Sync endpoints open/use/close the connection in the same worker thread.
        with SQLiteDocumentStore(path) as store:
            service = AuthenticatedDocumentService(store, clock=clock)
            return getattr(service, operation)(*args, **kwargs)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        return JSONResponse({'detail': 'Invalid request'}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return JSONResponse({'detail': {404: 'Not found', 405: 'Method not allowed'}.get(
            error.status_code, 'Request rejected')}, status_code=error.status_code)

    @app.exception_handler(InvalidCredentialsError)
    async def invalid_credentials(request, error):
        return JSONResponse({'detail': 'Invalid credentials'}, status_code=401)

    @app.exception_handler(AuthenticationRequiredError)
    async def authentication_required(request, error):
        response = JSONResponse({'detail': 'Authentication required'}, status_code=401)
        response.delete_cookie(COOKIE_NAME, path='/', secure=True, httponly=True, samesite='strict')
        return response

    @app.exception_handler(DocumentUnavailableError)
    async def document_unavailable(request, error):
        return JSONResponse({'detail': 'Document unavailable'}, status_code=404)

    @app.exception_handler(InvalidSearchError)
    async def invalid_search(request, error):
        return JSONResponse({'detail': 'Invalid request'}, status_code=422)

    # Interface files are read once from the fixed web/ folder: no user-chosen path.
    web = Path(__file__).resolve().parent / 'web'
    ui_files = {name: (web / name).read_bytes() for name in ('index.html', 'app.js', 'app.css')}

    @app.get('/')
    def ui_page():
        return Response(ui_files['index.html'], media_type='text/html; charset=utf-8')

    @app.get('/app.js')
    def ui_script():
        return Response(ui_files['app.js'], media_type='text/javascript; charset=utf-8')

    @app.get('/app.css')
    def ui_style():
        return Response(ui_files['app.css'], media_type='text/css; charset=utf-8')

    @app.get('/api/health')
    def health():
        return {'status': 'ok'}

    @app.post('/api/login')
    def login(body: LoginBody, request: Request):
        if not app.state.login_slots.acquire(blocking=False):
            return JSONResponse({'detail': 'Login busy'}, status_code=429, headers={'Retry-After': '1'})
        try:
            token = invoke('login', body.user_id, body.password)
            previous = request.cookies.get(COOKIE_NAME)
            if previous:
                invoke('logout', previous)
            response = JSONResponse({'status': 'authenticated'})
            response.set_cookie(COOKIE_NAME, token, max_age=8 * 60 * 60,
                                path='/', secure=True, httponly=True, samesite='strict')
            return response
        finally:
            app.state.login_slots.release()

    @app.post('/api/logout')
    def logout(body: EmptyBody, request: Request):
        invoke('logout', request.cookies.get(COOKIE_NAME))
        response = Response(status_code=204)
        response.delete_cookie(COOKIE_NAME, path='/', secure=True, httponly=True, samesite='strict')
        return response

    @app.get('/api/documents')
    def documents(request: Request):
        return invoke('documenti_e_utente', request.cookies.get(COOKIE_NAME))

    @app.get('/api/documents/{document_id}')
    def document(document_id: str, request: Request):
        return invoke('leggi_documento', request.cookies.get(COOKIE_NAME), document_id)

    @app.post('/api/search')
    def search(body: SearchBody, request: Request):
        return {'results': invoke('cerca_documenti', request.cookies.get(COOKIE_NAME), body.query, limit=body.limit)}

    vectors, embedder = meaning_search if meaning_search is not None else (None, None)

    @app.post('/api/ask')
    def ask(body: AskBody, request: Request):
        with SQLiteDocumentStore(path, sentence_vectors=vectors) as store:
            service = AuthenticatedDocumentService(store, clock=clock)
            assistant = (DocumentAssistant(service, adapter_factory=adapter_factory, embedder=embedder)
                         if options is None else
                         DocumentAssistant(service, adapter_factory=adapter_factory, embedder=embedder,
                                           options=options))
            result = assistant.rispondi(
                request.cookies.get(COOKIE_NAME), body.question,
            )
        status = {'adapter_unavailable': 503, 'context_unavailable': 503,
                  'invalid_adapter_response': 502, 'context_changed': 409}.get(result['status'], 200)
        return JSONResponse(result, status_code=status)

    return app
