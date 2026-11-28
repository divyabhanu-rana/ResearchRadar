"""Assemble an immutable report from actual candidate records, without model-written facts."""
from researchradar.models import Briefing, CitedEvidence, Finding


def build_briefing(run, topic, papers, discoveries, lenses, *, comparisons=()):
    citations = [CitedEvidence(**e.model_dump(), source_title=p.title, source_url=p.source_url)
                 for p in papers for e in p.evidence]
    abstract_count = sum(e.evidence_type == 'abstract' for e in citations)
    pdf_count = len(citations) - abstract_count
    summary = (f'{len(papers)} newly selected paper record(s), {abstract_count} verified abstract quotation(s), '
               f'{pdf_count} verified PDF page quotation(s), '
               f'{len(discoveries)} potentially unfamiliar concept(s), {len(lenses)} proposed interdisciplinary lens(es) and '
               f'{len(comparisons)} provisional cross-paper comparison(s).')
    if run.mode == 'fixture':
        summary = 'SYNTHETIC FIXTURE — not scientific findings. ' + summary
    return Briefing(run_id=run.id, mode=run.mode, topic=topic,
                    title='ResearchRadar — research intelligence briefing', summary=summary,
                    findings=[Finding(text=(f'PDF page {e.page}: {e.excerpt}' if e.evidence_type == 'full_text' else f'Abstract excerpt: {e.excerpt}'), evidence_ids=[e.id]) for e in citations],
                    comparisons=list(comparisons), evidence=citations, paper_ids=[p.id for p in papers],
                    discovery_ids=[d.id for d in discoveries], lens_ids=[l.id for l in lenses],
                    limitations=['Quotation fidelity checked against retrieved abstracts or extracted PDF page text, not scientific truth. PDFs are not retained for local download.',
                                 'Interdisciplinary recommendations are hypotheses or analogies requiring expert review.',
                                 'Lens evidence-strength scores are conservatively capped heuristics, not scientific confidence estimates.',
                                 'Repeated abstract and PDF passages are not independent support.',
                                 'No claim of scientific novelty or guaranteed solution is made.'])
