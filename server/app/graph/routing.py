"""Routing decisions for the conditional edges. Pure functions of state, easy to unit test."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Send

from app.core.config import Settings
from app.graph.state import AgentState
from app.services.batching import make_batches


def route_after_clarity(state: AgentState) -> Literal["clarify", "plan_search"]:
    """Request clear? No -> pause and ask. Yes -> plan."""
    return "plan_search" if state["clarity"].is_clear else "clarify"


def make_route_after_plan_decision(
    settings: Settings,
) -> Callable[[AgentState], Literal["plan_search", "fetch_agent"]]:
    def route(state: AgentState) -> Literal["plan_search", "fetch_agent"]:
        decision = state.get("plan_decision")
        rejected = decision is not None and decision.action == "reject"
        if rejected and state.get("plan_rounds", 1) < settings.max_plan_rounds:
            return "plan_search"
        return "fetch_agent"

    return route


def make_route_after_fetch_agent(
    settings: Settings,
) -> Callable[[AgentState], Literal["tools", "dedupe_filter"]]:
    def route(state: AgentState) -> Literal["tools", "dedupe_filter"]:
        messages = state.get("messages") or []
        last = messages[-1] if messages else None
        wants_tools = isinstance(last, AIMessage) and bool(last.tool_calls)
        rounds = sum(isinstance(m, ToolMessage) for m in messages)
        if wants_tools and not state.get("fetch_blocked") and rounds < settings.max_tool_rounds:
            return "tools"
        return "dedupe_filter"

    return route


def coverage_decision(state: AgentState, settings: Settings) -> Literal["broaden", "analyse"]:
    """Enough postings? No -> broaden and fetch again (max twice). Otherwise analyse."""
    if len(state.get("postings", [])) >= settings.min_relevant_postings:
        return "analyse"
    if state.get("fetch_blocked"):
        return "analyse"  # broadening needs API calls we no longer have
    if state.get("retries", 0) >= settings.max_broaden_retries:
        return "analyse"
    return "broaden"


def make_route_after_check(settings: Settings) -> Callable[[AgentState], str | list[Send]]:
    """Too few postings -> broaden. Otherwise fan out one parallel worker per batch."""

    def route(state: AgentState) -> str | list[Send]:
        if coverage_decision(state, settings) == "broaden":
            return "broaden_search"
        batches = make_batches(state.get("postings", []), settings.batch_size)
        if not batches:
            return "merge_analysis"  # nothing to analyse; the brief will say so
        role, titles = state["request"].role, state["plan"].title_variants
        return [
            Send(
                "analyze_batch",
                {"postings": batch, "batch_index": i, "role": role, "titles": titles},
            )
            for i, batch in enumerate(batches)
        ]

    return route
