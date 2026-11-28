"""Local REST/SSE application with optional supervised execution."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.concurrency import run_in_threadpool

from researchradar.models import (AgentRun, AuditEvent, Briefing, Discovery,
    InterdisciplinaryLens, ProfileUpdate, ResearcherProfile, ResearchPaper, utc_now)
from researchradar.storage.database import Database, StorageConflict
from researchradar.storage.discoveries import get_discovery, get_lens
from researchradar.web.events import event_stream
from researchradar.web.schemas import (Dashboard, DiscoveryDetail, LensDetail,
    Page, PublicSettings, RunAccepted, Status)

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]

class APIError(Exception):
    def __init__(self, status, code, message, retryable=False):
        self.status, self.code, self.message, self.retryable = status, code, message, retryable


def error_response(status, code, message, retryable=False):
    return JSONResponse(status_code=status, content={'error': {'code': code,
        'message': message, 'retryable': retryable}})


def create_app(settings=None, db=None, supervisor=None):
    if settings is None:
        from researchradar.config import get_settings
        settings = get_settings()
    if db is None:
        db = Database(settings.database_path)
    mode = settings.radar_mode
    static = Path(__file__).parent / 'static'

    @asynccontextmanager
    async def lifespan(app):
        settings.initialise_directories()
        db.initialise()
        if supervisor is not None:
            await run_in_threadpool(supervisor.startup)
        try:
            yield
        finally:
            if supervisor is not None:
                await run_in_threadpool(supervisor.shutdown)

    app = FastAPI(title='ResearchRadar', version='0.2.0', lifespan=lifespan,
                  redoc_url=None)
    app.state.db = db
    app.state.supervisor = supervisor

    @app.middleware('http')
    async def local_only(request, call_next):
        # Reject DNS rebinding and browser cross-origin writes. No CORS middleware.
        host = request.headers.get('host', '')
        try:
            parsed = urlsplit('http://' + host)
            port = parsed.port
            canonical = ('[' + parsed.hostname + ']' if parsed.hostname == '::1' else parsed.hostname)
            expected = canonical if port is None else f'{canonical}:{port}'
            valid_host = (parsed.hostname in ('127.0.0.1', 'localhost', '::1')
                          and host == expected and parsed.username is None
                          and parsed.password is None and not parsed.path
                          and not parsed.query and not parsed.fragment)
        except ValueError:
            valid_host = False
        if not valid_host:
            return error_response(403, 'HOST_BLOCKED', 'Local access only.')
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            origin = request.headers.get('origin')
            if origin is not None and origin != f'{request.url.scheme}://{host}':
                return error_response(403, 'ORIGIN_BLOCKED', 'Cross-origin mutation blocked.')
            if request.headers.get('sec-fetch-site') == 'cross-site':
                return error_response(403, 'ORIGIN_BLOCKED', 'Cross-site mutation blocked.')
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.exception_handler(APIError)
    async def api_error(request, exc):
        return error_response(exc.status, exc.code, exc.message, exc.retryable)

    @app.exception_handler(StorageConflict)
    async def conflict(request, exc):
        return error_response(409, exc.code, 'Requested operation conflicts with agent state.')

    @app.exception_handler(RequestValidationError)
    async def validation(request, exc):
        # Never echo raw input or unknown field names (may contain secrets).
        return error_response(422, 'VALIDATION_FAILED', 'Request fields failed validation.')

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error_response(exc.status_code, {404:'NOT_FOUND',405:'METHOD_NOT_ALLOWED'}.get(exc.status_code,'HTTP_ERROR'), 'Requested operation unavailable.')

    @app.exception_handler(Exception)
    async def unexpected(request, exc):
        return error_response(500, 'INTERNAL_ERROR', 'Internal service error.')

    def status_snapshot():
        if supervisor is not None:
            return Status.model_validate(supervisor.status())
        control = db.get_control()
        latest = db.list_runs(limit=1)['items']
        return Status(mode=mode, scheduler_state='paused' if control['paused'] else 'enabled',
                      worker_state='stopping' if control['stop_requested'] else 'running' if control['active_run_id'] else 'idle',
                      active_run_id=control['active_run_id'], next_run_at=None,
                      last_run_id=latest[0].id if latest else None, updated_at=utc_now())

    def require_record(obj):
        if obj is None:
            raise APIError(404, 'NOT_FOUND', 'Record not found.')
        return obj

    async def no_body(request):
        if await request.body():
            raise APIError(422, 'VALIDATION_FAILED', 'This endpoint does not accept a body.')

    @app.get('/api/status', response_model=Status)
    def status():
        return status_snapshot()

    @app.get('/api/dashboard', response_model=Dashboard)
    def dashboard():
        counts = db.counts(mode)
        latest = db.list_runs(mode=mode, limit=1)['items']
        return Dashboard(status=status_snapshot(), library_count=counts['papers'],
            briefing_count=counts['briefings'], discovery_count=counts['discoveries'],
            lens_count=counts['lenses'], latest_run=latest[0] if latest else None)

    @app.post('/api/runs/start', status_code=202, response_model=RunAccepted)
    async def start(request: Request):
        await no_body(request)
        control = await run_in_threadpool(db.get_control)
        if control['active_run_id']:
            raise StorageConflict('RUN_ACTIVE')
        if control['paused']:
            raise StorageConflict('SCHEDULER_PAUSED')
        if supervisor is None:
            raise APIError(503, 'SUPERVISOR_UNAVAILABLE', 'Execution supervisor is not installed yet.')
        return await run_in_threadpool(supervisor.start_manual)

    @app.post('/api/agent/stop', response_model=Status, responses={202:{'model':Status}})
    async def stop(request: Request):
        await no_body(request)
        if supervisor is None:
            await run_in_threadpool(db.request_stop, reason_code="HTTP_STOP")
        else:
            await run_in_threadpool(supervisor.stop, reason_code="HTTP_STOP")
        snapshot = await run_in_threadpool(status_snapshot)
        return JSONResponse(status_code=202 if snapshot.worker_state=='stopping' else 200,
                            content=snapshot.model_dump(mode='json'))

    @app.post('/api/agent/resume', response_model=Status)
    async def resume(request: Request):
        await no_body(request)
        control = await run_in_threadpool(db.get_control)
        if control['stop_requested']:
            raise StorageConflict('STOP_IN_PROGRESS')
        if supervisor is None:
            raise APIError(503, 'SUPERVISOR_UNAVAILABLE', 'Execution supervisor is not installed yet.')
        await run_in_threadpool(supervisor.resume)
        return await run_in_threadpool(status_snapshot)

    @app.get('/api/runs', response_model=Page[AgentRun])
    def runs(limit: Limit=25, offset: Offset=0):
        return db.list_runs(limit=limit, offset=offset)

    @app.get('/api/runs/{run_id}', response_model=AgentRun)
    def run(run_id: str):
        return require_record(db.get_run(run_id))

    @app.get('/api/profile', response_model=ResearcherProfile)
    def profile():
        return db.get_profile()

    @app.put('/api/profile', response_model=ResearcherProfile)
    def update_profile(update: ProfileUpdate):
        return db.update_profile(update)

    @app.get('/api/papers', response_model=Page[ResearchPaper])
    def papers(limit: Limit=25, offset: Offset=0):
        return db.list_records('papers', mode, limit=limit, offset=offset)

    @app.get('/api/papers/{record_id}', response_model=ResearchPaper)
    def paper(record_id: str):
        return require_record(db.get_record('papers', record_id, mode))

    @app.get('/api/briefings', response_model=Page[Briefing])
    def briefings(limit: Limit=25, offset: Offset=0):
        return db.list_records('briefings', mode, limit=limit, offset=offset)

    @app.get('/api/briefings/{record_id}', response_model=Briefing)
    def briefing(record_id: str):
        return require_record(db.get_record('briefings', record_id, mode))

    @app.get('/api/discoveries', response_model=Page[Discovery])
    def discoveries(limit: Limit=25, offset: Offset=0, run_id: str|None=None):
        return db.list_records('discoveries', mode, limit=limit, offset=offset, run_id=run_id)

    @app.get('/api/discoveries/{record_id}', response_model=DiscoveryDetail)
    def discovery(record_id: str):
        return require_record(get_discovery(db, mode, record_id))

    @app.get('/api/lenses', response_model=Page[InterdisciplinaryLens])
    def lenses(limit: Limit=25, offset: Offset=0, run_id: str|None=None):
        return db.list_records('lenses', mode, limit=limit, offset=offset, run_id=run_id)

    @app.get('/api/lenses/{record_id}', response_model=LensDetail)
    def lens(record_id: str):
        return require_record(get_lens(db, mode, record_id))

    @app.get('/api/audit', response_model=Page[AuditEvent])
    def audit(limit: Limit=25, offset: Offset=0, run_id: str|None=None):
        return db.list_events(limit=limit, offset=offset, run_id=run_id)

    @app.get('/api/settings', response_model=PublicSettings)
    def public_settings():
        return PublicSettings(topic=settings.radar_topic, keywords=[],
            interval_seconds=settings.radar_interval_seconds, lookback_days=settings.radar_lookback_days,
            max_candidates=settings.radar_max_candidates, max_papers=settings.radar_max_papers,
            mode=mode, configured_sources=['arxiv','keenable'] if settings.has_keenable_key or mode=='fixture' else ['arxiv'],
            llm_provider=settings.llm_provider, llm_model=settings.llm_model or None,
            serendipity_enabled=settings.radar_enable_serendipity)

    @app.get('/api/events')
    async def events(request: Request, after_id: Annotated[int, Query(ge=0)]=0):
        raw = request.headers.get('last-event-id')
        if raw is not None:
            if not raw.isascii() or not raw.isdecimal() or len(raw)>19:
                raise APIError(422, 'VALIDATION_FAILED', 'Invalid event cursor.')
            after_id = int(raw)
        if after_id > 2**63-1:
            raise APIError(422, 'VALIDATION_FAILED', 'Invalid event cursor.')
        return StreamingResponse(event_stream(db, request, after_id), media_type='text/event-stream',
                                 headers={'X-Accel-Buffering':'no'})

    @app.get('/', include_in_schema=False)
    def root():
        index = static / 'index.html'
        if index.is_file():
            return FileResponse(index)
        return {'service':'ResearchRadar','status':'API ready','frontend':'not installed','docs':'/docs'}

    # Mount only UI assets, not the runtime data directory or repository root.
    for name in ('css','js','assets'):
        if (static/name).is_dir():
            app.mount('/'+name, StaticFiles(directory=static/name), name=name)
    if static.is_dir():
        app.mount('/static', StaticFiles(directory=static), name='static')
    return app
