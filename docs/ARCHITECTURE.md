# Architecture

## Principles

1. **The model extracts and writes; code computes.** Medians, percentiles, skill counts, confidence tags and the outlook label come from deterministic functions in `server/app/services/analytics/`. The model only turns messy text into structured fields and phrases the final brief.
2. **Every claim carries its evidence.** Each insight has a confidence tag and the number of postings behind it.
3. **Humans decide at the two points that matter**: when the request is ambiguous and before money and API calls are spent on a search plan.
4. **Fail visibly.** Budget exhaustion, thin data, unverifiable numbers and model fallbacks end up in the run notes, not in silence.

## Graph

```mermaid
flowchart TD
  S((start)) --> LP[load_preferences]
  LP --> IN[intake]
  IN --> AC{assess_clarity}
  AC -- unclear, rounds left --> CL[/clarify: interrupt/]
  CL --> AC
  AC -- clear or rounds used up --> PS[plan_search]
  PS --> AP[/approve_plan: interrupt/]
  AP -- reject with feedback --> PS
  AP -- approve or edit --> FA[fetch_agent]
  FA -- tool call --> TL[tools: search_jobs]
  TL --> FA
  FA -- done --> DD[dedupe_filter]
  DD --> CE{check_enough}
  CE -- too few and retries left --> BS[broaden_search]
  BS --> FA
  CE -- enough or out of retries --> AB[analyze_batch x N via Send]
  AB --> MA[merge_analysis]
  MA --> WB[write_brief]
  WB --> SP[save_preferences]
  SP --> E((end))
```

| Node | Job | Model |
| --- | --- | --- |
| `load_preferences` | Reads remembered preferences (currency, remote) for this user from the Store | none |
| `intake` | Normalises the request and applies remembered preferences | none |
| `assess_clarity` | Structured verdict: in scope or not, clear or not, ambiguities, up to three questions, default assumption. An out-of-scope request (a general question, a request for writing or code, instructions aimed at the assistant) stops the run with an `out_of_scope` error before anything is searched | fast |
| `clarify` | `interrupt()` with the questions; on resume stores the answers | none |
| `plan_search` | Structured `SearchPlan` (title variants, country, location, window, target size) | strong |
| `approve_plan` | `interrupt()` with the plan; resume carries approve, edit or reject plus feedback | none |
| `fetch_agent` and `tools` | Tool-calling loop around `search_jobs`; capped at six rounds | strong (tool calling) |
| `dedupe_filter` | Removes duplicates and postings whose title does not match the request | none |
| `check_enough` | Decides to analyse, broaden (twice at most) or continue with what exists | none |
| `broaden_search` | Asks the model for a wider plan (more title variants, longer window); falls back to a fixed rule if the model fails | fast |
| `analyze_batch` | One parallel worker per batch of about 50 postings; extracts skills and pay | fast |
| `merge_analysis` | Merges worker output and computes `MarketStats` deterministically | none |
| `write_brief` | Drafts the brief from the facts, checks every number, retries once, falls back to a template | strong |
| `save_preferences` | Writes preferences back to the long-term Store | none |

## State

`AgentState` (`server/app/graph/state.py`) is a `TypedDict`. Fields with a reducer are merged when several writers touch them; the rest are overwritten by the last writer.

| Field | Reducer | Written by | Why |
| --- | --- | --- | --- |
| `request`, `user_id`, `preferences` | overwrite | intake | The user's ask and remembered context |
| `clarity` | overwrite | assess_clarity | Drives the clarify branch |
| `qa_log` | append | clarify | Every question and answer, shown in the run notes |
| `clarify_rounds` | overwrite | clarify | Caps the loop at two pauses |
| `plan`, `plan_decision`, `plan_rounds` | overwrite | plan_search, approve_plan | Current plan and the user's verdict |
| `messages` | `add_messages` | fetch_agent, tools | Only the tool loop uses it, so the rest of the state stays clean |
| `raw_postings`, `search_log` | append | tools | Repeated fetches and broadening accumulate |
| `market_total` | overwrite | tools | Total matches the API reports for the main query |
| `postings`, `n_duplicates_removed` | overwrite | dedupe_filter | Candidates after cleaning |
| `retries` | overwrite | broaden_search | Caps broadening at two |
| `fetch_blocked` | overwrite | tools | API budget exhausted: stop fetching |
| `batch_results` | append | analyze_batch (parallel) | Fan-in from the `Send` workers |
| `stats` | overwrite | merge_analysis | The deterministic numbers |
| `brief`, `brief_markdown` | overwrite | write_brief | Final output |
| `warnings`, `assumptions` | append | any | Surfaced in the run notes |

