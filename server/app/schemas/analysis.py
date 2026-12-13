"""Deterministic market statistics. Every figure the brief shows comes from these models."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.posting import PostingExtraction


class BatchAnalysis(BaseModel):
    """Result of analysing one batch of postings (one parallel worker)."""

    batch_index: int
    extractions: list[PostingExtraction] = Field(default_factory=list)
    failed_ids: list[str] = Field(default_factory=list, description="Postings the batch skipped")
    error: str | None = None
    n_cached: int = Field(default=0, description="Extractions reused from earlier runs")


class EmployerCount(BaseModel):
    name: str
    postings: int


class DemandStats(BaseModel):
    n_postings: int = 0
    n_last_7_days: int = 0
    n_last_30_days: int = 0
    n_with_date: int = 0
    median_age_days: float | None = None
    distinct_employers: int = 0
    top_employers: list[EmployerCount] = Field(default_factory=list)
    top_employer_share: float = Field(default=0.0, description="Share held by the #1 employer")
    market_total: int | None = Field(
        default=None, description="Total matches the jobs API reports (not just those fetched)"
    )


class SalaryStats(BaseModel):
    currency: str = ""
    period: str = "year"
    n_postings: int = 0
    n_disclosed: int = Field(default=0, description="Postings with a real (not predicted) salary")
    n_predicted_ignored: int = 0
    n_converted: int = Field(default=0, description="Disclosed salaries converted to annual")
    n_outliers_dropped: int = 0
    n_used: int = 0
    disclosure_share: float = 0.0
    median: float | None = None
    p25: float | None = None
    p75: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    assumptions: list[str] = Field(default_factory=list)


class SkillCount(BaseModel):
    skill: str
    postings: int
    share: float = Field(description="Share of postings that name the skill")
    posting_ids: list[str] = Field(default_factory=list, description="Up to 5 example ids")


class SkillStats(BaseModel):
    n_postings_analysed: int = 0
    n_with_skills: int = 0
    top_skills: list[SkillCount] = Field(default_factory=list)


class MarketStats(BaseModel):
    demand: DemandStats = Field(default_factory=DemandStats)
    salary: SalaryStats = Field(default_factory=SalaryStats)
    skills: SkillStats = Field(default_factory=SkillStats)
    n_relevant: int = 0
    n_fetched: int = 0
    n_duplicates_removed: int = 0
    n_irrelevant_removed: int = 0


class BatchExtraction(BaseModel):
    """What the model returns for one batch: one extraction per posting."""

    extractions: list[PostingExtraction]
