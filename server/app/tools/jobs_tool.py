"""The jobs API exposed to the model as a LangChain tool.

The tool returns a `Command` so its postings go straight into graph state, while the model
only receives a short text summary (never the postings themselves, which would flood the
context window). Failures are reported back to the model as text, not raised, so the agent
can react (stop, broaden, or continue with what it has).
"""

from __future__ import annotations

import logging
from typing import Annotated

from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool, InjectedToolCallId, tool
from langgraph.types import Command
from pydantic import ValidationError

from app.core.errors import AgentError, BudgetExceeded
from app.schemas.posting import RawPosting, SearchLogEntry
from app.services.jobs.base import JobsProvider, SearchParams

log = logging.getLogger(__name__)
MAX_PAGES_PER_CALL = 3


def make_search_tool(provider: JobsProvider, results_per_page: int = 50) -> BaseTool:
    """Build the `search_jobs` tool bound to a provider (so tests can inject a fake)."""

    @tool
    async def search_jobs(
        what: str,
        country: str,
        tool_call_id: Annotated[str, InjectedToolCallId],
        config: RunnableConfig,
        where: str = "",
        max_days_old: int = 30,
        pages: int = 1,
        title_only: bool = True,
    ) -> Command:
        """Search real job postings and add them to the run.

        Args:
            what: Job title or keywords, e.g. "data analyst".
            country: Two-letter country code of the job market: in, us, gb, au, ca, de, fr,
                nl, sg, za, br, mx, nz, pl, at, be, es, it, ch.
            where: City, state or region inside that country. Leave empty for nationwide.
            max_days_old: Only postings newer than this many days (1-365).
            pages: How many pages of up to 50 postings to fetch (1-3). Each page costs one
                limited API call, so ask for the fewest pages that reach the target.
            title_only: True (default) matches the keywords in the job title only, which gives
                far cleaner results. Use False only to widen a search that found too little.
        """
        run_id = str((config.get("configurable") or {}).get("thread_id", ""))
        collected: list[RawPosting] = []
        log_entries: list[SearchLogEntry] = []
        warnings: list[str] = []
        lines: list[str] = []
        total: int | None = None
        blocked = False

        for page in range(1, max(1, min(pages, MAX_PAGES_PER_CALL)) + 1):
            try:
                params = SearchParams(
                    country=country,
                    what=what,
                    where=where,
                    max_days_old=max_days_old,
                    page=page,
                    results_per_page=results_per_page,
                    title_only=title_only,
                )
            except ValidationError as e:
                msg = "; ".join(err["msg"] for err in e.errors())
                lines.append(f"Invalid search arguments: {msg}. Fix them and try again.")
                break
            try:
                result = await provider.search(params, run_id=run_id)
            except BudgetExceeded as e:
                blocked = True
                warnings.append(str(e))
                lines.append(f"STOP: {e}. Do not call the tool again; work with what you have.")
                log_entries.append(_entry(params, error=str(e)))
                break
            except AgentError as e:
                warnings.append(f"Jobs search failed for '{what}' (page {page}): {e}")
                lines.append(f"Search failed: {e}. You may try a different query once.")
                log_entries.append(_entry(params, error=str(e)))
                break
            collected.extend(result.postings)
            total = result.total_count if total is None else total
            log_entries.append(_entry(params, result=result))
            source = "cache" if result.from_cache else "live"
            lines.append(
                f"Page {page}: {len(result.postings)} postings"
                f" (total matches {result.total_count}, {source})."
            )
            if len(result.postings) < results_per_page:
                break  # last page reached

        summary = f"Query '{what}' in '{where or country}': " + " ".join(lines)
        update: dict = {
            "messages": [ToolMessage(content=summary, tool_call_id=tool_call_id)],
            "raw_postings": collected,
            "search_log": log_entries,
        }
        if total is not None:
            update["market_total"] = total
        if warnings:
            update["warnings"] = warnings
        if blocked:
            update["fetch_blocked"] = True
        return Command(update=update)

    return search_jobs


def _entry(params: SearchParams, result=None, error: str | None = None) -> SearchLogEntry:
    return SearchLogEntry(
        what=params.what,
        where=params.where,
        country=params.country,
        page=params.page,
        fetched=len(result.postings) if result else 0,
        total_matches=result.total_count if result else None,
        from_cache=bool(result and result.from_cache),
        error=error,
    )
