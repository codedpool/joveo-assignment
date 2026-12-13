from app.schemas.plan import SearchPlan
from app.schemas.prefs import UserPrefs
from app.schemas.request import ClarityAssessment
from tests.fakes import FakeChat, FakeJobs, make_postings
from tests.graph.helpers import CLEAR, PLAN, config, make_app, request

TWO_PAGES = {"what": "Data Analyst", "country": "in", "where": "Bangalore", "pages": 2}


def fresh_app():
    chat = FakeChat({ClarityAssessment: CLEAR, SearchPlan: PLAN}, tool_script=[TWO_PAGES, None] * 4)
    return make_app(chat, FakeJobs(make_postings(60)))


async def test_preferences_are_saved_and_applied_in_a_later_run():
    app, deps = fresh_app()
    first = await app.ainvoke(request(currency="INR", seniority="senior"), config("run-1"))
    assert first["preferences"] == UserPrefs(currency="INR", country="in", seniority="senior")
    stored = await deps.store.aget(("users", "u1"), "prefs")
    assert stored.value["currency"] == "INR"

    # a brand-new thread (a new run) for the same user: no currency given this time
    second = await app.ainvoke(request(), config("run-2"))
    assert second["request"].currency == "INR"
    assert any("saved currency preference (INR)" in a for a in second["assumptions"])
    assert second["brief"].run_notes.request["currency"] == "INR"


async def test_preferences_do_not_leak_between_users():
    app, _ = fresh_app()
    await app.ainvoke(request(currency="INR"), config("a"))
    other = {**request(), "user_id": "someone-else"}
    out = await app.ainvoke(other, config("b"))
    assert out["request"].currency is None
    assert not any("saved currency" in a for a in out.get("assumptions", []))


async def test_nothing_new_to_remember_does_not_overwrite():
    app, deps = fresh_app()
    await app.ainvoke(request(currency="INR"), config("a"))
    await app.ainvoke(request(), config("b"))  # inherits INR, states nothing new
    stored = await deps.store.aget(("users", "u1"), "prefs")
    assert stored.value["currency"] == "INR" and stored.value["country"] == "in"
