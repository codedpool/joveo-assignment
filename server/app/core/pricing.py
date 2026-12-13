"""USD prices per 1M tokens, from OpenAI's pricing page (standard tier, short context).

Only the GPT-6 family is used. Update this table if prices change.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPrice:
    input: float
    cached_input: float
    output: float


MODEL_PRICES: dict[str, ModelPrice] = {
    "gpt-6-luna": ModelPrice(0.10, 0.01, 0.50),
    "gpt-6.1-terra": ModelPrice(1.00, 0.05, 5.00),
    "gpt-6.2-sol": ModelPrice(2.00, 0.10, 10.00),
    "gpt-6.1-sol": ModelPrice(2.00, 0.10, 10.00),
    "gpt-6-sol": ModelPrice(2.00, 0.20, 10.00),
    "gpt-6.3-astra": ModelPrice(8.00, 0.40, 40.00),
    "gpt-6.2-astra": ModelPrice(8.00, 0.40, 40.00),
}

# Unknown models are costed at the most expensive known rate so the cap errs on the safe side.
FALLBACK_PRICE = ModelPrice(8.00, 0.40, 40.00)


def price_for(model: str) -> ModelPrice:
    """Exact match, else the longest known prefix (the API returns dated ids)."""
    if model in MODEL_PRICES:
        return MODEL_PRICES[model]
    matches = [k for k in MODEL_PRICES if model.startswith(k)]
    return MODEL_PRICES[max(matches, key=len)] if matches else FALLBACK_PRICE


def cost_usd(model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0) -> float:
    """Cost of one call. `input_tokens` includes the cached portion."""
    p = price_for(model)
    fresh = max(input_tokens - cached_tokens, 0)
    return (fresh * p.input + cached_tokens * p.cached_input + output_tokens * p.output) / 1_000_000
