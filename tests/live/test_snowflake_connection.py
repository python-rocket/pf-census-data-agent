"""Check the Snowflake setup: the read-only user, the census share, and the semantic views.

    pytest -m live tests/live/test_snowflake_connection.py
"""

import pytest

from census.snowflake_db import fetch_rows

pytestmark = pytest.mark.live


def test_the_census_share_is_readable():
    _, rows = fetch_rows('SELECT COUNT(*) FROM "2020_METADATA_CBG_FIPS_CODES"')
    assert rows[0][0] > 0


def test_the_semantic_views_from_setup_exist():
    _, rows = fetch_rows("SELECT COUNT(*) FROM CENSUS_APP.PUBLIC.STATE")
    assert rows[0][0] > 0
