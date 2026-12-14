"""Decide whether the request is clear enough to search (an LLM judgement)."""

from __future__ import annotations

from app.core.errors import OutOfScope
from app.graph.deps import Deps
from app.graph.state import AgentState
from app.prompts.clarity import build_messages
from app.schemas.plan import COUNTRY_NAMES
from app.schemas.request import ClarityAssessment
from app.services.structured import StructuredOutputError, ainvoke_structured


def make_assess_clarity(deps: Deps):
    async def assess_clarity(state: AgentState) -> dict:
        request = state["request"]
        qa_log = state.get("qa_log", [])
        rounds = state.get("clarify_rounds", 0)
        update: dict = {}

        try:
            clarity, notes = await ainvoke_structured(
                ClarityAssessment,
                build_messages(request, qa_log),
                deps.llms.fast(),
                deps.llms.fallback(),
                label="clarity check",
            )
        except StructuredOutputError as e:
            # Fail soft: searching with the request as written beats crashing.
            clarity = ClarityAssessment(is_clear=True)
            update["warnings"] = [f"Could not check the request for ambiguity ({e}); proceeding."]
        else:
            if notes:
                update["warnings"] = notes

        if not clarity.in_scope:
            raise OutOfScope(
                clarity.out_of_scope_reason
                or "This tool only researches the hiring market for a role in a location."
            )

        if clarity.unsupported_place:
            raise OutOfScope(
                f"The job data does not cover {clarity.unsupported_place}. Supported countries: "
                + ", ".join(sorted(COUNTRY_NAMES.values()))
                + "."
            )

        resolved = {}
        if clarity.resolved_role:
            resolved["role"] = clarity.resolved_role
        if clarity.resolved_location:
            resolved["location"] = clarity.resolved_location
        if resolved:
            update["request"] = request.model_copy(update=resolved)

        if not clarity.is_clear and not clarity.questions:
            detail = "; ".join(clarity.ambiguities) or "the role or location"
            clarity = clarity.model_copy(
                update={"questions": [f"Could you be more specific about {detail}?"]}
            )

        if not clarity.is_clear and rounds >= deps.settings.max_clarify_rounds:
            assumption = clarity.defaults_if_unanswered or "the most common reading of the request"
            update["assumptions"] = [
                f"The request stayed ambiguous after {rounds} question round(s); "
                f"proceeding on this assumption: {assumption}."
            ]
            clarity = clarity.model_copy(update={"is_clear": True})

        update["clarity"] = clarity
        return update

    return assess_clarity
