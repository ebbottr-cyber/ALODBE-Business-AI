"""Authenticated loopback preview; worker disabled unless explicitly configured."""
import asyncio
import os
import secrets
import csv
import json
from decimal import Decimal
from datetime import date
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
from .catalog import Catalog, parse_csv, estimate
from .trendyol import TrendyolReader, SourceError
from .windows_job import verified_job
from .departments import Departments, LedgerInput, DraftInput


class ImportBody(BaseModel):
    csv: str = Field(min_length=1,max_length=512000)


class FeedBody(BaseModel):
    xml: str = Field(min_length=1,max_length=512000)


class PriceEstimate(BaseModel):
    price: Decimal
    costs: dict[str, Decimal | None]


class ProductResearch(BaseModel):
    gtin: str = Field(min_length=8,max_length=14)


class SellerPage(BaseModel):
    page: int = Field(default=0,ge=0,le=99)
    size: int = Field(default=20,ge=1,le=100)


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
    if enable_worker and (not token or not model_pid or not verified_job(model_pid)):
        raise ValueError('worker requires token and verified shared Windows job')

    @asynccontextmanager
    async def lifespan(app):
        db = Path(path or os.environ.get('ALODBE_BUSINESS_DB', 'var/jobs.sqlite3'))
        db.parent.mkdir(parents=True, exist_ok=True)
        app.state.queue = Queue(db)
        app.state.catalog = Catalog(db)
        app.state.departments = Departments(db)
        app.state.source_busy = asyncio.Lock()
        app.state.source_last_attempt = 0.0
        try:
            app.state.trendyol = TrendyolReader.from_env()
            app.state.trendyol_status = 'CONFIGURED_NOT_TESTED' if app.state.trendyol else 'DISABLED'
        except ValueError:
            app.state.trendyol = None
            app.state.trendyol_status = 'INVALID_CONFIGURATION' 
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

    app = FastAPI(title='ALODBE Business AI', version='1.0.12',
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
                'marketplace_connections':'READ_ONLY_OPT_IN'}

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

    @app.get('/api/catalog', dependencies=[Depends(auth)])
    def catalog():
        return {'observations':app.state.catalog.recent(),
                'sources':{'TRENDYOL':app.state.trendyol_status,
                           'HEPSIBURADA':'OPERATOR_CSV_ONLY','N11':'OPERATOR_CSV_ONLY'},
                'market_coverage':'UNKNOWN'}

    @app.post('/api/catalog/import', dependencies=[Depends(auth)])
    def import_catalog(body: ImportBody):
        if not memory_status(model_pid)['can_start_small_task']:
            raise HTTPException(503,'Kaynak koruması: işlem bekletildi')
        try:
            return app.state.catalog.add(parse_csv(body.csv))
        except (ValueError,csv.Error):
            raise HTTPException(400,'CSV doğrulaması başarısız; kayıt eklenmedi')

    @app.get('/api/catalog/compare/{gtin}', dependencies=[Depends(auth)])
    def compare_catalog(gtin: str):
        try:
            return app.state.catalog.compare(gtin)
        except ValueError:
            raise HTTPException(400,'Geçerli GTIN veya sınırlı satıcı sayısı gerekli')

    @app.post('/api/catalog/estimate', dependencies=[Depends(auth)])
    def catalog_estimate(body: PriceEstimate):
        try:
            return estimate(body.price,body.costs)
        except ValueError:
            raise HTTPException(400,'Geçersiz maliyet veya fiyat')

    @app.post('/api/catalog/research',status_code=201,dependencies=[Depends(auth)])
    def research_catalog(body: ProductResearch):
        try:
            report=app.state.catalog.compare(body.gtin)
            if not report['offers']:
                raise ValueError('no observations')
            evidence=json.dumps(report,ensure_ascii=False)
            if len(evidence)>16000:
                raise ValueError('evidence too large')
            job=app.state.queue.submit('commerce',
                 'Bu GTIN için sağlanan fiyat kanıtlarını karşılaştır. Eksik talep ve maliyetleri açıkça belirt.',
                 evidence=evidence)
            return {'id':job,'state':'QUEUED'}
        except ValueError:
            raise HTTPException(400,'Araştırma için geçerli GTIN ve yeterli, sınırlı kanıt gerekli')

    @app.post('/api/catalog/trendyol/read',dependencies=[Depends(auth)])
    async def read_trendyol(body: SellerPage):
        reader=app.state.trendyol
        if reader is None:
            raise HTTPException(503,'Trendyol salt okunur bağlantısı yapılandırılmadı')
        if not await asyncio.to_thread(lambda: memory_status(model_pid)['can_start_small_task']):
            raise HTTPException(503,'Kaynak koruması: işlem bekletildi')
        if app.state.source_busy.locked():
            raise HTTPException(409,'Kaynak zaten çalışıyor')
        async with app.state.source_busy:
            now=asyncio.get_running_loop().time()
            if app.state.source_last_attempt and now-app.state.source_last_attempt<10:
                raise HTTPException(429,'Kaynak istekleri arasında 10 saniye bekle')
            app.state.source_last_attempt=now
            try:
                rows,status=await reader.page(body.page,body.size)
                record=await asyncio.to_thread(app.state.catalog.add,rows)
                app.state.trendyol_status='READ_SUCCEEDED'
                return {**record,**status}
            except SourceError as exc:
                app.state.trendyol_status='READ_FAILED'
                raise HTTPException(502,str(exc))
            except ValueError:
                raise HTTPException(400,'Sayfa veya gözlem doğrulaması başarısız')

    @app.get('/api/finance',dependencies=[Depends(auth)])
    def ledger(scope: str,currency: str,start: date,end: date):
        try:
            return app.state.departments.ledger(scope,currency,start,end)
        except ValueError:
            raise HTTPException(400,'Geçersiz finans filtresi')

    @app.post('/api/finance',status_code=201,dependencies=[Depends(auth)])
    def entry(body: LedgerInput):
        if not memory_status(model_pid)['can_start_small_task']:
            raise HTTPException(503,'Kaynak koruması')
        try:
            return app.state.departments.add_entry(body)
        except ValueError:
            raise HTTPException(400,'Geçersiz kayıt veya kayıt sınırı')

    @app.get('/api/social',dependencies=[Depends(auth)])
    def social():
        return app.state.departments.social()

    @app.post('/api/social/draft',status_code=201,dependencies=[Depends(auth)])
    def draft_social(body: DraftInput):
        if not memory_status(model_pid)['can_start_small_task']:
            raise HTTPException(503,'Kaynak koruması')
        try:
            return app.state.departments.add_draft(body)
        except ValueError:
            raise HTTPException(400,'Geçersiz taslak veya kayıt sınırı')

    @app.post('/api/social/import',dependencies=[Depends(auth)])
    def import_feed(body: FeedBody):
        if not memory_status(model_pid)['can_start_small_task']:
            raise HTTPException(503,'Kaynak koruması')
        try:
            return app.state.departments.add_feed(body.xml.encode('utf-8'))
        except (ValueError,UnicodeError):
            raise HTTPException(400,'RSS doğrulaması başarısız')

    return app


app = create_app(
    model_pid=int(os.environ['ALODBE_BUSINESS_OLLAMA_PID']) if os.environ.get('ALODBE_BUSINESS_OLLAMA_PID') else None,
    enable_worker=os.environ.get('ALODBE_BUSINESS_ENABLE_WORKER') == '1')
