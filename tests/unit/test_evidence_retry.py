"""Regression tests for empty evidence and bounded alternative candidates."""
from types import SimpleNamespace
from pydantic import SecretStr
from researchradar.models import ResearchPaper, ProfileUpdate
from researchradar.storage.database import Database
from researchradar.safety.budgets import RunBudget
from researchradar.safety.audit import append_worker_event
from researchradar.workflow import prepare_run
from researchradar.intelligence.evidence import extract_evidence
from researchradar.intelligence.fixture_responses import fixture_response


def settings(**kw):
    fields=dict(radar_mode='live',radar_topic='Synthetic topic',radar_max_candidates=5,
                radar_max_papers=1,radar_max_discoveries=3,radar_max_lenses=3,
                radar_enable_serendipity=True,radar_exploration_ratio=.25,
                radar_run_timeout_seconds=180,radar_http_timeout_seconds=20,
                radar_max_search_calls=6,radar_max_model_calls=12,radar_max_estimated_cost_usd=.25,
                llm_api_key=SecretStr(''),keenable_api_key=SecretStr(''))
    fields.update(kw)
    return SimpleNamespace(**fields)


def paper(i=1):
    return ResearchPaper(mode='live',source='arxiv',source_id=f'2401.0000{i}',title=f'Synthetic paper {i}',
        source_url=f'https://arxiv.org/abs/2401.0000{i}',abstract='This synthetic sentence describes a controlled network modelling example. This is not scientific evidence.')


class Provider:
    def __init__(self, budget, chooser):
        self.budget, self.chooser = budget, chooser
    def generate(self, task, data, schema, **kw):
        self.budget.reserve('model')
        if 'verbatim quotations' in task:
            return schema.model_validate(self.chooser(data))
        return schema.model_validate(fixture_response(task,data))


class Source:
    def search(self,*args,**kw): return [paper(1),paper(2),paper(3)]
    def lookup(self,*args): return []


class Leads:
    def search(self,*args,**kw): return []


def setup(tmp_path, chooser, **kw):
    s=settings(**kw); budget=RunBudget(s)
    db=Database(tmp_path/'test.db'); db.initialise()
    db.update_profile(ProfileUpdate(domains=[{'domain':'Biology','level':'expert'}, {'domain':'Physics','level':'beginner'}],interests=[],problem={'statement':'Synthetic modelling problem','objectives':[],'constraints':[]}))
    run=db.start_run(db.create_run('live','manual').id)
    events=[]
    result=prepare_run(s,run,provider=Provider(budget,chooser),budget=budget,arxiv=Source(),keenable=Leads(),observer=lambda **e:events.append(e))
    return db,run,result,events


def test_empty_first_candidate_tries_next(tmp_path):
    _,_,r,events=setup(tmp_path,lambda d:{'excerpts':[], 'excerpt_ids':[1] if d['title'].endswith('2') else []})
    assert len(r.papers)==1 and r.papers[0].source_id=='2401.00002'
    assert r.briefing and r.lenses and r.counters.verified_claims==1
    assert r.usage.model_calls==5
    assert any(e['reason_code']=='NO_ABSTRACT_EVIDENCE' for e in events)
    assert any(e['reason_code']=='EVIDENCE_ACCEPTED' for e in events)


def test_all_abstain_no_invented_publication(tmp_path):
    _,_,r,events=setup(tmp_path,lambda d:{'excerpts':[], 'excerpt_ids':[]})
    assert not r.papers and not r.briefing and not r.partial
    assert r.counters.verified_claims==0
    assert sum(e['reason_code']=='NO_ABSTRACT_EVIDENCE' for e in events)==3
    assert any(e['reason_code']=='NO_VERIFIED_EVIDENCE' for e in events)


def test_call_budget_preserves_recommendation_slot(tmp_path):
    _,_,r,events=setup(tmp_path,lambda d:{'excerpts':[]},radar_max_model_calls=4)
    assert r.partial and not r.papers and r.usage.model_calls==3
    assert any(e['reason_code']=='EVIDENCE_CALL_LIMIT' for e in events)


def test_indexed_quote_and_invalid_id():
    s=settings(); b=RunBudget(s)
    p=paper(); result,rejected=extract_evidence(Provider(b,lambda d:{'excerpts':[], 'excerpt_ids':[1,999]}),p,'topic')
    assert rejected==1 and len(result.evidence)==1
    assert result.evidence[0].excerpt in p.abstract and result.evidence[0].page is None


def test_audit_preserves_only_approved_reason(tmp_path):
    db,run,_,events=setup(tmp_path,lambda d:{'excerpts':[]})
    payload=next(e for e in events if e['reason_code']=='NO_ABSTRACT_EVIDENCE')
    event=append_worker_event(db,run.id,{**payload,'message':'untrusted arbitrary content'})
    assert event.reason_code=='NO_ABSTRACT_EVIDENCE' and 'untrusted' not in event.message
    event=append_worker_event(db,run.id,{**payload,'reason_code':'raw provider content','message':'raw provider content'})
    assert event.reason_code is None and 'raw provider' not in event.message
