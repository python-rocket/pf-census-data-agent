import pytest

from census.tools.catalog import (
    _TABLE_NUMBER,
    _search_terms,
    _search_words,
    _term_words,
    race_versions_note,
    search_variables,
    table_variables,
    variables_in_table,
)


def test_one_term():
    assert _search_terms("population") == ["population"]


def test_several_comma_terms():
    assert _search_terms("unemployment, labor force, employment status") == [
        "unemployment",
        "labor force",
        "employment status",
    ]


def test_blank_terms_are_dropped():
    assert _search_terms(" , ;  ") == []


def test_table_numbers_in_this_database_are_accepted():
    for number in ("B01001", "B01002A", "C17002", "B07201PR", "B992510"):
        assert _TABLE_NUMBER.match(number)


def test_a_keyword_is_not_a_table_number():
    assert _TABLE_NUMBER.match("INCOME") is None
    assert _TABLE_NUMBER.match("B19001E2") is None


_COLUMNS = ["TABLE_ID", "TABLE_NUMBER", "TABLE_TITLE", "TABLE_TOPICS", "TABLE_UNIVERSE",
            "FIELD_LEVEL_1", "FIELD_LEVEL_2", "FIELD_LEVEL_3", "FIELD_LEVEL_4", "FIELD_LEVEL_5",
            "FIELD_LEVEL_6", "FIELD_LEVEL_7", "FIELD_LEVEL_8", "FIELD_LEVELl_9", "FIELD_LEVEL_10"]


def _metadata_row(table_id, *path):
    levels = list(path) + [None] * (7 - len(path))
    return (table_id, "B16004", "Language", "Language", "Population 5 years and over",
            "Estimate", "LANGUAGE", "Population 5 years and over", *levels)


_B16004 = [
    _metadata_row("B16004e1", "Total"),
    _metadata_row("B16004e2", "Total", "5 to 17 years"),
    _metadata_row("B16004e3", "Total", "5 to 17 years", "Speak only English"),
    _metadata_row("B16004e4", "Total", "5 to 17 years", "Speak Spanish"),
    _metadata_row("B16004e5", "Total", "5 to 17 years", "Speak Spanish", "Speak English very well"),
    _metadata_row("B16004e6", "Total", "5 to 17 years", "Speak Spanish", "Speak English well"),
]


@pytest.fixture(autouse=True)
def _fresh_metadata_cache(monkeypatch):
    monkeypatch.setattr("census.tools.catalog.load_tables", lambda: [{"number": "B16004", "title": "Language"}])
    table_variables.cache_clear()
    yield
    table_variables.cache_clear()


def test_race_versions_share_one_listing():
    numbers = {"B19025", "B19025A", "B19025B", "B19025I", "B19013"}
    note = race_versions_note("B19025A", numbers)
    assert "B19025A, B19025B, B19025I" in note
    assert "B19025Ae1 to B19025Be1" in note
    assert race_versions_note("B19025", numbers) == note
    assert race_versions_note("B19013", numbers) == ""
    assert race_versions_note("B07201PR", numbers) == ""


def test_variables_in_table_matches_the_number_exactly(monkeypatch):
    captured = {}

    def fake_fetch_rows(sql, params=None, limit=None):
        captured["sql"] = sql
        captured["params"] = params
        captured["limit"] = limit
        return _COLUMNS, _B16004

    monkeypatch.setattr("census.tools.catalog.fetch_rows", fake_fetch_rows)
    text = variables_in_table.func(" b16004 ")
    assert "ILIKE" not in captured["sql"]
    assert "TABLE_NUMBER = %s" in captured["sql"]
    assert captured["params"] == ("B16004", "B16004e%")
    assert captured["limit"] == 200
    assert "Every estimate" in text
    assert '"2020_CBG_B16"' in text


