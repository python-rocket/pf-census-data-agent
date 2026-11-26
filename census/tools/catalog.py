import re
from dataclasses import dataclass
from functools import lru_cache

from langchain.tools import tool

from census.catalog_cache import load_tables
from census.snowflake_db import fetch_rows, run_query

_VARIABLE = re.compile(r"^[A-Za-z][A-Za-z0-9]+$")
_YEARS = (2019, 2020)


def physical_table(table_id: str, year: int = 2020) -> str:
    """CSV `cbg_b01.csv` is Snowflake table `{year}_CBG_B01`."""
    if year not in _YEARS:
        raise ValueError("year must be 2019 or 2020")
    if not _VARIABLE.match(table_id) or len(table_id) < 4:
        raise ValueError("table_id must look like B01001e1")
    return f"{year}_CBG_{table_id[:3].upper()}"


def _metadata_table(year: int) -> str:
    if year not in _YEARS:
        raise ValueError("year must be 2019 or 2020")
    return f'"{year}_METADATA_CBG_FIELD_DESCRIPTIONS"'


# Census table numbers in this database: B01001, B01002A, C17002, B07201PR, B992510.
_TABLE_NUMBER = re.compile(r"^[BC][0-9]{5,6}[A-Z]{0,2}$")
# Words only. A variable id would match almost every row, so it is not searched here.
_KEYWORD_FIELDS = (
    "TABLE_NUMBER",
    "TABLE_TITLE",
    "TABLE_TOPICS",
    "FIELD_LEVEL_2",
    "FIELD_LEVEL_3",
    "FIELD_LEVEL_4",
    "FIELD_LEVEL_5",
)
_TABLE_MATCH_LIMIT = 30
_VARIABLE_ROW_LIMIT = 200
_STOPWORDS = {"and", "the", "for", "per", "with", "from", "into", "what", "how", "many"}
_KEYWORD_TEXT = " || ' ' || ".join(f"COALESCE({field}, '')" for field in _KEYWORD_FIELDS)


def _search_terms(search: str) -> list[str]:
    """Split one search string into separate terms. Commas and semicolons separate terms."""
    return [term.strip() for term in re.split(r"[,;]", search) if term.strip()]


def _term_words(term: str) -> list[str]:
    """Words of one term, without short filler words. A trailing s is dropped, so races finds Race."""
    words = []
    for word in re.findall(r"[a-z0-9]+", term.lower()):
        if len(word) < 3 or word in _STOPWORDS:
            continue
        if len(word) > 4 and word.endswith("s"):
            word = word[:-1]
        words.append(word)
    return words


def _search_words(terms: list[str]) -> list[str]:
    words: list[str] = []
    for term in terms:
        for word in _term_words(term):
            if word not in words:
                words.append(word)
    return words


def _term_score(terms: list[str], column: dict[str, str]) -> str:
    """How many terms have every word matched. One word is its own column; more use LEAST."""
    scores = []
    for term in terms:
        names = [column[word] for word in dict.fromkeys(_term_words(term))]
        if names:
            scores.append(names[0] if len(names) == 1 else f"LEAST({', '.join(names)})")
    return " + ".join(scores)


