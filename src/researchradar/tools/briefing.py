"""Assemble an immutable report from actual candidate records, without model-written facts."""
from researchradar.models import Briefing, CitedEvidence, Finding


def build_briefing(run, topic, papers, discoveries, lenses):
    citations = [CitedEvidence(**e.model_dump(), source_title=p.title, source_url=p.source_url)
                 for p in papers for e in p.evidence]
    summary = (f'{len(papers)} newly selected paper record(s), {len(citations)} verified abstract quotation(s), '
               f'{len(discoveries)} unexpected concept(s) and {len(lenses)} proposed interdisciplinary lens(es).')
    if run.mode == 'fixture':
        summary = 'SYNTHETIC FIXTURE — not scientific findings. ' + summary
    return Briefing(run_id=run.id, mode=run.mode, topic=topic,
                    title='ResearchRadar — research intelligence briefing', summary=summary,
                    findings=[Finding(text=f'Abstract excerpt: {e.excerpt}', evidence_ids=[e.id]) for e in citations],
                    evidence=citations, paper_ids=[p.id for p in papers],
                    discovery_ids=[d.id for d in discoveries], lens_ids=[l.id for l in lenses],
                    limitations=['Quotation fidelity checked against retrieved abstracts, not scientific truth or full text.',
                                 'Interdisciplinary recommendations are hypotheses or analogies requiring expert review.',
                                 'No claim of scientific novelty or guaranteed solution is made.'])
