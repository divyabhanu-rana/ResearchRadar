"""Extract verbatim abstract excerpts with no invented claims or page numbers."""
from pydantic import Field
from researchradar.models import DomainModel, Text
from researchradar.tools.verification import abstract_evidence


class AbstractQuotes(DomainModel):
    excerpts: list[Text] = Field(max_length=2)


def extract_evidence(provider, paper, topic):
    if not paper.abstract:
        return paper, 0
    result = provider.generate('Select up to two exact contiguous verbatim quotations relevant to the topic. Each must be 30 to 1000 characters. Return an empty list if insufficient. Do not paraphrase.',
                               {'topic': topic, 'title': paper.title[:500], 'abstract': paper.abstract[:10000]},
                               AbstractQuotes, max_tokens=1024)
    evidence, seen, rejected = [], set(), 0
    for excerpt in result.excerpts:
        try:
            item = abstract_evidence(paper, excerpt)
        except ValueError:
            rejected += 1
            continue
        if item.excerpt not in seen:
            evidence.append(item)
            seen.add(item.excerpt)
    return paper.model_copy(update={'evidence': evidence}), rejected
