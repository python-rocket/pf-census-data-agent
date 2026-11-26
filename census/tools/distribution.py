"""Medians for a state, county, or the US, estimated from a census bracket table.

Block-group medians such as B19013e1 cannot be averaged or summed. A bracket table, such as
B19001 households by income, can be summed, and the median is interpolated inside the
bracket that holds the middle unit. This is the linear interpolation the Census Bureau uses.
"""

import re
from dataclasses import dataclass

from langchain.tools import tool

from census.snowflake_db import fetch_rows
from census.tools.catalog import _TABLE_NUMBER, CensusTable, table_variables
from census.tools.places import RELEASES, normalize_place, resolve_place

# A block-group median table and the bracket table its median comes from.
BRACKETS_FOR_MEDIAN = {
    "B19013": "B19001",  # household income
    "B25064": "B25063",  # gross rent
    "B25077": "B25075",  # home value
    "B20002": "B20001",  # earnings by sex
    "B01002": "B01001",  # age by sex
}
_NATION = {"united states", "us", "usa", "u.s.", "the united states", "the us", "nation", "america"}
# "$10 000" in the metadata is ten thousand: digits are grouped with spaces.
_GROUPED = re.compile(r"(?<=\d)[ ,](?=\d{3}\b)")
_LESS_THAN = re.compile(r"^(?:less than|under) (\d+)\b")
_RANGE = re.compile(r"^(\d+) (?:to|and) (\d+)\b")
_OR_MORE = re.compile(r"^(\d+)(?: [a-z]+)? (?:or more|and over|or older)\b")
_SINGLE = re.compile(r"^(\d+) (?:years?|minutes?|rooms?|persons?|people)$")


@dataclass(frozen=True)
class Bracket:
    table_id: str
    label: str
    low: float
    high: float | None


def parse_bracket(label: str) -> tuple[float, float | None] | None:
    """(low, high) of one bracket label, high exclusive, None when open-ended. None when it is not a bracket."""
    text = _GROUPED.sub("", label.lower().replace("$", "")).strip()
    if "." in text:
        return None
    if match := _LESS_THAN.match(text):
        return 0.0, float(match[1])
    if match := _RANGE.match(text):
        return float(match[1]), float(match[2]) + 1
    if match := _OR_MORE.match(text):
        return float(match[1]), None
    if match := _SINGLE.match(text):
        return float(match[1]), float(match[1]) + 1
    return None


def _matches(group: str, parent: tuple[str, ...]) -> bool:
    """Every comma-separated part of group names one label of the parent, exactly or else as a word."""
    labels = [label.lower() for label in parent]
    for part in (piece.strip().lower() for piece in group.split(",")):
        if part and part not in labels and not any(re.search(rf"\b{re.escape(part)}\b", label) for label in labels):
            return False
    return True


def bracket_sets(table: CensusTable, group: str = "") -> tuple[list[list[Bracket]], list[tuple[str, ...]]]:
    """Bracket rows grouped by parent label path. Parents that do not match group are dropped."""
    sets: dict[tuple[str, ...], list[Bracket]] = {}
    for table_id, path in table.rows:
        if not path:
            continue
        bounds = parse_bracket(path[-1])
        if bounds is None:
            continue
        sets.setdefault(path[:-1], []).append(Bracket(table_id, path[-1], *bounds))
    parents = [parent for parent, brackets in sets.items() if len(brackets) >= 3]
    if group:
        parents = [parent for parent in parents if _matches(group, parent)]
    return [sets[parent] for parent in parents], parents


def interpolated_median(counts: list[tuple[Bracket, float]]) -> tuple[float, Bracket]:
    """Median from bracket counts in ascending order. An open-ended bracket returns its lower bound."""
    total = sum(count for _, count in counts)
    if total <= 0:
        raise ValueError("Every bracket is zero for this place, so there is no median.")
    half = total / 2
    below = 0.0
    for bracket, count in counts:
        if count > 0 and below + count >= half:
            if bracket.high is None:
                return bracket.low, bracket
            return bracket.low + (half - below) / count * (bracket.high - bracket.low), bracket
        below += count
    raise ValueError("The brackets do not reach half of the total.")


def place_prefix(place: str) -> tuple[str, str]:
    """(block-group prefix, display name). The United States has an empty prefix."""
    if normalize_place(place).lower().strip(". ") in _NATION:
        return "", "United States"
    _column, fips, label = resolve_place(place)
    return fips, label


