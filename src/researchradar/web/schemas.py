"""Public API shapes. Credentials and raw provider output are never included."""
from typing import Generic, Literal, TypeVar
from pydantic import AwareDatetime, BaseModel
from researchradar.models import AgentRun, SafeError, Discovery, InterdisciplinaryLens, CitedEvidence

T = TypeVar('T')

class Page(BaseModel, Generic[T]):
    items: list[T]
    limit: int
    offset: int
    total: int

class Status(BaseModel):
    mode: Literal['fixture', 'live']
    scheduler_state: Literal['enabled', 'paused']
    worker_state: Literal['idle', 'running', 'stopping']
    active_run_id: str | None
    next_run_at: AwareDatetime | None
    last_run_id: str | None
    updated_at: AwareDatetime

class Dashboard(BaseModel):
    status: Status
    library_count: int
    briefing_count: int
    discovery_count: int
    lens_count: int
    latest_run: AgentRun | None

class PublicSettings(BaseModel):
    topic: str
    keywords: list[str]
    interval_seconds: int
    lookback_days: int
    max_candidates: int
    max_papers: int
    mode: Literal['fixture', 'live']
    configured_sources: list[str]
    llm_provider: Literal['gemini', 'deepseek']
    llm_model: str | None
    serendipity_enabled: bool

class ErrorResponse(BaseModel):
    error: SafeError

class RunAccepted(BaseModel):
    run_id: str
    status: Literal['queued', 'running']

class DiscoveryDetail(Discovery):
    evidence: list[CitedEvidence]

class LensDetail(InterdisciplinaryLens):
    evidence: list[CitedEvidence]
