from datetime import timedelta

import pytest

from app.schemas.analysis import MarketStats, SalaryStats, SkillCount
from app.services.analytics.confidence import evidence_for
from app.services.analytics.demand import compute_demand, normalise_employer
from app.services.analytics.market import build_market_stats
from app.services.analytics.outlook import compute_outlook
from app.services.analytics.salary import compute_salary_stats, percentile
from app.services.analytics.skills import canonical_name, count_skills
from app.services.dedupe import dedupe
from tests.conftest import NOW, make_extraction, make_posting


# ---- dedupe ---------------------------------------------------------------------------------
def test_dedupe_by_id_and_by_content_keeps_newest():
    old = make_posting(1, title="Data Analyst", company="Acme", created=NOW - timedelta(days=10))
    new = make_posting(2, title="data analyst!", company="ACME", created=NOW - timedelta(days=1))
    same_id = make_posting(1, title="Different title", company="Other")
    other = make_posting(3, title="Data Analyst", company="Beta")
    unique, removed = dedupe([old, new, same_id, other])
    assert removed == 2
    assert [p.id for p in unique] == ["2", "3"] or {p.id for p in unique} == {"2", "3"}
    assert next(p for p in unique if p.company == "ACME").created == new.created


def test_dedupe_does_not_merge_postings_without_company():
    a = make_posting(1, company=None)
    b = make_posting(2, company=None)
    unique, removed = dedupe([a, b])
    assert removed == 0 and len(unique) == 2


# ---- salary ---------------------------------------------------------------------------------
def test_percentile_interpolates():
    assert percentile([1, 2, 3, 4], 0.5) == 2.5
    assert percentile([7], 0.25) == 7


def test_salary_no_data_at_all():
    s = compute_salary_stats([make_posting(i) for i in range(5)], "INR")
    assert s.n_disclosed == 0 and s.median is None and s.disclosure_share == 0.0
    assert any("No usable salary" in a for a in s.assumptions)


def test_salary_ignores_predicted_values():
    posts = [
        make_posting(i, salary_min=900_000, salary_max=1_100_000, salary_is_predicted=True)
        for i in range(4)
    ]
    s = compute_salary_stats(posts, "INR")
    assert s.n_predicted_ignored == 4 and s.n_disclosed == 0 and s.median is None


def test_salary_midpoint_median_and_quartiles():
    posts = [
        make_posting(i, salary_min=v, salary_max=v)
        for i, v in enumerate([400_000, 600_000, 800_000, 1_000_000, 1_200_000])
    ]
    s = compute_salary_stats(posts, "INR")
    assert s.median == 800_000 and s.p25 == 600_000 and s.p75 == 1_000_000
    assert s.disclosure_share == 1.0 and s.n_used == 5


def test_salary_single_value_and_one_sided_range():
    s = compute_salary_stats([make_posting(1, salary_min=500_000)], "INR")
    assert s.median == s.p25 == s.p75 == 500_000


def test_salary_hourly_is_annualised_and_ambiguous_dropped_usd():
    posts = [
        make_posting(1, salary_min=25, salary_max=35, country="us"),  # hourly -> 62,400
        make_posting(2, salary_min=90_000, salary_max=110_000, country="us"),  # annual
        make_posting(3, salary_min=3_000, salary_max=3_000, country="us"),  # ambiguous -> drop
    ]
    s = compute_salary_stats(posts, "USD")
    assert s.n_converted == 1 and s.n_outliers_dropped == 1 and s.n_used == 2
    assert s.minimum == pytest.approx(62_400) and s.maximum == 100_000
    assert any("hourly" in a for a in s.assumptions)


def test_salary_outlier_trimmed_with_enough_points():
    values = [100_000] * 4 + [110_000] * 4 + [5_000_000]
    posts = [make_posting(i, salary_min=v, salary_max=v) for i, v in enumerate(values)]
    s = compute_salary_stats(posts, "USD")
    assert s.n_outliers_dropped == 1 and s.maximum == 110_000


def test_salary_empty_input():
    s = compute_salary_stats([], "USD")
    assert s.n_postings == 0 and s.disclosure_share == 0.0


# ---- skills ---------------------------------------------------------------------------------
def test_variants_merge_and_count_once_per_posting():
    ex = [
        make_extraction(1, ["Postgres", "PostgreSQL", "postgres sql", "SQL"]),
        make_extraction(2, ["PostgreSQL", "MS Excel", "excel"]),
        make_extraction(3, ["Python3", "sql"]),
    ]
    stats = count_skills(ex)
    by_name = {s.skill: s for s in stats.top_skills}
    assert by_name["PostgreSQL"].postings == 2
    assert by_name["Excel"].postings == 1
    assert by_name["SQL"].postings == 2
    assert by_name["Python"].postings == 1
    assert stats.n_postings_analysed == 3 and stats.n_with_skills == 3
    assert by_name["PostgreSQL"].share == pytest.approx(2 / 3, abs=1e-3)


def test_irrelevant_postings_do_not_count_and_empty_input_is_safe():
    ex = [make_extraction(1, ["SQL"], relevant=False), make_extraction(2, ["SQL"])]
    stats = count_skills(ex)
    assert stats.n_postings_analysed == 1 and stats.top_skills[0].postings == 1
    assert count_skills([]).top_skills == []


