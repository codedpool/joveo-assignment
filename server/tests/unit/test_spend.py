import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from app.core.errors import LLMBudgetExceeded
from app.core.pricing import cost_usd, price_for
from app.services.spend import SpendCallback, SpendTracker


def test_cost_usd_uses_per_million_prices():
    # luna: $0.10 in / $0.50 out per 1M
    assert cost_usd("gpt-6-luna", 1_000_000, 1_000_000) == pytest.approx(0.60)


def test_cost_usd_discounts_cached_input():
    full = cost_usd("gpt-6.2-sol", 1000, 0)
    cached = cost_usd("gpt-6.2-sol", 1000, 0, cached_tokens=1000)
    assert cached < full


def test_price_for_matches_dated_ids_and_is_conservative_for_unknown():
    assert price_for("gpt-6-luna-2026-09-14") == price_for("gpt-6-luna")
    assert price_for("some-unknown-model").output == 40.00


def test_tracker_records_and_persists(tmp_path):
    path = tmp_path / "spend.json"
    t = SpendTracker(path, hard_cap_usd=1.0)
    t.record("gpt-6-luna", 1000, 500)
    assert t.total_usd > 0
    again = SpendTracker(path, hard_cap_usd=1.0)
    assert again.total_usd == pytest.approx(t.total_usd)
    assert again.snapshot()["calls"] == 1


def test_tracker_blocks_at_cap(tmp_path):
    t = SpendTracker(tmp_path / "s.json", hard_cap_usd=0.0001)
    t.check()  # fine while at zero
    t.record("gpt-6.2-sol", 10_000, 10_000)
    with pytest.raises(LLMBudgetExceeded):
        t.check()


def test_callback_records_usage_and_blocks(tmp_path):
    t = SpendTracker(tmp_path / "s.json", hard_cap_usd=0.0001)
    cb = SpendCallback(t, "gpt-6-luna")
    msg = AIMessage(
        content="hi",
        usage_metadata={"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
        response_metadata={"model_name": "gpt-6-luna-2026-09-14"},
    )
    cb.on_llm_end(LLMResult(generations=[[ChatGeneration(message=msg)]]))
    assert t.snapshot()["by_model"]["gpt-6-luna-2026-09-14"]["calls"] == 1
    t.record("gpt-6.2-sol", 10_000, 10_000)
    with pytest.raises(LLMBudgetExceeded):
        cb.on_chat_model_start({}, [[]])
