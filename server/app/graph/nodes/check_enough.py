"""Record, when we stop short of the target, that the brief rests on limited evidence."""

from __future__ import annotations

from app.core.config import Settings
from app.graph.routing import coverage_decision
from app.graph.state import AgentState


def make_check_enough(settings: Settings):
    async def check_enough(state: AgentState) -> dict:
        n = len(state.get("postings", []))
        if coverage_decision(state, settings) == "broaden":
            return {}
        warnings: list[str] = []
        if n < settings.min_relevant_postings:
            warnings.append(
                f"Only {n} relevant posting(s) were found (target minimum "
                f"{settings.min_relevant_postings}) after {state.get('retries', 0)} "
                "broadening attempt(s); findings rest on limited evidence."
            )
        if state.get("fetch_blocked"):
            warnings.append("The jobs API call budget ran out, so fetching stopped early.")
        return {"warnings": warnings} if warnings else {}

    return check_enough
