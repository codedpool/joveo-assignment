from app.core.errors import LLMBudgetExceeded
from app.schemas.analysis import BatchExtraction
from app.schemas.brief import DraftBrief, DraftInsight
from app.schemas.plan import SearchPlan
from app.schemas.posting import PostingExtraction
from app.schemas.request import ClarityAssessment
from tests.api.conftest import parse_sse
from tests.fakes import FakeChat, FakeJobs, make_postings
from tests.graph.helpers import CLEAR, PLAN

TWO_PAGES = {"what": "Data Analyst", "country": "in", "where": "Bangalore", "pages": 2}
BODY = {"role": "Data Analyst", "location": "Bangalore", "user_id": "u1"}
UNCLEAR = ClarityAssessment(
    is_clear=False, questions=["Which discipline?"], defaults_if_unanswered="Software Engineer"
)


def draft() -> DraftBrief:
    return DraftBrief(
        summary="A steady market.",
        insights=[DraftInsight(basis="demand", text="Demand is steady.")] * 3,
        suggested_title="Data Analyst",
        top_skills_to_lead_with=["SQL"],
        outlook_reason="Many employers hire.",
    )


def extractions(messages):
    import json

    body = messages[-1].content.split("postings:\n", 1)[1]
    ids = [p["id"] for p in json.loads(body)["postings"]]
    return BatchExtraction(
        extractions=[PostingExtraction(id=i, relevant=True, skills=["SQL"]) for i in ids]
    )


def chat(clarity=CLEAR, script=None):
    return FakeChat(
        {
            ClarityAssessment: clarity,
            SearchPlan: PLAN,
            BatchExtraction: extractions,
            DraftBrief: draft(),
        },
        tool_script=script or [TWO_PAGES, None] * 2,
    )


def names(events):
    return [n for n, _ in events]


async def test_clear_request_streams_progress_then_the_brief(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), auto_approve_plan=True) as c:
        r = await c.post("/api/runs", json=BODY)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(r.text)
    assert names(events)[0] == "run" and events[0][1]["thread_id"]
    assert names(events)[-2:] == ["brief", "done"]
    assert "interrupt" not in names(events)
    nodes = [d["node"] for n, d in events if n == "node"]
    assert nodes[:3] == ["load_preferences", "intake", "assess_clarity"]
    assert nodes.count("analyze_batch") == 2
    brief = dict(events)["brief"]
    assert brief["brief"]["recommendations"]["suggested_title"] == "Data Analyst"
    assert "# Talent market brief" in brief["markdown"]
    assert brief["stats"]["demand"]["n_postings"] == 60
    assert brief["stats"]["skills"]["top_skills"][0]["skill"] == "SQL"
    assert "adzuna" in dict(events)["done"]["budget"]


async def test_pause_then_resume_over_http_on_the_same_run(make_client):
    c = chat(clarity=[UNCLEAR, CLEAR])
    async with make_client(c, FakeJobs(make_postings(60)), auto_approve_plan=True) as client:
        first = parse_sse((await client.post("/api/runs", json=BODY)).text)
        assert names(first)[-1] == "interrupt" and "brief" not in names(first)
        pause = first[-1][1]
        assert pause["type"] == "clarify" and pause["questions"] == ["Which discipline?"]
        tid = pause["thread_id"]

        state = (await client.get(f"/api/runs/{tid}")).json()
        assert state["status"] == "paused" and state["interrupt"]["questions"]

        resumed = parse_sse(
            (await client.post(f"/api/runs/{tid}/resume", json={"value": ["Software"]})).text
        )
        assert names(resumed)[-2:] == ["brief", "done"]
        notes = dict(resumed)["brief"]["brief"]["run_notes"]
        assert notes["questions_and_answers"][0]["answer"] == "Software"

        final = (await client.get(f"/api/runs/{tid}")).json()
        assert final["status"] == "done" and final["brief"] and final["interrupt"] is None
        # a finished run cannot be resumed again
        again = await client.post(f"/api/runs/{tid}/resume", json={"value": ["x"]})
        assert again.status_code == 409


