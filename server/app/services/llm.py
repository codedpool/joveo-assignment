"""LLM construction. Every model is created here so the spend cap applies to all calls."""

from __future__ import annotations

from langchain_openai import ChatOpenAI

from app.core.config import ReasoningEffort, Settings
from app.services.spend import SpendCallback, SpendTracker


class LLMFactory:
    """Builds the three model roles used by the agent (fast, strong, fallback)."""

    def __init__(self, settings: Settings, tracker: SpendTracker) -> None:
        self._s = settings
        self._tracker = tracker

    def _make(self, model: str, effort: ReasoningEffort) -> ChatOpenAI:
        return ChatOpenAI(
            model=model,
            api_key=self._s.openai_api_key,
            reasoning_effort=effort,
            timeout=self._s.llm_timeout_s,
            max_retries=self._s.llm_max_retries,
            callbacks=[SpendCallback(self._tracker, model)],
        )

    def fast(self) -> ChatOpenAI:
        """Cheap model for per-posting extraction, clarity checks and search planning."""
        return self._make(self._s.model_fast, self._s.reasoning_fast)

    def strong(self) -> ChatOpenAI:
        """Stronger model for writing the brief."""
        return self._make(self._s.model_strong, self._s.reasoning_strong)

    def tool_caller(self) -> ChatOpenAI:
        """Strong model for the tool-calling fetch loop (reasoning off, see config)."""
        return self._make(self._s.model_strong, self._s.reasoning_tools)

    def fallback(self) -> ChatOpenAI:
        """Different tier, used when the primary model returns malformed output."""
        return self._make(self._s.model_fallback, self._s.reasoning_fallback)