def _keyword_sql(metadata: str, terms: list[str]) -> tuple[str, tuple] | None:
    """Rank tables by the terms they match in full, in the title first, then anywhere.

    A word can be anywhere in the title, topics, or fields: "household income race" finds
    "Aggregate Household Income ... (Asian Alone Householder)", whose topics include race.
    The title counts first because topics are broad: every age table has the topic
    "Age and Sex", so "earnings sex" must find "Aggregate Earnings ... By Sex" before them.
    With no full term, two words must match.
    """
    words = _search_words(terms)
    if not words:
        return None
    anywhere = {word: f"W{i}" for i, word in enumerate(words)}
    in_title = {word: f"T{i}" for i, word in enumerate(words)}
    columns = [f"MAX(IFF(({_KEYWORD_TEXT}) ILIKE %s, 1, 0)) AS {anywhere[w]}" for w in words]
    columns += [f"MAX(IFF(TABLE_TITLE ILIKE %s, 1, 0)) AS {in_title[w]}" for w in words]
    sql = f"""
        SELECT TABLE_NUMBER, TABLE_TITLE
        FROM (
            SELECT TABLE_NUMBER, TABLE_TITLE,
                   {_term_score(terms, in_title)} AS TITLE_TERMS,
                   {_term_score(terms, anywhere)} AS TERMS,
                   {" + ".join(anywhere.values())} AS WORDS
            FROM (
                SELECT TABLE_NUMBER, ANY_VALUE(TABLE_TITLE) AS TABLE_TITLE, {", ".join(columns)}
                FROM {metadata}
                GROUP BY TABLE_NUMBER
            )
        )
        WHERE TERMS >= 1 OR WORDS >= %s
        ORDER BY TITLE_TERMS DESC, TERMS DESC, WORDS DESC, TABLE_NUMBER
        LIMIT {_TABLE_MATCH_LIMIT}
    """
    patterns = tuple(f"%{word}%" for word in words)
    return sql, patterns + patterns + (min(2, len(words)),)


@dataclass(frozen=True)
class CensusTable:
    number: str
    title: str
    universe: str
    # (TABLE_ID, label path) for each estimate, in table order. A path is ("Total", "Male", "Under 5 years").
    rows: tuple[tuple[str, tuple[str, ...]], ...]


@lru_cache(maxsize=256)
def table_variables(number: str, year: int = 2020) -> CensusTable | None:
    """Estimate rows of one census table with their label paths. None when the table is not in the metadata."""
    columns, found = fetch_rows(
        f"""
        SELECT *
        FROM {_metadata_table(int(year))}
        WHERE TABLE_NUMBER = %s AND TABLE_ID LIKE %s
        ORDER BY TRY_TO_NUMBER(SUBSTR(TABLE_ID, {len(number) + 2}))
        """,
        (number, f"{number}e%"),
        limit=_VARIABLE_ROW_LIMIT,
    )
    if not found:
        return None
    # FIELD_LEVEL_1 is Estimate, 2 is the title, 3 the universe. The label path starts at 4.
    # The source spells one later column FIELD_LEVELl_9, so the path is read by position.
    start = columns.index("FIELD_LEVEL_4")
    first = dict(zip(columns, found[0]))
    rows = tuple(
        (str(row[0]), tuple(str(value).strip() for value in row[start:] if value and str(value).strip()))
        for row in found
    )
    return CensusTable(number, str(first["TABLE_TITLE"]), str(first["TABLE_UNIVERSE"]), rows)


def included_rows(rows: tuple[tuple[str, tuple[str, ...]], ...]) -> dict[str, tuple[str, str]]:
    """For each subtotal, the first and last TABLE_ID of the rows its label path contains."""
    included: dict[str, tuple[str, str]] = {}
    for table_id, path in rows:
        below = [other for other, other_path in rows if len(other_path) > len(path) and other_path[: len(path)] == path]
        if path and below:
            included[table_id] = (below[0], below[-1])
    return included


_RACE_LETTER = re.compile(r"^([BC][0-9]{5})([A-I])?$")
_RACES = (
    "A White alone, B Black or African American alone, C American Indian and Alaska Native alone, "
    "D Asian alone, E Native Hawaiian and Other Pacific Islander alone, F Some other race alone, "
    "G Two or more races, H White alone not Hispanic or Latino, I Hispanic or Latino"
)


def race_versions_note(number: str, numbers: set[str]) -> str:
    """Tell the agent that the lettered race versions of a table share one layout, so one listing is enough."""
    match = _RACE_LETTER.match(number)
    if not match:
        return ""
    base = match[1]
    versions = sorted(other for other in numbers if _RACE_LETTER.match(other) and other[:-1] == base and other != base)
    if not versions:
        return ""
    example = versions[1] if len(versions) > 1 else versions[0]
    return (
        f"This table is repeated by race or ethnicity as {', '.join(versions)} ({_RACES}). "
        f"The lettered versions share one layout: change the letter in the id, such as {versions[0]}e1 "
        f"to {example}e1. Do not call variables_in_table for each version.\n"
    )


