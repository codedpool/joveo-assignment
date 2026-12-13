"""Stage 0.2 smoke test: do the chosen models support structured output, tool calling and the
reasoning-effort values we want? Costs a few cents at most; the spend tracker is active.

Run from server/:  python scripts/smoke_models.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_core.tools import tool  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.spend import SpendCallback, SpendTracker  # noqa: E402


class Check(BaseModel):
    city: str
    country_code: str


@tool
def search_jobs(what: str, where: str) -> str:
    """Search job postings for a role in a location."""
    return "[]"


def main() -> None:
    s = get_settings()
    tracker = SpendTracker(s.cache_dir / "llm_spend.json", s.llm_hard_cap_usd)
    cases = [
        (s.model_fast, "none"),
        (s.model_fast, "low"),
        (s.model_strong, "none"),
        (s.model_strong, "low"),
        (s.model_fallback, "none"),
        (s.model_fallback, "low"),
    ]
    for model, effort in cases:
        llm = ChatOpenAI(
            model=model,
            api_key=s.openai_api_key,
            reasoning_effort=effort,
            callbacks=[SpendCallback(tracker, model)],
            max_retries=0,
            timeout=40,
        )
        row = {"model": model, "effort": effort}
        try:
            out = llm.with_structured_output(Check).invoke(
                "Bangalore is a city in which country? Use ISO code."
            )
            row["structured"] = f"ok {out.city}/{out.country_code}"
        except Exception as e:  # noqa: BLE001
            row["structured"] = f"FAIL {type(e).__name__}: {str(e)[:120]}"
        try:
            msg = llm.bind_tools([search_jobs]).invoke("Find data analyst jobs in Bangalore.")
            calls = [c["name"] for c in msg.tool_calls]
            row["tools"] = f"ok {calls}" if calls else "no tool call made"
        except Exception as e:  # noqa: BLE001
            row["tools"] = f"FAIL {type(e).__name__}: {str(e)[:120]}"
        print(row)
    print(tracker.snapshot())


if __name__ == "__main__":
    main()
