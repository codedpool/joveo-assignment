"""Malformed answers to either pause must end in a clean event, never a crash or a hang."""

import pytest

from tests.api.test_api import BODY, UNCLEAR, chat, names, parse_sse
from tests.fakes import FakeJobs, make_postings
from tests.graph.helpers import CLEAR

CLARIFY_ANSWERS = [
    None,
    123,
    "just a string",
    [],
    ["a", "b", "c", "d", "e"],
    [None],
    {"x": 1},
    [""],
    ["   "],
]
PLAN_ANSWERS = [
    "banana",
    None,
    {},
    {"action": "edit"},
    {"action": "edit", "plan": {"title_variants": [], "country": "us", "location": "x"}},
    {"action": "edit", "plan": {"title_variants": ["A"], "country": "jp", "location": "x"}},
    {"action": "dance"},
    {"action": "reject"},
]


@pytest.mark.parametrize("value", CLARIFY_ANSWERS, ids=repr)
async def test_odd_answers_to_the_clarifying_questions_end_cleanly(make_client, value):
    async with make_client(
        chat(clarity=[UNCLEAR, CLEAR, CLEAR, CLEAR]),
        FakeJobs(make_postings(60)),
        auto_approve_plan=True,
    ) as client:
        first = parse_sse((await client.post("/api/runs", json=BODY)).text)
        tid = first[-1][1]["thread_id"]
        r = await client.post(f"/api/runs/{tid}/resume", json={"value": value})
        assert r.status_code in (200, 422), r.text
        if r.status_code == 200:
            events = parse_sse(r.text)
            last = events[-1]
            assert names(events)[-1] in ("done", "interrupt") or (
                last[0] == "error" and last[1]["code"] != "internal"
            ), events[-3:]


@pytest.mark.parametrize("value", PLAN_ANSWERS, ids=repr)
async def test_odd_answers_to_plan_approval_end_cleanly(make_client, value):
    async with make_client(chat(), FakeJobs(make_postings(60)), auto_approve_plan=False) as client:
        first = parse_sse((await client.post("/api/runs", json=BODY)).text)
        tid = first[-1][1]["thread_id"]
        r = await client.post(f"/api/runs/{tid}/resume", json={"value": value})
        assert r.status_code in (200, 422), r.text
        if r.status_code == 200:
            events = parse_sse(r.text)
            last = events[-1]
            assert names(events)[-1] in ("done", "interrupt") or (
                last[0] == "error" and last[1]["code"] != "internal"
            ), events[-3:]
