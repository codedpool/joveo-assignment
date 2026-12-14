# Talent Market Scout: write-up

## What it is

A LangGraph agent that takes a hiring request and returns a talent market brief a client-facing consultant can use: posting volume, a salary band, the skills to lead a job ad with, and a hiring outlook, each tagged High, Medium or Low confidence with the number of postings behind it. It runs behind a FastAPI service and a Next.js client that shows the agent's progress live, and it is deployed (Vercel and Render free tiers; links in the README).

## Architecture

The graph has fifteen nodes (diagram in `docs/ARCHITECTURE.md`). The state is a typed dictionary; lists that several writers touch (`raw_postings`, `batch_results`, `qa_log`, `warnings`) use append reducers, and everything else is overwritten. Control flow is deliberate: a conditional edge after the clarity check, one after plan approval, one after the "enough postings?" check, and a `Send` fan-out that analyses postings in parallel batches of about 50 and merges them. A small long-term memory (a LangGraph `Store`) remembers a user's preferred currency and country between runs, and a failed model call never loses work: extractions are cached per posting, so a repeat run costs a fraction of the first.

One decision shaped the rest: **the model never does arithmetic.** It reads postings and extracts skills and pay, and it writes the prose. Medians, quartiles, skill counts, confidence tags and the outlook label are computed by ordinary functions. That makes "every number traces back to postings" a property I can test rather than hope for, and a number checker compares every figure in the written brief against the computed facts before it ships.

## Human in the loop

There are two pauses, both built on `interrupt()` with a checkpointer. First, if the request is ambiguous the agent asks one to three specific questions; "Data Analyst, Bangalore" goes straight through while "Engineer, Texas" asks which kind of engineer and which part of Texas. Second, before any search it shows the plan (titles, location, window) and the user can approve, edit or reject with feedback. Skipping a question is allowed: the agent states its default assumption and records it in the run notes. Pause counts are capped so the agent cannot nag forever. Resuming works because the checkpointer keeps the run under its thread id: the client posts the answer to that thread and the server continues with `Command(resume=answer)`. The paused node runs again from its top, so nothing with side effects sits above the `interrupt()` call.

## Guardrails

The URL is public and the budget is small, so the first step also decides whether the text is a job in a place the job data covers. Questions, requests for writing or code, and instructions hidden in the text are declined before anything is searched, and so are countries Adzuna does not serve (the planner used to quietly search Lagos in South Africa). All prompts treat request, answers and postings as data. A passcode, per-visitor and concurrent-run limits, size limits and hard caps on model and job-API spend sit around that.

## Failure modes, honestly

- **Pay data is sparse.** Adzuna fills many salary fields with its own estimates. I exclude those, which leaves few real figures: 4 of 42 postings in the Bangalore sample. The brief reports a Low-confidence band instead of a confident-looking one.
- **Skill counts are lower bounds.** The API returns about 500 characters of each description.
- **Keyword noise.** A first Bangalore run matched structural engineers for "Data Analyst" (20 of 100 relevant). Restricting matching to titles and adding a relevance filter raised it to 42 relevant of 62.
- **Employer vocabulary leaks into skills.** One large employer's repeated postings made a product name the top skill in the Texas sample. I left it visible rather than hiding it.
- **The outlook is a rule-based score, not a forecast.** The model only phrases the reason.
- **Model and quota failures.** Structured calls go primary model, then a repair retry with the validation error, then a fallback model. If the brief still cannot be produced, a template brief is built from the same facts. API budgets (25 job calls in total, a dollar cap on model spend) stop the run cleanly and say so.
- **The scope check is a model judgement, not a proof.** It sometimes over-declines (an unusual but real job title) and a determined prompt injection could still bend the wording of the brief's prose, though not its numbers.
- **No currency conversion.** Pay stays in the job market's currency and the brief says so if you asked for another.
- **Paused runs live in memory** (checkpointer), so a run paused at the moment of a server restart cannot be resumed. Finished briefs are saved to disk and in the browser, so they are not lost.

## What I would do next

Persist checkpoints and the preference store in Postgres so pauses survive deploys; convert currencies on request; add a second job source to cross-check volumes and pay; fetch full descriptions for the postings that matter to improve skill coverage; add an evaluation set of requests with hand-checked briefs, including off-topic and injection cases for the scope check; and let the user compare two markets side by side.
