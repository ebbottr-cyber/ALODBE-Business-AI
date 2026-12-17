"""Authenticated loopback preview; worker disabled unless explicitly configured."""
import asyncio
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from .core import memory_status
from .local_model import LocalOffice
from .office import ROLES
from .queue import Queue
from .worker import run_worker
from .ui import HTML


class Submission(BaseModel):
    role: str
    question: str = Field(min_length=1, max_length=4000)
    evidence: str = Field(default='', max_length=16000)
    due: float | None = None


def create_app(*, path=None, token=None, model_pid=None, enable_worker=False):
    if token is None:
        token = os.environ.get('ALODBE_BUSINESS_TOKEN', '')
    if token and len(token) < 32:
        raise ValueError('token must contain at least 32 characters')
    if enable_worker and (not token or not model_pid):
        raise ValueError('worker requires token and dedicated model PID')

    @asynccontextmanager
    async def lifespan(app):
        db = Path(path or os.environ.get('ALODBE_BUSINESS_DB', 'var/jobs.sqlite3'))
        db.parent.mkdir(parents=True, exist_ok=True)
        app.state.queue = Queue(db)
        stop = asyncio.Event()
        worker = None
        if enable_worker:
            worker = asyncio.create_task(run_worker(
                app.state.queue, LocalOffice(), stop,
                lambda: memory_status(model_pid)['can_start_model_task']))
        app.state.worker = worker
        try:
            yield
        finally:
            stop.set()
            if worker:
                try:
                    await asyncio.wait_for(worker, timeout=10)
                except (TimeoutError, asyncio.CancelledError):
                    pass  # Lease expiry makes interrupted work REVIEW on next claim.
                except Exception:
                    pass  # Failure state has already been exposed while running.

    app = FastAPI(title='ALODBE Business AI', version='1.0.11',
                  lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1','localhost'])

    def auth(authorization: str | None = Header(default=None)):
        if not token:
            raise HTTPException(503, 'Yerel erişim anahtarı oluşturulmadı')
        if not secrets.compare_digest((authorization or '').encode(), ('Bearer '+token).encode()):
            raise HTTPException(401, 'Yetkisiz erişim')

    @app.middleware('http')
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        return response

    @app.get('/', response_class=HTMLResponse)
    def home():
        return HTML

    @app.get('/api/health')
    def health():
        return {'status':'ok', 'stage':'integration_preview', 'external_actions_enabled':False,
                'marketplace_connections':'NOT_CONFIGURED'}

    @app.get('/api/resources', dependencies=[Depends(auth)])
    def resources():
        return memory_status(model_pid)

    @app.get('/api/jobs', dependencies=[Depends(auth)])
    def jobs():
        worker = app.state.worker
        return {'roles':list(ROLES), 'jobs':app.state.queue.list(),
                'worker': 'DISABLED' if worker is None else ('STOPPED' if worker.done() else 'STARTED')}

    @app.post('/api/jobs', status_code=201, dependencies=[Depends(auth)])
    def submit(body: Submission):
        try:
            job = app.state.queue.submit(body.role,body.question,body.due,body.evidence)
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from exc
        return {'id':job,'state':'QUEUED'}

    @app.delete('/api/jobs/{job}', dependencies=[Depends(auth)])
    def cancel(job: str):
        if not app.state.queue.cancel(job):
            raise HTTPException(409,'Yalnızca bekleyen görev iptal edilebilir')
        return {'id':job,'state':'CANCELLED'}

    return app


app = create_app(
    model_pid=int(os.environ['ALODBE_BUSINESS_OLLAMA_PID']) if os.environ.get('ALODBE_BUSINESS_OLLAMA_PID') else None,
    enable_worker=os.environ.get('ALODBE_BUSINESS_ENABLE_WORKER') == '1')
