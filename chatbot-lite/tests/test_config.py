import pytest
from pydantic import ValidationError

from faq_retrieval.config import DEFAULT_SOURCE_DIR, get_settings

ENV_VARS = ["OLLAMA_MODEL", "OLLAMA_HOST_URL", "FAQ_CANDIDATES", "FAQ_DB_PATH", "FAQ_SOURCE_DIR", "FAQ_MODEL_DIR"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def test_defaults():
    s = get_settings()
    assert (s.ollama_model, s.ollama_host_url, s.faq_candidates) == ("qwen2.5:7b", "http://localhost:11434", 3)
    assert (s.faq_db_path, s.faq_model_dir, s.faq_source_dir) == ("faq.db", "models", DEFAULT_SOURCE_DIR)
    assert DEFAULT_SOURCE_DIR.name == "hotel_source" and DEFAULT_SOURCE_DIR.is_dir()


def test_env_vars_override_defaults(monkeypatch, tmp_path):
    monkeypatch.setenv("OLLAMA_MODEL", "other:1b")
    monkeypatch.setenv("OLLAMA_HOST_URL", "http://ollama:11434")
    monkeypatch.setenv("FAQ_CANDIDATES", "5")
    monkeypatch.setenv("FAQ_DB_PATH", str(tmp_path / "x.db"))
    monkeypatch.setenv("FAQ_SOURCE_DIR", str(tmp_path))
    monkeypatch.setenv("FAQ_MODEL_DIR", "/m")
    s = get_settings()
    assert (s.ollama_model, s.ollama_host_url, s.faq_candidates) == ("other:1b", "http://ollama:11434", 5)
    assert (s.faq_db_path, s.faq_source_dir, s.faq_model_dir) == (str(tmp_path / "x.db"), tmp_path, "/m")


def test_settings_follow_env_changes_between_calls(monkeypatch):
    assert get_settings().faq_candidates == 3
    monkeypatch.setenv("FAQ_CANDIDATES", "7")
    assert get_settings().faq_candidates == 7


def test_malformed_value_names_the_field(monkeypatch):
    monkeypatch.setenv("FAQ_CANDIDATES", "abc")
    with pytest.raises(ValidationError, match="faq_candidates"):
        get_settings()
