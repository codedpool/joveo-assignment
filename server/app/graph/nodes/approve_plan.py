"""Human-in-the-loop pause #2: the user approves, edits or rejects the search plan."""

from __future__ import annotations

from typing import Any

from langgraph.types import interrupt
from pydantic import ValidationError

from app.graph.deps import Deps
from app.graph.state import AgentState
from app.schemas.plan import PlanDecision


def parse_decision(raw: Any) -> PlanDecision:
    """Be forgiving: 'approve', {'action': ...}, or an already-built PlanDecision."""
    if isinstance(raw, PlanDecision):
        return raw
    if isinstance(raw, str):
        return PlanDecision.model_validate({"action": raw.strip().lower()})
    return PlanDecision.model_validate(raw)


def make_approve_plan(deps: Deps):
    async def approve_plan(state: AgentState) -> dict:
        plan = state["plan"]
        if deps.settings.auto_approve_plan:
            return {"plan_decision": PlanDecision(action="approve")}
        raw = interrupt(
            {
                "type": "approve_plan",
                "round": state.get("plan_rounds", 1),
                "plan": plan.model_dump(),
            }
        )
        try:
            decision = parse_decision(raw)
        except (ValidationError, ValueError):
            return {
                "plan_decision": PlanDecision(action="approve"),
                "warnings": ["The plan response was not understood; the drafted plan was used."],
            }
        update: dict = {"plan_decision": decision}
        if decision.action == "edit" and decision.plan is not None:
            update["plan"] = decision.plan
            update["assumptions"] = ["The user edited the search plan before it ran."]
        return update

    return approve_plan
