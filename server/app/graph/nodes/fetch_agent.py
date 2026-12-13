"""The tool-calling step: the model decides which searches to run via the `search_jobs` tool."""

from __future__ import annotations

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage

from app.graph.deps import Deps
from app.graph.state import AgentState
from app.prompts.fetch import seed_messages


def close_dangling_tool_calls(messages: list[AnyMessage]) -> list[ToolMessage]:
    """If the loop was cut short, answer unanswered tool calls so the history stays valid."""
    if not messages or not isinstance(messages[-1], AIMessage):
        return []
    return [
        ToolMessage(content="Skipped: call limit reached.", tool_call_id=call["id"])
        for call in messages[-1].tool_calls
    ]


def make_fetch_agent(deps: Deps):
    async def fetch_agent(state: AgentState) -> dict:
        history = list(state.get("messages") or [])
        new: list[AnyMessage] = []
        if not history:
            new = seed_messages(state["plan"])
            history = list(new)
        llm = deps.llms.tool_caller().bind_tools([deps.search_tool])
        reply = await llm.ainvoke(history)
        return {"messages": [*new, reply]}

    return fetch_agent
