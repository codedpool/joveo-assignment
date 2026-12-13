"""Shared test helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.schemas.posting import PostingExtraction, RawPosting

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


@pytest.fixture
def now() -> datetime:
    return NOW


def make_posting(i: int | str = 1, **overrides) -> RawPosting:
    data = {
        "id": str(i),
        "title": "Data Analyst",
        "company": f"Company {i}",
        "location": "Bangalore, Karnataka",
        "created": NOW - timedelta(days=3),
        "description": "SQL and Excel",
        "country": "in",
    }
    data.update(overrides)
    return RawPosting(**data)


def make_extraction(pid: str | int, skills=(), relevant=True, **kw) -> PostingExtraction:
    return PostingExtraction(id=str(pid), relevant=relevant, skills=list(skills), **kw)
