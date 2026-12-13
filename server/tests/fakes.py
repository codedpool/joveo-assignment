"""Test doubles: a scripted jobs provider (no network, no Adzuna calls)."""

from __future__ import annotations

from collections.abc import Callable

from app.core.errors import AgentError
from app.schemas.posting import RawPosting
from app.services.jobs.base import SearchParams, SearchResult
from tests.conftest import make_posting


def make_postings(n: int, start: int = 0, **overrides) -> list[RawPosting]:
    return [make_posting(start + i, **overrides) for i in range(n)]


class FakeJobs:
    """Implements `JobsProvider`. `script` maps SearchParams -> postings, or raises."""

    def __init__(
        self,
        script: Callable[[SearchParams], list[RawPosting]] | list[RawPosting] | None = None,
        total: int | None = None,
        error: AgentError | None = None,
    ) -> None:
        self._script = script or []
        self._total = total
        self._error = error
        self.calls: list[SearchParams] = []

    async def search(self, params: SearchParams, run_id: str = "") -> SearchResult:
        self.calls.append(params)
        if self._error is not None:
            raise self._error
        if callable(self._script):
            postings = self._script(params)
        else:
            start = (params.page - 1) * params.results_per_page
            postings = self._script[start : start + params.results_per_page]
        total = self._total if self._total is not None else len(postings)
        return SearchResult(postings=postings, total_count=total, page=params.page)
