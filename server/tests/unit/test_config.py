from app.core.config import Settings


def test_adzuna_old_env_names_are_accepted(monkeypatch):
    monkeypatch.setenv("ADZUNA_USERNAME", "id123")
    monkeypatch.setenv("ADZUNA_API_KEY", "key456")
    s = Settings(_env_file=None)
    assert s.adzuna_app_id == "id123"
    assert s.adzuna_app_key == "key456"


def test_new_env_names_win(monkeypatch):
    monkeypatch.setenv("ADZUNA_APP_ID", "new-id")
    monkeypatch.setenv("ADZUNA_APP_KEY", "new-key")
    s = Settings(_env_file=None)
    assert (s.adzuna_app_id, s.adzuna_app_key) == ("new-id", "new-key")


def test_defaults_are_safe(monkeypatch):
    for k in ("JOBS_MODE", "LLM_HARD_CAP_USD", "ADZUNA_HARD_CAP"):
        monkeypatch.delenv(k, raising=False)
    s = Settings(_env_file=None)
    assert s.jobs_mode == "cache_only"
    assert s.llm_hard_cap_usd <= 1.6
    assert s.adzuna_hard_cap == 25
    assert s.model_fast.startswith("gpt-6")
