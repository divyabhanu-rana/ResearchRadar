"""Validated domain objects for ResearchRadar (API contract v2).

These validate structure, not scientific truth or database references.
Publication must additionally verify evidence, mode and run ownership.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal, Self
from uuid import uuid4

from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints,
    field_validator, model_validator,
)

Mode = Literal['fixture', 'live']
ExpertiseLevel = Literal['unfamiliar', 'beginner', 'intermediate', 'advanced', 'expert']
RunState = Literal['queued', 'running', 'success', 'no_updates', 'partial', 'failed', 'cancelled']
Phase = Literal['start', 'discover', 'filter', 'retrieve', 'analyse', 'compare', 'explore', 'bridge', 'recommend', 'persist', 'verify', 'finalise']
Score = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0, strict=True)]
Money = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
MediumText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
ProblemText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
EvidenceIDs = Annotated[list[Text], Field(min_length=1)]
Limitations = Annotated[list[Text], Field(min_length=1)]


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def unique_texts(values: list[str]) -> list[str]:
    if len({v.casefold() for v in values}) != len(values):
        raise ValueError('Duplicate entries are not permitted.')
    return values


class DomainModel(BaseModel):
    model_config = ConfigDict(extra='forbid', validate_assignment=True)

    @field_validator('*', mode='after')
    @classmethod
    def normalise_datetimes(cls, value):
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc)
        return value


class DomainExpertise(DomainModel):
    domain: ShortText
    level: ExpertiseLevel


class ResearchProblem(DomainModel):
    statement: ProblemText
    objectives: list[MediumText] = Field(max_length=8)
    constraints: list[MediumText] = Field(max_length=8)


class ProfileUpdate(DomainModel):
    domains: list[DomainExpertise] = Field(max_length=20)
    interests: list[ShortText] = Field(max_length=12)
    problem: ResearchProblem | None

    @field_validator('domains')
    @classmethod
    def distinct_domains(cls, value):
        unique_texts([x.domain for x in value])
        return value

    @field_validator('interests')
    @classmethod
    def distinct_interests(cls, value):
        return unique_texts(value)


class ResearcherProfile(ProfileUpdate):
    domains: list[DomainExpertise] = Field(default_factory=list, max_length=20)
    interests: list[ShortText] = Field(default_factory=list, max_length=12)
    problem: ResearchProblem | None = None
    revision: Count = 0
    updated_at: AwareDatetime = Field(default_factory=utc_now)


class Evidence(DomainModel):
    id: Text = Field(default_factory=new_id)
    paper_id: Text
    claim: Text
    excerpt: Text
    page: Annotated[int, Field(ge=1, strict=True)] | None
    evidence_type: Literal['full_text', 'abstract']
    strength: Literal['limited', 'moderate', 'strong', 'uncertain']
    limitation: Text | None = None

    @model_validator(mode='after')
    def check_page(self) -> Self:
        if self.evidence_type == 'full_text' and self.page is None:
            raise ValueError('Full-text evidence requires a one-based PDF page.')
        if self.evidence_type == 'abstract' and self.page is not None:
            raise ValueError('Abstract evidence must not have a PDF page.')
        return self


class ResearchPaper(DomainModel):
    id: Text = Field(default_factory=new_id)
    mode: Mode
    source: Literal['arxiv', 'keenable']
    source_id: Text
    version: Text | None = None
    title: Text
    authors: list[Text] = Field(default_factory=list)
    abstract: Text | None = None
    source_url: Text
    published_at: AwareDatetime | None = None
    retrieved_at: AwareDatetime | None = None
    relevance_score: Score | None = None
    relevance_reason: str = ''
    full_text_status: Literal['available', 'unavailable', 'metadata_only'] = 'metadata_only'
    pdf_available: bool = False
    evidence: list[Evidence] = Field(default_factory=list)

    @field_validator('source_url')
    @classmethod
    def https_only(cls, value):
        from urllib.parse import urlsplit
        url = urlsplit(value)
        if url.scheme != 'https' or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError('Source URL must be HTTPS without user credentials.')
        return value

    @model_validator(mode='after')
    def check_evidence(self) -> Self:
        if self.pdf_available and self.full_text_status != 'available':
            raise ValueError('PDF availability contradicts full-text status.')
        if any(e.paper_id != self.id for e in self.evidence):
            raise ValueError('Evidence belongs to a different paper.')
        if self.full_text_status != 'available' and any(e.evidence_type == 'full_text' for e in self.evidence):
            raise ValueError('Full-text evidence requires available full text.')
        return self


class CitedEvidence(Evidence):
    source_title: Text
    source_url: Text

    @field_validator('source_url')
    @classmethod
    def https_only(cls, value):
        return ResearchPaper.https_only(value)


class ConceptMapping(DomainModel):
    familiar: Text
    unfamiliar: Text


class KnowledgeBridge(DomainModel):
    id: Text = Field(default_factory=new_id)
    familiar_domain: Text
    familiar_concept: Text
    unfamiliar_domain: Text
    unfamiliar_concept: Text
    mapping: list[ConceptMapping] = Field(min_length=1)
    explanation: Text
    relationship_type: Literal['established_relationship', 'analogy', 'hypothesis']
    limitations: Limitations
    evidence_ids: EvidenceIDs


class Discovery(DomainModel):
    id: Text = Field(default_factory=new_id)
    run_id: Text
    mode: Mode
    created_at: AwareDatetime = Field(default_factory=utc_now)
    title: Text
    concept: Text
    domain: Text
    summary: Text
    relevance_reason: Text
    novelty_basis: Literal['unfamiliar_in_profile', 'absent_from_library', 'unknown']
    score: Score
    evidence_ids: EvidenceIDs
    bridges: list[KnowledgeBridge] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)


class LensScore(DomainModel):
    relevance: Score
    evidence_strength: Score
    complementarity: Score
    feasibility: Score
    accessibility: Score

    def weighted_score(self) -> float:
        return round(0.30*self.relevance + 0.25*self.evidence_strength +
                     0.20*self.complementarity + 0.15*self.feasibility +
                     0.10*self.accessibility, 6)


class ResearchPathway(DomainModel):
    research_question: Text
    hypothesis: Text | None = None
    methods: list[Text]
    required_data: list[Text]
    required_expertise: list[Text]
    evaluation_criteria: list[Text]
    limitations: Limitations
    evidence_ids: EvidenceIDs


class InterdisciplinaryLens(DomainModel):
    id: Text = Field(default_factory=new_id)
    run_id: Text
    mode: Mode
    created_at: AwareDatetime = Field(default_factory=utc_now)
    title: Text
    disciplines: list[Text] = Field(min_length=2)
    problem_component: Text
    rationale: Text
    potential_application: Text
    score: Score
    score_breakdown: LensScore
    evidence_ids: EvidenceIDs
    bridges: list[KnowledgeBridge] = Field(default_factory=list)
    limitations: Limitations
    pathway: ResearchPathway | None = None

    @field_validator('disciplines')
    @classmethod
    def distinct_disciplines(cls, value):
        return unique_texts(value)

    @model_validator(mode='after')
    def verify_score(self) -> Self:
        if abs(self.score - self.score_breakdown.weighted_score()) > 1e-6:
            raise ValueError('Lens score must match the backend weighted score.')
        return self


class Finding(DomainModel):
    text: Text
    evidence_ids: EvidenceIDs


class Comparison(DomainModel):
    classification: Literal['corroboration', 'apparent_tension', 'non_comparable', 'uncertain']
    text: Text
    evidence_ids: EvidenceIDs
    caveat: Text | None = None


class Briefing(DomainModel):
    id: Text = Field(default_factory=new_id)
    run_id: Text
    mode: Mode
    topic: Text
    created_at: AwareDatetime = Field(default_factory=utc_now)
    title: Text
    summary: Text
    findings: list[Finding] = Field(default_factory=list)
    evidence: list[CitedEvidence] = Field(default_factory=list)
    comparisons: list[Comparison] = Field(default_factory=list)
    limitations: list[Text] = Field(default_factory=list)
    paper_ids: list[Text] = Field(default_factory=list)
    discovery_ids: list[Text] = Field(default_factory=list)
    lens_ids: list[Text] = Field(default_factory=list)

    @model_validator(mode='after')
    def check_references(self) -> Self:
        available = {e.id for e in self.evidence}
        if len(available) != len(self.evidence):
            raise ValueError('Duplicate evidence IDs in briefing.')
        if any(e.paper_id not in self.paper_ids for e in self.evidence):
            raise ValueError('Briefing evidence references an unlisted paper.')
        for item in [*self.findings, *self.comparisons]:
            if not set(item.evidence_ids) <= available:
                raise ValueError('Briefing contains unresolved evidence IDs.')
        return self


class FieldError(DomainModel):
    field: Text
    message: Text


class SafeError(DomainModel):
    code: Annotated[str, StringConstraints(pattern=r'^[A-Z][A-Z0-9_]*$')]
    message: Text
    retryable: bool = False
    field_errors: list[FieldError] | None = None


class RunCounters(DomainModel):
    discovered: Count = 0
    relevant: Count = 0
    duplicates: Count = 0
    retrieved: Count = 0
    verified_claims: Count = 0
    published_papers: Count = 0
    blocked: Count = 0
    failed_items: Count = 0
    exploratory_queries: Count = 0
    published_discoveries: Count = 0
    published_lenses: Count = 0


class AgentRun(DomainModel):
    id: Text = Field(default_factory=new_id)
    mode: Mode
    trigger: Literal['scheduled', 'manual']
    status: RunState = 'queued'
    phase: Phase | None = None
    started_at: AwareDatetime | None = None
    finished_at: AwareDatetime | None = None
    created_at: AwareDatetime = Field(default_factory=utc_now)
    counters: RunCounters = Field(default_factory=RunCounters)
    estimated_cost_usd: Money | None = None
    error: SafeError | None = None
    briefing_id: Text | None = None
    duration_ms: Count | None = None
    profile_revision: Count | None = None
    profile_snapshot: ResearcherProfile | None = None

    @model_validator(mode='after')
    def check_profile(self) -> Self:
        if self.profile_snapshot is not None and self.profile_revision != self.profile_snapshot.revision:
            raise ValueError('Run profile revision does not match its snapshot.')
        return self


class BudgetUsage(DomainModel):
    search_calls: Count = 0
    model_calls: Count = 0
    prompt_tokens: Count = 0
    completion_tokens: Count = 0
    downloaded_bytes: Count = 0
    estimated_cost_usd: Money | None = None


class AuditEvent(DomainModel):
    event_id: Annotated[int, Field(ge=1, strict=True)]
    run_id: Text | None = None
    sequence: Annotated[int, Field(ge=1, strict=True)] | None = None
    timestamp: AwareDatetime = Field(default_factory=utc_now)
    mode: Mode | None = None
    type: Literal['run_started', 'phase_changed', 'tool_started', 'tool_finished', 'decision', 'retry', 'policy_blocked', 'budget_update', 'publication', 'stop_requested', 'worker_stopped', 'run_finished', 'scheduler_changed']
    phase: Phase | None = None
    tool: Text | None = None
    outcome: Literal['pending', 'ok', 'skipped', 'blocked', 'error', 'cancelled', 'info']
    message: Text
    duration_ms: Count | None = None
    estimated_cost_usd: Money | None = None
    reason_code: Text | None = None
    input_summary: Text | None = None
    output_summary: Text | None = None