import os
import time

from app.services.brief_store import KEEP_LATEST, BriefStore

BRIEF = {
    "run_notes": {"request": {"role": "Data Analyst", "location": "Bangalore"}},
    "hiring_outlook": {"label": "Competitive"},
}


def save(store, n, user="u1"):
    store.save(f"{n:032x}", user, BRIEF, "# md", {"n_relevant": n})


def test_saved_brief_can_be_read_back_whole(tmp_path):
    store = BriefStore(tmp_path)
    save(store, 1)
    entry = store.get(f"{1:032x}")
    assert (
        entry["brief"] == BRIEF
        and entry["markdown"] == "# md"
        and entry["stats"]["n_relevant"] == 1
    )


def test_list_is_per_user_newest_first_and_without_the_heavy_fields(tmp_path):
    store = BriefStore(tmp_path)
    for n in (1, 2, 3):
        save(store, n)
        time.sleep(0.03)  # the clock on some systems ticks in ~15 ms steps
    save(store, 9, user="someone-else")
    items = store.list("u1")
    assert [i["n_relevant"] for i in items] == [3, 2, 1]
    assert items[0]["role"] == "Data Analyst" and items[0]["outlook"] == "Competitive"
    assert "brief" not in items[0] and "markdown" not in items[0]


def test_ids_that_are_not_our_shape_never_touch_the_file_system(tmp_path):
    store = BriefStore(tmp_path)
    assert store.get("../../etc/passwd") is None
    assert store.get("not-hex") is None
    store.save("../evil", "u1", BRIEF, "", {})
    assert list(tmp_path.glob("**/*")) == []


def test_old_briefs_are_pruned(tmp_path):
    store = BriefStore(tmp_path)
    for n in range(KEEP_LATEST + 5):
        save(store, n)
        os.utime(tmp_path / f"{n:032x}.json", (n, n))  # distinct, increasing ages
    assert len(list(tmp_path.glob("*.json"))) == KEEP_LATEST
    assert store.get(f"{0:032x}") is None


def test_a_corrupt_file_is_skipped_not_fatal(tmp_path):
    store = BriefStore(tmp_path)
    save(store, 1)
    (tmp_path / f"{2:032x}.json").write_text("{not json")
    assert len(store.list("u1")) == 1 and store.get(f"{2:032x}") is None
