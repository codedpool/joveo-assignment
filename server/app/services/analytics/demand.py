"""Demand and volume statistics: how many postings, how fresh, which employers."""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime

from app.schemas.analysis import DemandStats, EmployerCount
from app.schemas.posting import RawPosting

_SUFFIX = re.compile(
    r"\b(pvt|private|ltd|limited|inc|incorporated|llc|llp|corp|corporation|co|plc|gmbh)\b\.?",
    re.IGNORECASE,
)


def normalise_employer(name: str) -> str:
    """Merge 'Acme Pvt. Ltd.' and 'ACME' into one employer key (display keeps first spelling)."""
    cleaned = _SUFFIX.sub("", name)
    return re.sub(r"[^a-z0-9]+", " ", cleaned.lower()).strip()


def compute_demand(
    postings: Sequence[RawPosting],
    market_total: int | None = None,
    now: datetime | None = None,
    top_n: int = 5,
) -> DemandStats:
    now = now or datetime.now(UTC)
    ages: list[float] = []
    for p in postings:
        if p.created is not None:
            created = p.created if p.created.tzinfo else p.created.replace(tzinfo=UTC)
            ages.append(max((now - created).total_seconds() / 86400, 0.0))

    display: dict[str, str] = {}
    counter: Counter[str] = Counter()
    for p in postings:
        if p.company:
            key = normalise_employer(p.company)
            if key:
                display.setdefault(key, p.company.strip())
                counter[key] += 1

    n = len(postings)
    top = counter.most_common(top_n)
    return DemandStats(
        n_postings=n,
        n_last_7_days=sum(a <= 7 for a in ages),
        n_last_30_days=sum(a <= 30 for a in ages),
        n_with_date=len(ages),
        median_age_days=round(statistics.median(ages), 1) if ages else None,
        distinct_employers=len(counter),
        top_employers=[EmployerCount(name=display[k], postings=c) for k, c in top],
        top_employer_share=round(top[0][1] / n, 4) if top and n else 0.0,
        market_total=market_total,
    )
