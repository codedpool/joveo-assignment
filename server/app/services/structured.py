"""Structured LLM output with a repair retry and a fallback model.

Order of attempts: primary model -> primary again with the validation error pasted back ->
fallback model. Spend-cap errors are never retried. Notes about retries/fallbacks are returned
so the calling node can put them in the run's warnings.
"""

from __future__ import annotations

import logging
from typing import Any, TypeVar

from langchain_core.messages import BaseMessage, HumanMessage
from pydantic import BaseModel

from app.core.errors import AgentError, LLMBudgetExceeded

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(AgentError):
    """No model produced a valid structured answer."""


async def ainvoke_structured(
    schema: type[T],
    messages: list[BaseMessage],
    primary: Any,
    fallback: Any | None = None,
    label: str = "",
) -> tuple[T, list[str]]:
    """Return (parsed result, notes). Raises `StructuredOutputError` if every attempt fails."""
    name = label or schema.__name__
    notes: list[str] = []
    attempts: list[tuple[str, Any, list[BaseMessage]]] = [("primary", primary, messages)]
    attempts.append(("repair", primary, messages))  # message list is patched with the error below
    if fallback is not None:
        attempts.append(("fallback", fallback, messages))

    last_error: Exception | None = None
    for kind, llm, msgs in attempts:
        if kind == "repair":
            if last_error is None:
                break
            hint = (
                f"Your previous reply was rejected: {str(last_error)[:300]}. "
                "Reply again, following the required schema exactly."
            )
            msgs = [*messages, HumanMessage(content=hint)]
        try:
            result = await llm.with_structured_output(schema).ainvoke(msgs)
            if result is None:
                raise ValueError("the model returned no structured output")
            if not isinstance(result, schema):
                result = schema.model_validate(result)
            if kind != "primary":
                notes.append(f"{name}: recovered via {kind} attempt")
            return result, notes
        except LLMBudgetExceeded:
            raise
        except Exception as e:  # noqa: BLE001  (any provider/parse error triggers the next attempt)
            last_error = e
            log.warning("%s: %s attempt failed: %s", name, kind, e)
    raise StructuredOutputError(f"{name}: no valid structured output ({last_error})")
