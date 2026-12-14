"""The search plan and the user's decision about it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# Countries the Adzuna API serves, mapped to the currency its salaries are quoted in.
COUNTRY_CURRENCY: dict[str, str] = {
    "gb": "GBP", "us": "USD", "in": "INR", "au": "AUD", "ca": "CAD", "de": "EUR",
    "fr": "EUR", "nl": "EUR", "at": "EUR", "be": "EUR", "es": "EUR", "it": "EUR",
    "pl": "PLN", "br": "BRL", "mx": "MXN", "nz": "NZD", "sg": "SGD", "za": "ZAR",
    "ch": "CHF",
}  # fmt: skip


COUNTRY_NAMES: dict[str, str] = {
    "gb": "United Kingdom", "us": "United States", "in": "India", "au": "Australia",
    "ca": "Canada", "de": "Germany", "fr": "France", "nl": "Netherlands", "at": "Austria",
    "be": "Belgium", "es": "Spain", "it": "Italy", "pl": "Poland", "br": "Brazil",
    "mx": "Mexico", "nz": "New Zealand", "sg": "Singapore", "za": "South Africa",
    "ch": "Switzerland",
}  # fmt: skip


class SearchPlan(BaseModel):
    """How the agent intends to search. Created by the planner, editable by the user."""

    title_variants: list[str] = Field(
        min_length=1, description="Job title phrasings to search, most specific first"
    )
    country: str = Field(description="Two-letter Adzuna country code, e.g. 'in' or 'us'")
    location: str = Field(description="Where to search within the country (city/state or empty)")
    max_days_old: int = Field(default=30, ge=1, le=365)
    target_postings: int = Field(default=100, ge=10, le=500)
    notes: str = Field(default="", description="Why the plan looks like this")

    @field_validator("country")
    @classmethod
    def _valid_country(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in COUNTRY_CURRENCY:
            raise ValueError(f"unsupported country code '{v}'")
        return v

    @field_validator("title_variants")
    @classmethod
    def _clean_titles(cls, v: list[str]) -> list[str]:
        seen: dict[str, str] = {}
        for t in v:
            t = t.strip()
            if t:
                seen.setdefault(t.lower(), t)
        if not seen:
            raise ValueError("at least one title variant is required")
        return list(seen.values())[:6]

    @property
    def currency(self) -> str:
        return COUNTRY_CURRENCY[self.country]


class PlanDecision(BaseModel):
    """The user's response to the plan-approval pause."""

    action: Literal["approve", "edit", "reject"]
    plan: SearchPlan | None = Field(default=None, description="Required for 'edit'")
    feedback: str = Field(default="", description="Used by 'reject' to guide re-planning")

    @model_validator(mode="after")
    def _plan_for_edit(self) -> PlanDecision:
        if self.action == "edit" and self.plan is None:
            raise ValueError("an edited decision must include the plan")
        return self
