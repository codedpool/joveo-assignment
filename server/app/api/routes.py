"""HTTP routes. Runs stream as server-sent events; a pause ends the stream with an `interrupt`
event and the client continues with POST /runs/{thread_id}/resume."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from langgraph.types import Command
from sse_starlette.sse import EventSourceResponse

from app.api.events import _evt, budget_snapshot, stream_run
from app.api.security import RateLimiter, RunGate, check_passcode, client_key
from app.core.runtime import Runtime
from app.schemas.api import ResumeRequest, RunRequest
from app.schemas.prefs import UserPrefs
from app.schemas.request import HiringRequest

router = APIRouter(prefix="/api")


def get_runtime(request: Request) -> Runtime:
    return request.app.state.runtime


def guard(request: Request, runtime: Runtime = Depends(get_runtime)) -> None:
    """Passcode check plus rate limit for anything that can start spending money."""
    check_passcode(request, runtime.settings)
    limiter: RateLimiter = request.app.state.limiter
    limiter.check(client_key(request, runtime.settings.trusted_proxy_hops))


@router.get("/health")
async def health(runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    s = runtime.settings
    return {
        "status": "ok",
        "jobs_mode": s.jobs_mode,
        "models": {"fast": s.model_fast, "strong": s.model_strong, "fallback": s.model_fallback},
        "passcode_required": bool(s.demo_passcode),
    }


@router.get("/graph")
async def graph_structure(runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    """The compiled graph's real nodes and edges, so the UI draws what the code actually runs."""
    g = runtime.graph.get_graph()
    return {
        "nodes": [{"id": node_id} for node_id in g.nodes],
        "edges": [
            {"source": e.source, "target": e.target, "conditional": bool(e.conditional)}
            for e in g.edges
        ],
    }


@router.get("/budget")
async def budget(runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    return budget_snapshot(runtime)


def _gated(gate: RunGate, stream):
    """Hold a run slot while a run streams, and give it back however the stream ends."""

    async def inner():
        try:
            async for event in stream:
                yield event
        finally:
            gate.release()

    return inner()


@router.post("/runs", dependencies=[Depends(guard)])
async def start_run(request: Request, body: RunRequest, runtime: Runtime = Depends(get_runtime)):
    request.app.state.run_limiter.check(client_key(request, runtime.settings.trusted_proxy_hops))
    gate: RunGate = request.app.state.gate
    gate.acquire()
    thread_id = uuid.uuid4().hex
    hiring = HiringRequest(**body.model_dump(exclude={"user_id"}))
    payload = {"request": hiring, "user_id": body.user_id}

    async def events():
        yield _evt("run", {"thread_id": thread_id})
        async for event in stream_run(runtime, payload, thread_id):
            yield event

    return EventSourceResponse(_gated(gate, events()), ping=15)


async def _snapshot(runtime: Runtime, thread_id: str):
    snap = await runtime.graph.aget_state({"configurable": {"thread_id": thread_id}})
    if not snap.values:
        raise HTTPException(status_code=404, detail="Unknown run.")
    return snap


def _pending(snap) -> dict[str, Any] | None:
    for task in snap.tasks:
        if task.interrupts:
            return task.interrupts[0].value
    return None


@router.post("/runs/{thread_id}/resume", dependencies=[Depends(guard)])
async def resume_run(
    request: Request, thread_id: str, body: ResumeRequest, runtime: Runtime = Depends(get_runtime)
):
    snap = await _snapshot(runtime, thread_id)
    if _pending(snap) is None:
        raise HTTPException(status_code=409, detail="This run is not waiting for input.")
    gate: RunGate = request.app.state.gate
    gate.acquire()
    stream = stream_run(runtime, Command(resume=body.value), thread_id)
    return EventSourceResponse(_gated(gate, stream), ping=15)


@router.get("/runs/{thread_id}")
async def run_state(thread_id: str, runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    """Current status, so a reloaded page can pick a run back up."""
    snap = await _snapshot(runtime, thread_id)
    pending = _pending(snap)
    brief = snap.values.get("brief")
    stats = snap.values.get("stats")
    status = "paused" if pending else "done" if brief else "running"
    return {
        "thread_id": thread_id,
        "status": status,
        "interrupt": {"thread_id": thread_id, **pending} if pending else None,
        "brief": brief.model_dump(mode="json") if brief else None,
        "markdown": snap.values.get("brief_markdown"),
        "stats": stats.model_dump(mode="json") if stats else None,
    }


@router.get("/preferences/{user_id}")
async def preferences(user_id: str, runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    item = await runtime.store.aget(("users", user_id), "prefs")
    return (UserPrefs.model_validate(item.value) if item else UserPrefs()).model_dump()


@router.get("/briefs")
async def list_briefs(
    user_id: str, limit: int = 20, runtime: Runtime = Depends(get_runtime)
) -> dict[str, Any]:
    """Recent finished briefs for one user, newest first."""
    if runtime.briefs is None:
        return {"briefs": []}
    return {"briefs": runtime.briefs.list(user_id, max(1, min(limit, 50)))}


@router.get("/briefs/{brief_id}")
async def get_brief(brief_id: str, runtime: Runtime = Depends(get_runtime)) -> dict[str, Any]:
    entry = runtime.briefs.get(brief_id) if runtime.briefs else None
    if entry is None:
        raise HTTPException(status_code=404, detail="Unknown brief.")
    return {k: entry[k] for k in ("id", "created_at", "brief", "markdown", "stats")}
