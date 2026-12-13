"""The 'facts' the brief may talk about, and a check that its numbers come from them.

Money is pre-formatted here so the model copies amounts verbatim instead of converting them.
`unverified_numbers` then flags any number in generated text that is not in the facts.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Sequence

from app.schemas.analysis import MarketStats
from app.schemas.posting import RawPosting
from app.services.analytics.outlook import OutlookResult

SYMBOLS = {"USD": "$", "GBP": "£", "EUR": "€", "INR": "₹", "AUD": "A$", "CAD": "C$"}
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
SMALL_NUMBER_LIMIT = 3  # "top 3", "2 of them" are wording, not claims


def format_money(value: float | None, currency: str) -> str | None:
    if value is None:
        return None
    symbol = SYMBOLS.get(currency, f"{currency} ")
    text = f"{symbol}{value:,.0f}"
    if currency == "INR" and value >= 100_000:
        text += f" ({value / 100_000:.1f} lakh)"
    return text


def top_titles(postings: Sequence[RawPosting], n: int = 5) -> list[dict[str, int | str]]:
    counts = Counter(p.title.strip().lower() for p in postings)
    display = {p.title.strip().lower(): p.title.strip() for p in postings}
    return [{"title": display[t], "postings": c} for t, c in counts.most_common(n)]


def build_facts(
    stats: MarketStats,
    outlook: OutlookResult,
    titles: list[dict[str, int | str]],
    role: str,
    location: str,
) -> dict:
    d, s, k = stats.demand, stats.salary, stats.skills
    pct = lambda x: f"{round(x * 100)}%"  # noqa: E731
    return {
        "role": role,
        "location": location,
        "demand": {
            "relevant_postings": d.n_postings,
            "postings_last_7_days": d.n_last_7_days,
            "postings_last_30_days": d.n_last_30_days,
            "median_posting_age_days": d.median_age_days,
            "total_matches_reported_by_job_board": d.market_total,
            "distinct_employers": d.distinct_employers,
            "top_employers": [{"name": e.name, "postings": e.postings} for e in d.top_employers],
            "top_employer_share": pct(d.top_employer_share),
            "most_common_titles": titles,
        },
        "compensation": {
            "currency": s.currency,
            "period": "per year",
            "postings_with_disclosed_pay": s.n_disclosed,
            "share_of_postings_disclosing_pay": pct(s.disclosure_share),
            "postings_used_for_pay_stats": s.n_used,
            "median": format_money(s.median, s.currency),
            "middle_50_percent_low": format_money(s.p25, s.currency),
            "middle_50_percent_high": format_money(s.p75, s.currency),
        },
        "skills": {
            "postings_analysed": k.n_postings_analysed,
            "postings_naming_skills": k.n_with_skills,
            "top_skills": [
                {"skill": sk.skill, "postings": sk.postings, "share": pct(sk.share)}
                for sk in k.top_skills[:10]
            ],
        },
        "hiring_outlook": {"label": outlook.label, "signals": outlook.signals},
    }


def _numbers(text: str) -> set[float]:
    out: set[float] = set()
    for raw in _NUMBER.findall(text):
        try:
            out.add(float(raw.replace(",", "")))
        except ValueError:
            continue
    return out


def unverified_numbers(text: str, facts: dict) -> list[float]:
    """Numbers in `text` that do not appear in `facts` (1% tolerance; tiny numbers ignored)."""
    allowed = _numbers(json.dumps(facts, ensure_ascii=False))
    bad: list[float] = []
    for n in sorted(_numbers(text)):
        if n <= SMALL_NUMBER_LIMIT or 1900 <= n <= 2100:  # small counts and years are wording
            continue
        if not any(abs(n - a) <= max(0.01 * a, 0.05) for a in allowed):
            bad.append(n)
    return bad
