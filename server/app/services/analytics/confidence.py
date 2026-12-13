"""Confidence tags, set in code from evidence size and consistency (never by the LLM).

Thresholds and why:
* n >= 30 is the usual rule of thumb for a stable central estimate; below ~10 a single posting
  can move a median, so evidence that thin is directional only.
* Salary also needs low dispersion: if the middle 50% spans more than 60% of the median, the
  "typical" figure is weak even with many data points.

    High   : n >= 30 (and, for pay, relative IQR <= 0.6)   - safe to share
    Medium : 10 <= n < 30, or n >= 30 with mixed evidence   - share with a caveat
    Low    : n < 10                                         - directional only
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.analysis import MarketStats
from app.schemas.brief import Basis, Confidence

HIGH_N = 30
MEDIUM_N = 10
MAX_RELATIVE_IQR = 0.6


@dataclass(frozen=True)
class Evidence:
    confidence: Confidence
    n_postings: int
    reason: str


def _by_count(n: int, noun: str, mixed: str | None = None) -> Evidence:
    if n >= HIGH_N and mixed is None:
        return Evidence("High", n, f"{n} {noun}, above the {HIGH_N}-posting threshold")
    if n >= HIGH_N:
        return Evidence("Medium", n, f"{n} {noun}, but {mixed}")
    if n >= MEDIUM_N:
        return Evidence("Medium", n, f"{n} {noun}, between {MEDIUM_N} and {HIGH_N - 1}")
    return Evidence("Low", n, f"only {n} {noun}, below {MEDIUM_N}")


def relative_iqr(p25: float | None, p75: float | None, median: float | None) -> float | None:
    if p25 is None or p75 is None or not median:
        return None
    return (p75 - p25) / median


def evidence_for(basis: Basis, stats: MarketStats) -> Evidence:
    """Confidence tag, evidence size and justification for an insight about `basis`."""
    d, s, k = stats.demand, stats.salary, stats.skills
    if basis in ("demand", "recency", "employers"):
        n = d.n_postings
        if basis == "recency" and d.n_with_date < n:
            return _by_count(d.n_with_date, "dated postings")
        return _by_count(n, "relevant postings")
    if basis == "disclosure":
        return _by_count(s.n_postings, "relevant postings")
    if basis == "salary":
        spread = relative_iqr(s.p25, s.p75, s.median)
        mixed = None
        if spread is not None and spread > MAX_RELATIVE_IQR:
            mixed = f"pay is widely spread (middle 50% spans {spread:.0%} of the median)"
        return _by_count(s.n_used, "postings with usable salary", mixed)
    # skills
    return _by_count(k.n_with_skills, "postings naming skills")
