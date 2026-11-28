"""
Central configuration management for ResearchRadar.

Supports:
- Gemini and DeepSeek LLM providers
- Live and fixture execution modes
- Research discovery configuration
- Serendipity Engine
- KnowledgeBridge
- Interdisciplinary Lens Engine
- Safety and execution budgets
- Local storage management
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated application and agent configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ==================================================
    # Execution mode
    # ==================================================

    radar_mode: Literal["fixture", "live"] = "fixture"

    # ==================================================
    # LLM provider selection
    # ==================================================

    radar_llm_provider: Literal[
        "gemini", "deepseek"
    ] = "gemini"

    # ==================================================
    # Google Gemini configuration
    # ==================================================

    gemini_api_key: SecretStr = SecretStr("")

    gemini_base_url: str = (
        "https://generativelanguage.googleapis.com/v1beta/openai/"
    )

    gemini_model: str = ""

    # ==================================================
    # DeepSeek configuration
    # ==================================================

    deepseek_api_key: SecretStr = SecretStr("")

    deepseek_base_url: str = "https://api.deepseek.com"

    deepseek_model: str = ""

    # ==================================================
    # Research discovery
    # ==================================================

    keenable_api_key: SecretStr = SecretStr("")

    # ==================================================
    # Default research configuration
    # ==================================================

    radar_topic: str = (
        "Retrieval-Augmented Generation and LLM Evaluation"
    )

    radar_interval_seconds: int = Field(
        default=86400,
        ge=10,
    )

    radar_first_run_delay_seconds: int = Field(
        default=5,
        ge=0,
    )

    radar_lookback_days: int = Field(
        default=14,
        ge=1,
        le=365,
    )

    # ==================================================
    # Research execution limits
    # ==================================================

    radar_max_candidates: int = Field(
        default=10,
        ge=1,
        le=100,
    )

    radar_max_papers: int = Field(
        default=3,
        ge=1,
        le=20,
    )

    radar_max_search_calls: int = Field(
        default=6,
        ge=1,
        le=50,
    )

    radar_max_model_calls: int = Field(
        default=12,
        ge=1,
        le=50,
    )

    radar_max_pdf_bytes: int = Field(
        default=10485760,
        ge=1024,
        le=52428800,
    )

    # ==================================================
    # Serendipity Engine and interdisciplinary intelligence
    # ==================================================

    radar_enable_serendipity: bool = True

    radar_exploration_ratio: float = Field(
        default=0.25,
        ge=0.0,
        le=0.5,
    )

    radar_max_discoveries: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    radar_max_lenses: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    # ==================================================
    # Reliability and safety
    # ==================================================

    radar_http_timeout_seconds: int = Field(
        default=20,
        ge=1,
        le=120,
    )

    radar_run_timeout_seconds: int = Field(
        default=180,
        ge=10,
        le=1800,
    )

    radar_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    radar_max_estimated_cost_usd: float = Field(
        default=0.25,
        gt=0,
        le=10,
    )

    # ==================================================
    # Local storage
    # ==================================================

    radar_data_dir: Path = Path("./data")

    # ==================================================
    # Application server
    # ==================================================

    radar_host: Literal["127.0.0.1"] = "127.0.0.1"

    radar_port: int = Field(
        default=8000,
        ge=1024,
        le=65535,
    )

    # ==================================================
    # Execution mode properties
    # ==================================================

    @property
    def is_live(self) -> bool:
        """Return True when live execution is enabled."""
        return self.radar_mode == "live"

    @property
    def is_fixture(self) -> bool:
        """Return True when fixture execution is enabled."""
        return self.radar_mode == "fixture"

    # ==================================================
    # Active LLM provider properties
    # ==================================================

    @property
    def llm_provider(self) -> str:
        """Return the selected LLM provider."""
        return self.radar_llm_provider

    @property
    def llm_api_key(self) -> SecretStr:
        """Return the selected provider's masked API key."""

        if self.radar_llm_provider == "gemini":
            return self.gemini_api_key

        return self.deepseek_api_key

    @property
    def llm_base_url(self) -> str:
        """Return the selected provider's API endpoint."""

        if self.radar_llm_provider == "gemini":
            return self.gemini_base_url

        return self.deepseek_base_url

    @property
    def llm_model(self) -> str:
        """Return the selected model identifier."""

        if self.radar_llm_provider == "gemini":
            return self.gemini_model

        return self.deepseek_model

    # ==================================================
    # Credential availability
    # ==================================================

    @property
    def has_gemini_key(self) -> bool:
        """Check whether Gemini credentials are configured."""

        value = self.gemini_api_key.get_secret_value().strip()

        return bool(value) and value != "YOUR_ACTUAL_GEMINI_API_KEY"

    @property
    def has_deepseek_key(self) -> bool:
        """Check whether DeepSeek credentials are configured."""

        value = self.deepseek_api_key.get_secret_value().strip()

        return bool(value) and value != "YOUR_ACTUAL_DEEPSEEK_API_KEY"

    @property
    def has_keenable_key(self) -> bool:
        """Check whether Keenable credentials are configured."""

        value = self.keenable_api_key.get_secret_value().strip()

        return bool(value) and value != "YOUR_ACTUAL_KEENABLE_API_KEY"

    # ==================================================
    # Storage paths
    # ==================================================

    @property
    def database_path(self) -> Path:
        """Return the SQLite database location."""
        return self.radar_data_dir / "researchradar.db"

    @property
    def papers_dir(self) -> Path:
        """Return the downloaded research papers directory."""
        return self.radar_data_dir / "papers"

    @property
    def briefings_dir(self) -> Path:
        """Return the generated research briefings directory."""
        return self.radar_data_dir / "briefings"

    @property
    def staging_dir(self) -> Path:
        """Return the temporary artefact staging directory."""
        return self.radar_data_dir / "staging"

    @property
    def runs_dir(self) -> Path:
        """Return the execution run directory."""
        return self.radar_data_dir / "runs"

    # ==================================================
    # Configuration validation
    # ==================================================

    @model_validator(mode="after")
    def validate_configuration(self):
        """Reject inconsistent or incomplete configuration."""

        if self.radar_max_papers > self.radar_max_candidates:
            raise ValueError(
                "Maximum papers cannot exceed maximum candidates."
            )

        if not self.radar_topic.strip():
            raise ValueError(
                "The default research topic cannot be empty."
            )

        # Restrict LLM endpoints to approved providers.

        if (
            self.deepseek_base_url.rstrip("/")
            != "https://api.deepseek.com"
        ):
            raise ValueError(
                "Unapproved DeepSeek API endpoint."
            )

        if self.gemini_base_url.rstrip("/") != (
            "https://generativelanguage.googleapis.com/v1beta/openai"
        ):
            raise ValueError(
                "Unapproved Gemini API endpoint."
            )

        # Live mode requires valid configuration for the
        # selected provider and research discovery service.

        if self.is_live:

            if self.radar_llm_provider == "gemini":

                if not self.has_gemini_key:
                    raise ValueError(
                        "Live mode requires GEMINI_API_KEY."
                    )

                if not self.gemini_model.strip():
                    raise ValueError(
                        "Live mode requires GEMINI_MODEL."
                    )

            elif self.radar_llm_provider == "deepseek":

                if not self.has_deepseek_key:
                    raise ValueError(
                        "Live mode requires DEEPSEEK_API_KEY."
                    )

                if not self.deepseek_model.strip():
                    raise ValueError(
                        "Live mode requires DEEPSEEK_MODEL."
                    )

            if not self.has_keenable_key:
                raise ValueError(
                    "Live mode requires KEENABLE_API_KEY."
                )

        return self

    # ==================================================
    # Runtime directory initialisation
    # ==================================================

    def initialise_directories(self) -> None:
        """Create required local runtime directories."""

        directories = (
            self.radar_data_dir,
            self.papers_dir,
            self.briefings_dir,
            self.staging_dir,
            self.runs_dir,
        )

        for directory in directories:
            directory.mkdir(
                parents=True,
                exist_ok=True,
            )

    # ==================================================
    # Safe configuration summary
    # ==================================================

    def safe_summary(self) -> dict:
        """
        Return configuration information without exposing
        API keys or other sensitive credentials.
        """

        return {
            "mode": self.radar_mode,
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model or "Not selected",
            "gemini_configured": self.has_gemini_key,
            "deepseek_configured": self.has_deepseek_key,
            "keenable_configured": self.has_keenable_key,
            "research_topic": self.radar_topic,
            "interval_seconds": self.radar_interval_seconds,
            "serendipity_enabled": self.radar_enable_serendipity,
            "exploration_ratio": self.radar_exploration_ratio,
            "max_candidates": self.radar_max_candidates,
            "max_papers": self.radar_max_papers,
            "max_discoveries": self.radar_max_discoveries,
            "max_lenses": self.radar_max_lenses,
            "max_search_calls": self.radar_max_search_calls,
            "max_model_calls": self.radar_max_model_calls,
            "run_timeout_seconds": self.radar_run_timeout_seconds,
            "max_estimated_cost_usd": (
                self.radar_max_estimated_cost_usd
            ),
            "database_path": str(self.database_path),
            "host": self.radar_host,
            "port": self.radar_port,
        }


# ======================================================
# Central settings instance
# ======================================================

@lru_cache
def get_settings() -> Settings:
    """Return the cached application configuration."""

    return Settings()
