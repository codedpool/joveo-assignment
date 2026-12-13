"""Prompt for per-posting extraction (one batch of postings per call)."""

from __future__ import annotations

import json

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.schemas.posting import Posting

SYSTEM = """You extract structured facts from job postings for a labour-market analysis. \
Return exactly one extraction per posting, copying its id verbatim.

Fields:
- relevant: true only if the posting is for the requested role, meaning the same kind of work. \
Seniority variants and sensible synonyms of the role count. Different professions do not \
(e.g. "Sales Manager" is not relevant to "Data Analyst"; "Mechanical Engineer" is not relevant \
to "Software Engineer").
- skills: specific skills, tools, technologies or methods that the posting text names \
explicitly (e.g. SQL, Python, Power BI, stakeholder management). Use each skill's common \
canonical name (PostgreSQL, not "postgres"). Never add skills that are not in the text, and \
skip filler such as "team player" or "good communication", and skip generic domain words \
on their own ("analytics", "reporting", "data"). Keep concrete tools, languages, platforms and \
well-defined methods (A/B testing, ETL, data modelling). At most 12.
- seniority: junior, mid, senior or lead, only if stated or clear from the title; else null.
- remote: remote, hybrid or on_site only if stated; else unknown.
- salary_period: the pay period if the description mentions pay (hour, month, year...); else \
unknown.

Descriptions may be cut off; use what is there. Do not skip postings."""


def build_messages(
    postings: list[Posting], role: str, titles: list[str], max_chars: int
) -> list[BaseMessage]:
    payload = {
        "requested_role": role,
        "acceptable_titles": titles,
        "postings": [
            {
                "id": p.id,
                "title": p.title,
                "company": p.company,
                "location": p.location,
                "description": p.description[:max_chars],
            }
            for p in postings
        ],
    }
    return [
        SystemMessage(content=SYSTEM),
        HumanMessage(content="Extract facts for these postings:\n" + json.dumps(payload)),
    ]
