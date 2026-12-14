# Talent Market Scout

A human-in-the-loop agent that turns a hiring request ("Data Analyst, Bangalore") into an evidence-backed talent market brief: how many postings exist, what they pay, which skills they ask for and how hard the role is to fill. Every number in the brief is computed in code from real job postings and tagged with how much evidence stands behind it.

| | |
| --- | --- |
| **Live demo** | https://joveo-assignment-sage.vercel.app |
| **API** (Render) | https://talent-scout-api-0h5h.onrender.com ([health check](https://talent-scout-api-0h5h.onrender.com/api/health)) |
| **Repository** | https://github.com/codedpool/joveo-assignment |
| **Demo walkthrough** (3 min) | https://youtu.be/13FY6iWhkFE (also playing below) |

https://github.com/user-attachments/assets/0b666463-f6a4-440a-880d-ed1513b30b18

The API runs on a free Render instance that sleeps when idle, so the first visit takes about a minute to wake it; the page explains this while it waits. A passcode is required, to protect the API budget, and is given with the submission, either to type into the box at the top or as a link ending in `/?code=...`, which fills it in and then removes it from the address bar.

Built with **LangGraph + LangChain** (Python, FastAPI) and a **Next.js** client. Job data comes from the Adzuna API; the language model is OpenAI (`gpt-6` family).

```mermaid
flowchart LR
  A[load_preferences] --> B[intake] --> C{assess_clarity}
  C -- unclear --> D[/clarify: pause 1/] --> C
  C -- clear --> E[plan_search] --> F[/approve_plan: pause 2/]
  F -- rejected --> E
  F -- approved or edited --> G[fetch_agent]
  G <--> T[tools: search_jobs]
  G --> H[dedupe_filter] --> I{check_enough}
  I -- too few --> J[broaden_search] --> G
  I -- enough --> K[analyze_batch x N in parallel] --> L[merge_analysis] --> M[write_brief] --> N[save_preferences]
```

## What the agent does

1. **Reads the request** and judges whether it is clear enough to search.
2. **Asks the user** one to three questions when it is not (pause 1). "Engineer, Texas" triggers this; "Data Analyst, Bangalore" does not.
3. **Drafts a search plan** (title variants, location, date window) and **shows it for approval** (pause 2). The user can approve, edit or reject with feedback.
4. **Fetches postings** through a tool-calling agent loop, de-duplicates them and checks there are enough. If not, it broadens the search (at most twice).
5. **Analyses postings in parallel batches** (LangGraph `Send`), extracting skills and pay from each.
6. **Computes the statistics in code**: salary median and IQR, skill counts, employer concentration, freshness, a rule-based hiring outlook.
7. **Writes the brief**, then a number checker flags any figure in the prose that is not in the computed facts.

The language model extracts and writes. It never does arithmetic.

## The graph

The diagram above is also drawn by the app itself, from the compiled LangGraph rather than a hand-made picture:

- **The graph page** (`/graph` in the client) shows how the agent is wired: 15 nodes, the two pauses, the two decisions, the tool loop and the parallel analysis fan-out. The node and edge list comes from `GET /api/graph`, which reads it off `graph.get_graph()`, so the page cannot drift from the code.
- **Live view** (the "Show the graph" toggle on the home page) draws the same graph during a run. Nodes light up as they execute, the active one pulses, a pause shows as "waiting", and each node carries a visit count, so you can see `assess_clarity` run twice after a clarifying answer or `analyze_batch` run once per batch.

Node-by-node detail and the state schema are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Run it locally

Requirements: Python 3.12, Node 20+, an OpenAI key and an Adzuna app id/key.

```bash
cp .env.example .env            # fill in the keys; never commit this file

# backend
cd server
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000

# frontend (second terminal)
cd client
npm install
npm run dev                      # http://localhost:3000
```

