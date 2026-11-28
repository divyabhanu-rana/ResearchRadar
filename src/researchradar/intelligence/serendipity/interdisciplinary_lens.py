"""Produce bounded, evidence-referenced proposals, never claims of proven solutions."""
from pydantic import Field
from researchradar.models import (DomainModel, Text, Score, Limitations, EvidenceIDs,
    KnowledgeBridge, LensScore, ResearchPathway, InterdisciplinaryLens, Discovery, Comparison)
from .knowledge_bridge import valid_bridges
from researchradar.intelligence.synthesis import calibrated_score, validate_comparisons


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
    comparisons: list[Comparison] = Field(default_factory=list, max_length=3)


def explore(provider, run, topic, papers, *, max_discoveries=3, max_lenses=3, previous=(), comparisons=None, decision=lambda code: None):
    profile = run.profile_snapshot
    evidence = [{'id': e.id, 'paper_id': p.id, 'title': p.title[:500], 'excerpt': e.excerpt, 'evidence_type': e.evidence_type, 'page':e.page, 'strength':e.strength}
                for p in papers for e in p.evidence]
    if not evidence or profile is None:
        return [], [], 0
    evidence_by_id = {e.id: e for p in papers for e in p.evidence}
    allowed = set(evidence_by_id)
    result = provider.generate(
        'Suggest unfamiliar research concepts and combinations of disciplines using supplied abstract and PDF page excerpts. Use only provided evidence IDs. A citation does not prove a proposed transfer. Phrase all proposed applications as hypotheses or educational analogies, not scientific facts or guarantees. Explain limitations. Connect through declared familiar domains. Return no lenses if no research problem. Include at most one pathway and abstain when evidence is insufficient. Scores are heuristic, not probabilities. Where useful, return up to three comparisons of excerpts from distinct papers, citing evidence IDs from both. Distinguish shared methods from agreement of results; use non_comparable or uncertain where assumptions differ. Corroboration is provisional, never proof of independent validation. Include a specific caveat for each comparison. Do not count repeated abstract/PDF passages as separate evidence. For bridges use a declared intermediate, advanced or expert anchor and a different domain; explain the mapping and its limits.',
        {'topic': topic, 'profile': profile.model_dump(mode='json'), 'evidence': evidence}, Exploration, max_tokens=4096)
    if comparisons is not None:
        comparisons.extend(validate_comparisons(result.comparisons, evidence_by_id, decision))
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
            bridges=valid_bridges(draft.bridges,profile,allowed,decision=decision)))
        seen.add(key)
        if len(discoveries) >= max_discoveries:
            break
    if not profile.problem:
        return discoveries, [], rejected
    used_pathway = False
    seen_lenses = set()
    eligible = [d for d in result.lenses if set(d.evidence_ids) <= allowed]
    rejected += len(result.lenses) - len(eligible)
    for draft in eligible:
        score = calibrated_score(draft.score_breakdown, draft.evidence_ids, evidence_by_id)
        if score.evidence_strength < draft.score_breakdown.evidence_strength:
            decision('EVIDENCE_SCORE_CAPPED')
        draft.score_breakdown = score
    for draft in sorted(eligible,key=lambda d:d.score_breakdown.weighted_score(),reverse=True):
        disciplines = frozenset(x.casefold() for x in draft.disciplines)
        if len(disciplines) != len(draft.disciplines) or disciplines in seen_lenses or (familiar and not disciplines & familiar) or not set(draft.evidence_ids) <= allowed:
            rejected += 1
            continue
        pathway = draft.pathway
        if used_pathway or (pathway and not set(pathway.evidence_ids) <= allowed):
            pathway = None
        data = draft.model_dump(exclude={'bridges','pathway'})
        lenses.append(InterdisciplinaryLens(run_id=run.id,mode=run.mode,**data,
            score=draft.score_breakdown.weighted_score(), bridges=valid_bridges(draft.bridges,profile,allowed,decision=decision),pathway=pathway))
        seen_lenses.add(disciplines)
        used_pathway |= pathway is not None
        if len(lenses) >= max_lenses:
            break
    return discoveries,lenses,rejected
