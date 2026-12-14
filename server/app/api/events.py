"""Turn a LangGraph run into a stream of server-sent events."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from typing import Any

from app.core.errors import AgentError, LLMBudgetExceeded, OutOfScope
from app.core.runtime import Runtime

log = logging.getLogger(__name__)


def _evt(event: str, data: dict[str, Any]) -> dict[str, str]:
    return {"event": event, "data": json.dumps(data, default=str)}


def summarise(node: str, delta: dict[str, Any] | None) -> dict[str, Any]:
    """A few facts about what a node just did, for the progress timeline."""
    d = delta or {}
    if node == "assess_clarity" and "clarity" in d:
        c = d["clarity"]
        return {"clear": c.is_clear, "questions": len(c.questions)}
    if node == "plan_search" and "plan" in d:
        p = d["plan"]
        return {"titles": p.title_variants, "country": p.country, "location": p.location}
    if node == "tools":
        log_entries = d.get("search_log", [])
        return {
            "requests": len(log_entries),
            "postings": sum(e.fetched for e in log_entries),
            "cached": sum(e.from_cache for e in log_entries),
        }
    if node == "dedupe_filter":
        return {
            "candidates": len(d.get("postings", [])),
            "duplicates": d.get("n_duplicates_removed"),
        }
    if node == "broaden_search":
        return {"attempt": d.get("retries")}
    if node == "analyze_batch":
        res = (d.get("batch_results") or [None])[0]
        return (
            {
                "batch": res.batch_index + 1,
                "analysed": len(res.extractions),
                "reused": res.n_cached,
            }
            if res
            else {}
        )
    if node == "merge_analysis" and "stats" in d:
        return {"relevant": d["stats"].n_relevant}
    return {}


async def stream_run(
    runtime: Runtime, payload: Any, thread_id: str
) -> AsyncIterator[dict[str, str]]:
    """Run (or resume) the graph, yielding SSE events until it ends or pauses."""
    cfg = {"configurable": {"thread_id": thread_id}}
    pending: dict[str, Any] | None = None
    try:
        async for update in runtime.graph.astream(payload, cfg, stream_mode="updates"):
            for node, delta in update.items():
                if node == "__interrupt__":
                    pending = delta[0].value
                else:
                    yield _evt("node", {"node": node, **summarise(node, delta)})
        if pending is not None:
            yield _evt("interrupt", {"thread_id": thread_id, **pending})
            return
        state = (await runtime.graph.aget_state(cfg)).values
        brief = state["brief"]
        result = {
            "brief": brief.model_dump(mode="json"),
            "markdown": state["brief_markdown"],
            "stats": state["stats"].model_dump(mode="json"),
        }
        _remember(runtime, thread_id, state.get("user_id", ""), result)
        yield _evt("brief", {"id": thread_id, **result})
        yield _evt("done", {"thread_id": thread_id, "budget": budget_snapshot(runtime)})
    except LLMBudgetExceeded as e:
        yield _evt("error", {"code": "llm_budget", "message": str(e)})
    except OutOfScope as e:
        yield _evt("error", {"code": "out_of_scope", "message": str(e)})
    except AgentError as e:
        yield _evt("error", {"code": "agent_error", "message": str(e)})
    except Exception:  # noqa: BLE001  (never leak internals; log them)
        log.exception("run %s failed", thread_id)
        yield _evt("error", {"code": "internal", "message": "The run failed unexpectedly."})


def _remember(runtime: Runtime, thread_id: str, user_id: str, result: dict[str, Any]) -> None:
    """Save the finished brief; a disk problem must never fail a run that already succeeded."""
    if runtime.briefs is None:
        return
    try:
        runtime.briefs.save(thread_id, user_id, **result)
    except OSError:
        log.exception("could not save brief %s", thread_id)


def budget_snapshot(runtime: Runtime) -> dict[str, Any]:
    return {
        "jobs_mode": runtime.settings.jobs_mode,
        "adzuna": runtime.budget.snapshot(),
        "llm": {
            k: v
            for k, v in runtime.spend.snapshot().items()
            if k in ("spent_usd", "cap_usd", "remaining_usd", "calls")
        },
    }
