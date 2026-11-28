import pytest
from pydantic import ValidationError

from researchradar.models import (
    AgentRun, Briefing, CitedEvidence, DomainExpertise, Evidence, InterdisciplinaryLens,
    LensScore, ProfileUpdate, ResearcherProfile, ResearchProblem, ResearchPaper,
)


def test_default_profile():
    profile = ResearcherProfile()
    assert profile.revision == 0
    assert profile.domains == [] and profile.problem is None


def test_profile_duplicate_domains():
    with pytest.raises(ValidationError):
        ProfileUpdate(domains=[{'domain':' Biology ', 'level':'expert'},
                               {'domain':'biology', 'level':'beginner'}],
                      interests=[], problem=None)


def test_profile_rejects_server_fields():
    with pytest.raises(ValidationError):
        ProfileUpdate(domains=[], interests=[], problem=None, revision=42)


def test_problem_empty():
    with pytest.raises(ValidationError):
        ResearchProblem(statement='  ', objectives=[], constraints=[])


def test_evidence_page_validation():
    base = dict(paper_id='p1', claim='Example claim', excerpt='Example excerpt', strength='limited')
    with pytest.raises(ValidationError):
        Evidence(**base, evidence_type='full_text', page=None)
    with pytest.raises(ValidationError):
        Evidence(**base, evidence_type='abstract', page=1)
    assert Evidence(**base, evidence_type='abstract', page=None).page is None


def test_https_source():
    with pytest.raises(ValidationError):
        ResearchPaper(mode='fixture', source='arxiv', source_id='p1', title='Mock', source_url='file:///secret')
    paper = ResearchPaper(mode='fixture', source='arxiv', source_id='p1', title='Mock', source_url='https://example.org/paper')
    assert not paper.pdf_available


def test_cited_evidence_source():
    args = dict(paper_id='p1', claim='Mock claim', excerpt='Mock excerpt', strength='limited', evidence_type='abstract', page=None, source_title='Mock paper')
    with pytest.raises(ValidationError):
        CitedEvidence(**args, source_url='http://example.org')
    assert CitedEvidence(**args, source_url='https://example.org').source_title == 'Mock paper'


def test_lens_score():
    scores = LensScore(relevance=1, evidence_strength=0.8, complementarity=0.5, feasibility=0.4, accessibility=0.5)
    assert scores.weighted_score() == 0.71
    args = dict(run_id='r1', mode='fixture', title='Mock lens', disciplines=['Biology','Physics'], problem_component='Example', rationale='Example', potential_application='Example', score_breakdown=scores, limitations=['Mock'], evidence_ids=['e1'])
    assert InterdisciplinaryLens(**args, score=0.71).pathway is None
    with pytest.raises(ValidationError):
        InterdisciplinaryLens(**args, score=1)


def test_briefing_unresolved_evidence():
    with pytest.raises(ValidationError):
        Briefing(run_id='r1', mode='fixture', topic='Mock', title='Mock', summary='Mock', findings=[{'text':'Mock', 'evidence_ids':['missing']}])


def test_run_profile_revision():
    with pytest.raises(ValidationError):
        AgentRun(mode='fixture', trigger='manual', profile_revision=2, profile_snapshot=ResearcherProfile())
