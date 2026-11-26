"""State postal codes and FIPS prefixes, loaded from Snowflake and reused for 24 hours.

The list is small, so it is added to the system prompt. Counties stay on a SQL lookup.
"""

import json
import time

from census.settings import settings

TTL_SECONDS = 24 * 60 * 60


def cache_file():
    settings.cache_dir.mkdir(parents=True, exist_ok=True)
    return settings.cache_dir / "state_fips.json"


def fetch_states() -> list[dict]:
    from census.snowflake_db import connect

    connection = connect()
    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT STATE, STATE_FIPS
            FROM "2020_METADATA_CBG_FIPS_CODES"
            GROUP BY STATE, STATE_FIPS
            ORDER BY STATE
            """
        )
        rows = cursor.fetchall()
    finally:
        connection.close()
    states = []
    for state, fips in rows:
        prefix = str(fips).strip().zfill(2)
        states.append({"state": (state or "").strip(), "fips": prefix})
    return states


def load_states() -> list[dict]:
    path = cache_file()
    payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    fresh = bool(payload) and time.time() - payload["fetched_at"] < TTL_SECONDS
    if fresh:
        return payload["states"]
    try:
        states = fetch_states()
    except Exception:
        if payload:
            return payload["states"]
        return []
    path.write_text(
        json.dumps({"fetched_at": time.time(), "states": states}),
        encoding="utf-8",
    )
    return states


def state_codes_block() -> str:
    states = load_states()
    if not states:
        return ""
    lines = [
        "State postal codes and FIPS prefixes in this database. "
        "For a state, use this list. Do not query FIPS codes for a state. "
        "A county still needs a lookup in \"2020_METADATA_CBG_FIPS_CODES\". "
        "The block-group prefix for a state is the FIPS code.",
    ]
    for row in states:
        label = row["state"] or "territory"
        lines.append(f"{label} {row['fips']}")
    return "\n".join(lines)
