"""Adzuna adapter: cache first, budget-checked network call, retries, tolerant parsing."""

from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime
from typing import Any

import httpx

from app.core.errors import (
    CacheMiss,
    JobsBadResponse,
    JobsRateLimited,
    JobsTimeout,
)
from app.schemas.posting import RawPosting
from app.services.jobs.base import SearchParams, SearchResult
from app.services.jobs.budget import CallBudget
from app.services.jobs.cache import ResponseCache

log = logging.getLogger(__name__)

BASE_URL = "https://api.adzuna.com/v1/api/jobs"
RETRYABLE_STATUS = {500, 502, 503, 504}


def _to_float(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def _to_dt(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_posting(item: dict[str, Any], country: str, query: str) -> RawPosting | None:
    """Convert one Adzuna result to a `RawPosting`; None if it is unusable."""
    pid, title = item.get("id"), (item.get("title") or "").strip()
    if pid is None or not title:
        return None
    company = (item.get("company") or {}).get("display_name")
    location = (item.get("location") or {}).get("display_name")
    category = (item.get("category") or {}).get("label")
    return RawPosting(
        id=str(pid),
        title=title,
        company=company.strip() if isinstance(company, str) and company.strip() else None,
        location=location,
        created=_to_dt(item.get("created")),
        description=item.get("description") or "",
        salary_min=_to_float(item.get("salary_min")),
        salary_max=_to_float(item.get("salary_max")),
        salary_is_predicted=str(item.get("salary_is_predicted", "0")) == "1",
        url=item.get("redirect_url"),
        category=category,
        country=country,
        query=query,
    )


def parse_response(body: dict[str, Any], params: SearchParams) -> SearchResult:
    results = body.get("results")
    if not isinstance(results, list):
        raise JobsBadResponse("Adzuna response has no 'results' list")
    postings: list[RawPosting] = []
    skipped = 0
    for item in results:
        posting = (
            parse_posting(item, params.country, params.what) if isinstance(item, dict) else None
        )
        if posting is None:
            skipped += 1
        else:
            postings.append(posting)
    count = body.get("count")
    return SearchResult(
        postings=postings,
        total_count=int(count) if isinstance(count, int | float) else None,
        page=params.page,
        skipped=skipped,
    )


class AdzunaClient:
    """Implements `JobsProvider`. `mode` controls whether the network may be used at all."""

    def __init__(
        self,
        app_id: str,
        app_key: str,
        cache: ResponseCache,
        budget: CallBudget,
        mode: str = "cache_only",
        timeout_s: float = 20.0,
        max_attempts: int = 2,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._app_id = app_id
        self._app_key = app_key
        self._cache = cache
        self._budget = budget
        self._mode = mode
        self._timeout = timeout_s
        self._max_attempts = max(1, max_attempts)
        self._client = client

    async def search(self, params: SearchParams, run_id: str = "") -> SearchResult:
        cached = self._cache.get(params)
        if cached is not None:
            result = parse_response(cached, params)
            return result.model_copy(update={"from_cache": True})
        if self._mode != "live":
            raise CacheMiss(
                "This search was never recorded and live calls are disabled (JOBS_MODE=cache_only)"
            )
        if not (self._app_id and self._app_key):
            raise JobsBadResponse("Adzuna credentials are not configured")
        body = await self._fetch(params, run_id)
        result = parse_response(body, params)  # validate before caching
        self._cache.put(params, body)
        return result

    async def _fetch(self, params: SearchParams, run_id: str) -> dict[str, Any]:
        url = f"{BASE_URL}/{params.country}/search/{params.page}"
        query: dict[str, Any] = {
            "app_id": self._app_id,
            "app_key": self._app_key,
            "results_per_page": params.results_per_page,
            "what": params.what,
            "max_days_old": params.max_days_old,
            "sort_by": "date",
            "content-type": "application/json",
        }
        if params.where:
            query["where"] = params.where
        if params.title_only:
            query["title_only"] = params.what
            del query["what"]

        last_error: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            self._budget.consume(run_id)  # every request actually sent counts
            try:
                response = await self._get(url, query)
            except httpx.TimeoutException as e:
                last_error = JobsTimeout(f"Jobs API timed out after {self._timeout:.0f}s")
                log.warning("adzuna timeout (attempt %d): %s", attempt, e)
            except httpx.HTTPError as e:
                last_error = JobsBadResponse(f"Network error talking to the jobs API: {e}")
                log.warning("adzuna network error (attempt %d): %s", attempt, e)
            else:
                if response.status_code == 200:
                    try:
                        body = response.json()
                    except ValueError as e:
                        raise JobsBadResponse("Jobs API returned invalid JSON") from e
                    if not isinstance(body, dict):
                        raise JobsBadResponse("Jobs API returned an unexpected payload")
                    return body
                if response.status_code == 429:
                    last_error = JobsRateLimited("Jobs API rate limit hit (HTTP 429)")
                elif response.status_code in RETRYABLE_STATUS:
                    last_error = JobsBadResponse(f"Jobs API error (HTTP {response.status_code})")
                elif response.status_code in (401, 403):
                    raise JobsBadResponse("Jobs API rejected the credentials")
                else:
                    raise JobsBadResponse(f"Jobs API returned HTTP {response.status_code}")
            if attempt < self._max_attempts:
                await asyncio.sleep(0.5 * 2 ** (attempt - 1) + random.uniform(0, 0.25))
        assert last_error is not None
        raise last_error

    async def _get(self, url: str, query: dict[str, Any]) -> httpx.Response:
        if self._client is not None:
            return await self._client.get(url, params=query, timeout=self._timeout)
        async with httpx.AsyncClient() as client:
            return await client.get(url, params=query, timeout=self._timeout)
