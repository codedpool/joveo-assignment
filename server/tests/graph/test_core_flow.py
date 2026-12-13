from langgraph.types import Command

from app.core.errors import BudgetExceeded
from app.graph.routing import coverage_decision
from app.schemas.plan import SearchPlan
from app.schemas.request import ClarityAssessment
from tests.fakes import FakeChat, FakeJobs, make_postings
from tests.graph.helpers import CALL, CLEAR, PLAN, config, make_app, request

TWO_PAGES = {**CALL, "pages": 2}
UNCLEAR = ClarityAssessment(
    is_clear=False,
    ambiguities=["which kind of engineer", "which part of Texas"],
    questions=["Which discipline?", "Which city?"],
    defaults_if_unanswered="Software Engineer, Texas-wide",
)


def interrupt_of(out):
    return out["__interrupt__"][0].value


# ---- clear request ------------------------------------------------------------------------
async def test_clear_request_skips_the_pause_and_fetches():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[TWO_PAGES, None])
    jobs = FakeJobs(make_postings(60), total=2995)
    app, _ = make_app(chat, jobs)
    out = await app.ainvoke(request(), config())
    assert "__interrupt__" not in out
    assert out["plan"] == PLAN
    assert len(out["postings"]) == 60
    assert out["market_total"] == 2995
    assert out["retries"] == 0
    assert len(jobs.calls) == 2
    assert not out.get("qa_log")


# ---- pause #1: clarify, resume on the same thread ----------------------------------------------
async def test_ambiguous_request_pauses_then_resumes_with_answers():
    resolved = ClarityAssessment(
        is_clear=True, resolved_role="Software Engineer", resolved_location="Austin, Texas"
    )
    chat = FakeChat(
        {ClarityAssessment: [UNCLEAR, resolved], SearchPlan: PLAN}, tool_script=[TWO_PAGES, None]
    )
    app, _ = make_app(chat, FakeJobs(make_postings(60)))
    cfg = config("amb")

    paused = await app.ainvoke(request("Engineer", "Texas"), cfg)
    payload = interrupt_of(paused)
    assert payload["type"] == "clarify" and payload["questions"] == UNCLEAR.questions
    snapshot = await app.aget_state(cfg)
    assert snapshot.next == ("clarify",)  # paused exactly at the clarify node

    answers = {"Which discipline?": "Software", "Which city?": "Austin"}
    out = await app.ainvoke(Command(resume=answers), cfg)  # same thread_id
    assert "__interrupt__" not in out
    assert [(q.question, q.answer) for q in out["qa_log"]] == [
        ("Which discipline?", "Software"),
        ("Which city?", "Austin"),
    ]
    assert out["request"].role == "Software Engineer"
    assert out["request"].location == "Austin, Texas"
    # the answers reached the model on the second clarity check
    second_call = chat.structured_inputs["ClarityAssessment"][1]
    assert "Austin" in second_call[-1].content
    assert len(out["postings"]) == 60


async def test_list_and_string_answers_are_accepted():
    chat = FakeChat({ClarityAssessment: [UNCLEAR, CLEAR], SearchPlan: PLAN}, tool_script=[None])
    app, _ = make_app(chat, FakeJobs(make_postings(30)))
    cfg = config("list")
    await app.ainvoke(request("Engineer", "Texas"), cfg)
    out = await app.ainvoke(Command(resume=["Software"]), cfg)  # only one of two answered
    answers = [q.answer for q in out["qa_log"]]
    assert answers == ["Software", "(no answer given)"]


async def test_vague_answers_stop_after_two_rounds_and_proceed_on_an_assumption():
    chat = FakeChat({ClarityAssessment: UNCLEAR, SearchPlan: PLAN}, tool_script=[TWO_PAGES, None])
    app, _ = make_app(chat, FakeJobs(make_postings(60)))
    cfg = config("vague")
    out = await app.ainvoke(request("Engineer", "Texas"), cfg)
    assert interrupt_of(out)["round"] == 1
    out = await app.ainvoke(Command(resume=["any", "whatever"]), cfg)
    assert interrupt_of(out)["round"] == 2
    out = await app.ainvoke(Command(resume=["idk", "idk"]), cfg)
    assert "__interrupt__" not in out  # no third question
    assert out["clarify_rounds"] == 2
    assert any("Software Engineer, Texas-wide" in a for a in out["assumptions"])
    assert len(out["qa_log"]) == 4


async def test_clarity_model_failure_does_not_crash_the_run():
    chat = FakeChat(
        {ClarityAssessment: RuntimeError("model down"), SearchPlan: PLAN}, tool_script=[None]
    )
    app, _ = make_app(chat, FakeJobs(make_postings(30)))
    out = await app.ainvoke(request(), config("down"))
    assert "__interrupt__" not in out
    assert any("Could not check the request" in w for w in out["warnings"])


