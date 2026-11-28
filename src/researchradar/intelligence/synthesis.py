"""Conservative synthesis rules: citation identity is not scientific validation."""
import unicodedata
from researchradar.models import Comparison, LensScore


def quote_key(text):
    # Comparison only: never rewrite the source quotation or its page locator.
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def calibrated_score(score, evidence_ids, evidence_by_id):
    # Conservative heuristic, not a statistical confidence estimate. Multiple
    # quotations (or multiple papers) do not automatically establish independence.
    caps = {'uncertain': .20, 'limited': .40, 'moderate': .65, 'strong': .85}
    cap = min((caps[evidence_by_id[i].strength] for i in evidence_ids), default=0)
    return LensScore(**{**score.model_dump(), 'evidence_strength': min(score.evidence_strength, cap)})


def validate_comparisons(proposals, evidence_by_id, decision=lambda code: None):
    accepted, seen = [], set()
    for draft in proposals[:3]:
        ids = list(dict.fromkeys(draft.evidence_ids))
        if not set(ids) <= evidence_by_id.keys() or len({evidence_by_id[i].paper_id for i in ids}) < 2:
            decision('COMPARISON_REJECTED')
            continue
        # Quoting two copies of the same sentence is not corroboration.
        if len({quote_key(evidence_by_id[i].excerpt) for i in ids}) < 2:
            decision('COMPARISON_REJECTED')
            continue
        key = (draft.classification, frozenset(ids))
        if key in seen:
            continue
        seen.add(key)
        caveat = ('Provisional comparison of selected excerpts; independent corroboration, '
                  'methodological comparability and scientific validity have not been established.')
        if draft.caveat:
            caveat += ' ' + draft.caveat
        accepted.append(Comparison(classification=draft.classification, text=draft.text,
                                   evidence_ids=ids, caveat=caveat))
        decision('COMPARISON_ACCEPTED')
    return accepted
