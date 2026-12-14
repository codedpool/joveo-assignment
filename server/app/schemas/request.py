"""Models for the user's hiring request and the clarification exchange."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Remote = Literal["remote", "on_site", "hybrid", "any"]


class HiringRequest(BaseModel):
    """What the user asked for. Only `role` and `location` are required."""

    role: str = Field(
        min_length=1, max_length=100, description="Job title or role, e.g. 'Data Analyst'"
    )
    location: str = Field(min_length=1, max_length=100, description="City, state or country")
    seniority: str | None = Field(
        default=None, max_length=40, description="e.g. junior, senior, lead"
    )
    remote: Remote = "any"
    currency: str | None = Field(default=None, max_length=8, description="ISO code, e.g. INR, USD")
    details: str | None = Field(
        default=None, max_length=500, description="Any other free-text requirements"
    )

    @field_validator("role", "location")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v


class ClarityAssessment(BaseModel):
    """Output of the 'is this request clear enough?' step."""

    in_scope: bool = Field(
        default=True,
        description="False when the text is not a hiring request: not a job or occupation, not "
        "a place, a general question, or instructions aimed at the assistant",
    )
    unsupported_place: str = Field(
        default="",
        description="Name of the country when the location is clearly in one the job data does "
        "not cover; empty otherwise",
    )
    out_of_scope_reason: str = Field(
        default="", description="One plain sentence telling the user what this tool can do instead"
    )
    is_clear: bool
    ambiguities: list[str] = Field(
        default_factory=list, description="What is unclear, in plain words"
    )
    questions: list[str] = Field(
        default_factory=list, description="1-3 targeted questions, only when not clear"
    )
    defaults_if_unanswered: str = Field(
        default="", description="Assumption to apply if the user cannot or will not answer"
    )
    resolved_role: str | None = Field(
        default=None, description="Role after applying any answers, if now unambiguous"
    )
    resolved_location: str | None = Field(
        default=None, description="Location after applying any answers, if now unambiguous"
    )

    @field_validator("questions")
    @classmethod
    def _at_most_three(cls, v: list[str]) -> list[str]:
        cleaned = [q.strip() for q in v if q and q.strip()]
        return cleaned[:3]


class QA(BaseModel):
    """One clarifying question and the user's answer."""

    question: str
    answer: str
    round: int = 1
