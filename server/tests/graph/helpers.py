"""Builders shared by the graph tests."""

from __future__ import annotations

from langgraph.store.memory import InMemoryStore

from app.core.config import Settings
from app.graph.builder import build_graph
from app.graph.checkpoint import make_checkpointer
from app.graph.deps import Deps
from app.schemas.plan import SearchPlan
from app.schemas.request import ClarityAssessment, HiringRequest
from app.tools.jobs_tool import make_search_tool
from tests.fakes import FakeChat, FakeJobs, FakeLLMs

CLEAR = ClarityAssessment(is_clear=True)
PLAN = SearchPlan(title_variants=["Data Analyst"], country="in", location="Bangalore")
CALL = {"what": "Data Analyst", "country": "in", "where": "Bangalore", "pages": 1}


def make_app(
    chat: FakeChat,
    jobs: FakeJobs,
    fallback: FakeChat | None = None,
    extraction_cache=None,
    **settings,
):
    cfg = {"auto_approve_plan": True, "min_relevant_postings": 25, **settings}
    deps = Deps(
        settings=Settings(_env_file=None, **cfg),
        llms=FakeLLMs(chat, fallback),
        search_tool=make_search_tool(jobs),
        store=InMemoryStore(),
        extraction_cache=extraction_cache,
    )
    return build_graph(deps, checkpointer=make_checkpointer()), deps


def config(thread: str = "t1") -> dict:
    return {"configurable": {"thread_id": thread}}


def request(role="Data Analyst", location="Bangalore", **kw) -> dict:
    return {"request": HiringRequest(role=role, location=location, **kw), "user_id": "u1"}
