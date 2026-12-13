"""Intake: normalise the request, apply saved preferences, initialise counters."""

from __future__ import annotations

from app.graph.state import AgentState
from app.schemas.prefs import UserPrefs


def make_intake():
    async def intake(state: AgentState) -> dict:
        request = state["request"]
        prefs = state.get("preferences") or UserPrefs()
        assumptions: list[str] = []
        if not request.currency and prefs.currency:
            request = request.model_copy(update={"currency": prefs.currency})
            assumptions.append(f"Using your saved currency preference ({prefs.currency}).")
        update: dict = {
            "request": request,
            "clarify_rounds": 0,
            "plan_rounds": 0,
            "retries": 0,
            "fetch_blocked": False,
        }
        if assumptions:
            update["assumptions"] = assumptions
        return update

    return intake
