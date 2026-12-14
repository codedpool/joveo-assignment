"""Application settings, loaded once from the environment / .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = SERVER_DIR.parent

JobsMode = Literal["live", "cache_only", "fixture"]
ReasoningEffort = Literal["none", "low", "medium", "high"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", SERVER_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # LLM
    openai_api_key: SecretStr = SecretStr("")
    model_fast: str = "gpt-6-luna"
    model_strong: str = "gpt-6.2-sol"
    model_fallback: str = "gpt-6.1-terra"
    # Hidden reasoning tokens are billed as output, so effort is set per role.
    reasoning_fast: ReasoningEffort = "none"
    # gpt-6.2-sol rejects "none" (verified by scripts/smoke_models.py) but handles tools at "low".
    reasoning_tools: ReasoningEffort = "low"
    reasoning_strong: ReasoningEffort = "low"
    reasoning_fallback: ReasoningEffort = "low"
    llm_timeout_s: float = 60.0
    llm_max_retries: int = 2
    llm_hard_cap_usd: float = 1.60
    # Seeds the spend counter on hosts whose disk is wiped on restart (see README).
    llm_spend_already_used_usd: float = 0.0

    # Jobs data (accepts the older ADZUNA_USERNAME / ADZUNA_API_KEY names too)
    adzuna_app_id: str = Field(
        default="", validation_alias=AliasChoices("ADZUNA_APP_ID", "ADZUNA_USERNAME")
    )
    adzuna_app_key: str = Field(
        default="", validation_alias=AliasChoices("ADZUNA_APP_KEY", "ADZUNA_API_KEY")
    )
    jobs_mode: JobsMode = "cache_only"
    adzuna_hard_cap: int = 25
    adzuna_calls_already_used: int = 2  # spent on key checks before the cache existed
    max_calls_per_run: int = 4
    results_per_page: int = 50
    jobs_timeout_s: float = 20.0

    # Agent behaviour
    max_clarify_rounds: int = 2
    max_broaden_retries: int = 2
    max_tool_rounds: int = 6  # cap on model <-> tool round trips in one fetch loop
    max_plan_rounds: int = 3  # plan drafts before a rejected plan is accepted anyway
    min_relevant_postings: int = 25
    default_target_postings: int = 100
    batch_size: int = 50  # postings per parallel analysis batch (spec requires batching >200)
    description_chars: int = 700  # job description characters sent to the model per posting
    auto_approve_plan: bool = False

    # API
    client_origin: str = "http://localhost:3000"
    demo_passcode: str = ""
    rate_limit_per_minute: int = 20
    max_runs_per_client_per_hour: int = 6
    max_concurrent_runs: int = 3
    max_body_bytes: int = 16_000
    # How many reverse proxies sit in front (Render = 1). 0 trusts only the socket address.
    trusted_proxy_hops: int = 0

    # Storage
    cache_dir: Path = SERVER_DIR / ".cache"


@lru_cache
def get_settings() -> Settings:
    return Settings()
