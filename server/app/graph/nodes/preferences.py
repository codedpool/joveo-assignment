"""Long-term memory: load saved preferences at the start, save confirmed ones at the end."""

from __future__ import annotations

from langgraph.store.base import BaseStore

from app.graph.state import AgentState
from app.schemas.prefs import UserPrefs

DEFAULT_USER = "anonymous"


def _namespace(user_id: str) -> tuple[str, ...]:
    return ("users", user_id)


def make_load_preferences():
    async def load_preferences(state: AgentState, *, store: BaseStore) -> dict:
        user_id = state.get("user_id") or DEFAULT_USER
        item = await store.aget(_namespace(user_id), "prefs")
        prefs = UserPrefs.model_validate(item.value) if item else UserPrefs()
        return {"preferences": prefs, "user_id": user_id}

    return load_preferences


def make_save_preferences():
    async def save_preferences(state: AgentState, *, store: BaseStore) -> dict:
        """Remember only what the user stated or what their location implies."""
        user_id = state.get("user_id") or DEFAULT_USER
        request, plan = state["request"], state.get("plan")
        old = state.get("preferences") or UserPrefs()
        new = UserPrefs(
            currency=request.currency or old.currency,
            country=plan.country if plan else old.country,
            seniority=request.seniority or old.seniority,
        )
        if new != old:
            await store.aput(_namespace(user_id), "prefs", new.model_dump())
        return {"preferences": new}

    return save_preferences
