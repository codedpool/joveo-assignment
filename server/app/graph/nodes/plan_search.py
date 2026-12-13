"""Draft the search plan (title variants, country, location, window, target size)."""

from __future__ import annotations

from app.graph.deps import Deps
from app.graph.state import AgentState
from app.prompts.plan import build_plan_messages
from app.schemas.plan import COUNTRY_CURRENCY, SearchPlan
from app.services.structured import ainvoke_structured


def make_plan_search(deps: Deps):
    async def plan_search(state: AgentState) -> dict:
        request = state["request"]
        decision = state.get("plan_decision")
        feedback = decision.feedback if decision and decision.action == "reject" else ""
        plan, notes = await ainvoke_structured(
            SearchPlan,
            build_plan_messages(
                request,
                state.get("qa_log", []),
                state.get("preferences"),
                previous=state.get("plan"),
                feedback=feedback,
            ),
            deps.llms.fast(),
            deps.llms.fallback(),
            label="search plan",
        )
        update: dict = {"plan": plan, "plan_rounds": state.get("plan_rounds", 0) + 1}
        if notes:
            update["warnings"] = notes
        wanted = (request.currency or "").upper()
        local = COUNTRY_CURRENCY[plan.country]
        if wanted and wanted != local:
            update["assumptions"] = [
                f"Pay is reported in {local} (the {plan.country.upper()} job market's currency); "
                f"no conversion to the requested {wanted} was applied."
            ]
        return update

    return plan_search
