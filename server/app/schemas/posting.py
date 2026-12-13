"""Job postings: as received from the API, and after our own cleaning and extraction."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

SalaryPeriod = Literal["year", "month", "week", "day", "hour", "unknown"]


class RawPosting(BaseModel):
    """One posting exactly as the jobs adapter returns it (provider-neutral)."""

    id: str
    title: str
    company: str | None = None
    location: str | None = None
    created: datetime | None = None
    description: str = ""
    salary_min: float | None = None
    salary_max: float | None = None
    salary_is_predicted: bool = False
    url: str | None = None
    category: str | None = None
    country: str = ""
    query: str = Field(default="", description="The search query that surfaced it")


class Posting(RawPosting):
    """A deduplicated posting that passed the relevance filter."""

    relevant: bool = True


class PostingExtraction(BaseModel):
    """What the LLM extracts from one posting (no arithmetic, no opinions)."""

    id: str = Field(description="The posting id, copied verbatim")
    relevant: bool = Field(description="True if the posting is for the requested role")
    skills: list[str] = Field(
        default_factory=list,
        description="Specific skills, tools or technologies explicitly named; max 12",
    )
    seniority: str | None = Field(default=None, description="junior/mid/senior/lead if stated")
    remote: Literal["remote", "on_site", "hybrid", "unknown"] = "unknown"
    salary_period: SalaryPeriod = Field(
        default="unknown", description="Pay period if salary text appears in the description"
    )


class SearchLogEntry(BaseModel):
    """One jobs API request made by the agent (cache hits included). Feeds the run notes."""

    what: str
    where: str = ""
    country: str
    page: int = 1
    fetched: int = 0
    total_matches: int | None = None
    from_cache: bool = False
    error: str | None = None
