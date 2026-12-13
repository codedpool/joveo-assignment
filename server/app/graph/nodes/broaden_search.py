"""Widen the search plan (at most twice) and send the fetch loop back out."""

from __future__ import annotations

from app.graph.deps import Deps
from app.graph.nodes.fetch_agent import close_dangling_tool_calls
from app.graph.state import AgentState
from app.prompts.fetch import rerun_message
from app.prompts.plan import build_broaden_messages
from app.schemas.plan import SearchPlan
from app.services.structured import StructuredOutputError, ainvoke_structured


def deterministic_broaden(plan: SearchPlan, attempt: int) -> SearchPlan:
    """Fallback if the model cannot propose a broader plan: just widen window, then location."""
    days = 90 if attempt == 1 else 180
    return plan.model_copy(
        update={
            "max_days_old": max(plan.max_days_old, days),
            "location": "" if attempt >= 2 else plan.location,
            "notes": f"Broadened automatically (attempt {attempt})",
        }
    )


def make_broaden_search(deps: Deps):
    async def broaden_search(state: AgentState) -> dict:
        plan = state["plan"]
        attempt = state.get("retries", 0) + 1
        n_found = len(state.get("postings", []))
        update: dict = {}
        try:
            broader, notes = await ainvoke_structured(
                SearchPlan,
                build_broaden_messages(state["request"], plan, attempt, n_found),
                deps.llms.fast(),
                deps.llms.fallback(),
                label="broaden plan",
            )
            if notes:
                update["warnings"] = notes
            broader = broader.model_copy(update={"country": plan.country})  # never change market
        except StructuredOutputError:
            broader = deterministic_broaden(plan, attempt)
            update["warnings"] = [f"Broadening plan fell back to a rule (attempt {attempt})."]

        messages = [
            *close_dangling_tool_calls(list(state.get("messages") or [])),
            rerun_message(broader, n_found),
        ]
        update.update(
            {
                "plan": broader,
                "retries": attempt,
                "messages": messages,
                "assumptions": [
                    f"Too few postings ({n_found}); broadened the search (attempt {attempt}): "
                    f"{broader.notes or 'wider titles/dates/location'}."
                ],
            }
        )
        return update

    return broaden_search
