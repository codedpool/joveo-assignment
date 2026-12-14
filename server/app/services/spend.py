"""LLM spend tracking with a hard cap.

`SpendTracker` keeps a persistent running total (USD, estimated from token usage and the
pricing table). `SpendCallback` plugs it into LangChain chat models: it refuses to start a
call once the cap is reached and records token usage after each call.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from app.core.errors import LLMBudgetExceeded
from app.core.pricing import cost_usd


class SpendTracker:
    def __init__(self, path: Path, hard_cap_usd: float, already_used_usd: float = 0.0) -> None:
        self._path = path
        self._cap = hard_cap_usd
        self._lock = threading.Lock()
        self._state = self._load()
        # Never start below the seed: a wiped disk must not hand back a spent budget.
        if self._state["total_usd"] < already_used_usd:
            self._state["total_usd"] = already_used_usd

    # --- persistence -------------------------------------------------------------------
    def _load(self) -> dict[str, Any]:
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"total_usd": 0.0, "calls": 0, "by_model": {}}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        tmp.replace(self._path)

    # --- API ---------------------------------------------------------------------------
    @property
    def total_usd(self) -> float:
        return float(self._state["total_usd"])

    @property
    def hard_cap_usd(self) -> float:
        return self._cap

    def check(self) -> None:
        """Raise if no more spend is allowed."""
        if self.total_usd >= self._cap:
            raise LLMBudgetExceeded(
                f"LLM spend cap reached (${self.total_usd:.4f} of ${self._cap:.2f})"
            )

    def record(
        self, model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0
    ) -> float:
        cost = cost_usd(model, input_tokens, output_tokens, cached_tokens)
        with self._lock:
            self._state["total_usd"] = round(self.total_usd + cost, 8)
            self._state["calls"] += 1
            m = self._state["by_model"].setdefault(
                model, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "usd": 0.0}
            )
            m["calls"] += 1
            m["input_tokens"] += input_tokens
            m["output_tokens"] += output_tokens
            m["usd"] = round(m["usd"] + cost, 8)
            self._save()
        return cost

    def snapshot(self) -> dict[str, Any]:
        return {
            "spent_usd": round(self.total_usd, 4),
            "cap_usd": self._cap,
            "remaining_usd": round(max(self._cap - self.total_usd, 0.0), 4),
            "calls": self._state["calls"],
            "by_model": self._state["by_model"],
        }


class SpendCallback(BaseCallbackHandler):
    """Attach to a chat model: blocks calls over the cap and records usage afterwards."""

    raise_error = True  # let LLMBudgetExceeded propagate instead of being swallowed

    def __init__(self, tracker: SpendTracker, default_model: str) -> None:
        self._tracker = tracker
        self._default_model = default_model

    def on_chat_model_start(self, serialized: dict[str, Any], messages: Any, **kwargs: Any) -> None:
        self._tracker.check()

    def on_llm_start(self, serialized: dict[str, Any], prompts: Any, **kwargs: Any) -> None:
        self._tracker.check()

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        for generations in response.generations:
            for gen in generations:
                message = getattr(gen, "message", None)
                usage = getattr(message, "usage_metadata", None)
                if not usage:
                    continue
                meta = getattr(message, "response_metadata", None) or {}
                model = meta.get("model_name") or self._default_model
                details = usage.get("input_token_details") or {}
                self._tracker.record(
                    model,
                    int(usage.get("input_tokens", 0)),
                    int(usage.get("output_tokens", 0)),
                    int(details.get("cache_read", 0) or 0),
                )
