"""Persist bounded, fixed-label worker events without raw model or source text."""
from researchradar.models import AuditEvent
from researchradar.storage.database import StorageConflict

EVENT_TYPES = {'phase_changed','tool_started','tool_finished','decision','policy_blocked','budget_update'}
TOOLS = {'query_plan','arxiv_search','keenable_search','keenable_explore','arxiv_lookup','rank_papers','extract_abstract','interdisciplinary_analysis','download_pdf','extract_pdf','select_pdf_evidence',None}
MESSAGES = {
    'phase_changed':'Research phase entered.', 'tool_started':'Bounded research call started.',
    'tool_finished':'Research call finished.', 'decision':'Invalid or unsupported material discarded.',
    'policy_blocked':'Research call blocked by policy or budget.', 'budget_update':'Resource reservation updated.',
}


# Only code-owned labels can enter durable audit records.
DECISIONS = {
    'BRIDGE_REJECTED': ('blocked', 'Bridge lacked a valid familiar anchor or evidence reference.'),
    'COMPARISON_REJECTED': ('blocked', 'Comparison lacked distinct cited papers or usable distinct excerpts.'),
    'COMPARISON_ACCEPTED': ('ok', 'Provisional cross-paper comparison retained with caveats.'),
    'EVIDENCE_SCORE_CAPPED': ('ok', 'Evidence-strength heuristic capped using cited evidence labels.'),
    'PDF_CALL_LIMIT': ('skipped', 'PDF enrichment deferred due to call budget.'),
    'PDF_FALLBACK': ('skipped', 'No verified PDF quotation; abstract evidence retained.'),
    'PDF_EVIDENCE_ACCEPTED': ('ok', 'Verified PDF page quotation retained.'),
    'INVALID_SOURCE_FORMAT': ('blocked', 'Non-prose source candidate quarantined before model analysis.'),
    'SUSPECTED_SOURCE_INJECTION': ('blocked', 'Suspicious instruction-like source quarantined before model analysis.'),
    'SENSITIVE_SOURCE_CONTENT': ('blocked', 'Source containing sensitive material quarantined before model analysis.'),
    'NO_ABSTRACT_EVIDENCE': ('skipped', 'Model selected no usable abstract quotation.'),
    'NO_VERIFIED_EVIDENCE': ('skipped', 'No ranked candidate yielded verified evidence.'),
    'EVIDENCE_CALL_LIMIT': ('skipped', 'Remaining candidates were not examined within the call budget.'),
    'UNVERIFIED_QUOTATION': ('blocked', 'Unverified quotation discarded.'),
    'EVIDENCE_ACCEPTED': ('ok', 'Verified abstract quotation retained.'),
}


def append_worker_event(db, run_id, payload):
    kind = payload.get('type')
    if kind not in EVENT_TYPES or payload.get('tool') not in TOOLS:
        raise ValueError('Unexpected worker event.')
    reason = payload.get('reason_code')
    message = MESSAGES[kind]
    if kind == 'decision' and isinstance(reason, str) and reason in DECISIONS:
        expected_outcome, message = DECISIONS[reason]
        if payload.get('outcome') != expected_outcome:
            raise ValueError('Unexpected decision outcome.')
    else:
        reason = None
    # Validate types and enums before the event is allowed into storage.
    event = AuditEvent(event_id=1,run_id=run_id,type=kind,phase=payload.get('phase'),
                       tool=payload.get('tool'),outcome=payload.get('outcome'),message=message,reason_code=reason,
                       estimated_cost_usd=payload.get('estimated_cost_usd'))
    fields = event.model_dump(include={'type','phase','tool','outcome','message','estimated_cost_usd','reason_code'})
    if not db.get_control()['stop_requested']:
        try:
            db.update_run(run_id,phase=event.phase,estimated_cost_usd=event.estimated_cost_usd)
        except StorageConflict:
            pass
    return db.append_event(run_id=run_id,**fields)
