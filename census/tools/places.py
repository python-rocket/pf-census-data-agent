"""Resolve a state or county name to its FIPS code, and label the ACS release."""

from decimal import Decimal
from functools import lru_cache

from census.snowflake_db import fetch_rows

RELEASES = {
    2020: "2020 ACS five-year estimate for 2016-2020",
    2019: "2019 ACS five-year estimate for 2015-2019",
}
_FILTERS = {"state_fips": 2, "county_fips": 5}


def normalize_place(place: str) -> str:
    """Trim the place and drop a trailing word 'state', so 'New York State' matches 'New York'."""
    text = " ".join(place.strip().split())
    if text.lower().endswith(" state"):
        text = text[: -len(" state")].strip()
    return text


def checked_fips(column: str, fips: str) -> str:
    """Return a zero-padded FIPS code. Reject anything that is not digits of the expected width."""
    width = _FILTERS.get(column)
    if width is None:
        raise ValueError("Filter must be state_fips or county_fips.")
    text = str(fips).strip()
    if text.isdigit():
        text = text.zfill(width)
    if not text.isdigit() or len(text) != width:
        raise ValueError("FIPS code is not valid.")
    return text


def format_number(value) -> str:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return str(int(value))
        return f"{value:.1f}"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.1f}"
    return str(value)


def _states(name: str) -> list[tuple]:
    _, states = fetch_rows(
        """
        SELECT STATE_FIPS, STATE_NAME
        FROM CENSUS_APP.PUBLIC.STATE
        WHERE STATE_NAME ILIKE %s OR STATE_CODE ILIKE %s
        """,
        (name, name),
        limit=5,
    )
    return states


@lru_cache(maxsize=512)
def resolve_place(place: str) -> tuple[str, str, str]:
    """Return (filter column, FIPS, display name) for one state or one county.

    A county can name its state after a comma, such as "Montgomery County, Maryland".
    """
    name = normalize_place(place)
    if not name:
        raise ValueError("Name a state or county, such as California or Los Angeles County.")
    name, _, state_part = (part.strip() for part in name.partition(","))
    state_fips = suffix = None
    if state_part:
        in_state = _states(normalize_place(state_part))
        if len(in_state) != 1:
            raise ValueError(f"{state_part} is not one state in this dataset.")
        state_fips = checked_fips("state_fips", in_state[0][0])
        suffix = f", {in_state[0][1]}"
    states = [] if state_fips else _states(name)
    _, counties = fetch_rows(
        """
        SELECT COUNTY_FIPS, COUNTY_NAME, STATE_FIPS
        FROM CENSUS_APP.PUBLIC.COUNTY
        WHERE COUNTY_NAME ILIKE %s OR COUNTY_NAME ILIKE %s
        """,
        (name, f"{name} County"),
        limit=40,
    )
    if state_fips:
        counties = [row for row in counties if checked_fips("state_fips", row[2]) == state_fips]
    if name.lower().endswith(" county") or state_fips:
        if len(counties) == 1:
            fips, county_name, _state_fips = counties[0]
            return "county_fips", checked_fips("county_fips", fips), f"{county_name}{suffix or ''}"
        if not counties:
            raise ValueError(f"No county named {name}{suffix or ''} is in the census geography table.")
        matches = ", ".join(f"{row[1]} (state FIPS {row[2]})" for row in counties[:8])
        raise ValueError(
            f"More than one county matches {name}. Pass the state after a comma, "
            f"such as '{name}, Maryland'. Matches: {matches}"
        )
    if len(states) == 1:
        fips, state = states[0]
        return "state_fips", checked_fips("state_fips", fips), str(state)
    if len(counties) == 1:
        fips, county_name, _state_fips = counties[0]
        return "county_fips", checked_fips("county_fips", fips), str(county_name)
    if not states and not counties:
        raise ValueError(
            f"{name} is not a state or county in this dataset. Cities and ZIP codes are not available."
        )
    raise ValueError(f"Name one state or one county. {name} matched more than one place.")
