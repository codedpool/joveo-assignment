import json
from collections import Counter

from app.schemas.analysis import BatchExtraction
from app.schemas.brief import DraftBrief, DraftInsight
from app.schemas.plan import SearchPlan
from app.schemas.posting import PostingExtraction
from app.schemas.request import ClarityAssessment
from tests.fakes import FakeChat, FakeJobs, make_postings
from tests.graph.helpers import CALL, CLEAR, PLAN, config, make_app, request

TWO_PAGES = {**CALL, "pages": 2}


def posting_ids_in(messages) -> list[str]:
    body = messages[-1].content.split("postings:\n", 1)[1]
    return [p["id"] for p in json.loads(body)["postings"]]


def skills_for(i: int) -> list[str]:
    skills = ["SQL"] if i % 2 == 0 else ["Postgres", "PostgreSQL"]
    if i % 3 == 0:
        skills.append("Python")
    return skills


def extraction_handler(relevant=lambda i: True, skip=lambda i: False):
    def handle(messages):
        ids = [i for i in posting_ids_in(messages) if not skip(int(i))]
        return BatchExtraction(
            extractions=[
                PostingExtraction(id=i, relevant=relevant(int(i)), skills=skills_for(int(i)))
                for i in ids
            ]
        )

    return handle


def good_draft(**overrides) -> DraftBrief:
    data = {
        "summary": "A busy market with steady hiring across many employers.",
        "insights": [
            DraftInsight(basis="demand", text="There is strong, steady demand."),
            DraftInsight(basis="salary", text="Pay is disclosed in some postings."),
            DraftInsight(basis="skills", text="SQL leads the requested skills."),
        ],
        "suggested_title": "Data Analyst",
        "top_skills_to_lead_with": ["SQL", "Made Up Skill", "Python"],
        "outlook_reason": "Many employers are hiring recently.",
    }
    data.update(overrides)
    return DraftBrief(**data)


def build(structured_extra=None, tool_script=None, postings=None, jobs=None, **settings):
    structured = {ClarityAssessment: CLEAR, SearchPlan: PLAN, BatchExtraction: extraction_handler()}
    structured.update(structured_extra or {})
    chat = FakeChat(structured, tool_script=tool_script or [TWO_PAGES, None])
    jobs = jobs or FakeJobs(
        postings or make_postings(60, salary_min=500_000, salary_max=700_000), total=2995
    )
    app, deps = make_app(chat, jobs, **settings)
    return app, chat, jobs


# ---- parallel batches ---------------------------------------------------------------------
async def test_600_postings_are_split_into_parallel_batches_and_merged_correctly():
    def script(params):
        offset = {"q1": 0, "q2": 150, "q3": 300, "q4": 450}[params.what]
        return make_postings(50, start=offset + (params.page - 1) * 50, salary_min=600_000)

    tool_script = [{"what": f"q{i}", "country": "in", "pages": 3} for i in range(1, 5)] + [None]
    jobs = FakeJobs(script, total=9000)
    app, chat, _ = build(
        {DraftBrief: good_draft()}, tool_script=tool_script, jobs=jobs, min_relevant_postings=25
    )
    plan = PLAN.model_copy(update={"title_variants": ["Data Analyst"]})
    chat.structured[SearchPlan] = plan
    # the fake titles are "Data Analyst" but queries are q1..q4, which is fine for the fake API
    out = await app.ainvoke(request(), config("big"))

    assert len(out["postings"]) == 600
    assert len(chat.structured_inputs["BatchExtraction"]) == 12  # 600 / 50, one call per batch
    assert len({b.batch_index for b in out["batch_results"]}) == 12

    # merged counts equal a single-pass count over all 600 postings
    expected = Counter()
    for i in range(600):
        for name in {
            "PostgreSQL" if s.lower().startswith("postgres") else s for s in skills_for(i)
        }:
            expected[name] += 1
    got = {s.skill: s.postings for s in out["stats"].skills.top_skills}
    assert got["SQL"] == expected["SQL"] == 300
    assert got["PostgreSQL"] == expected["PostgreSQL"] == 300  # variants merged, once per posting
    assert got["Python"] == expected["Python"] == 200
    assert out["stats"].demand.n_postings == 600


