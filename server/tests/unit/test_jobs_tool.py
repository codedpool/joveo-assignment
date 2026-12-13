from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.core.errors import BudgetExceeded, JobsTimeout
from app.graph.state import AgentState
from app.tools.jobs_tool import make_search_tool
from tests.fakes import FakeJobs, make_postings


async def test_tool_puts_postings_in_state_and_summarises_for_the_model():
    jobs = FakeJobs(make_postings(120), total=2995)
    out = await _arun(
        jobs, {"what": "data analyst", "country": "in", "where": "Bangalore", "pages": 3}
    )
    assert len(out["raw_postings"]) == 120
    assert out["market_total"] == 2995
    assert [e.fetched for e in out["search_log"]] == [50, 50, 20]
    summary = out["messages"][-1].content
    assert "Page 1: 50 postings" in summary and "total matches 2995" in summary
    assert len(jobs.calls) == 3  # stops after the short page


async def test_tool_stops_at_a_short_first_page():
    jobs = FakeJobs(make_postings(7))
    out = await _arun(jobs, {"what": "chef", "country": "us", "pages": 3})
    assert len(jobs.calls) == 1 and len(out["raw_postings"]) == 7


async def test_budget_exhaustion_is_reported_not_raised():
    jobs = FakeJobs(error=BudgetExceeded("Per-run call limit reached (4 calls for this run)"))
    out = await _arun(jobs, {"what": "chef", "country": "us"})
    assert out["raw_postings"] == []
    assert "STOP" in out["messages"][-1].content
    assert any("Per-run" in w for w in out["warnings"])
    assert out["search_log"][0].error


async def test_api_failure_becomes_warning_and_message():
    jobs = FakeJobs(error=JobsTimeout("Jobs API timed out after 20s"))
    out = await _arun(jobs, {"what": "chef", "country": "us"})
    assert "failed" in out["messages"][-1].content
    assert any("timed out" in w for w in out["warnings"])


async def test_invalid_country_is_explained_to_the_model():
    jobs = FakeJobs(make_postings(3))
    out = await _arun(jobs, {"what": "chef", "country": "zz"})
    assert "Invalid search arguments" in out["messages"][-1].content
    assert jobs.calls == []


async def _arun(provider, args):
    tool = make_search_tool(provider)
    graph = StateGraph(AgentState)
    graph.add_node("tools", ToolNode([tool]))
    graph.add_edge(START, "tools")
    graph.add_edge("tools", END)
    app = graph.compile()
    call = {"name": "search_jobs", "args": args, "id": "call-1", "type": "tool_call"}
    out = await app.ainvoke(
        {"messages": [AIMessage(content="", tool_calls=[call])]},
        config={"configurable": {"thread_id": "t1"}},
    )
    out.setdefault("raw_postings", [])
    return out


async def test_title_only_is_on_by_default_and_can_be_turned_off():
    jobs = FakeJobs(make_postings(3))
    await _arun(jobs, {"what": "chef", "country": "us"})
    await _arun(jobs, {"what": "chef", "country": "us", "title_only": False})
    assert [c.title_only for c in jobs.calls] == [True, False]