def test_variables_in_table_marks_subtotals(monkeypatch):
    monkeypatch.setattr("census.tools.catalog.fetch_rows", lambda *args, **kwargs: (_COLUMNS, _B16004))
    lines = variables_in_table.func("B16004").splitlines()
    assert "B16004e4 | Total > 5 to 17 years > Speak Spanish | B16004e5 to B16004e6" in lines
    assert "B16004e3 | Total > 5 to 17 years > Speak only English | " in lines
    assert "B16004e1 | Total | B16004e2 to B16004e6" in lines


def test_a_bad_table_number_does_not_query(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("a keyword must not hit Snowflake as a table number")

    monkeypatch.setattr("census.tools.catalog.fetch_rows", fail)
    text = variables_in_table.func("income")
    assert "search_variables" in text


def test_an_unknown_table_points_at_search(monkeypatch):
    monkeypatch.setattr("census.tools.catalog.fetch_rows", lambda *args, **kwargs: (_COLUMNS, []))
    text = variables_in_table.func("B00000")
    assert "search_variables" in text
    assert "Do not invent" in text


def test_keyword_search_returns_tables_not_variables(monkeypatch):
    captured = {}

    def fake_run_query(sql, params=None, limit=None):
        captured["sql"] = sql
        captured["params"] = params
        return "TABLE_NUMBER | TABLE_TITLE\nB23025 | Employment Status"

    monkeypatch.setattr("census.tools.catalog.run_query", fake_run_query)
    text = search_variables.func("unemployment, labor force")
    assert "GROUP BY TABLE_NUMBER" in captured["sql"]
    assert "TABLE_ID" not in captured["sql"]
    assert captured["sql"].count("ILIKE") == 6
    words = ("%unemployment%", "%labor%", "%force%")
    assert captured["params"] == words + words + (2,)
    assert "variables_in_table" in text
    assert "B23025" in text


def test_a_term_matches_its_words_not_the_exact_phrase():
    assert _term_words("income by race") == ["income", "race"]
    assert _term_words("Median household income by races of householders") == [
        "median",
        "household",
        "income",
        "race",
        "householder",
    ]


def test_repeated_words_are_searched_once():
    assert _search_words(["household income race", "race income"]) == ["household", "income", "race"]


def test_a_table_matching_a_whole_term_ranks_first(monkeypatch):
    captured = {}

    def fake_run_query(sql, params=None, limit=None):
        captured["sql"] = sql
        return "TABLE_NUMBER | TABLE_TITLE\nB20003 | Aggregate Earnings By Sex"

    monkeypatch.setattr("census.tools.catalog.run_query", fake_run_query)
    search_variables.func("household income, earnings sex")
    assert "LEAST(T0, T1) + LEAST(T2, T3) AS TITLE_TERMS" in captured["sql"]
    assert "LEAST(W0, W1) + LEAST(W2, W3) AS TERMS" in captured["sql"]
    assert "ORDER BY TITLE_TERMS DESC, TERMS DESC, WORDS DESC" in captured["sql"]


def test_one_word_needs_one_match_and_more_words_need_two(monkeypatch):
    seen = []

    def fake_run_query(sql, params=None, limit=None):
        seen.append(params[-1])
        return "TABLE_NUMBER | TABLE_TITLE\nB17001 | Poverty Status"

    monkeypatch.setattr("census.tools.catalog.run_query", fake_run_query)
    search_variables.func("poverty")
    search_variables.func("household income race")
    assert seen == [1, 2]


def test_filler_words_alone_do_not_query(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("a search of filler words must not query")

    monkeypatch.setattr("census.tools.catalog.run_query", fail)
    assert "unemployment" in search_variables.func("by the, of")


def test_keyword_search_with_no_hit_refuses_to_invent(monkeypatch):
    monkeypatch.setattr(
        "census.tools.catalog.run_query",
        lambda *args, **kwargs: "No rows.\nTABLE_NUMBER | TABLE_TITLE",
    )
    text = search_variables.func("net worth")
    assert "Do not invent" in text


def test_blank_keyword_search_does_not_query(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("blank search must not query")

    monkeypatch.setattr("census.tools.catalog.run_query", fail)
    assert "unemployment" in search_variables.func(" , ")
