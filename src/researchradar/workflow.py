"""Prepare candidate records in a bounded run. The supervisor owns publication.

No subprocess, scheduler or HTTP control wiring in this module. Audit callbacks
receive fixed labels, never raw provider bodies or credentials.
"""
from dataclasses import dataclass, field
from researchradar.models import (AgentRun, Briefing, ResearchPaper, Discovery,
                                 InterdisciplinaryLens, RunCounters, BudgetUsage)
from researchradar.safety.budgets import RunBudget, BudgetExceeded
from researchradar.safety.content import source_rejection
from researchradar.safety.policy import ToolError, PolicyError
from researchradar.intelligence.provider import JsonProvider
from researchradar.intelligence.fixture_responses import fixture_response
from researchradar.intelligence.relevance import rank_papers
from researchradar.intelligence.evidence import extract_evidence
from researchradar.intelligence.serendipity.query_expansion import plan_queries
from researchradar.intelligence.serendipity.explorer import explore
from researchradar.sources.arxiv import ArxivSource
from researchradar.sources.keenable import KeenableSource
from researchradar.sources.fixtures import fixture_papers
from researchradar.tools.briefing import build_briefing
from researchradar.tools.retrieval import PdfSource
from researchradar.tools.extraction import extract_pages
from researchradar.intelligence.full_text import select_full_text
from researchradar.tools.verification import normalise


@dataclass
class PreparedRun:
    papers: list[ResearchPaper] = field(default_factory=list)
    discoveries: list[Discovery] = field(default_factory=list)
    lenses: list[InterdisciplinaryLens] = field(default_factory=list)
    briefing: Briefing | None = None
    counters: RunCounters = field(default_factory=RunCounters)
    usage: BudgetUsage = field(default_factory=BudgetUsage)
    partial: bool = False
    # Local trusted-worker IPC only. Never sent to providers or persisted as full pages.
    pdf_pages: dict[str, dict[int, str]] = field(default_factory=dict)

    def verify_full_text(self, paper, evidence):
        page = self.pdf_pages.get(paper.id, {}).get(evidence.page)
        quote = normalise(evidence.excerpt)
        return bool(paper.mode == 'live' and evidence.paper_id == paper.id and
                    evidence.evidence_type == 'full_text' and page and
                    30 <= len(quote) <= 1000 and quote in normalise(page))


