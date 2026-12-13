# Models and cost control

The agent is built to run on a small OpenAI budget ($2 total for development, testing and demo). This page explains which models it uses, why, and how spend is capped in code.

## Models

Only the current GPT-6 family is used. Prices are USD per 1M tokens (standard tier, short context), taken from OpenAI's pricing page.

| Role | Setting | Default | Input / Output | Used for |
| --- | --- | --- | --- | --- |
| Fast | `MODEL_FAST` | `gpt-6-luna` | $0.10 / $0.50 | per-posting extraction in batches, clarity check, search planning |
| Strong | `MODEL_STRONG` | `gpt-6.2-sol` | $2 / $10 | the tool-calling fetch loop and writing the brief |
| Fallback | `MODEL_FALLBACK` | `gpt-6.1-terra` | $1 / $5 | only if the primary model returns malformed output |

`gpt-6.3-astra` ($8 / $40) is deliberately not used: it is about four times the price of Sol and a single long reasoning call can cost cents.

All three roles are plain settings, so any other OpenAI model can be swapped in through `.env` without code changes. Prices live in one table, `server/app/core/pricing.py`.

### What was verified

`server/scripts/smoke_models.py` checks structured output and tool calling on each model, with reasoning effort `none` and `low`:

| Model | `none` | `low` |
| --- | --- | --- |
| `gpt-6-luna` | works | works |
| `gpt-6.2-sol` | **rejected** (400) | works |
| `gpt-6.1-terra` | works | works |

So Sol is always called with `reasoning_effort="low"` or higher. Luna runs with reasoning off, because hidden reasoning tokens are billed as output and extraction does not need them.

## Spend tracker

`server/app/services/spend.py` is a hard guard against overspending.

- `SpendCallback` is attached to every chat model by `LLMFactory` (`app/services/llm.py`). There is no way to create a model that bypasses it.
- **Before** each call it checks the running total and raises `LLMBudgetExceeded` once the cap is reached.
- **After** each call it reads the token usage (including cached input), prices it with the model's rate, and adds it to the total.
- The total is persisted to `server/.cache/llm_spend.json`, so the cap survives restarts and covers the whole project, not just one run.
- Unknown model ids are priced at the most expensive known rate, so the estimate errs on the safe side.
- The cap is `LLM_HARD_CAP_USD` (default `1.60`, leaving headroom below a $2 limit).
- The agent treats `LLMBudgetExceeded` as a recoverable outcome: it stops calling the model, keeps what it has, and records the limit in the brief's run notes.
- The current spend is exposed at `GET /api/budget` and shown in the UI.

The estimate is computed from token counts reported by the API, so it can differ slightly from the invoice. Setting a monthly limit on the OpenAI project dashboard as well is recommended.

## Jobs API budget

The Adzuna free key has a small call quota, so `server/app/services/jobs/` adds a disk cache for every response, a persistent call counter with a hard cap, and a per-run cap. See the README for the `JOBS_MODE` setting (`live`, `cache_only`, `fixture`).

## Typical cost

A full live run (one clarification, a plan, about 100 postings, one brief) is estimated at roughly $0.03 to $0.06, dominated by the brief on the strong model. Unit and graph tests use a fake model and cost nothing.
