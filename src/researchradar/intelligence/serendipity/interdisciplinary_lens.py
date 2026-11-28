"""Produce bounded, evidence-referenced proposals, never claims of proven solutions."""
from pydantic import Field
from researchradar.models import (DomainModel, Text, Score, Limitations, EvidenceIDs,
    KnowledgeBridge, LensScore, ResearchPathway, InterdisciplinaryLens, Discovery)
from .knowledge_bridge import valid_bridges


class DiscoveryDraft(DomainModel):
    title: Text
    concept: Text
    domain: Text
    summary: Text
    relevance_reason: Text
    score: Score
    evidence_ids: EvidenceIDs
    bridges: list[KnowledgeBridge] = Field(default_factory=list, max_length=2)
    limitations: Limitations


class LensDraft(DomainModel):
    title: Text
    disciplines: list[Text] = Field(min_length=2, max_length=4)
    problem_component: Text
    rationale: Text
    potential_application: Text
    score_breakdown: LensScore
    evidence_ids: EvidenceIDs
    bridges: list[KnowledgeBridge] = Field(default_factory=list, max_length=2)
    limitations: Limitations
    pathway: ResearchPathway | None = None


class Exploration(DomainModel):
    discoveries: list[DiscoveryDraft] = Field(max_length=3)
    lenses: list[LensDraft] = Field(max_length=3)


def explore(provider, run, topic, papers, *, max_discoveries=3, max_lenses=3, previous=()):
    profile = run.profile_snapshot
    evidence = [{'id': e.id, 'title': p.title[:500], 'excerpt': e.excerpt, 'evidence_type': e.evidence_type, 'page':e.page, 'strength':e.strength}
                for p in papers for e in p.evidence]
    if not evidence or profile is None:
        return [], [], 0
    allowed = {e['id'] for e in evidence}
    result = provider.generate(
        'Suggest unfamiliar research concepts and combinations of disciplines using supplied abstract and PDF page excerpts. Use only provided evidence IDs. A citation does not prove a proposed transfer. Phrase all proposed applications as hypotheses or educational analogies, not scientific facts or guarantees. Explain limitations. Connect through declared familiar domains. Return no lenses if no research problem. Include at most one pathway and abstain when evidence is insufficient. Scores are heuristic, not probabilities.',
        {'topic': topic, 'profile': profile.model_dump(mode='json'), 'evidence': evidence}, Exploration, max_tokens=4096)
    discoveries, lenses, rejected = [], [], 0
    familiar = {d.domain.casefold() for d in profile.domains if d.level in ('intermediate','advanced','expert')}
    unfamiliar = {d.domain.casefold() for d in profile.domains if d.level in ('beginner','unfamiliar')}
    seen = set()
    prior = {(d.domain.casefold(), ' '.join(d.concept.casefold().split()), frozenset(d.evidence_ids)) for d in previous}
    for draft in sorted(result.discoveries, key=lambda d:d.score, reverse=True):
        key = (draft.domain.casefold(), ' '.join(draft.concept.casefold().split()))
        if key in seen or key[0] in familiar or not set(draft.evidence_ids) <= allowed or (*key, frozenset(draft.evidence_ids)) in prior:
            rejected += 1
            continue
        data = draft.model_dump(exclude={'bridges'})
        discoveries.append(Discovery(run_id=run.id, mode=run.mode, **data,
            novelty_basis='unfamiliar_in_profile' if key[0] in unfamiliar else 'unknown',
            bridges=valid_bridges(draft.bridges,profile,allowed)))
        seen.add(key)
        if len(discoveries) >= max_discoveries:
            break
    if not profile.problem:
        return discoveries, [], rejected
    used_pathway = False
    seen_lenses = set()
    for draft in sorted(result.lenses,key=lambda d:d.score_breakdown.weighted_score(),reverse=True):
        disciplines = frozenset(x.casefold() for x in draft.disciplines)
        if len(disciplines) != len(draft.disciplines) or disciplines in seen_lenses or (familiar and not disciplines & familiar) or not set(draft.evidence_ids) <= allowed:
            rejected += 1
            continue
        pathway = draft.pathway
        if used_pathway or (pathway and not set(pathway.evidence_ids) <= allowed):
            pathway = None
        data = draft.model_dump(exclude={'bridges','pathway'})
        lenses.append(InterdisciplinaryLens(run_id=run.id,mode=run.mode,**data,
            score=draft.score_breakdown.weighted_score(), bridges=valid_bridges(draft.bridges,profile,allowed),pathway=pathway))
        seen_lenses.add(disciplines)
        used_pathway |= pathway is not None
        if len(lenses) >= max_lenses:
            break
    return discoveries,lenses,rejected
