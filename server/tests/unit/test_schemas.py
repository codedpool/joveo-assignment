import pytest
from pydantic import ValidationError

from app.schemas.brief import DraftBrief, MarketBrief, Outlook, RunNotes
from app.schemas.plan import PlanDecision, SearchPlan
from app.schemas.request import ClarityAssessment, HiringRequest


def plan(**kw) -> SearchPlan:
    data = {"title_variants": ["Data Analyst"], "country": "IN", "location": "Bangalore"}
    data.update(kw)
    return SearchPlan(**data)


def test_request_requires_role_and_location_and_strips():
    r = HiringRequest(role="  Data Analyst ", location=" Bangalore ")
    assert (r.role, r.location, r.remote) == ("Data Analyst", "Bangalore", "any")
    with pytest.raises(ValidationError):
        HiringRequest(role="   ", location="Bangalore")


def test_clarity_keeps_at_most_three_non_empty_questions():
    c = ClarityAssessment(is_clear=False, questions=["a?", " ", "b?", "c?", "d?"])
    assert c.questions == ["a?", "b?", "c?"]


def test_plan_normalises_country_titles_and_exposes_currency():
    p = plan(title_variants=["Data Analyst", "data analyst", " BI Analyst "])
    assert p.country == "in" and p.currency == "INR"
    assert p.title_variants == ["Data Analyst", "BI Analyst"]


@pytest.mark.parametrize(
    "bad", [{"country": "zz"}, {"title_variants": ["  "]}, {"max_days_old": 0}]
)
def test_plan_rejects_invalid_values(bad):
    with pytest.raises(ValidationError):
        plan(**bad)


def test_edit_decision_needs_a_plan():
    with pytest.raises(ValidationError):
        PlanDecision(action="edit")
    assert PlanDecision(action="edit", plan=plan()).plan is not None
    assert PlanDecision(action="approve").plan is None


def test_draft_brief_requires_enough_insights_and_no_outlook_label():
    insight = {"basis": "demand", "text": "x"}
    ok = DraftBrief(
        summary="s", insights=[insight] * 3, suggested_title="t",
        top_skills_to_lead_with=["SQL"], outlook_reason="r",
    )  # fmt: skip
    assert "outlook" not in ok.model_dump()
    with pytest.raises(ValidationError):
        DraftBrief(summary="s", insights=[insight], suggested_title="t",
                   top_skills_to_lead_with=["SQL"], outlook_reason="r")  # fmt: skip


def test_outlook_label_is_restricted_and_brief_round_trips_json():
    with pytest.raises(ValidationError):
        Outlook(label="Great", reason="x")
    from app.schemas.brief import Recommendations, SalaryBand

    brief = MarketBrief(
        summary="s",
        insights=[],
        recommendations=Recommendations(
            suggested_title="t",
            salary_band=SalaryBand(
                low=1, median=2, high=3, currency="INR", confidence="Low", n_postings=1
            ),
            top_skills=["SQL"],
        ),
        hiring_outlook=Outlook(label="Competitive", reason="r"),
        run_notes=RunNotes(),
    )
    assert MarketBrief.model_validate_json(brief.model_dump_json()) == brief
