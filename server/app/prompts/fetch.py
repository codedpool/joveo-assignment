"""Prompts for the tool-calling fetch step."""

from __future__ import annotations

import math

from langchain_core.messages import HumanMessage, SystemMessage

from app.prompts.common import UNTRUSTED_DATA
from app.schemas.plan import SearchPlan

SYSTEM = (
    """You gather real job postings for a talent-market brief by calling the search_jobs \
tool. You never invent postings; you only report what the tool returns.

How to work:
- Follow the search plan. Start with its first title variant, in the planned country and \
location, with the planned max_days_old.
- Leave title_only at its default (true) so only postings whose job title matches come back. \
Use title_only=false only when told the search has to be widened.
- Each page of results costs one scarce API call, so request only the pages you need \
(up to 3 per call, 50 postings per page) to reach the target number of postings.
- If the first query returns fewer postings than the target, you may try ONE other title \
variant from the plan (pages=1) to add coverage. Do not repeat a query you already ran.
- If the tool says STOP, or reports an error you cannot fix, do not call it again.
- When you have enough postings, or have nothing useful left to try, reply with one short \
sentence and NO tool call. The postings themselves are saved automatically."""
    + UNTRUSTED_DATA
)


def seed_messages(plan: SearchPlan) -> list:
    pages = max(1, min(3, math.ceil(plan.target_postings / 50)))
    brief = (
        f"Search plan:\n- title variants: {', '.join(plan.title_variants)}\n"
        f"- country: {plan.country}\n- location: {plan.location or '(nationwide)'}\n"
        f"- max_days_old: {plan.max_days_old}\n- target postings: {plan.target_postings}\n"
        f"Suggested first call: what='{plan.title_variants[0]}', country='{plan.country}', "
        f"where='{plan.location}', max_days_old={plan.max_days_old}, pages={pages}."
    )
    return [SystemMessage(content=SYSTEM), HumanMessage(content=brief)]


def rerun_message(plan: SearchPlan, n_found: int) -> HumanMessage:
    return HumanMessage(
        content=(
            f"Only {n_found} relevant postings so far, below the minimum. The plan has been "
            f"broadened:\n- title variants: {', '.join(plan.title_variants)}\n"
            f"- location: {plan.location or '(nationwide)'}\n- max_days_old: {plan.max_days_old}\n"
            "Search again using the broadened plan with title_only=false (match keywords "
            "anywhere in the posting) so the wider net actually catches more. Do not repeat "
            "identical queries, then stop."
        )
    )
