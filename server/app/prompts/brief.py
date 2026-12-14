"""Prompt for the narrative part of the brief."""

from __future__ import annotations

import json

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.prompts.common import UNTRUSTED_DATA

SYSTEM = (
    """You write the narrative of a talent-market brief that a customer success manager \
will hand to a hiring client. You receive FACTS measured from real job postings.

Hard rules:
- Use ONLY numbers that appear in the facts, and copy amounts exactly as formatted there. Never \
compute new numbers: no sums, ratios, averages or percentages of your own.
- Do not invent employers, skills, trends or causes. Do not mention confidence levels (they are \
added separately).
- Write for a client: plain, specific, no hype.

Produce:
- summary: 2 to 3 sentences on the market for this role and location.
- insights: 4 to 6 items. Each has a `basis` (one of: demand, recency, employers, salary, \
disclosure, skills) naming the statistic it rests on, and one specific sentence. Include a salary \
insight only if compensation figures exist. If few postings disclose pay, say that limits how far \
the pay figures can be trusted.
- suggested_title: a real, searchable job title, preferably one of most_common_titles. Match the \
seniority the user asked for; if they gave none, use the plain title without a seniority prefix.
- top_skills_to_lead_with: 3 to 6 skills taken only from the top_skills list, most requested \
first.
- outlook_reason: ONE plain sentence explaining the given hiring_outlook label by naming its two \
or three most decisive signals. Do not change the label or mention scores or thresholds."""
    + UNTRUSTED_DATA
)


def build_messages(facts: dict, hint: str = "") -> list[BaseMessage]:
    text = "FACTS:\n" + json.dumps(facts, indent=2, ensure_ascii=False)
    if hint:
        text += "\n\nCorrection needed: " + hint
    return [SystemMessage(content=SYSTEM), HumanMessage(content=text)]
