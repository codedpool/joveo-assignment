"""Everything the nodes need from the outside world, injected once when the graph is built.

Tests pass fakes here; production passes the real LLM factory, Adzuna client and Store.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from langchain_core.tools import BaseTool
from langgraph.store.base import BaseStore

from app.core.config import Settings
from app.services.extraction_cache import ExtractionCache


class LLMProvider(Protocol):
    """The four model roles. Returns LangChain chat models (or fakes in tests)."""

    def fast(self) -> Any: ...
    def strong(self) -> Any: ...
    def tool_caller(self) -> Any: ...
    def fallback(self) -> Any: ...


@dataclass
class Deps:
    settings: Settings
    llms: LLMProvider
    search_tool: BaseTool
    store: BaseStore
    extraction_cache: ExtractionCache | None = None
