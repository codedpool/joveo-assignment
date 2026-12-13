"""Prompts for drafting and broadening the search plan."""

from __future__ import annotations

import json

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.schemas.plan import COUNTRY_CURRENCY, SearchPlan
from app.schemas.prefs import UserPrefs
from app.schemas.request import QA, HiringRequest

COUNTRIES = ", ".join(sorted(COUNTRY_CURRENCY))

PLAN_SYSTEM = f"""You plan a job-board search for a talent-market brief. Output a search plan.

- title_variants: 1 to 4 real job-title phrasings that employers use for this role, most \
specific first (e.g. "Data Analyst", "Business Intelligence Analyst"). Do not include seniority \
words unless the user asked for a level. Never pad with unrelated roles.
- country: the two-letter code of the job market, one of: {COUNTRIES}. Infer it from the \
location (Bangalore -> in, Texas -> us, Manchester UK -> gb). If the location does not reveal \
it, use the user's saved default country if given, else the most likely one.
- location: the place to search inside that country, as a job board expects it (a city or a \
state name, e.g. "Bangalore", "Texas"). Use an empty string only if the user wants nationwide.
- max_days_old: 30 unless the user asked for something else.
- target_postings: 100.
- notes: one short sentence on how you read the request.
Use the user's clarification answers as fact. If feedback on a previous plan is given, change \
the plan to address it."""

BROADEN_SYSTEM = f"""A job search returned too few postings. Produce a broader plan.

Widen in this order, depending on the attempt number:
- Attempt 1: add 2 or 3 alternate or more general title phrasings (synonyms, related titles \
that employers use for the same work) and widen max_days_old to at most 90. Keep the location.
- Attempt 2: also widen the location one level (city -> state or region -> country-wide \
using an empty string), and widen max_days_old to at most 180.
Keep country as one of: {COUNTRIES}. Keep title_variants specific to the same kind of work; do \
not drift into different professions. In notes, say what you widened."""


def build_plan_messages(
    request: HiringRequest,
    qa_log: list[QA],
    prefs: UserPrefs | None,
    previous: SearchPlan | None = None,
    feedback: str = "",
) -> list[BaseMessage]:
    payload: dict = {"request": request.model_dump(exclude_none=True)}
    if qa_log:
        payload["clarification_answers"] = [
            {"question": q.question, "answer": q.answer} for q in qa_log
        ]
    if prefs and prefs.country:
        payload["saved_default_country"] = prefs.country
    if previous is not None and feedback:
        payload["previous_plan"] = previous.model_dump()
        payload["user_feedback_on_previous_plan"] = feedback
    return [
        SystemMessage(content=PLAN_SYSTEM),
        HumanMessage(content="Create the search plan:\n" + json.dumps(payload, indent=2)),
    ]


def build_broaden_messages(
    request: HiringRequest, plan: SearchPlan, attempt: int, n_found: int
) -> list[BaseMessage]:
    payload = {
        "attempt": attempt,
        "request": request.model_dump(exclude_none=True),
        "current_plan": plan.model_dump(),
        "relevant_postings_found": n_found,
    }
    return [
        SystemMessage(content=BROADEN_SYSTEM),
        HumanMessage(content="Broaden this search:\n" + json.dumps(payload, indent=2)),
    ]
