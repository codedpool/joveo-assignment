"""Builds the real application runtime: settings, spend tracker, jobs client, graph."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langgraph.store.base import BaseStore
from langgraph.store.memory import InMemoryStore

from app.core.config import Settings, get_settings
from app.graph.builder import build_graph
from app.graph.checkpoint import make_checkpointer
from app.graph.deps import Deps
from app.services.brief_store import BriefStore
from app.services.extraction_cache import ExtractionCache
from app.services.jobs.adzuna import AdzunaClient
from app.services.jobs.budget import CallBudget
from app.services.jobs.cache import ResponseCache
from app.services.llm import LLMFactory
from app.services.spend import SpendTracker
from app.tools.jobs_tool import make_search_tool


@dataclass
class Runtime:
    settings: Settings
    graph: Any  # compiled LangGraph
    spend: SpendTracker
    budget: CallBudget
    store: BaseStore
    briefs: BriefStore | None = None


def build_runtime(settings: Settings | None = None) -> Runtime:
    s = settings or get_settings()
    spend = SpendTracker(
        s.cache_dir / "llm_spend.json", s.llm_hard_cap_usd, s.llm_spend_already_used_usd
    )
    budget = CallBudget(
        s.cache_dir / "adzuna_budget.json",
        hard_cap=s.adzuna_hard_cap,
        max_per_run=s.max_calls_per_run,
        already_used=s.adzuna_calls_already_used,
    )
    jobs = AdzunaClient(
        s.adzuna_app_id,
        s.adzuna_app_key,
        ResponseCache(s.cache_dir / "adzuna"),
        budget,
        mode=s.jobs_mode,
        timeout_s=s.jobs_timeout_s,
    )
    deps = Deps(
        settings=s,
        llms=LLMFactory(s, spend),
        search_tool=make_search_tool(jobs, results_per_page=s.results_per_page),
        store=InMemoryStore(),
        extraction_cache=ExtractionCache(s.cache_dir / "extractions"),
    )
    return Runtime(
        settings=s,
        graph=build_graph(deps, checkpointer=make_checkpointer()),
        spend=spend,
        budget=budget,
        store=deps.store,
        briefs=BriefStore(s.cache_dir / "briefs"),
    )
