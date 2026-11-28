"""Exercise real spawned subprocesses, without live services or credentials."""
from time import monotonic, sleep
from types import SimpleNamespace
from pydantic import SecretStr
from fastapi.testclient import TestClient
import pytest
from researchradar.models import ProfileUpdate
from researchradar.storage.database import Database, StorageConflict
from researchradar.supervisor import Supervisor
from researchradar.storage.artefacts import export_trace
import json
from researchradar.web.app import create_app


def settings(**kw):
    data=dict(radar_mode='fixture',radar_topic='Synthetic topic',radar_interval_seconds=60,
              radar_first_run_delay_seconds=60, radar_lookback_days=14,radar_max_candidates=10,
              radar_max_papers=3,radar_max_discoveries=3,radar_max_lenses=3,
              radar_enable_serendipity=True,radar_exploration_ratio=.25,
              radar_run_timeout_seconds=15,radar_http_timeout_seconds=20,
              radar_max_search_calls=6,radar_max_model_calls=12,radar_max_estimated_cost_usd=.25,
              llm_api_key=SecretStr(''),keenable_api_key=SecretStr(''),has_keenable_key=False,
              llm_provider='gemini',llm_model='test-model',initialise_directories=None)
    data.update(kw)
    return SimpleNamespace(**data)


def no_directories(): pass


def blocked_worker(settings, path, run, sender):
    sender.send(('event',dict(type='tool_started',outcome='pending',message='RAW SECRET NOT FOR AUDIT',phase='discover',tool='arxiv_search',estimated_cost_usd=.01)))
    sleep(60)


def wait_until(fn, timeout=12):
    end=monotonic()+timeout
    while monotonic()<end:
        value=fn()
        if value: return value
        sleep(.05)
    raise AssertionError('Timed out waiting for supervisor state')


@pytest.fixture
def db(tmp_path):
    d=Database(tmp_path/'test.db'); d.initialise()
    d.update_profile(ProfileUpdate(domains=[{'domain':'Biology','level':'expert'},{'domain':'Physics','level':'beginner'}],interests=[],problem={'statement':'Synthetic problem','objectives':[],'constraints':[]}))
    return d


def terminal(db,run_id):
    r=db.get_run(run_id)
    return r if r.status not in ('queued','running') else None


def test_scheduled_run_publishes_without_manual_trigger(db):
    sup=Supervisor(settings(radar_first_run_delay_seconds=0),db)
    sup.startup()
    try:
        def done():
            rows=db.list_runs()['items']
            return rows[0] if rows and rows[0].status=='success' else None
        run=wait_until(done)
        assert run.trigger=='scheduled'
        assert db.counts('fixture')==dict(papers=1,discoveries=1,lenses=1,briefings=1)
        events=db.list_events(run_id=run.id,after_id=0,limit=100)['items']
        assert events[0].type=='run_started' and events[-1].type=='run_finished'
        assert any(e.type=='publication' for e in events)
        assert any(e.type=='budget_update' for e in events)
        path=db.path.parent/'briefings'/(run.briefing_id+'.json')
        wait_until(path.is_file)
        assert json.loads(path.read_text())['id']==run.briefing_id
        trace=export_trace(db,run,db.path.parent/'traces')
        assert json.loads(trace.read_text().splitlines()[0])['run_id']==run.id
    finally: sup.shutdown()


def test_stop_kills_real_worker_and_persists_pause(db):
    sup=Supervisor(settings(),db,worker_target=blocked_worker); sup.startup()
    try:
        rid=sup.start_manual()['run_id']
        wait_until(lambda: any(e.type=='tool_started' for e in db.list_events(run_id=rid)['items']))
        proc=sup.process
        assert proc.is_alive()
        start=monotonic(); sup.stop()
        final=wait_until(lambda: terminal(db,rid))
        assert monotonic()-start<5 and final.status=='cancelled'
        assert db.get_control()==dict(paused=True,stop_requested=False,active_run_id=None)
        assert sup.status()['worker_state']=='idle'
        assert db.counts('fixture')['papers']==0
        events=db.list_events(run_id=rid,after_id=0,limit=100)['items']
        assert 'RAW SECRET' not in str(events)
        types=[e.type for e in events]
        assert types.index('stop_requested')<types.index('worker_stopped')<types.index('run_finished')
        with pytest.raises(StorageConflict,match='SCHEDULER_PAUSED'): sup.start_manual()
        sup.resume()
        assert sup.status()['next_run_at'] is not None and db.list_runs()['total']==1
    finally: sup.shutdown()


def test_run_deadline_terminates_worker(db):
    sup=Supervisor(settings(radar_run_timeout_seconds=1),db,worker_target=blocked_worker); sup.startup()
    try:
        rid=sup.start_manual()['run_id']
        final=wait_until(lambda: terminal(db,rid))
        assert final.status=='failed' and final.error.code=='RUN_TIMEOUT'
        assert db.counts('fixture')['papers']==0
    finally: sup.shutdown()


def test_exclusive_supervisor_and_persistent_idle_stop(db):
    s=settings(); sup=Supervisor(s,db); sup.startup()
    try:
        other=Supervisor(s,db)
        with pytest.raises(RuntimeError,match='Another supervisor'): other.startup()
        sup.stop(); assert sup.status()['next_run_at'] is None
    finally: sup.shutdown()
    restarted=Supervisor(s,db); restarted.startup()
    try:
        assert restarted.status()['scheduler_state']=='paused'
        assert restarted.status()['next_run_at'] is None
    finally: restarted.shutdown()


def test_api_manual_execution_and_dedup(db):
    s=settings(initialise_directories=no_directories)
    sup=Supervisor(s,db)
    with TestClient(create_app(s,db,sup),base_url='http://127.0.0.1:8000') as c:
        assert c.get('/api/status').json()['next_run_at'] is not None
        first=c.post('/api/runs/start'); assert first.status_code==202
        rid=first.json()['run_id']; assert wait_until(lambda: terminal(db,rid)).status=='success'
        assert c.get('/api/briefings').json()['total']==1
        second=c.post('/api/runs/start'); assert second.status_code==202
        assert wait_until(lambda: terminal(db,second.json()['run_id'])).status=='no_updates'
        assert c.get('/api/papers').json()['total']==1
        assert c.post('/api/agent/stop').status_code==200
        assert c.post('/api/runs/start').status_code==409
        assert c.post('/api/agent/resume').status_code==200
