import pytest

from census.tools.metrics import checked_fips, normalize_place, semantic_sql


def test_new_york_state_drops_the_trailing_word():
    assert normalize_place("  New York State ") == "New York"


def test_fips_is_zero_padded_and_rejects_text():
    assert checked_fips("state_fips", "6") == "06"
    assert checked_fips("county_fips", "6037") == "06037"
    with pytest.raises(ValueError):
        checked_fips("state_fips", "CA")


def test_population_sql_filters_on_the_semantic_view():
    sql = semantic_sql("total_population", 2020, "state_fips", "06")
    assert "CENSUS_APP.PUBLIC.ACS_2020" in sql
    assert "METRICS pop.total_population" in sql
    assert "pop.state_fips = '06'" in sql


def test_2019_rejects_the_age_share():
    with pytest.raises(ValueError):
        semantic_sql("share_65_plus_percent", 2019, "state_fips", "06")
