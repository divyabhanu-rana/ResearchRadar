"""Distinguish stop origin without changing cancellation semantics."""
from test_supervisor import db, settings, blocked_worker, wait_until, terminal, no_directories
from researchradar.supervisor import Supervisor
from researchradar.web.app import create_app
from fastapi.testclient import TestClient


def stop_event(db, rid):
    return next(e for e in db.list_events(run_id=rid, limit=100)['items'] if e.type == 'stop_requested')


def test_shutdown_origin(db):
    sup = Supervisor(settings(), db, worker_target=blocked_worker)
    sup.startup()
    try:
        rid = sup.start_manual()['run_id']
        wait_until(lambda: any(e.type == 'tool_started' for e in db.list_events(run_id=rid)['items']))
    finally:
        sup.shutdown()
    assert db.get_run(rid).status == 'cancelled'
    assert stop_event(db, rid).reason_code == 'SERVER_SHUTDOWN'
    assert db.get_control()['paused']
    assert db.counts('fixture')['papers'] == 0


def test_http_stop_origin(db):
    s = settings(initialise_directories=no_directories)
    sup = Supervisor(s, db, worker_target=blocked_worker)
    with TestClient(create_app(s, db, sup), base_url='http://127.0.0.1:8000') as client:
        rid = client.post('/api/runs/start').json()['run_id']
        wait_until(lambda: any(e.type == 'tool_started' for e in db.list_events(run_id=rid)['items']))
        assert client.post('/api/agent/stop').status_code in (200, 202)
        assert wait_until(lambda: terminal(db, rid)).status == 'cancelled'
        assert stop_event(db, rid).reason_code == 'HTTP_STOP'
        assert db.get_control()['paused']
        assert db.counts('fixture')['papers'] == 0
