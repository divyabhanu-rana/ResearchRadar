"""Local API integration tests, using isolated synthetic data only."""
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from researchradar.models import ResearchPaper, Briefing, Evidence, CitedEvidence, Finding
from researchradar.storage.database import Database
from researchradar.web.app import create_app

@pytest.fixture
def setup(tmp_path):
    db = Database(tmp_path/'radar.db')
    settings = SimpleNamespace(radar_mode='fixture', radar_topic='Test topic',
        radar_interval_seconds=86400, radar_lookback_days=14, radar_max_candidates=10,
        radar_max_papers=3, has_keenable_key=True, llm_provider='gemini',
        llm_model='test-model', radar_enable_serendipity=True,
        initialise_directories=lambda: None)
    app = create_app(settings, db)
    with TestClient(app, base_url='http://127.0.0.1:8000') as c:
        yield c, db

PROFILE = {'domains':[{'domain':'Biology','level':'expert'}], 'interests':[], 'problem':None}

def test_empty_dashboard(setup):
    c, db = setup
    d=c.get('/api/dashboard').json()
    assert d['library_count']==d['discovery_count']==d['lens_count']==d['briefing_count']==0
    assert d['latest_run'] is None and d['status']['worker_state']=='idle'
    assert d['status']['next_run_at'] is None

def test_profile_roundtrip(setup):
    c, db=setup
    assert c.get('/api/profile').json()['revision']==0
    r=c.put('/api/profile',json=PROFILE)
    assert r.status_code==200 and r.json()['revision']==1
    assert db.get_profile().domains[0].domain=='Biology'
    assert c.get('/api/profile').json()==r.json()

def test_profile_validation_redaction(setup):
    c, _=setup
    r=c.put('/api/profile',json={**PROFILE,'secret-DO-NOT-ECHO':'DO-NOT-ECHO'})
    assert r.status_code==422 and r.json()['error']['code']=='VALIDATION_FAILED'
    assert 'DO-NOT-ECHO' not in r.text

def test_profile_blocked_during_run(setup):
    c, db=setup
    db.create_run('fixture','manual')
    r=c.put('/api/profile',json=PROFILE)
    assert r.status_code==409 and r.json()['error']['code']=='RUN_ACTIVE'

def test_empty_lists_and_pagination(setup):
    c,_=setup
    for path in ('runs','papers','briefings','discoveries','lenses','audit'):
        r=c.get('/api/'+path+'?limit=7&offset=1')
        assert r.status_code==200 and r.json()=={'items':[],'limit':7,'offset':1,'total':0}
        assert c.get('/api/'+path+'?limit=101').status_code==422

def test_missing_detail(setup):
    c,_=setup
    for path in ('runs','papers','briefings','discoveries','lenses'):
        r=c.get('/api/'+path+'/missing')
        assert r.status_code==404 and r.json()['error']['code']=='NOT_FOUND'

def test_no_false_execution(setup):
    c,db=setup
    r=c.post('/api/runs/start')
    assert r.status_code==503 and r.json()['error']['code']=='SUPERVISOR_UNAVAILABLE'
    assert db.list_runs()['total']==0
    assert c.post('/api/agent/resume').status_code==503
    assert c.post('/api/runs/start',json={'tool':'invalid'}).status_code==422

def test_stop_is_persistent_without_false_cancel(setup):
    c,db=setup
    run=db.create_run('fixture','manual'); db.start_run(run.id)
    r=c.post('/api/agent/stop')
    assert r.status_code==202 and r.json()['worker_state']=='stopping'
    assert db.get_control()['stop_requested'] and db.get_run(run.id).status=='running'
    assert c.post('/api/agent/resume').status_code==409
    db.confirm_stopped(run.id)
    assert c.post('/api/agent/stop').status_code==200
    assert c.get('/api/status').json()['scheduler_state']=='paused'

def test_local_mutation_policy(setup):
    c,db=setup
    assert c.get('/api/status',headers={'Host':'evil.example'}).status_code==403
    assert c.put('/api/profile',json=PROFILE,headers={'Origin':'https://evil.example'}).status_code==403
    assert c.post('/api/agent/stop',headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
    assert db.get_profile().revision==0 and not db.get_control()['paused']
    assert c.put('/api/profile',json=PROFILE,headers={'Origin':'http://127.0.0.1:8000'}).status_code==200

def test_public_settings(setup):
    c,_=setup
    data=c.get('/api/settings').json()
    assert data['llm_provider']=='gemini' and data['mode']=='fixture'
    assert not any('key' in k and k!='keywords' for k in data)
    assert c.put('/api/settings',json={}).status_code==405

def test_published_records_mode_isolated(setup):
    c,db=setup
    ids={}
    for mode in ('live','fixture'):
        run=db.start_run(db.create_run(mode,'manual').id)
        p=ResearchPaper(mode=mode,source='arxiv',source_id='synthetic',title='Synthetic paper',
            source_url='https://example.org/paper',abstract='Synthetic observation.')
        e=Evidence(paper_id=p.id,claim='Synthetic observation',excerpt='Synthetic observation.',page=None,evidence_type='abstract',strength='limited')
        p.evidence=[e]
        b=Briefing(run_id=run.id,mode=mode,topic='Test',title='Synthetic report',summary='Test only',
            findings=[Finding(text='Synthetic observation',evidence_ids=[e.id])],
            evidence=[CitedEvidence(**e.model_dump(),source_title=p.title,source_url=p.source_url)],paper_ids=[p.id])
        db.publish(run.id,papers=[p],briefing=b)
        ids[mode]=(p.id,b.id)
    assert c.get('/api/papers').json()['total']==1
    assert c.get('/api/papers/'+ids['live'][0]).status_code==404
    assert c.get('/api/briefings/'+ids['live'][1]).status_code==404
    assert c.get('/api/papers/'+ids['fixture'][0]).json()['evidence'][0]['page'] is None
    assert c.get('/api/dashboard').json()['latest_run']['mode']=='fixture'
    assert c.get('/api/runs').json()['total']==2

def test_cursor_validation_and_reset(setup):
    c,_=setup
    assert c.get('/api/events',headers={'Last-Event-ID':'not-an-id'}).status_code==422
    r=c.get('/api/events?after_id=100')
    assert r.status_code==200 and 'event: reset_required' in r.text

def test_openapi(setup):
    c,_=setup
    paths=c.get('/openapi.json').json()['paths']
    assert '/api/profile' in paths and '/api/events' in paths
    assert len([m for p,v in paths.items() if p.startswith('/api/') for m in v if m in ('get','put','post')])==20
