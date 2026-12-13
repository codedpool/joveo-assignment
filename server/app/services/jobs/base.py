"""Provider-neutral interface for a jobs API."""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field, field_validator

from app.schemas.plan import COUNTRY_CURRENCY
from app.schemas.posting import RawPosting


class SearchParams(BaseModel):
    """One page of one search. Identical params always map to the same cache entry."""

    country: str
    what: str = Field(min_length=1)
    where: str = ""
    max_days_old: int = Field(default=30, ge=1, le=365)
    page: int = Field(default=1, ge=1, le=20)
    results_per_page: int = Field(default=50, ge=1, le=50)
    title_only: bool = False

    @field_validator("country")
    @classmethod
    def _country(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in COUNTRY_CURRENCY:
            raise ValueError(f"unsupported country '{v}'")
        return v

    @field_validator("what", "where")
    @classmethod
    def _norm(cls, v: str) -> str:
        return " ".join(v.split())


class SearchResult(BaseModel):
    postings: list[RawPosting] = Field(default_factory=list)
    total_count: int | None = Field(default=None, description="Matches reported by the API")
    page: int = 1
    from_cache: bool = False
    skipped: int = Field(default=0, description="Malformed entries that were ignored")


class JobsProvider(Protocol):
    async def search(self, params: SearchParams, run_id: str = "") -> SearchResult: ...