async def test_clarity_falls_back_to_second_model_when_first_is_malformed():
    primary = FakeChat({ClarityAssessment: ValueError("bad json"), SearchPlan: PLAN}, [None])
    fallback = FakeChat({ClarityAssessment: CLEAR})
    app, _ = make_app(primary, FakeJobs(make_postings(30)), fallback=fallback)
    out = await app.ainvoke(request(), config("fb"))
    assert any("recovered via fallback" in w for w in out["warnings"])


# ---- pause #2: plan approval -------------------------------------------------------------------
async def test_plan_pause_approve_edit_and_reject():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[TWO_PAGES, None] * 3)
    app, _ = make_app(chat, FakeJobs(make_postings(60)), auto_approve_plan=False)

    # approve
    cfg = config("approve")
    out = await app.ainvoke(request(), cfg)
    assert interrupt_of(out)["type"] == "approve_plan"
    assert interrupt_of(out)["plan"]["title_variants"] == ["Data Analyst"]
    out = await app.ainvoke(Command(resume="approve"), cfg)
    assert "__interrupt__" not in out and out["plan"] == PLAN

    # edit
    cfg = config("edit")
    await app.ainvoke(request(), cfg)
    edited = PLAN.model_copy(update={"location": "Mysore"}).model_dump()
    out = await app.ainvoke(Command(resume={"action": "edit", "plan": edited}), cfg)
    assert out["plan"].location == "Mysore"
    assert any("edited the search plan" in a for a in out["assumptions"])

    # reject with feedback -> a new plan is drafted using the feedback, then asked again
    cfg = config("reject")
    await app.ainvoke(request(), cfg)
    out = await app.ainvoke(
        Command(resume={"action": "reject", "feedback": "include BI Analyst"}), cfg
    )
    assert interrupt_of(out)["type"] == "approve_plan" and interrupt_of(out)["round"] == 2
    redraft_input = chat.structured_inputs["SearchPlan"][-1]
    assert "include BI Analyst" in redraft_input[-1].content
    out = await app.ainvoke(Command(resume="approve"), cfg)
    assert "__interrupt__" not in out


async def test_unintelligible_plan_response_falls_back_to_the_drafted_plan():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[None])
    app, _ = make_app(chat, FakeJobs(make_postings(30)), auto_approve_plan=False)
    cfg = config("junk")
    await app.ainvoke(request(), cfg)
    out = await app.ainvoke(Command(resume={"nonsense": True}), cfg)
    assert any("not understood" in w for w in out["warnings"])


# ---- routing: enough postings? -----------------------------------------------------------------
async def test_too_few_postings_broadens_twice_then_continues_and_says_so():
    chat = FakeChat(
        {ClarityAssessment: CLEAR, SearchPlan: PLAN},
        tool_script=[CALL, None, CALL, None, CALL, None],
    )
    jobs = FakeJobs(make_postings(3), total=3)
    app, _ = make_app(chat, jobs)
    out = await app.ainvoke(request(), config("thin"))
    assert out["retries"] == 2
    assert len(jobs.calls) == 3  # initial fetch plus two broadened fetches
    assert len(out["postings"]) == 3
    assert any("Only 3 relevant" in w for w in out["warnings"])
    assert sum("broadened the search" in a for a in out["assumptions"]) == 2


async def test_enough_postings_never_broadens():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[TWO_PAGES, None])
    app, _ = make_app(chat, FakeJobs(make_postings(60)))
    out = await app.ainvoke(request(), config("enough"))
    assert out["retries"] == 0
    assert not any("Only" in w for w in out.get("warnings", []))


async def test_exhausted_api_budget_stops_fetching_and_is_reported():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[CALL, CALL, None])
    jobs = FakeJobs(error=BudgetExceeded("Jobs API call budget exhausted (25/25 used)"))
    app, _ = make_app(chat, jobs)
    out = await app.ainvoke(request(), config("blocked"))
    assert out["fetch_blocked"] is True
    assert out["retries"] == 0  # broadening needs calls we no longer have
    assert any("budget ran out" in w for w in out["warnings"])
    assert len(jobs.calls) == 1  # the loop stopped at the first STOP


async def test_tool_loop_is_capped():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[CALL] * 10)
    jobs = FakeJobs(make_postings(60))
    app, _ = make_app(chat, jobs, max_tool_rounds=2, max_broaden_retries=0)
    out = await app.ainvoke(request(), config("cap"))
    assert len(jobs.calls) == 2
    assert len(out["postings"]) == 50


def test_coverage_decision_rules():
    from app.core.config import Settings

    s = Settings(_env_file=None)
    few = {"postings": make_postings(3), "retries": 0}
    assert coverage_decision(few, s) == "broaden"
    assert coverage_decision({**few, "retries": 2}, s) == "analyse"
    assert coverage_decision({**few, "fetch_blocked": True}, s) == "analyse"
    assert coverage_decision({"postings": make_postings(25)}, s) == "analyse"
