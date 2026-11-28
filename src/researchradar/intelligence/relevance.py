"""Bounded relevance ranking with untrusted identifiers validated by the caller."""
from pydantic import Field
from researchradar.models import DomainModel, Score, Text


class RankedPaper(DomainModel):
    paper_id: Text
    score: Score
    reason: Text


class Ranking(DomainModel):
    items: list[RankedPaper] = Field(max_length=100)


def rank_papers(provider, topic, papers):
    data = {'topic': topic, 'candidates': [
        {'paper_id': p.id, 'title': p.title[:500], 'abstract': (p.abstract or '')[:1200]}
        for p in papers]}
    result = provider.generate('Rank the candidates by relevance to the topic, including complementary methods from other disciplines. Use only supplied paper IDs. Scores are subjective estimates.', data, Ranking)
    available = {p.id: p for p in papers}
    ranked = []
    seen = set()
    for item in sorted(result.items, key=lambda x: x.score, reverse=True):
        if item.paper_id not in available or item.paper_id in seen:
            continue
        seen.add(item.paper_id)
        if item.score >= .35:
            ranked.append(available[item.paper_id].model_copy(update={
                'relevance_score': item.score, 'relevance_reason': item.reason[:1000]}))
    return ranked