## Human in the loop

Both pauses use `interrupt()`. The checkpointer saves the state keyed by `thread_id`, the API stream ends with an `interrupt` event, and a later `POST /api/runs/{id}/resume` continues with `Command(resume=value)`. On resume LangGraph re-executes the interrupted node from its top, so `clarify` and `approve_plan` do nothing with side effects before the `interrupt()` call.

- **Clarify** is capped at two rounds. If the user skips, the agent proceeds with the stated default assumption and records it.
- **Plan approval** accepts three decisions. *Approve* continues. *Edit* replaces the plan (the editable parts are title variants, location, window and target size). *Reject* sends feedback back to `plan_search`, capped at three drafts.

## Numbers and confidence

| Quantity | Rule |
| --- | --- |
| Disclosed pay | Postings with both bounds, annual, converted to the request currency; Adzuna-predicted salaries (`salary_is_predicted`) are excluded; outliers beyond the plausible range are dropped and counted |
| Salary band | 25th to 75th percentile, median shown; the midpoint of each posting's range is used |
| Confidence | High: n of 30 or more (and, for pay, IQR within 60% of the median). Medium: 10 to 29, or mixed evidence. Low: fewer than 10 |
| Hiring outlook | Score 0 to 8 from four signals worth 0 to 2 each: volume (1,000+ matches = 2, 100+ = 1), competition (distinct employers over postings: 0.6+ = 2, 0.35+ = 1), requirements (skills named in 25% or more of postings: 6+ = 2, 3+ = 1), freshness (share of dated postings within 30 days: 0.8+ = 2, 0.5+ = 1). 0 to 2 Favourable, 3 to 5 Competitive, 6 to 8 Hard to fill. The model writes only the one-line reason |
| Number check | Every number in the brief text must appear in the computed facts; otherwise one corrective retry, then a warning in the run notes |

## Structured output and failure handling

`ainvoke_structured` (`app/services/structured.py`) wraps every model call that must return a schema: primary model, then a repair retry with the validation error pasted back, then the fallback model. A spend tracker raises `LLMBudgetExceeded` once the estimated cost reaches `LLM_HARD_CAP_USD`; that error is never retried. If the brief cannot be written, a deterministic template brief is produced from the same facts.

Reuse across runs: `analyze_batch` first looks each posting up in an on-disk extraction cache keyed by the posting text, requested role, title variants, model and a hash of the extraction prompt, and sends only the misses to the model. Changing any of those invalidates the entry, so a stale extraction is never reused. Finished briefs are written to disk when a run completes and the client keeps its own copy.

Job API access has three layers: a disk cache keyed by request hash (always checked first), a per-run call cap, and a persistent lifetime cap. A blocked fetch sets `fetch_blocked` and the graph carries on with what it has.

## Extras implemented

| Extra | Where |
| --- | --- |
| Second pause (plan approval) | `approve_plan` |
| Parallel batches | `Send("analyze_batch", ...)` in `routing.make_route_after_check` |
| Retry and fallback model | `ainvoke_structured` |
| Long-term memory | `InMemoryStore` read in `load_preferences`, written in `save_preferences` |
| Streaming UI | SSE events `run`, `node`, `interrupt`, `brief`, `done`, `error` |

## API

| Method and path | Purpose |
| --- | --- |
| `POST /api/runs` | Start a run; streams SSE events until the run finishes or pauses |
| `POST /api/runs/{thread_id}/resume` | Resume a paused run with `{"value": ...}`; streams the rest |
| `GET /api/runs/{thread_id}` | Current state of a run |
| `GET /api/briefs?user_id=` | Summaries of the user's recent finished briefs, newest first |
| `GET /api/briefs/{id}` | One saved brief with its Markdown and statistics |
| `GET /api/preferences/{user_id}` | Remembered preferences |
| `GET /api/graph` | The compiled graph's real nodes and edges; the UI draws them on the `/graph` page and live during a run |
| `GET /api/budget`, `GET /api/health` | Usage counters and server status |

Errors use one envelope: `{"error": {"code": "...", "message": "..."}}`. The two POST endpoints honour `DEMO_PASSCODE`, a per-visitor rate limit, an hourly allowance of runs per visitor and a cap on runs executing at once. Request bodies and every free-text field have length limits, so one request cannot carry a large prompt. Together with the spend cap and the job API call budget, a stranger with the URL can cost at most the remaining budget, and only with the passcode.
