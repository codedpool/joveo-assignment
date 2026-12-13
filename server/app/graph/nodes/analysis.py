"""Batched analysis: parallel per-posting extraction (fan-out) and the deterministic merge."""

from __future__ import annotations

from typing import Any

from app.core.errors import LLMBudgetExceeded
from app.graph.deps import Deps
from app.graph.state import AgentState
from app.prompts.extract import build_messages
from app.schemas.analysis import BatchAnalysis, BatchExtraction
from app.schemas.plan import COUNTRY_CURRENCY
from app.schemas.posting import Posting, PostingExtraction
from app.services.analytics.market import build_market_stats
from app.services.structured import StructuredOutputError, ainvoke_structured

MAX_SKILLS = 12


async def _extract(
    deps: Deps, postings: list[Posting], role: str, titles: list[str], label: str
) -> tuple[list[PostingExtraction], list[str]]:
    result, notes = await ainvoke_structured(
        BatchExtraction,
        build_messages(postings, role, titles, deps.settings.description_chars),
        deps.llms.fast(),
        deps.llms.fallback(),
        label=label,
    )
    wanted = {p.id for p in postings}
    seen: set[str] = set()
    kept: list[PostingExtraction] = []
    for e in result.extractions:
        if e.id in wanted and e.id not in seen:  # drop invented or repeated ids
            seen.add(e.id)
            kept.append(e.model_copy(update={"skills": e.skills[:MAX_SKILLS]}))
    return kept, notes


def make_analyze_batch(deps: Deps):
    """One parallel worker. Receives its slice via `Send`, not the full graph state."""

    async def analyze_batch(batch: dict[str, Any]) -> dict:
        postings: list[Posting] = batch["postings"]
        index: int = batch["batch_index"]
        role, titles = batch["role"], batch["titles"]
        all_ids = [p.id for p in postings]
        chars = deps.settings.description_chars
        cache = deps.extraction_cache
        ns = cache.namespace(role, titles, deps.settings.model_fast) if cache else ""

        # Postings the model has already read for this exact role and prompt cost nothing.
        kept: list[PostingExtraction] = []
        todo: list[Posting] = []
        for p in postings:
            hit = cache.get(ns, p, chars) if cache else None
            if hit:
                kept.append(hit)
            else:
                todo.append(p)
        n_cached = len(kept)

        warnings: list[str] = []
        error: str | None = None
        if todo:
            try:
                fresh, notes = await _extract(deps, todo, role, titles, f"batch {index + 1}")
                warnings += notes
                missing = [p for p in todo if p.id not in {e.id for e in fresh}]
                if missing:  # one targeted retry for postings the model skipped
                    again, notes = await _extract(
                        deps, missing, role, titles, f"batch {index + 1} retry"
                    )
                    warnings += notes
                    fresh += again
                if cache:
                    by_id = {p.id: p for p in todo}
                    for e in fresh:
                        cache.put(ns, by_id[e.id], chars, e)
                kept += fresh
            except (StructuredOutputError, LLMBudgetExceeded) as e:
                error = str(e)
                warnings.append(f"Analysis batch {index + 1} failed and was skipped: {e}")
        done = {e.id for e in kept}
        result = BatchAnalysis(
            batch_index=index,
            extractions=kept,
            failed_ids=[i for i in all_ids if i not in done],
            error=error,
            n_cached=n_cached,
        )
        update: dict = {"batch_results": [result]}
        if warnings:
            update["warnings"] = warnings
        return update

    return analyze_batch


def make_merge_analysis():
    async def merge_analysis(state: AgentState) -> dict:
        """Fan-in: combine the batches, then compute every statistic in plain code."""
        batches = sorted(state.get("batch_results", []), key=lambda b: b.batch_index)
        extractions = [e for b in batches for e in b.extractions]
        failed = [i for b in batches for i in b.failed_ids]
        plan = state["plan"]
        stats = build_market_stats(
            state.get("postings", []),
            extractions,
            currency=COUNTRY_CURRENCY[plan.country],
            market_total=state.get("market_total"),
            n_fetched=len(state.get("raw_postings", [])),
            n_duplicates_removed=state.get("n_duplicates_removed", 0),
        )
        update: dict = {"stats": stats}
        if failed:
            update["warnings"] = [
                f"{len(failed)} posting(s) could not be analysed for skills; they are still "
                "counted for volume and pay."
            ]
        return update

    return merge_analysis
