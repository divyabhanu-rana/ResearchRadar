"""Limit generated bridges to declared anchors and available evidence."""
from researchradar.models import KnowledgeBridge


def valid_bridges(bridges, profile, allowed_ids):
    anchors = {x.domain.casefold(): x.domain for x in profile.domains
               if x.level in ('intermediate', 'advanced', 'expert')}
    result = []
    for b in bridges[:2]:
        if b.familiar_domain.casefold() not in anchors or not set(b.evidence_ids) <= allowed_ids:
            continue
        if b.familiar_domain.casefold() == b.unfamiliar_domain.casefold():
            continue
        # No proof of an established relation is implied by an abstract quotation.
        data = b.model_dump(exclude={'id'})
        if data['relationship_type'] == 'established_relationship':
            data['relationship_type'] = 'hypothesis'
        result.append(KnowledgeBridge(**data))
    return result
