import json
import time

from langchain_core.messages import SystemMessage

from census.settings import settings
from census.catalog_cache import table_titles_block


def test_a_fresh_cache_is_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "cache_dir", tmp_path)
    payload = {"fetched_at": time.time(), "tables": [{"number": "B19013", "title": "Median Household Income"}]}
    (tmp_path / "table_titles.json").write_text(json.dumps(payload), encoding="utf-8")

    def fail():
        raise AssertionError("fresh cache must not query Snowflake")

    monkeypatch.setattr("census.catalog_cache.fetch_tables", fail)
    text = table_titles_block()
    assert "B19013 Median Household Income" in text


def test_a_stale_cache_is_refreshed(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "cache_dir", tmp_path)
    (tmp_path / "table_titles.json").write_text(
        json.dumps({"fetched_at": 0, "tables": [{"number": "B19013", "title": "old"}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "census.catalog_cache.fetch_tables",
        lambda: [{"number": "B01003", "title": "Total Population"}],
    )
    text = table_titles_block()
    assert "B01003 Total Population" in text
    saved = json.loads((tmp_path / "table_titles.json").read_text(encoding="utf-8"))
    assert saved["tables"] == [{"number": "B01003", "title": "Total Population"}]


def test_table_titles_are_added_to_the_system_prompt(monkeypatch):
    from census.middleware import add_table_titles

    monkeypatch.setattr("census.middleware.table_titles_block", lambda: "B01003 Total Population")
    seen = {}

    class _Request:
        system_message = SystemMessage(content="Base.")

        def override(self, **kwargs):
            seen.update(kwargs)
            return self

    add_table_titles.wrap_model_call(_Request(), lambda request: "ok")
    assert "Base." in seen["system_message"].content
    assert "B01003 Total Population" in seen["system_message"].content
