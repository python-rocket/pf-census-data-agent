import json
import time

from langchain_core.messages import SystemMessage

from census.settings import settings
from census.state_cache import state_codes_block


def test_a_fresh_cache_is_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "cache_dir", tmp_path)
    payload = {"fetched_at": time.time(), "states": [{"state": "CA", "fips": "06"}]}
    (tmp_path / "state_fips.json").write_text(json.dumps(payload), encoding="utf-8")

    def fail():
        raise AssertionError("fresh cache must not query Snowflake")

    monkeypatch.setattr("census.state_cache.fetch_states", fail)
    text = state_codes_block()
    assert "CA 06" in text
    assert "Do not query FIPS codes for a state" in text


def test_a_stale_cache_is_refreshed(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "cache_dir", tmp_path)
    (tmp_path / "state_fips.json").write_text(
        json.dumps({"fetched_at": 0, "states": [{"state": "CA", "fips": "06"}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "census.state_cache.fetch_states",
        lambda: [{"state": "TX", "fips": "48"}],
    )
    text = state_codes_block()
    assert "TX 48" in text
    saved = json.loads((tmp_path / "state_fips.json").read_text(encoding="utf-8"))
    assert saved["states"] == [{"state": "TX", "fips": "48"}]


def test_state_codes_are_added_to_the_system_prompt(monkeypatch):
    from census.middleware import add_state_codes

    monkeypatch.setattr("census.middleware.state_codes_block", lambda: "CA 06")
    seen = {}

    class _Request:
        system_message = SystemMessage(content="Base.")

        def override(self, **kwargs):
            seen.update(kwargs)
            return self

    add_state_codes.wrap_model_call(_Request(), lambda request: "ok")
    assert "Base." in seen["system_message"].content
    assert "CA 06" in seen["system_message"].content
