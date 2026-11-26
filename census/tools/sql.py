from langchain.tools import tool

from census.snowflake_db import run_query
from census.sql_guard import read_only_sql


@tool
def run_sql(query: str) -> str:
    """Run one read-only Snowflake query (SELECT, WITH, SHOW, or DESCRIBE) and return the rows. Use this for a measure that census_metric does not cover, and for a county lookup that tool cannot resolve. Never use it for total population, the share of people 65 or older, or median household income. Never create, change, or delete data."""
    statement = read_only_sql(query)
    return run_query(statement)