def test_canonical_name_keeps_unknown_casing():
    assert canonical_name("  dbt ") == "Dbt"
    assert canonical_name("FastAPI") == "FastAPI"
    assert canonical_name("   ") is None
    assert canonical_name("x" * 100) is None


# ---- demand ---------------------------------------------------------------------------------
def test_demand_recency_and_employers():
    posts = [
        make_posting(1, company="Acme Pvt. Ltd.", created=NOW - timedelta(days=2)),
        make_posting(2, company="ACME", created=NOW - timedelta(days=10)),
        make_posting(3, company="Beta Inc", created=NOW - timedelta(days=40)),
        make_posting(4, company=None, created=None),
    ]
    d = compute_demand(posts, market_total=900, now=NOW)
    assert (d.n_postings, d.n_last_7_days, d.n_last_30_days, d.n_with_date) == (4, 1, 2, 3)
    assert d.top_employers[0].name == "Acme Pvt. Ltd." and d.top_employers[0].postings == 2
    assert d.distinct_employers == 2 and d.top_employer_share == 0.5
    assert d.market_total == 900


def test_demand_empty():
    d = compute_demand([], now=NOW)
    assert d.n_postings == 0 and d.median_age_days is None and d.top_employers == []


def test_normalise_employer():
    assert normalise_employer("Acme Pvt. Ltd.") == normalise_employer("ACME")


# ---- confidence -----------------------------------------------------------------------------
def _stats(**kw) -> MarketStats:
    stats = MarketStats()
    stats.demand.n_postings = kw.get("n", 0)
    stats.demand.n_with_date = kw.get("dated", kw.get("n", 0))
    stats.salary = SalaryStats(
        n_postings=kw.get("n", 0), n_used=kw.get("sal", 0),
        p25=kw.get("p25"), p75=kw.get("p75"), median=kw.get("median"),
    )  # fmt: skip
    stats.skills.n_with_skills = kw.get("sk", 0)
    return stats


@pytest.mark.parametrize(
    ("n", "expected"), [(0, "Low"), (9, "Low"), (10, "Medium"), (29, "Medium"), (30, "High")]
)
def test_confidence_count_thresholds(n, expected):
    assert evidence_for("demand", _stats(n=n)).confidence == expected


def test_salary_confidence_downgrades_on_wide_spread():
    tight = _stats(n=40, sal=40, p25=90, p75=110, median=100)
    wide = _stats(n=40, sal=40, p25=50, p75=150, median=100)
    assert evidence_for("salary", tight).confidence == "High"
    assert evidence_for("salary", wide).confidence == "Medium"
    assert "spread" in evidence_for("salary", wide).reason


def test_recency_confidence_uses_dated_postings_only():
    ev = evidence_for("recency", _stats(n=50, dated=5))
    assert ev.confidence == "Low" and ev.n_postings == 5


# ---- outlook --------------------------------------------------------------------------------
def _outlook_stats(total, n, employers, fresh_share, core_skills):
    s = MarketStats()
    s.demand.market_total = total
    s.demand.n_postings = n
    s.demand.distinct_employers = employers
    s.demand.n_with_date = n
    s.demand.n_last_30_days = int(n * fresh_share)
    s.skills.top_skills = [
        SkillCount(skill=f"s{i}", postings=1, share=0.5 if i < core_skills else 0.1)
        for i in range(10)
    ]
    return s


def test_outlook_labels():
    assert compute_outlook(_outlook_stats(20, 20, 3, 0.2, 1)).label == "Favourable"
    assert compute_outlook(_outlook_stats(500, 50, 25, 0.6, 3)).label == "Competitive"
    hard = compute_outlook(_outlook_stats(3000, 100, 80, 0.95, 7))
    assert hard.label == "Hard to fill" and hard.score == 8
    assert set(hard.signals) == {"volume", "competition", "requirements", "freshness"}


def test_outlook_handles_empty_stats():
    assert compute_outlook(MarketStats()).label == "Favourable"


# ---- market assembly ------------------------------------------------------------------------
def test_missing_extraction_counts_as_relevant_and_irrelevant_is_removed():
    posts = [make_posting(i, salary_min=500_000, salary_max=700_000) for i in range(1, 5)]
    ex = [
        make_extraction(1, ["SQL"]),
        make_extraction(2, ["SQL"], relevant=False),
        make_extraction(3, ["SQL"]),
    ]  # posting 4 has no extraction (failed batch)
    stats = build_market_stats(posts, ex, "INR", market_total=100, n_duplicates_removed=2, now=NOW)
    assert stats.n_relevant == 3 and stats.n_irrelevant_removed == 1
    assert stats.demand.n_postings == 3 and stats.salary.n_used == 3
    assert stats.skills.top_skills[0].postings == 2
    assert stats.n_duplicates_removed == 2


def test_generic_analytics_wording_merges_into_data_analysis():
    ex = [
        make_extraction(1, ["Data Analytics"]),
        make_extraction(2, ["analytics", "Data Analysis"]),
    ]
    by_name = {s.skill: s.postings for s in count_skills(ex).top_skills}
    assert by_name == {"Data Analysis": 2}
