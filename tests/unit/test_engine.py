from types import SimpleNamespace
from pydantic import SecretStr
import pytest
from researchradar.models import ProfileUpdate, ResearchPaper, AgentRun, ResearcherProfile
from researchradar.storage.database import Database, StorageConflict
from researchradar.sources.arxiv import arxiv_id
from researchradar.tools.verification import abstract_evidence, verify_abstract
from researchradar.workflow import prepare_run
from researchradar.intelligence.fixture_responses import fixture_response
from researchradar.intelligence.serendipity.interdisciplinary_lens import explore
from researchradar.intelligence.provider import JsonProvider
from researchradar.safety.budgets import RunBudget


def settings(**kwargs):
    fields=dict(radar_mode='fixture',radar_topic='Synthetic topic', radar_max_candidates=10,
                radar_max_papers=3,radar_max_discoveries=3,radar_max_lenses=3,
                radar_enable_serendipity=True,radar_exploration_ratio=.25,
                radar_run_timeout_seconds=180,radar_http_timeout_seconds=20,
                radar_max_search_calls=6,radar_max_model_calls=12,radar_max_estimated_cost_usd=.25,
                llm_api_key=SecretStr(''),keenable_api_key=SecretStr(''))
    fields.update(kwargs)
    return SimpleNamespace(**fields)


@pytest.fixture
def db(tmp_path):
    db=Database(tmp_path/'radar.db'); db.initialise()
    db.update_profile(ProfileUpdate(domains=[{'domain':'Biology','level':'expert'}, {'domain':'Physics','level':'beginner'}],
                       interests=['Synthetic graphs'], problem={'statement':'Synthetic modelling problem','objectives':[],'constraints':[]}))
    return db


def started(db,mode='fixture'):
    return db.start_run(db.create_run(mode,'manual').id)


def test_html_arxiv_identifier():
    assert arxiv_id('https://arxiv.org/html/2309.15217v2') == '2309.15217v2'
    assert arxiv_id('https://evil.example/html/2309.15217v2') is None


def test_verification_exact():
    p=ResearchPaper(mode='fixture',source='arxiv',source_id='test',title='test',source_url='https://arxiv.org/abs/test',abstract='This is a sufficiently long synthetic example sentence.')
    e=abstract_evidence(p,p.abstract)
    assert e.claim==e.excerpt and e.page is None and e.strength=='limited'
    assert verify_abstract(p,'This is a sufficiently long\n synthetic example sentence.')
    assert not verify_abstract(p,'This is a sufficiently long invented example sentence.')
    with pytest.raises(ValueError): abstract_evidence(p,'This')


def test_fixture_end_to_end(db):
    run=started(db)
    events=[]
    result=prepare_run(settings(),run,observer=lambda **x:events.append(x))
    assert result.briefing and 'SYNTHETIC FIXTURE' in result.briefing.summary
    assert len(result.papers)==len(result.discoveries)==len(result.lenses)==1
    assert result.discoveries[0].novelty_basis=='unfamiliar_in_profile'
    assert result.lenses[0].bridges[0].familiar_domain=='Biology'
    assert result.lenses[0].pathway is not None
    assert result.usage.search_calls==0 and result.usage.model_calls==3
    assert result.counters.verified_claims==1
    assert any(e['type']=='tool_finished' for e in events)
    db.update_run(run.id,counters=result.counters,estimated_cost_usd=result.usage.estimated_cost_usd)
    final=db.publish(run.id,papers=result.papers,discoveries=result.discoveries,lenses=result.lenses,briefing=result.briefing)
    assert final.status=='success'
    assert db.counts('fixture')==dict(papers=1,discoveries=1,lenses=1,briefings=1)
    assert db.counts('live')==dict(papers=0,discoveries=0,lenses=0,briefings=0)
    again=started(db)
    second=prepare_run(settings(),again,known_paper=lambda p:db.find_paper(p.mode,p.source,p.source_id,p.version))
    assert second.briefing is None and second.counters.duplicates==1


def test_fixture_never_calls_network(db):
    class Forbidden:
        def __getattr__(self,name): raise AssertionError('Network used in fixture')
    assert prepare_run(settings(),started(db),arxiv=Forbidden(),keenable=Forbidden()).briefing


def test_stop_blocks_prepared_publication(db):
    run=started(db)
    r=prepare_run(settings(),run)
    db.request_stop()
    with pytest.raises(StorageConflict,match='STOP_IN_PROGRESS'):
        db.publish(run.id,papers=r.papers,discoveries=r.discoveries,lenses=r.lenses,briefing=r.briefing)
    assert db.counts('fixture')['papers']==0


def test_fabricated_quote_is_discarded(db):
    s=settings(); b=RunBudget(s)
    def fake(task,data):
        return {'excerpts':['This fabricated excerpt should never be published.']} if 'verbatim quotations' in task else fixture_response(task,data)
    r=prepare_run(s,started(db),budget=b,provider=JsonProvider(s,b,fixture=fake))
    assert not r.papers and not r.briefing and r.partial and r.counters.blocked==1


def test_bad_lens_reference_is_discarded(db):
    s=settings(); b=RunBudget(s)
    def fake(task,data):
        result=fixture_response(task,data)
        if 'Suggest unfamiliar research concepts' in task:
            result['lenses'][0]['evidence_ids']=['invented']
            result['discoveries'][0]['bridges'][0]['familiar_domain']='Fake domain'
        return result
    r=prepare_run(s,started(db),budget=b,provider=JsonProvider(s,b,fixture=fake))
    assert r.briefing and not r.lenses and r.discoveries and not r.discoveries[0].bridges
    assert r.counters.blocked==1 and r.partial


def test_no_problem_no_lens(db):
    db.update_profile(ProfileUpdate(domains=[{'domain':'Biology','level':'expert'}],interests=[],problem=None))
    r=prepare_run(settings(),started(db))
    assert r.briefing and r.discoveries and not r.lenses


def test_live_mocked_sources_are_corroborated(db):
    s=settings(radar_mode='live'); b=RunBudget(s)
    paper=ResearchPaper(mode='live',source='arxiv',source_id='2309.15217',version='2',title='Synthetic response',source_url='https://arxiv.org/abs/2309.15217v2',abstract='This simulated abstract is used only in a controlled test.')
    calls=[]
    class Source:
        def search(self,*args,**kw): calls.append('search'); return [paper]
        def lookup(self,ids): calls.append(tuple(ids)); return [paper]
    class Leads:
        def search(self,*args,**kw): return [SimpleNamespace(arxiv_id='2309.15217v2'),SimpleNamespace(arxiv_id=None)]
    class FakeProvider:
        def generate(self,task,data,schema,**kw):
            return schema.model_validate(fixture_response(task,data))
    result=prepare_run(s,started(db,'live'),arxiv=Source(),keenable=Leads(),provider=FakeProvider(),budget=b)
    assert calls==['search',('2309.15217v2',)]
    assert len(result.papers)==1 and result.counters.duplicates==1
    assert result.counters.exploratory_queries==1
    assert result.papers[0].evidence[0].excerpt==paper.abstract
