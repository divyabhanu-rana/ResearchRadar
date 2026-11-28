"""Synthetic records only; never live scientific evidence."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from researchradar.models import (
    Briefing, CitedEvidence, Discovery, DomainExpertise, Evidence, Finding,
    InterdisciplinaryLens, KnowledgeBridge, LensScore, ProfileUpdate,
    ResearchPaper, ResearchProblem, ResearchPathway,
)
from researchradar.storage.database import Database, PublicationError, StorageConflict
from researchradar.storage.discoveries import get_discovery, get_lens


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / 'radar.db')
    database.initialise()
    return database


def profile():
    return ProfileUpdate(domains=[DomainExpertise(domain='Biology',level='expert')], interests=['Synthetic topic'],
                         problem=ResearchProblem(statement='Synthetic problem',objectives=[],constraints=[]))


def started(db, mode='fixture'):
    return db.start_run(db.create_run(mode,'manual').id)


def candidates(run, *, suffix='a', full_text=False):
    p = ResearchPaper(mode=run.mode,source='arxiv',source_id='synthetic-'+suffix,
                      title='Synthetic paper',source_url='https://example.org/paper',
                      abstract='A synthetic observation appears in this test.',
                      full_text_status='available' if full_text else 'metadata_only')
    e = Evidence(paper_id=p.id,claim='Synthetic observation',excerpt='A synthetic observation',
                 page=1 if full_text else None,evidence_type='full_text' if full_text else 'abstract',strength='limited')
    p.evidence = [e]
    cite = CitedEvidence(**e.model_dump(),source_title=p.title,source_url=p.source_url)
    b = Briefing(run_id=run.id,mode=run.mode,topic='Synthetic topic',title='Synthetic report',summary='Test only',
                 findings=[Finding(text='Synthetic observation',evidence_ids=[e.id])],evidence=[cite],paper_ids=[p.id])
    return p,e,b


def test_initialise_and_reopen(db):
    before=db.get_profile()
    db.initialise()
    reopened=Database(db.path)
    assert reopened.get_profile()==before
    assert reopened.counts('fixture')==dict(papers=0,discoveries=0,lenses=0,briefings=0)


def test_profile_revision_and_snapshot(db):
    assert db.update_profile(profile()).revision==1
    run=db.create_run('fixture','scheduled',settings_snapshot={'topic':'test'})
    assert run.profile_snapshot.revision==1
    assert db.get_run_settings(run.id)=={'topic':'test','mode':'fixture'}
    with pytest.raises(StorageConflict,match='RUN_ACTIVE'): db.update_profile(profile())
    db.start_run(run.id)
    db.finish_without_publication(run.id,'no_updates')
    assert db.update_profile(profile()).revision==2
    assert db.get_run(run.id).profile_snapshot.revision==1


def test_settings_reject_secret_fields(db):
    with pytest.raises(ValueError): db.create_run('fixture','manual',settings_snapshot={'gemini_api_key':'dummy'})


def test_concurrent_run_acceptance(db):
    def attempt(_):
        try: return db.create_run('fixture','manual').id
        except StorageConflict as e: return e.code
    with ThreadPoolExecutor(max_workers=2) as executor:
        results=list(executor.map(attempt,range(2)))
    assert results.count('RUN_ACTIVE')==1
    assert db.list_runs()['total']==1


def test_atomic_publication_and_mode_isolation(db):
    run=started(db)
    p,e,b=candidates(run)
    result=db.publish(run.id,papers=[p],briefing=b)
    assert result.status=='success' and result.counters.published_papers==1
    assert db.get_record('papers',p.id,'fixture')==p
    assert db.get_record('papers',p.id,'live') is None
    assert db.counts('live')['papers']==0
    assert db.find_paper('fixture',p.source,p.source_id)==p
    assert db.get_record('briefings',b.id,'fixture')==b
    assert db.cited_evidence([e.id],'fixture')==b.evidence
    with pytest.raises(PublicationError): db.cited_evidence([e.id],'live')
    with pytest.raises(StorageConflict): db.publish(run.id,papers=[p],briefing=b)


def test_invalid_citation_rolls_back(db):
    run=started(db)
    p,e,b=candidates(run)
    b.evidence[0].source_title='Invented title'
    with pytest.raises(PublicationError,match='citation differs'): db.publish(run.id,papers=[p],briefing=b)
    assert db.counts('fixture')['papers']==0
    assert db.get_run(run.id).status=='running'
    assert all(x.type!='publication' for x in db.list_events()['items'])


def test_unverified_abstract_rejected(db):
    run=started(db)
    p,e,b=candidates(run)
    p.evidence[0].excerpt='Invented excerpt'
    with pytest.raises(PublicationError,match='verification failed'): db.publish(run.id,papers=[p],briefing=b)
    assert db.counts('fixture')['papers']==0


def test_full_text_fails_closed(db):
    run=started(db)
    p,e,b=candidates(run,full_text=True)
    with pytest.raises(PublicationError,match='verification failed'): db.publish(run.id,papers=[p],briefing=b)


def test_stop_blocks_publication_and_persists(db):
    run=started(db)
    p,e,b=candidates(run)
    assert db.request_stop()==run.id
    with pytest.raises(StorageConflict,match='STOP_IN_PROGRESS'): db.publish(run.id,papers=[p],briefing=b)
    with pytest.raises(StorageConflict,match='STOP_IN_PROGRESS'): db.resume()
    assert db.confirm_stopped(run.id).status=='cancelled'
    assert Database(db.path).get_control()['paused']
    assert db.counts('fixture')['papers']==0
    with pytest.raises(StorageConflict,match='SCHEDULER_PAUSED'): db.create_run('live','manual')
    db.resume()
    assert db.create_run('live','manual').status=='queued'


def test_stop_after_publication_preserves_results(db):
    run=started(db)
    p,e,b=candidates(run)
    db.publish(run.id,papers=[p],briefing=b)
    assert db.request_stop() is None
    assert db.get_run(run.id).status=='success'
    assert db.counts('fixture')['briefings']==1


def test_recovery_requires_explicit_resume(db):
    run=started(db)
    assert Database(db.path).recover_interrupted().status=='failed'
    assert db.get_run(run.id).error.code=='INTERRUPTED'
    assert db.get_control()['paused']


def test_audit_replay(db):
    run=started(db)
    e=db.append_event(run_id=run.id,type='decision',outcome='info',message='Synthetic test decision.')
    db.finish_without_publication(run.id,'no_updates')
    replay=db.list_events(after_id=e.event_id,run_id=run.id)['items']
    assert len(replay)==1 and replay[0].type=='run_finished'
    assert replay[0].sequence==e.sequence+1
    assert db.list_events(limit=1)['total']==3


def test_discovery_lens_and_nested_references(db):
    db.update_profile(profile())
    run=started(db)
    p,e,b=candidates(run)
    bridge=KnowledgeBridge(familiar_domain='Biology',familiar_concept='Test A',unfamiliar_domain='Physics',unfamiliar_concept='Test B',
                           mapping=[{'familiar':'A','unfamiliar':'B'}],explanation='Synthetic analogy',relationship_type='analogy',
                           limitations=['Test limitation'],evidence_ids=[e.id])
    d=Discovery(run_id=run.id,mode=run.mode,title='Test discovery',concept='Test B',domain='Physics',summary='Synthetic',
                relevance_reason='Test',novelty_basis='unknown',score=.5,evidence_ids=[e.id],bridges=[bridge])
    score=LensScore(relevance=.5,evidence_strength=.5,complementarity=.5,feasibility=.5,accessibility=.5)
    lens=InterdisciplinaryLens(run_id=run.id,mode=run.mode,title='Test lens',disciplines=['Biology','Physics'],problem_component='Test',
                              rationale='Test rationale',potential_application='Test application',score=score.weighted_score(),score_breakdown=score,
                              evidence_ids=[e.id],bridges=[bridge],limitations=['Test limitation'])
    lens.pathway=ResearchPathway(research_question='Test question?',methods=['Test'],required_data=[],required_expertise=[],evaluation_criteria=[],limitations=['Test'],evidence_ids=[e.id])
    b.discovery_ids=[d.id]; b.lens_ids=[lens.id]
    result=db.publish(run.id,papers=[p],discoveries=[d],lenses=[lens],briefing=b)
    assert result.counters.published_lenses==1
    assert get_discovery(db,'fixture',d.id)['evidence'][0]['id']==e.id
    assert get_lens(db,'fixture',lens.id)['pathway']['research_question']=='Test question?'
    assert get_lens(db,'live',lens.id) is None


def test_cross_mode_publication_rejected(db):
    fixture=started(db)
    p,e,b=candidates(fixture)
    db.publish(fixture.id,papers=[p],briefing=b)
    live=started(db,'live')
    report=Briefing(run_id=live.id,mode='live',topic='test',title='test',summary='test',paper_ids=[p.id],evidence=b.evidence)
    with pytest.raises(PublicationError): db.publish(live.id,briefing=report)
    assert db.counts('live')['briefings']==0


def test_stop_during_full_text_verification(db):
    run=started(db)
    p,e,b=candidates(run,full_text=True)
    def verifier(paper, evidence):
        db.request_stop()
        return True  # synthetic verifier, not a PDF inspection
    with pytest.raises(StorageConflict,match='STOP_IN_PROGRESS'):
        db.publish(run.id,papers=[p],briefing=b,full_text_verifier=verifier)
    assert db.counts('fixture')['papers']==0
    assert db.confirm_stopped(run.id).status=='cancelled'


def test_duplicate_paper_requires_canonical_id(db):
    first=started(db)
    p,e,b=candidates(first)
    db.publish(first.id,papers=[p],briefing=b)
    second=started(db)
    p2,e2,b2=candidates(second)
    with pytest.raises(PublicationError,match='Duplicate paper'):
        db.publish(second.id,papers=[p2],briefing=b2)
    assert db.counts('fixture')['papers']==1
