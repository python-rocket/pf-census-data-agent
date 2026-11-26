"""The list of census tables, loaded from Snowflake and reused for 24 hours.

Each table has a number such as B19013 and a plain title such as Median Household Income.
The title is what helps the agent pick a table; the number is the key it then searches.
The list is added to the system prompt so the agent reads the real catalog instead of guessing.
"""

import json
import time

from census.settings import settings

TTL_SECONDS = 24 * 60 * 60
METADATA = '"2020_METADATA_CBG_FIELD_DESCRIPTIONS"'


def cache_file():
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    return settings.cache_dir / "table_titles.json"


def fetch_tables() -> list[dict]:
    from census.snowflake_db import connect

    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute(
            f"""
            SELECT TABLE_NUMBER, ANY_VALUE(TABLE_TITLE) AS TABLE_TITLE
            FROM {METADATA}
            WHERE TABLE_NUMBER IS NOT NULL AND TABLE_TITLE IS NOT NULL
            GROUP BY TABLE_NUMBER
            ORDER BY TABLE_NUMBER
            """
        )
        rows = cursor.fetchall()
    finally:
        connection.close()
    tables = []
    for number, title in rows:
        tables.append({"number": str(number).strip(), "title": str(title).strip()})
    return tables


def load_tables() -> list[dict]:
    path = cache_file()
    payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    fresh = bool(payload) and time.time() - payload["fetched_at"] < TTL_SECONDS
    if fresh:
        return payload["tables"]
    try:
        tables = fetch_tables()
    except Exception:
        if payload:
            return payload["tables"]
        return []
    path.write_text(
        json.dumps({"fetched_at": time.time(), "tables": tables}),
        encoding="utf-8",
    )
    return tables


def table_titles_block() -> str:
    tables = load_tables()
    if not tables:
        return ""
    lines = [
        "Census tables in this database (number and title). "
        "Pick the table whose title matches the measure, then call variables_in_table with that "
        "number. If no title fits, call search_variables, then variables_in_table. The number alone is "
        "not the physical table; the first three characters of the variable id give the Snowflake table name.",
    ]
    for row in tables:
        lines.append(f"{row['number']} {row['title']}")
    return "\n".join(lines)
