"""Render a `MarketBrief` as readable Markdown."""

from __future__ import annotations

from app.schemas.brief import MarketBrief
from app.services.analytics.facts import format_money

MIN_POSTINGS_FOR_BAND = 3


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(brief: MarketBrief) -> str:
    notes = brief.run_notes
    req = notes.request
    title = f"{req.get('role', 'Role')} in {req.get('location', 'location')}"
    rec, band, outlook = (
        brief.recommendations,
        brief.recommendations.salary_band,
        brief.hiring_outlook,
    )

    lines = [f"# Talent market brief: {title}", "", "## Summary", "", brief.summary, ""]
    lines += [
        f"**Hiring outlook: {outlook.label}** (confidence: {outlook.confidence}). {outlook.reason}",
        "",
        "## Insights",
        "",
        "| Insight | Confidence | Postings behind it |",
        "| --- | --- | --- |",
    ]
    for i in brief.insights:
        lines.append(f"| {_cell(i.text)} | {i.confidence} | {i.n_postings} |")
    lines += [
        "",
        "_Confidence: High means strong evidence from many postings; Medium means "
        "partial or mixed evidence, share with a caveat; Low means thin evidence, "
        "directional only._",
        "",
        "## Recommendations",
        "",
    ]
    lines.append(f"- **Suggested job title:** {rec.suggested_title}")
    if band.median is not None and band.n_postings >= MIN_POSTINGS_FOR_BAND:
        low, med, high = (
            format_money(v, band.currency) for v in (band.low, band.median, band.high)
        )
        lines.append(
            f"- **Salary band (per {band.period}):** {low} to {high}, median {med} "
            f"(confidence: {band.confidence}, based on {band.n_postings} postings with pay)"
        )
    elif band.median is not None:
        lines.append(
            f"- **Salary band:** not enough disclosed pay to recommend a band; only "
            f"{band.n_postings} posting(s) listed pay (one example: "
            f"{format_money(band.median, band.currency)} per {band.period}, confidence: "
            f"{band.confidence})"
        )
    else:
        lines.append("- **Salary band:** no usable pay data in the postings, so no band is given")
    lines.append(f"- **Lead the job description with:** {', '.join(rec.top_skills)}")

    lines += ["", "## Run notes", ""]
    lines.append(f"- **Request:** {', '.join(f'{k}: {v}' for k, v in req.items() if v)}")
    if notes.questions_and_answers:
        lines.append("- **Questions asked and answers given:**")
        lines += [f"  - {qa.question} -> {qa.answer}" for qa in notes.questions_and_answers]
    else:
        lines.append("- **Questions asked:** none, the request was clear")
    if notes.plan:
        p = notes.plan
        lines.append(
            f"- **Search:** {', '.join(p.title_variants)} in {p.location or p.country.upper()} "
            f"({p.country.upper()}), last {p.max_days_old} days"
        )
    lines.append(
        f"- **Postings:** {notes.postings_fetched} fetched, {notes.duplicates_removed} "
        f"duplicates removed, {notes.postings_analysed} analysed; "
        f"{notes.broaden_retries_used} broadening retries"
    )
    if notes.assumptions:
        lines.append("- **Assumptions:**")
        lines += [f"  - {a}" for a in notes.assumptions]
    if notes.warnings:
        lines.append("- **Warnings:**")
        lines += [f"  - {w}" for w in notes.warnings]
    if notes.models_used:
        lines.append(f"- **Models:** {', '.join(notes.models_used)}")
    return "\n".join(lines) + "\n"
