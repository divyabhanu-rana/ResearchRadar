from copy import deepcopy
from researchradar.models import Comparison, Evidence, LensScore, ResearchPaper, ProfileUpdate
from researchradar.intelligence.synthesis import calibrated_score, validate_comparisons, quote_key
from researchradar.intelligence.full_text import select_full_text
from researchradar.intelligence.fixture_responses import fixture_response
from researchradar.storage.database import Database
from researchradar.safety.audit import append_worker_event
from researchradar.safety.budgets import RunBudget
from researchradar.workflow import prepare_run
from test_engine import settings


def e(id, paper_id, excerpt, strength='limited'):
    return Evidence(id=id,paper_id=paper_id,claim=excerpt,excerpt=excerpt,page=None,evidence_type='abstract',strength=strength)


def proposal(ids, classification='uncertain'):
    return Comparison(classification=classification,text='These approaches may differ in assumptions.',evidence_ids=ids,caveat='The selected excerpts do not establish comparable outcomes.')


def test_score_capped_without_counting_repeated_evidence():
    score=LensScore(relevance=.9,evidence_strength=.8,complementarity=.85,feasibility=.75,accessibility=.7)
    records={'a':e('a','p','Same excerpt'), 'b':e('b','p','Same excerpt'), 'c':e('c','q','Other excerpt')}
    result=calibrated_score(score,['a','b','c'],records)
    assert result.evidence_strength==.4 and result.weighted_score()==.7225
    assert score.evidence_strength==.8
    assert calibrated_score(score.model_copy(update={'evidence_strength':.1}),['a'],records).evidence_strength==.1


def test_comparison_requires_distinct_papers_and_known_ids():
    records={'a':e('a','p','One approach'), 'b':e('b','p','Same paper other passage'), 'c':e('c','q','Different approach')}
    codes=[]
    result=validate_comparisons([proposal(['a','b']),proposal(['a','missing']),proposal(['a','c'])],records,codes.append)
    assert codes==['COMPARISON_REJECTED','COMPARISON_REJECTED','COMPARISON_ACCEPTED']
    assert len(result)==1 and result[0].evidence_ids==['a','c']
    assert 'scientific validity have not been established' in result[0].caveat


def test_comparison_rejects_duplicate_passages_even_across_papers():
    records={'a':e('a','p','mean field'), 'b':e('b','q','mean ﬁeld')}
    assert not validate_comparisons([proposal(['a','b'])],records)
    assert quote_key('mean ﬁeld')==quote_key('mean field')


def test_pdf_ligature_duplicate_does_not_reenter_model():
    p=ResearchPaper(mode='live',source='arxiv',source_id='1234.5678',version='1',title='Network modelling',source_url='https://arxiv.org/abs/1234.5678v1',abstract='The mean field approach describes the network propagation dynamics.')
    duplicate='The mean ﬁeld approach describes the network propagation dynamics.'
    novel='A separate numerical experiment measures variation in the threshold.'
    class Provider:
        def generate(self,task,data,schema,**kw):
            assert all('ﬁeld' not in item['text'] for item in data['indexed_spans'])
            return schema.model_validate({'excerpt_ids':[1]})
    evidence,rejected=select_full_text(Provider(),p,'threshold',{1:duplicate,2:novel})
    assert not rejected and evidence[0].page==2 and evidence[0].excerpt==novel


def test_synthesis_pipeline_persists_comparisons_and_audits(tmp_path):
    s=settings(radar_mode='live'); b=RunBudget(s); db=Database(tmp_path/'synthesis.db'); db.initialise()
    db.update_profile(ProfileUpdate(domains=[{'domain':'Biology','level':'expert'},{'domain':'Physics','level':'beginner'}],interests=[],problem={'statement':'Synthetic network modelling','objectives':[],'constraints':[]}))
    run=db.start_run(db.create_run('live','manual').id)
    papers=[ResearchPaper(mode='live',source='arxiv',source_id=f'2309.1521{i}',version='1',title=f'Synthetic research {i}',source_url=f'https://arxiv.org/abs/2309.1521{i}v1',abstract=abstract) for i,abstract in enumerate(['A synthetic network study examines interaction thresholds.','A separate synthetic study examines recovery assumptions.'])]
    class Source:
        def search(self,*a,**kw): return papers
    class Leads:
        def search(self,*a,**kw): return []
    class Provider:
        def generate(self,task,data,schema,**kw):
            b.reserve('model')
            response=fixture_response(task,data)
            if 'Suggest unfamiliar research concepts' in task:
                ids=[x['id'] for x in data['evidence']]
                response['comparisons']=[proposal(ids).model_dump(),proposal([ids[0],'missing']).model_dump()]
                response['lenses'][0]['score_breakdown']['evidence_strength']=.95
                response['discoveries'][0]['bridges']=deepcopy(response['discoveries'][0]['bridges'])
                response['discoveries'][0]['bridges'][0]['familiar_domain']='Unknown anchor'
            return schema.model_validate(response)
    result=prepare_run(s,run,arxiv=Source(),keenable=Leads(),provider=Provider(),budget=b,observer=lambda **x:append_worker_event(db,run.id,x))
    assert len(result.briefing.comparisons)==1 and result.lenses[0].score_breakdown.evidence_strength==.4
    assert result.discoveries[0].bridges==[] and result.lenses[0].bridges
    codes={x.reason_code for x in db.list_events(run_id=run.id,limit=100)['items']}
    assert {'BRIDGE_REJECTED','COMPARISON_ACCEPTED','COMPARISON_REJECTED','EVIDENCE_SCORE_CAPPED'} <= codes
    db.publish(run.id,papers=result.papers,discoveries=result.discoveries,lenses=result.lenses,briefing=result.briefing)
    saved=db.list_records('briefings','live')['items'][0]
    assert saved.comparisons==result.briefing.comparisons
    assert b.snapshot().model_calls==5
