"""Request and response bodies for the HTTP API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.schemas.request import HiringRequest


class RunRequest(HiringRequest):
    """Start a run. Same fields as the hiring request, plus who is asking."""

    user_id: str = Field(default="anonymous", max_length=64, pattern=r"^[\w.-]+$")


class ResumeRequest(BaseModel):
    """The user's answer to a pause: answers for 'clarify', a decision for 'approve_plan'."""

    value: Any


class ErrorBody(BaseModel):
    code: str
    message: str
