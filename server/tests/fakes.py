"""Test doubles: a scripted jobs provider (no network, no Adzuna calls)."""

from __future__ import annotations

from collections.abc import Callable

from langchain_core.messages import AIMessage

from app.core.errors import AgentError
from app.schemas.posting import RawPosting
from app.services.jobs.base import SearchParams, SearchResult
from tests.conftest import make_posting


def make_postings(n: int, start: int = 0, **overrides) -> list[RawPosting]:
    return [make_posting(start + i, **overrides) for i in range(n)]


class FakeJobs:
    """Implements `JobsProvider`. `script` maps SearchParams -> postings, or raises."""

    def __init__(
        self,
        script: Callable[[SearchParams], list[RawPosting]] | list[RawPosting] | None = None,
        total: int | None = None,
        error: AgentError | None = None,
    ) -> None:
        self._script = script or []
        self._total = total
        self._error = error
        self.calls: list[SearchParams] = []

    async def search(self, params: SearchParams, run_id: str = "") -> SearchResult:
        self.calls.append(params)
        if self._error is not None:
            raise self._error
        if callable(self._script):
            postings = self._script(params)
        else:
            start = (params.page - 1) * params.results_per_page
            postings = self._script[start : start + params.results_per_page]
        total = self._total if self._total is not None else len(postings)
        return SearchResult(postings=postings, total_count=total, page=params.page)


# ---- scripted chat models ---------------------------------------------------------------------
class _Structured:
    def __init__(self, chat: FakeChat, schema: type) -> None:
        self._chat, self._schema = chat, schema

    async def ainvoke(self, messages, config=None):
        return self._chat.answer(self._schema, messages)


class _WithTools:
    def __init__(self, chat: FakeChat) -> None:
        self._chat = chat

    async def ainvoke(self, messages, config=None):
        self._chat.tool_inputs.append(list(messages))
        if not self._chat.tool_script:
            return AIMessage(content="done")
        step = self._chat.tool_script.pop(0)
        if step is None:
            return AIMessage(content="That is enough postings.")
        n = len(self._chat.tool_inputs)
        call = {"name": "search_jobs", "args": step, "id": f"call-{n}", "type": "tool_call"}
        return AIMessage(content="", tool_calls=[call])


class FakeChat:
    """Scripted stand-in for a chat model.

    structured: schema class -> an instance, a list of instances/exceptions (consumed in order,
    the last one repeats), or a callable(messages) -> instance.
    tool_script: one entry per model turn: a dict of tool args, or None to stop calling tools.
    """

    def __init__(self, structured: dict | None = None, tool_script: list | None = None) -> None:
        self.structured = structured or {}
        self.tool_script = list(tool_script or [])
        self.structured_inputs: dict[str, list] = {}
        self.tool_inputs: list[list] = []

    def answer(self, schema: type, messages):
        self.structured_inputs.setdefault(schema.__name__, []).append(list(messages))
        if schema not in self.structured:
            raise RuntimeError(f"no scripted answer for {schema.__name__}")
        handler = self.structured[schema]
        if isinstance(handler, list):
            handler = handler.pop(0) if len(handler) > 1 else handler[0]
        if callable(handler) and not isinstance(handler, type):
            handler = handler(messages)
        if isinstance(handler, Exception):
            raise handler
        return handler

    def with_structured_output(self, schema, **kwargs):
        return _Structured(self, schema)

    def bind_tools(self, tools, **kwargs):
        return _WithTools(self)


class FakeLLMs:
    """Implements the `LLMProvider` protocol with one scripted chat for every role."""

    def __init__(self, chat: FakeChat, fallback: FakeChat | None = None) -> None:
        self.chat = chat
        self._fallback = fallback or FakeChat()

    def fast(self):
        return self.chat

    def strong(self):
        return self.chat

    def tool_caller(self):
        return self.chat

    def fallback(self):
        return self._fallback
