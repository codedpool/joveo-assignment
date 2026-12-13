import json
from pathlib import Path

import httpx
import pytest
import respx

from app.core.errors import (
    BudgetExceeded,
    CacheMiss,
    JobsBadResponse,
    JobsRateLimited,
    JobsTimeout,
)
from app.services.jobs.adzuna import AdzunaClient, parse_response
from app.services.jobs.base import SearchParams
from app.services.jobs.budget import CallBudget
from app.services.jobs.cache import ResponseCache

SAMPLE = json.loads((Path(__file__).parents[1] / "fixtures" / "adzuna_sample.json").read_text())
URL = "https://api.adzuna.com/v1/api/jobs/in/search/1"
PARAMS = SearchParams(country="in", what="data analyst", where="Bangalore")


def make_client(tmp_path, mode="live", cap=25, per_run=4, attempts=2):
    budget = CallBudget(tmp_path / "budget.json", cap, per_run, already_used=0)
    client = AdzunaClient(
        "id", "key", ResponseCache(tmp_path / "cache"), budget, mode=mode, max_attempts=attempts
    )
    return client, budget


def test_parse_skips_malformed_and_marks_predicted():
    result = parse_response(SAMPLE, PARAMS)
    assert [p.id for p in result.postings] == ["1001", "1002", "1003"]
    assert result.skipped == 3
    assert result.total_count == 2995
    by_id = {p.id: p for p in result.postings}
    assert by_id["1001"].salary_is_predicted is False
    assert by_id["1002"].salary_is_predicted is True
    assert by_id["1003"].salary_min is None


def test_parse_rejects_body_without_results():
    with pytest.raises(JobsBadResponse):
        parse_response({"oops": 1}, PARAMS)


@respx.mock
async def test_live_call_is_cached_and_second_call_is_free(tmp_path):
    route = respx.get(URL).mock(return_value=httpx.Response(200, json=SAMPLE))
    client, budget = make_client(tmp_path)
    first = await client.search(PARAMS, run_id="r1")
    second = await client.search(PARAMS, run_id="r1")
    assert route.call_count == 1
    assert budget.used == 1
    assert first.from_cache is False and second.from_cache is True
    assert len(second.postings) == 3


async def test_cache_only_mode_never_uses_network(tmp_path):
    client, budget = make_client(tmp_path, mode="cache_only")
    with pytest.raises(CacheMiss):
        await client.search(PARAMS)
    assert budget.used == 0


@respx.mock
async def test_retries_then_succeeds_and_counts_each_request(tmp_path, monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    respx.get(URL).mock(side_effect=[httpx.Response(503), httpx.Response(200, json=SAMPLE)])
    client, budget = make_client(tmp_path)
    result = await client.search(PARAMS, run_id="r1")
    assert len(result.postings) == 3
    assert budget.used == 2


@respx.mock
async def test_rate_limit_raises_typed_error(tmp_path, monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    respx.get(URL).mock(return_value=httpx.Response(429))
    client, _ = make_client(tmp_path)
    with pytest.raises(JobsRateLimited):
        await client.search(PARAMS)


@respx.mock
async def test_timeout_raises_typed_error(tmp_path, monkeypatch):
    monkeypatch.setattr("asyncio.sleep", _no_sleep)
    respx.get(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    client, _ = make_client(tmp_path)
    with pytest.raises(JobsTimeout):
        await client.search(PARAMS)


@respx.mock
async def test_invalid_json_and_bad_credentials(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, text="<html>nope</html>"))
    client, _ = make_client(tmp_path)
    with pytest.raises(JobsBadResponse):
        await client.search(PARAMS)
    respx.get(URL).mock(return_value=httpx.Response(401))
    other = SearchParams(country="in", what="chef")
    client2, _ = make_client(tmp_path / "b")
    with pytest.raises(JobsBadResponse, match="credentials"):
        await client2.search(other)


@respx.mock
async def test_per_run_and_lifetime_caps(tmp_path):
    respx.get(URL).mock(return_value=httpx.Response(200, json=SAMPLE))
    client, budget = make_client(tmp_path, per_run=1)
    await client.search(PARAMS, run_id="r1")
    other = SearchParams(country="in", what="analyst", where="Pune")
    with pytest.raises(BudgetExceeded, match="Per-run"):
        await client.search(other, run_id="r1")
    # a different run may still proceed
    await client.search(other, run_id="r2")
    assert budget.used == 2

    tiny, _ = make_client(tmp_path / "t", cap=0)
    with pytest.raises(BudgetExceeded, match="exhausted"):
        await tiny.search(PARAMS, run_id="x")


def test_budget_persists_across_instances(tmp_path):
    b1 = CallBudget(tmp_path / "b.json", 25, 4, already_used=2)
    b1.consume("r")
    b2 = CallBudget(tmp_path / "b.json", 25, 4, already_used=2)
    assert b2.used == 3 and b2.remaining == 22


async def _no_sleep(_seconds):
    return None