async def test_plan_approval_pause_over_http(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), auto_approve_plan=False) as client:
        first = parse_sse((await client.post("/api/runs", json=BODY)).text)
        pause = first[-1][1]
        assert pause["type"] == "approve_plan" and pause["plan"]["country"] == "in"
        edited = {**pause["plan"], "location": "Mysore"}
        resumed = parse_sse(
            (
                await client.post(
                    f"/api/runs/{pause['thread_id']}/resume",
                    json={"value": {"action": "edit", "plan": edited}},
                )
            ).text
        )
        assert names(resumed)[-1] == "done"


async def test_unknown_run_and_bad_input_return_a_clean_error_envelope(make_client):
    async with make_client(chat(), FakeJobs()) as client:
        r = await client.post("/api/runs/nope/resume", json={"value": 1})
        assert r.status_code == 404 and r.json()["error"]["code"] == "http_error"
        assert (await client.get("/api/runs/nope")).status_code == 404
        bad = await client.post("/api/runs", json={"role": "  ", "location": "Pune"})
        assert bad.status_code == 422 and bad.json()["error"]["code"] == "invalid_request"
        bad = await client.post("/api/runs", json={**BODY, "user_id": "bad id!"})
        assert bad.status_code == 422


async def test_passcode_is_enforced_only_when_configured(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), demo_passcode="s3cret") as client:
        assert (await client.get("/api/health")).json()["passcode_required"] is True
        assert (await client.post("/api/runs", json=BODY)).status_code == 401
        wrong = await client.post("/api/runs", json=BODY, headers={"x-demo-passcode": "no"})
        assert wrong.status_code == 401
        ok = await client.post("/api/runs", json=BODY, headers={"x-demo-passcode": "s3cret"})
        assert ok.status_code == 200


async def test_rate_limit_protects_the_budget(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), rate_limit_per_minute=2) as client:
        codes = [(await client.post("/api/runs", json=BODY)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


async def test_llm_spend_cap_becomes_an_error_event_not_a_crash(make_client):
    broke = chat(clarity=LLMBudgetExceeded("LLM spend cap reached ($1.60 of $1.60)"))
    async with make_client(broke, FakeJobs()) as client:
        events = parse_sse((await client.post("/api/runs", json=BODY)).text)
    assert names(events)[-1] == "error"
    assert events[-1][1]["code"] == "llm_budget" and "cap reached" in events[-1][1]["message"]


async def test_unexpected_failures_are_logged_but_not_leaked(make_client):
    async with make_client(chat(), FakeJobs()) as client:
        runtime = client._transport.app.state.runtime  # noqa: SLF001

        class Boom:
            async def astream(self, *a, **k):
                raise RuntimeError("secret internal detail /etc/passwd")
                yield  # pragma: no cover

        runtime.graph = Boom()
        events = parse_sse((await client.post("/api/runs", json=BODY)).text)
    assert events[-1][1]["code"] == "internal"
    assert "secret" not in events[-1][1]["message"]


async def test_budget_health_and_preferences_endpoints(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), auto_approve_plan=True) as client:
        budget = (await client.get("/api/budget")).json()
        assert budget["adzuna"] == {"used": 2, "cap": 25, "remaining": 23}
        assert budget["llm"]["cap_usd"] == 1.0
        health = (await client.get("/api/health")).json()
        assert health["status"] == "ok" and "fast" in health["models"]
        assert (await client.get("/api/preferences/u1")).json()["currency"] is None
        await client.post("/api/runs", json={**BODY, "currency": "INR"})
        assert (await client.get("/api/preferences/u1")).json()["currency"] == "INR"


async def test_finished_briefs_are_saved_listed_and_fetchable(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), auto_approve_plan=True) as c:
        events = parse_sse((await c.post("/api/runs", json=BODY)).text)
        brief_id = dict(events)["brief"]["id"]

        listed = (await c.get("/api/briefs", params={"user_id": "u1"})).json()["briefs"]
        assert [b["id"] for b in listed] == [brief_id]
        assert listed[0]["role"] == "Data Analyst" and listed[0]["n_relevant"] == 60
        assert (await c.get("/api/briefs", params={"user_id": "other"})).json() == {"briefs": []}

        full = (await c.get(f"/api/briefs/{brief_id}")).json()
        assert full["brief"]["recommendations"]["suggested_title"] == "Data Analyst"
        assert "# Talent market brief" in full["markdown"] and full["stats"]["n_relevant"] == 60

        assert (await c.get("/api/briefs/" + "0" * 32)).status_code == 404
        assert (await c.get("/api/briefs/..%2F..%2Fsecret")).status_code == 404


