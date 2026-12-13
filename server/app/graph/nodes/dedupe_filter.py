"""Deduplicate everything fetched so far and drop postings whose title is clearly off-role."""

from __future__ import annotations

import math
import re

from app.graph.state import AgentState
from app.schemas.plan import SearchPlan
from app.schemas.posting import Posting, RawPosting
from app.services.dedupe import dedupe

_WORDS = re.compile(r"[a-z0-9+#]+")
_STOP = {
    "and", "the", "for", "with", "jobs", "job", "senior", "junior", "sr", "jr", "lead",
    "principal", "staff", "associate", "trainee", "intern", "internship", "entry", "level",
    "remote", "full", "time", "part", "i", "ii", "iii",
}  # fmt: skip


def _tokens(text: str) -> set[str]:
    return {t for t in _WORDS.findall(text.lower()) if len(t) > 1 and t not in _STOP}


def title_matches(posting: RawPosting, plan: SearchPlan) -> bool:
    """Cheap pre-filter: the title shares at least half the words of some planned title.

    This is deliberately lenient. The LLM makes the final relevance call per posting later.
    """
    title = _tokens(posting.title)
    for variant in plan.title_variants:
        wanted = _tokens(variant)
        if wanted and len(wanted & title) >= math.ceil(len(wanted) / 2):
            return True
    return False


def make_dedupe_filter():
    async def dedupe_filter(state: AgentState) -> dict:
        unique, removed = dedupe(state.get("raw_postings", []))
        plan = state["plan"]
        candidates = [Posting(**p.model_dump()) for p in unique if title_matches(p, plan)]
        return {"postings": candidates, "n_duplicates_removed": removed}

    return dedupe_filter
