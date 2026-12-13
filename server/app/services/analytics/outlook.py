"""Hiring outlook: a transparent score over four demand-side signals.

We only observe postings, not the candidate pool, so this is a heuristic about *competition for
talent*, not a forecast. Each signal scores 0-2; total 0-8:

    volume        market_total (or postings fetched) >= 1000 -> 2, >= 100 -> 1, else 0
    competition   distinct employers / postings        >= 0.6 -> 2, >= 0.35 -> 1, else 0
    requirements  skills named in >= 25% of postings    >= 6 -> 2, >= 3 -> 1, else 0
    freshness     share of dated postings <= 30 days    >= 0.8 -> 2, >= 0.5 -> 1, else 0

    0-2 Favourable   3-5 Competitive   6-8 Hard to fill
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.analysis import MarketStats
from app.schemas.brief import OutlookLabel

MIN_POSTINGS_FOR_COMPETITION = 5
SKILL_SHARE_CUTOFF = 0.25


@dataclass
class OutlookResult:
    label: OutlookLabel
    score: int
    signals: dict[str, str] = field(default_factory=dict)


def _tier(value: float, high: float, mid: float) -> int:
    return 2 if value >= high else 1 if value >= mid else 0


def compute_outlook(stats: MarketStats) -> OutlookResult:
    d = stats.demand
    volume = d.market_total if d.market_total is not None else d.n_postings
    volume_pts = _tier(volume, 1000, 100)

    diversity = d.distinct_employers / d.n_postings if d.n_postings else 0.0
    competition_pts = (
        _tier(diversity, 0.6, 0.35) if d.n_postings >= MIN_POSTINGS_FOR_COMPETITION else 0
    )

    core_skills = sum(1 for sk in stats.skills.top_skills if sk.share >= SKILL_SHARE_CUTOFF)
    requirements_pts = _tier(core_skills, 6, 3)

    fresh = d.n_last_30_days / d.n_with_date if d.n_with_date else 0.0
    freshness_pts = _tier(fresh, 0.8, 0.5)

    score = volume_pts + competition_pts + requirements_pts + freshness_pts
    label: OutlookLabel = (
        "Hard to fill" if score >= 6 else "Competitive" if score >= 3 else "Favourable"
    )
    signals = {
        "volume": f"{volume} matching postings in the search window ({volume_pts}/2)",
        "competition": (
            f"{d.distinct_employers} distinct employers across {d.n_postings} postings "
            f"({competition_pts}/2)"
        ),
        "requirements": (
            f"{core_skills} skills required by 25%+ of postings ({requirements_pts}/2)"
        ),
        "freshness": (
            f"{fresh:.0%} of dated postings are from the last 30 days ({freshness_pts}/2)"
        ),
    }
    return OutlookResult(label=label, score=score, signals=signals)