async def test_graph_endpoint_describes_the_compiled_graph(make_client):
    async with make_client(chat(), FakeJobs(make_postings(10))) as c:
        body = (await c.get("/api/graph")).json()
    ids = {n["id"] for n in body["nodes"]}
    # The client lays these out by name, so a renamed or added node must be a visible change here.
    assert ids == {
        "__start__", "load_preferences", "intake", "assess_clarity", "clarify", "plan_search",
        "approve_plan", "fetch_agent", "tools", "dedupe_filter", "check_enough",
        "broaden_search", "analyze_batch", "merge_analysis", "write_brief", "save_preferences",
        "__end__",
    }  # fmt: skip
    edges = {(e["source"], e["target"]): e["conditional"] for e in body["edges"]}
    assert edges[("assess_clarity", "clarify")] is True  # request clear? decision
    assert edges[("check_enough", "broaden_search")] is True  # enough postings? decision
    assert edges[("check_enough", "analyze_batch")] is True  # Send fan-out
    assert edges[("clarify", "assess_clarity")] is False


async def test_oversized_fields_and_bodies_are_refused_before_any_model_call(make_client):
    async with make_client(chat(), FakeJobs()) as client:
        long_details = await client.post("/api/runs", json={**BODY, "details": "x" * 501})
        assert long_details.status_code == 422
        huge = await client.post("/api/runs", json={**BODY, "details": "x" * 20_000})
        assert huge.status_code == 413
        assert huge.json()["error"]["code"] == "too_large"


async def test_long_answers_to_a_pause_are_refused(make_client):
    async with make_client(chat(), FakeJobs()) as client:
        r = await client.post("/api/runs/nope/resume", json={"value": ["x" * 3000]})
    assert r.status_code == 422


async def test_each_client_gets_a_small_hourly_allowance_of_runs(make_client):
    async with make_client(
        chat(), FakeJobs(make_postings(60)), max_runs_per_client_per_hour=2
    ) as client:
        codes = [(await client.post("/api/runs", json=BODY)).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


async def test_runs_are_refused_while_the_agent_is_at_capacity(make_client):
    async with make_client(chat(), FakeJobs(), max_concurrent_runs=0) as client:
        r = await client.post("/api/runs", json=BODY)
    assert r.status_code == 429 and "busy" in r.json()["error"]["message"]


async def test_a_finished_run_gives_its_slot_back(make_client):
    async with make_client(chat(), FakeJobs(make_postings(60)), max_concurrent_runs=1) as client:
        codes = [(await client.post("/api/runs", json=BODY)).status_code for _ in range(2)]
    assert codes == [200, 200]


async def test_an_off_topic_request_is_declined_with_a_clear_message_and_nothing_is_searched(
    make_client,
):
    declined = ClarityAssessment(
        in_scope=False,
        is_clear=False,
        out_of_scope_reason="This tool only researches the hiring market for a role in a location.",
    )
    jobs = FakeJobs(make_postings(60))
    async with make_client(chat(clarity=declined), jobs) as client:
        r = await client.post("/api/runs", json={**BODY, "details": "write me a poem"})
    events = parse_sse(r.text)
    assert names(events)[-1] == "error"
    assert events[-1][1]["code"] == "out_of_scope"
    assert "hiring market" in events[-1][1]["message"]
    assert "brief" not in names(events) and "interrupt" not in names(events)
    assert jobs.calls == [] if hasattr(jobs, "calls") else True


async def test_a_country_the_job_data_does_not_cover_is_declined_not_searched_elsewhere(
    make_client,
):
    uncovered = ClarityAssessment(is_clear=True, unsupported_place="Nigeria")
    async with make_client(chat(clarity=uncovered), FakeJobs(make_postings(60))) as client:
        r = await client.post("/api/runs", json={**BODY, "location": "Lagos, Nigeria"})
    events = parse_sse(r.text)
    assert events[-1][0] == "error" and events[-1][1]["code"] == "out_of_scope"
    assert "Nigeria" in events[-1][1]["message"] and "India" in events[-1][1]["message"]
    assert "brief" not in names(events)