@tool
def variables_in_table(table_number: str, year: int = 2020) -> str:
    """List every variable in one census table. Pass the table number from the catalog, such as B19001 or B01001, not a keyword and not a variable id. year is 2020 (default, ACS 2016-2020) or 2019 (ACS 2015-2019). Returns each estimate id, its meaning, which rows a subtotal already includes, and the physical Snowflake table."""
    number = table_number.strip().upper()
    if not _TABLE_NUMBER.match(number):
        shown = table_number.strip() or "(empty)"
        return (
            f"{shown} is not a census table number. "
            "Use a number from the census table list, such as B19001. "
            "If no title fits, call search_variables."
        )
    table = table_variables(number, int(year))
    if table is None:
        return (
            f"No census table {number} in the {year} metadata. "
            "Call search_variables with words from the question. Do not invent a variable id."
        )
    included = included_rows(table.rows)
    lines = ["TABLE_ID | MEANING | INCLUDES"]
    for table_id, path in table.rows:
        span = included.get(table_id)
        lines.append(f"{table_id} | {' > '.join(path)} | {f'{span[0]} to {span[1]}' if span else ''}")
    if len(table.rows) >= _VARIABLE_ROW_LIMIT:
        lines.append(f"(truncated to {_VARIABLE_ROW_LIMIT} rows)")
    numbers = {row["number"] for row in load_tables()}
    return (
        f"Census table {number}: {table.title}. Metadata year {year}. Universe: {table.universe}.\n"
        f'Physical Snowflake table: "{year}_CBG_{number[:3]}". Quote the table and each TABLE_ID column.\n'
        f"Every estimate is listed. The margin of error has m in place of e, such as {number}m1. Do not sum margins.\n"
        "A row with INCLUDES is a subtotal: it already contains those rows. "
        "Add a subtotal or its rows, never both.\n" + race_versions_note(number, numbers) + "\n".join(lines)
    )


@tool
def search_variables(search: str, year: int = 2020) -> str:
    """Find census tables when no catalog title matches the question. Pass one or several comma-separated words, including synonyms, such as "unemployment, labor force, employment status". year is 2020 (default) or 2019. Returns matching table numbers and titles only. Then call variables_in_table with the number you pick. Do not write SQL from this result."""
    terms = _search_terms(search)
    if not terms:
        return "Provide one or more words, for example unemployment, labor force."
    query = _keyword_sql(_metadata_table(int(year)), terms)
    if query is None:
        return "Provide one or more words, for example unemployment, labor force."
    sql, params = query
    found = run_query(sql, params=params, limit=_TABLE_MATCH_LIMIT)
    if found.startswith("No rows."):
        return (
            f"No census table matched {search.strip()!r}. "
            "This dataset may not have that measure. Do not invent a table number or a variable id."
        )
    return (
        "Matching census tables, not variables. "
        "Pick one number and call variables_in_table before you write SQL.\n"
        f"{found}"
    )


@tool
def get_table_for_variable(table_id: str, year: int = 2020) -> str:
    """Resolve one census variable id, such as B01001e1, to its meaning and its Snowflake table and column. year is 2020 or 2019."""
    variable = table_id.strip()
    table = physical_table(variable, int(year))
    metadata = _metadata_table(int(year))
    sql = f"""
        SELECT TABLE_ID, TABLE_NUMBER, TABLE_TITLE, TABLE_TOPICS, TABLE_UNIVERSE,
               FIELD_LEVEL_1, FIELD_LEVEL_2, FIELD_LEVEL_3, FIELD_LEVEL_4,
               FIELD_LEVEL_5, FIELD_LEVEL_6
        FROM {metadata}
        WHERE TABLE_ID = %s
        LIMIT 5
    """
    found = run_query(sql, params=(variable,), limit=5)
    return (
        f'Physical table: "{table}"\n'
        f'Column: "{variable}"\n'
        f"Quote both identifiers. CENSUS_BLOCK_GROUP is the geography key.\n"
        f"{found}"
    )
