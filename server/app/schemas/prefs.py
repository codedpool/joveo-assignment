"""Long-term user preferences remembered across runs (LangGraph Store)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class UserPrefs(BaseModel):
    currency: str | None = Field(default=None, description="Preferred salary currency, ISO code")
    country: str | None = Field(default=None, description="Default Adzuna country code")
    seniority: str | None = None
