"""Assemble the three dimensions into one `MarketStats`."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from app.schemas.analysis import MarketStats
from app.schemas.posting import PostingExtraction, RawPosting
from app.services.analytics.demand import compute_demand
from app.services.analytics.salary import compute_salary_stats
from app.services.analytics.skills import count_skills


def build_market_stats(
    postings: Sequence[RawPosting],
    extractions: Sequence[PostingExtraction],
    currency: str,
    market_total: int | None = None,
    n_fetched: int = 0,
    n_duplicates_removed: int = 0,
    now: datetime | None = None,
) -> MarketStats:
    """`postings` are the deduplicated candidates; extractions decide which are relevant.

    Postings with no extraction (e.g. a failed batch) are treated as relevant so a flaky
    batch does not silently shrink the sample; they simply contribute no skills.
    """
    verdict = {e.id: e.relevant for e in extractions}
    relevant = [p for p in postings if verdict.get(p.id, True)]
    relevant_ids = {p.id for p in relevant}
    return MarketStats(
        demand=compute_demand(relevant, market_total=market_total, now=now),
        salary=compute_salary_stats(relevant, currency),
        skills=count_skills([e for e in extractions if e.id in relevant_ids]),
        n_relevant=len(relevant),
        n_fetched=n_fetched or len(postings),
        n_duplicates_removed=n_duplicates_removed,
        n_irrelevant_removed=len(postings) - len(relevant),
    )
