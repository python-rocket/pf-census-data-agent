import atexit
import threading
import time

import snowflake.connector

from census.settings import settings


def connect():
    missing = [
        name
        for name in ("snowflake_account", "snowflake_user", "snowflake_password", "snowflake_warehouse", "snowflake_database")
        if not getattr(settings, name)
    ]
    if missing:
        raise RuntimeError(f"Missing Snowflake settings: {', '.join(missing)}")
    return snowflake.connector.connect(
        account=settings.snowflake_account,
        user=settings.snowflake_user,
        password=settings.snowflake_password,
        warehouse=settings.snowflake_warehouse,
        role=settings.snowflake_role or None,
        database=settings.snowflake_database,
        schema=settings.snowflake_schema,
        enable_server_session_keep_alive_auto_detection=False,
        session_parameters={
            "STATEMENT_TIMEOUT_IN_SECONDS": settings.snowflake_statement_timeout_seconds,
        },
    )


# A login costs about three seconds and a query on an open connection a few hundred milliseconds,
# so connections are kept open and reused. Each one serves one query at a time.
# Snowflake ends an idle session after a few hours, so a connection idle longer than this is dropped.
_IDLE_LIMIT = 4
_IDLE_SECONDS = 30 * 60
_idle: list[tuple[object, float]] = []
_idle_lock = threading.Lock()


def _take():
    stale = []
    connection = None
    with _idle_lock:
        while _idle:
            candidate, since = _idle.pop()
            if time.monotonic() - since < _IDLE_SECONDS:
                connection = candidate
                break
            stale.append(candidate)
    for old in stale:
        old.close()
    return connection or connect()


def _give_back(connection) -> None:
    with _idle_lock:
        if len(_idle) < _IDLE_LIMIT and not connection.is_closed():
            _idle.append((connection, time.monotonic()))
            return
    connection.close()


@atexit.register
def close_idle() -> None:
    with _idle_lock:
        idle = [connection for connection, _ in _idle]
        _idle.clear()
    for connection in idle:
        connection.close()


def _execute(sql: str, params: tuple | None, rows_wanted: int) -> tuple[list[str] | None, list[tuple]]:
    """Run one statement on a pooled connection. A connection that fails below SQL level is replaced once."""
    for attempt in (1, 2):
        connection = _take()
        try:
            cursor = connection.cursor()
            cursor.execute(sql, params or ())
            if cursor.description is None:
                result = None, []
            else:
                result = [column[0] for column in cursor.description], list(cursor.fetchmany(rows_wanted))
            cursor.close()
        except snowflake.connector.errors.ProgrammingError:
            _give_back(connection)
            raise
        except (snowflake.connector.errors.DatabaseError, snowflake.connector.errors.InterfaceError):
            connection.close()
            if attempt == 2:
                raise
            continue
        except BaseException:
            connection.close()
            raise
        _give_back(connection)
        return result
    raise RuntimeError("unreachable")


def fetch_rows(sql: str, params: tuple | None = None, limit: int | None = None) -> tuple[list[str], list[tuple]]:
    """Execute one statement and return column names and rows. The caller already checked it is read-only."""
    row_limit = settings.sql_row_limit if limit is None else limit
    columns, rows = _execute(sql, params, row_limit)
    return columns or [], rows


def run_query(sql: str, params: tuple | None = None, limit: int | None = None) -> str:
    """Execute one statement and return a text table. The caller already checked it is read-only."""
    row_limit = settings.sql_row_limit if limit is None else limit
    columns, rows = _execute(sql, params, row_limit + 1)
    if columns is None:
        return "Statement finished with no rows."
    truncated = len(rows) > row_limit
    visible = rows[:row_limit]
    lines = [" | ".join(columns)]
    for row in visible:
        lines.append(" | ".join("" if value is None else str(value) for value in row))
    if not visible:
        return "No rows.\n" + lines[0]
    text = "\n".join(lines)
    if truncated:
        text += f"\n(truncated to {row_limit} rows)"
    return text
