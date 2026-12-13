from app.schemas.posting import PostingExtraction
from app.services.extraction_cache import ExtractionCache
from tests.fakes import make_postings

EXTRACTION = PostingExtraction(id="0", relevant=True, skills=["SQL"])


def test_a_stored_extraction_is_reused_for_the_same_posting_and_role(tmp_path):
    cache = ExtractionCache(tmp_path)
    p = make_postings(1)[0]
    ns = cache.namespace("Data Analyst", ["Data Analyst"], "m1")
    cache.put(ns, p, 700, EXTRACTION)
    assert cache.get(ns, p, 700) == EXTRACTION


def test_changing_role_titles_model_or_text_misses_the_cache(tmp_path):
    cache = ExtractionCache(tmp_path)
    p = make_postings(1)[0]
    ns = cache.namespace("Data Analyst", ["Data Analyst"], "m1")
    cache.put(ns, p, 700, EXTRACTION)
    assert cache.get(cache.namespace("Software Engineer", ["Data Analyst"], "m1"), p, 700) is None
    assert cache.get(cache.namespace("Data Analyst", ["BI Analyst"], "m1"), p, 700) is None
    assert cache.get(cache.namespace("Data Analyst", ["Data Analyst"], "m2"), p, 700) is None
    edited = p.model_copy(update={"description": p.description + " now with Rust"})
    assert cache.get(ns, edited, 700) is None


def test_title_order_and_case_do_not_matter(tmp_path):
    cache = ExtractionCache(tmp_path)
    assert cache.namespace("Data Analyst", ["A", "b"], "m") == cache.namespace(
        " data analyst ", ["B", "a"], "m"
    )


def test_corrupt_entry_is_a_miss(tmp_path):
    cache = ExtractionCache(tmp_path)
    p = make_postings(1)[0]
    ns = cache.namespace("r", ["t"], "m")
    cache.put(ns, p, 700, EXTRACTION)
    for f in tmp_path.glob("*.json"):
        f.write_text("oops")
    assert cache.get(ns, p, 700) is None
