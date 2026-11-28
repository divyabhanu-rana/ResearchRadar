"""Check quotation fidelity; this does not establish scientific truth."""
from researchradar.models import Evidence, ResearchPaper


def normalise(text: str) -> str:
    return ' '.join(text.split())


def verify_abstract(paper: ResearchPaper, excerpt: str) -> bool:
    value = normalise(excerpt)
    return bool(paper.abstract and 30 <= len(value) <= 1000 and
                value in normalise(paper.abstract))


def abstract_evidence(paper: ResearchPaper, excerpt: str) -> Evidence:
    if not verify_abstract(paper, excerpt):
        raise ValueError('UNVERIFIED_EXCERPT')
    return Evidence(paper_id=paper.id, claim=normalise(excerpt), excerpt=normalise(excerpt),
                    page=None, evidence_type='abstract', strength='limited',
                    limitation='Abstract quotation only; methods, context and scientific validity have not been independently assessed.')