# ---- the brief ------------------------------------------------------------------------------
async def test_brief_numbers_and_confidence_come_from_code_not_the_model():
    app, chat, _ = build({DraftBrief: good_draft()})
    out = await app.ainvoke(request(), config("brief"))
    brief = out["brief"]

    assert [i.basis for i in brief.insights] == ["demand", "salary", "skills"]
    demand = brief.insights[0]
    assert demand.n_postings == 60 and demand.confidence == "High"  # >= 30 postings
    band = brief.recommendations.salary_band
    assert (band.low, band.median, band.high) == (600_000, 600_000, 600_000)
    assert band.n_postings == 60 and band.currency == "INR"
    # skills the model invented are dropped; real ones kept, topped up from the counts
    assert "Made Up Skill" not in brief.recommendations.top_skills
    assert brief.recommendations.top_skills[0] == "SQL"
    assert len(brief.recommendations.top_skills) >= 3
    # label comes from the outlook rules, the reason from the model
    assert brief.hiring_outlook.label in {"Favourable", "Competitive", "Hard to fill"}
    assert brief.hiring_outlook.reason == "Many employers are hiring recently."
    assert brief.hiring_outlook.signals["volume"].startswith("2995 matching postings")
    assert "# Talent market brief" in out["brief_markdown"]


async def test_numbers_not_in_the_facts_trigger_one_corrective_retry():
    invented = good_draft(summary="There are 4,567 open roles right now.")
    app, chat, _ = build({DraftBrief: [invented, good_draft()]})
    out = await app.ainvoke(request(), config("retry"))
    calls = chat.structured_inputs["DraftBrief"]
    assert len(calls) == 2
    assert "not in the facts" in calls[1][-1].content and "4567" in calls[1][-1].content
    assert "4,567" not in out["brief"].summary
    assert not any("could not be traced" in w for w in out["brief"].run_notes.warnings)


async def test_persistent_untraceable_numbers_are_flagged_not_hidden():
    bad = good_draft(summary="There are 4,567 open roles right now.")
    app, _, _ = build({DraftBrief: bad})
    out = await app.ainvoke(request(), config("flag"))
    assert any("could not be traced" in w for w in out["brief"].run_notes.warnings)


async def test_malformed_model_output_falls_back_to_a_template_brief():
    app, chat, _ = build({DraftBrief: ValueError("not json")})
    out = await app.ainvoke(request(), config("malformed"))
    brief = out["brief"]
    assert len(brief.insights) >= 3  # the template always yields a valid brief
    assert any("used a template" in w for w in brief.run_notes.warnings)
    assert "60 relevant postings" in brief.summary
    assert len(chat.structured_inputs["DraftBrief"]) == 2  # primary + repair retry


async def test_fallback_model_rescues_a_failing_primary():
    primary = FakeChat(
        {
            ClarityAssessment: CLEAR,
            SearchPlan: PLAN,
            BatchExtraction: extraction_handler(),
            DraftBrief: ValueError("bad"),
        },
        tool_script=[TWO_PAGES, None],
    )
    fallback = FakeChat({DraftBrief: good_draft()})
    app, _ = make_app(primary, FakeJobs(make_postings(60)), fallback=fallback)
    out = await app.ainvoke(request(), config("rescue"))
    assert out["brief"].summary.startswith("A busy market")
    assert any("via fallback" in w for w in out["brief"].run_notes.warnings)
    assert "gpt-6.1-terra" in out["brief"].run_notes.models_used


# ---- failures and messy data -----------------------------------------------------------------
async def test_failed_batch_is_skipped_but_postings_still_count_for_volume_and_pay():
    app, _, _ = build(
        {BatchExtraction: RuntimeError("boom"), DraftBrief: good_draft()},
        postings=make_postings(60, salary_min=500_000, salary_max=700_000),
    )
    out = await app.ainvoke(request(), config("failedbatch"))
    stats = out["stats"]
    assert stats.demand.n_postings == 60 and stats.salary.n_used == 60
    assert stats.skills.top_skills == []
    warnings = out["brief"].run_notes.warnings
    assert any("could not be analysed for skills" in w for w in warnings)
    assert any("Analysis batch 1 failed" in w for w in warnings)