def prepare_run(settings, run: AgentRun, *, known_paper=lambda p: False,
                previous_discoveries=(), observer=lambda **kw: None, budget=None,
                provider=None, arxiv=None, keenable=None, pdf_source=None):
    if run.mode != settings.radar_mode or run.status != 'running' or run.profile_snapshot is None:
        raise ValueError('INVALID_RUN_CONTEXT')
    budget = budget or RunBudget(settings)
    provider = provider or JsonProvider(settings,budget,fixture=fixture_response)
    if settings.radar_mode == 'live':
        arxiv = arxiv or ArxivSource(settings,budget)
        keenable = keenable or KeenableSource(settings,budget)
    if settings.radar_mode == 'live' and getattr(settings, 'radar_max_pdf_bytes', 0) > 0:
        pdf_source = pdf_source or PdfSource(settings, budget)
    else:
        pdf_source = None
    out = PreparedRun()
    profile = run.profile_snapshot
    topic = profile.problem.statement if profile.problem else settings.radar_topic
    secrets = [settings.llm_api_key.get_secret_value(), settings.keenable_api_key.get_secret_value()]
    from researchradar.safety.sanitisation import redact
    if redact(profile.model_dump_json(), secrets) != profile.model_dump_json() or redact(topic,secrets) != topic:
        raise ToolError('SENSITIVE_PROFILE')
    phase = 'discover'

    def event(kind, outcome, message, tool=None, reason_code=None):
        observer(type=kind, outcome=outcome, message=message, phase=phase, tool=tool,
                 estimated_cost_usd=budget.snapshot().estimated_cost_usd, reason_code=reason_code)

    def stage(value):
        nonlocal phase
        budget.check()
        phase = value
        event('phase_changed','info','Research phase entered.')

    def call(tool, fn, default=None):
        budget.check()
        event('tool_started','pending','Bounded research call started.',tool)
        try:
            value = fn()
            budget.check()
        except (ToolError, PolicyError, BudgetExceeded, ValueError) as exc:
            out.partial = True
            out.counters.failed_items += 1
            blocked = isinstance(exc,(PolicyError,BudgetExceeded))
            if blocked: out.counters.blocked += 1
            event('policy_blocked' if blocked else 'tool_finished','blocked' if blocked else 'error',
                  'Research call did not complete; unsafe or invalid results discarded.',tool)
            return default
        event('tool_finished','ok','Bounded research call completed.',tool)
        event('budget_update','info','Resource reservation updated.')
        return value

    stage('discover')
    if settings.radar_mode == 'fixture':
        candidates = fixture_papers()
    else:
        plan = call('query_plan',lambda: plan_queries(provider,topic,profile))
        direct = plan.direct if plan else ' '.join(topic.split()[:5])[:100]
        # Query planning is bounded and happens before ingesting external documents.
        candidates = call('arxiv_search',lambda: arxiv.search(direct,limit=settings.radar_max_candidates,recent=not bool(profile.problem)),[]) or []
        leads = call('keenable_search',lambda: keenable.search(direct,limit=settings.radar_max_candidates,site='arxiv.org'),[]) or []
        if settings.radar_enable_serendipity and plan and settings.radar_exploration_ratio > 0:
            stage('explore')
            more = call('keenable_explore',lambda: keenable.search(plan.exploratory,limit=settings.radar_max_candidates,site='arxiv.org'),[]) or []
            out.counters.exploratory_queries += 1
            # Prioritise exploratory leads for lookup so they cannot be crowded out entirely.
            leads = more + leads
        ids = list(dict.fromkeys(l.arxiv_id for l in leads if l.arxiv_id))[:settings.radar_max_candidates]
        if ids:
            looked_up = call('arxiv_lookup',lambda: arxiv.lookup(ids),[]) or []
            candidates = looked_up + candidates
    out.counters.discovered = len(candidates)
    stage('filter')
    seen, fresh = set(), []
    for p in candidates:
        key=(p.source,p.source_id,p.version)
        if p.mode != run.mode or p.source != 'arxiv':
            out.counters.blocked += 1
            out.partial = True
            continue
        rejection = source_rejection(p, secrets)
        if rejection:
            out.counters.blocked += 1
            out.partial = True
            event('decision', 'blocked', 'Source candidate quarantined before model analysis.', reason_code=rejection)
            continue
        if key in seen or known_paper(p):
            out.counters.duplicates += 1
            continue
        seen.add(key)
        if p.abstract:
            fresh.append(p)
        if len(fresh) >= settings.radar_max_candidates:
            break
    ranked = call('rank_papers',lambda:rank_papers(provider,topic,fresh),[]) if fresh else []
    ranked = ranked or []
    out.counters.relevant = len(ranked)
    stage('analyse')
    # Limit publication count, not the number of candidates examined.
    # Preserve one model call for interdisciplinary analysis when enabled.
    for p in ranked[:settings.radar_max_candidates]:
        if len(out.papers) >= settings.radar_max_papers:
            break
        reserve = int(settings.radar_enable_serendipity)
        if budget.snapshot().model_calls >= settings.radar_max_model_calls - reserve:
            out.partial = True
            event('decision','skipped','Remaining candidates were not examined within the call budget.',
                  'extract_abstract', 'EVIDENCE_CALL_LIMIT')
            break
        result = call('extract_abstract',lambda p=p: extract_evidence(provider,p,topic))
        if result is None:
            continue
        paper,rejected = result
        out.counters.blocked += rejected
        if rejected:
            out.partial = True
            event('decision','blocked','Unverified quotation discarded.', 'extract_abstract', 'UNVERIFIED_QUOTATION')
        if paper.evidence:
            out.papers.append(paper)
            out.counters.verified_claims += len(paper.evidence)
            event('decision','ok','Verified abstract quotation retained.', 'extract_abstract', 'EVIDENCE_ACCEPTED')
        elif not rejected:
            event('decision','skipped','Model selected no usable abstract quotation.', 'extract_abstract', 'NO_ABSTRACT_EVIDENCE')
    if ranked and not out.papers:
        event('decision','skipped','No ranked candidate yielded verified evidence.', 'extract_abstract', 'NO_VERIFIED_EVIDENCE')
    # Enrich accepted abstract records, keeping fallback evidence if PDF retrieval fails.
    if pdf_source is not None and out.papers:
        stage('retrieve')
        for index, paper in enumerate(out.papers):
            reserve = int(settings.radar_enable_serendipity)
            if budget.snapshot().model_calls >= settings.radar_max_model_calls - reserve:
                event('decision','skipped','PDF enrichment deferred due to call budget.', 'extract_pdf','PDF_CALL_LIMIT')
                break
            raw = call('download_pdf',lambda paper=paper: pdf_source.fetch(paper))
            if raw is None:
                out.papers[index] = paper.model_copy(update={'full_text_status':'unavailable'})
                event('decision','skipped','PDF unavailable; retaining abstract evidence.', 'download_pdf','PDF_FALLBACK')
                continue
            pages = call('extract_pdf',lambda: extract_pages(raw,budget,secrets))
            if pages is None:
                out.papers[index] = paper.model_copy(update={'full_text_status':'unavailable'})
                event('decision','skipped','PDF unavailable; retaining abstract evidence.', 'extract_pdf','PDF_FALLBACK')
                continue
            out.counters.retrieved += 1
            selected = call('select_pdf_evidence',lambda: select_full_text(provider,paper,topic,pages))
            if selected is None:
                continue
            evidence,rejected = selected
            if rejected:
                out.counters.blocked += rejected
                out.partial = True
                event('decision','blocked','Unverified page selection discarded.', 'select_pdf_evidence','UNVERIFIED_QUOTATION')
            if evidence:
                out.pdf_pages[paper.id] = {e.page: pages[e.page] for e in evidence}
                out.papers[index] = paper.model_copy(update={'evidence':[*paper.evidence,*evidence],
                    'full_text_status':'available','pdf_available':False})
                out.counters.verified_claims += len(evidence)
                event('decision','ok','Verified PDF page quotation retained.', 'select_pdf_evidence','PDF_EVIDENCE_ACCEPTED')
            else:
                event('decision','skipped','No suitable page quotation; retaining abstract evidence.', 'select_pdf_evidence','PDF_FALLBACK')
    comparisons = []
    if out.papers and settings.radar_enable_serendipity:
        stage('recommend')
        def synthesis_decision(code):
            event('decision', 'blocked' if code in {'BRIDGE_REJECTED','COMPARISON_REJECTED'} else 'ok',
                  'Research synthesis decision.', 'interdisciplinary_analysis', code)
        result = call('interdisciplinary_analysis',lambda: explore(provider,run,topic,out.papers,
                    max_discoveries=settings.radar_max_discoveries,max_lenses=settings.radar_max_lenses,previous=previous_discoveries, comparisons=comparisons, decision=synthesis_decision))
        if result is not None:
            out.discoveries,out.lenses,rejected = result
            out.counters.blocked += rejected
            if rejected:
                out.partial = True
                event('decision','blocked','Invalid interdisciplinary recommendation discarded.')
    stage('verify')
    if out.papers:
        out.briefing = build_briefing(run,topic,out.papers,out.discoveries,out.lenses,comparisons=comparisons)
    out.usage = budget.snapshot()
    return out
