"""Prepared measures on the CENSUS_APP semantic views."""

from typing import Literal

from langchain.tools import tool

from census.snowflake_db import fetch_rows
from census.tools.distribution import median_for_prefix
from census.tools.places import RELEASES, checked_fips, format_number, normalize_place, resolve_place

MetricName = Literal["total_population", "share_65_plus_percent", "median_household_income"]

_VIEWS = {2020: "CENSUS_APP.PUBLIC.ACS_2020", 2019: "CENSUS_APP.PUBLIC.ACS_2019"}
_SUMMED = {"total_population": "people", "share_65_plus_percent": "percent of people"}


def semantic_sql(metric: str, year: int, column: str, fips: str) -> str:
    """One SEMANTIC_VIEW query for a summed metric. The FIPS value is digits only."""
    if year not in _VIEWS:
        raise ValueError("year must be 2019 or 2020.")
    if metric not in _SUMMED:
        raise ValueError("metric is not a summed measure.")
    if year == 2019 and metric != "total_population":
        raise ValueError("The 2019 view only includes total population.")
    code = checked_fips(column, fips)
    return (
        "SELECT * FROM SEMANTIC_VIEW(\n"
        f"    {_VIEWS[year]}\n"
        f"    METRICS pop.{metric}\n"
        f"    WHERE pop.{column} = '{code}'\n"
        ")"
    )


def _metric_value(sql: str) -> str:
    _columns, rows = fetch_rows(sql, limit=1)
    if not rows or rows[0][0] is None:
        raise ValueError("The semantic view returned no value for that place.")
    return format_number(rows[0][-1])


def mean_household_income(fips: str, year: int) -> str:
    """Aggregate household income over households, on block groups that report the aggregate."""
    _columns, rows = fetch_rows(
        f"""
        SELECT SUM("B19025e1") / NULLIF(SUM("B19001e1"), 0)
        FROM "{year}_CBG_B19"
        WHERE CENSUS_BLOCK_GROUP LIKE %s AND "B19025e1" IS NOT NULL
        """,
        (f"{fips}%",),
        limit=1,
    )
    if not rows or rows[0][0] is None:
        return "Mean household income: not reported for this place."
    return f"Mean household income: ${float(rows[0][0]):,.0f} (aggregate household income B19025 over households)."


def lookup_metric(metric: str, place: str, year: int) -> str:
    if year not in _VIEWS:
        raise ValueError("year must be 2019 or 2020.")
    if metric == "median_household_income":
        _column, fips, label = resolve_place(place)
        return (
            "Metric: median_household_income\n"
            f"{median_for_prefix('B19001', fips, label, year=year)}\n"
            f"{mean_household_income(fips, year)} The mean is pulled up by high incomes."
        )
    column, fips, label = resolve_place(place)
    if metric not in _SUMMED:
        raise ValueError(
            "metric must be total_population, share_65_plus_percent, or median_household_income."
        )
    if year == 2019 and metric != "total_population":
        raise ValueError("The 2019 semantic view only includes total population.")
    value = _metric_value(semantic_sql(metric, year, column, fips))
    note = (
        "This is an estimate summed across census block groups, not the decennial census count."
        if metric == "total_population"
        else "This percent is a ratio of sums across block groups, not an average of block-group percentages."
    )
    return (
        f"Metric: {metric}\n"
        f"Place: {label}\n"
        f"Release: {RELEASES[year]}\n"
        f"Unit: {_SUMMED[metric]}\n"
        f"Value: {value}\n"
        f"{note}"
    )


@tool
def census_metric(metric: MetricName, place: str, year: int = 2020) -> str:
    """Look up one prepared census measure for a state or county.

    Use this instead of variables_in_table, search_variables, and run_sql when the question is one of these:
    total_population (how many people live there),
    share_65_plus_percent (share of people aged 65 or older),
    median_household_income (median household income estimated from the B19001 income brackets, plus the mean).
    place is a state or county name, such as California, New York State, Los Angeles County, or Montgomery County, Maryland.
    year is 2020 (default, ACS 2016-2020) or 2019 (ACS 2015-2019, total population and median household income only).
    """
    return lookup_metric(metric, place, int(year))
