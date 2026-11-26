"""Model loading. No network."""

from census.lib.models import load_model
from census.settings import settings


def _capture(monkeypatch):
    seen = {}

    def fake_init(name, **kwargs):
        seen["name"] = name
        seen["kwargs"] = kwargs
        return object()

    monkeypatch.setattr("census.lib.models.init_chat_model", fake_init)
    load_model.cache_clear()
    return seen


def test_gpt_6_luna_turns_reasoning_off(monkeypatch):
    seen = _capture(monkeypatch)
    load_model("openai:gpt-6-luna")
    assert seen["kwargs"]["reasoning_effort"] == "none"
    assert seen["kwargs"]["timeout"] == settings.model_timeout_seconds


def test_gpt_6_sol_as_an_agent_override_also_turns_reasoning_off(monkeypatch):
    seen = _capture(monkeypatch)
    load_model("openai:gpt-6-sol")
    assert seen["kwargs"]["reasoning_effort"] == "none"


def test_an_older_model_is_not_given_a_reasoning_setting(monkeypatch):
    seen = _capture(monkeypatch)
    load_model("openai:gpt-4o-mini")
    assert "reasoning_effort" not in seen["kwargs"]
    assert seen["kwargs"]["timeout"] == settings.model_timeout_seconds