async def test_skipped_postings_are_retried_once():
    app, chat, _ = build({BatchExtraction: [extraction_handler(skip=lambda i: i % 2 == 1)]})
    chat.structured[BatchExtraction] = _first_half_then_all()
    out = await app.ainvoke(request(), config("missing"))
    assert out["stats"].skills.n_postings_analysed == 60
    assert not any("could not be analysed" in w for w in out["warnings"])


def _first_half_then_all():
    """Skips odd ids on a full batch, but answers everything when asked only for the odd ones."""

    def handle(messages):
        ids = posting_ids_in(messages)
        if any(int(i) % 2 == 0 for i in ids):  # a normal batch, not the targeted retry
            ids = [i for i in ids if int(i) % 2 == 0]
        return BatchExtraction(
            extractions=[PostingExtraction(id=i, relevant=True, skills=["SQL"]) for i in ids]
        )

    return handle


async def test_irrelevant_postings_are_excluded_from_every_statistic():
    app, _, _ = build(
        {BatchExtraction: extraction_handler(relevant=lambda i: i < 40), DraftBrief: good_draft()}
    )
    out = await app.ainvoke(request(), config("irrelevant"))
    stats = out["stats"]
    assert stats.n_relevant == 40 and stats.n_irrelevant_removed == 20
    assert stats.demand.n_postings == 40 and stats.salary.n_postings == 40
    assert out["brief"].run_notes.postings_analysed == 40


async def test_zero_postings_still_produces_an_honest_brief_without_calling_the_model():
    jobs = FakeJobs([], total=0)
    app, chat, _ = build(jobs=jobs, tool_script=[CALL, None] * 3)
    out = await app.ainvoke(request(), config("zero"))
    brief = out["brief"]
    assert out["retries"] == 2
    assert brief.run_notes.postings_analysed == 0
    assert brief.hiring_outlook.confidence == "Low"
    assert brief.recommendations.salary_band.median is None
    assert any("No relevant postings" in w for w in brief.run_notes.warnings)
    assert "DraftBrief" not in chat.structured_inputs  # nothing worth paying for


async def test_run_notes_record_questions_answers_assumptions_and_markdown_shows_them():
    from langgraph.types import Command

    unclear = ClarityAssessment(
        is_clear=False, questions=["Which discipline?"], defaults_if_unanswered="Software"
    )
    app, chat, _ = build({ClarityAssessment: [unclear, CLEAR], DraftBrief: good_draft()})
    cfg = config("notes")
    await app.ainvoke(request("Engineer", "Texas", currency="USD"), cfg)
    out = await app.ainvoke(Command(resume=["Software"]), cfg)
    notes = out["brief"].run_notes
    assert [(q.question, q.answer) for q in notes.questions_and_answers] == [
        ("Which discipline?", "Software")
    ]
    assert any("requested USD" in a for a in notes.assumptions)  # currency mismatch noted
    md = out["brief_markdown"]
    assert "Which discipline? -> Software" in md and "## Run notes" in md
    assert "| Insight | Confidence | Postings behind it |" in md


# ---- reuse across runs ----------------------------------------------------------------------
async def test_a_repeat_run_reuses_earlier_extractions_instead_of_calling_the_model(tmp_path):
    from app.services.extraction_cache import ExtractionCache

    cache = ExtractionCache(tmp_path)
    chat = FakeChat(
        {
            ClarityAssessment: CLEAR,
            SearchPlan: PLAN,
            BatchExtraction: extraction_handler(),
            DraftBrief: good_draft(),
        },
        tool_script=[TWO_PAGES, None, TWO_PAGES, None],
    )
    jobs = FakeJobs(make_postings(60, salary_min=500_000, salary_max=700_000), total=2995)
    app, _ = make_app(chat, jobs, extraction_cache=cache)

    first = await app.ainvoke(request(), config("a"))
    calls_after_first = len(chat.structured_inputs["BatchExtraction"])
    second = await app.ainvoke(request(), config("b"))

    assert calls_after_first == 2  # 60 postings, two batches
    assert len(chat.structured_inputs["BatchExtraction"]) == calls_after_first  # no new calls
    assert sum(b.n_cached for b in second["batch_results"]) == 60
    assert second["stats"].skills == first["stats"].skills  # identical numbers either way