The client reads the API address from `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).

### Terminal runner

```bash
cd server
python scripts/run_cli.py "Data Analyst" "Bangalore" --live --out ../samples/run1
printf 'Software Engineer\nAustin, Texas\n\n' | python scripts/run_cli.py "Engineer" "Texas" --live
```

Pauses read from stdin, so answers can be piped in. Without `--live` the runner uses cached responses only and cannot spend any API calls.

### Tests

```bash
cd server
pytest -q            # unit, graph and API tests; no network, no API key needed
ruff check . && mypy app
cd ../client && npm run lint && npm run build
```

## Configuration

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | OpenAI key |
| `MODEL_FAST`, `MODEL_STRONG`, `MODEL_FALLBACK` | Extraction and clarity checks / planning, tool calls and the brief / retry model |
| `LLM_HARD_CAP_USD` | Estimated spend at which all model calls stop |
| `LLM_SPEND_ALREADY_USED_USD` | Seeds the spend counter on hosts with an ephemeral disk |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Jobs API credentials |
| `JOBS_MODE` | `live` may call Adzuna (the disk cache is always checked first); `cache_only` never touches the network |
| `ADZUNA_HARD_CAP`, `MAX_CALLS_PER_RUN` | Lifetime and per-run limits on real API calls |
| `ADZUNA_CALLS_ALREADY_USED` | Seeds the call counter on hosts with an ephemeral disk |
| `CLIENT_ORIGIN` | Allowed CORS origin |
| `RATE_LIMIT_PER_MINUTE`, `MAX_RUNS_PER_CLIENT_PER_HOUR`, `MAX_CONCURRENT_RUNS` | Per-visitor request and run allowances, and how many runs may execute at once |
| `TRUSTED_PROXY_HOPS` | Reverse proxies in front of the API (1 on Render), so limits apply per visitor and not to the proxy |
| `DEMO_PASSCODE` | When set, the API requires it in the `X-Demo-Passcode` header (use on any public deploy) |

Model choice, measured costs and the spend tracker are in [docs/MODELS_AND_COST.md](docs/MODELS_AND_COST.md).

## What is saved, and where

| What | Where | Survives |
| --- | --- | --- |
| Raw job API responses | `server/.cache/adzuna/` | Server restarts (not an ephemeral disk reset) |
| Model extractions, one per posting | `server/.cache/extractions/` | Same. Reused only when the posting text, role, titles, model and prompt are all unchanged |
| Finished briefs | `server/.cache/briefs/` (latest 60) | Same. Listed at `GET /api/briefs`, opened at `GET /api/briefs/{id}` |
| Finished briefs (last 8) | The browser's local storage | Refreshes, server restarts and redeploys |
| The run in progress | The tab's session storage | A refresh while paused at a question or plan |
| API and spend counters | `server/.cache/*.json` | Same as the cache |

A repeat search costs no job API calls and a repeat analysis costs far fewer model calls. On a host with an ephemeral disk (Render's free tier) the server-side files are lost on restart, which is why the browser keeps its own copy of finished briefs.

## Guardrails and spend protection

The agent is meant for a public URL with a small budget, so it is limited on three sides: who can start a run, how much a run can cost, and what it will talk about.

| Risk | Guard | Where |
| --- | --- | --- |
| Strangers using the key | `DEMO_PASSCODE` is required to start or resume a run when set | `api/security.py` |
| Floods | Per-visitor request limit (`RATE_LIMIT_PER_MINUTE`), per-visitor hourly run allowance (`MAX_RUNS_PER_CLIENT_PER_HOUR`), and a cap on runs executing at once (`MAX_CONCURRENT_RUNS`). Slots expire on their own, so a dropped connection cannot lock the service | `api/security.py`, `api/routes.py` |
| One proxy hiding every visitor | Behind `TRUSTED_PROXY_HOPS` proxies the visitor is the address the nearest proxy added, not a forgeable header | `client_key` |
| Big prompts | Length limits on every free-text field, a 16 KB body limit and a limit on the size of an answer to a pause | `schemas/`, `main.py` |
| Model spend | Estimated cost is tracked per call and every model call stops at `LLM_HARD_CAP_USD`. The counter can be seeded with `LLM_SPEND_ALREADY_USED_USD` because a restart wipes a free host's disk | `services/spend.py` |
| Job API spend | Real calls are capped for life (25) and per run (4). Cached responses never count | `services/jobs/budget.py` |
| Repeat cost | Each posting's extraction is cached, so repeating a search costs far fewer model calls | `services/extraction_cache.py` |
| Off-topic use | The first step decides whether the text is a job in a place. General questions, requests for writing or code, and instructions aimed at the assistant stop the run with an `out_of_scope` message before anything is searched | `graph/nodes/assess_clarity.py` |
| Prompt injection | Every prompt treats the request, the user's answers and the postings as data, and the outputs are fixed schemas, not free text | `prompts/common.py` |

None of this replaces a limit at the provider. Set a monthly spend limit on the OpenAI project itself: it is the one cap a server restart cannot reset.

## Sample runs

| Run | Request | Pauses | Folder |
| --- | --- | --- | --- |
| Clear | Data Analyst, Bangalore | plan approval only | [samples/run1_data-analyst-bangalore](samples/run1_data-analyst-bangalore) |
| Ambiguous | Engineer, Texas | clarify (2 questions), then plan approval | [samples/run2_engineer-texas](samples/run2_engineer-texas) |

Each folder has `brief.json`, `brief.md` and `questions.json` (every pause shown to the user and the answers given).

## Documentation

- [Architecture and state](docs/ARCHITECTURE.md)
- [Write-up](docs/WRITEUP.md)
- [Models and cost](docs/MODELS_AND_COST.md)

## Deployment

- **Backend (Render):** `render.yaml` at the repo root defines the web service (root `server`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Set the secrets in the dashboard, set `JOBS_MODE=live`, `CLIENT_ORIGIN` to the Vercel URL, and **always set `DEMO_PASSCODE`** so strangers cannot spend the API budgets. Set `ADZUNA_CALLS_ALREADY_USED` and `LLM_SPEND_ALREADY_USED_USD` to what has already been spent, because the counter files do not survive a restart, and also set a monthly spend limit on the OpenAI project itself, which is the one cap that no server restart can reset.
- **Frontend (Vercel):** import the repo, set the root directory to `client`, and set `NEXT_PUBLIC_API_URL` to the Render URL.

Free Render instances sleep when idle, so the first request can take up to a minute. Opening the site is itself the wake-up call: the client pings `/api/health` on load and keeps retrying every few seconds. After two quiet seconds it shows a toast explaining that the demo runs on a free instance that is starting up (with a running timer), keeps the request form usable but locks the button ("Waiting for the server"), then confirms "The server is ready" and unlocks. If the server has not answered after four minutes it offers a retry, and it tries again when the tab regains focus.

## Known limitations

- **Scope is guarded by a model judgement, not a proof.** The first step declines anything that is not a job title in a place, and every prompt treats request, answers and postings as data rather than instructions. The agent also has no free-text answer path: its outputs are fixed schemas and a brief built from computed facts. A determined prompt injection could still bend wording in the brief's prose, though not its numbers.
- **Pay is thinly disclosed.** Adzuna marks many salaries as its own estimates; those are excluded, so pay statistics often rest on few postings. The brief says so and lowers its confidence tag. In the Bangalore sample only 4 of 42 postings disclosed pay.
- **Skill counts are a lower bound.** Adzuna returns roughly 500 characters of each description, so skills mentioned later in a posting are missed.
- **Employer-specific skills can surface.** When one employer posts many near-identical roles, its product names can rank as skills (the Texas sample shows this).
- **The hiring outlook is a heuristic**: a score over volume, competition, requirement load and freshness, not a forecast. The thresholds are documented in the architecture doc.
- **Paused runs live in memory.** The checkpointer and the long-term preference store reset when the server restarts, so a run paused at that moment cannot be resumed; the UI says so and offers to start again (the search itself is cached, so this is quick). Finished briefs are not affected, see below.
- **One data source, one country per search.** No cross-source verification.
