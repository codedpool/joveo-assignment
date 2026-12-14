"""Request and response bodies for the HTTP API."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.request import HiringRequest

MAX_ANSWER_CHARS = 2000


class RunRequest(HiringRequest):
    """Start a run. Same fields as the hiring request, plus who is asking."""

    user_id: str = Field(default="anonymous", max_length=64, pattern=r"^[\w.-]+$")


class ResumeRequest(BaseModel):
    """The user's answer to a pause: answers for 'clarify', a decision for 'approve_plan'."""

    value: Any

    @field_validator("value")
    @classmethod
    def _small_enough(cls, v: Any) -> Any:
        if v is None:  # LangGraph cannot resume from nothing; say so instead of crashing
            raise ValueError("an answer is required")
        if len(json.dumps(v, default=str)) > MAX_ANSWER_CHARS:
            raise ValueError("answer is too long")
        return v


class ErrorBody(BaseModel):
    code: str
    message: str
