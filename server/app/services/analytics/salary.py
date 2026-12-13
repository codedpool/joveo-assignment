"""Salary statistics in a single currency and period (annual).

Rules (all documented in the brief's assumptions):
* Salaries flagged as *predicted* by the provider are not real disclosures and are ignored.
* A posting's pay is the midpoint of its min and max (or the one value given).
* Adzuna quotes annual pay. Values far too small to be annual are treated as hourly and
  annualised at 2,080 hours; values in the ambiguous band between are dropped as unusable.
* On 8+ data points, values outside 1.5x IQR are dropped as outliers.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.schemas.analysis import SalaryStats
from app.schemas.posting import RawPosting

HOURS_PER_YEAR = 2080
MIN_POINTS_FOR_TRIM = 8
# Smallest plausible annual full-time salary per currency; anything below is not annual pay.
ANNUAL_FLOOR: dict[str, float] = {
    "INR": 60_000, "PLN": 15_000, "BRL": 6_000, "MXN": 40_000, "ZAR": 40_000,
}  # fmt: skip
DEFAULT_ANNUAL_FLOOR = 8_000
HOURLY_DIVISOR = 16  # below floor/16 the number looks like an hourly rate


def percentile(sorted_values: list[float], q: float) -> float:
    """Linear-interpolated percentile (q in 0..1) of an already sorted list."""
    if not sorted_values:
        raise ValueError("empty data")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def _midpoint(p: RawPosting) -> float | None:
    values = [v for v in (p.salary_min, p.salary_max) if v]
    return sum(values) / len(values) if values else None


def _annualise(value: float, currency: str) -> tuple[float | None, bool]:
    """Return (annual value or None if unusable, converted_from_hourly)."""
    floor = ANNUAL_FLOOR.get(currency, DEFAULT_ANNUAL_FLOOR)
    if value >= floor:
        return value, False
    if value < floor / HOURLY_DIVISOR:
        return value * HOURS_PER_YEAR, True
    return None, False


def compute_salary_stats(postings: Sequence[RawPosting], currency: str) -> SalaryStats:
    stats = SalaryStats(currency=currency, period="year", n_postings=len(postings))
    annual: list[float] = []
    for p in postings:
        mid = _midpoint(p)
        if p.salary_is_predicted:
            stats.n_predicted_ignored += 1
            continue
        if mid is None:
            continue
        stats.n_disclosed += 1
        value, converted = _annualise(mid, currency)
        if value is None:
            stats.n_outliers_dropped += 1
            continue
        stats.n_converted += int(converted)
        annual.append(value)

    stats.disclosure_share = round(stats.n_disclosed / len(postings), 4) if postings else 0.0

    if len(annual) >= MIN_POINTS_FOR_TRIM:
        ordered = sorted(annual)
        q1, q3 = percentile(ordered, 0.25), percentile(ordered, 0.75)
        fence = 1.5 * (q3 - q1)
        kept = [v for v in ordered if q1 - fence <= v <= q3 + fence]
        stats.n_outliers_dropped += len(ordered) - len(kept)
        annual = kept

    stats.n_used = len(annual)
    if annual:
        ordered = sorted(annual)
        stats.median = round(percentile(ordered, 0.5), 2)
        stats.p25 = round(percentile(ordered, 0.25), 2)
        stats.p75 = round(percentile(ordered, 0.75), 2)
        stats.minimum, stats.maximum = round(ordered[0], 2), round(ordered[-1], 2)

    stats.assumptions = _assumptions(stats)
    return stats


def _assumptions(s: SalaryStats) -> list[str]:
    notes = [f"Salaries are annual, in {s.currency}, using the midpoint of each posting's range."]
    if s.n_predicted_ignored:
        notes.append(
            f"{s.n_predicted_ignored} posting(s) carried provider-estimated pay, which is not "
            "a real disclosure, so they were excluded."
        )
    if s.n_converted:
        notes.append(f"{s.n_converted} hourly rate(s) were annualised at {HOURS_PER_YEAR} hours.")
    if s.n_outliers_dropped:
        notes.append(f"{s.n_outliers_dropped} implausible or outlying value(s) were dropped.")
    if s.n_used == 0:
        notes.append("No usable salary data was found, so no pay range can be given.")
    return notes
