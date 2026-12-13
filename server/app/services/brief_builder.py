"""Turn the model's narrative plus measured stats into the final `MarketBrief`.

Everything quantitative (counts, confidence, salary band, outlook label) comes from code.
The model only contributes wording, and its skill picks are checked against the real counts.
"""

from __future__ import annotations

from app.schemas.analysis import MarketStats
from app.schemas.brief import (
    Basis,
    DraftBrief,
    DraftInsight,
    Insight,
    MarketBrief,
    Outlook,
    Recommendations,
    RunNotes,
    SalaryBand,
)
from app.services.analytics.confidence import evidence_for
from app.services.analytics.facts import format_money
from app.services.analytics.outlook import OutlookResult

MIN_TOP_SKILLS = 3


def example_ids(basis: Basis, stats: MarketStats) -> list[str]:
    """Posting ids that illustrate the insight (only skills carry specific ids)."""
    if basis == "skills" and stats.skills.top_skills:
        return stats.skills.top_skills[0].posting_ids
    return []


def choose_skills(proposed: list[str], stats: MarketStats, limit: int = 6) -> list[str]:
    """Keep the model's picks that really are top skills; top up from the counts."""
    real = {s.skill.lower(): s.skill for s in stats.skills.top_skills}
    chosen: list[str] = []
    for name in proposed:
        canonical = real.get(name.strip().lower())
        if canonical and canonical not in chosen:
            chosen.append(canonical)
    for s in stats.skills.top_skills:
        if len(chosen) >= max(MIN_TOP_SKILLS, min(len(proposed), limit)):
            break
        if s.skill not in chosen:
            chosen.append(s.skill)
    return chosen[:limit]


def assemble_brief(
    draft: DraftBrief,
    stats: MarketStats,
    outlook: OutlookResult,
    run_notes: RunNotes,
) -> MarketBrief:
    insights: list[Insight] = []
    for item in draft.insights:
        ev = evidence_for(item.basis, stats)
        insights.append(
            Insight(
                text=item.text.strip(),
                basis=item.basis,
                confidence=ev.confidence,
                n_postings=ev.n_postings,
                confidence_reason=ev.reason,
                example_posting_ids=example_ids(item.basis, stats),
            )
        )
    sal = stats.salary
    sal_ev = evidence_for("salary", stats)
    band = SalaryBand(
        low=sal.p25,
        median=sal.median,
        high=sal.p75,
        currency=sal.currency,
        period=sal.period,
        confidence=sal_ev.confidence,
        n_postings=sal.n_used,
    )
    demand_ev = evidence_for("demand", stats)
    return MarketBrief(
        summary=draft.summary.strip(),
        insights=insights,
        recommendations=Recommendations(
            suggested_title=draft.suggested_title.strip(),
            salary_band=band,
            top_skills=choose_skills(draft.top_skills_to_lead_with, stats),
        ),
        hiring_outlook=Outlook(
            label=outlook.label,
            reason=draft.outlook_reason.strip(),
            confidence=demand_ev.confidence,
            signals=outlook.signals,
        ),
        run_notes=run_notes,
    )


def deterministic_draft(
    stats: MarketStats,
    outlook: OutlookResult,
    titles: list[dict],
    role: str,
    location: str,
) -> DraftBrief:
    """Template-written narrative, used when no model output can be obtained."""
    d, s, k = stats.demand, stats.salary, stats.skills
    parts = [
        f"Found {d.n_postings} relevant postings for {role} in {location}, "
        f"{d.n_last_30_days} of them in the last 30 days, from {d.distinct_employers} employers."
    ]
    insights: list[DraftInsight] = [
        DraftInsight(
            basis="demand",
            text=f"{d.n_postings} relevant postings were analysed for {role} in {location}.",
        )
    ]
    insights.append(
        DraftInsight(
            basis="recency",
            text=(
                f"{d.n_last_7_days} postings are from the last 7 days and "
                f"{d.n_last_30_days} from the last 30 days."
                if d.n_with_date
                else "Posting dates were not available, so recency could not be assessed."
            ),
        )
    )
    top = d.top_employers[0] if d.top_employers else None
    insights.append(
        DraftInsight(
            basis="employers",
            text=(
                f"The most active employer is {top.name} with {top.postings} postings."
                if top
                else "No employer names were available in the postings."
            ),
        )
    )
    median = format_money(s.median, s.currency)
    if median:
        low, high = format_money(s.p25, s.currency), format_money(s.p75, s.currency)
        parts.append(f"Median advertised pay is {median} per year.")
        insights.append(
            DraftInsight(
                basis="salary",
                text=f"Median pay is {median} per year; the middle 50% earn {low} to {high}.",
            )
        )
    insights.append(
        DraftInsight(
            basis="disclosure",
            text=f"{s.n_disclosed} of {s.n_postings} postings disclose pay.",
        )
    )
    if k.top_skills:
        top3 = ", ".join(sk.skill for sk in k.top_skills[:3])
        insights.append(DraftInsight(basis="skills", text=f"The most requested skills are {top3}."))
    return DraftBrief(
        summary=" ".join(parts),
        insights=insights,
        suggested_title=str(titles[0]["title"]) if titles else role,
        top_skills_to_lead_with=[sk.skill for sk in k.top_skills[:5]] or [role],
        outlook_reason=f"Score {outlook.score}/8 from: " + "; ".join(outlook.signals.values()),
    )
