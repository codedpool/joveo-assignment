"""Write the brief: model narrative + code-computed numbers, with validation and fallbacks."""

from __future__ import annotations

from app.core.errors import LLMBudgetExceeded
from app.graph.deps import Deps
from app.graph.state import AgentState
from app.prompts.brief import build_messages
from app.render.markdown import render_markdown
from app.schemas.analysis import MarketStats
from app.schemas.brief import DraftBrief, MarketBrief, RunNotes
from app.services.analytics.facts import build_facts, top_titles, unverified_numbers
from app.services.analytics.outlook import compute_outlook
from app.services.brief_builder import assemble_brief, deterministic_draft
from app.services.structured import StructuredOutputError, ainvoke_structured


def _draft_text(draft: DraftBrief) -> str:
    return " ".join([draft.summary, *(i.text for i in draft.insights), draft.outlook_reason])


def _skill_caveat(stats: MarketStats) -> list[str]:
    if stats.skills.n_postings_analysed == 0:
        return []
    return [
        "Skills are read from the short description snippets (about 500 characters) the jobs "
        "API returns, so skill counts are a lower bound."
    ]


def make_write_brief(deps: Deps):
    async def write_brief(state: AgentState) -> dict:
        stats, request, plan = state["stats"], state["request"], state["plan"]
        outlook = compute_outlook(stats)
        relevant_ids = {
            e.id for b in state.get("batch_results", []) for e in b.extractions if not e.relevant
        }
        candidates = [p for p in state.get("postings", []) if p.id not in relevant_ids]
        titles = top_titles(candidates)
        facts = build_facts(stats, outlook, titles, request.role, request.location)
        warnings: list[str] = []
        models = [deps.settings.model_fast]

        draft: DraftBrief | None = None
        if stats.n_relevant == 0:
            warnings.append("No relevant postings were found, so the brief has no market data.")
        else:
            try:
                draft, notes = await ainvoke_structured(
                    DraftBrief,
                    build_messages(facts),
                    deps.llms.strong(),
                    deps.llms.fallback(),
                    label="brief",
                )
                warnings += notes
                models.append(deps.settings.model_strong)
                bad = unverified_numbers(_draft_text(draft), facts)
                if bad:  # one corrective retry, then keep the draft but say so
                    hint = (
                        f"These numbers are not in the facts: {bad}. Rewrite using only numbers "
                        "from the facts, copied exactly."
                    )
                    draft, notes = await ainvoke_structured(
                        DraftBrief,
                        build_messages(facts, hint),
                        deps.llms.strong(),
                        deps.llms.fallback(),
                        label="brief (number check)",
                    )
                    warnings += notes
                    bad = unverified_numbers(_draft_text(draft), facts)
                    if bad:
                        warnings.append(
                            f"Some figures in the narrative could not be traced to the data: {bad}."
                        )
            except (StructuredOutputError, LLMBudgetExceeded) as e:
                warnings.append(f"The model could not write the narrative ({e}); used a template.")
                draft = None
        if draft is None:
            draft = deterministic_draft(stats, outlook, titles, request.role, request.location)

        if any("via fallback" in w for w in warnings):
            models.append(deps.settings.model_fallback)

        notes_obj = RunNotes(
            request={
                "role": request.role,
                "location": request.location,
                "seniority": request.seniority,
                "remote": request.remote if request.remote != "any" else None,
                "currency": request.currency,
            },
            questions_and_answers=list(state.get("qa_log", [])),
            plan=plan,
            postings_fetched=stats.n_fetched,
            postings_analysed=stats.n_relevant,
            duplicates_removed=stats.n_duplicates_removed,
            broaden_retries_used=state.get("retries", 0),
            assumptions=[
                *state.get("assumptions", []),
                *stats.salary.assumptions,
                *_skill_caveat(stats),
            ],
            warnings=[*state.get("warnings", []), *warnings],
            models_used=list(dict.fromkeys(models)),
        )
        brief: MarketBrief = assemble_brief(draft, stats, outlook, notes_obj)
        return {"brief": brief, "brief_markdown": render_markdown(brief), "warnings": warnings}

    return write_brief
