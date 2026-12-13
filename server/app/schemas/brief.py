"""The market brief. `BriefDraft` is what the LLM writes; `MarketBrief` is the final output."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.plan import SearchPlan
from app.schemas.request import QA

Confidence = Literal["High", "Medium", "Low"]
OutlookLabel = Literal["Favourable", "Competitive", "Hard to fill"]
# Which measured fact an insight rests on. Code uses it to attach n and confidence.
Basis = Literal["demand", "recency", "employers", "salary", "disclosure", "skills"]


# --- what the model writes -----------------------------------------------------------------
class DraftInsight(BaseModel):
    basis: Basis = Field(description="The statistic this insight is about")
    text: str = Field(description="One specific sentence using only numbers from the stats")


class DraftBrief(BaseModel):
    summary: str = Field(description="2-3 sentences on the market for this role and location")
    insights: list[DraftInsight] = Field(min_length=3, max_length=8)
    suggested_title: str
    top_skills_to_lead_with: list[str] = Field(min_length=1, max_length=8)
    outlook_reason: str = Field(
        description="One line explaining the given hiring outlook from the given signals"
    )


# --- final output ---------------------------------------------------------------------------
class Insight(BaseModel):
    text: str
    basis: Basis
    confidence: Confidence
    n_postings: int = Field(description="Number of postings behind this insight")
    confidence_reason: str = ""
    example_posting_ids: list[str] = Field(default_factory=list)


class SalaryBand(BaseModel):
    low: float | None = Field(description="25th percentile")
    median: float | None
    high: float | None = Field(description="75th percentile")
    currency: str
    period: str = "year"
    confidence: Confidence
    n_postings: int


class Recommendations(BaseModel):
    suggested_title: str
    salary_band: SalaryBand
    top_skills: list[str]


class Outlook(BaseModel):
    label: OutlookLabel
    reason: str
    confidence: Confidence = "Low"
    signals: dict[str, str] = Field(default_factory=dict, description="The measured inputs")


class RunNotes(BaseModel):
    request: dict[str, str | None] = Field(default_factory=dict)
    questions_and_answers: list[QA] = Field(default_factory=list)
    plan: SearchPlan | None = None
    postings_fetched: int = 0
    postings_analysed: int = 0
    duplicates_removed: int = 0
    broaden_retries_used: int = 0
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    models_used: list[str] = Field(default_factory=list)


class MarketBrief(BaseModel):
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: Outlook
    run_notes: RunNotes
