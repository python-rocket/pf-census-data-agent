import pytest

from census.sql_guard import read_only_sql
from census.tools.catalog import physical_table


def test_select_with_trailing_semicolon_is_kept():
    assert read_only_sql("SELECT 1;") == "SELECT 1"


def test_with_show_and_describe_are_allowed():
    assert read_only_sql("WITH x AS (SELECT 1 AS n) SELECT n FROM x").startswith("WITH")
    assert read_only_sql("SHOW TABLES").startswith("SHOW")
    assert read_only_sql("DESCRIBE TABLE \"2020_CBG_B01\"").startswith("DESCRIBE")


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM \"2020_CBG_B01\"",
        "SELECT 1; SELECT 2",
        "DROP TABLE \"2020_CBG_B01\"",
        "UPDATE \"2020_CBG_B01\" SET CENSUS_BLOCK_GROUP = 'x'",
        "",
    ],
)
def test_writes_and_multiple_statements_are_rejected(query):
    with pytest.raises(ValueError):
        read_only_sql(query)


def test_physical_table_uses_the_first_three_characters():
    assert physical_table("B01001e1") == "2020_CBG_B01"
    assert physical_table("b19013e1", 2019) == "2019_CBG_B19"


def test_physical_table_rejects_a_bad_id():
    with pytest.raises(ValueError):
        physical_table("B01")