def _summed(columns: list[str], year: int, prefix: str) -> list[float]:
    table = f'"{year}_CBG_{columns[0][:3].upper()}"'
    sums = ", ".join(f'SUM("{column}")' for column in columns)
    where = "WHERE CENSUS_BLOCK_GROUP LIKE %s" if prefix else ""
    _names, rows = fetch_rows(f"SELECT {sums} FROM {table} {where}", (f"{prefix}%",) if prefix else (), limit=1)
    return [float(value or 0) for value in rows[0]]


def _bound(value: float, table: CensusTable) -> str:
    if "$" in "".join(path[-1] for _, path in table.rows if path):
        return f"${value:,.0f}"
    return f"{value:,.1f}"


def estimate_median(table_number: str, place: str, group: str = "", year: int = 2020) -> str:
    prefix, label = place_prefix(place)
    return median_for_prefix(table_number, prefix, label, group, year)


def median_for_prefix(table_number: str, prefix: str, label: str, group: str = "", year: int = 2020) -> str:
    """prefix is the block-group prefix: state FIPS, state and county FIPS, or empty for the US."""
    asked = table_number.strip().upper()
    if not _TABLE_NUMBER.match(asked):
        raise ValueError(f"{table_number} is not a census table number, such as B19001.")
    number = BRACKETS_FOR_MEDIAN.get(asked, asked)
    if year not in RELEASES:
        raise ValueError("year must be 2019 or 2020.")
    table = table_variables(number, year)
    if table is None:
        raise ValueError(f"No census table {number} in the {year} metadata.")
    sets, parents = bracket_sets(table, group)
    if not sets:
        pairs = ", ".join(f"{median} -> {brackets}" for median, brackets in BRACKETS_FOR_MEDIAN.items())
        raise ValueError(
            f"{number} has no bracket rows{f' under {group!r}' if group else ''}, such as "
            "'$10 000 to $14 999' or '5 to 9 minutes'. Pass the bracket table, not the median table "
            f"({pairs}; travel time B08303), or call variables_in_table to see the labels. "
            "Do not average block-group medians instead."
        )
    labels = [[bracket.label for bracket in brackets] for brackets in sets]
    if any(item != labels[0] for item in labels[1:]):
        options = "; ".join(" > ".join(parent) for parent in parents[:8])
        raise ValueError(f"{number} has different bracket sets. Pass group to pick one. Options: {options}")
    columns = [bracket.table_id for brackets in sets for bracket in brackets]
    values = _summed(columns, year, prefix)
    width = len(sets[0])
    combined = [sum(values[i + j * width] for j in range(len(sets))) for i in range(width)]
    median, bracket = interpolated_median(list(zip(sets[0], combined)))
    total = sum(combined)
    groups = " and ".join(" > ".join(parent) for parent in parents)
    if bracket.high is None:
        value_line = (
            f"Median: {_bound(median, table)} or more. The middle unit is in the top bracket "
            f"'{bracket.label}', so only the lower bound is known."
        )
    else:
        value_line = (
            f"Estimated median: {_bound(median, table)}. "
            f"Interpolated inside the bracket '{bracket.label}'."
        )
    swapped = f"{asked} holds block-group medians, so its bracket table {number} was used.\n" if asked != number else ""
    return (
        swapped + f"Table: {number} {table.title}\n"
        f"Place: {label}\n"
        f"Release: {RELEASES[year]}\n"
        f"Counted: {total:,.0f} ({table.universe}; {groups})\n"
        f"{value_line}\n"
        "This median is estimated from summed brackets. The Census Bureau's published median for this "
        "place can differ slightly. Say it is an estimate from the bracket table."
    )


@tool
def census_median(table_number: str, place: str, group: str = "", year: int = 2020) -> str:
    """Estimate a median for a state, a county, or the United States from a census bracket table.

    Use this for any median or typical value above one block group: household income (B19001),
    gross rent (B25063), home value (B25075), earnings by sex (B20001 with group Male or Female),
    travel time to work (B08303), age (B01001). A median table such as B19013 or B01002 is mapped
    to its bracket table. Never average or sum a median column such as B19013e1 instead.
    group picks one part of the table by its label, such as Female. Separate several labels with commas.
    Without group, parts with the same brackets are added together, such as men and women.
    place is a state or county name, or United States. year is 2020 (default) or 2019.
    """
    return estimate_median(table_number, place, group, int(year))
